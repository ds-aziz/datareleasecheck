import json
from pathlib import Path
import tempfile
import stat
from types import SimpleNamespace
import unittest

from datareleasecheck.manifest import ManifestError, PathViolation, load_manifest, relative_parts, is_link_or_reparse

class ManifestTests(unittest.TestCase):
    def test_relative_path(self):
        self.assertEqual(relative_parts("dataset/file.csv"), ["dataset", "file.csv"])

    def test_unsafe_paths(self):
        for path in ("../outside.csv", "data/../file.csv", "/etc/passwd", "C:/secret", "C:\\secret",
                     "data//file.csv", "./file.csv", "a/.git/file", "a/.env", "a/id_rsa", "a/NUL.txt",
                     "a/file.", "data\\file.csv", "a/\nfile", "", None):
            with self.subTest(path=path), self.assertRaises(PathViolation):
                relative_parts(path)

    def test_surrogate_path_rejected(self):
        with self.assertRaises(PathViolation):
            relative_parts("bad\ud800.csv")

    def test_windows_reparse_attribute(self):
        info = SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400)
        self.assertTrue(is_link_or_reparse(info))
        self.assertFalse(is_link_or_reparse(SimpleNamespace(st_mode=stat.S_IFREG)))

    def test_config_types(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "manifest.json"
            for value in ([], {"schema_version": True, "datasets": []},
                          {"schema_version": 1, "datasets": {}},
                          {"schema_version": 1, "datasets": [], "scan_directories": "data"}):
                path.write_text(json.dumps(value))
                with self.subTest(value=value), self.assertRaises(ManifestError):
                    load_manifest(path)

    def test_duplicate_keys_and_nonfinite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "manifest.json"
            for value in ('{"schema_version":1,"datasets":[],"datasets":[]}',
                          '{"schema_version":1,"datasets":[],"x":NaN}', "{"):
                path.write_text(value)
                with self.subTest(value=value), self.assertRaises(ManifestError):
                    load_manifest(path)

    def test_manifest_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "manifest.json"
            path.write_bytes(b"x" * (2 * 1024 * 1024 + 1))
            with self.assertRaises(ManifestError):
                load_manifest(path)

    def test_manifest_symlink(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            original = root / "source.json"
            original.write_text('{"schema_version":1,"datasets":[]}')
            target = root / "manifest.json"
            try:
                target.symlink_to(original)
            except (NotImplementedError, OSError):
                self.skipTest("Symbolic links unavailable")
            with self.assertRaises(ManifestError):
                load_manifest(target)
