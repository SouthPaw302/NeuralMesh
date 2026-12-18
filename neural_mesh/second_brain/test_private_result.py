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
