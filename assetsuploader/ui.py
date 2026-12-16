import os
from collections import Counter
from datetime import datetime
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
from time import monotonic
import tkinter as tk
from tkinter import filedialog, font, messagebox, ttk

from . import catalog, comparison, planner, transfer
from .branding import apply_icon, flash_taskbar
from .controls import install_controls
from .layout import DEMO_LAYOUT, install_layout


BG = "#0c0c0d"
PANEL = "#141416"
INSET = "#101012"
LINE = "#2b2b30"
CONTROL = "#4a4a52"
INK = "#f1f1f3"
MUTED = "#9b9ba4"
RED = "#e5192b"
FOCUS = "#5fd3ee"
AMBER = "#e3b341"
GREEN = "#47c183"
BAD = "#ff5b6a"
LAZY_INSPECTION = 25  # picking more at once only lists them; scanning waits for the user
BODY_FONT = ("맑은 고딕", 11)
CONTROL_FONT = ("맑은 고딕", 10)


def scaled(window, pixels):
    return round(pixels * window.winfo_fpixels("1i") / 96)


def fit_window(window, width, height, minimum_width, minimum_height):
    screen_width = window.winfo_screenwidth() - 30
    screen_height = window.winfo_screenheight() - 85
    width = min(scaled(window, width), screen_width)
    height = min(scaled(window, height), screen_height)
    window.minsize(min(scaled(window, minimum_width), width), min(scaled(window, minimum_height), height))
    window.geometry(f"{width}x{height}")


def enable_dpi_awareness():
    if os.name != "nt":
        return
    import ctypes

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass


def button_styles(style, root):
    variants = (
        ("TButton", "#1b1b1f", "#2c2c32", "#34343b", CONTROL, FOCUS),
        ("Quiet.TButton", PANEL, "#34343b", "#26262b", PANEL, FOCUS),
        ("Chip.TButton", INSET, "#26262b", "#26262b", "#4a4a52", FOCUS),
        ("Active.Chip.TButton", "#1b1b1f", "#2c2c32", "#34343b", "#6a6a73", FOCUS),
        ("Starred.TButton", "#2a2110", "#35290f", "#1f190b", AMBER, FOCUS),
        ("Primary.TButton", "#e5192b", "#f0283a", "#b81322", "#e5192b", "#8fe3f7"),
    )
    for name, base, hover, pressed, edge, focus in variants:
        normal_text = FOCUS if name == "Active.Chip.TButton" else AMBER if name == "Starred.TButton" else INK
        padding = (scaled(root, 8), max(4, scaled(root, 4)))
        style.configure(name, font=CONTROL_FONT, padding=padding, width=0, background=base, foreground=normal_text,
                        borderwidth=1, relief="solid", bordercolor=edge, lightcolor=edge, darkcolor=edge)
        borders = [("disabled", "#2f2f35"), ("focus", focus)]
        style.map(name, background=[("disabled", "#151517"), ("pressed", pressed), ("active", hover), ("hover", hover)],
                  foreground=[("disabled", "#6d6d76")], bordercolor=borders, lightcolor=borders, darkcolor=borders)


def dark_title_bar(window):
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes

    window.update_idletasks()
    get_parent = ctypes.windll.user32.GetParent
    get_parent.argtypes = (wintypes.HWND,)
    get_parent.restype = wintypes.HWND
    handle = get_parent(window.winfo_id()) or window.winfo_id()
    enabled = ctypes.c_int(1)
    setter = ctypes.windll.dwmapi.DwmSetWindowAttribute
    setter.argtypes = (wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD)
    for attribute in (20, 19):
        if setter(handle, attribute, ctypes.byref(enabled), ctypes.sizeof(enabled)) == 0:
            break


def install_theme(root):
    root.configure(background=BG)
    style = ttk.Style(root)
    style.theme_use("clam")
    install_controls(root, style)
    style.configure(".", font=BODY_FONT, background=PANEL, foreground=INK,
                    bordercolor=CONTROL, lightcolor=PANEL, darkcolor=PANEL,
                    fieldbackground=INSET, selectbackground="#2a2a30", selectforeground=INK)
    style.configure("Base.TFrame", background=BG)
    style.configure("Inset.TFrame", background=INSET)
    style.configure("Brand.TLabel", background=INSET, font=("Segoe UI", 14, "bold"))
    style.configure("BrandMark.TLabel", background=RED, foreground="white", font=("Segoe UI", 13, "bold"))
    style.configure("Header.TLabel", background=INSET, foreground=MUTED, font=CONTROL_FONT)
    style.configure("Title.TLabel", font=("맑은 고딕", 15, "bold"))
    style.configure("Heading.TLabel", font=("맑은 고딕", 13, "bold"))
    style.configure("Field.TLabel", foreground=MUTED, font=("맑은 고딕", 10, "bold"))
    style.configure("Count.TLabel", foreground=FOCUS, font=("맑은 고딕", 13, "bold"))
    style.configure("Number.TLabel", font=("Segoe UI", 14, "bold"))
    style.configure("Path.TLabel", font=("Consolas", 11))
    style.configure("Path.TEntry", font=("Consolas", 11))
    style.configure("Subtle.TLabel", foreground=MUTED, font=CONTROL_FONT)
    button_styles(style, root)
    control_pad = (scaled(root, 7), scaled(root, 4))
    style.configure("TEntry", padding=control_pad)
    style.map("TEntry", bordercolor=[("focus", FOCUS), ("hover", "#6a6a73")])
    style.configure("TCombobox", padding=control_pad)
    style.map("TCombobox", fieldbackground=[("disabled", "#151517"), ("hover", "#1c1c20"), ("active", "#1c1c20"), ("readonly", INSET)],
              foreground=[("disabled", MUTED), ("readonly", INK)], bordercolor=[("focus", FOCUS)])
    line_height = font.Font(root=root, font=BODY_FONT).metrics("linespace")
    rowheight = max(scaled(root, 29), line_height + scaled(root, 7))
    style.configure("Treeview", rowheight=rowheight, background=PANEL, fieldbackground=PANEL, bordercolor=LINE,
                    borderwidth=1, relief="flat")
    style.map("Treeview", bordercolor=[("focus", FOCUS)], background=[("selected", "#2a2a30")], foreground=[("selected", INK)])
    style.configure("Side.Treeview", rowheight=max(scaled(root, 30), line_height + scaled(root, 8)), borderwidth=0,
                    background=PANEL, fieldbackground=PANEL)
    style.map("Side.Treeview", background=[("selected", "#222226")], foreground=[("selected", "#ffffff")])
    style.configure("Path.TCombobox", font=("Consolas", 11))
    style.configure("Treeview.Heading", background=INSET, foreground=MUTED, font=("맑은 고딕", 10, "bold"),
                    padding=control_pad, relief="flat", borderwidth=0,
                    lightcolor=INSET, darkcolor=INSET)
    style.map("Treeview.Heading", background=[("pressed", "#2a2a30"), ("active", "#1c1c20")],
              foreground=[("active", INK)])
    style.configure("TScrollbar", background=INSET, troughcolor=INSET, bordercolor=INSET, borderwidth=0, troughrelief="flat")
    style.configure("TSeparator", background=LINE)
    style.configure("Horizontal.TProgressbar", thickness=scaled(root, 8), troughcolor="#26262b", bordercolor=PANEL,
                    background=RED, lightcolor=RED, darkcolor=RED)
    root.option_add("*TCombobox*Listbox.font", ("Consolas", 10))
    root.option_add("*TCombobox*Listbox.background", INSET)
    root.option_add("*TCombobox*Listbox.foreground", INK)
    root.option_add("*TCombobox*Listbox.selectBackground", "#2a2a30")
    root.option_add("*TCombobox*Listbox.selectForeground", INK)


def panel(parent):
    return tk.Frame(parent, bg=PANEL, highlightbackground=LINE, highlightthickness=1)


def scrollbar(parent, command, orient="vertical"):
    bar = ttk.Scrollbar(parent, command=command, orient=orient)

    def hover(event):
        hit = bar.identify(event.x, event.y).endswith("thumb")
        bar.state(["active" if hit else "!active"])

    def press(event):
        if bar.identify(event.x, event.y).endswith("thumb"):
            bar.state(["pressed"])
            bar.configure(cursor="hand2")

    def release(event):
        bar.state(["!pressed"])
        bar.configure(cursor="")
        hover(event)

    bar.bind("<Motion>", hover, add=True)
    bar.bind("<Leave>", lambda _event: bar.state(["!active"]), add=True)
    bar.bind("<ButtonPress-1>", press, add=True)
    bar.bind("<ButtonRelease-1>", release, add=True)
    return bar


def track_scroll(bar):
    def update(first, last):
        bar.set(first, last)
        if float(first) == 0 and float(last) == 1:
            bar.grid_remove()
        else:
            bar.grid()

    return update


def table(parent, columns, height=9, scroll_x=True, stretch=("name", "path", "destination", "note")):
    box = ttk.Frame(parent)
    box.grid_columnconfigure(0, weight=1)
    box.grid_rowconfigure(0, weight=1)
    has_checks = columns[0][0] == "check"
    names = tuple(name for name, _, _ in columns if name != "check")
    tree = ttk.Treeview(box, columns=names, show="tree headings" if has_checks else "headings", height=height, selectmode="browse")
    tree.checkbox_marks = {} if has_checks else None
    tree.hovered_row = ("", False)
    if has_checks:
        tree.checkbox_images = tree.nametowidget(".").checkbox_images
    for name, title, width in columns:
        column = "#0" if name == "check" else name
        centered = name in {"check", "rig", "sur", "proxy", "image", "size", "remove"}
        tree.heading(column, text=title, anchor="center" if centered else "w")
        tree.column(column, width=width, minwidth=min(width, 56), stretch=name in stretch,
                    anchor="center" if centered else "w")
    ybar = scrollbar(box, tree.yview)
    tree.configure(yscrollcommand=track_scroll(ybar))
    tree.grid(sticky="nsew")
    ybar.grid(row=0, column=1, sticky="ns")
    if scroll_x:
        xbar = scrollbar(box, tree.xview, orient="horizontal")
        tree.configure(xscrollcommand=track_scroll(xbar))
        xbar.grid(row=1, column=0, sticky="ew")
    tree.tag_configure("hover_checked", background="#2c1a1e")
    tree.tag_configure("hover", background="#1c1c20")
    tree.tag_configure("checked", background="#221317")
    tree.tag_configure("warning", foreground=AMBER)
    tree.tag_configure("bad", foreground=BAD)
    tree.tag_configure("muted", foreground=MUTED)
    tree.tag_configure("alternate", background="#111113")
    tree.bind("<Motion>", lambda event: hover_row(tree, tree.identify_row(event.y), tree.identify_column(event.x) == "#0"), add=True)
    tree.bind("<Leave>", lambda _event: hover_row(tree, "", False), add=True)
    return box, tree


STATUS_LABEL = {"일부 누락": "일부 비어 있음"}


def group_cell(group):
    return "보류" if group.error else "✓" if group.files else "—"


