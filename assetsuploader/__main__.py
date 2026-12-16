import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import messagebox

from . import __version__
from .branding import set_app_id
from .layout import DEMO_LAYOUT, load_layout
from .settings import Settings, user_settings_path
from .ui import App, enable_dpi_awareness


def check_runtime():
    """Initialize the normal UI with isolated settings to check a packaged runtime."""
    window = tk.Tk()
    window.withdraw()
    try:
        with TemporaryDirectory(prefix="AssetsUploader-check-") as location:
            settings_path = Path(location) / "settings.json"
            layout = load_layout(None, settings_path)
            App(window, Settings(settings_path), layout=layout)
            window.update_idletasks()
    finally:
        window.destroy()
    print(f"AssetsUploader {__version__} runtime check passed (Tcl/Tk {tk.TkVersion}, "
          f"profile: {'demo' if layout == DEMO_LAYOUT else 'local'}).")
    return 0


def main():
    parser = argparse.ArgumentParser(description="AssetsUploader · 전송 미리보기")
    parser.add_argument("--root", type=Path, help="프로젝트가 있는 작업 루트")
    parser.add_argument("--layout", type=Path, help="어셋 폴더 구성 JSON")
    parser.add_argument("--version", action="version", version=f"AssetsUploader {__version__}")
    parser.add_argument("--check", action="store_true", help="앱과 Tcl/Tk 실행 환경 검사")
    args = parser.parse_args()
    enable_dpi_awareness()
    set_app_id()
    if args.check:
        try:
            return check_runtime()
        except (tk.TclError, OSError, ValueError) as error:
            print(f"AssetsUploader runtime check failed: {error}", file=sys.stderr)
            return 1
    window = tk.Tk()
    try:
        settings_path = user_settings_path()
        settings = Settings(settings_path)
        layout = load_layout(args.layout, settings_path)
    except (OSError, ValueError) as error:
        window.withdraw()
        messagebox.showerror("AssetsUploader 설정", str(error), parent=window)
        window.destroy()
        return 1
    App(window, settings, args.root, layout)
    window.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
