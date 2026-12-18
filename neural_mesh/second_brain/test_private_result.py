import unittest
from unittest.mock import Mock, patch

from . import private_result as writer


class WriterTests(unittest.TestCase):
    def test_public_or_extra_grant_is_rejected(self):
        grants = [{"type": "user", "role": "owner", "emailAddress": "owner@example.test"},
                  {"type": "user", "role": "writer", "emailAddress": writer.WRITER}]
        with patch.object(writer, "OWNER_HASH", writer.digest(b"owner@example.test")):
            writer.check_access({"permissions": grants, "trashed": False})
            for bad in (grants[:1], grants + [{"type": "anyone", "role": "reader"}]):
                with self.assertRaises(ValueError):
                    writer.check_access({"permissions": bad, "trashed": False})

    def test_scope_id_and_size_checked_before_drive_access(self):
        session = Mock()
        for request, project, data in [("a"*32, "Other", {}), ("invalid", "NeuralMesh", {}),
                                       ("a"*32, "NeuralMesh", "x"*16384)]:
            with self.assertRaises(ValueError):
                writer.write_result(session, request, project, data)
        session.get.assert_not_called()

    def test_private_payload_requires_rejection_of_stale_tag(self):
        session = Mock()
        pending = b"pending"
        import hashlib
        session.get.return_value.json.return_value = {
            "id": "slot", "etag": '"current"', "version": "7",
            "md5Checksum": hashlib.md5(pending, usedforsecurity=False).hexdigest()}
        session.put.return_value.status_code = 200
        with self.assertRaises(ValueError):
            writer.conditional_private_upload(session, "slot", {"version": "7"}, pending, b"private")
        self.assertEqual(session.put.call_count, 1)
        self.assertEqual(session.put.call_args.kwargs["data"], pending)
        session.put.reset_mock()
        session.put.return_value.status_code = 412
        writer.conditional_private_upload(session, "slot", {"version": "7"}, pending, b"private")
        self.assertEqual(session.put.call_args.kwargs["headers"]["If-Match"], '"current"')