def group_reason(group):
    return "폴더 없음" if group.missing_folder else "대상 파일 없음"


def status_cell(result):
    if result.status == "정상":
        return "● 정상"
    if result.status == "일부 누락":
        empty = ", ".join(f"{name} {group_reason(group)}" for name, group in zip(planner.GROUPS, result.groups)
                          if not group.files and not group.error)
        return f"● 일부 비어 있음 ({empty})"
    if result.status == "전송 불가":
        return "● 전송 불가 · 전송할 파일 없음"
    return f"● {STATUS_LABEL.get(result.status, result.status)}"


def detail_text(asset, result, layout):
    """Everything the list cell cannot fit: which group is empty, why, and where the app looked."""
    if result is None:
        return f"{asset.category} / {asset.name} · 아직 검사하지 않았습니다."
    expected = (layout.rig_folder, layout.proxy_folder, layout.image_folder)
    parts = []
    for name, group, folder in zip(planner.GROUPS, result.groups, expected):
        if group.error:
            parts.append(f"{name}: 확인 보류 ({group.error})")
        elif not group.files:
            parts.append(f"{name}: {group_reason(group)} ({'/'.join(folder)})")
    head = {"정상": "모든 그룹에 전송할 파일이 있습니다.", "전송 불가": "전송 가능한 파일이 없습니다."}.get(result.status, "")
    return f"{asset.category} / {asset.name} · {head}{' ' if head and parts else ''}{' · '.join(parts)}"


def empty_notice(tree):
    """A centered hint shown on top of a list while it has no rows."""
    label = tk.Label(tree.master, bg=PANEL, fg=MUTED, font=BODY_FONT, justify="center")
    tree.empty_notice = label
    return label


def show_empty(tree, text):
    label = tree.empty_notice
    if text:
        label.configure(text=text)
        label.place(in_=tree, relx=0.5, rely=0.42, anchor="center")
        label.lift()
    else:
        label.place_forget()


def size_text(size):
    for unit, limit in (("B", 1024), ("KB", 1024 ** 2), ("MB", 1024 ** 3)):
        if size < limit:
            return f"{size:,} B" if unit == "B" else f"{size / (limit / 1024):,.1f} {unit}"
    return f"{size / 1024 ** 3:,.2f} GB"


def mark(checked):
    return "☑" if checked else "☐"


def set_check(tree, row, value, hovered=False):
    tree.checkbox_marks[row] = value
    tree.item(row, image=tree.checkbox_images.get((value, hovered)) or tree.checkbox_images.get((value, False), ""))


def check_heading(tree, selected, total):
    value = "—" if not total else "▣" if 0 < selected < total else mark(selected == total)
    tree.heading("#0", text="", image=tree.checkbox_images[value, False])


def hover_row(tree, row, over_check):
    old_row, old_check = tree.hovered_row
    if (row, over_check) == (old_row, old_check):
        return
    tree.hovered_row = (row, over_check)
    if old_row and tree.exists(old_row):
        tags = tuple(tag for tag in tree.item(old_row, "tags") if tag not in {"hover", "hover_checked"})
        tree.item(old_row, tags=tags)
        if old_check and tree.checkbox_marks is not None:
            set_check(tree, old_row, tree.checkbox_marks.get(old_row, ""))
    clickable = False
    if row and tree.exists(row):
        tags = tree.item(row, "tags")
        tree.item(row, tags=(*tags, "hover_checked" if "checked" in tags else "hover"))
        if over_check and tree.checkbox_marks is not None:
            value = tree.checkbox_marks.get(row, "")
            clickable = value in {"☑", "☐"}
            if clickable:
                set_check(tree, row, value, hovered=True)
    tree.configure(cursor="hand2" if clickable else "")


def bind_checks(tree, toggle, bulk=None):
    def mouse(event):
        row = tree.identify_row(event.y)
        if row and tree.identify_column(event.x) == "#0" and tree.identify_region(event.x, event.y) == "tree":
            tree.focus_set()
            toggle(row)
            return "break"

    def keyboard(_event):
        if tree.focus():
            toggle(tree.focus())
        return "break"

    tree.bind("<Button-1>", mouse)
    tree.bind("<space>", keyboard)
    if bulk is not None:
        def select_visible(_event):
            bulk()
            return "break"

        tree.bind("<Control-a>", select_visible)


def fill_rows(tree, rows, mapping):
    focused = mapping.get(tree.focus())
    position = tree.yview()[0]
    tree.delete(*tree.get_children())
    tree.hovered_row = ("", False)
    if tree.checkbox_marks is not None:
        tree.checkbox_marks.clear()
    mapping.clear()
    for index, (key, values, tags) in enumerate(rows):
        if index % 2 and "checked" not in tags:
            tags += ("alternate",)
        row = tree.insert("", "end", values=values if tree.checkbox_marks is None else values[1:], tags=tags)
        if tree.checkbox_marks is not None:
            set_check(tree, row, values[0])
        mapping[row] = key
        if key == focused:
            tree.focus(row)
            tree.selection_set(row)
    tree.yview_moveto(position)


def show_path(parent, path):
    try:
        os.startfile(catalog.directory(path), "explore")
    except OSError as error:
        messagebox.showerror("폴더 열기", str(error), parent=parent)


def finish_summary(results, verify=False):
    """Headline, detail line and colour for the dialog shown when a transfer run ends."""
    counts = Counter(result.state for result in results)
    total, done = len(results), counts[transfer.State.DONE]
    others = [f"{state} {counts[state]}개" for state in (transfer.State.FAILED, transfer.State.HELD,
                                                        transfer.State.CANCELLED, transfer.State.SKIPPED) if counts[state]]
    action = "보류 파일 확인" if verify else "전송"
    if done == total:
        return f"{action}이 완료되었습니다.", f"{total:,}개 중 {done:,}개 완료", GREEN
    colour = BAD if counts[transfer.State.FAILED] else AMBER
    return f"{action}이 끝났습니다. 확인할 항목이 있습니다.", f"{total:,}개 중 {done:,}개 완료 · " + " · ".join(others), colour


