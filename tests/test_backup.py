"""Tests for the versioned backup envelope and integrity verifier."""
import copy
import unittest

from dragon.backup import BackupError, build_backup, verify_backup


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.state = {
            "schema_version": 1,
            "incidents": [{"id": "incident-1", "title": "Synthetic exercise"}],
            "resources": [],
            "tasks": [],
            "activity": [],
        }

    def test_backup_round_trip_preserves_data(self):
        document = build_backup(self.state)
        self.assertEqual(verify_backup(document), self.state)
        self.assertEqual(document["checksum_algorithm"], "sha256")
        self.assertEqual(len(document["checksum"]), 64)

    def test_checksum_rejects_modified_data(self):
        document = build_backup(self.state)
        tampered = copy.deepcopy(document)
        tampered["data"]["incidents"][0]["title"] = "Modified"
        with self.assertRaisesRegex(BackupError, "checksum verification failed"):
            verify_backup(tampered)

    def test_rejects_non_hexadecimal_checksum(self):
        document = build_backup(self.state)
        document["checksum"] = "é" * 64
        with self.assertRaisesRegex(BackupError, "checksum is invalid"):
            verify_backup(document)

    def test_rejects_unsupported_format_and_version(self):
        document = build_backup(self.state)
        unsupported_format = copy.deepcopy(document)
        unsupported_format["format"] = "other"
        with self.assertRaisesRegex(BackupError, "Unsupported backup format"):
            verify_backup(unsupported_format)

        unsupported_version = copy.deepcopy(document)
        unsupported_version["format_version"] = 2
        with self.assertRaisesRegex(BackupError, "Unsupported backup format version"):
            verify_backup(unsupported_version)

    def test_rejects_non_finite_json_values(self):
        invalid_state = {"value": float("nan")}
        with self.assertRaises(BackupError):
            build_backup(invalid_state)


if __name__ == "__main__":
    unittest.main()
