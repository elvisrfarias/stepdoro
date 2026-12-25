import ast
import re
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from stepdoro import app, days, en, game, i18n, period, prefs, style  # noqa: E402

FOLDER = Path(i18n.__file__).parent


def used():
    """Textos passados para _() e os que ficam em listas e são traduzidos depois."""
    texts = {app.SCIENCE, prefs.FLATPAK, *prefs.SOUND_NAMES, *period.PRESETS, *days.MONTHS,
             *days.WEEKDAYS, *(d[:3].lower() for d in days.WEEKDAYS), *game.PRAISE}
    texts |= {t for pair in (*app.ANSWERS, *period.UNITS.values()) for t in pair}
    texts |= {t for t, _keys in app.SHORTCUTS} | {t for _percent, t in game.MILESTONES}
    texts |= {t for a in game.ACHIEVEMENTS for t in a[:2]}
    texts |= {p[0] for p in style.PALETTES.values()}
    for key, (title, names) in prefs.NAMES.items():
        texts |= {title, *(names if key != "language" else names[:1])}
    for path in FOLDER.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "_":
                first = node.args[0]
                options = [first.body, first.orelse] if isinstance(first, ast.IfExp) else [first]
                texts |= {o.value for o in options if isinstance(o, ast.Constant)}
    return texts


class I18nTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.set_language, "pt")

    def test_everything_is_translated(self):
        extra = {"Ajustes (Ctrl+,)", "Em que o Stepdoro se baseia", "Atalhos do teclado",
                 "Tela cheia (F11)"}  # dicas da barra do topo
        self.assertEqual((used() | extra) - set(en.TEXTS), set())
        self.assertEqual(set(en.TEXTS) - used() - extra, set())

    def test_placeholders_match(self):
        def names(text):
            return set(re.findall(r"\{(\w+)\}", text))
        for source, target in en.TEXTS.items():
            if source != "{day}/{number}":  # em inglês usa o nome do mês
                self.assertEqual(names(source), names(target), source)

    def test_system_language(self):
        for names, expected in ((["pt_BR.UTF-8", "pt"], "pt"), (["pt_PT"], "pt"), (["C"], "en"),
                                (["en_GB"], "en"), (["de_DE"], "en")):
            with patch("stepdoro.i18n.GLib.get_language_names", return_value=names):
                self.assertEqual(i18n.system_language(), expected)

    def test_dates(self):
        a, b = date(2025, 12, 28), date(2026, 1, 3)
        self.assertEqual(period.span(date(2025, 12, 1), date(2025, 12, 24)),
                         "1 a 24 de dez de 2025")
        self.assertEqual(period.span(a, b), "28 de dez de 2025 a 3 de jan" + (
            "" if b.year == date.today().year and a.year == b.year else " de 2026"))
        self.assertTrue(i18n.set_language("en"))
        self.assertFalse(i18n.set_language("en"))
        self.assertEqual(period.span(date(2025, 12, 1), date(2025, 12, 24)), "Dec 1 to 24, 2025")
        self.assertEqual(period.name(a, a, "day"), "Sunday, Dec 28, 2025")
        self.assertEqual((days.hours(9000), period.clock(9)), ("2.5 h", "9:00"))


if __name__ == "__main__":
    unittest.main()