class App:
    def __init__(self, window, settings, initial_root=None, layout=DEMO_LAYOUT):
        self.window = window
        self.settings = settings
        self.layout = layout
        self.work_root = None
        self.project = ""
        self.catalog = catalog.Catalog((), (), {})
        self.picked = {}
        self.marked = set()
        self.catalog_rows, self.queue_rows = {}, {}
        self.tasks = Queue()
        self.transfer_cancel = None
        self.transfer_paths = None
        self.transfer_results = ()
        self.close_after_transfer = False
        self.busy = False
        self.loading_root = False
        self.profile_changed = False
        self.task_id = 0
        self.controls = []
        self.queue_filter_state = None
        self.log_filter_state = None
        self.path_entry = tk.StringVar(value=str(initial_root or settings.source))
        self.project_entry = tk.StringVar()
        self.share = tk.StringVar()
        self.category = tk.StringVar(value="전체 구분")
        self.queue_filter = tk.StringVar(value="전체")
        self.sidebar_state = None
        self.inspecting = set()
        self.sidebar_rows = {}
        self.search = tk.StringVar()
        self.source_label = tk.StringVar(value="작업 루트를 먼저 지정하세요.")
        self.status = tk.StringVar(value="선택한 어셋의 Rig·Proxy·Image와 최종 목적지를 검사합니다.")
        self.create_widgets()
        self.window.after_idle(lambda: dark_title_bar(self.window))
        self.poll_id = self.window.after(50, self.poll_tasks)
        self.window.bind("<Destroy>", self.stop_polling, add=True)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        if self.path_entry.get():
            self.window.after_idle(lambda: self.load_root(startup=True))

    @property
    def project_path(self):
        return self.work_root / self.project

    def command(self, parent, title, callback, primary=False):
        button = ttk.Button(parent, text=title, command=callback, width=0, style="Primary.TButton" if primary else "TButton")
        self.controls.append(button)
        return button

    def combo(self, parent, variable, callback, width=16):
        box = ttk.Combobox(parent, textvariable=variable, state="readonly", width=width)
        box.bind("<<ComboboxSelected>>", callback)
        self.controls.append(box)
        return box

    def entry(self, parent, variable):
        field = ttk.Entry(parent, textvariable=variable)
        self.controls.append(field)
        return field

    def create_widgets(self):
        install_theme(self.window)
        self.window.title("AssetsUploader")
        apply_icon(self.window)
        fit_window(self.window, 1440, 875, 1100, 650)

        base = ttk.Frame(self.window, style="Base.TFrame")
        self.screen_margin = 0
        self.window.bind("<Configure>", lambda event: self.fit_main_margin(event, base), add=True)
        base.pack(fill="both", expand=True)
        base.columnconfigure(0, weight=1)
        base.rowconfigure(2, weight=1)
        self.build_paths(base).grid(row=0, column=0, sticky="ew", pady=(0, 9))
        self.build_banner(base)

        panes = self.splitter(base, BG, 10)
        panes.grid(row=2, column=0, sticky="nsew")
        left, right = panel(panes), panel(panes)
        panes.add(left, minsize=scaled(self.window, 400), stretch="always")
        panes.add(right, minsize=scaled(self.window, 420), stretch="always")
        self.place_sash(panes, lambda width: round(width * 0.46))
        self.build_catalog(left)
        self.build_queue(right)

        footer = panel(base)
        footer.grid(row=3, column=0, sticky="ew", pady=(9, 0))
        self.preview_button = self.command(footer, "전송 미리보기 →", self.preview, primary=True)
        self.preview_button.pack(side="right", padx=12, pady=7)
        self.inspect_button = self.command(footer, "선택 어셋 검사", self.inspect_pending)
        self.inspect_button.pack(side="right", pady=7)
        self.progress = ttk.Progressbar(footer, mode="indeterminate", length=110)
        selection = ttk.Frame(footer, padding=(12, 5))
        selection.pack(side="left", fill="x", expand=True)
        self.selection_summary = tk.StringVar()
        ttk.Label(selection, textvariable=self.selection_summary, font=("맑은 고딕", 10, "bold")).pack(anchor="w")
        ttk.Label(selection, textvariable=self.status, style="Subtle.TLabel", wraplength=575).pack(anchor="w")
        self.build_pending_panel(base).grid(row=4, column=0, sticky="ew", pady=(9, 0))
        self.draw_lists()

    def splitter(self, parent, color, width):
        """A horizontal splitter whose divider the user can drag to resize the panes on either side."""
        return tk.PanedWindow(parent, orient="horizontal", bg=color, bd=0, sashwidth=scaled(self.window, width),
                              sashrelief="flat", opaqueresize=True, showhandle=False)

    @staticmethod
    def place_sash(panes, position):
        """Put the first divider at its starting position once the splitter has a real width."""
        placed = []

        def place(event):
            if not placed and event.width > 100:
                placed.append(True)
                panes.after_idle(lambda: panes.sash_place(0, position(event.width), 1))

        panes.bind("<Configure>", place, add=True)

    def fit_main_margin(self, event, body):
        if event.widget is not self.window:
            return
        margin = scaled(self.window, 30 if event.width >= scaled(self.window, 1150) else 15)
        if self.screen_margin != margin:
            self.screen_margin = margin
            body.configure(padding=(margin, scaled(self.window, 10)))

    def build_paths(self, parent):
        section = panel(parent)
        row = ttk.Frame(section, padding=(12, 8))
        row.pack(fill="x")
        row.columnconfigure(4, weight=1, minsize=scaled(self.window, 80))
        row.columnconfigure(7, weight=3, minsize=scaled(self.window, 180))
        ttk.Label(row, text="프로젝트", style="Field.TLabel").grid(row=0, column=0, padx=(0, 7))
        self.project_box = self.combo(row, self.project_entry, self.change_project, width=12)
        self.project_box.grid(row=0, column=1)
        ttk.Separator(row, orient="vertical").grid(row=0, column=2, sticky="ns", padx=11)
        ttk.Label(row, text="원본", style="Field.TLabel").grid(row=0, column=3, padx=(0, 7))
        ttk.Entry(row, textvariable=self.source_label, state="readonly", style="Path.TEntry", width=6).grid(
            row=0, column=4, sticky="ew")
        ttk.Label(row, text="➜", foreground=RED, font=("맑은 고딕", 12, "bold")).grid(row=0, column=5, padx=9)
        ttk.Label(row, text="공유 상위 경로", style="Field.TLabel").grid(row=0, column=6, padx=(0, 7))
        self.favorite_box = ttk.Combobox(row, textvariable=self.share, style="Path.TCombobox", width=8)
        self.favorite_box.bind("<<ComboboxSelected>>", self.select_favorite)
        self.controls.append(self.favorite_box)
        self.favorite_box.grid(row=0, column=7, sticky="ew")
        self.command(row, "폴더 선택", self.choose_share).grid(row=0, column=8, padx=(7, 0))
        self.star_button = self.command(row, "☆ 즐겨찾기 저장", self.save_favorite)
        self.star_button.grid(row=0, column=9, padx=(6, 0))
        self.share.trace_add("write", lambda *_: self.update_star())
        self.root_button = self.command(row, "⚙ 루트 설정", self.root_settings)
        self.root_button.grid(row=0, column=10, padx=(12, 0))
        return section

    def build_banner(self, parent):
        self.banner = tk.Frame(parent, highlightthickness=1)
        self.banner_label = tk.Label(self.banner, anchor="w", justify="left", font=BODY_FONT, padx=10, pady=8)
        self.banner_label.pack(side="left", fill="x", expand=True)
        self.banner_button = ttk.Button(self.banner, width=0)
        self.banner_label.bind("<Configure>", lambda event: self.banner_label.configure(wraplength=max(240, event.width - 24)))
        self.banner.grid(row=1, column=0, sticky="ew", pady=(0, 9))
        self.banner.grid_remove()

    def show_banner(self, kind, text, button=None, command=None):
        background, foreground, edge = {"err": ("#2a1317", "#ff8a95", "#5a1f27"),
                                        "warn": ("#2a2110", AMBER, "#4a3a15")}[kind]
        self.banner.configure(bg=background, highlightbackground=edge, highlightcolor=edge)
        self.banner_label.configure(text=f"⚠  {text}", bg=background, fg=foreground)
        if button:
            self.banner_button.configure(text=button, command=command)
            self.banner_button.pack(side="right", padx=9, pady=6)
        else:
            self.banner_button.pack_forget()
        self.banner.grid()

    def hide_banner(self):
        self.banner.grid_remove()

    def build_pending_panel(self, parent):
        outer = panel(parent)
        tk.Frame(outer, bg=RED, width=3).pack(side="left", fill="y")
        section = ttk.Frame(outer)
        section.pack(side="left", fill="both", expand=True)
        heading = ttk.Frame(section, padding=(12, 4))
        heading.pack(fill="x")
        ttk.Label(heading, text="전송 대기열", style="Heading.TLabel").pack(side="left")
        self.transfer_counts = tk.StringVar(value="대기 0 · 전송 중 0 · 실패 0")
        ttk.Label(heading, textvariable=self.transfer_counts, style="Subtle.TLabel").pack(side="left", padx=10)
        disclosure = ttk.Button(heading, text="상세 보기", style="Quiet.TButton")
        disclosure.pack(side="right")
        self.cancel_button = ttk.Button(heading, text="전송 취소", command=self.cancel_transfer, state="disabled")
        self.cancel_button.pack(side="right", padx=4)
        self.open_share_button = ttk.Button(heading, text="전송된 폴더 경로 보기", command=self.open_share, state="disabled")
        self.open_share_button.pack(side="right")
        progress = ttk.Frame(section, padding=(12, 0, 12, 7))
        progress.pack(fill="x")
        self.transfer_progress = tk.StringVar(value="0% · 0 / 0개 처리")
        self.transfer_eta = tk.StringVar(value="예상 남은 시간 —")
        ttk.Label(progress, textvariable=self.transfer_progress, style="Subtle.TLabel").pack(side="left")
        ttk.Label(progress, textvariable=self.transfer_eta, style="Subtle.TLabel").pack(side="right")
        self.transfer_bar = ttk.Progressbar(progress, maximum=100, value=0)
        self.transfer_bar.pack(side="left", fill="x", expand=True, padx=10)

        details = ttk.Frame(section)
        self.transfer_current = tk.StringVar(value="대기 항목이 없습니다.")
        ttk.Label(details, textvariable=self.transfer_current, wraplength=800, padding=(12, 4)).pack(anchor="w")
        self.log_entries = {}
        self.log_filter = "전체"
        self.log_dirty = False
        self.log_chips = ttk.Frame(details, padding=(12, 0))
        self.log_chips.pack(fill="x")
        box, self.log_tree = table(details, (("state", "상태", 88), ("path", "어셋 / 상대 경로", 470), ("details", "상세", 330)),
                                   height=5, stretch=("path", "details"))
        box.pack(fill="x", padx=12, pady=(4, 0))
        self.log_tree.tag_configure("active", foreground=FOCUS)
        actions = ttk.Frame(details, padding=(12, 5))
        actions.pack(fill="x")
        self.retry_button = ttk.Button(actions, text="실패 파일 재시도", command=self.retry, state="disabled")
        self.retry_button.pack(side="right")
        self.verify_button = ttk.Button(actions, text="보류 파일 확인", command=self.verify, state="disabled")
        self.verify_button.pack(side="right", padx=5)
        self.copy_updates_button = ttk.Button(actions, text="업데이트 어셋 복사", command=self.copy_updates, state="disabled")
        self.copy_updates_button.pack(side="right")
        self.render_log()

        def toggle():
            if details.winfo_manager():
                details.pack_forget()
                disclosure.configure(text="상세 보기")
            else:
                details.pack(fill="x")
                disclosure.configure(text="상세 닫기")

        disclosure.configure(command=toggle)
        return outer

    def build_catalog(self, parent):
        heading = ttk.Frame(parent)
        heading.pack(fill="x", padx=11, pady=(7, 5))
        ttk.Label(heading, text="어셋 탐색", style="Heading.TLabel").pack(side="left")
        self.command(heading, "↻ 새로고침", self.refresh).pack(side="right")
        body = self.splitter(parent, PANEL, 8)
        body.pack(fill="both", expand=True)
        side = ttk.Frame(body, padding=(11, 0, 0, 11))
        content = ttk.Frame(body)
        body.add(side, minsize=scaled(self.window, 96), stretch="never")
        body.add(content, minsize=scaled(self.window, 260), stretch="always")
        self.place_sash(body, lambda _width: scaled(self.window, 168))
        ttk.Label(side, text="구분", style="Subtle.TLabel").pack(anchor="w", padx=4, pady=(0, 5))
        holder = ttk.Frame(side)
        holder.pack(fill="both", expand=True)
        holder.rowconfigure(0, weight=1)
        holder.columnconfigure(0, weight=1)
        self.category_tree = ttk.Treeview(holder, columns=("count",), show="tree", selectmode="browse", style="Side.Treeview",
                                          height=8)
        self.category_tree.column("#0", width=scaled(self.window, 100), minwidth=scaled(self.window, 70))
        self.category_tree.column("count", width=scaled(self.window, 36), minwidth=scaled(self.window, 30), anchor="e", stretch=False)
        self.category_tree.grid(row=0, column=0, sticky="nsew")
        bar = scrollbar(holder, self.category_tree.yview)
        self.category_tree.configure(yscrollcommand=track_scroll(bar))
        bar.grid(row=0, column=1, sticky="ns")
        self.category_tree.bind("<<TreeviewSelect>>", self.select_category)

        filters = ttk.Frame(content)
        filters.pack(fill="x", padx=11, pady=(0, 6))
        self.command(filters, "이름 붙여넣기", self.paste).pack(side="right", padx=(6, 0))
        ttk.Label(filters, text="⌕", style="Subtle.TLabel", font=("Segoe UI Symbol", 12)).pack(side="left", padx=(2, 4))
        search = self.entry(filters, self.search)
        search.pack(side="left", fill="x", expand=True)
        self.search.trace_add("write", lambda *_: self.draw_lists())
        box, self.catalog_tree = table(content, (("check", "선택", 44), ("category", "구분", 90), ("name", "어셋명", 200)), scroll_x=False)
        box.pack(fill="both", expand=True, padx=(0, 1))
        empty_notice(self.catalog_tree)
        self.catalog_tree.heading("#0", command=self.toggle_visible)
        bind_checks(self.catalog_tree, self.toggle_catalog_row, self.toggle_visible)
        self.bind_path_menu(self.catalog_tree, self.catalog_rows)

    def select_category(self, _event):
        selected = self.category_tree.selection()
        category = self.sidebar_rows.get(selected[0]) if selected else None
        if category is not None and category != self.category.get():
            self.category.set(category)
            self.draw_lists()

    def render_sidebar(self):
        totals = Counter(asset.category for asset in self.catalog.assets)
        snapshot = (tuple((name, totals[name]) for name in self.catalog.categories), len(self.catalog.assets))
        tree = self.category_tree
        if snapshot != self.sidebar_state:
            self.sidebar_state = snapshot
            tree.delete(*tree.get_children())
            self.sidebar_rows.clear()
            for category, label, number in (("전체 구분", "전체", len(self.catalog.assets)),
                                            *((name, name, totals[name]) for name in self.catalog.categories)):
                self.sidebar_rows[tree.insert("", "end", text=label, values=(number,))] = category
        # Only the highlight follows the current choice; the rows stay in place while the user clicks around.
        row = next((row for row, category in self.sidebar_rows.items() if category == self.category.get()), None)
        if row is not None and tree.selection() != (row,):
            tree.selection_set(row)
            tree.see(row)

    def build_queue(self, parent):
        heading = ttk.Frame(parent)
        heading.pack(fill="x", padx=11, pady=(7, 5))
        self.queue_title = tk.StringVar(value="0")
        ttk.Label(heading, text="전송 목록", style="Heading.TLabel").pack(side="left")
        ttk.Label(heading, textvariable=self.queue_title, style="Count.TLabel").pack(side="left", padx=6)
        clear = self.command(heading, "전체 비우기", self.clear_queue)
        clear.pack(side="right")
        self.remove_button = self.command(heading, "선택 비우기", self.remove_marked)
        self.remove_button.pack(side="right", padx=5)
        self.queue_filters = tk.Frame(parent, bg=PANEL)
        self.queue_filters.pack(fill="x", padx=11, pady=(0, 6))
        columns = (("check", "제거", 44), ("category", "구분", 82), ("name", "어셋명", 110), ("rig", "Rig", 44),
                   ("proxy", "Proxy", 52), ("image", "Image", 52), ("status", "검사 결과", 235), ("remove", "", 32))
        box, self.queue_tree = table(parent, columns, scroll_x=False, stretch=("category", "name", "status"))
        box.pack(fill="both", expand=True)
        empty_notice(self.queue_tree)
        self.queue_tree.heading("#0", command=self.mark_visible)
        bind_checks(self.queue_tree, self.toggle_queue_row, self.mark_visible)
        remove_column = f"#{[name for name, _, _ in columns if name != 'check'].index('remove') + 1}"

        def remove_row(event):
            row = self.queue_tree.identify_row(event.y)
            if row and self.queue_tree.identify_column(event.x) == remove_column and (asset := self.queue_rows.get(row)):
                self.change_picks((asset,), False)
                return "break"

        self.queue_tree.bind("<Button-1>", remove_row, add=True)

        def explain(_event):
            selected = self.queue_tree.selection()
            if selected and (asset := self.queue_rows.get(selected[0])) is not None:
                self.status.set(detail_text(asset, self.picked.get(asset), self.layout))

        # Only the user's own clicks and arrow keys; redrawing the list re-selects rows and must not overwrite messages.
        for sequence in ("<ButtonRelease-1>", "<KeyRelease-Up>", "<KeyRelease-Down>"):
            self.queue_tree.bind(sequence, explain, add=True)
        self.bind_path_menu(self.queue_tree, self.queue_rows)

    def render_status_tabs(self, counts):
        current = self.queue_filter.get()
        tabs = [("전체", "전체", INK, len(self.picked))]
        for key, color in (("정상", GREEN), ("일부 누락", AMBER), ("전송 불가", BAD), ("검사 보류", MUTED)):
            if counts[key] or key != "검사 보류":
                tabs.append((key, STATUS_LABEL.get(key, key), color, counts[key]))
        snapshot = (current, tuple((key, number) for key, _, _, number in tabs))
        if self.queue_filter_state == snapshot:
            return
        self.queue_filter_state = snapshot
        for child in self.queue_filters.winfo_children():
            child.destroy()

        def choose(key):
            if key != self.queue_filter.get():
                self.queue_filter.set(key)
                self.draw_lists()

        for key, label, color, number in tabs:
            active = key == current
            tab = tk.Frame(self.queue_filters, bg=PANEL, cursor="hand2")
            text = tk.Label(tab, text=f"{label} {number}", bg=PANEL, fg=color if key != "전체" or active else MUTED,
                            font=("맑은 고딕", 10, "bold" if active else "normal"), padx=11, pady=4)
            text.pack()
            tk.Frame(tab, bg=RED if active else PANEL, height=2).pack(fill="x")
            tab.pack(side="left")
            for widget in (tab, text):
                widget.bind("<Button-1>", lambda _event, value=key: choose(value))

    def bind_path_menu(self, tree, rows):
        menu = tk.Menu(self.window, tearoff=False, bg=PANEL, fg=INK, activebackground="#2a2a30", activeforeground=INK,
                       disabledforeground=AMBER, font=("맑은 고딕", 10), borderwidth=1, relief="solid")

        def popup(event, keyboard=False):
            if not self.project:
                return
            row = tree.focus() if keyboard else tree.identify_row(event.y)
            if row not in rows:
                return
            path = rows[row].source(self.project_path, self.layout)
            menu.delete(0, "end")
            asset = rows[row]
            menu.add_command(label=f"  {asset.category} / {asset.name}  ", state="disabled", font=("맑은 고딕", 10, "bold"))
            menu.add_separator()
            menu.add_command(label="  원본 폴더를 탐색기에서 열기  ", command=lambda: show_path(self.window, path))
            menu.add_command(label="  원본 경로 복사  ", command=lambda: self.copy_text(str(path)))
            tree.selection_set(row)
            tree.focus(row)
            x, y = event.x_root, event.y_root
            if keyboard and (bounds := tree.bbox(row)):
                x, y = tree.winfo_rootx() + bounds[0], tree.winfo_rooty() + bounds[1] + bounds[3]
            try:
                menu.tk_popup(x, y)
            finally:
                menu.grab_release()
            return "break"

        tree.bind("<Button-3>", popup)
        tree.bind("<Shift-F10>", lambda event: popup(event, True))

    def open_share(self):
        if self.transfer_paths is not None:
            show_path(self.window, self.transfer_paths.target_root)

    def copy_text(self, text):
        self.window.clipboard_clear()
        self.window.clipboard_append(text)
        self.status.set("클립보드에 복사했습니다.")

    def run(self, label, task, done, parent=None, ended=None, failed=None, *, loading_root=False, spinner=True):
        if self.busy and not (self.loading_root and loading_root):
            return
        self.task_id += 1
        task_id = self.task_id
        self.busy = True
        self.loading_root = loading_root
        for control in self.controls:
            control.state(["!disabled" if loading_root and control is self.root_button else "disabled"])
        self.status.set(label)
        if spinner and not self.progress.winfo_manager():
            self.progress.pack(side="right", padx=8)
            self.progress.start(14)

        def worker():
            try:
                value = task()
            except Exception as error:
                self.tasks.put((task_id, done, None, error, parent, ended, failed))
            else:
                self.tasks.put((task_id, done, value, None, parent, ended, failed))

        Thread(target=worker, daemon=True).start()

    def poll_tasks(self):
        self.poll_id = None
        try:
            task_id, done, value, error, parent, ended, failed = self.tasks.get_nowait()
        except Empty:
            self.poll_id = self.window.after(50, self.poll_tasks)
            return
        if task_id != self.task_id:
            self.poll_id = self.window.after(50, self.poll_tasks)
            return
        self.busy = False
        self.loading_root = False
        self.progress.stop()
        self.progress.pack_forget()
        for control in self.controls:
            control.state(["!disabled"])
        try:
            if error is None:
                done(value)
            elif failed is not None and isinstance(error, OSError):
                failed(error)
            elif parent is None or parent.winfo_exists():
                self.status.set("조회 실패")
                messagebox.showerror("조회 실패", str(error), parent=parent or self.window)
        finally:
            if ended is not None:
                ended()
            self.draw_lists()
            self.poll_id = self.window.after(50, self.poll_tasks)

    def stop_polling(self, event):
        if event.widget is self.window and self.poll_id is not None:
            self.window.after_cancel(self.poll_id)
            self.poll_id = None

    def root_settings(self):
        window = tk.Toplevel(self.window, background=BG)
        window.title("작업 루트 설정")
        window.transient(self.window)
        window.minsize(min(scaled(window, 570), window.winfo_screenwidth() - 30), 0)
        body = ttk.Frame(window, padding=15)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="프로젝트 폴더들이 있는 작업 루트", style="Heading.TLabel").pack(anchor="w", pady=(0, 8))
        chosen = tk.StringVar(value=self.path_entry.get())
        fields = ttk.Frame(body)
        fields.pack(fill="x")
        entry = ttk.Entry(fields, textvariable=chosen, style="Path.TEntry")
        entry.pack(side="left", fill="x", expand=True)

        def browse():
            if path := filedialog.askdirectory(parent=window, title="작업 루트 선택",
                                               initialdir=self.settings.path.anchor, mustexist=True):
                chosen.set(path)

        def apply():
            path = self.parse_root(chosen.get())
            if path is None:
                messagebox.showerror("작업 루트", "작업 루트의 절대 경로를 입력하세요.", parent=window)
                entry.focus_set()
                return
            self.path_entry.set(str(path))
            window.destroy()
            self.load_root()

        ttk.Button(fields, text="폴더 선택", command=browse).pack(side="right", padx=(6, 0))
        hint = tk.StringVar()
        ttk.Label(body, textvariable=hint, style="Subtle.TLabel", wraplength=scaled(window, 520)).pack(anchor="w", pady=(6, 0))
        ttk.Label(body, text="폴더 프로필", style="Heading.TLabel").pack(anchor="w", pady=(14, 6))
        profile = ttk.Frame(body)
        profile.pack(fill="x")
        profile_text = tk.StringVar()
        dot = ttk.Label(profile, text="●")
        dot.pack(side="left", padx=(0, 8))

        def show_profile():
            demo = self.layout == DEMO_LAYOUT
            dot.configure(foreground=BAD if demo else GREEN)
            profile_text.set(f"{'공개 데모 구성' if demo else '로컬 프로필'} · 어셋 폴더 '{self.layout.catalog_folder}'")
            hint.set(f"바로 아래 폴더 중 '{self.layout.catalog_folder}'를 가진 폴더를 프로젝트로 인식합니다.")

        def load_profile():
            if self.import_profile(window):
                show_profile()
                messagebox.showinfo("폴더 프로필", "프로필을 사용자 설정 폴더에 저장하고 적용했습니다.", parent=window)

        show_profile()
        ttk.Label(profile, textvariable=profile_text).pack(side="left")
        ttk.Button(profile, text="프로필 불러오기", command=load_profile).pack(side="right")
        actions = ttk.Frame(body)
        actions.pack(fill="x", pady=(10, 0))
        ttk.Button(actions, text="프로젝트 불러오기", style="Primary.TButton", command=apply).pack(side="right")
        ttk.Button(actions, text="취소", style="Quiet.TButton", command=window.destroy).pack(side="right", padx=5)
        window.bind("<Return>", lambda _event: apply())
        window.bind("<Escape>", lambda _event: window.destroy())
        window.grab_set()
        entry.focus_set()
        window.after_idle(lambda: dark_title_bar(window))

    def choose_share(self):
        if path := filedialog.askdirectory(parent=self.window, title="UNC 공유 상위 경로 선택"):
            try:
                self.share.set(str(planner.unc_path(path)))
            except ValueError as error:
                messagebox.showerror("공유 상위 경로", str(error), parent=self.window)

    def may_clear(self):
        return not self.picked or messagebox.askokcancel("프로젝트 변경", "전송 목록을 비우고 이동할까요?", parent=self.window)

    @staticmethod
    def parse_root(value):
        value = value.strip()
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        path = Path(value)
        return path if path.is_absolute() and ".." not in path.parts else None

    def load_root(self, startup=False):
        path = self.parse_root(self.path_entry.get())
        if path is None:
            if startup:
                self.status.set("저장된 작업 루트가 올바르지 않습니다. 작업 루트 설정에서 새 경로를 지정하세요.")
            else:
                messagebox.showerror("작업 루트", "작업 루트의 절대 경로를 입력하세요.", parent=self.window)
            return
        if path == self.work_root and self.project and not self.loading_root and not self.profile_changed:
            self.refresh()
            return
        if not self.may_clear():
            self.path_entry.set(str(self.work_root))
            return

        self.profile_changed = False

        def read_root():
            names, errors = catalog.projects(path, self.layout)
            return names, errors, path.resolve(strict=True), not names and catalog.is_project(path, self.layout)

        def loaded(value):
            names, errors, resolved_root, too_low = value
            warning = ""
            try:
                self.settings.remember(path, resolved_root=resolved_root)
            except (OSError, ValueError) as error:
                warning = f"설정 저장 실패 · {error}"
            self.work_root = path
            self.path_entry.set(str(path))
            self.project_box.configure(values=names)
            self.set_project("", catalog.Catalog((), (), {}))
            extra = f" · 조회 실패 {', '.join(errors)}" if errors else ""
            text = (f"프로젝트 {len(names)}개{extra} · 프로젝트를 선택하면 어셋 목록을 읽습니다" if names else f"프로젝트 0개{extra}") if not warning else warning
            self.hide_banner()
            if too_low:
                self.show_banner("warn", f"선택한 폴더 안에 '{self.layout.catalog_folder}'가 있습니다. 이 폴더는 프로젝트입니다. "
                                 "한 단계 위 폴더를 작업 루트로 지정하세요.", "루트 설정", self.root_settings)
            elif not names and self.layout == DEMO_LAYOUT:
                self.show_banner("err", self.demo_notice(), "프로필 불러오기", self.import_profile_and_reload)
            self.status.set(text + self.catalog_warning())

        def unavailable(error):
            code = getattr(error, "winerror", None)
            detail = f" (Windows 오류 {code})" if code else ""
            self.source_label.set("작업 루트 연결 확인 필요")
            self.status.set(f"작업 루트를 열 수 없습니다{detail}. 연결한 뒤 새로고침하거나 작업 루트 설정에서 경로를 바꾸세요.")

        self.run("프로젝트 목록 확인 중…", read_root, loaded, failed=unavailable if startup else None, loading_root=True)

    def set_project(self, name, inventory):
        self.project = name
        self.project_entry.set(name)
        self.catalog = inventory
        self.picked.clear()
        self.marked.clear()
        self.category.set("전체 구분")
        self.queue_filter.set("전체")
        self.search.set("")
        self.source_label.set(str(self.project_path / self.layout.catalog_folder) if name else self.no_project_text())
        self.sync_favorites()

    def change_project(self, _event):
        name = self.project_entry.get()
        if name == self.project:
            return
        self.project_entry.set(self.project)
        if not self.may_clear():
            return

        def loaded(inventory):
            self.set_project(name, inventory)
            self.status.set(f"{name} · 구분 {len(inventory.categories)}개" + self.catalog_warning())

        self.run("어셋 목록 확인 중…", lambda: catalog.read_catalog(self.work_root / name, self.layout), loaded)

    def sync_favorites(self):
        values = self.settings.favorites(self.work_root, self.project) if self.project else {}
        current = values.get("current", "")
        self.favorite_box.configure(values=values.get("paths", ()))
        self.share.set(current)
        self.update_star()

    def update_star(self):
        saved = self.settings.favorites(self.work_root, self.project).get("paths", ()) if self.project else ()
        text = self.share.get().strip().strip('"')
        known = {os.path.normcase(str(value)).rstrip("\\") for value in saved}
        starred = bool(text) and os.path.normcase(text).rstrip("\\") in known
        self.star_button.configure(text="★ 즐겨찾기됨" if starred else "☆ 즐겨찾기 저장",
                                   style="Starred.TButton" if starred else "TButton")

    def select_favorite(self, _event):
        self.save_favorite()

    def save_favorite(self):
        if not self.project:
            return
        try:
            share = str(planner.unc_path(self.share.get()))
            self.settings.remember(self.work_root, self.project, share)
        except (OSError, ValueError) as error:
            messagebox.showerror("즐겨찾기 저장", str(error), parent=self.window)
        else:
            self.sync_favorites()
            self.status.set("이 프로젝트의 공유 경로 즐겨찾기를 저장했습니다.")

    def import_profile(self, parent):
        """Ask for a layout profile, keep a validated copy in the user's settings folder and use it."""
        if not (file := filedialog.askopenfilename(parent=parent, title="폴더 프로필 선택",
                                                   filetypes=(("JSON", "*.json"), ("모든 파일", "*.*")))):
            return False
        try:
            self.layout = install_layout(Path(file), self.settings.path)
        except (OSError, ValueError) as error:
            messagebox.showerror("폴더 프로필", f"프로필을 적용하지 못했습니다.\n{error}", parent=parent)
            return False
        self.profile_changed = True
        return True

    def import_profile_and_reload(self):
        if self.import_profile(self.window):
            self.load_root()

    def demo_notice(self):
        return ("업무용 폴더 프로필(layout.local.json)이 없어 공개 데모 구성으로 동작 중입니다. "
                "작업 루트 설정의 '프로필 불러오기'로 승인된 프로필을 지정하세요.")

    def no_project_text(self):
        return "프로젝트 없음"

    def catalog_warning(self):
        return f" · 구분 조회 실패 {', '.join(self.catalog.errors)}" if self.catalog.errors else ""

    def visible_assets(self):
        category = self.category.get()
        query = self.search.get().strip().casefold()
        return [asset for asset in self.catalog.assets if (category == "전체 구분" or asset.category == category)
                and query in asset.name.casefold()]

    def visible_queue(self):
        status = self.queue_filter.get()
        return [asset for asset, result in self.picked.items()
                if status == "전체" or (result is not None and result.status == status)]

    def draw_lists(self):
        counts = Counter(asset.category for asset in self.picked)
        states = Counter(result.status for result in self.picked.values() if result)
        if self.category.get() != "전체 구분" and self.category.get() not in self.catalog.categories:
            self.category.set("전체 구분")
        if self.queue_filter.get() != "전체" and not states[self.queue_filter.get()]:
            self.queue_filter.set("전체")
        self.render_sidebar()
        self.render_status_tabs(states)

        shown = self.visible_assets()
        rows = ((asset, (mark(asset in self.picked), asset.category, asset.name),
                 ("checked",) if asset in self.picked else ()) for asset in shown)
        fill_rows(self.catalog_tree, rows, self.catalog_rows)
        show_empty(self.catalog_tree, "" if shown else (
            (("프로젝트를 선택하세요.\n위쪽 프로젝트 목록에서 고르면 어셋을 읽습니다." if self.project_box.cget("values") else
              "프로젝트가 없습니다.\n작업 루트와 폴더 프로필을 확인하세요.") if not self.project else "표시할 어셋이 없습니다.")))
        check_heading(self.catalog_tree, sum(asset in self.picked for asset in shown), len(shown))

        shown_queue = self.visible_queue()
        rows = []
        for asset in shown_queue:
            result = self.picked[asset]
            tags = ("checked",) if asset in self.marked else ()
            if result is None:
                cells = ("…", "…", "…", "● 검사 중" if asset in self.inspecting else "○ 검사 전")
            else:
                cells = (*(group_cell(group) for group in result.groups), status_cell(result))
                if result.status == "전송 불가":
                    tags += ("bad",)
                elif result.status != "정상":
                    tags += ("warning",)
            rows.append((asset, (mark(asset in self.marked), asset.category, asset.name, *cells, "✕"), tags))
        fill_rows(self.queue_tree, rows, self.queue_rows)
        show_empty(self.queue_tree, "" if shown_queue else (
            "전송 목록이 비어 있습니다.\n왼쪽에서 어셋을 선택하세요." if not self.picked else "이 상태의 어셋이 없습니다."))
        check_heading(self.queue_tree, sum(asset in self.marked for asset in shown_queue), len(shown_queue))
        self.queue_title.set(str(len(self.picked)))
        partial, empty = states["일부 누락"], states["전송 불가"]
        waiting = sum(result is None and asset not in self.inspecting for asset, result in self.picked.items())
        notes = ((f" · 일부 비어 있음 {partial}개" if partial else "") + (f" · 전부 비어 있음 {empty}개" if empty else "")
                 + (f" · 검사 전 {waiting:,}개" if waiting else ""))
        self.selection_summary.set(f"{len(self.picked)}개 어셋 · {len(counts)}개 구분{notes}")
        held = any(result.state == transfer.State.HELD for result in self.transfer_results)
        self.inspect_button.state(["!disabled" if waiting and not self.busy else "disabled"])
        self.preview_button.state(["!disabled" if self.picked and not self.busy and not held else "disabled"])
        self.remove_button.state(["!disabled" if self.marked and not self.busy else "disabled"])

    def change_picks(self, assets, add):
        if self.busy:
            return
        if add:
            new = tuple(asset for asset in assets if asset not in self.picked)
            if new:
                self.picked.update(dict.fromkeys(new))
                if len(new) <= LAZY_INSPECTION:
                    self.inspect_assets(new, self.picked.update)
                else:
                    self.status.set(f"어셋 {len(new):,}개를 담았습니다. 검사는 하지 않았습니다. "
                                    "'선택 어셋 검사'를 누르거나 전송 미리보기에서 검사합니다.")
        else:
            for asset in assets:
                self.picked.pop(asset, None)
                self.marked.discard(asset)
        self.draw_lists()

    def toggle_catalog_row(self, row):
        if (asset := self.catalog_rows.get(row)) is None:
            return
        self.catalog_tree.focus(row)
        self.catalog_tree.selection_set(row)
        self.change_picks((asset,), asset not in self.picked)

    def toggle_visible(self):
        shown = self.visible_assets()
        self.change_picks(shown, not all(asset in self.picked for asset in shown))

    def toggle_queue_row(self, row):
        if self.busy or (asset := self.queue_rows.get(row)) is None:
            return
        self.queue_tree.focus(row)
        self.queue_tree.selection_set(row)
        self.marked.symmetric_difference_update((asset,))
        self.draw_lists()

    def mark_visible(self):
        if self.busy:
            return
        shown = self.visible_queue()
        if all(asset in self.marked for asset in shown):
            self.marked.difference_update(shown)
        else:
            self.marked.update(shown)
        self.draw_lists()

    def remove_marked(self):
        self.change_picks(tuple(self.marked), False)

    def clear_queue(self):
        self.change_picks(tuple(self.picked), False)

    def inspect_assets(self, assets, callback, parent=None, ended=None):
        project = self.project_path
        self.inspecting.update(assets)

        def loaded(results):
            self.status.set(f"{len(results)}개 어셋 검사 완료" + self.catalog_warning())
            callback(results)

        def finished():
            self.inspecting.difference_update(assets)
            if ended is not None:
                ended()

        self.run(f"{len(assets):,}개 어셋 검사 중…", lambda: {asset: planner.inspect(project, asset, self.layout) for asset in assets},
                 loaded, parent, finished)

    def inspect_pending(self):
        pending = tuple(asset for asset, result in self.picked.items() if result is None and asset not in self.inspecting)
        if pending and not self.busy:
            self.inspect_assets(pending, self.picked.update)

    def refresh(self):
        if not self.project:
            if self.path_entry.get():
                self.load_root()
            return
        project, chosen = self.project_path, tuple(asset for asset, result in self.picked.items() if result is not None)

        def read():
            inventory = catalog.read_catalog(project, self.layout)
            return inventory, {asset: planner.inspect(project, asset, self.layout) for asset in chosen}

        def loaded(value):
            self.catalog, results = value
            self.picked.update(results)
            self.status.set(f"새로고침 완료 · 담은 어셋 {len(chosen)}개 확인" + self.catalog_warning())

        self.run("어셋 목록과 전송 목록 새로고침 중…", read, loaded)

    def paste(self):
        if self.project:
            PasteDialog(self)

    def preview(self):
        if not self.picked or self.busy or any(result.state == transfer.State.HELD for result in self.transfer_results):
            return
        try:
            share = planner.unc_path(self.share.get())
        except ValueError as error:
            messagebox.showerror("공유 상위 경로", str(error), parent=self.window)
            return

        def loaded(results):
            self.picked.update(results)
            PreviewDialog(self, share, results)

        missing = tuple(asset for asset, result in self.picked.items() if result is None)
        if missing:
            self.inspect_assets(missing, lambda results: loaded({**self.picked, **results}))
        else:
            loaded(self.picked.copy())

    def close(self):
        if self.transfer_cancel is None:
            self.window.destroy()
        elif self.cancel_transfer():
            self.close_after_transfer = True

    def cancel_transfer(self):
        if self.transfer_cancel is None:
            return False
        if self.transfer_cancel.is_set() or messagebox.askyesno(
            "전송 취소", "진행 중인 작업을 중단할까요? 완료한 파일은 유지됩니다.", parent=self.window
        ):
            self.transfer_cancel.set()
            self.transfer_current.set("작업 중단 요청 · 현재 파일 정리 중…")
            self.cancel_button.state(["disabled"])
            return True
        return False

    def retry(self):
        items = tuple(result.item for result in self.transfer_results if result.state == transfer.State.FAILED)
        self.start_transfer(self.transfer_paths, items, merge=True)

    def verify(self):
        held = tuple(result for result in self.transfer_results if result.state == transfer.State.HELD)
        self.start_transfer(self.transfer_paths, held, merge=True, verify=True)

    def start_transfer(self, paths, items, *, merge=False, verify=False):
        if self.busy or not items:
            return
        self.transfer_paths = paths
        self.transfer_cancel = cancel = Event()
        notices = Queue()
        states = Counter()
        total = len(items)
        total_units = sum(max(1, (value.item if verify else value).file.size * 2) for value in items)
        started = monotonic()
        active = None
        processed = completed_units = current_units = current_extra = 0
        previous = self.transfer_results if merge else ()
        if not merge:
            self.transfer_results = ()
        self.cancel_button.state(["!disabled"])
        for button in (self.retry_button, self.verify_button, self.copy_updates_button, self.open_share_button):
            button.state(["disabled"])
        if not merge:
            self.log_entries.clear()
        for value in items:
            self.log_set(value.item if verify else value, "대기")

        def render():
            nonlocal active, processed, completed_units, current_units, current_extra, total_units
            while True:
                try:
                    event, value = notices.get_nowait()
                except Empty:
                    break
                if event == "start":
                    active = value
                    self.log_set(value, "전송 중")
                elif event == "bytes":
                    current_units += value
                elif event == "budget":
                    total_units += value
                    current_extra = value
                else:
                    states[value.state] += 1
                    self.log_set(value.item, value.state, value.note)
                    processed += 1
                    completed_units += max(1, value.item.file.size * 2) + current_extra
                    current_units = current_extra = 0
                    active = None
            working = self.transfer_cancel is cancel
            ended = not working
            self.render_log()
            units = completed_units + current_units
            ratio = (processed / total if verify else units / total_units)
            if working:
                ratio = min(0.999, ratio)
            percent = int(100 * ratio)
            if ended and cancel.is_set():
                self.transfer_progress.set(f"취소 · {states[transfer.State.DONE]:,} / {total:,}개 완료")
                percent = 100 * states[transfer.State.DONE] // total
            else:
                self.transfer_progress.set(f"{percent}% · {processed:,} / {total:,}개 처리")
            self.transfer_bar.configure(value=percent)
            self.transfer_counts.set(
                f"대기 {total - processed - bool(active) if working else 0} · 전송 중 {int(bool(active))}"
                f" · 실패 {states[transfer.State.FAILED]} · 보류 {states[transfer.State.HELD]}"
            )
            elapsed = monotonic() - started
            eta = "계산 중" if working else "—"
            if working and not verify and elapsed >= 1 and 0 < ratio < 1:
                remaining = round(elapsed * (1 / ratio - 1))
                minutes, seconds = divmod(remaining, 60)
                eta = f"약 {minutes}분 {seconds}초" if minutes else f"약 {seconds}초"
            self.transfer_eta.set(f"예상 남은 시간 {eta}")
            if working:
                if active and not cancel.is_set():
                    label = f"{active.asset.category} / {active.asset.name} / {active.file.relative}"
                    self.transfer_current.set(label)
                self.window.after(125, render)

        def completed(results):
            combined = {result.item: result for result in previous}
            combined.update((result.item, result) for result in results)
            self.transfer_results = tuple(combined.values())
            for result in results:
                self.log_set(result.item, result.state, result.note)
            self.render_log(force=True)
            counts = Counter(result.state for result in self.transfer_results)
            label = " · ".join(f"{state} {counts[state]}개" for state in transfer.State if counts[state])
            self.transfer_current.set(label)
            self.status.set(label)
            self.retry_button.state(["!disabled" if counts[transfer.State.FAILED] else "disabled"])
            self.verify_button.state(["!disabled" if counts[transfer.State.HELD] else "disabled"])
            self.copy_updates_button.state(["!disabled" if transfer.update_lines(self.transfer_results) else "disabled"])
            self.open_share_button.state(["!disabled"])
            if results and not self.close_after_transfer:
                self.window.after(80, lambda: self.announce_finish(results, verify))

        def finished():
            self.transfer_cancel = None
            self.cancel_button.state(["disabled"])
            if self.close_after_transfer:
                self.window.after_idle(self.window.destroy)

        transfer_label = "보류 파일 확인 중…" if verify else "전송 중…"
        self.transfer_current.set(transfer_label)
        self.run(transfer_label, lambda: transfer.run(paths, items, cancel, lambda *event: notices.put(event),
                                                       verify=verify), completed, ended=finished, spinner=False)
        render()

    def announce_finish(self, results, verify):
        if not self.window.winfo_exists():
            return
        flash_taskbar(self.window)
        headline, detail, colour = finish_summary(results, verify)
        dialog = tk.Toplevel(self.window, background=BG)
        dialog.title("전송 완료")
        dialog.transient(self.window)
        dialog.resizable(False, False)
        body = ttk.Frame(dialog, padding=(24, 20))
        body.pack()
        ttk.Label(body, text=headline, style="Title.TLabel").pack(anchor="w")
        ttk.Label(body, text=detail, foreground=colour, font=("맑은 고딕", 11, "bold")).pack(anchor="w", pady=(10, 4))
        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=(16, 0))
        ok = ttk.Button(buttons, text="확인", style="Primary.TButton", command=dialog.destroy)
        ok.pack(side="right")
        ttk.Button(buttons, text="전송된 폴더 경로 보기", command=self.open_share).pack(side="right", padx=7)
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.bind("<Return>", lambda _event: dialog.destroy())
        self.window.update_idletasks()
        dialog.geometry("+%d+%d" % (self.window.winfo_rootx() + 160, self.window.winfo_rooty() + 120))
        ok.focus_set()
        dialog.grab_set()
        dialog.after_idle(lambda: dark_title_bar(dialog))

    def copy_updates(self):
        lines = transfer.update_lines(self.transfer_results)
        if lines:
            self.copy_text(lines)
            self.status.set("업데이트 어셋 목록을 복사했습니다.")

    def log_set(self, item, state, note=""):
        entry = (str(state), f"{item.asset.category} / {item.asset.name} / {item.file.relative}", note)
        if self.log_entries.get(item) != entry:
            self.log_entries[item] = entry
            self.log_dirty = True

    def render_log(self, force=False):
        if not (self.log_dirty or force or self.log_filter_state is None):
            return
        self.log_dirty = False
        counts = Counter(entry[0] for entry in self.log_entries.values())
        groups = (("전체", None), ("대기", "대기"), ("전송 중", "전송 중"), ("완료", str(transfer.State.DONE)),
                  ("실패", str(transfer.State.FAILED)), ("보류", str(transfer.State.HELD)))
        numbers = {label: (len(self.log_entries) if key is None else counts[key]) for label, key in groups}
        state = (self.log_filter, tuple(numbers.values()))
        if state != self.log_filter_state:
            self.log_filter_state = state
            for child in self.log_chips.winfo_children():
                child.destroy()
            for label, _key in groups:
                ttk.Button(self.log_chips, text=f"{label} {numbers[label]}", width=0,
                           style="Active.Chip.TButton" if label == self.log_filter else "Chip.TButton",
                           command=lambda value=label: self.set_log_filter(value)).pack(side="left", padx=(0, 5), pady=(0, 3))
        key = dict(groups)[self.log_filter]
        tags = {str(transfer.State.FAILED): "bad", str(transfer.State.HELD): "warning", str(transfer.State.CANCELLED): "muted",
                str(transfer.State.SKIPPED): "muted", "대기": "muted", "전송 중": "active"}
        tree = self.log_tree
        top = tree.yview()[0]
        tree.delete(*tree.get_children())
        for entry in self.log_entries.values():
            if key is None or entry[0] == key:
                tree.insert("", "end", values=entry, tags=(tags.get(entry[0], ""),))
        tree.yview_moveto(top)

    def set_log_filter(self, value):
        self.log_filter = value
        self.render_log(force=True)


