from dataclasses import asdict
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from assetsuploader import catalog, comparison, planner
from assetsuploader.layout import DEMO_LAYOUT, load_layout, read_layout


class LayoutTests(unittest.TestCase):
    def test_public_example_matches_defaults(self):
        example = Path(__file__).resolve().parents[1] / "layout.example.json"
        self.assertEqual(read_layout(example), DEMO_LAYOUT)

    def test_custom_layout_is_used_for_catalog_preview_and_comparison(self):
        with TemporaryDirectory() as directory:
            base = Path(directory)
            profile = base / "test-profile.json"
            profile.write_text(json.dumps({
                "catalog_folder": "samples", "rig_folder": "alternate/setup", "proxy_folder": "alternate/cache",
                "image_folder": "alternate/art", "rig_extension": ".model", "rig_version": "v008",
                "image_exclude_fragment": "ignore-me", "excluded_folders": ["backup"],
            }), encoding="utf-8")
            layout = read_layout(profile)
            project = base / "work" / "Demo"
            target = base / "delivery"
            target.mkdir()
            asset = catalog.Asset("objects", "Sample")
            home = asset.source(project, layout)
            for name in ("alternate/setup/test_v008.model", "alternate/cache/light.bin", "alternate/art/cover.png",
                         "alternate/setup/test_v0081.model", "alternate/art/Ignore-Me.png", "alternate/cache/backup/old.bin"):
                file = home / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(b"fixture")
            self.assertEqual(catalog.projects(project.parent, layout), (("Demo",), {}))
            self.assertEqual(catalog.read_catalog(project, layout).assets, (asset,))
            result = planner.inspect(project, asset, layout)
            self.assertEqual([len(group.files) for group in result.groups], [1, 1, 1])
            destination = comparison.compare(project, target, (result,), layout)[0]
            self.assertEqual(destination.counts, {comparison.Status.MISSING: 3})

    def test_layout_rejects_paths_outside_asset(self):
        fields = asdict(DEMO_LAYOUT)
        fields.update(catalog_folder="asset-library", proxy_folder="preview/proxies", image_folder="references/images",
                      excluded_folders=["archive"])
        with TemporaryDirectory() as directory:
            profile = Path(directory) / "test-profile.json"
            for folder in ("../other", "/absolute", "C:/elsewhere", "a/../b"):
                with self.subTest(folder=folder), self.assertRaises(ValueError):
                    profile.write_text(json.dumps({**fields, "rig_folder": folder}), encoding="utf-8")
                    read_layout(profile)

    def test_checkout_exe_can_use_a_local_profile_without_bundling_it(self):
        example = Path(__file__).resolve().parents[1] / "layout.example.json"
        with TemporaryDirectory() as directory:
            checkout = Path(directory) / "checkout"
            package = checkout / "dist" / "AssetsUploader"
            package.mkdir(parents=True)
            profile = checkout / "layout.local.json"
            data = json.loads(example.read_text(encoding="utf-8"))
            profile.write_text(json.dumps({**data, "catalog_folder": "team-local"}), encoding="utf-8")
            settings_path = Path(directory) / "app-data" / "settings.json"
            with patch.object(sys, "frozen", True, create=True), patch.object(sys, "executable", str(package / "AssetsUploader.exe")):
                self.assertEqual(load_layout(None, settings_path), DEMO_LAYOUT)
                (checkout / "layout.example.json").write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
                (checkout / "AssetsUploader.bat").touch()
                self.assertEqual(load_layout(None, settings_path).catalog_folder, "team-local")
                self.assertEqual(load_layout(example, settings_path), DEMO_LAYOUT)
                self.assertFalse((package / profile.name).exists())
