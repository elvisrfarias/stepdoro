"""Cores e CSS. São dois temas, branco e preto, e a cor de destaque escolhida pela pessoa."""
from gi.repository import Adw, Gdk, Gtk

DARK = "#141414"  # texto sobre as cores claras
# nome, duas cores do degradê, texto por cima delas, traços no tema branco e cor no tema preto.
# Contraste mínimo: 4,5 nos textos e 3,5 nas barras e no relógio.
PALETTES = {
    "tomate": ("Vermelho", "#e8112d", "#d6005c", "white", "#e8112d", "#ff2d46"),
    "poente": ("Laranja", "#ff7a00", "#ff5a1f", DARK, "#e85d00", "#ff7a00"),
    "amarelo": ("Amarelo", "#ffd400", "#ffb300", DARK, "#b07d00", "#ffdd00"),
    "limao": ("Limão", "#b4f000", "#7be000", DARK, "#5a9400", "#b8ff00"),
    "floresta": ("Verde", "#00d66b", "#00c49a", DARK, "#009e4f", "#00f57a"),
    "ciano": ("Ciano", "#00d0f5", "#00b4ff", DARK, "#0090b8", "#00e1ff"),
    "oceano": ("Azul", "#1256ff", "#0a6cf0", "white", "#1256ff", "#3d8bff"),
    "violeta": ("Violeta", "#7a22ff", "#a512e8", "white", "#7a22ff", "#a566ff"),
    "rosa": ("Rosa", "#e6007e", "#d400a8", "white", "#e6007e", "#ff3dad"),
    "grafite": ("Grafite", "#4b5563", "#374151", "white", "#4b5563", "#c3cad5"),
}
TEXT = {"normal": 100, "large": 115, "larger": 130}
SCHEMES = {"light": Adw.ColorScheme.FORCE_LIGHT, "black": Adw.ColorScheme.FORCE_DARK}

