"""Manifest packing and atomic restore for SI04 content-addressed local vault.

Reuses the canonical JSON and SHA-256 integrity conventions from Nexus
``reference-nexus/nexus/integration_146_150/catalog.py`` without replacing
the native Brain DB, Catalog/experiment anchor, or Pulse receipt.

Security note:
    SHA-256 digests establish *content integrity* (detecting accidental
    corruption or mismatched bytes). They do NOT provide cryptographic
    signatures, origin authentication, or identity. A host-authenticated
    exchange channel is required to trust the provenance of a manifest.
"""

from __future__ import annotations

import ctypes
import errno
import hashlib
import sys
import json
import os
import shutil
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any
from local_vault import reject_all_ancestors, validate_portable_segment

SCHEMA = "SI04/BLOB-MANIFEST/1"
MANIFEST_KEYS = frozenset({"schema", "project", "anchor", "files"})
FILE_ENTRY_KEYS = frozenset({"sha256", "size"})
_HEX_DIGITS = frozenset("0123456789abcdef")


def canonical_json(obj: Any) -> bytes:
    """Serialize ``obj`` to deterministic canonical UTF-8 JSON bytes."""
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")


def _validate_digest(value: Any, label: str = "sha256") -> str:
    if not isinstance(value, str) or len(value) != 64:
        raise ValueError(f"invalid {label}: expected 64-char lowercase hex string")
    if not all(ch in _HEX_DIGITS for ch in value):
        raise ValueError(f"invalid {label}: expected lowercase hex characters")
    return value


def _validate_logical_name(name: Any) -> str:
    if not isinstance(name, str) or not name:
        raise ValueError(f"invalid logical path: {name!r}")
    if "\x00" in name or "\\" in name:
        raise ValueError(f"unsafe logical path: {name!r}")
    if name.startswith("/") or name.endswith("/"):
        raise ValueError(f"logical path must be relative without trailing slash: {name!r}")
    posix = PurePosixPath(name)
    if posix.is_absolute():
        raise ValueError(f"logical path must be relative: {name!r}")
    parts = posix.parts
    if not parts:
        raise ValueError(f"empty logical path: {name!r}")
    for part in parts:
        if part in ("", ".", ".."):
            raise ValueError(f"unsafe logical path segment in {name!r}")
        validate_portable_segment(part)
    normalized = "/".join(parts)
    if normalized != name:
        raise ValueError(f"non-canonical logical path: {name!r}")
    return normalized


def _validate_names(names) -> None:
    """Reject file/directory overlap and case-insensitive path aliases up front."""
    prefixes = {}
    file_keys = set()
    for name in sorted(names):
        parts = _validate_logical_name(name).split("/")
        for n in range(1, len(parts) + 1):
            prefix = tuple(parts[:n])
            key = tuple(part.casefold() for part in prefix)
            previous = prefixes.setdefault(key, prefix)
            if previous != prefix:
                raise ValueError("Case-insensitive logical path collision")
            if n < len(parts) and key in file_keys:
                raise ValueError("File/directory logical path collision")
        key = tuple(part.casefold() for part in parts)
        if key in file_keys or any(existing[:len(key)] == key and len(existing) > len(key) for existing in prefixes):
            raise ValueError("File/directory logical path collision")
        file_keys.add(key)


def _publish_directory(stage: Path, dest: Path) -> None:
    """Atomic directory publication WITHOUT replacing an existing target.
    Fail closed on platforms/filesystems without a qualified no-replace primitive.
    Linux uses renameat2(RENAME_NOREPLACE); Windows os.rename refuses existing targets.
    """
    if os.name == "nt":
        os.rename(stage, dest)
        return
    if sys.platform.startswith("linux"):
        libc = ctypes.CDLL(None, use_errno=True)
        rename = getattr(libc, "renameat2", None)
        if rename is None:
            raise NotImplementedError("renameat2 no-replace is unavailable")
        rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        rename.restype = ctypes.c_int
        if rename(-100, os.fsencode(stage), -100, os.fsencode(dest), 1) != 0:
            error = ctypes.get_errno()
            raise OSError(error, os.strerror(error), str(dest))
        return
    raise NotImplementedError("No qualified atomic no-replace directory publication for this platform")


