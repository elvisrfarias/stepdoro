"""Cartão de nível e sequência na tela inicial e a janela de conquistas."""
from gi.repository import Adw, Gtk

from .days import duration
from .i18n import _
from .game import ACHIEVEMENTS, GOAL_XP, START_MINUTES, START_XP, level_floor, summary


def streak_text(state):
    n = state["streak"]
    return (_("Bata a meta e comece uma sequência") if not n else
            _("🔥 1 meta batida") if n == 1 else _("🔥 {n} metas seguidas", n=n))


def game_card(store, open_trophies):
    state = summary(store)
    floor, top = level_floor(state["level"]), level_floor(state["level"] + 1)
    head = Gtk.Box(spacing=8)
    head.append(Gtk.Label(label=_("Nível {level}", level=state['level']), css_classes=["heading"],
                          xalign=0,
                          hexpand=True))
    more = Gtk.Button(label=_("Conquistas"), css_classes=["mini"], valign=Gtk.Align.CENTER)
    more.connect("clicked", lambda *_args: open_trophies())
    head.append(more)
    bar = Gtk.ProgressBar(fraction=(state["xp"] - floor) / (top - floor), css_classes=["xp"])
    left = Gtk.Label(label=_("Faltam {n} pontos para o nível {n2}",
                             n=top - state['xp'], n2=state['level'] + 1),
                     css_classes=["dim-label", "caption"], xalign=0, wrap=True,
                     max_width_chars=24)
    foot = Gtk.Box(spacing=8, vexpand=True, valign=Gtk.Align.END)
    foot.append(Gtk.Label(label=streak_text(state), xalign=0, hexpand=True, wrap=True,
                          max_width_chars=18))
    if state["shields"]:
        foot.append(Gtk.Label(
            label="🛡️" * state["shields"],
            tooltip_text=_("Escudo: cobre um dia sem meta e mantém sua sequência.\n"
                           "Você ganha um a cada 5 metas batidas (até 2).")))
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, css_classes=["card", "days"],
                   width_request=210)
    for child in (head, bar, left, foot):
        card.append(child)
    return card


def amount(key, value):
    return duration(value * 60) if key == "minutes" else str(value)


class TrophiesDialog(Adw.Dialog):
    def __init__(self, store):
        super().__init__(title=_("Conquistas"), content_width=500, content_height=640)
        state = summary(store)
        page = Adw.PreferencesPage()
        rules = Adw.PreferencesGroup(description=(
            _("1 ponto por minuto de foco, {START_XP} por começar o dia (a "
              "partir de {START_MINUTES} minutos) e {GOAL_XP} por bater a "
              "meta. Folga não quebra a sequência, e um escudo cobre um dia "
              "sem meta.", START_XP=START_XP, START_MINUTES=START_MINUTES, GOAL_XP=GOAL_XP)))
        page.add(rules)
        group = Adw.PreferencesGroup()
        for name, how, key, need in ACHIEVEMENTS:
            value = min(state[key], need)
            done = value >= need
            row = Adw.ActionRow(title=_(name), subtitle=_(how))
            row.add_prefix(Gtk.Label(label="🏆" if done else "🔒", opacity=1 if done else 0.5))
            if done:
                row.add_suffix(Gtk.Image(icon_name="object-select-symbolic",
                                         css_classes=["clock"], tooltip_text=_("Conquistada")))
            else:
                row.add_suffix(Gtk.Label(label=_("{amount} de {amount2}",
                                                 amount=amount(key, value), amount2=amount(key, need)),
                                         css_classes=["dim-label", "caption"]))
            group.add(row)
        page.add(group)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)
