import copy
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from datareleasecheck.checks import check_manifest

class ChecksTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "release.json"
        self.pathfile = self.root / "data.csv"
        self.pathfile.write_bytes(b"id,title\r\n1,\"a\nb\"\r\n2,c\r\n")
        self.manifest = {"schema_version": 1, "datasets": [{
            "id": "demo", "version": "2026-01-01", "source_url": "https://example.org/data",
            "license": "CC0-1.0", "attribution": "Fixture creator",
            "files": [{"path": "data.csv", "sha256": hashlib.sha256(self.pathfile.read_bytes()).hexdigest(),
                       "csv_rows": 2}]
        }]}
        self.dataset = self.manifest["datasets"][0]
        self.asset = self.dataset["files"][0]

    def check(self):
        self.path.write_text(json.dumps(self.manifest))
        return check_manifest(self.path)

    def codes(self):
        return {issue.code for issue in self.check().findings}

    def assert_errors(self, *codes):
        report = self.check()
        self.assertEqual(report.exit_code, 1)
        self.assertEqual({(issue.code, issue.severity) for issue in report.findings},
                         {(code, "error") for code in codes})

    def test_valid_and_csv_multiline(self):
        report = self.check()
        self.assertEqual(report.exit_code, 0)
        self.assertEqual(report.checked_files, 1)

    def test_size_bytes_match(self):
        self.asset["size_bytes"] = len(self.pathfile.read_bytes())
        self.assertEqual(self.check().exit_code, 0)

    def test_size_bytes_mismatch(self):
        self.asset["size_bytes"] = len(self.pathfile.read_bytes()) + 1
        self.assert_errors("SIZE_BYTES_MISMATCH")

    def test_size_bytes_invalid(self):
        for value in (True, -1, "12", None, 1.0):
            with self.subTest(value=value):
                self.asset["size_bytes"] = value
                self.assert_errors("SIZE_BYTES_INVALID")

    def test_size_bytes_zero(self):
        self.pathfile.write_bytes(b"")
        self.asset["sha256"] = hashlib.sha256(b"").hexdigest()
        self.asset["size_bytes"] = 0
        self.asset.pop("csv_rows")
        self.assertEqual(self.check().exit_code, 0)

    def test_size_bytes_does_not_replace_checksum(self):
        self.asset["size_bytes"] = self.pathfile.stat().st_size
        self.asset["sha256"] = "0" * 64
        self.assert_errors("SHA256_MISMATCH")

    def test_size_and_hash_use_same_opened_stream(self):
        content = b"replacement content"
        self.asset.pop("csv_rows")
        self.asset["size_bytes"] = len(content)
        self.asset["sha256"] = hashlib.sha256(content).hexdigest()
        with patch("datareleasecheck.checks.open_asset", return_value=io.BytesIO(content)) as opened:
            self.assertEqual(self.check().exit_code, 0)
            opened.assert_called_once()

    def test_size_and_checksum_mismatches_both_reported(self):
        self.asset["size_bytes"] = 0
        self.asset["sha256"] = "0" * 64
        self.assert_errors("SIZE_BYTES_MISMATCH", "SHA256_MISMATCH")

    def test_size_checked_with_invalid_checksum(self):
        self.asset["size_bytes"] = 0
        self.asset["sha256"] = "invalid"
        self.assert_errors("SIZE_BYTES_MISMATCH", "SHA256_REQUIRED")

    def test_failed_measure_does_not_suppress_csv_check(self):
        self.asset["size_bytes"] = 0
        self.asset["csv_rows"] = 3
        with patch("datareleasecheck.checks._measure", side_effect=OSError):
            self.assert_errors("FILE_READ_FAILED", "CSV_ROWS_MISMATCH")

    def test_checksum_mismatch(self):
        self.asset["sha256"] = "a" * 64
        self.assertIn("SHA256_MISMATCH", self.codes())

    def test_uppercase_checksum(self):
        self.asset["sha256"] = self.asset["sha256"].upper()
        self.assertEqual(self.check().exit_code, 0)

    def test_invalid_checksum(self):
        self.asset["sha256"] = "invalid"
        self.assertIn("SHA256_REQUIRED", self.codes())

    def test_metadata_missing(self):
        self.dataset["license"] = "unknown"
        self.dataset["attribution"] = ""
        self.dataset["version"] = "TBD"
        self.dataset["source_url"] = "file:///tmp/file.csv"
        self.assertEqual(self.codes(), {"LICENSE_REVIEW_REQUIRED", "ATTRIBUTION_REQUIRED",
                                       "VERSION_REQUIRED", "SOURCE_URL_INVALID"})

    def test_source_credentials_rejected_and_never_printed(self):
        self.dataset["source_url"] = "https://secret-user:secret-pass@example.org"
        report = self.check()
        self.assertEqual(report.exit_code, 1)
        self.assertNotIn("secret-pass", report.render("json"))
        self.assertIn("SOURCE_URL_INVALID", report.render("text"))

    def test_source_invalid_port_and_backslash(self):
        for url in ("https://example.org:bad/data", "https://example.org:99999/data",
                    "https://example.org\\data"):
            self.dataset["source_url"] = url
            with self.subTest(url=url):
                self.assertIn("SOURCE_URL_INVALID", self.codes())

    def test_no_network(self):
        with patch("socket.create_connection", side_effect=AssertionError("unexpected connection")), \
             patch("urllib.request.urlopen", side_effect=AssertionError("unexpected fetch")):
            self.assertEqual(self.check().exit_code, 0)

    def test_duplicate_dataset(self):
        self.manifest["datasets"].append(copy.deepcopy(self.dataset))
        self.assertIn("DATASET_ID_DUPLICATE", self.codes())
        self.assertIn("FILE_DUPLICATE", self.codes())

    def test_file_missing(self):
        self.asset["path"] = "missing.csv"
        self.assertIn("FILE_MISSING", self.codes())

    def test_traversal_rejected_before_read(self):
        self.asset["path"] = "../outside.csv"
        with patch("datareleasecheck.checks.open_asset", side_effect=AssertionError("unsafe read")):
            self.assertIn("FILE_PATH_UNSAFE", self.codes())

    def test_hidden_path_rejected(self):
        self.asset["path"] = ".env"
        self.assertIn("FILE_PATH_UNSAFE", self.codes())

    def test_symlink_file_rejected(self):
        (self.root / "secret.txt").write_text("secret")
        try:
            (self.root / "link.csv").symlink_to("secret.txt")
        except (NotImplementedError, OSError):
            self.skipTest("Symbolic links unavailable")
        self.asset["path"] = "link.csv"
        with patch("datareleasecheck.checks.open_asset", side_effect=AssertionError("unsafe read")):
            self.assertIn("FILE_PATH_UNSAFE", self.codes())

    def test_symlink_directory_rejected(self):
        (self.root / "real").mkdir()
        (self.root / "real" / "file.csv").write_text("data")
        try:
            (self.root / "alias").symlink_to("real", target_is_directory=True)
        except (NotImplementedError, OSError):
            self.skipTest("Symbolic links unavailable")
        self.asset["path"] = "alias/file.csv"
        self.assertIn("FILE_PATH_UNSAFE", self.codes())

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO unavailable")
    def test_fifo_rejected(self):
        os.mkfifo(self.root / "pipe.csv")
        self.asset["path"] = "pipe.csv"
        self.assertIn("FILE_PATH_UNSAFE", self.codes())

    def test_csv_mismatch(self):
        self.asset["csv_rows"] = 3
        self.assertIn("CSV_ROWS_MISMATCH", self.codes())

    def test_csv_headerless(self):
        self.asset["csv_rows"] = 3
        self.asset["csv_header"] = False
        self.assertEqual(self.check().exit_code, 0)

    def test_invalid_count_types(self):
        self.asset["csv_rows"] = True
        self.asset["csv_header"] = "true"
        self.assertEqual(self.codes(), {"CSV_ROWS_INVALID", "CSV_HEADER_INVALID"})

    def test_csv_bad_encoding(self):
        self.pathfile.write_bytes(b"col\n\xff")
        self.asset["sha256"] = hashlib.sha256(self.pathfile.read_bytes()).hexdigest()
        self.assertIn("CSV_READ_FAILED", self.codes())

    def test_csv_non_csv(self):
        self.pathfile.rename(self.root / "data.json")
        self.asset["path"] = "data.json"
        self.assertIn("CSV_EXTENSION_REQUIRED", self.codes())

    def test_scan_opt_in_only(self):
        data = self.root / "data"
        data.mkdir()
        with (data / "large.csv").open("wb") as stream:
            stream.truncate(11 * 1024 * 1024)
        self.assertNotIn("UNDECLARED_LARGE_DATA_FILE", self.codes())
        self.manifest["scan_directories"] = ["data"]
        report = self.check()
        self.assertIn("UNDECLARED_LARGE_DATA_FILE", {issue.code for issue in report.findings})
        self.assertEqual(report.exit_code, 0)

    def test_scan_distinct_case_paths(self):
        data = self.root / "data"
        data.mkdir()
        (data / "Foo.csv").write_bytes(self.pathfile.read_bytes())
        if (data / "foo.csv").exists():
            self.skipTest("Case-insensitive filesystem")
        with (data / "foo.csv").open("wb") as stream:
            stream.truncate(11 * 1024 * 1024)
        self.asset["path"] = "data/Foo.csv"
        self.manifest["scan_directories"] = ["data"]
        self.assertIn("UNDECLARED_LARGE_DATA_FILE", self.codes())

    def test_scan_traversal(self):
        self.manifest["scan_directories"] = [".."]
        self.assertIn("SCAN_PATH_UNSAFE", self.codes())

    def test_scan_ignores_hidden_and_symlink(self):
        data = self.root / "data"
        data.mkdir()
        with (data / ".secret.csv").open("wb") as stream:
            stream.truncate(11 * 1024 * 1024)
        outside = self.root / "elsewhere"
        outside.mkdir()
        with (outside / "large.csv").open("wb") as stream:
            stream.truncate(11 * 1024 * 1024)
        try:
            (data / "link").symlink_to(outside, target_is_directory=True)
        except (NotImplementedError, OSError):
            self.skipTest("Symbolic links unavailable")
        self.manifest["scan_directories"] = ["data"]
        self.assertNotIn("UNDECLARED_LARGE_DATA_FILE", self.codes())

    def test_empty_datasets(self):
        self.manifest["datasets"] = []
        self.assertIn("DATASETS_EMPTY", self.codes())

    def test_json_report_deterministic(self):
        self.asset["sha256"] = "0" * 64
        self.dataset["license"] = "unknown"
        first, second = self.check().render("json"), self.check().render("json")
        self.assertEqual(first, second)
        self.assertIn('"exit_code": 1', first)