def _validate_manifest_structure(
    manifest: Any,
    expected_sha256: str,
    expected_project: str,
) -> dict[str, Any]:
    _validate_digest(expected_sha256, label="expected_sha256")
    if not isinstance(manifest, dict):
        raise ValueError("manifest must be a dict")
    if set(manifest.keys()) != MANIFEST_KEYS:
        raise ValueError(f"manifest keys mismatch: expected {sorted(MANIFEST_KEYS)}")
    if manifest["schema"] != SCHEMA:
        raise ValueError(f"unsupported manifest schema: {manifest['schema']!r}")
    if manifest["project"] != expected_project:
        raise PermissionError(
            f"manifest project {manifest['project']!r} does not match store project {expected_project!r}"
        )
    _validate_digest(manifest["anchor"], label="anchor")

    files = manifest["files"]
    if not isinstance(files, dict) or not files:
        raise ValueError("manifest files must be a non-empty dict")

    _validate_names(files)
    for name, entry in files.items():
        _validate_logical_name(name)
        if not isinstance(entry, dict) or set(entry.keys()) != FILE_ENTRY_KEYS:
            raise ValueError(f"invalid file entry for {name!r}")
        _validate_digest(entry["sha256"], label=f"files[{name!r}].sha256")
        size = entry["size"]
        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            raise ValueError(f"invalid size for {name!r}: {size!r}")

    actual_sha = hashlib.sha256(canonical_json(manifest)).hexdigest()
    if actual_sha != expected_sha256:
        raise ValueError(
            f"manifest digest mismatch: expected {expected_sha256}, got {actual_sha}"
        )
    return manifest


def _check_no_symlink_components(path: Path) -> None:
    reject_all_ancestors(path)


def pack(store: Any, anchor: str, files: dict[str, Path]) -> dict[str, Any]:
    """Pack explicit verified files into ``store`` and return manifest + digest.

    Note: The returned ``sha256`` establishes canonical JSON content integrity
    only; it is not a cryptographic signature.
    """
    _validate_digest(anchor, label="anchor")
    if not isinstance(files, dict) or not files:
        raise ValueError("files must be a non-empty dict mapping logical names to paths")

    _validate_names(files)
    entries: dict[str, dict[str, Any]] = {}
    for logical_name, raw_path in sorted(files.items()):
        clean_name = _validate_logical_name(logical_name)
        src = Path(raw_path)
        if src.is_symlink():
            raise ValueError(f"symlink source rejected: {src}")
        if not src.is_file():
            raise FileNotFoundError(f"source file not found: {src}")
        meta = store.put(src)
        entries[clean_name] = {
            "sha256": _validate_digest(meta["sha256"], label="blob sha256"),
            "size": int(meta["size"]),
        }

    manifest: dict[str, Any] = {
        "schema": SCHEMA,
        "project": store.project,
        "anchor": anchor,
        "files": entries,
    }
    manifest_sha256 = hashlib.sha256(canonical_json(manifest)).hexdigest()
    return {"manifest": manifest, "sha256": manifest_sha256}


def restore(
    store: Any,
    manifest: dict[str, Any],
    expected_sha256: str,
    destination: Path,
) -> dict[str, Any]:
    """Restore a verified manifest into a fresh ``destination`` atomically.

    Validates manifest canonical SHA-256 digest, schema, project scope, and
    portable relative paths, preflights every referenced blob, stages files in
    a same-directory temporary directory, and atomically renames into place.
    Never overwrites preexisting content and leaves no published destination
    on failure or corruption.

    Note: Digest checks establish integrity, not cryptographic authentication.
    """
    _validate_manifest_structure(manifest, expected_sha256, store.project)

    dest = Path(destination)
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(f"destination already exists: {dest}")

    parent = dest.parent
    if not parent.exists():
        raise FileNotFoundError(f"destination parent directory does not exist: {parent}")
    _check_no_symlink_components(parent)

    files: dict[str, dict[str, Any]] = manifest["files"]

    # Preflight every referenced blob before creating staging files.
    for name, entry in sorted(files.items()):
        meta = store.head(entry["sha256"])
        if meta is None:
            raise FileNotFoundError(f"missing blob {entry['sha256']} for {name!r}")
        if meta["size"] != entry["size"]:
            raise ValueError(
                f"blob size mismatch for {name!r}: expected {entry['size']}, got {meta['size']}"
            )

    stage_dir = Path(tempfile.mkdtemp(dir=parent, prefix=".si04-stage-"))
    published = False
    try:
        for name, entry in sorted(files.items()):
            out_path = stage_dir / name
            out_path.parent.mkdir(parents=True, exist_ok=True)
            _check_no_symlink_components(out_path.parent)
            got = store.get(entry["sha256"], out_path)
            if got["sha256"] != entry["sha256"] or got["size"] != entry["size"]:
                raise ValueError(f"restored blob verification mismatch for {name!r}")

        if dest.exists() or dest.is_symlink():
            raise FileExistsError(f"destination already exists: {dest}")
        _publish_directory(stage_dir, dest)
        published = True
    finally:
        if not published and stage_dir.exists():
            shutil.rmtree(stage_dir, ignore_errors=True)

    return {
        "anchor": manifest["anchor"],
        "project": manifest["project"],
        "sha256": expected_sha256,
        "destination": str(dest),
        "files": len(files),
    }
