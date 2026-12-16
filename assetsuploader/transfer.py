from collections import Counter
from dataclasses import dataclass, replace
from enum import StrEnum
from hashlib import sha256
import os
from pathlib import Path
import shutil
import stat
from tempfile import NamedTemporaryFile

from . import catalog, comparison, planner


CHUNK = 1024 ** 2
SMALL = 1024


class State(StrEnum):
    DONE = "완료"
    FAILED = "실패"
    HELD = "확인 보류"
    CANCELLED = "취소"
    SKIPPED = "미전송"


@dataclass(frozen=True)
class Item:
    asset: catalog.Asset
    file: planner.Candidate
    source: Path
    target: Path


@dataclass(frozen=True)
class Result:
    item: Item
    state: State
    note: str = ""
    changed: bool = False
    digest: bytes | None = None
    previous: tuple | None = None


class Cancelled(Exception):
    pass


def plan(project, share, inspections, layout):
    root = Path(share)
    return tuple(Item(result.asset, file, result.asset.source(project, layout) / file.relative,
                      planner.destination(root, result.asset, file))
                 for result in inspections for group in result.groups for file in group.files)


def file_info(path, *, missing=False):
    try:
        info = path.lstat()
    except FileNotFoundError as error:
        if missing and getattr(error, "winerror", None) in {None, 2, 3}:
            return None
        raise
    if catalog.is_link(info) or not stat.S_ISREG(info.st_mode):
        raise OSError(f"일반 파일이 아닙니다. {path}")
    return info


def stamp(info):
    return comparison.identity(info) if info is not None else None


def physical_id(path):
    info = path.stat()
    return (info.st_dev, info.st_ino) if info.st_ino else None


class Paths:
    def __init__(self, source_root, target_root):
        self.source_root = source_root
        self.target_root = target_root

    def parent(self, target, *, create=False):
        # Check the namespace and the nearest existing parent before any write.
        relative = target.relative_to(self.target_root)
        catalog.directory(self.source_root)
        source = self.source_root.resolve(strict=True)
        root_info = self.target_root.lstat()
        if catalog.is_link(root_info) or not stat.S_ISDIR(root_info.st_mode):
            raise OSError("공유 상위 경로가 일반 폴더가 아닙니다.")
        catalog.directory(self.target_root)
        root = self.target_root.resolve(strict=True)
        if root.is_relative_to(source) or source.is_relative_to(root):
            raise OSError("공유 경로가 원본 작업 루트와 겹칩니다.")
        source_id, root_id = physical_id(source), physical_id(root)
        if ((source_id and any(physical_id(path) == source_id for path in root.parents))
                or (root_id and any(physical_id(path) == root_id for path in (source, *source.parents)))):
            raise OSError("공유 경로가 원본 작업 루트와 같은 위치를 가리킵니다.")

        parent = self.target_root
        for part in relative.parts[:-1]:
            parent /= part
            if create:
                parent.mkdir(exist_ok=True)
            info = parent.lstat()
            if catalog.is_link(info) or not stat.S_ISDIR(info.st_mode):
                raise OSError(f"목적지 아래에 링크 또는 일반 폴더가 아닌 항목이 있습니다. {parent}")
        if parent.resolve(strict=True) != root.joinpath(*relative.parts[:-1]):
            raise OSError("목적지의 실제 위치가 바뀌었습니다.")
        return parent


def source_info(item):
    catalog.directory(item.source.parent)
    info = file_info(item.source)
    if stamp(info) != (item.file.size, item.file.modified, item.file.identity):
        raise OSError("검사 뒤 원본이 바뀌었습니다. 다시 검사하세요.")
    return info


def check_cancel(cancel):
    if cancel.is_set():
        raise Cancelled()


def stream_hash(path, before, cancel, progress=lambda _count: None, output=None):
    digest = sha256()
    size = 0
    with path.open("rb") as stream:
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise OSError("파일을 여는 중 대상이 바뀌었습니다.")
        while True:
            check_cancel(cancel)
            block = stream.read(CHUNK)
            if not block:
                break
            if output is not None:
                output.write(block)
            digest.update(block)
            size += len(block)
            progress(len(block))
        if size != before.st_size or stamp(os.fstat(stream.fileno())) != stamp(before):
            raise OSError("읽는 중 파일 크기 또는 속성이 바뀌었습니다.")
    return digest.digest()


def ensure_space(parent, bytes_needed):
    if bytes_needed > shutil.disk_usage(parent).free:
        raise OSError("목적지의 여유 공간이 부족합니다.")


