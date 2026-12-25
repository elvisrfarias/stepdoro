import math
import subprocess
import sys
import time
from datetime import date, datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk  # noqa: E402

from . import reminder  # noqa: E402
from .blocker import GRACE, Blocker  # noqa: E402
from .confetti import Confetti  # noqa: E402
from .core import SANDBOX, Store, Timer  # noqa: E402
from .days import days_card, duration, week_card  # noqa: E402
from .face import Face  # noqa: E402
from .game import blocks_left, headline, milestone, rewards, summary  # noqa: E402
from .i18n import _, set_language  # noqa: E402
from .period import PeriodDialog  # noqa: E402
from .prefs import open_goals, open_prefs  # noqa: E402
from .sound import play_sound  # noqa: E402
from .style import Style  # noqa: E402
from .trophies import TrophiesDialog, game_card  # noqa: E402

APP_ID = "io.github.stepdoro.Stepdoro"
REMIND_WAIT = 2 * 60 * 60  # segundos que o lembrete espera um clique com o app fechado
SAVE_EVERY = 60  # segundos entre cópias do bloco em andamento
FADE = 300  # troca de tela, em milissegundos
SOUND_TIMES, SOUND_EVERY = 6, 8  # quantas vezes o aviso toca e de quantos em quantos segundos
ANSWERS = (("Sim", "Boa! Uma coisa a menos. ✅"),
           ("Em parte", "Você avançou, e isso conta. Dá para continuar no próximo bloco. 🌱"),
           ("Não", "Acontece. Que tal um pedaço menor no próximo bloco? 🤏"))
SCIENCE = (
    "O Stepdoro usa ideias da terapia cognitivo-comportamental (TCC) para TDAH em adultos:\n\n"
    "• Uma meta por dia, dividida em blocos\n"
    "• Anotar a distração e voltar, em vez de agir na hora\n"
    "• Blocos do tamanho da sua atenção, começando curtos\n"
    "• Trocar um pensamento que trava por outro mais realista\n"
    "• Planos “se… então…”, estudados principalmente em crianças com TDAH\n\n"
    "O ciclo Pomodoro em si tem pouca pesquisa específica em TDAH. "
    "Por isso o tempo aqui é ajustável.\n\n"
    "Este aplicativo não foi testado em estudos clínicos, não faz diagnóstico "
    "e não substitui terapia ou medicação.")


SHORTCUTS = (("Começar o bloco", "<Control>Return"),
             ("Pausar ou continuar", "<Control>p"), ("Tela cheia", "F11"),
             ("Resumo por período", "<Control>r"), ("Ajustes", "<Control>comma"),
             ("Fechar", "<Control>w"))


def label(text, *css, **props):
    return Gtk.Label(label=text, css_classes=list(css), wrap=True,
                     justify=Gtk.Justification.CENTER, **props)


def button(text, callback, *css):
    b = Gtk.Button(label=text, css_classes=["pill", *css], halign=Gtk.Align.CENTER)
    b.connect("clicked", lambda *_args: callback())
    return b


def icon_button(icon, tip, callback):
    b = Gtk.Button(icon_name=icon, tooltip_text=tip, valign=Gtk.Align.CENTER,
                   css_classes=["flat"])
    b.connect("clicked", lambda *_args: callback())
    return b


def round_button(icon, tip, callback):
    """Botão redondo só com ícone, para a tela do relógio."""
    b = icon_button(icon, tip, callback)
    b.set_css_classes(["circular", "control"])
    return b


def with_icon(b, icon, text):
    b.set_child(Adw.ButtonContent(icon_name=icon, label=text))
    return b


def column(*children, spacing=18):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing,
                  margin_top=12, margin_bottom=28, margin_start=18, margin_end=18)
    for child in children:
        box.append(child)
    return box


def column_tight(*children):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    for child in children:
        box.append(child)
    return box


def line(*children, spacing=10, **props):
    box = Gtk.Box(spacing=spacing, **props)
    for child in children:
        box.append(child)
    return box


def left(text, *css, **props):
    return Gtk.Label(label=text, css_classes=list(css), wrap=True, xalign=0, **props)


PICK = Gtk.PickFlags.DEFAULT  # ignora o que está desativado
CLICKABLE = (Gtk.Button, Gtk.MenuButton, Gtk.Switch, Gtk.CheckButton, Gtk.DropDown)


def clickable(widget):
    """O que está sob o mouse, ou algo em volta dele, responde ao clique?"""
    while widget:
        if isinstance(widget, CLICKABLE):
            return True
        if isinstance(widget, Adw.SpinRow):
            return False  # aqui só os botões de mais e menos
        if isinstance(widget, Adw.ActionRow) and widget.get_activatable():
            return True
        parent = widget.get_parent()
        if isinstance(parent, Gtk.Expander) and widget is not parent.get_child():
            return True  # só o título abre e fecha; o conteúdo não
        widget = parent
    return False


