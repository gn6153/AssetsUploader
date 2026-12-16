from dataclasses import dataclass
from pathlib import Path
import re
import stat

from .layout import DEMO_LAYOUT


def is_link(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def directory(path):
    """Check each component before opening a source directory."""
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("절대 작업 경로를 지정하세요.")
    current = Path(path.anchor)
    for part in path.parts[1:]:
        current = current / part
        info = current.lstat()
        if is_link(info):
            raise NotADirectoryError(f"링크 또는 정션: {current}")
        if not stat.S_ISDIR(info.st_mode):
            raise NotADirectoryError(str(current))
    return path


def folders(path, layout):
    result = []
    for child in directory(path).iterdir():
        if child.name.casefold() in layout.excluded_folders:
            continue
        try:
            info = child.lstat()
        except FileNotFoundError:
            continue
        if not is_link(info) and stat.S_ISDIR(info.st_mode):
            result.append(child)
    return sorted(result, key=lambda child: (child.name.casefold(), child.name))


@dataclass(frozen=True, order=True)
class Asset:
    category: str
    name: str

    def source(self, project, layout=DEMO_LAYOUT):
        return project / layout.catalog_folder / self.category / self.name


@dataclass(frozen=True)
class Catalog:
    categories: tuple[str, ...]
    assets: tuple[Asset, ...]
    errors: dict[str, str]


def projects(root, layout=DEMO_LAYOUT):
    found, errors = [], {}
    for project in folders(root, layout):
        try:
            directory(project / layout.catalog_folder)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as error:
            errors[project.name] = str(error)
        else:
            found.append(project.name)
    return tuple(found), errors


def is_project(path, layout=DEMO_LAYOUT):
    """True when the chosen folder is itself a project, so the work root is one level too low."""
    try:
        directory(path / layout.catalog_folder)
    except OSError:
        return False
    return True


def read_catalog(project, layout=DEMO_LAYOUT):
    categories = folders(project / layout.catalog_folder, layout)
    found, errors = [], {}
    for category in categories:
        try:
            found.extend(Asset(category.name, path.name) for path in folders(category, layout))
        except OSError as error:
            errors[category.name] = str(error)
    return Catalog(tuple(path.name for path in categories), tuple(found), errors)


@dataclass(frozen=True)
class Match:
    name: str
    kind: str
    candidates: tuple[Asset, ...] = ()


def match_names(text, catalog):
    by_name = {}
    for asset in catalog.assets:
        by_name.setdefault(asset.name.casefold(), []).append(asset)
    seen = set()
    for raw in re.split(r"[\t\r\n,]+", text):
        name = raw.strip()
        if not name:
            continue
        key = name.casefold()
        if key in seen:
            yield Match(name, "중복")
            continue
        seen.add(key)
        candidates = tuple(by_name.get(key, ()))
        if catalog.errors:
            kind = "조회 실패 · 후보 불완전"
        elif not candidates:
            kind = "미확인"
        elif len(candidates) == 1:
            kind = "일치"
        else:
            kind = "동명 후보"
        yield Match(name, kind, candidates)