class PasteDialog:
    def __init__(self, app):
        self.app = app
        self.rows = {}
        self.chosen = set()
        self.unknown = []
        self.ambiguous = 0
        self.summary = tk.StringVar()
        self.window = tk.Toplevel(app.window, background=BG)
        self.window.title("이름 붙여넣기")
        self.window.transient(app.window)
        fit_window(self.window, 680, 525, 490, 375)
        frame = ttk.Frame(self.window, padding=12)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="어셋명을 줄바꿈, 탭 또는 쉼표로 구분해 입력하세요.").pack(anchor="w", pady=(0, 6))
        self.input = tk.Text(frame, height=5, wrap="word", bg=INSET, fg=INK, insertbackground=INK,
                             highlightbackground=LINE, highlightcolor=FOCUS, highlightthickness=1)
        self.input.pack(fill="x")
        commands = ttk.Frame(frame)
        commands.pack(fill="x", pady=7)
        ttk.Button(commands, text="이름 확인", command=self.find).pack(side="left")
        self.reload = ttk.Button(commands, text="구분 다시 조회", command=self.refresh)
        self.reload.pack(side="left", padx=5)
        self.copy = ttk.Button(commands, text="미확인 목록 복사", command=lambda: app.copy_text("\n".join(self.unknown)))
        self.copy.pack(side="right")
        box, self.tree = table(frame, (("check", "포함", 45), ("name", "어셋명", 145), ("category", "구분", 78),
                                       ("note", "확인 결과", 200)), height=6)
        box.pack(fill="both", expand=True)
        empty_notice(self.tree)
        bind_checks(self.tree, self.toggle)
        bar = ttk.Frame(frame)
        bar.pack(fill="x", pady=(8, 0))
        ttk.Button(bar, text="취소", command=self.window.destroy).pack(side="left")
        ttk.Label(bar, textvariable=self.summary, style="Subtle.TLabel").pack(side="left", padx=14)
        self.add = ttk.Button(bar, text="선택한 어셋 추가", style="Primary.TButton", command=self.submit)
        self.add.pack(side="right")
        self.input.bind("<<Modified>>", self.input_changed)
        self.window.bind("<Escape>", lambda _event: self.window.destroy())
        self.window.grab_set()
        self.input.focus_set()
        self.window.after_idle(lambda: dark_title_bar(self.window))
        self.update_buttons()

    def update_buttons(self):
        if self.rows or self.unknown:
            self.summary.set(f"추가 예정 {len(self.chosen)}개 · 선택 필요 {self.ambiguous}개 · 미확인 {len(self.unknown)}개")
        else:
            self.summary.set("")
        self.add.state(["!disabled" if self.chosen and not self.app.busy else "disabled"])
        self.copy.state(["!disabled" if self.unknown else "disabled"])
        self.reload.state(["!disabled" if self.app.catalog.errors and not self.app.busy else "disabled"])

    def input_changed(self, _event):
        if self.input.edit_modified():
            self.input.edit_modified(False)
            self.tree.delete(*self.tree.get_children())
            self.rows.clear()
            self.chosen.clear()
            self.unknown.clear()
            self.update_buttons()

    def find(self):
        if self.app.busy:
            return
        self.chosen.clear()
        self.unknown.clear()
        rows = []
        for match in catalog.match_names(self.input.get("1.0", "end-1c"), self.app.catalog):
            if not match.candidates:
                rows.append((None, ("", match.name, "", "● " + match.kind),
                             ("bad",) if match.kind == "미확인" else ("muted",) if match.kind == "중복" else ("warning",)))
                if match.kind == "미확인":
                    self.unknown.append(match.name)
            for asset in match.candidates:
                already = asset in self.app.picked
                if not already and match.kind == "일치":
                    self.chosen.add(asset)
                rows.append((None if already else asset,
                             ("" if already else mark(asset in self.chosen), asset.name, asset.category,
                              "● 이미 담음" if already else "● " + match.kind),
                             ("muted",) if already else ("warning",) if match.kind != "일치" else ()))
        rows.extend((None, ("", "", category, error), ("warning",)) for category, error in self.app.catalog.errors.items())
        fill_rows(self.tree, rows, self.rows)
        show_empty(self.tree, "" if rows else "입력한 이름이 없습니다.")
        self.ambiguous = sum(1 for key, values, _ in rows if key is not None and key not in self.chosen)
        self.update_buttons()

    def toggle(self, row):
        if self.app.busy or (asset := self.rows.get(row)) is None:
            return
        self.chosen.symmetric_difference_update((asset,))
        set_check(self.tree, row, mark(asset in self.chosen), self.tree.hovered_row == (row, True))
        self.tree.focus(row)
        self.tree.selection_set(row)
        self.update_buttons()

    def refresh(self):
        project = self.app.project_path

        def loaded(inventory):
            self.app.catalog = inventory
            self.app.status.set("구분 다시 조회 완료" + self.app.catalog_warning())
            if self.window.winfo_exists():
                self.find()

        self.app.run("구분 다시 조회 중…", lambda: catalog.read_catalog(project, self.app.layout), loaded, self.window,
                     lambda: self.window.winfo_exists() and self.update_buttons())
        self.update_buttons()

    def submit(self):
        assets = tuple(asset for asset in self.app.catalog.assets if asset in self.chosen)
        self.window.destroy()
        self.app.change_picks(assets, True)


