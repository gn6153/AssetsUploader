"""Public demo rules and validation for a local asset layout profile."""

from dataclasses import dataclass
import json
from pathlib import Path
import re
import shutil
import sys


@dataclass(frozen=True)
class Layout:
    catalog_folder: str
    rig_folder: tuple[str, ...]
    proxy_folder: tuple[str, ...]
    image_folder: tuple[str, ...]
    rig_extension: str
    rig_version: str
    image_exclude_fragment: str
    excluded_folders: frozenset[str]


DEMO_LAYOUT = Layout(
    "asset-library", ("models", "rigs"), ("preview", "proxies"), ("references", "images"),
    ".scene", "v003", "no-export", frozenset({"archive", "discarded"}),
)
LOCAL_LAYOUT = "layout.local.json"


def relative_parts(value, field, *, single=False):
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a relative folder path.")
    parts = tuple(re.split(r"[/\\]", value))
    if (single and len(parts) != 1) or any(
        not part or part in {".", ".."} or part.endswith((" ", "."))
        or any(char in '<>:"|?*' or ord(char) < 32 for char in part)
        for part in parts
    ):
        raise ValueError(f"{field} must name folders within the source root.")
    return parts


def read_layout(path):
    with path.open(encoding="utf-8-sig") as stream:
        data = json.load(stream)
    fields = set(Layout.__dataclass_fields__)
    if not isinstance(data, dict) or data.keys() != fields:
        raise ValueError("The layout profile must provide the same fields as layout.example.json.")
    excluded = data["excluded_folders"]
    if not isinstance(excluded, list):
        raise ValueError("excluded_folders must be an array of folder names.")
    extension, version, fragment = (data[key] for key in ("rig_extension", "rig_version", "image_exclude_fragment"))
    if not isinstance(extension, str) or not re.fullmatch(r"\.[a-zA-Z0-9]+", extension):
        raise ValueError("rig_extension must be a file extension beginning with a dot.")
    if not isinstance(version, str) or not re.fullmatch(r"v[0-9]+", version, re.IGNORECASE):
        raise ValueError("rig_version must be 'v' followed by digits.")
    if not isinstance(fragment, str) or not fragment.strip():
        raise ValueError("image_exclude_fragment must be a nonempty string.")
    return Layout(
        relative_parts(data["catalog_folder"], "catalog_folder", single=True)[0],
        *(relative_parts(data[key], key) for key in ("rig_folder", "proxy_folder", "image_folder")),
        extension.casefold(), version.casefold(), fragment.casefold(),
        frozenset(relative_parts(name, "excluded_folders", single=True)[0].casefold() for name in excluded),
    )


def install_layout(source, settings_path):
    """Validate a profile and keep a copy in the per-user settings folder."""
    layout = read_layout(source)
    target = settings_path.with_name(LOCAL_LAYOUT)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    try:
        shutil.copyfile(source, temporary)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return layout


def load_layout(explicit, settings_path):
    if explicit is not None:
        return read_layout(explicit)
    frozen = getattr(sys, "frozen", False)
    app_folder = Path(sys.executable).parent if frozen else Path(__file__).resolve().parents[1]
    candidates = [app_folder / LOCAL_LAYOUT]
    if frozen and app_folder.name.casefold() == "assetsuploader" and app_folder.parent.name.casefold() == "dist":
        checkout = app_folder.parent.parent
        if (checkout / "layout.example.json").is_file() and (checkout / "AssetsUploader.bat").is_file():
            candidates.append(checkout / LOCAL_LAYOUT)
    candidates.append(settings_path.with_name(LOCAL_LAYOUT))
    for candidate in candidates:
        try:
            return read_layout(candidate)
        except FileNotFoundError:
            continue
    return DEMO_LAYOUT
