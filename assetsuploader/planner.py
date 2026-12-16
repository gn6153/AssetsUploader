from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
import re
import stat

from .catalog import Asset, directory, is_link
from .layout import DEMO_LAYOUT


GROUPS = ("Rig", "Proxy", "Image")
VERSION = re.compile(r"v([0-9]+)", re.IGNORECASE)


@dataclass(frozen=True)
class Candidate:
    relative: Path
    size: int
    modified: int
    identity: tuple[int, int]


@dataclass(frozen=True)
class Group:
    files: tuple[Candidate, ...] = ()
    error: str = ""
    missing_folder: bool = False  # the folder itself is absent, as opposed to present with no matching files

    @property
    def label(self):
        if self.error:
            return "확인 보류"
        return "있음" if self.files else "비어 있음"


@dataclass(frozen=True)
class Inspection:
    asset: Asset
    groups: tuple[Group, ...]

    @property
    def status(self):
        if any(group.error for group in self.groups):
            return "검사 보류"
        count = sum(bool(group.files) for group in self.groups)
        if count == len(GROUPS):
            return "정상"
        return "일부 누락" if count else "전송 불가"

    @property
    def sur(self):
        _, proxy, image = self.groups
        if proxy.error or image.error:
            return "확인 보류"
        if proxy.files and image.files:
            return "있음"
        if proxy.files or image.files:
            return "Proxy만" if proxy.files else "Image만"
        return "비어 있음"


def entries(path):
    try:
        folder = directory(path)
    except (FileNotFoundError, NotADirectoryError):
        return
    for child in sorted(folder.iterdir(), key=lambda item: (item.name.casefold(), item.name)):
        info = child.lstat()
        if not is_link(info):
            yield child, info


def allowed_folder(path, info, layout):
    return stat.S_ISDIR(info.st_mode) and path.name.casefold() not in layout.excluded_folders


def candidate(path, home, info):
    return Candidate(path.relative_to(home), info.st_size, info.st_mtime_ns, (info.st_dev, info.st_ino))


def collect(home, path, kind, layout):
    if kind == "Rig":
        rig_version = re.compile(re.escape(layout.rig_version) + r"(?![0-9])", re.IGNORECASE)
        for child, info in entries(path):
            if stat.S_ISREG(info.st_mode) and child.suffix.casefold() == layout.rig_extension and rig_version.search(child.stem):
                yield candidate(child, home, info)
        return

    todo = [path]
    if kind == "Image":
        versions, unversioned = [], []
        for child, info in entries(path):
            if stat.S_ISREG(info.st_mode) and layout.image_exclude_fragment not in child.name.casefold():
                yield candidate(child, home, info)
            elif allowed_folder(child, info, layout):
                version = VERSION.fullmatch(child.name)
                if version:
                    versions.append((int(version[1]), child))
                else:
                    unversioned.append(child)
        if versions:
            # If equally numbered folders exist, use the first folder in the stable directory order.
            todo = [max(versions, key=lambda item: item[0])[1]]
        else:
            todo = unversioned[::-1]

    while todo:
        child_folders = []
        for child, info in entries(todo.pop()):
            if allowed_folder(child, info, layout):
                child_folders.append(child)
            elif stat.S_ISREG(info.st_mode) and (kind != "Image" or layout.image_exclude_fragment not in child.name.casefold()):
                yield candidate(child, home, info)
        todo.extend(reversed(child_folders))


def folder_exists(path):
    try:
        directory(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def inspect(project, asset, layout=DEMO_LAYOUT):
    home = asset.source(project, layout)
    try:
        directory(home)
    except OSError as error:
        return Inspection(asset, (Group(error=str(error)),) * len(GROUPS))
    groups = []
    for kind, parts in zip(GROUPS, (layout.rig_folder, layout.proxy_folder, layout.image_folder)):
        try:
            folder = home.joinpath(*parts)
            files = tuple(collect(home, folder, kind, layout))
            groups.append(Group(files, missing_folder=not files and not folder_exists(folder)))
        except OSError as error:
            groups.append(Group(error=str(error)))
    return Inspection(asset, tuple(groups))


def unc_path(value):
    """Validate the spelling only. Preview never opens the destination share."""
    value = value.strip().replace("/", "\\").rstrip("\\")
    parts = value.split("\\")
    if len(parts) < 4 or parts[:2] != ["", ""] or any(
        not part or part in {".", ".."} or part.endswith((" ", "."))
        or any(char in '<>:"|?*' or ord(char) < 32 for char in part)
        for part in parts[2:]
    ):
        raise ValueError("공유 상위 경로를 UNC 형식(\\\\서버\\공유)으로 입력하세요.")
    return PureWindowsPath(value)


def destination(root, asset, file):
    return root.joinpath(asset.category, asset.name, *file.relative.parts)


def included(results, approved):
    return (result for result in results if result.status == "정상" or (
        result.status == "일부 누락" and result.asset in approved
    ))
