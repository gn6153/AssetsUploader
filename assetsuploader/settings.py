import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def user_settings_path():
    base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData/Local"))
    return base / "AssetsUploader" / "settings.json"


class Settings:
    def __init__(self, path):
        self.path = path
        try:
            with path.open(encoding="utf-8") as stream:
                self.data = json.load(stream)
        except FileNotFoundError:
            self.data = {}
        if not isinstance(self.data, dict):
            raise ValueError("설정 파일 형식을 읽을 수 없습니다.")
        favorites = self.data.get("favorites", {})
        if not isinstance(self.data.get("source", ""), str) or not isinstance(favorites, dict) or any(
            not isinstance(value, dict) or not isinstance(value.get("current", ""), str)
            or not isinstance(value.get("paths", []), list)
            or any(not isinstance(path, str) for path in value.get("paths", []))
            for value in favorites.values()
        ):
            raise ValueError("작업 루트 또는 즐겨찾기 설정을 읽을 수 없습니다.")

    @property
    def source(self):
        return self.data.get("source", "")

    def favorites(self, root, project):
        return self.data.get("favorites", {}).get(self.key(root, project), {})

    @staticmethod
    def key(root, project):
        return json.dumps([os.path.normcase(str(root)), os.path.normcase(project)], ensure_ascii=False)

    def remember(self, root, project=None, share=None, *, resolved_root=None):
        target = self.path.resolve()
        source = root.resolve(strict=True) if resolved_root is None else resolved_root
        if target.is_relative_to(source):
            raise ValueError("작업 루트 안에는 앱 설정을 기록할 수 없습니다.")

        data = {**self.data, "source": str(root)}
        if project is not None:
            key = self.key(root, project)
            paths = list(self.favorites(root, project).get("paths", ()))
            current = next((path for path in paths if path.casefold() == share.casefold()), share)
            if current not in paths:
                paths.append(current)
            data["favorites"] = {**data.get("favorites", {}), key: {"current": current, "paths": paths}}

        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(mode="w", dir=target.parent, encoding="utf-8", delete=False) as stream:
                temporary = Path(stream.name)
                json.dump(data, stream, ensure_ascii=False, indent=2)
            temporary.replace(target)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        self.data = data
