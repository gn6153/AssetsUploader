import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from assetsuploader import catalog, comparison, planner


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        self.project = base / "source" / "A"
        self.target = base / "destination"
        self.target.mkdir()
        self.asset = catalog.Asset("characters", "Rabbit")
        self.source_home = self.asset.source(self.project)
        self.target_home = self.target / self.asset.category / self.asset.name

    @staticmethod
    def put(home, name, content, time):
        path = home / "references/images" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        os.utime(path, ns=(time, time))
        return path

    def run_comparison(self, inspection=None):
        inspection = inspection or planner.inspect(self.project, self.asset)
        return comparison.compare(self.project, self.target, (inspection,))[0]

    def test_all_comparison_statuses_and_read_only_snapshot(self):
        first, second = 1_730_000_000_000_000_000, 1_730_000_120_000_000_000
        examples = {
            "same.dat": (b"same", first, b"same", second, comparison.Status.SAME),
            "absent.dat": (b"new", first, None, None, comparison.Status.MISSING),
            "source.dat": (b"new", second, b"old", first, comparison.Status.SOURCE_NEWER),
            "destination.dat": (b"old", first, b"new!", second, comparison.Status.TARGET_NEWER),
            "different.dat": (b"left", first, b"rite", first, comparison.Status.DIFFERENT),
        }
        paths = []
        for name, (source, source_time, target, target_time, _) in examples.items():
            paths.append(self.put(self.source_home, name, source, source_time))
            if target is not None:
                paths.append(self.put(self.target_home, name, target, target_time))
        paths.append(self.put(self.target_home, "only-in-target.dat", b"keep", first))
        snapshot = {path: (path.stat().st_mtime_ns, path.read_bytes()) for path in paths}
        result = self.run_comparison()
        self.assertEqual({item.file.relative.name: item.status for item in result.files},
                         {name: case[-1] for name, case in examples.items()})
        self.assertEqual(snapshot, {path: (path.stat().st_mtime_ns, path.read_bytes()) for path in paths})
        self.assertFalse((self.target_home / "references/images/absent.dat").exists())
        self.assertIn("characters / Rabbit", comparison.update_candidates((result,)))
        self.assertNotIn(str(self.target), comparison.update_candidates((result,)))

    def test_source_changed_since_preview_is_held(self):
        first, second = 1_730_000_000_000_000_000, 1_730_000_120_000_000_000
        self.put(self.source_home, "img.png", b"old", first)
        original = planner.inspect(self.project, self.asset)
        self.put(self.source_home, "img.png", b"new", second)
        result = self.run_comparison(original)
        self.assertEqual(result.files[0].status, comparison.Status.BLOCKED)
        self.assertFalse(comparison.update_candidates((result,)))

    def test_unavailable_share_and_inaccessible_file_are_not_missing(self):
        self.put(self.source_home, "img.png", b"file", 1_730_000_000_000_000_000)
        read = comparison.snapshot

        def blocked(path):
            if path.is_relative_to(self.target):
                raise PermissionError("access denied")
            return read(path)

        with patch.object(comparison, "snapshot", blocked):
            result = self.run_comparison()
        self.assertEqual(result.files[0].status, comparison.Status.BLOCKED)
        self.assertIn("access denied", result.files[0].note)
        self.target.rmdir()
        with self.assertRaises(FileNotFoundError):
            self.run_comparison()

    def test_all_files_missing_under_accessible_target(self):
        self.put(self.source_home, "img.png", b"file", 1_730_000_000_000_000_000)
        result = self.run_comparison()
        self.assertEqual(result.files[0].status, comparison.Status.MISSING)
        self.assertEqual(list(self.target.iterdir()), [])