class PreviewDialog:
    def __init__(self, app, share, results):
        self.app = app
        self.share = share
        self.results = results
        self.approved = set()
        self.rows = {}
        self.window = tk.Toplevel(app.window, background=BG)
        self.window.title("전송 확인")
        self.window.transient(app.window)
        self.base_height = 560 + 28 * (min(len(results), 10) - 3 if len(results) > 3 else 0)
        fit_window(self.window, 860, self.base_height, 745, 510)
        self.status = tk.StringVar()
        self.notice = tk.StringVar()
        self.details = tk.StringVar()
        header = ttk.Frame(self.window, padding=(17, 11))
        header.pack(fill="x")
        ttk.Label(header, text="전송 확인", style="Title.TLabel").pack(side="left")
        ttk.Separator(self.window).pack(fill="x")

        footer = ttk.Frame(self.window, style="Inset.TFrame", padding=(17, 10))
        footer.pack(side="bottom", fill="x")
        self.send_button = ttk.Button(footer, text="전송 시작", style="Primary.TButton", command=self.send)
        self.send_button.pack(side="right")
        ttk.Button(footer, text="돌아가기", command=self.window.destroy).pack(side="right", padx=7)
        ttk.Label(footer, textvariable=self.status, style="Header.TLabel").pack(side="left")
        ttk.Separator(self.window).pack(side="bottom", fill="x")

        body = ttk.Frame(self.window, padding=(17, 12, 17, 10))
        body.pack(fill="both", expand=True)
        metrics = ttk.Frame(body)
        metrics.pack(fill="x", pady=(0, 11))
        self.metrics = tuple(tk.StringVar() for _ in range(3))
        for value, title in zip(self.metrics, ("전송 어셋", "파일", "예상 용량")):
            item = ttk.Frame(metrics)
            item.pack(side="left", padx=(0, 17))
            ttk.Label(item, textvariable=value, style="Number.TLabel").pack(side="left")
            ttk.Label(item, text=title, style="Subtle.TLabel").pack(side="left", padx=4)

        destinations = ttk.Frame(body)
        destinations.pack(fill="x", pady=(0, 7))
        destination_header = ttk.Frame(destinations)
        destination_header.pack(fill="x", pady=(0, 4))
        ttk.Label(destination_header, text="구분별 목적지", style="Heading.TLabel").pack(side="left")
        self.compare_button = ttk.Button(destination_header, text="목적지 비교", command=self.compare)
        self.compare_button.pack(side="right")
        categories = tuple(dict.fromkeys(asset.category for asset in results))
        paths = tk.Text(destinations, height=min(4, len(categories)), wrap="none", bg=PANEL, fg=INK,
                        font=("Consolas", 10), relief="flat", padx=3, pady=2, spacing1=2, spacing3=2)
        paths.pack(side="left", fill="x", expand=True)
        for category in categories:
            paths.insert("end", f" {category} ", "category")
            paths.insert("end", f"\t{share / category}\n")
        paths.tag_configure("category", background="#26262b", foreground="#c9c9d0")
        paths.configure(tabs=(scaled(self.window, 120),))
        paths.configure(state="disabled")
        if len(categories) > 4:
            bar = scrollbar(destinations, paths.yview)
            bar.pack(side="right", fill="y")
            paths.configure(yscrollcommand=bar.set)

        ttk.Label(body, text="⚠  같은 경로의 파일은 모두 덮어씁니다.", foreground=AMBER, background="#2a2110",
                  padding=(10, 7)).pack(fill="x", pady=(0, 9))
        self.small_notice = tk.StringVar()
        self.allow_empty = tk.BooleanVar()
        self.small_label = ttk.Label(body, textvariable=self.small_notice, foreground=AMBER)
        self.small_label.pack(anchor="w")
        self.empty_check = ttk.Checkbutton(body, text="0바이트 파일도 전송", variable=self.allow_empty,
                                           command=self.update_send)
        self.empty_check.pack(anchor="w")
        if any(asset.category.casefold() == share.name.casefold() for asset in results):
            ttk.Label(body, text="공유 상위 경로가 선택한 구분명으로 끝납니다. 구분 폴더가 한 번 더 붙는지 확인하세요.",
                      foreground=AMBER, wraplength=705).pack(fill="x", pady=(0, 4))

        commands = ttk.Frame(body)
        commands.pack(fill="x", pady=(3, 6))
        self.review_commands = commands
        ttk.Label(commands, text="전송 대상 확인", style="Heading.TLabel").pack(side="left")
        self.rescan = ttk.Button(commands, text="다시 검사", command=self.refresh)
        self.rescan.pack(side="right")
        self.select_all = ttk.Button(commands, text="일부 비어 있음 모두 포함", command=lambda: self.choose_all(True))
        self.select_all.pack(side="right", padx=5)
        self.deselect_all = ttk.Button(commands, text="포함 해제", command=lambda: self.choose_all(False))
        self.deselect_all.pack(side="right")
        ttk.Label(body, textvariable=self.notice, style="Subtle.TLabel", wraplength=705).pack(fill="x")
        box, self.tree = table(body, (("check", "포함", 52), ("name", "구분 · 어셋", 170), ("rig", "Rig", 48),
                                     ("proxy", "Proxy", 56), ("image", "Image", 56), ("status", "검사 결과", 235),
                                     ("files", "파일", 56), ("size", "용량", 80)),
                               height=3, scroll_x=False)
        box.pack(fill="both", expand=True)
        empty_notice(self.tree)
        self.tree.bind("<<TreeviewSelect>>", self.select_details)
        bind_checks(self.tree, self.toggle)
        self.tree.heading("#0", command=lambda: self.choose_all(not self.all_approved()))

        self.detail_button = ttk.Button(body, text="파일별 목적지 보기", style="Quiet.TButton", command=self.toggle_details)
        self.detail_button.pack(anchor="w", pady=(3, 0))
        self.detail_panel = ttk.Frame(body)
        self.file_assets = {f"{asset.category} / {asset.name}": asset for asset in results}
        self.file_choice = tk.StringVar(value=next(iter(self.file_assets)))
        picker = ttk.Combobox(self.detail_panel, textvariable=self.file_choice, values=tuple(self.file_assets), state="readonly")
        picker.pack(fill="x")
        picker.bind("<<ComboboxSelected>>", lambda _event: self.draw_details())
        ttk.Label(self.detail_panel, textvariable=self.details, style="Subtle.TLabel", wraplength=705).pack(fill="x", pady=4)
        files, self.files = table(self.detail_panel, (("group", "항목", 58), ("path", "어셋 기준 상대 경로", 235),
                                         ("size", "바이트", 84), ("destination", "최종 목적지", 430)), height=6)
        files.pack(fill="both", expand=True)
        self.window.bind("<Escape>", lambda _event: self.window.destroy())
        self.window.grab_set()
        self.draw()
        self.notice.set("정상 어셋은 자동으로 포함됩니다. 일부 비어 있음 어셋은 '포함'을 체크해야 전송되고, 전송 불가·보류는 제외됩니다. "
                        "전송 목록 화면의 체크는 '선택 비우기'에만 쓰며 여기와 무관합니다.")
        self.window.after_idle(lambda: dark_title_bar(self.window))

    def draw(self):
        chosen = tuple(planner.included(self.results.values(), self.approved))
        sizes = [item.size for result in chosen for group in result.groups for item in group.files]
        count, size = len(sizes), sum(sizes)
        empty = sum(size == 0 for size in sizes)
        small = sum(0 < size <= transfer.SMALL for size in sizes)
        self.small_notice.set(f"0바이트 {empty:,}개 · 1KiB 이하 {small:,}개 (0바이트 제외)" if empty or small else "")
        if empty or small:
            self.small_label.pack(anchor="w", before=self.review_commands)
        else:
            self.small_label.pack_forget()
        if empty:
            self.empty_check.pack(anchor="w", after=self.small_label)
        else:
            self.empty_check.pack_forget()
            self.allow_empty.set(False)
        self.has_empty, self.has_files = bool(empty), bool(count)
        self.send_button.configure(text=f"어셋 {len(chosen)}개 전송 →" if chosen else "전송 시작")
        self.update_send()
        ready = sum(result.status == "정상" for result in self.results.values())
        for variable, value in zip(self.metrics, (str(len(chosen)), f"{count:,}", f"{size / (1024 ** 2):,.2f} MiB")):
            variable.set(value)
        self.status.set(f"전송 목록 {len(self.results)}개 · 정상 {ready}개 · 일부 비어 있음 승인 {len(self.approved)}개 · 제외·보류 {len(self.results) - len(chosen)}개")
        self.draw_rows()
        partial = any(result.status == "일부 누락" for result in self.results.values())
        self.select_all.state(["!disabled" if partial and not self.app.busy else "disabled"])
        self.deselect_all.state(["!disabled" if self.approved and not self.app.busy else "disabled"])
        self.rescan.state(["disabled" if self.app.busy else "!disabled"])
        self.compare_button.state(["!disabled" if chosen and not self.app.busy else "disabled"])

    def draw_rows(self):
        rows = []
        for asset, result in self.results.items():
            checked = mark(asset in self.approved) if result.status == "일부 누락" else ("✓" if result.status == "정상" else "—")
            files = [item for group in result.groups for item in group.files]
            rows.append((asset, (checked, f"{asset.category}  ·  {asset.name}", *(group_cell(group) for group in result.groups),
                                 status_cell(result), f"{len(files):,}", size_text(sum(item.size for item in files))),
                         ("bad",) if result.status == "전송 불가" else ("warning",) if result.status != "정상" else ()))
        fill_rows(self.tree, rows, self.rows)
        partial = [asset for asset, result in self.results.items() if result.status == "일부 누락"]
        check_heading(self.tree, sum(asset in self.approved for asset in partial), len(partial))
        show_empty(self.tree, "" if rows else "전송 목록이 비어 있습니다.")
        if self.detail_panel.winfo_manager():
            self.draw_details()

    def toggle_details(self):
        if self.detail_panel.winfo_manager():
            self.detail_panel.pack_forget()
            self.detail_button.configure(text="파일별 목적지 보기")
            height = self.base_height
        else:
            self.detail_panel.pack(fill="both", expand=True)
            self.detail_button.configure(text="파일별 목적지 접기")
            height = self.base_height + 200
            self.draw_details()
        height = min(scaled(self.window, height), self.window.winfo_screenheight() - 85)
        self.window.geometry(f"{self.window.winfo_width()}x{height}")

    def select_details(self, _event):
        selection = self.tree.selection()
        if selection and (asset := self.rows.get(selection[0])) is not None:
            self.file_choice.set(f"{asset.category} / {asset.name}")
            if self.detail_panel.winfo_manager():
                self.draw_details()

    def draw_details(self):
        asset = self.file_assets[self.file_choice.get()]
        result = self.results[asset]
        errors = [f"{name}: {group.error}" for name, group in zip(planner.GROUPS, result.groups) if group.error]
        text = " / ".join(errors) if errors else f"{asset.category} / {asset.name} · {result.status}"
        if result.status == "일부 누락" and asset not in self.approved:
            text += " · 현재 전송 대상에서 제외"
        self.details.set(text)
        self.files.delete(*self.files.get_children())
        for name, group in zip(planner.GROUPS, result.groups):
            for file in group.files:
                target = planner.destination(self.share, asset, file)
                self.files.insert("", "end", values=(name, str(file.relative), f"{file.size:,}", str(target)))

    def toggle(self, row):
        if (asset := self.rows.get(row)) is None:
            return
        self.tree.focus(row)
        self.tree.selection_set(row)
        if not self.app.busy and self.results[asset].status == "일부 누락":
            self.approved.symmetric_difference_update((asset,))
            self.allow_empty.set(False)
            self.draw()

    def all_approved(self):
        partial = {asset for asset, result in self.results.items() if result.status == "일부 누락"}
        return bool(partial) and partial <= self.approved

    def choose_all(self, approve):
        self.approved = {asset for asset, result in self.results.items() if result.status == "일부 누락"} if approve else set()
        self.allow_empty.set(False)
        self.draw()

    def refresh(self):
        if self.app.busy:
            return
        self.notice.set("현재 전송 목록을 다시 검사하는 중…")

        def loaded(results):
            self.app.picked.update(results)
            if not self.window.winfo_exists():
                return
            changed = {asset for asset, result in results.items() if self.results.get(asset) != result}
            self.approved.difference_update(changed)
            if changed:
                self.allow_empty.set(False)
            self.results = results
            self.notice.set(f"다시 검사 완료 · 변경 {len(changed)}개")

        def finished():
            if self.window.winfo_exists():
                self.draw()

        self.app.inspect_assets(tuple(self.results), loaded, self.window, finished)
        self.draw()

    def compare(self):
        if self.app.busy:
            return
        chosen = tuple(planner.included(self.results.values(), self.approved))
        if not chosen:
            return
        project, share = self.app.project_path, self.share
        self.notice.set("원본과 공유 폴더의 파일을 비교하는 중…")

        def loaded(results):
            self.app.status.set("공유 폴더 비교 완료")
            if self.window.winfo_exists():
                count = sum(len(result.files) for result in results)
                self.notice.set(f"목적지 비교 완료 · {count:,}개 파일")
                ComparisonDialog(self, results)

        def finished():
            if self.window.winfo_exists():
                if self.notice.get().endswith("중…"):
                    self.notice.set("공유 경로에 접근할 수 없습니다. 경로와 권한을 확인하세요.")
                self.draw()

        def failed(error):
            self.app.status.set("공유 폴더 비교 실패")
            if self.window.winfo_exists():
                self.notice.set(f"공유 경로에 접근할 수 없습니다. {error}")

        self.app.run("공유 폴더 비교 중…", lambda: comparison.compare(project, share, chosen, self.app.layout),
                     loaded, self.window, finished, failed)
        self.draw()

    def update_send(self):
        ready = self.has_files and not self.app.busy and (not self.has_empty or self.allow_empty.get())
        self.send_button.state(["!disabled" if ready else "disabled"])

    def send(self):
        if self.send_button.instate(["disabled"]):
            return
        chosen = planner.included(self.results.values(), self.approved)
        items = transfer.plan(self.app.project_path, self.share, chosen, self.app.layout)
        paths = transfer.Paths(self.app.work_root, Path(self.share))
        self.window.destroy()
        self.app.start_transfer(paths, items)


