import tkinter as tk
import unittest

from assetsuploader import branding


class BrandingTests(unittest.TestCase):
    def test_icon_is_packaged_and_applies_to_a_window(self):
        self.assertTrue(branding.icon_path().is_file())
        window = tk.Tk()
        window.withdraw()
        try:
            branding.apply_icon(window)
            window.update_idletasks()
        finally:
            window.destroy()