class Window(Adw.ApplicationWindow):
    def __init__(self, app, store):
        super().__init__(application=app, title="Stepdoro", default_width=780,
                         default_height=780)
        self.add_css_class("stepdoro")  # soma à classe padrão, que pinta o fundo
        self.store, self.timer = store, None
        self.mode, self.captured = "setup", []
        self.expanded, self.first_step, self.tick_id = set(), "", 0
        self.blocker = self.leaving = None
        self.ticks = 0
        self.minutes = store.settings["minutes"]  # só deste bloco; o padrão fica nos ajustes
        self.style = Style()
        self.style.apply(store.settings)

        self.stack = Gtk.Stack(transition_duration=FADE, vexpand=True)
        self.stack.connect("notify::transition-running", lambda *_args: self.drop_old_pages())
        self.scroll, self.animations = None, []
        self.shown = self.begin = self.pause_button = None
        self.closing = False
        self.controls = self.details = self.leave_button = None
        self.hide_id, self.pointer = 0, None
        self.sound_id = 0
        self.headline, self.saved_at = None, 0
        self.extra = False
        self.intent, self.answer = "", None  # no que focar; não fica salvo
        set_language(store.settings["language"])
        self.tips = []
        header = Adw.HeaderBar(title_widget=Adw.WindowTitle(title="Stepdoro"))
        for icon, tip, callback in (
                ("emblem-system-symbolic", "Ajustes (Ctrl+,)", lambda: open_prefs(self)),
                ("help-about-symbolic", "Em que o Stepdoro se baseia", self.show_science),
                ("preferences-desktop-keyboard-symbolic", "Atalhos do teclado",
                 self.show_shortcuts),
                ("view-fullscreen-symbolic", "Tela cheia (F11)", self.toggle_fullscreen)):
            tool = icon_button(icon, _(tip), callback)
            self.tips.append((tool, tip))
            (header.pack_end if callback == self.toggle_fullscreen else header.pack_start)(tool)
        self.view = view = Adw.ToolbarView(extend_content_to_top_edge=True)
        view.add_top_bar(header)
        self.toasts = Adw.ToastOverlay(child=self.stack)
        view.set_content(self.toasts)
        self.confetti = Confetti()
        over = Gtk.Overlay(child=view)
        over.add_overlay(self.confetti)
        self.set_content(over)
        self.connect("close-request", self.on_close)
        self.connect("notify::is-active", lambda *_args: self.is_active() and self.stop_sound())
        for name, keys, callback in (("prefs", "<Control>comma", lambda: open_prefs(self)),
                                     ("start", "<Control>Return", self.start_shortcut),
                                     ("pause", "<Control>p", self.pause_shortcut),
                                     ("period", "<Control>r", self.open_period),
                                     ("fullscreen", "F11", self.toggle_fullscreen),
                                     ("close", "<Control>w", self.close)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda *_a, c=callback: c())
            self.add_action(action)
            app.set_accels_for_action(f"win.{name}", [keys])
        motion = Gtk.EventControllerMotion(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        motion.connect("motion", self.on_motion)
        self.add_controller(motion)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key)
        self.add_controller(keys)
        more = Gio.SimpleAction.new("more-time", GLib.VariantType.new("s"))
        more.connect("activate", lambda _a, app_id: self.more_time(app_id.get_string()))
        app.add_action(more)
        begin = Gio.SimpleAction.new("start-block", None)
        begin.connect("activate", lambda *_args: self.start_from_notification())
        app.add_action(begin)
        self.recover_block()
        self.render()

    def recover_block(self):
        minutes = self.store.recover() // 60
        if minutes:
            self.toasts.add_toast(Adw.Toast(
                title=_("Recuperei {minutes} min do bloco que foi interrompido 💾",
                        minutes=minutes), timeout=8))

    def render(self):
        """Uma tela só, que muda com o momento: planejar, focar, encerrar ou pausar."""
        timing = self.mode in ("running", "break")
        page = self.page_home() if self.mode == "setup" else getattr(self, f"page_{self.mode}")()
        for mode, css in (("running", "focusing"), ("break", "resting")):
            (self.add_css_class if self.mode == mode else self.remove_css_class)(css)
        same, self.shown = self.shown == self.mode, self.mode
        if timing:
            self.show_page(page, same)
            self.show_controls()
            return
        self.controls = self.leave_button = None
        self.stop_hiding()
        self.view.set_reveal_top_bars(True)
        self.set_title("Stepdoro")
        page.set_valign(Gtk.Align.FILL if self.mode == "setup" else Gtk.Align.CENTER)
        clamp = Adw.Clamp(child=page, maximum_size=700, tightening_threshold=600)
        if same:  # só atualiza o conteúdo e fica na mesma altura
            scroll = self.scroll
            position = scroll.get_vadjustment().get_value()
            scroll.set_child(clamp)
            GLib.idle_add(lambda: scroll.get_vadjustment().set_value(position))
            return
        self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=clamp)
        # a barra do topo fica por cima do conteúdo: assim nada pula quando ela some
        self.view.bind_property("top-bar-height", self.scroll, "margin-top",
                                GObject.BindingFlags.SYNC_CREATE)
        self.show_page(self.scroll, False)

    def show_page(self, page, same):
        """Troca a tela com um esmaecer; a mesma tela só é atualizada."""
        old = self.stack.get_visible_child()
        if old:
            old.set_can_target(False)  # sem clique duplo na tela que está saindo
        self.stack.add_child(page)
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE if same or not old
                                       else Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_visible_child(page)
        self.drop_old_pages()

    def drop_old_pages(self):
        if self.stack.get_transition_running():
            return
        child = self.stack.get_first_child()
        while child:
            following = child.get_next_sibling()
            if child is not self.stack.get_visible_child():
                self.stack.remove(child)
            child = following

    def animate(self, widget, start, end, callback, duration=700):
        """Sem animações no sistema, vai direto ao valor final."""
        animation = Adw.TimedAnimation.new(widget, start, end, duration,
                                           Adw.CallbackAnimationTarget.new(callback))
        self.animations.append(animation)  # senão o Python a descarta no meio
        animation.play()

    def apply_settings(self):
        if set_language(self.store.settings["language"]):
            for tool, tip in self.tips:
                tool.set_tooltip_text(_(tip))
        self.style.apply(self.store.settings)
        self.render()

    def start_shortcut(self):
        if self.mode == "setup" and self.begin and not self.get_visible_dialog():
            self.begin()

    def start_from_notification(self):
        self.start_shortcut()
        self.present()

    def start_five(self):
        """Botão "Só 5 minutos" do lembrete. Não atrapalha um bloco em andamento."""
        if self.mode != "running" and not self.get_visible_dialog():
            if self.mode == "break":
                self.back_to_setup()
            self.start(minutes=5)

    def pause_shortcut(self):
        if self.mode == "running":
            self.toggle_pause()

    # ---------- Tela só com o relógio
    def toggle_fullscreen(self):
        self.unfullscreen() if self.is_fullscreen() else self.fullscreen()

    def on_key(self, _c, key, _code, _state):
        self.stop_sound()
        if self.get_visible_dialog():
            return False
        if key == Gdk.KEY_Escape and self.is_fullscreen():
            self.unfullscreen()
            return True
        self.show_controls()
        return False

    def on_motion(self, _c, x, y):
        # o GTK repete o último ponto quando a tela muda; só conta se o mouse andou
        if self.pointer != (x, y):
            self.pointer = (x, y)
            self.stop_sound()
            self.show_controls()
            self.set_cursor_from_name("pointer" if clickable(self.pick(x, y, PICK)) else None)

    def show_controls(self):
        if not self.controls:
            return
        self.stop_hiding()
        self.controls.set_reveal_child(True)
        self.view.set_reveal_top_bars(True)
        self.hide_id = GLib.timeout_add_seconds(3, self.hide_controls)

    def stop_hiding(self):
        if self.hide_id:
            GLib.source_remove(self.hide_id)
            self.hide_id = 0
        self.set_cursor(None)

    def hide_controls(self):
        if self.leaving or self.get_visible_dialog():
            return GLib.SOURCE_CONTINUE
        self.hide_id = 0
        self.controls.set_reveal_child(False)
        self.view.set_reveal_top_bars(False)
        self.set_cursor_from_name("none")
        return GLib.SOURCE_REMOVE

    def stage(self, *buttons):
        """O relógio ocupa tudo; os botões aparecem por cima ao mexer o mouse."""
        self.face = Face(self.store.settings["clock"])
        self.update_clock()
        bar = line(*buttons, spacing=12, halign=Gtk.Align.CENTER)
        bar.set_css_classes(["controls"])
        self.controls = Gtk.Revealer(child=bar, valign=Gtk.Align.END, halign=Gtk.Align.CENTER,
                                     margin_bottom=84,  # os avisos aparecem logo abaixo
                                     transition_type=Gtk.RevealerTransitionType.CROSSFADE)
        stage = Gtk.Overlay(child=self.face)
        stage.add_overlay(self.controls)
        return stage

    def show_shortcuts(self):
        section = Adw.ShortcutsSection()
        for title, keys in SHORTCUTS:
            section.add(Adw.ShortcutsItem(title=_(title), accelerator=keys))
        dialog = Adw.ShortcutsDialog()
        dialog.add(section)
        dialog.present(self)

    def undo_toast(self, title, undo):
        def clicked(*_args):
            undo()
            self.store.save()
            self.refresh()
        toast = Adw.Toast(title=title, button_label=_("Desfazer"), timeout=8)
        toast.connect("button-clicked", clicked)
        self.toasts.add_toast(toast)

    # ---------- Início
    def page_home(self):
        hour = datetime.now().hour
        hello = (_("Bom dia ☀️") if 5 <= hour < 12 else _("Boa tarde 👋") if 12 <= hour < 18
                 else _("Boa noite 🌙"))
        # tudo cabe sem rolar na janela de tamanho padrão; ao estreitar, os cartões se empilham
        away = self.store.away()
        if away:
            hello = _("Que bom te ver de novo 👋")
        cards = Adw.WrapBox(child_spacing=12, line_spacing=12, justify=Adw.JustifyMode.FILL,
                            justify_last_line=True, vexpand=False)
        cards.append(week_card(self.store, lambda: open_goals(self)))
        if self.store.settings["game"]:
            cards.append(game_card(self.store, self.open_trophies))
        light = self.store.light_goal() if away else None
        box = column(left(hello, "greeting"), self.hero(),
                     *([self.light_card(light)] if light else []), cards, spacing=12)
        box.set_margin_top(0)
        box.set_margin_bottom(12)
        if self.store.later:
            later = Gtk.Expander(label=_("Anotado para depois ({n})", n=len(self.store.later)),
                                 child=self.later_cards(range(len(self.store.later))),
                                 expanded="later" in self.expanded)
            later.connect("notify::expanded",
                          lambda e, _p: self.remember("later", e.get_expanded()))
            box.append(later)
        if self.store.settings["days"]:
            box.append(days_card(self.store, self.open_period))
        return box

    def light_card(self, minutes):
        """Depois de alguns dias parado: oferece uma meta menor, só para hoje."""
        def accept():
            self.store.set_light(minutes)
            self.undo_toast(_("Meta de hoje: {time}. Um passo já conta 🌱",
                              time=duration(minutes * 60)),
                            lambda: self.store.set_light(None))
            GLib.idle_add(self.refresh)
        small = Gtk.Button(label=_("Hoje, só {time}", time=duration(minutes * 60)),
                           css_classes=["mini"], valign=Gtk.Align.CENTER)
        small.connect("clicked", lambda *_args: accept())
        card = line(left(_("Voltar já é um passo. Quer uma meta menor, só hoje?"), hexpand=True),
                    small)
        card.set_css_classes(["card", "days"])
        return card

    def remember(self, key, expanded):
        (self.expanded.add if expanded else self.expanded.discard)(key)

    def goal_left(self, goal):
        missing = goal - self.store.minutes_today()
        if missing > 0:
            return _("Faltam {time} para a meta de hoje.", time=duration(missing * 60))
        return _("Você já bateu a meta de hoje. O resto é bônus. 🎁")

    def goal_text(self):
        """Meta do dia: quanto já foi, quanto falta e uma barra. Devolve também a linha do que falta."""
        goal, minutes = self.store.goal_today(), self.store.minutes_today()
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True)
        text.append(left(_("META DE HOJE"), "eyebrow"))
        if not goal:
            text.append(left(_("Dia de folga 🌴"), "step"))
            rest = left(_("{time} de foco hoje", time=duration(minutes * 60)) if minutes else
                        _("Se quiser focar mesmo assim, o tempo conta."))
            text.append(rest)
            return text, rest
        text.append(left(_("{time} de {time2}",
                           time=duration(minutes * 60), time2=duration(goal * 60)), "step"))
        rest = left(self.goal_left(goal))
        text.append(rest)
        text.append(Gtk.ProgressBar(fraction=min(1, minutes / goal), margin_top=6))
        return text, rest

    def hero(self):
        """Cartão principal: a meta de hoje, o tempo do bloco e o botão de começar."""
        self.begin = self.start
        go = button("", self.start, "go")
        go.set_tooltip_text("Ctrl+Enter")
        go.set_halign(Gtk.Align.FILL)
        chips = {}
        missing = (self.store.goal_today() or 0) - self.store.minutes_today()
        text, plan = self.goal_text()

        def set_minutes(value):
            self.minutes = max(1, min(180, value))
            if missing > 0:
                # em blocos, a meta parece menor que em horas
                plan.set_label(_("Faltam {time}. ", time=duration(missing * 60))
                               + f"{blocks_left(missing, self.minutes)}.")
            with_icon(go, "media-playback-start-symbolic", _("Começar {minutes} min",
                                                             minutes=self.minutes))
            for m, chip in chips.items():
                (chip.add_css_class if m == self.minutes else chip.remove_css_class)("on")

        def nudge(sign):
            small = self.minutes < 5 or (self.minutes == 5 and sign < 0)
            set_minutes(self.minutes + sign * (1 if small else 5))

        times = Adw.WrapBox(child_spacing=4, line_spacing=4, hexpand=True)
        for sign, icon, tip in ((-1, "list-remove-symbolic", _("Menos tempo")),
                                (1, "list-add-symbolic", _("Mais tempo"))):
            b = icon_button(icon, tip, lambda sign=sign: nudge(sign))
            b.set_css_classes(["circular", "soft"])
            times.append(b)
        for m in self.store.settings["presets"]:
            chips[m] = Gtk.Button(label=str(m), tooltip_text=_("{m} minutos", m=m),
                                  css_classes=["circular", "soft"])
            chips[m].connect("clicked", lambda _b, m=m: set_minutes(m))
            times.append(chips[m])
        actions = column_tight(go)
        actions.set_valign(Gtk.Align.CENTER)
        same_width = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)  # uma coluna à direita
        same_width.add_widget(actions)
        if 0 < missing <= 60:  # começa na hora, sem mudar o tempo escolhido
            close = with_icon(button("", lambda: self.start(minutes=missing), "soft", "small"),
                              "media-playback-start-symbolic", _("Fechar a meta: {missing} min",
                                                                 missing=missing))
            close.set_halign(Gtk.Align.FILL)
            actions.append(close)
        set_minutes(self.minutes)
        help_button = button(_("Não consigo começar"), self.stuck, "soft", "small")
        help_button.set_valign(Gtk.Align.START)
        help_button.set_halign(Gtk.Align.FILL)
        same_width.add_widget(help_button)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, css_classes=["hero"])
        card.append(line(text, actions, spacing=16))
        intent = Gtk.Entry(text=self.intent, max_length=80, hexpand=True,
                           placeholder_text=_("No que vou focar? (opcional)"))
        intent.connect("changed", lambda e: setattr(self, "intent", e.get_text()))
        intent.connect("activate", lambda *_args: self.start())
        card.append(intent)
        card.append(line(times, help_button, spacing=8))
        return card

    def open_trophies(self):
        TrophiesDialog(self.store).present(self)

    def open_period(self):
        if self.mode == "setup" and not self.get_visible_dialog():
            PeriodDialog(self.store).present(self)

    def refresh(self):
        if self.mode not in ("running", "break"):
            self.render()

    # ---------- Foco
    def start(self, first_step="", minutes=None, extra=False):
        self.extra = extra  # continuação de um bloco: soma o foco, mas não conta outro pomodoro
        self.first_step = first_step  # vem de "Não consigo começar"; não fica salvo
        self.intent, self.answer = self.intent.strip(), None
        self.stop_sound()
        self.confetti.stop()  # nada se mexendo durante o foco
        self.store.block = {}
        self.store.save()
        self.saved_at = time.monotonic()
        for name in ("timer", "reminder"):  # os botões delas já não valem
            self.get_application().withdraw_notification(name)
        self.mode, self.captured = "running", []
        self.resolved = 0
        self.halfway_sent = False
        self.blocker = self.leaving = None
        self.run_timer((minutes or self.minutes) * 60)
        self.arm_blocker()

    # ---------- Bloqueio
    def arm_blocker(self):
        """Ao começar e ao fechar os ajustes: vale também para o bloco já em andamento."""
        settings = self.store.settings
        if (SANDBOX or self.mode != "running" or self.blocker or not settings["block"]
                or not settings["blocked"]):
            return
        self.blocker = Blocker(settings["blocked"], self.warn_blocked)
        n = len(settings["blocked"])
        self.toasts.add_toast(Adw.Toast(
            title=_("Bloqueando 1 app") if n == 1 else _("Bloqueando {n} apps", n=n), timeout=3))
        self.render()

    def locked(self):
        return self.mode == "running" and self.blocker is not None

    def warn_blocked(self, app_id, can_extend):
        info = next((a for a in Gio.AppInfo.get_all() if a.get_id() == app_id + ".desktop"), None)
        name = info.get_display_name() if info else app_id
        note = Gio.Notification.new(_("{name} vai fechar em {GRACE} segundos",
                                      name=name, GRACE=GRACE))
        note.set_body(_("Você escolheu bloquear durante o foco. Salve o que precisar."))
        note.set_priority(Gio.NotificationPriority.URGENT)
        toast = Adw.Toast(title=_("{name} vai fechar em {GRACE} segundos", name=name, GRACE=GRACE),
                          use_markup=False, timeout=GRACE,
                          priority=Adw.ToastPriority.HIGH)
        if can_extend:
            target = GLib.Variant("s", app_id)
            note.add_button_with_target(_("Mais 1 minuto"), "app.more-time", target)
            toast.set_button_label(_("Mais 1 minuto"))
            toast.connect("button-clicked", lambda *_args: self.more_time(app_id))
        self.get_application().send_notification(f"block-{app_id}", note)
        self.toasts.add_toast(toast)

    def more_time(self, app_id):
        if self.blocker and self.blocker.more_time(app_id):
            self.toasts.add_toast(Adw.Toast(title=_("Certo, mais 1 minuto para salvar. ⏳")))

    def leave(self):
        """Com bloqueio, sair leva 30 segundos: tempo de o impulso passar."""
        self.leaving = None if self.leaving else time.monotonic() + 30
        self.update_leave()
        self.show_controls()

    def update_leave(self):
        if self.leaving:  # aqui o texto faz falta: é uma contagem que dá para cancelar
            self.leave_button.set_label(
                _("Saindo em {n} s. Ficar?", n=max(0, math.ceil(self.leaving - time.monotonic()))))
        else:
            self.leave_button.set_icon_name("media-playback-stop-symbolic")

    def run_timer(self, seconds):
        self.stop_tick()
        self.timer = Timer(seconds)
        self.tick_id = GLib.timeout_add(250, self.tick)
        self.render()

    def stop_tick(self):
        if self.tick_id:
            GLib.source_remove(self.tick_id)
            self.tick_id = 0

    def tick(self):
        self.ticks += 1
        if self.mode == "running":
            self.keep_block()
        if self.locked() and self.timer.remaining > 0:
            if self.ticks % 4 == 0:  # a cada segundo
                self.blocker.poll()
            if self.leaving:
                self.update_leave()
                if time.monotonic() >= self.leaving:
                    self.tick_id = 0
                    self.finish()
                    return GLib.SOURCE_REMOVE
        if self.timer.remaining <= 0:
            self.tick_id = 0
            if self.mode == "running":
                self.finish()
            else:
                self.end_break()
            return GLib.SOURCE_REMOVE
        if (self.mode == "running" and self.store.settings["halfway"]
                and not self.halfway_sent and self.timer.elapsed >= self.timer.total / 2):
            self.halfway_sent = True
            self.toasts.add_toast(Adw.Toast(title=_("Metade do tempo. Ainda está no foco? 👀")))
            self.notify_user(_("Metade do tempo 👀"),
                             _("Ainda está no foco? Se não, é só voltar."))
        self.update_clock()
        return GLib.SOURCE_CONTINUE

    def keep_block(self):
        """Guarda o andamento, para não perder o bloco se o computador desligar."""
        self.store.track(self.timer.elapsed, self.timer.paused_seconds)
        if time.monotonic() - self.saved_at >= SAVE_EVERY:
            self.saved_at = time.monotonic()
            try:
                self.store.save()
            except OSError:
                pass  # disco cheio, por exemplo: o relógio não pode parar por isso

    def update_clock(self):
        left_s = math.ceil(self.timer.remaining)
        fraction = self.timer.remaining / self.timer.total
        # aparece na visão geral de janelas e no Alt+Tab
        name = _("Pausa") if self.mode == "break" else _("Foco")
        self.set_title(f"{left_s // 60:02d}:{left_s % 60:02d} · {name}")
        self.face.update(fraction, f"{left_s // 60:02d}:{left_s % 60:02d}")
        self.face.set_opacity(0.4 if self.timer.paused else 1)

    def page_running(self):
        self.pause_button = round_button("media-playback-pause-symbolic", "", self.toggle_pause)
        self.update_pause()
        if self.locked():
            self.leave_button = round_button("media-playback-stop-symbolic",
                                             _("Preciso sair (espera 30 segundos)"), self.leave)
            self.update_leave()
        else:
            self.leave_button = None
        more = round_button("list-add-symbolic", _("Mais 5 minutos"), self.extend)
        more.set_label("+5")
        return self.stage(self.pause_button, more,
                          round_button("view-list-symbolic", _("Notas"), self.show_details),
                          self.leave_button or round_button("media-playback-stop-symbolic",
                                                            _("Encerrar"), self.finish))

    def update_pause(self):
        paused = self.timer.paused
        self.pause_button.set_icon_name(
            f"media-playback-{'start' if paused else 'pause'}-symbolic")
        self.pause_button.set_tooltip_text(_("Continuar (Ctrl+P)" if paused else "Pausar (Ctrl+P)"))

    def show_details(self):
        self.details = Adw.Dialog(title=_("Notas"), content_width=460)
        self.details.connect("closed", self.details_closed)
        plan = self.store.settings["plan_text"].strip()
        texts = [label(text, *css) for text, css in (
            (self.intent and _("Foco: {intent}", intent=self.intent), ["title-3"]),
            (self.first_step and _("Comece por: {first_step}", first_step=self.first_step),
             ["title-3"]),
            (plan and _("Se eu me distrair, então vou {plan}", plan=plan), ["dim-label"])) if text]
        note = Adw.EntryRow(title=_("Veio outra coisa à cabeça? Anote e volte"),
                            show_apply_button=True)
        note.connect("apply", self.capture)
        notes = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        notes.append(note)
        view = Adw.ToolbarView(content=column(*texts, notes))
        view.add_top_bar(Adw.HeaderBar())
        self.details.set_child(view)
        self.details.present(self)

    def details_closed(self, *_args):
        self.details = None
        self.show_controls()

    def capture(self, entry):
        text = self.store.add_later(entry.get_text())
        entry.set_text("")
        if text:
            self.captured.append(text)
            self.toasts.add_toast(Adw.Toast(title=_("Guardado. Pode voltar. 📝"), timeout=2))

    def extend(self):
        self.timer.total += 300
        self.update_clock()

    def toggle_pause(self):
        self.timer.toggle()
        self.update_pause()
        self.update_clock()

    def finish(self):
        self.stop_tick()
        if self.details:
            self.details.force_close()
        complete = self.timer.remaining <= 0
        self.last_seconds, self.complete = self.timer.elapsed, complete
        goal, before = self.store.goal_today(), self.store.minutes_today()
        state = summary(self.store)
        # se o bloco passou da meia-noite, a meta de ontem também pode ter sido batida agora
        earlier = {day: self.store.log.get(day, 0) // 60 for day in self.store.block
                   if day < date.today().isoformat()}
        self.store.log_block(self.last_seconds, complete, self.timer.paused_seconds,
                             not self.extra)
        self.goal_hit = bool(goal) and before < goal <= self.store.minutes_today()
        self.milestone = milestone(before, self.store.minutes_today(), goal)
        for day, minutes in earlier.items():
            if minutes < self.store.goal(date.fromisoformat(day)) <= self.store.log.get(day, 0) // 60:
                self.goal_hit, self.milestone = True, _("Meta de ontem batida! 🎉")
        self.headline = headline(self.milestone, complete, self.headline)  # uma vez só por bloco
        now, game = summary(self.store), self.store.settings["game"]
        self.gained = now["xp"] - state["xp"] if game else 0
        self.rewards = rewards(state, now) if game else []
        self.mode, self.blocker, self.leaving = "done", None, None
        self.celebrated = False
        self.progress = [min(1, m / goal) if goal else 0
                         for m in (before, self.store.minutes_today())]
        auto = complete and self.store.settings["auto_break"]
        if auto:  # vai direto para a pausa; o que rendeu aparece nos avisos
            self.start_break()
            for text in [self.milestone, *self.rewards]:
                if text:
                    self.toasts.add_toast(Adw.Toast(title=text, timeout=3))
        else:
            self.render()
        GLib.timeout_add(FADE, self.celebrate, complete, self.mode, self.timer)
        if complete:
            self.notify_user(self.headline,
                             _("Hora da pausa. ☕") if auto else
                             _("Hora de respirar. Quer fazer uma pausa? ☕"), sound="focus_sound")

    def celebrate(self, complete, mode, timer):
        """Depois da troca de tela, em sequência: barra e pontos, confete e prêmios."""
        if (self.mode, self.timer) != (mode, timer):
            return GLib.SOURCE_REMOVE  # a pessoa já seguiu em frente
        if (complete or self.goal_hit) and self.store.settings["confetti"]:
            self.confetti.play()
        if mode == "done":
            self.celebrated, self.animations = True, []
            self.animate(self.done_bar, *self.progress, self.done_bar.set_fraction)
            if self.gained:
                self.animate(self.done_points, 0, self.gained,
                             lambda v: self.done_points.set_label(f"+{v:.0f}"))
            for i, prize in enumerate(self.prizes):
                # começa abaixo de zero para um prêmio entrar depois do outro
                self.animate(prize, -1 - i, 1, lambda v, w=prize: w.set_opacity(max(0, v)),
                             500 + 300 * i)
        return GLib.SOURCE_REMOVE

    def page_done(self):
        minutes = int(self.last_seconds // 60)
        badge = Gtk.Image(icon_name="object-select-symbolic", pixel_size=44,
                          css_classes=["badge"], halign=Gtk.Align.CENTER)
        stats = line(spacing=12, halign=Gtk.Align.CENTER)
        noted = len(self.captured) + self.resolved
        for value, name in ((minutes or "<1", _("min de foco")),
                            *([(f"+{self.gained}", _("pontos"))] if self.gained else []),
                            *([(noted, _("anotada" if noted == 1 else "anotadas"))]
                              if noted else [])):
            stat = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card", "stat"])
            number = label(str(value), "value")
            if str(value).startswith("+"):  # reserva a largura final para nada andar enquanto conta
                number.set_width_chars(len(value))
                number.set_label(value if self.celebrated else "+0")
                self.done_points = number
            stat.append(number)
            stat.append(label(name, "dim-label", "caption"))
            stats.append(stat)
        goal = self.store.goal_today()
        box = column(badge, label(self.headline, "title-1"),
                     label(self.goal_left(goal) if goal else _("Você começou, e isso conta. 💚")),
                     stats)
        self.done_bar = Gtk.ProgressBar(fraction=self.progress[self.celebrated], css_classes=["xp"],
                                        width_request=320, halign=Gtk.Align.CENTER,
                                        visible=bool(goal))
        box.insert_child_after(self.done_bar, stats.get_prev_sibling())
        self.prizes = []
        if self.rewards:
            prizes = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                             halign=Gtk.Align.CENTER, css_classes=["card", "reward"])
            for text in self.rewards:
                prizes.append(label(text, "heading"))
            self.prizes = [prizes, *list(prizes)[1:]]  # o cartão surge com o primeiro prêmio
            for prize in self.prizes:
                prize.set_opacity(int(self.celebrated))
            box.append(prizes)
        if self.intent or self.answer is not None:
            box.append(self.question())
        waiting, taken = [], set()
        for text in self.captured:  # o que foi anotado neste bloco e ainda não foi resolvido
            for i, item in enumerate(self.store.later):
                if item == text and i not in taken:
                    taken.add(i)
                    waiting.append(i)
                    break
        if waiting:
            box.append(label(_("Isto ainda importa?"), "heading"))
            box.append(self.later_cards(waiting))
        choices = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                          halign=Gtk.Align.CENTER)
        choices.append(with_icon(button("", self.start_break, "suggested-action"),
                                 "media-playback-pause-symbolic",
                                 _("Pausa de {n} min", n=self.store.settings["break"])))
        if self.complete:
            more = button(_("+10 min no embalo"), lambda: self.start(minutes=10, extra=True))
            more.set_tooltip_text(_("Continua sem pausa e sem contar outro pomodoro"))
            choices.append(more)
        if goal and self.store.minutes_today() < goal:
            choices.append(with_icon(button("", self.start), "media-playback-start-symbolic",
                                     _("Mais um bloco de {minutes} min", minutes=self.minutes)))
        choices.append(with_icon(button("", self.back_to_setup), "go-previous-symbolic",
                                 _("Voltar ao início")))
        for choice in choices:  # todos com a mesma largura
            choice.set_halign(Gtk.Align.FILL)
        box.append(choices)
        return box

    def question(self):
        """'Deu certo?' para quem disse no que ia focar. Depois mostra só a resposta."""
        if self.answer is not None:
            return label(_(ANSWERS[self.answer][1]), "heading")

        def reply(i):
            self.answer = i
            if i == 0:
                self.intent = ""  # nos outros casos volta preenchido no próximo bloco
            GLib.idle_add(self.refresh)
        buttons = line(halign=Gtk.Align.CENTER)
        for i, (name, _text) in enumerate(ANSWERS):
            buttons.append(button(_(name), lambda i=i: reply(i)))
        return column_tight(label(_("Deu certo?"), "heading"),
                            label(self.intent, "dim-label", margin_bottom=6), buttons)

    def start_break(self):
        self.stop_sound()
        self.mode = "break"
        self.run_timer(self.store.settings["break"] * 60)

    def page_break(self):
        tip = Gtk.Label(label=_("Pausa: levante, beba água, alongue. 💧"), margin_start=10)
        return self.stage(tip, round_button("media-playback-stop-symbolic", _("Encerrar a pausa"),
                                            self.back_to_setup))

    def end_break(self):
        self.back_to_setup()
        goal = self.store.goal_today()
        missing = goal - self.store.minutes_today()
        self.notify_user(_("Fim da pausa ⏰"), self.goal_left(goal) + _(" Vamos a mais um bloco?")
                         if missing > 0 else _("Vamos a mais um bloco?"), sound="break_sound",
                         action=(_("Começar {minutes} min", minutes=self.minutes),
                                 "app.start-block"))

    def back_to_setup(self):
        self.stop_sound()
        self.stop_tick()
        if self.mode == "break":  # no fim da pausa ou ao encerrar antes
            self.store.log_rest(self.timer.elapsed)
        self.mode = "setup"
        self.render()

    def stuck(self):
        small = Adw.EntryRow(title=_("Ação de até 2 minutos"))
        thought = Adw.EntryRow(title=_("O que passa pela cabeça?"))
        fair = Adw.EntryRow(title=_("Um olhar mais realista"))
        rows = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        for row in (small, thought, fair):
            rows.append(row)
        dialog = Adw.AlertDialog(
            heading=_("Vamos diminuir"),
            body=_("Travar é comum. Escolha uma ação bem pequena. Os pensamentos "
                   "são opcionais. Nada disso fica salvo."), extra_child=rows)
        dialog.add_response("cancel", _("Voltar"))
        dialog.add_response("go", _("Só 5 minutos"))
        dialog.set_response_appearance("go", Adw.ResponseAppearance.SUGGESTED)

        def answer(_d, response):
            if response == "go":
                self.minutes = 5
                self.start(small.get_text().strip())
        dialog.connect("response", answer)
        dialog.present(self)

    # ---------- Anotado para depois
    def later_cards(self, indexes):
        cards = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for i in indexes:
            card = line(left(self.store.later[i], "name", hexpand=True, margin_start=8))
            card.append(icon_button("user-trash-symbolic", _("Descartar"),
                                    lambda i=i: self.discard(i)))
            card.set_css_classes(["card", "task"])
            cards.append(card)
        return cards

    def discard(self, index):
        text = self.store.later[index]
        captured = text in self.captured
        self.store.drop_later(index)

        def undo():
            self.store.later.insert(index, text)
            if captured and self.mode == "done":
                self.captured.append(text)
                self.resolved -= 1
        self.undo_toast(_("Anotação descartada"), undo)
        if captured:
            self.captured.remove(text)
            self.resolved += 1
        GLib.idle_add(self.render)

    # ---------- Geral
    def notify_user(self, title, body, sound=None, action=None):
        note = Gio.Notification.new(title)
        note.set_body(body)
        if action:
            note.add_button(*action)
        self.get_application().send_notification("timer", note)
        if sound and self.store.settings["sound"]:
            self.repeat_sound(self.store.settings[sound])

    def repeat_sound(self, name):
        """Repete para quem está longe; para quando a pessoa volta ao Stepdoro."""
        self.stop_sound()
        play_sound(name)
        left_n = SOUND_TIMES - 1

        def again():
            nonlocal left_n
            play_sound(name)
            left_n -= 1
            if left_n > 0:
                return GLib.SOURCE_CONTINUE
            self.sound_id = 0
            return GLib.SOURCE_REMOVE
        self.sound_id = GLib.timeout_add_seconds(SOUND_EVERY, again)

    def stop_sound(self):
        if self.sound_id:
            GLib.source_remove(self.sound_id)
            self.sound_id = 0

    def show_science(self):
        dialog = Adw.AlertDialog(heading=_("Em que o Stepdoro se baseia"), body=_(SCIENCE))
        dialog.add_response("ok", _("Entendi"))
        dialog.present(self)

    def confirm_close(self):
        dialog = Adw.AlertDialog(heading=_("Encerrar o bloco de foco?"),
                                 body=_("Fechar o Stepdoro para o relógio. O tempo já feito fica "
                                        "salvo. Se quiser só tirar da frente, minimize."))
        dialog.add_response("stay", _("Continuar focando"))
        dialog.add_response("close", _("Encerrar e fechar"))
        dialog.set_default_response("stay")
        dialog.set_close_response("stay")

        def answer(_d, response):
            if response == "close":
                self.closing = True
                GLib.idle_add(self.close)  # depois que o diálogo sair
        dialog.connect("response", answer)
        dialog.present(self)

    def on_close(self, *_args):
        if self.mode == "running" and not self.closing:
            if not self.get_visible_dialog():
                self.confirm_close()
            return True
        self.stop_sound()
        self.stop_tick()
        self.get_application().withdraw_notification("timer")
        if self.mode == "running":
            self.store.log_block(self.timer.elapsed, False, self.timer.paused_seconds,
                                 not self.extra)
        elif self.mode == "break":
            self.store.log_rest(self.timer.elapsed)
        self.store.save()
        return False


