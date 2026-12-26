import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from datareleasecheck.cli import main

ROOT = Path(__file__).resolve().parents[1]

class CliTests(unittest.TestCase):
    def run_cli(self, *args, cwd=ROOT):
        return subprocess.run([sys.executable, "-m", "datareleasecheck", *map(str, args)],
                              cwd=cwd, text=True, capture_output=True, timeout=20)

    def test_positive(self):
        out = self.run_cli("check", ROOT / "examples/release-manifest.json")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("PASS", out.stdout)

    def test_negative(self):
        out = self.run_cli("check", ROOT / "examples/invalid-manifest.json", "--format", "json")
        self.assertEqual(out.returncode, 1)
        report = json.loads(out.stdout)
        self.assertEqual({issue["code"] for issue in report["findings"]},
                         {"LICENSE_REVIEW_REQUIRED", "ATTRIBUTION_REQUIRED",
                          "SHA256_MISMATCH", "CSV_ROWS_MISMATCH"})

    def test_init_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            name = Path(folder) / "release.json"
            first = self.run_cli("init", name)
            self.assertEqual(first.returncode, 0, first.stderr)
            before = name.read_bytes()
            second = self.run_cli("init", name)
            self.assertEqual(second.returncode, 2)
            self.assertEqual(name.read_bytes(), before)

    def test_invalid_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            name = Path(folder) / "bad.json"
            name.write_text("{")
            out = self.run_cli("check", name, "--format", "json")
            self.assertEqual(out.returncode, 2)
            self.assertEqual(json.loads(out.stdout)["findings"][0]["code"], "MANIFEST_INVALID")

    def test_missing_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            out = self.run_cli("check", Path(folder) / "missing.json")
            self.assertEqual(out.returncode, 2)

    def test_version(self):
        self.assertEqual(self.run_cli("--version").stdout.strip(), "0.1.1")

    def test_unexpected_error_is_generic_and_status_two(self):
        output = io.StringIO()
        with patch("datareleasecheck.cli.check_manifest", side_effect=RuntimeError("secret details")), contextlib.redirect_stdout(output):
            self.assertEqual(main(["check", "manifest.json", "--format", "json"]), 2)
        self.assertNotIn("secret details", output.getvalue())
        self.assertEqual(json.loads(output.getvalue())["findings"][0]["code"], "CHECK_FAILED")
