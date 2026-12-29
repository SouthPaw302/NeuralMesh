"""Stdlib unittest suite for SI04 local_vault.py and manifest.py.

Uses temporary directories and synthetic bytes only. No external packages,
network, real weights, or production paths.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from local_vault import CorruptBlobError, LocalBlobStore
from manifest import SCHEMA, canonical_json, pack, restore


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class TestSI04VaultAndManifest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="si04-test-")
        self.base = Path(self._tmp.name)
        self.vault_root = self.base / "vault"
        self.src_dir = self.base / "src"
        self.src_dir.mkdir()
        self.store = LocalBlobStore(self.vault_root, "proj-alpha")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write_synthetic(self, rel: str, data: bytes) -> Path:
        path = self.src_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def _blob_path(self, store: LocalBlobStore, digest: str) -> Path:
        return store.root / store.project / "blobs" / digest[:2] / digest[2:4] / digest

    def test_round_trip(self) -> None:
        anchor = _sha256_bytes(b"anchor-round-trip")
        f1 = self._write_synthetic("weights/model.npz", b"synthetic-weights-001")
        f2 = self._write_synthetic("meta/result.json", b'{"metric":0.95}')

        packed = pack(
            self.store,
            anchor,
            {"weights/model.npz": f1, "meta/result.json": f2},
        )
        m = packed["manifest"]
        m_sha = packed["sha256"]

        self.assertEqual(m["schema"], SCHEMA)
        self.assertEqual(m["project"], "proj-alpha")
        self.assertEqual(m["anchor"], anchor)
        self.assertEqual(m_sha, _sha256_bytes(canonical_json(m)))

        dest = self.base / "restored"
        receipt = restore(self.store, m, m_sha, dest)
        self.assertEqual(receipt["anchor"], anchor)
        self.assertEqual(receipt["project"], "proj-alpha")
        self.assertEqual(receipt["sha256"], m_sha)
        self.assertEqual(receipt["files"], 2)
        self.assertEqual((dest / "weights/model.npz").read_bytes(), b"synthetic-weights-001")
        self.assertEqual((dest / "meta/result.json").read_bytes(), b'{"metric":0.95}')

    def test_dedup(self) -> None:
        payload = b"identical-synthetic-bytes"
        f1 = self._write_synthetic("a.bin", payload)
        f2 = self._write_synthetic("nested/b.bin", payload)
        anchor = _sha256_bytes(b"anchor-dedup")

        packed = pack(self.store, anchor, {"a.bin": f1, "nested/b.bin": f2})
        blobs = self.store.list()
        self.assertEqual(len(blobs), 1)
        expected_sha = _sha256_bytes(payload)
        self.assertEqual(blobs[0]["sha256"], expected_sha)
        self.assertEqual(blobs[0]["size"], len(payload))
        self.assertEqual(
            packed["manifest"]["files"]["a.bin"]["sha256"],
            packed["manifest"]["files"]["nested/b.bin"]["sha256"],
        )

    def test_wrong_digest_rejected(self) -> None:
        f = self._write_synthetic("data.bin", b"real-bytes")
        wrong_sha = _sha256_bytes(b"different-bytes")
        with self.assertRaises(ValueError):
            self.store.put(f, expected_sha256=wrong_sha)
        self.assertEqual(self.store.list(), [])
        tmp_dir = self.store.root / self.store.project / ".tmp"
        self.assertEqual(list(tmp_dir.iterdir()), [])

    def test_invalid_paths_rejected(self) -> None:
        f = self._write_synthetic("ok.bin", b"ok")
        anchor = _sha256_bytes(b"anchor-paths")
        bad_names = [
            "",
            "/abs/path.bin",
            "../escape.bin",
            "a/../b.bin",
            "a\\b.bin",
            "C:drive.bin",
            "trailing/",
            "./dot.bin",
        ]
        for bad in bad_names:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    pack(self.store, anchor, {bad: f})

        link_path = self.src_dir / "link.bin"
        os.symlink(f, link_path)
        with self.assertRaises(ValueError):
            pack(self.store, anchor, {"link.bin": link_path})

    def test_corrupted_blob(self) -> None:
        payload = b"original-immutable-payload"
        f = self._write_synthetic("model.gguf", payload)
        anchor = _sha256_bytes(b"anchor-corrupt")
        packed = pack(self.store, anchor, {"model.gguf": f})
        blob_sha = packed["manifest"]["files"]["model.gguf"]["sha256"]

        blob_path = self._blob_path(self.store, blob_sha)
        blob_path.write_bytes(b"corrupted-payload-bytes!!!")

        self.assertFalse(self.store.verify(blob_sha))
        with self.assertRaises(CorruptBlobError):
            self.store.put(f)

        dest = self.base / "restored-corrupt"
        with self.assertRaises(CorruptBlobError):
            restore(self.store, packed["manifest"], packed["sha256"], dest)
        self.assertFalse(dest.exists())

    def test_interrupted_or_failed_read_leaves_no_destination(self) -> None:
        payload = b"stream-failure-bytes"
        f = self._write_synthetic("weights.safetensors", payload)
        anchor = _sha256_bytes(b"anchor-fail-read")
        packed = pack(self.store, anchor, {"weights.safetensors": f})

        class _FailingStore:
            project = self.store.project

            def head(self, sha256: str) -> dict[str, int | str] | None:
                return self.store_head(sha256)

            def store_head(self, sha256: str) -> dict[str, int | str] | None:
                return inner.head(sha256)

            def get(self, sha256: str, destination: Path) -> dict[str, int | str]:
                raise OSError("simulated interrupted read")

        inner = self.store
        dest = self.base / "restored-failed"
        with self.assertRaises(OSError):
            restore(_FailingStore(), packed["manifest"], packed["sha256"], dest)
        self.assertFalse(dest.exists())
        leftovers = [p for p in self.base.iterdir() if p.name.startswith(".si04-stage-")]
        self.assertEqual(leftovers, [])

    def test_concurrent_duplicate_writes(self) -> None:
        payload = b"concurrent-write-bytes-" * 1024
        f = self._write_synthetic("shared.npz", payload)
        expected_sha = _sha256_bytes(payload)
        results: list[dict[str, int | str]] = []
        errors: list[BaseException] = []
        lock = threading.Lock()
        barrier = threading.Barrier(4)

        def worker() -> None:
            try:
                barrier.wait()
                res = self.store.put(f, expected_sha256=expected_sha)
                with lock:
                    results.append(res)
            except BaseException as exc:
                with lock:
                    errors.append(exc)

        threads = [threading.Thread(target=worker) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(errors, [])
        self.assertEqual(len(results), 4)
        for res in results:
            self.assertEqual(res, {"sha256": expected_sha, "size": len(payload)})
        self.assertEqual(len(self.store.list()), 1)
        self.assertTrue(self.store.verify(expected_sha))

    def test_scope_isolation(self) -> None:
        other_store = LocalBlobStore(self.vault_root, "proj-beta")
        f = self._write_synthetic("secret.npz", b"alpha-only-bytes")
        anchor = _sha256_bytes(b"anchor-scope")
        packed = pack(self.store, anchor, {"secret.npz": f})
        blob_sha = packed["manifest"]["files"]["secret.npz"]["sha256"]

        self.assertIsNotNone(self.store.head(blob_sha))
        self.assertIsNone(other_store.head(blob_sha))
        self.assertEqual(other_store.list(), [])

        dest = self.base / "restored-beta"
        with self.assertRaises(PermissionError):
            restore(other_store, packed["manifest"], packed["sha256"], dest)
        self.assertFalse(dest.exists())

    def test_wrong_manifest_digest(self) -> None:
        f = self._write_synthetic("item.bin", b"item-bytes")
        anchor = _sha256_bytes(b"anchor-bad-manifest")
        packed = pack(self.store, anchor, {"item.bin": f})
        bad_sha = _sha256_bytes(b"not-the-manifest-digest")

        dest = self.base / "restored-bad-digest"
        with self.assertRaises(ValueError):
            restore(self.store, packed["manifest"], bad_sha, dest)
        self.assertFalse(dest.exists())

        tampered = dict(packed["manifest"])
        tampered["anchor"] = _sha256_bytes(b"tampered-anchor")
        with self.assertRaises(ValueError):
            restore(self.store, tampered, packed["sha256"], dest)
        self.assertFalse(dest.exists())

    def test_restore_existing_destination_refused(self) -> None:
        f = self._write_synthetic("file.bin", b"new-bytes")
        anchor = _sha256_bytes(b"anchor-exists")
        packed = pack(self.store, anchor, {"file.bin": f})

        existing_dir = self.base / "existing-dest"
        existing_dir.mkdir()
        sentinel = existing_dir / "keep.txt"
        sentinel.write_bytes(b"do-not-overwrite")

        with self.assertRaises(FileExistsError):
            restore(self.store, packed["manifest"], packed["sha256"], existing_dir)
        self.assertEqual(sentinel.read_bytes(), b"do-not-overwrite")

        fresh_dest = self.base / "fresh-dest"
        restore(self.store, packed["manifest"], packed["sha256"], fresh_dest)
        self.assertEqual((fresh_dest / "file.bin").read_bytes(), b"new-bytes")

    def test_native_catalog_anchor_fixture(self) -> None:
        """Connect a fixture shaped like catalog.py's Catalog record/anchor."""
        weight_bytes = b"synthetic-catalog-weight"
        result_bytes = canonical_json({"accuracy": 0.99, "status": "ok"})
        weight_file = self._write_synthetic("model.npz", weight_bytes)
        result_file = self._write_synthetic("result.json", result_bytes)

        catalog_manifest = {
            "schema": "NEXUS/EXPERIMENT/1",
            "project": "proj-alpha",
            "spec": {"id": "exp-001", "domain": "si04", "parents": []},
            "files": {
                "model.npz": _sha256_bytes(weight_bytes),
                "result.json": _sha256_bytes(result_bytes),
            },
        }
        anchor = _sha256_bytes(canonical_json(catalog_manifest))
        catalog_record = {
            "anchor": anchor,
            "source": "proj-alpha",
            "job": "exp-001",
            "manifest": catalog_manifest,
            "weights": ["model.npz"],
            "activation": "review-only",
        }

        packed = pack(
            self.store,
            catalog_record["anchor"],
            {"model.npz": weight_file, "result.json": result_file},
        )
        self.assertEqual(packed["manifest"]["anchor"], anchor)
        self.assertEqual(packed["manifest"]["project"], catalog_record["source"])

        dest = self.base / "catalog-restored"
        restore(self.store, packed["manifest"], packed["sha256"], dest)
        self.assertEqual((dest / "model.npz").read_bytes(), weight_bytes)
        self.assertEqual((dest / "result.json").read_bytes(), result_bytes)


if __name__ == "__main__":
    unittest.main()
