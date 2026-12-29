"""Content-addressed local blob store for SI04 storage-independence pilot.

Python standard library only. This module is a review-only research extension
and does not replace the existing Brain, Catalog/experiment anchor, or Pulse
receipt.

Resumability status: PENDING (not implemented and not qualified).
All transfers stream in bounded chunks to a same-filesystem temporary part and
are published atomically only after full SHA-256 verification. Failed or
interrupted parts are cleaned up rather than resumed.
"""

from __future__ import annotations

import errno
import hashlib
import os
from pathlib import Path
import re
import stat
import tempfile
import unicodedata

_CHUNK_SIZE = 1024 * 1024  # 1 MiB bounded streaming buffer
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_PROJECT_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,127}$")
_RESERVED = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} | {f"{prefix}{n}" for prefix in ("COM", "LPT") for n in "123456789¹²³"}

def validate_portable_segment(part: str) -> str:
    """Reject names that alias or are invalid on Windows/portable filesystems."""
    if (not isinstance(part, str) or not part or part in (".", "..")
            or part[-1] in (" ", ".")
            or any(ord(c) < 32 or c in '<>:"/\\|?*' for c in part)
            or part.split(".")[0].rstrip(" ").upper() in _RESERVED
            or unicodedata.normalize("NFC", part) != part):
        raise ValueError(f"Non-portable path segment: {part!r}")
    return part



class CorruptBlobError(ValueError):
    """Raised when an existing vault blob fails SHA-256 integrity checks."""


def _validate_digest(sha256: str) -> str:
    if not isinstance(sha256, str) or not _DIGEST_RE.fullmatch(sha256):
        raise ValueError(f"Invalid SHA-256 digest: {sha256!r}")
    return sha256


def _validate_project(project: str) -> str:
    if not isinstance(project, str) or not _PROJECT_RE.fullmatch(project):
        raise ValueError(f"Invalid project identifier: {project!r}")
    if ".." in project or "/" in project or "\\" in project:
        raise ValueError(f"Invalid project identifier: {project!r}")
    validate_portable_segment(project)
    return project


def _reject_symlink(path: Path) -> None:
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return
    if stat.S_ISLNK(st.st_mode) or (getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)):
        raise ValueError(f"Symlink or reparse point rejected: {path}")

def reject_all_ancestors(path: Path) -> None:
    # abspath normalizes lexical segments without resolving symlinks. Check the
    # original existing path components too; reject explicit parent traversal.
    if ".." in path.parts:
        raise ValueError(f"Parent traversal rejected: {path}")
    current = Path(os.path.abspath(path))
    for component in reversed((current, *current.parents)):
        _reject_symlink(component)


def _reject_symlink_ancestors(root: Path, target: Path) -> None:
    """Reject symlinks at root and every path segment between root and target."""
    reject_all_ancestors(root)
    try:
        rel = target.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"Path escapes root: {target}") from exc
    current = root
    for part in rel.parts:
        current = current / part
        _reject_symlink(current)


def _hash_stream_and_size(path: Path, chunk_size: int = _CHUNK_SIZE) -> tuple[str, int]:
    digest = hashlib.sha256()
    total = 0
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError(f"Not a regular file: {path}")
        with os.fdopen(fd, "rb", closefd=False) as handle:
            while True:
                chunk = handle.read(chunk_size)
                if not chunk:
                    break
                digest.update(chunk)
                total += len(chunk)
    finally:
        os.close(fd)
    return digest.hexdigest(), total


