from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tkinter as tk
import unittest

from assetsuploader import catalog, planner, ui
from assetsuploader.settings import Settings


def build_demo(root):
    """Demo project: flags are r(ig), p(roxy), i(mage) files that exist."""
    spec = {"characters": {"Rabbit": "rpi", "Turtle": "rp", "Wolf": ""}, "props": {"Chair": "rpi"}, "sets": {"Forest": "ri"}}
    for category, assets in spec.items():
        for name, flags in assets.items():
            home = root / "DemoProject" / "asset-library" / category / name
            home.mkdir(parents=True)
            for flag, folder, file in (("r", "models/rigs", f"{name}_rig_v003.scene"), ("p", "preview/proxies", "p.png"),
                                       ("i", "references/images", "ref.png")):
                if flag in flags:
                    (home / folder).mkdir(parents=True)
                    (home / folder / file).write_bytes(b"data")


class ScreenTests(unittest.TestCase):
    def open_app(self, root):
        base = Path(self.temp.name)
        self.window = tk.Tk()
        self.addCleanup(self.window.destroy)
        self.window.geometry("1200x760+10+10")
        self.app = ui.App(self.window, Settings(base / "app" / "settings.json"), root)
        self.settle()
        self.assertEqual(self.app.project, "", "setting the root must not read any project")
        self.app.project_entry.set("DemoProject")
        self.app.change_project(None)
        self.settle()
        return self.app

    def settle(self):
        deadline = time.time() + 10
        self.window.update()
        while self.app.busy and time.time() < deadline:
            self.window.update()
            time.sleep(0.01)
        for _ in range(5):
            self.window.update()

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "work"
        build_demo(self.root)

    def pick(self, *names):
        self.app.change_picks([asset for asset in self.app.catalog.assets if asset.name in names], True)
        self.settle()

    def test_cells_and_sizes(self):
        found = planner.Group((planner.Candidate(Path("a"), 1, 1, (1, 1)),))
        empty, held = planner.Group(), planner.Group(error="denied")
        asset = catalog.Asset("props", "Chair")
        self.assertEqual([ui.group_cell(group) for group in (found, empty, held)], ["✓", "—", "보류"])
        self.assertEqual(ui.status_cell(planner.Inspection(asset, (found, found, found))), "● 정상")
        self.assertEqual(ui.status_cell(planner.Inspection(asset, (found, empty, empty))), "● 일부 비어 있음 (Proxy 대상 파일 없음, Image 대상 파일 없음)")
        self.assertEqual(ui.status_cell(planner.Inspection(asset, (empty, empty, empty))), "● 전송 불가 · 전송할 파일 없음")
        self.assertEqual([ui.size_text(value) for value in (0, 1536, 5 * 1024 ** 2)], ["0 B", "1.5 KB", "5.0 MB"])

    def test_sidebar_filters_assets_and_keeps_rows_in_place(self):
        app = self.open_app(self.root)
        tree = app.category_tree
        rows = {category: row for row, category in app.sidebar_rows.items()}
        self.assertEqual(list(rows), ["전체 구분", "characters", "props", "sets"])
        self.assertEqual([tree.set(row, "count") for row in tree.get_children()], ["5", "3", "1", "1"])
        tree.selection_set(rows["characters"])
        self.settle()
        self.assertEqual({asset.category for asset in app.visible_assets()}, {"characters"})
        self.assertEqual(len(app.catalog_tree.get_children()), 3)
        self.assertEqual(tuple(app.sidebar_rows), tuple(rows.values()), "choosing a category must not rebuild the list")

    def test_status_tabs_filter_the_transfer_list(self):
        app = self.open_app(self.root)
        self.pick("Rabbit", "Turtle", "Wolf", "Forest")
        labels = lambda: [tab.winfo_children()[0].cget("text") for tab in app.queue_filters.winfo_children()]
        self.assertEqual(labels(), ["전체 4", "정상 1", "일부 비어 있음 2", "전송 불가 1"])
        app.queue_filters.winfo_children()[2].winfo_children()[0].event_generate("<Button-1>")
        self.settle()
        self.assertEqual({asset.name for asset in app.queue_rows.values()}, {"Turtle", "Forest"})
        app.change_picks(tuple(asset for asset in app.picked if asset.name in {"Turtle", "Forest"}), False)
        self.settle()
        self.assertEqual(app.queue_filter.get(), "전체", "a filter with no rows left falls back to all")

    def test_remove_column_removes_only_that_row(self):
        app = self.open_app(self.root)
        self.pick("Rabbit", "Chair")
        first = app.queue_tree.get_children()[0]
        removed = app.queue_rows[first]
        x, y, width, height = app.queue_tree.bbox(first, "#7")
        app.queue_tree.event_generate("<Button-1>", x=x + width // 2, y=y + height // 2)
        self.settle()
        self.assertNotIn(removed, app.picked)
        self.assertEqual(len(app.picked), 1)
        row = app.queue_tree.get_children()[0]
        x, y, width, height = app.queue_tree.bbox(row, "#2")
        app.queue_tree.event_generate("<Button-1>", x=x + 4, y=y + height // 2)
        self.settle()
        self.assertEqual(len(app.picked), 1, "clicking another column keeps the row")

    def test_root_lists_projects_only_until_one_is_chosen(self):
        base = Path(self.temp.name)
        self.window = tk.Tk()
        self.addCleanup(self.window.destroy)
        self.app = ui.App(self.window, Settings(base / "app" / "settings.json"), self.root)
        self.settle()
        self.assertEqual((self.app.project, self.app.catalog.assets), ("", ()))
        self.assertIn("프로젝트를 선택", self.app.status.get())

    def test_many_picks_are_not_inspected_until_asked(self):
        app = self.open_app(self.root)
        original = ui.LAZY_INSPECTION
        self.addCleanup(setattr, ui, "LAZY_INSPECTION", original)
        ui.LAZY_INSPECTION = 2
        app.change_picks(list(app.catalog.assets), True)
        self.settle()
        self.assertTrue(app.picked and all(result is None for result in app.picked.values()))
        self.assertEqual(str(app.inspect_button.cget("state")), "normal")
        app.inspect_pending()
        self.settle()
        self.assertTrue(all(result is not None for result in app.picked.values()))

    def test_detail_text_names_missing_folder(self):
        app = self.open_app(self.root)
        self.pick("Wolf")
        asset, result = next(iter(app.picked.items()))
        self.assertTrue(all(group.missing_folder for group in result.groups))
        self.assertIn("폴더 없음", ui.detail_text(asset, result, app.layout))

    def test_star_shows_saved_share_and_header_checks_all_partial(self):
        app = self.open_app(self.root)
        share = r"\\example.invalid\delivery"
        app.share.set(share)
        self.assertEqual(app.star_button.cget("text"), "☆ 즐겨찾기 저장")
        app.save_favorite()
        self.window.update()
        self.assertEqual(app.star_button.cget("text"), "★ 즐겨찾기됨")
        app.share.set(share + r"\other")
        self.assertEqual(app.star_button.cget("text"), "☆ 즐겨찾기 저장")
        self.pick("Rabbit", "Turtle", "Forest")
        dialog = ui.PreviewDialog(app, planner.unc_path(share), dict(app.picked))
        self.addCleanup(dialog.window.destroy)
        self.window.update()
        self.assertFalse(dialog.all_approved())
        dialog.choose_all(not dialog.all_approved())
        self.assertTrue(dialog.all_approved())
        dialog.choose_all(not dialog.all_approved())
        self.assertFalse(dialog.approved)

    def test_finish_summary_counts_states(self):
        from assetsuploader import transfer
        states = transfer.State

        def make(state):
            return transfer.Result(item=None, state=state)

        headline, detail, _ = ui.finish_summary([make(states.DONE)] * 3)
        self.assertEqual((headline, detail), ("전송이 완료되었습니다.", "3개 중 3개 완료"))
        _, detail, _ = ui.finish_summary([make(states.DONE), make(states.FAILED), make(states.HELD), make(states.HELD)])
        self.assertEqual(detail, "4개 중 1개 완료 · 실패 1개 · 확인 보류 2개")

    def test_panes_can_be_resized(self):
        app = self.open_app(self.root)
        panes = [w for w in app.window.winfo_children()[0].winfo_children() if isinstance(w, tk.PanedWindow)]
        self.assertTrue(panes, "a draggable divider exists")

    def test_banner_explains_demo_layout_and_misplaced_root(self):
        app = self.open_app(self.root)
        self.assertFalse(app.banner.winfo_ismapped())
        empty = Path(self.temp.name) / "empty"
        (empty / "Other").mkdir(parents=True)
        app.path_entry.set(str(empty))
        app.load_root()
        self.settle()
        self.assertTrue(app.banner.winfo_ismapped())
        self.assertIn("layout.local.json", app.banner_label.cget("text"))
        app.path_entry.set(str(self.root / "DemoProject"))
        app.load_root()
        self.settle()
        self.assertIn("한 단계 위", app.banner_label.cget("text"))
        app.path_entry.set(str(self.root))
        app.load_root()
        self.settle()
        self.assertFalse(app.banner.winfo_ismapped(), "a valid root clears the banner")


if __name__ == "__main__":
    unittest.main()