def date_text(timestamp):
    if timestamp is not None:
        try:
            return datetime.fromtimestamp(timestamp // 1_000_000_000).strftime("%Y-%m-%d %H:%M:%S")
        except (ValueError, OverflowError, OSError):
            pass
    return "—"


class ComparisonDialog:
    def __init__(self, preview, results):
        self.preview = preview
        self.window = tk.Toplevel(preview.window, background=BG)
        self.window.title("목적지 비교 · 업로드 전")
        self.window.transient(preview.window)
        fit_window(self.window, 1020, 630, 820, 490)
        frame = ttk.Frame(self.window, padding=(17, 12))
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="목적지 비교", style="Title.TLabel").pack(anchor="w")
        total = sum(len(result.files) for result in results)
        ttk.Label(frame, text=f"{len(results)}개 어셋 · {total:,}개 파일 · 업로드 전 검사", style="Subtle.TLabel").pack(anchor="w", pady=(4, 8))

        statuses = tuple(comparison.Status)
        columns = (("category", "구분", 96), ("name", "어셋명", 170), ("same", "동일", 68),
                   ("missing", "목적지 없음", 100), ("source", "원본 최신", 95), ("target", "목적지 최신", 100),
                   ("different", "시각 동일·내용 다름", 142), ("blocked", "확인 보류", 90))
        box, self.assets = table(frame, columns, height=5)
        box.pack(fill="both", expand=True)
        self.rows = {}
        for result in results:
            counts = result.counts
            row = self.assets.insert("", "end", values=(result.asset.category, result.asset.name,
                                                           *(str(counts[status]) if counts[status] else "—" for status in statuses)))
            self.rows[row] = result
        self.assets.bind("<<TreeviewSelect>>", self.select_asset)

        ttk.Label(frame, text="파일별 비교", style="Heading.TLabel").pack(anchor="w", pady=(8, 4))
        files, self.files = table(frame, (("path", "어셋 기준 상대 경로", 240), ("status", "결과", 150),
                                         ("source", "원본 수정일", 140), ("target", "목적지 수정일", 140),
                                         ("note", "확인 사유", 190)), height=6)
        files.pack(fill="both", expand=True)
        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(9, 0))
        ttk.Button(actions, text="닫기", command=self.close).pack(side="right")
        candidates = comparison.update_candidates(results)
        self.feedback = tk.StringVar(value="후보는 목적지가 없거나 원본이 최신인 파일을 포함한 어셋입니다.")
        ttk.Label(actions, textvariable=self.feedback, style="Subtle.TLabel").pack(side="left")
        self.copy_button = ttk.Button(actions, text="업데이트 후보 복사", command=lambda: self.copy(candidates))
        self.copy_button.pack(side="right", padx=7)
        if not candidates:
            self.copy_button.state(["disabled"])
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<Escape>", lambda _event: self.close())
        if self.rows:
            first = next(iter(self.rows))
            self.assets.selection_set(first)
            self.assets.focus(first)
        self.window.grab_set()
        self.window.after_idle(lambda: dark_title_bar(self.window))

    def select_asset(self, _event):
        selected = self.assets.selection()
        if not selected:
            return
        self.files.delete(*self.files.get_children())
        for item in self.rows[selected[0]].files:
            tag = () if item.status == comparison.Status.SAME else ("warning",)
            self.files.insert("", "end", values=(str(item.file.relative), item.status.value, date_text(item.file.modified),
                                                    date_text(item.target_modified), item.note), tags=tag)

    def copy(self, text):
        self.preview.app.copy_text(text)
        self.feedback.set("업로드 전 업데이트 후보 목록을 복사했습니다.")

    def close(self):
        self.window.destroy()
        if self.preview.window.winfo_exists():
            self.preview.window.grab_set()
