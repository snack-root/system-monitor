import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch

from app.disk_scan import ScanCancelled, scan_directory


class DiskScanTests(unittest.TestCase):
    def test_nested_totals_and_empty_folder(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "nested" / "empty").mkdir(parents=True)
            (root / "direct.bin").write_bytes(b"x" * 7)
            (root / "nested" / "child.bin").write_bytes(b"x" * 13)
            result = scan_directory(directory, Event())
            self.assertEqual((result.root.size, result.root.files, result.root.direct_size), (20, 2, 7))
            child = result.root.children[0]
            self.assertIs(result.folders[str(root / "nested")], child)
            self.assertEqual(len(result.folders), 3)
            self.assertEqual((child.size, child.files), (13, 1))
            self.assertEqual(child.children[0].size, 0)
            self.assertEqual(result.largest_files[0][0], 13)
            self.assertEqual(result.errors, 0)

    def test_top_files_are_bounded_and_sorted_numerically(self):
        with TemporaryDirectory() as directory:
            for size in range(65):
                (Path(directory) / f"{size}.bin").write_bytes(b"x" * size)
            result = scan_directory(directory, Event())
            self.assertEqual(result.root.files, 65)
            self.assertEqual(result.root.size, sum(range(65)))
            self.assertEqual([size for size, _ in result.largest_files], list(range(64, 14, -1)))

    def test_cancel_does_not_return_partial_result(self):
        with TemporaryDirectory() as directory:
            cancel = Event()
            cancel.set()
            with self.assertRaises(ScanCancelled):
                scan_directory(directory, cancel)

    def test_missing_root_raises(self):
        with TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                scan_directory(str(Path(directory) / "missing"), Event())

    def test_unreadable_subfolder_is_reported(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            blocked = root / "blocked"
            blocked.mkdir()
            (root / "readable.bin").write_bytes(b"abc")
            original_scandir = os.scandir

            def scandir(path):
                if os.fspath(path) == str(blocked):
                    raise PermissionError("Access denied")
                return original_scandir(path)

            with patch("app.disk_scan.os.scandir", side_effect=scandir):
                result = scan_directory(directory, Event())
            self.assertEqual(result.errors, 1)
            self.assertEqual((result.root.size, result.root.files), (3, 1))

    def test_windows_junction_is_skipped(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "junction").mkdir()
            (root / "junction" / "outside.bin").write_bytes(b"not counted")
            original_scandir = os.scandir

            class ReparseEntry:
                def stat(self, **kwargs):
                    class Info:
                        st_mode = 0
                        st_file_attributes = 0x400
                    return Info()

            class Entries:
                def __enter__(self):
                    return iter([ReparseEntry()])

                def __exit__(self, *args):
                    pass

            def scandir(path):
                return Entries() if path == directory else original_scandir(path)

            with patch("app.disk_scan.os.scandir", side_effect=scandir):
                result = scan_directory(directory, Event())
            self.assertEqual(result.skipped_links, 1)
            self.assertEqual(result.root.size, 0)
            self.assertEqual(result.root.children, [])


if __name__ == "__main__":
    unittest.main()
