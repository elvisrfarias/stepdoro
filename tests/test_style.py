import unittest

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from stepdoro.core import CHOICES  # noqa: E402
from stepdoro.style import DARK, PALETTES  # noqa: E402


def light(color):
    color = "#ffffff" if color == "white" else color
    parts = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(one, two):
    low, high = sorted((light(one), light(two)))
    return (high + 0.05) / (low + 0.05)


class StyleTest(unittest.TestCase):
    def test_palettes_are_readable(self):
        self.assertEqual(tuple(PALETTES), CHOICES["palette"])
        for key, (_name, a, b, fg, ink, neon) in PALETTES.items():
            with self.subTest(key):
                self.assertGreaterEqual(min(contrast(fg, a), contrast(fg, b)), 4.5)
                self.assertGreaterEqual(contrast(ink, "white"), 3.4)
                self.assertGreaterEqual(contrast(DARK, neon), 4.5)
                self.assertGreaterEqual(contrast(neon, "#0c0c0c"), 4.5)


if __name__ == "__main__":
    unittest.main()
