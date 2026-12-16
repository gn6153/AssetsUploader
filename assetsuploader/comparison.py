from collections import Counter
from dataclasses import dataclass
from enum import StrEnum
from hashlib import file_digest
import os
from pathlib import Path
import stat

from .catalog import Asset, directory, is_link
from .layout import DEMO_LAYOUT
from .planner import Candidate, destination


class Status(StrEnum):
    SAME = "동일"
    MISSING = "목적지 없음"
    SOURCE_NEWER = "원본 최신"
    TARGET_NEWER = "목적지 최신"
    DIFFERENT = "내용 다름 · 시각 동일"
    BLOCKED = "확인 보류"


@dataclass(frozen=True)
class FileComparison:
    file: Candidate
    status: Status
    target_modified: int | None = None
    note: str = ""


@dataclass(frozen=True)
class AssetComparison:
    asset: Asset
    files: tuple[FileComparison, ...]

    @property
    def counts(self):
        return Counter(item.status for item in self.files)


def snapshot(path):
    directory(path.parent)
    return regular_file(path)


def regular_file(path):
    info = path.lstat()
    if is_link(info) or not stat.S_ISREG(info.st_mode):
        raise OSError("일반 파일만 비교할 수 있습니다.")
    return info


def identity(info):
    return info.st_size, info.st_mtime_ns, (info.st_dev, info.st_ino)


def digest(path, before):
    expected = identity(before)
    with path.open("rb") as stream:
        if identity(os.fstat(stream.fileno())) != expected:
            raise OSError("파일을 여는 중 대상이 바뀌었습니다.")
        return file_digest(stream, "sha256").digest()


def check_share(root):
    """Reject a share that is missing, a link, or not a plain folder (every component is checked)."""
    directory(root)


def is_missing(error):
    """A plain 'file not found', not a lost connection or a permission problem."""
    return isinstance(error, FileNotFoundError) and getattr(error, "winerror", None) in {None, 2, 3}


def valid_components(asset, file):
    return all(part and part not in {".", ".."} and not part.endswith((" ", "."))
               and not any(char in '<>:"|?*\\/' or ord(char) < 32 for char in part)
               for part in (asset.category, asset.name, *file.relative.parts))


def compare_file(project, root, asset, file, layout):
    if not valid_components(asset, file):
        return FileComparison(file, Status.BLOCKED, note="Windows에서 비교할 수 없는 경로 이름입니다.")
    source = asset.source(project, layout) / file.relative
    target = destination(root, asset, file)
    target_modified = None
    try:
        original = snapshot(source)
        if identity(original) != (file.size, file.modified, file.identity):
            raise OSError("검사 뒤 원본이 바뀌었습니다. 다시 검사하세요.")
        try:
            uploaded = snapshot(target)
        except FileNotFoundError as error:
            if not is_missing(error):
                raise
            check_share(root)
            if identity(regular_file(source)) != identity(original):
                raise OSError("비교 중 원본이 바뀌었습니다. 다시 검사하세요.")
            return FileComparison(file, Status.MISSING)

        target_modified = uploaded.st_mtime_ns
        same = original.st_size == uploaded.st_size and digest(source, original) == digest(target, uploaded)
        if identity(regular_file(source)) != identity(original) or identity(regular_file(target)) != identity(uploaded):
            raise OSError("비교 중 파일이 바뀌었습니다. 다시 검사하세요.")
        if same:
            status = Status.SAME
        elif original.st_mtime_ns > target_modified:
            status = Status.SOURCE_NEWER
        elif original.st_mtime_ns < target_modified:
            status = Status.TARGET_NEWER
        else:
            status = Status.DIFFERENT
        return FileComparison(file, status, target_modified)
    except OSError as error:
        return FileComparison(file, Status.BLOCKED, target_modified, str(error))


def compare(project, root, inspections, layout=DEMO_LAYOUT):
    """Compare planned files against an existing share without writing to it."""
    root = Path(root)
    check_share(root)
    return tuple(AssetComparison(item.asset, tuple(
        compare_file(project, root, item.asset, file, layout) for group in item.groups for file in group.files
    )) for item in inspections)


def update_candidates(results):
    lines = []
    for item in results:
        counts = item.counts
        missing, newer = counts[Status.MISSING], counts[Status.SOURCE_NEWER]
        if missing or newer:
            lines.append(f"{item.asset.category} / {item.asset.name} · 신규 {missing}개, 원본 최신 {newer}개")
    return "\n".join(["업로드 전 비교 · 업데이트 후보", *lines]) if lines else ""
