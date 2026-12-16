from pathlib import Path, PureWindowsPath
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from assetsuploader import catalog, planner
from assetsuploader.settings import Settings


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "work"
        self.project = self.root / "A"
        self.asset = catalog.Asset("veh", "Rabbit")
        self.home = self.asset.source(self.project)
        self.home.mkdir(parents=True)

    def put(self, name, content=b"file"):
        path = self.home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def inspect(self):
        return planner.inspect(self.project, self.asset)

    def test_dynamic_projects_categories_and_favorites(self):
        (self.root / "B/asset-library/ship").mkdir(parents=True)
        (self.root / "C").mkdir()
        (self.project / "asset-library/Archive").mkdir()
        (self.project / "asset-library/discarded").mkdir()
        self.assertEqual(catalog.projects(self.root), (("A", "B"), {}))
        self.assertEqual(catalog.read_catalog(self.project).categories, ("veh",))
        path = self.base / "app/settings.json"
        settings = Settings(path)
        first, alternate, other = (str(planner.unc_path(path)) for path in
                                   ("//example.invalid/initial", "//example.invalid/alternate", "//example.invalid/other"))
        settings.remember(self.root, "A", first)
        settings.remember(self.root, "A", alternate)
        settings.remember(self.root, "B", other)
        restored = Settings(path)
        self.assertEqual(restored.source, str(self.root))
        self.assertEqual(restored.favorites(self.root, "A"), {"current": alternate, "paths": [first, alternate]})
        self.assertEqual(restored.favorites(self.root, "B")["current"], other)

    def test_settings_do_not_write_inside_work_root(self):
        target = self.root / "app/settings.json"
        with self.assertRaises(ValueError):
            Settings(target).remember(self.root)
        self.assertFalse(target.parent.exists())

    def test_paste_duplicates_and_ambiguous_names(self):
        for name in ("prp/Rabbit", "prp/Chair"):
            (self.project / "asset-library" / name).mkdir(parents=True)
        inventory = catalog.read_catalog(self.project)
        chair, repeated, rabbit, unknown = catalog.match_names(" Chair,chair\tRabbit\nUnknown", inventory)
        self.assertEqual((chair.kind, repeated.kind, rabbit.kind, unknown.kind), ("일치", "중복", "동명 후보", "미확인"))
        self.assertEqual({asset.category for asset in rabbit.candidates}, {"prp", "veh"})
        unavailable = catalog.Catalog(inventory.categories, inventory.assets, {"env": "Access denied"})
        self.assertTrue(next(catalog.match_names("Chair", unavailable)).kind.startswith("조회 실패"))

    def test_selection_rules_and_unchanged_originals(self):
        allowed = [
            "models/rigs/Rabbit_rig_a_v003.scene", "models/rigs/Rabbit_rig_b_V003.SCENE",
            "models/rigs/Rabbit_custom_v003.scene", "preview/proxies/notes.txt", "preview/proxies/a/b.png",
            "references/images/ref.jpg", "references/images/v10/sub/c.png",
        ]
        rejected = [
            "models/rigs/Rabbit_rig_a_v0031.scene", "models/rigs/Rabbit_rig_a_v001.scene",
            "models/rigs/Rabbit_v003.alternate", "models/rigs/backup/Rabbit_v003.scene",
            "preview/proxies/a/DiScArDeD/backup.png", "preview/proxies/archive/backup.png",
            "preview/full/wrong.png", "references/images/v01/a.png", "references/images/v09/b.png",
            "references/images/no-export_ref.jpg", "references/images/v10/sub/No-Export.png",
        ]
        originals = {name: self.put(name) for name in allowed + rejected}
        before = {name: (path.stat().st_mtime_ns, path.read_bytes()) for name, path in originals.items()}
        result = self.inspect()
        files = {file.relative.as_posix(): file for group in result.groups for file in group.files}
        self.assertEqual(result.status, "정상")
        self.assertEqual(set(files), set(allowed))
        share = planner.unc_path(r"\\example.invalid\delivery")
        self.assertEqual(planner.destination(share, self.asset, files["references/images/v10/sub/c.png"]),
                         PureWindowsPath(r"\\example.invalid\delivery\veh\Rabbit\references\images\v10\sub\c.png"))
        self.assertEqual(before, {name: (path.stat().st_mtime_ns, path.read_bytes()) for name, path in originals.items()})

    def test_unversioned_image_refresh_and_partial_approval(self):
        self.put("models/rigs/a_v003.scene")
        self.put("preview/proxies/raw.tx")
        partial = self.inspect()
        blocked = planner.Inspection(catalog.Asset("prp", "Other"), (planner.Group(error="Access denied"),) * 3)
        self.assertEqual((partial.status, partial.sur), ("일부 누락", "Proxy만"))
        self.assertEqual(list(planner.included((partial, blocked), ())), [])
        self.assertEqual(list(planner.included((partial, blocked), {self.asset, blocked.asset})), [partial])
        self.put("references/images/sub/d.png")
        completed = self.inspect()
        self.assertEqual(completed.status, "정상")
        self.assertEqual(completed.groups[2].files[0].relative.as_posix(), "references/images/sub/d.png")
        self.assertEqual(list(planner.included((completed,), ())), [completed])

    def test_access_error_stays_blocked_until_reinspection(self):
        self.put("models/rigs/a_v003.scene")
        self.put("preview/proxies/a.png")
        self.put("references/images/ref.jpg")
        original = Path.iterdir

        def deny_image(path):
            if path.name == "images":
                raise PermissionError("Access denied")
            return original(path)

        with patch.object(Path, "iterdir", deny_image):
            blocked = self.inspect()
        self.assertEqual(blocked.status, "검사 보류")
        self.assertEqual(blocked.groups[2].label, "확인 보류")
        self.assertEqual(list(planner.included((blocked,), {self.asset})), [])
        self.assertEqual(self.inspect().status, "정상")

    def test_link_or_junction_is_excluded(self):
        external = self.base / "external"
        external.mkdir()
        (external / "outside.png").write_bytes(b"keep")
        proxy = self.home / "preview/proxies"
        proxy.mkdir(parents=True)
        junction = proxy / "outside"
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            result = subprocess.run(["cmd.exe", "/c", "mklink", "/J", str(junction), str(external)],
                                    capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            junction.symlink_to(external, target_is_directory=True)
        self.addCleanup(self.remove_junction, junction)
        self.assertFalse(self.inspect().groups[1].files)
        self.assertEqual((external / "outside.png").read_bytes(), b"keep")

    @staticmethod
    def remove_junction(path):
        if path.is_symlink():
            path.unlink()
        else:
            path.rmdir()

    def test_destination_validation_is_lexical(self):
        self.assertEqual(str(planner.unc_path("//example.invalid/share/path/")), r"\\example.invalid\share\path")
        for path in (r"C:\share", r"\\example.invalid", r"\\example.invalid\share\..", r"\\?\UNC\example.invalid\share"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                planner.unc_path(path)