def reconcile(paths, result, cancel):
    item = result.item
    try:
        paths.parent(item.target)
        info = file_info(item.target, missing=True)
        if info is not None and info.st_size == item.file.size:
            actual = stream_hash(item.target, info, cancel)
            paths.parent(item.target)
            if stamp(info) != stamp(file_info(item.target)):
                raise OSError("재확인 중 목적지 파일이 바뀌었습니다.")
            if actual == result.digest:
                return replace(result, state=State.DONE, note="목적지 해시로 내용 확인")
        if stamp(info) == result.previous:
            return replace(result, state=State.FAILED, note="목적지 교체가 확인되지 않았습니다.")
    except OSError as error:
        return replace(result, note=f"목적지를 재확인할 수 없습니다. {error}")
    return replace(result, note="목적지의 현재 내용이 예상과 달라 교체 여부를 확인할 수 없습니다.")


def copy_file(paths, item, cancel, progress, extend):
    temporary = None
    temp_id = None
    result = Result(item, State.FAILED)
    try:
        check_cancel(cancel)
        original = source_info(item)
        parent = paths.parent(item.target, create=True)
        previous = file_info(item.target, missing=True)
        if previous is not None and stamp(previous)[2] == item.file.identity:
            raise OSError("목적지와 원본이 같은 파일입니다.")
        compare_previous = previous is not None and previous.st_size == original.st_size
        if compare_previous:
            extend(previous.st_size)
        ensure_space(parent, original.st_size)
        with NamedTemporaryFile(dir=parent, prefix=".assetsuploader-", suffix=".part", delete=False) as output:
            temporary = Path(output.name)
            info = os.fstat(output.fileno())
            temp_id = (info.st_dev, info.st_ino)
            expected = stream_hash(item.source, original, cancel, progress, output)
            output.flush()
            os.fsync(output.fileno())
        staged = file_info(temporary)
        if stamp(staged)[2] != temp_id or staged.st_size != original.st_size or (
            stream_hash(temporary, staged, cancel, progress) != expected
        ):
            raise OSError("임시 파일 SHA-256 또는 크기 검증에 실패했습니다.")
        changed = not compare_previous or stream_hash(item.target, previous, cancel, progress) != expected
        source_info(item)
        paths.parent(item.target)
        if stamp(file_info(item.target, missing=True)) != stamp(previous):
            raise OSError("전송 중 목적지 파일이 바뀌었습니다. 다시 확인하세요.")
        if stamp(file_info(temporary)) != stamp(staged):
            raise OSError("검증 뒤 임시 파일이 바뀌었습니다.")
        check_cancel(cancel)
        try:
            os.replace(temporary, item.target)
        except OSError as error:
            result = Result(item, State.HELD, str(error), changed, expected, stamp(previous))
        else:
            result = Result(item, State.DONE, changed=changed)
    except Cancelled:
        result = Result(item, State.CANCELLED)
    except OSError as error:
        result = Result(item, State.FAILED, str(error))
    finally:
        if temporary is not None and result.state != State.DONE:
            try:
                paths.parent(item.target)
                info = file_info(temporary, missing=True)
                if info is not None:
                    if stamp(info)[2] != temp_id or not temp_id[1]:
                        raise OSError("이 작업이 생성한 임시 파일인지 확인할 수 없습니다.")
                    temporary.unlink()
            except OSError as error:
                result = replace(result, note=f"{result.note} 임시 파일 정리 확인 필요: {temporary.name} ({error})".strip())
    return result


def run(paths, items, cancel, notify, *, verify=False):
    def collision_key(item):
        return str(item.target).casefold()

    targets = Counter(collision_key(item) for item in items) if not verify else Counter()
    results = []
    for value in items:
        item = value.item if verify else value
        notify("start", item)
        if cancel.is_set():
            result = value if verify else Result(item, State.SKIPPED)
        elif not comparison.valid_components(item.asset, item.file) or any(
            getattr(os.path, "isreserved", lambda _part: False)(part)
            for part in (item.asset.category, item.asset.name, *item.file.relative.parts)
        ):
            result = Result(item, State.FAILED, "파일 경로를 사용할 수 없습니다.")
        elif targets[collision_key(item)] > 1:
            result = Result(item, State.FAILED, "같은 목적지 경로가 두 번 이상 선택되었습니다.")
        else:
            try:
                result = reconcile(paths, value, cancel) if verify else copy_file(
                    paths, item, cancel, lambda size: notify("bytes", size), lambda size: notify("budget", size))
            except Cancelled:
                result = value
        notify("result", result)
        results.append(result)
    return tuple(results)


def update_lines(results):
    counts = Counter(result.item.asset for result in results)
    done = Counter(result.item.asset for result in results if result.state == State.DONE)
    changed = Counter(result.item.asset for result in results if result.state == State.DONE and result.changed)
    return "\n".join(f"{asset.category} / {asset.name} · "
                     f"{'일부 업데이트' if done[asset] < counts[asset] else '업데이트'} {number}개"
                     for asset, number in changed.items())
