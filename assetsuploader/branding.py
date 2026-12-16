"""Application icon and Windows taskbar identity."""

import os
from pathlib import Path
import sys
import tkinter as tk

APP_ID = "AssetsUploader.Desktop"
ICON_NAME = "AssetsUploader.ico"


def icon_path():
    # PyInstaller unpacks data files under sys._MEIPASS; a source checkout uses the package folder.
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "assetsuploader" / "assets" / ICON_NAME


def set_app_id():
    """Give the process its own taskbar identity so Windows shows this icon, not the interpreter's."""
    if os.name != "nt":
        return
    import ctypes

    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except (AttributeError, OSError):
        pass


def apply_icon(window):
    """Set the icon for this window and every dialog opened later."""
    path = icon_path()
    if os.name == "nt" and path.is_file():
        try:
            window.iconbitmap(default=str(path))
        except tk.TclError:  # a broken icon must never stop the app from starting
            pass


def flash_taskbar(window):
    """Blink the taskbar button until the window is brought to the front."""
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes

    class FlashInfo(ctypes.Structure):
        _fields_ = [("size", wintypes.UINT), ("hwnd", wintypes.HWND), ("flags", wintypes.DWORD),
                    ("count", wintypes.UINT), ("timeout", wintypes.DWORD)]

    try:
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        info = FlashInfo(ctypes.sizeof(FlashInfo), hwnd, 0x3 | 0xC, 0, 0)  # tray + caption, until foreground
        ctypes.windll.user32.FlashWindowEx(ctypes.byref(info))
    except (AttributeError, OSError, tk.TclError):
        pass