class LocalBlobStore:
    """Project-scoped, content-addressed SHA-256 local blob store.

    Storage layout under ``root``::

        <root>/<project>/blobs/<sha[:2]>/<sha[2:4]>/<sha>
        <root>/<project>/.tmp/

    Resumability: pending (not implemented/qualified).
    """

    def __init__(self, root: Path | str, project: str) -> None:
        self._project = _validate_project(project)
        root_path = Path(root)
        if "\x00" in str(root_path):
            raise ValueError(f"Invalid root path: {root!r}")

        # Reject symlink redirect on any existing ancestor we touch inside root.
        reject_all_ancestors(root_path)
        if not root_path.is_absolute():
            root_path = Path(os.path.abspath(root_path))
        reject_all_ancestors(root_path)

        self._root = root_path
        self._project_root = self._root / self._project
        self._blobs_dir = self._project_root / "blobs"
        self._tmp_dir = self._project_root / ".tmp"

        for directory in (self._root, self._project_root, self._blobs_dir, self._tmp_dir):
            _reject_symlink_ancestors(self._root, directory)
            directory.mkdir(parents=True, exist_ok=True)
            reject_all_ancestors(directory)
            if not directory.is_dir():
                raise ValueError(f"Expected directory: {directory}")

    @property
    def root(self) -> Path:
        return self._root

    @property
    def project(self) -> str:
        return self._project

    def _blob_path(self, digest: str) -> Path:
        return self._blobs_dir / digest[:2] / digest[2:4] / digest

    def _ensure_shard_dir(self, blob_path: Path) -> None:
        shard_parent = blob_path.parent
        _reject_symlink_ancestors(self._root, blob_path)
        shard_parent.mkdir(parents=True, exist_ok=True)
        _reject_symlink_ancestors(self._root, blob_path)

    def _check_existing_blob(self, blob_path: Path, expected_digest: str) -> tuple[str, int]:
        _reject_symlink_ancestors(self._root, blob_path)
        actual_digest, size = _hash_stream_and_size(blob_path)
        if actual_digest != expected_digest:
            raise CorruptBlobError(
                f"Existing blob {expected_digest} is corrupt (actual {actual_digest})"
            )
        return actual_digest, size

    def put(self, source: Path | str, expected_sha256: str | None = None) -> dict[str, int | str]:
        """Store ``source`` content-addressed by SHA-256.

        Streams in bounded chunks to a same-filesystem temp part and publishes
        atomically without overwriting an existing immutable blob. Concurrent
        duplicate puts converge if the existing blob matches the digest; corrupt
        existing blobs raise ``CorruptBlobError`` and are never replaced.
        """
        if expected_sha256 is not None:
            expected_sha256 = _validate_digest(expected_sha256)

        src_path = Path(source)
        reject_all_ancestors(src_path)

        fd_in = os.open(src_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        tmp_path: Path | None = None
        try:
            st_in = os.fstat(fd_in)
            if not stat.S_ISREG(st_in.st_mode):
                raise ValueError(f"Source is not a regular file: {src_path}")

            _reject_symlink_ancestors(self._root, self._tmp_dir)
            tmp_fd, tmp_name = tempfile.mkstemp(prefix=".part-", dir=self._tmp_dir)
            tmp_path = Path(tmp_name)

            digest = hashlib.sha256()
            size = 0
            try:
                with os.fdopen(fd_in, "rb", closefd=False) as reader, os.fdopen(
                    tmp_fd, "wb", closefd=True
                ) as writer:
                    while True:
                        chunk = reader.read(_CHUNK_SIZE)
                        if not chunk:
                            break
                        digest.update(chunk)
                        writer.write(chunk)
                        size += len(chunk)
                    writer.flush()
                    os.fsync(writer.fileno())
            except BaseException:
                # tmp_fd is closed by fdopen context manager
                raise

            actual_digest = digest.hexdigest()
            if expected_sha256 is not None and actual_digest != expected_sha256:
                raise ValueError(
                    f"Digest mismatch: expected {expected_sha256}, got {actual_digest}"
                )

            blob_path = self._blob_path(actual_digest)
            self._ensure_shard_dir(blob_path)

            try:
                os.link(tmp_path, blob_path)
            except FileExistsError:
                self._check_existing_blob(blob_path, actual_digest)
            except OSError as exc:
                if exc.errno == errno.EEXIST:
                    self._check_existing_blob(blob_path, actual_digest)
                else:
                    raise

            return {"sha256": actual_digest, "size": size}
        finally:
            os.close(fd_in)
            if tmp_path is not None:
                try:
                    os.unlink(tmp_path)
                except FileNotFoundError:
                    pass

    def head(self, sha256: str) -> dict[str, int | str] | None:
        """Return metadata ``{"sha256": hex, "size": int}`` or ``None`` if missing."""
        digest = _validate_digest(sha256)
        blob_path = self._blob_path(digest)
        _reject_symlink_ancestors(self._root, blob_path)
        try:
            st = os.lstat(blob_path)
        except FileNotFoundError:
            return None
        if stat.S_ISLNK(st.st_mode):
            raise ValueError(f"Symlink redirect rejected: {blob_path}")
        if not stat.S_ISREG(st.st_mode):
            raise ValueError(f"Blob path is not a regular file: {blob_path}")
        return {"sha256": digest, "size": st.st_size}

    def verify(self, sha256: str) -> bool:
        """Return ``True`` iff the blob exists and matches ``sha256`` exactly."""
        digest = _validate_digest(sha256)
        blob_path = self._blob_path(digest)
        _reject_symlink_ancestors(self._root, blob_path)
        if not blob_path.exists():
            return False
        actual_digest, _ = _hash_stream_and_size(blob_path)
        return actual_digest == digest

    def list(self) -> list[dict[str, int | str]]:
        """Return sorted list of metadata dicts for all blobs in this project scope."""
        _reject_symlink_ancestors(self._root, self._blobs_dir)
        entries: list[dict[str, int | str]] = []
        for dirpath, dirnames, filenames in os.walk(self._blobs_dir, followlinks=False):
            current = Path(dirpath)
            for name in dirnames:
                _reject_symlink(current / name)
            for name in filenames:
                file_path = current / name
                _reject_symlink(file_path)
                if not _DIGEST_RE.fullmatch(name):
                    continue
                if file_path != self._blob_path(name):
                    continue
                st = os.lstat(file_path)
                if not stat.S_ISREG(st.st_mode):
                    raise ValueError(f"Blob path is not a regular file: {file_path}")
                entries.append({"sha256": name, "size": st.st_size})
        entries.sort(key=lambda item: str(item["sha256"]))
        return entries

    def get(self, sha256: str, destination: Path | str) -> dict[str, int | str]:
        """Copy and verify ``sha256`` into ``destination`` atomically.

        Streams through a same-directory temp file and verifies SHA-256 before
        publication. Refuses to overwrite a different existing destination and
        rejects symlink traversal in the vault or destination path.
        """
        digest = _validate_digest(sha256)
        blob_path = self._blob_path(digest)
        _reject_symlink_ancestors(self._root, blob_path)

        dest_path = Path(destination)
        reject_all_ancestors(dest_path)
        dest_parent = dest_path.parent
        reject_all_ancestors(dest_parent)
        dest_parent.mkdir(parents=True, exist_ok=True)
        reject_all_ancestors(dest_parent)

        fd_in = os.open(blob_path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        tmp_path: Path | None = None
        try:
            st_in = os.fstat(fd_in)
            if not stat.S_ISREG(st_in.st_mode):
                raise ValueError(f"Blob is not a regular file: {blob_path}")

            tmp_fd, tmp_name = tempfile.mkstemp(prefix=".tmp-", dir=dest_parent)
            tmp_path = Path(tmp_name)

            actual = hashlib.sha256()
            size = 0
            with os.fdopen(fd_in, "rb", closefd=False) as reader, os.fdopen(
                tmp_fd, "wb", closefd=True
            ) as writer:
                while True:
                    chunk = reader.read(_CHUNK_SIZE)
                    if not chunk:
                        break
                    actual.update(chunk)
                    writer.write(chunk)
                    size += len(chunk)
                writer.flush()
                os.fsync(writer.fileno())

            actual_digest = actual.hexdigest()
            if actual_digest != digest:
                raise CorruptBlobError(
                    f"Blob {digest} failed integrity check (actual {actual_digest})"
                )

            try:
                os.link(tmp_path, dest_path)
            except FileExistsError:
                _reject_symlink(dest_path)
                existing_digest, existing_size = _hash_stream_and_size(dest_path)
                if existing_digest != digest or existing_size != size:
                    raise FileExistsError(
                        f"Destination already exists with different content: {dest_path}"
                    )
            except OSError as exc:
                if exc.errno == errno.EEXIST:
                    _reject_symlink(dest_path)
                    existing_digest, existing_size = _hash_stream_and_size(dest_path)
                    if existing_digest != digest or existing_size != size:
                        raise FileExistsError(
                            f"Destination already exists with different content: {dest_path}"
                        )
                else:
                    raise

            return {"sha256": digest, "size": size}
        finally:
            os.close(fd_in)
            if tmp_path is not None:
                try:
                    os.unlink(tmp_path)
                except FileNotFoundError:
                    pass