CSS = """
window.stepdoro { font-size: %(size)d%%; transition: background-image 300ms ease-out; }
.stepdoro headerbar { background: transparent; box-shadow: none; }
.stepdoro.focusing { background-image: linear-gradient(160deg,
    alpha(%(a)s, .30), alpha(%(b)s, .10) 60%%, transparent); }
.stepdoro.resting { background-image: linear-gradient(160deg,
    alpha(#14907c, .32), alpha(#2f7fb5, .10) 60%%, transparent); }
.greeting { font-size: 160%%; font-weight: 800; letter-spacing: -0.5px; }
.eyebrow { font-size: 85%%; font-weight: 700; opacity: .8; }
.hero { background-image: linear-gradient(135deg, %(a)s, %(b)s); color: %(fg)s;
    border-radius: 22px; padding: 16px 20px; box-shadow: 0 8px 24px alpha(%(a)s, .28); }
.hero .step { font-size: 150%%; font-weight: 800; }
.hero button { font-weight: 700; }
.hero entry { background: alpha(black, .16); color: %(fg)s; border-radius: 12px; padding: 0 12px;
    outline-color: alpha(%(fg)s, .6); caret-color: %(fg)s; }
.hero entry placeholder { color: %(fg)s; opacity: .85; }
.hero progressbar > trough { background: alpha(black, .22); }
.hero progressbar > trough > progress { background: %(fg)s; }
.hero progressbar > trough, .hero progressbar > trough > progress { min-height: 8px;
    border-radius: 8px; }
.hero .go, .hero .on { background: %(fg)s; color: %(on)s; }
.hero .go:hover { background: alpha(%(fg)s, .86); }
.hero .soft:not(.on) { background: alpha(black, .16); color: %(fg)s; }
.hero .soft:not(.on):hover, .hero .soft:not(.on):checked { background: alpha(black, .28); }
.hero .circular { min-width: 32px; min-height: 32px; padding: 0; }
.hero .small { padding: 4px 8px; }
.hero .go { padding: 10px 20px; }
.task { border-radius: 18px; padding: 8px 10px; }
.task .name { font-weight: 600; }
.xp > trough, .xp > trough > progress { min-height: 8px; border-radius: 8px; }
.xp > trough > progress { background: var(--accent-color); }
.reward { border-radius: 18px; padding: 14px 22px; }
.week > trough, .week > trough > progress { min-width: 14px; border-radius: 7px; }
.week > trough { min-height: 40px; }
.week > trough > progress { background: var(--accent-color); min-height: 0; }
.prio { border-radius: 99px; padding: 0 11px; min-height: 26px; font-size: 85%%;
    font-weight: 700; background: alpha(currentColor, .09); }
.prio.top { background: var(--accent-bg-color); color: var(--accent-fg-color); }
.clock { color: var(--accent-color); font-weight: 300; }
.resting .clock { color: #14907c; }
.controls { background: var(--window-bg-color); border-radius: 99px;
    padding: 10px 14px; }
.controls .control { min-height: 48px; min-width: 48px; padding: 0; -gtk-icon-size: 22px;
    font-size: 115%%; font-weight: 700; }
.controls .control.text-button { padding: 0; }
.days { border-radius: 18px; padding: 12px 16px; }
.mini { border-radius: 12px; padding: 2px 12px; min-height: 28px; font-size: 90%%; }
.total { border-radius: 18px; padding: 14px 18px; }
.total .value { font-size: 160%%; font-weight: 800; }
.badge { background-image: linear-gradient(135deg, %(a)s, %(b)s); color: %(fg)s;
    border-radius: 99px; padding: 22px; }
.stat { border-radius: 18px; padding: 14px 26px; }
.stat .value { font-size: 190%%; font-weight: 800; }
"""
# Branco puro: os cartões se separam do fundo por uma borda fina
WHITE = """
:root { --window-bg-color: #fff; --view-bg-color: #fff; --headerbar-bg-color: #fff;
    --headerbar-backdrop-color: #fff; --card-bg-color: #fff; --dialog-bg-color: #fff;
    --popover-bg-color: #fff; }
.stepdoro .card, .stepdoro .boxed-list { border: 1px solid #e2e2e2; box-shadow: none; }
.controls { border: 1px solid #e2e2e2; }
"""
# Preto puro: fundo #000 e nenhum degradê; a cor aparece nos botões, barras e relógio
BLACK = """
:root { --window-bg-color: #000; --view-bg-color: #000; --headerbar-bg-color: #000;
    --headerbar-backdrop-color: #000; --card-bg-color: #0c0c0c; --dialog-bg-color: #000;
    --popover-bg-color: #0c0c0c; }
window.stepdoro, .stepdoro.focusing, .stepdoro.resting { background: #000; }
.stepdoro .card, .hero { border: 1px solid #262626; box-shadow: none; }
.hero { background: #0c0c0c; color: white; }
.hero .go, .hero .on { background: %(neon)s; color: %(dark)s; }
.hero .go:hover { background: alpha(%(neon)s, .86); }
.hero progressbar > trough > progress { background: %(neon)s; }
.hero .soft:not(.on) { background: alpha(white, .10); color: white; }
.hero .soft:not(.on):hover, .hero .soft:not(.on):checked { background: alpha(white, .18); }
.hero progressbar > trough { background: alpha(white, .15); }
.badge { background: %(neon)s; color: %(dark)s; }
.resting .clock { color: #00e6c3; }
.controls { background: #0c0c0c; border: 1px solid #262626; }
.hero entry { background: alpha(white, .1); }
"""
SWATCHES = """
.swatch { min-width: 28px; min-height: 28px; padding: 0; border-radius: 99px; }
""" + "".join(
    f".swatch.{k} {{ background: linear-gradient(135deg, {a}, {b}); }}\n"
    f".swatch.{k}:checked {{ box-shadow: 0 0 0 2px var(--dialog-bg-color), 0 0 0 4px {a}; }}\n"
    for k, (_n, a, b, *_rest) in PALETTES.items())


class Style:
    def __init__(self):
        self.provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), self.provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def apply(self, settings):
        _name, a, b, fg, ink, neon = PALETTES[settings["palette"]]
        black = settings["theme"] == "black"
        values = {"a": a, "b": b, "fg": fg, "on": DARK if fg == "white" else "white",
                  "neon": neon, "dark": DARK, "size": TEXT[settings["text"]]}
        # --accent-color é redefinida porque a original segue a cor do sistema
        root = (f":root {{ --accent-bg-color: {neon if black else a};"
                f" --accent-fg-color: {DARK if black else fg};"
                f" --accent-color: {neon if black else ink}; }}\n")
        self.provider.load_from_string(
            root + (CSS + (BLACK if black else WHITE)) % values + SWATCHES)
        Adw.StyleManager.get_default().set_color_scheme(SCHEMES[settings["theme"]])
