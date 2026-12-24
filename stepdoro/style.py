"""Cores e CSS. Cada paleta: nome, duas cores do degradê (texto branco por cima)."""
from gi.repository import Adw, Gdk, Gtk

PALETTES = {
    "tomate": ("Tomate", "#cf2e2e", "#a11a3a"),
    "violeta": ("Violeta", "#6446e0", "#a0379f"),
    "oceano": ("Oceano", "#1b62c4", "#0b7285"),
    "floresta": ("Floresta", "#1c7549", "#28696b"),
    "poente": ("Poente", "#bd3f12", "#ad2560"),
    "grafite": ("Grafite", "#4b5563", "#374151"),
}
TEXT = {"normal": 100, "large": 115, "larger": 130}
SCHEMES = {"system": Adw.ColorScheme.DEFAULT, "light": Adw.ColorScheme.FORCE_LIGHT,
           "dark": Adw.ColorScheme.FORCE_DARK, "black": Adw.ColorScheme.FORCE_DARK}

CSS = """
window.stepdoro { font-size: %(size)d%%; }
.stepdoro headerbar { background: transparent; box-shadow: none; }
.stepdoro.focusing { background-image: linear-gradient(160deg,
    alpha(%(a)s, .30), alpha(%(b)s, .10) 60%%, transparent); }
.stepdoro.resting { background-image: linear-gradient(160deg,
    alpha(#14907c, .32), alpha(#2f7fb5, .10) 60%%, transparent); }
.greeting { font-size: 200%%; font-weight: 800; letter-spacing: -0.5px; }
.eyebrow { font-size: 85%%; font-weight: 700; opacity: .8; }
.hero { background-image: linear-gradient(135deg, %(a)s, %(b)s); color: white;
    border-radius: 24px; padding: 22px; box-shadow: 0 8px 24px alpha(%(a)s, .28); }
.hero .step { font-size: 150%%; font-weight: 800; }
.hero button { font-weight: 700; }
.hero .go, .hero .on { background: white; color: #1d1d28; }
.hero .go:hover { background: alpha(white, .88); }
.hero .soft:not(.on) { background: alpha(black, .22); color: white; }
.hero .soft:not(.on):hover, .hero .soft:not(.on):checked { background: alpha(black, .34); }
.hero .small { padding: 4px 16px; margin-top: 6px; }
.hero .circular { min-width: 40px; min-height: 40px; padding: 0; }
.hero .plan { background: alpha(black, .22); color: white; border-radius: 14px;
    padding: 6px 14px; }
.task { border-radius: 18px; padding: 8px 10px; }
.task .name { font-weight: 600; }
.text { padding: 5px 8px; font-weight: normal; border-radius: 10px; }
.task.finished .name { opacity: .6; text-decoration: line-through; }
.task progressbar > trough, .task progressbar > trough > progress { min-height: 5px;
    border-radius: 5px; }
.quick { border-radius: 16px; padding: 6px 14px; min-height: 38px; }
.ask, .ask text { background: transparent; }
.pick { background: var(--accent-bg-color); color: white; min-width: 44px; min-height: 44px; }
.dropzone { border: 3px dashed var(--accent-color); border-radius: 14px;
    background: color-mix(in srgb, var(--accent-bg-color) 14%%, var(--dialog-bg-color)); }
.inline { background: transparent; box-shadow: none; }
.prio { border-radius: 99px; padding: 0 11px; min-height: 26px; font-size: 85%%;
    font-weight: 700; background: alpha(currentColor, .09); }
.prio.top { background: var(--accent-bg-color); color: white; }
.clock { color: var(--accent-color); font-weight: 300; }
.resting .clock { color: #14907c; }
.controls { background: var(--window-bg-color); border-radius: 99px;
    padding: 10px 14px; }
.controls .control { min-height: 48px; min-width: 48px; padding: 0; -gtk-icon-size: 22px;
    font-size: 115%%; font-weight: 700; }
.controls .control.text-button { padding: 0 6px; }
.days { border-radius: 18px; padding: 16px 18px; }
.total { border-radius: 18px; padding: 14px 18px; }
.total .value { font-size: 160%%; font-weight: 800; }
.now { border-radius: 20px; padding: 16px 18px; }
.badge { background-image: linear-gradient(135deg, %(a)s, %(b)s); color: white;
    border-radius: 99px; padding: 22px; }
.stat { border-radius: 18px; padding: 14px 26px; }
.stat .value { font-size: 190%%; font-weight: 800; }
"""
# Preto total: fundo #000 e nenhum degradê; cartões só com uma borda fina
BLACK = """
:root { --window-bg-color: #000; --view-bg-color: #000; --headerbar-bg-color: #000;
    --headerbar-backdrop-color: #000; --card-bg-color: #0c0c0c; --dialog-bg-color: #000;
    --popover-bg-color: #0c0c0c; }
window.stepdoro, .stepdoro.focusing, .stepdoro.resting { background: #000; }
.stepdoro .card, .hero { border: 1px solid #262626; box-shadow: none; }
.hero { background: #0c0c0c; }
.hero .soft:not(.on), .hero .plan { background: alpha(white, .10); }
.hero .soft:not(.on):hover, .hero .soft:not(.on):checked { background: alpha(white, .18); }
.badge { background: var(--accent-bg-color); }
.controls { background: #0c0c0c; border: 1px solid #262626; }
"""
SWATCHES = """
.swatch { min-width: 34px; min-height: 34px; padding: 0; border-radius: 99px; color: white; }
.swatch:checked { box-shadow: 0 0 0 3px var(--dialog-bg-color), 0 0 0 5px currentColor; }
""" + "".join(
    f".swatch.{k} {{ background: linear-gradient(135deg, {a}, {b}); }}\n"
    f".swatch.{k}:checked {{ box-shadow: 0 0 0 3px var(--dialog-bg-color), 0 0 0 5px {a}; }}\n"
    for k, (_n, a, b) in PALETTES.items())


class Style:
    def __init__(self):
        self.provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), self.provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def apply(self, settings):
        _name, a, b = PALETTES[settings["palette"]]
        # --accent-color é redefinida porque a original segue a cor do sistema
        root = (f":root {{ --accent-bg-color: {a}; --accent-fg-color: white;"
                " --accent-color: oklab(from var(--accent-bg-color)"
                " var(--standalone-color-oklab)); }\n")
        self.provider.load_from_string(
            root + CSS % {"a": a, "b": b, "size": TEXT[settings["text"]]}
            + (BLACK if settings["theme"] == "black" else "") + SWATCHES)
        Adw.StyleManager.get_default().set_color_scheme(SCHEMES[settings["theme"]])