class App(Adw.Application):
    def __init__(self, store=None):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.store = store
        self.waiting = 0

    def do_startup(self):
        Adw.Application.do_startup(self)
        five = Gio.SimpleAction.new("start-five", None)
        five.connect("activate", lambda *_args: self.start_five())
        self.add_action(five)

    def do_command_line(self, command):
        if reminder.ARG in command.get_arguments():
            self.remind()
        else:
            self.activate()
        return 0

    def do_activate(self):
        window = self.get_active_window()
        if not window:
            window = Window(self, self.store or Store())
            if not self.store and reminder.available():  # a pasta do projeto pode ter mudado de lugar
                try:
                    reminder.apply(window.store.settings)
                except (OSError, subprocess.SubprocessError):
                    pass  # em Ajustes, ligar de novo mostra o erro
        window.present()
        self.stop_waiting()

    def start_five(self):
        self.activate()
        self.get_active_window().start_five()

    def remind(self):
        """Chamado pelo timer do sistema. Com o app fechado, fica um tempo à espera do clique."""
        window = self.get_active_window()
        store = window.store if window else self.store or Store()
        set_language(store.settings["language"])
        if (window and window.mode in ("running", "break")) or not reminder.due(store):
            return
        missing = store.goal_today() - store.minutes_today()
        note = Gio.Notification.new(_("Vamos começar? 👋"))
        note.set_body(_("Faltam {time} para a meta de hoje. Só 5 minutos já contam.",
                        time=duration(missing * 60)))
        note.add_button(_("Só 5 minutos"), "app.start-five")
        self.send_notification("reminder", note)
        if not window and not self.waiting:
            self.hold()
            self.waiting = GLib.timeout_add_seconds(REMIND_WAIT, self.give_up)

    def give_up(self):
        self.withdraw_notification("reminder")  # sem o app, o botão não funcionaria
        self.waiting = 0
        self.release()
        return GLib.SOURCE_REMOVE

    def stop_waiting(self):
        if self.waiting:
            GLib.source_remove(self.waiting)
            self.waiting = 0
            self.release()


def main():
    return App().run(sys.argv)
