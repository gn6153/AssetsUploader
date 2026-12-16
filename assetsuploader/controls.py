"""Tk images and theme elements for the application's small controls."""

import tkinter as tk


def tile(root, width, height):
    scale = root.winfo_fpixels("1i") / 96
    image = tk.PhotoImage(master=root, width=round(width * scale), height=round(height * scale))

    def paint(color, left, top, right, bottom):
        image.put(color, to=tuple(round(value * scale) for value in (left, top, right, bottom)))

    return image, paint


def checkbox(root, base, edge, symbol, ink):
    image, paint = tile(root, 16, 16)
    paint(edge, 1, 0, 15, 16)
    paint(edge, 0, 1, 16, 15)
    paint(base, 1, 1, 15, 15)
    if symbol == "checked":
        for x, y in ((4, 8), (5, 9), (6, 10), (7, 9), (8, 8), (9, 7), (10, 6), (11, 5)):
            paint(ink, x, y, x + 2, y + 2)
    elif symbol == "mixed":
        paint(ink, 4, 7, 12, 9)
    return image


def chevron(root, tint, background):
    image, paint = tile(root, 27, 30)
    paint(background, 0, 0, 27, 30)
    for index in range(5):
        paint(tint, 8 + index, 12 + index, 10 + index, 14 + index)
        paint(tint, 16 - index, 12 + index, 18 - index, 14 + index)
    return image


def thumb(root, color, horizontal):
    width, height = (18, 12) if horizontal else (12, 18)
    image, paint = tile(root, width, height)
    paint(color, 3, 2, width - 3, height - 2)
    paint(color, 2, 3, width - 2, height - 3)
    return image


def install_controls(root, style):
    if hasattr(root, "checkbox_images"):
        return
    root.checkbox_images = {
        ("☐", False): checkbox(root, "#101012", "#6a6a73", "empty", "#f1f1f3"),
        ("☐", True): checkbox(root, "#232328", "#9a9aa3", "empty", "#f1f1f3"),
        ("☑", False): checkbox(root, "#e5192b", "#e5192b", "checked", "#ffffff"),
        ("☑", True): checkbox(root, "#f0283a", "#ff6b78", "checked", "#ffffff"),
        ("▣", False): checkbox(root, "#7d2a33", "#d9606c", "mixed", "#ffffff"),
        ("▣", True): checkbox(root, "#9a3a45", "#f08a94", "mixed", "#ffffff"),
        ("—", False): checkbox(root, "#17171a", "#3a3a41", "empty", "#9b9ba4"),
        ("✓", False): checkbox(root, "#3a3a41", "#3a3a41", "checked", "#d0d0d6"),
    }
    root.control_images = []

    def element(name, images, border, widget_hover=False):
        normal, hover, pressed, disabled = images
        root.control_images.extend(images)
        states = [("disabled", disabled), ("pressed", pressed), ("active", hover)]
        if widget_hover:
            states.append(("hover", hover))
        style.element_create(name, "image", normal, *states, border=border, sticky="nswe")

    arrow = "Assets.Combobox.downarrow"
    element(arrow, tuple(chevron(root, tint, background) for tint, background in (
        ("#a9a9b2", "#101012"), ("#e8e8ec", "#222226"), ("#ffffff", "#2a2a30"), ("#6d6d76", "#151517"),
    )), (8, 12, 8, 12), widget_hover=True)
    layout = style.layout("TCombobox")
    style.layout("TCombobox", [(arrow if name.endswith(".downarrow") else name, options) for name, options in layout])

    for orientation, sticky in (("Vertical", "ns"), ("Horizontal", "ew")):
        name = f"Assets.{orientation}.Scrollbar.thumb"
        element(name, tuple(thumb(root, color, orientation == "Horizontal")
                            for color in ("#4a4a52", "#6a6a73", "#9a9aa3", "#26262b")), (4, 4, 4, 4))
        style.layout(f"{orientation}.TScrollbar", [
            (f"{orientation}.Scrollbar.trough", {"sticky": sticky, "children": [(name, {"sticky": "nswe"})]}),
        ])
