from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import os
import unittest
from unittest.mock import patch

from assetsuploader import catalog, planner, transfer
from assetsuploader.layout import DEMO_LAYOUT


class TransferTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.source = base / "source"
        self.project = self.source / "Demo"
        self.target = base / "delivery"
        self.target.mkdir()
        self.asset = catalog.Asset("characters", "Rabbit")
        self.paths = transfer.Paths(self.source, self.target)

    def put(self, name, data):
        path = self.asset.source(self.project) / "references" / "images" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def items(self, root=None):
        return transfer.plan(self.project, root or self.target, (planner.inspect(self.project, self.asset),), DEMO_LAYOUT)

    def copy(self, items=None, cancel=None, notify=lambda *_: None):
        return transfer.run(self.paths, items or self.items(), cancel or Event(), notify)

    def old_target(self, item):
        item.target.parent.mkdir(parents=True, exist_ok=True)
        item.target.write_bytes(b"previous contents")

    def clean(self):
        self.assertFalse(list(self.target.rglob(".assetsuploader-*.part")))

    def test_real_copy_0_bytes_1kib_large_and_opaque_corrupt_source(self):
        self.put("empty.dat", b"")
        self.put("tiny.dat", b"x" * 1024)
        self.put("truncated.png", b"\x89PNG\r\n\x1a\n")
        large = self.put("large.dat", b"")
        with large.open("wb") as stream:
            block = bytes(range(256)) * 4096
            for _ in range(128):
                stream.write(block)
        items = self.items()
        self.old_target(items[0])
        extra = items[0].target.with_name("only-at-destination.dat")
        extra.write_bytes(b"keep")
        results = self.copy(items)
        self.assertTrue(all(result.state == transfer.State.DONE for result in results), results)
        self.assertTrue(all(result.changed for result in results))
        for item in items:
            with item.source.open("rb") as source, item.target.open("rb") as target:
                self.assertEqual(file_digest(source, "sha256").digest(), file_digest(target, "sha256").digest())
        self.assertEqual(extra.read_bytes(), b"keep")
        self.assertFalse(transfer.update_lines(self.copy(items)))
        self.clean()

    def test_not_enough_space_leaves_old_copy(self):
        self.put("file.dat", b"new")
        item, = self.items()
        self.old_target(item)
        usage = type("Disk", (), {"free": 1})()
        with patch.object(transfer.shutil, "disk_usage", return_value=usage):
            result, = self.copy()
        self.assertEqual(result.state, transfer.State.FAILED)
        self.assertIn("여유 공간", result.note)
        self.assertEqual(item.target.read_bytes(), b"previous contents")
        self.clean()

    def test_corrupted_stage_preserves_old_file_and_failed_only_retry(self):
        self.put("a.dat", b"new")
        self.put("b.dat", b"also new")
        first, second = self.items()
        self.old_target(second)
        original = transfer.stream_hash

        def corrupt(path, before, cancel, progress=None, output=None):
            if output is not None and path == second.source:
                result = original(path, before, cancel, progress, output)
                output.seek(0)
                output.write(b"X")
                return result
            return original(path, before, cancel, output=output) if progress is None else original(
                path, before, cancel, progress, output)

        with patch.object(transfer, "stream_hash", corrupt):
            results = self.copy()
        self.assertEqual([item.state for item in results], [transfer.State.DONE, transfer.State.FAILED])
        self.assertIn("SHA-256", results[1].note)
        self.assertIn("일부 업데이트", transfer.update_lines(results))
        self.assertEqual(second.target.read_bytes(), b"previous contents")
        completed_before = first.target.stat().st_mtime_ns
        result, = self.copy(tuple(result.item for result in results if result.state == transfer.State.FAILED))
        self.assertEqual(result.state, transfer.State.DONE)
        self.assertEqual(first.target.stat().st_mtime_ns, completed_before)
        self.clean()

    def test_interrupt_in_middle_of_second_copy(self):
        self.put("a.dat", b"one")
        self.put("b.dat", b"Z" * (transfer.CHUNK * 2))
        self.put("c.dat", b"three")
        first, second, third = self.items()
        self.old_target(second)
        cancel = Event()
        active = None

        def stop(event, value):
            nonlocal active
            if event == "start":
                active = value
            elif event == "bytes" and active == second:
                cancel.set()

        results = self.copy(cancel=cancel, notify=stop)
        self.assertEqual([result.state for result in results],
                         [transfer.State.DONE, transfer.State.CANCELLED, transfer.State.SKIPPED])
        self.assertEqual(first.target.read_bytes(), b"one")
        self.assertEqual(second.target.read_bytes(), b"previous contents")
        self.assertFalse(third.target.exists())
        self.clean()

    def test_original_modification_after_preview_and_during_copy(self):
        path = self.put("file.dat", b"source before")
        item, = self.items()
        self.old_target(item)
        path.write_bytes(b"changed after scan")
        result, = self.copy((item,))
        self.assertEqual(result.state, transfer.State.FAILED)
        changed = False

        def edit(event, _):
            nonlocal changed
            if event == "bytes" and not changed:
                changed = True
                path.write_bytes(b"changed during copy to a different size")

        result, = self.copy(notify=edit)
        self.assertEqual(result.state, transfer.State.FAILED)
        self.assertEqual(item.target.read_bytes(), b"previous contents")
        self.clean()

    def test_lost_replace_response_reconciles_before_retry(self):
        self.put("file.dat", b"new")
        item, = self.items()
        self.old_target(item)
        commit = os.replace

        for committed in (False, True):
            def interrupted(temporary, target):
                if committed:
                    commit(temporary, target)
                raise ConnectionError("simulated transport failure")

            with patch.object(transfer.os, "replace", interrupted):
                held, = self.copy()
            self.assertEqual(held.state, transfer.State.HELD)
            with patch.object(self.paths, "parent", side_effect=ConnectionError("still offline")):
                self.assertEqual(transfer.reconcile(self.paths, held, Event()).state, transfer.State.HELD)
            outcome = transfer.reconcile(self.paths, held, Event())
            self.assertEqual(outcome.state, transfer.State.DONE if committed else transfer.State.FAILED)
            self.clean()

    def test_overlap_collision_and_same_file_are_blocked(self):
        self.put("file.dat", b"new")
        item, = self.items()
        for root in (self.source, self.source.parent, self.project):
            protected = transfer.Paths(self.source, root)
            result, = transfer.run(protected, self.items(root), Event(), lambda *_: None)
            self.assertIn("겹칩니다", result.note)
        self.assertFalse(item.target.exists())
        results = self.copy((item, item))
        self.assertTrue(all(result.state == transfer.State.FAILED for result in results))
        self.assertFalse(item.target.exists())
        item.target.parent.mkdir(parents=True)
        item.target.hardlink_to(item.source)
        result, = self.copy()
        self.assertIn("같은 파일", result.note)
        self.assertEqual(item.source.read_bytes(), b"new")
