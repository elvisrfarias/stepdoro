import math
import sys
import time
from datetime import datetime

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from .blocker import GRACE, Blocker  # noqa: E402
from .bridge import Bridge  # noqa: E402
from .confetti import Confetti  # noqa: E402
from .core import PRIORITIES, Store, Timer  # noqa: E402
from .days import days_card  # noqa: E402
from .draft import DraftDialog  # noqa: E402
from .face import Face  # noqa: E402
from .period import PeriodDialog  # noqa: E402
from .prefs import open_prefs  # noqa: E402
from .sound import play_sound  # noqa: E402
from .style import Style  # noqa: E402

APP_ID = "io.github.stepdoro.Stepdoro"
SOUND_TIMES, SOUND_EVERY = 6, 8  # quantas vezes o aviso toca e de quantos em quantos segundos
PRIORITY = {"A": ("Agora", "Importante, fazer primeiro"),
            "B": ("Logo", "Importante, pode esperar"),
            "C": ("Depois", "Menos importante")}
SCIENCE = (
    "O Stepdoro usa ideias da terapia cognitivo-comportamental (TCC) para TDAH em adultos:\n\n"
    "• Lista única, prioridades A/B/C e tarefas em passos\n"
    "• Anotar a distração e voltar, em vez de agir na hora\n"
    "• Blocos do tamanho da sua atenção, começando curtos\n"
    "• Trocar um pensamento que trava por outro mais realista\n"
    "• Planos “se… então…”, estudados principalmente em crianças com TDAH\n\n"
    "O ciclo Pomodoro em si tem pouca pesquisa específica em TDAH. "
    "Por isso o tempo aqui é ajustável.\n\n"
    "Este aplicativo não foi testado em estudos clínicos, não faz diagnóstico "
    "e não substitui terapia ou medicação.")


# Exemplos da primeira vez: já vêm divididos, para mostrar a ideia sem tutorial
SAMPLES = (
    ("Arrumar a mesa", ("Jogar fora o lixo", "Juntar os papéis em uma pilha", "Passar um pano")),
    ("Responder um e-mail", ("Abrir o e-mail", "Escrever uma frase de resposta", "Reler e enviar")),
    ("Estudar uma página", ("Abrir na página certa", "Ler um parágrafo", "Anotar uma ideia")),
)
SHORTCUTS = (("Nova tarefa", "<Control>n"), ("Começar o bloco", "<Control>Return"),
             ("Pausar ou continuar", "<Control>p"), ("Tela cheia", "F11"),
             ("Resumo por período", "<Control>r"), ("Ajustes", "<Control>comma"),
             ("Fechar", "<Control>w"))


def label(text, *css, **props):
    return Gtk.Label(label=text, css_classes=list(css), wrap=True,
                     justify=Gtk.Justification.CENTER, **props)


def button(text, callback, *css):
    b = Gtk.Button(label=text, css_classes=["pill", *css], halign=Gtk.Align.CENTER)
    b.connect("clicked", lambda *_: callback())
    return b


def icon_button(icon, tip, callback):
    b = Gtk.Button(icon_name=icon, tooltip_text=tip, valign=Gtk.Align.CENTER,
                   css_classes=["flat"])
    b.connect("clicked", lambda *_: callback())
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


class Window(Adw.ApplicationWindow):
    def __init__(self, app, store):
        super().__init__(application=app, title="Stepdoro", default_width=780,
                         default_height=780)
        self.add_css_class("stepdoro")  # soma à classe padrão, que pinta o fundo
        self.store, self.task, self.timer = store, None, None
        self.mode, self.captured, self.steps_done = "setup", [], 0
        self.expanded, self.focus_step, self.tick_id = set(), None, 0
        self.blocker = self.leaving = self.bridge = None
        self.ticks = 0
        self.minutes = store.settings["minutes"]  # só deste bloco; o padrão fica nos ajustes
        self.style = Style()
        self.style.apply(store.settings)

        self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        self.new_entry = self.shown = self.begin = self.pause_button = None
        self.closing = False
        self.controls = self.details = self.leave_button = None
        self.hide_id, self.pointer = 0, None
        self.sound_id = 0
        header = Adw.HeaderBar(title_widget=Adw.WindowTitle(title="Stepdoro"))
        header.pack_start(icon_button("emblem-system-symbolic", "Ajustes (Ctrl+,)",
                                      lambda: open_prefs(self)))
        header.pack_start(icon_button("help-about-symbolic", "Em que o Stepdoro se baseia",
                                      self.show_science))
        header.pack_start(icon_button("preferences-desktop-keyboard-symbolic", "Atalhos do teclado",
                                      self.show_shortcuts))
        header.pack_end(icon_button("view-fullscreen-symbolic", "Tela cheia (F11)",
                                    self.toggle_fullscreen))
        self.view = view = Adw.ToolbarView()
        view.add_top_bar(header)
        self.toasts = Adw.ToastOverlay(child=self.scroll)
        view.set_content(self.toasts)
        self.confetti = Confetti()
        over = Gtk.Overlay(child=view)
        over.add_overlay(self.confetti)
        self.set_content(over)
        self.connect("close-request", self.on_close)
        self.connect("notify::is-active", lambda *_: self.is_active() and self.stop_sound())
        for name, keys, callback in (("prefs", "<Control>comma", lambda: open_prefs(self)),
                                     ("new", "<Control>n", self.focus_new),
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
        self.update_bridge()
        self.render()

    def render(self):
        """Uma tela só, que muda com o momento: planejar, focar, encerrar ou pausar."""
        timing = self.mode in ("running", "break")
        page = self.page_home() if self.mode == "setup" else getattr(self, f"page_{self.mode}")()
        self.view.set_extend_content_to_top_edge(timing)
        for mode, css in (("running", "focusing"), ("break", "resting")):
            (self.add_css_class if self.mode == mode else self.remove_css_class)(css)
        if timing:
            self.shown = self.mode
            self.toasts.set_child(page)
            self.show_controls()
            return
        self.controls = self.leave_button = None
        self.stop_hiding()
        self.view.set_reveal_top_bars(True)
        self.toasts.set_child(self.scroll)
        page.set_valign(Gtk.Align.FILL if self.mode == "setup" else Gtk.Align.CENTER)
        if self.mode in ("setup", "done"):
            self.set_title("Stepdoro")
        same, self.shown = self.shown == self.mode, self.mode
        position = self.scroll.get_vadjustment().get_value() if same else 0
        self.scroll.set_child(Adw.Clamp(child=page, maximum_size=700, tightening_threshold=600))
        GLib.idle_add(lambda: self.scroll.get_vadjustment().set_value(position))
        if self.focus_step:
            self.focus_step.grab_focus()
            self.focus_step = None

    def apply_settings(self):
        self.style.apply(self.store.settings)
        self.update_bridge()
        self.render()

    def focus_new(self):
        if self.mode == "setup":
            self.new_entry.grab_focus()

    def start_shortcut(self):
        if self.mode == "setup" and self.begin and not self.get_visible_dialog():
            self.begin()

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
            section.add(Adw.ShortcutsItem(title=title, accelerator=keys))
        dialog = Adw.ShortcutsDialog()
        dialog.add(section)
        dialog.present(self)

    def undo_toast(self, title, undo):
        def clicked(*_):
            undo()
            self.store.save()
            self.refresh()
        toast = Adw.Toast(title=title, button_label="Desfazer", timeout=8)
        toast.connect("button-clicked", clicked)
        self.toasts.add_toast(toast)

    # ---------- Tarefas
    def page_home(self):
        hour = datetime.now().hour
        hello = "Bom dia" if 5 <= hour < 12 else "Boa tarde" if 12 <= hour < 18 else "Boa noite"
        minutes = self.store.minutes_today()
        intro = (f"{minutes} min de foco hoje" if minutes else "Um passo pequeno já conta.")
        box = column(column(left(hello, "greeting"), left(intro, "dim-label"), spacing=2))
        head = box.get_first_child()
        for side in ("top", "bottom", "start", "end"):
            head.set_property(f"margin-{side}", 0)

        todo = [t for t in self.store.ordered() if not t["done"]]
        finished = [t for t in self.store.tasks if t["done"]]
        self.begin = None
        if todo:
            if self.task not in todo:
                self.task = None
            box.append(self.hero(self.task or todo[0]))
        typed = self.new_entry.get_text() if self.new_entry else ""
        self.new_entry = Gtk.Entry(placeholder_text="O que você precisa fazer?",
                                   css_classes=["quick"], hexpand=True, text=typed,
                                   secondary_icon_name="list-add-symbolic",
                                   secondary_icon_tooltip_text="Adicionar tarefa")
        self.new_entry.connect("activate", lambda e: self.add_task(e.get_text()))
        self.new_entry.connect("icon-press", lambda e, _i: self.add_task(e.get_text()))
        entry_line = line(self.new_entry)
        if self.store.settings["ai"]:
            divide = Gtk.Button(label="Sugerir com IA", css_classes=["quick"],
                                tooltip_text="Transforma uma frase ou imagem em passos")
            divide.connect("clicked", lambda *_: self.open_draft())
            entry_line.append(divide)
        box.append(entry_line)
        if todo:
            cards = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            for task in todo:
                cards.append(self.task_card(task))
            box.append(cards)
        elif not finished:
            box.append(self.welcome())
        if finished:
            cards = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=10)
            for task in finished:
                cards.append(self.task_card(task))
            cards.append(with_icon(button("", self.clear_finished, "flat"),
                                   "edit-clear-all-symbolic", "Limpar concluídas"))
            done = Gtk.Expander(label=f"Concluídas ({len(finished)})", child=cards,
                                expanded="done" in self.expanded)
            done.connect("notify::expanded", lambda e, _p: self.remember("done", e.get_expanded()))
            box.append(done)
        if self.store.later:
            notes = self.later_cards(range(len(self.store.later)))
            notes.set_margin_top(10)
            later = Gtk.Expander(label=f"Anotado para depois ({len(self.store.later)})",
                                 child=notes, expanded="later" in self.expanded)
            later.connect("notify::expanded",
                          lambda e, _p: self.remember("later", e.get_expanded()))
            box.append(later)
        if self.store.settings["days"]:
            box.append(days_card(self.store, self.open_period))
        return box

    def welcome(self):
        samples = Adw.WrapBox(child_spacing=8, line_spacing=8, align=0.5)
        for title, steps in SAMPLES:
            samples.append(button(title, lambda t=title, s=steps: self.add_sample(t, s)))
        return column(label("Tire da cabeça", "title-1"),
                      label("Escreva acima uma coisa que está pendente. Pode ser pequena.\n"
                            "Ou experimente com um exemplo:"), samples)

    def add_sample(self, title, steps):
        task = self.store.add_task(title)
        for step in steps:
            self.store.add_step(task, step)
        self.expanded.add(task["id"])
        GLib.idle_add(self.render)

    def clear_finished(self):
        before = list(self.store.tasks)
        self.store.tasks = [t for t in before if not t["done"]]
        self.store.save()

        def undo():
            kept = {t["id"] for t in before}
            self.store.tasks = before + [t for t in self.store.tasks if t["id"] not in kept]
        self.undo_toast("Concluídas removidas", undo)
        GLib.idle_add(self.render)

    def remember(self, key, expanded):
        (self.expanded.add if expanded else self.expanded.discard)(key)

    def hero(self, task):
        """Cartão principal: o próximo passo, o tempo e o botão de começar."""
        step = self.store.next_step(task)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, hexpand=True)
        text.append(left("VOCÊ ESCOLHEU" if task is self.task else "COMECE POR AQUI", "eyebrow"))
        text.append(left(step["title"] if step else task["title"], "step"))
        if step:
            text.append(left(task["title"]))
        elif not task["steps"]:
            split = Gtk.Button(label="Dividir em passos", halign=Gtk.Align.START,
                               css_classes=["pill", "soft", "small"])
            split.connect("clicked", lambda *_: self.open_steps(task))
            text.append(split)
        else:
            text.append(left("Todos os passos feitos. Falta marcar a tarefa como concluída."))

        def begin():
            self.task = task
            self.start()
        self.begin = begin
        go = button("", begin, "go")
        go.set_tooltip_text("Ctrl+Enter")
        go.set_valign(Gtk.Align.CENTER)
        options = Gtk.ToggleButton(label="Tempo e opções", active="options" in self.expanded,
                                   css_classes=["pill", "soft"], valign=Gtk.Align.CENTER)
        actions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                          valign=Gtk.Align.CENTER)
        actions.append(go)
        actions.append(options)

        chips = {}

        def set_minutes(value):
            self.minutes = max(1, min(180, value))
            with_icon(go, "media-playback-start-symbolic", f"Começar {self.minutes} min")
            for m, chip in chips.items():
                (chip.add_css_class if m == self.minutes else chip.remove_css_class)("on")

        def nudge(sign):
            small = self.minutes < 5 or (self.minutes == 5 and sign < 0)
            set_minutes(self.minutes + sign * (1 if small else 5))

        times = Adw.WrapBox(child_spacing=8, line_spacing=8)
        for sign, icon, tip in ((-1, "list-remove-symbolic", "Menos tempo"),
                                (1, "list-add-symbolic", "Mais tempo")):
            b = icon_button(icon, tip, lambda sign=sign: nudge(sign))
            b.set_css_classes(["circular", "soft"])
            times.append(b)
        for m in self.store.settings["presets"]:
            chips[m] = Gtk.Button(label=str(m), tooltip_text=f"{m} minutos",
                                  css_classes=["circular", "soft"])
            chips[m].connect("clicked", lambda _b, m=m: set_minutes(m))
            times.append(chips[m])
        set_minutes(self.minutes)

        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=16)
        panel.append(times)
        if self.store.settings["plan"]:
            plan = Gtk.Entry(text=task["plan"], css_classes=["plan"],
                             placeholder_text="ex.: anotar e voltar (opcional)")
            plan.connect("changed", lambda e: task.update(plan=e.get_text()))
            question = left("Se eu me distrair, então vou…", mnemonic_widget=plan)
            panel.append(column_tight(question, plan))

        def shrink():
            self.task = task
            self.stuck()
        help_button = button("Não consigo começar", shrink, "soft")
        help_button.set_halign(Gtk.Align.START)
        panel.append(help_button)
        reveal = Gtk.Revealer(child=panel, reveal_child=options.get_active())

        def toggled(*_):
            self.remember("options", options.get_active())
            reveal.set_reveal_child(options.get_active())
        options.connect("toggled", toggled)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["hero"])
        card.append(line(text, actions, spacing=16))
        card.append(reveal)
        return card

    def open_period(self):
        if self.mode == "setup" and not self.get_visible_dialog():
            PeriodDialog(self.store).present(self)

    def open_draft(self):
        self.draft = DraftDialog(self, self.new_entry.get_text())
        self.draft.present(self)

    def add_task(self, title):
        task = self.store.add_task(title)
        if task:
            self.new_entry.set_text("")
            self.expanded = (self.expanded & {"options", "later", "done"}) | {task["id"]}
            GLib.idle_add(self.render)

    def open_steps(self, task):
        self.expanded.add(task["id"])
        self.focus_step = task["id"]
        self.render()

    def editable(self, item, *css, on_click=None):
        """Texto clicável. Sem on_click, o clique abre a edição ali mesmo."""
        holder = Gtk.Box(hexpand=True)
        text = Gtk.Button(child=left(item["title"], *css), hexpand=True,
                          css_classes=["flat", "text"],
                          tooltip_text=None if on_click else "Clique para editar")
        holder.append(text)

        def edit(*_):
            entry = Gtk.Entry(text=item["title"], hexpand=True)
            holder.remove(holder.get_first_child())
            holder.append(entry)
            closed = []

            def finish(save):
                if not closed:
                    closed.append(True)
                    if save:
                        self.store.rename(item, entry.get_text())
                    GLib.idle_add(self.refresh)
            entry.connect("activate", lambda *_: finish(True))
            focus = Gtk.EventControllerFocus()
            focus.connect("leave", lambda *_: finish(True))
            entry.add_controller(focus)
            keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
            keys.connect("key-pressed", lambda _k, key, *_: key == Gdk.KEY_Escape
                         and (finish(False) or True))
            entry.add_controller(keys)
            entry.grab_focus()  # só depois dos controladores, para eles verem o foco sair
        text.connect("clicked", lambda *_: on_click() if on_click else edit())
        return holder, edit

    def task_card(self, task):
        steps, key = task["steps"], task["id"]
        done = sum(s["done"] for s in steps)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                       css_classes=["card", "task"] + (["finished"] if task["done"] else []))
        more = Gtk.ToggleButton(active=key in self.expanded, valign=Gtk.Align.CENTER,
                                css_classes=["flat"], tooltip_text="Mostrar passos")
        name, edit = self.editable(task, "name",
                                   on_click=lambda: more.set_active(not more.get_active()))
        head = line(self.check(task), name, spacing=4)
        if not task["done"]:
            word, tip = PRIORITY[task["priority"]]
            prio = Gtk.Button(label=word, valign=Gtk.Align.CENTER,
                              tooltip_text=f"{tip}. Clique para mudar a prioridade",
                              css_classes=["flat", "prio"] +
                              (["top"] if task["priority"] == "A" else []))
            prio.connect("clicked", lambda *_: self.cycle_priority(task))
            head.append(prio)
            head.append(icon_button("view-pin-symbolic", "Fazer esta agora (leva para o topo)",
                                    lambda: self.choose(task)))
        head.append(more)
        card.append(head)
        if steps:
            card.append(line(Gtk.ProgressBar(fraction=done / len(steps), hexpand=True,
                                             valign=Gtk.Align.CENTER),
                             Gtk.Label(label=f"{done}/{len(steps)}",
                                       css_classes=["dim-label", "caption", "numeric"]),
                             margin_start=8, margin_end=8))

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_start=20)
        for step in steps:
            body.append(line(self.check(step), self.editable(step)[0],
                             icon_button("window-close-symbolic", "Remover passo",
                                         lambda s=step: self.remove_step(task, s)), spacing=4))
        new = Gtk.Entry(placeholder_text="Adicionar um passo pequeno", hexpand=True,
                        css_classes=["inline"], primary_icon_name="list-add-symbolic")
        new.connect("activate", lambda e: self.add_step(task, e.get_text()))
        body.append(line(new, icon_button("document-edit-symbolic", "Mudar o nome da tarefa", edit),
                         icon_button("user-trash-symbolic", "Excluir tarefa",
                                     lambda: self.remove_task(task)), spacing=4))
        if self.focus_step == key:
            self.focus_step = new
        reveal = Gtk.Revealer(child=body, reveal_child=more.get_active())
        card.append(reveal)

        def toggled(*_):
            self.remember(key, more.get_active())
            reveal.set_reveal_child(more.get_active())
            more.set_icon_name("pan-up-symbolic" if more.get_active() else "pan-down-symbolic")
        more.connect("toggled", toggled)
        toggled()
        return card

    def check(self, item):
        box = Gtk.CheckButton(active=item["done"], valign=Gtk.Align.CENTER,
                              css_classes=["selection-mode"], tooltip_text="Marcar como feito")
        box.connect("toggled", lambda c: self.set_done(item, c.get_active()))
        return box

    def set_done(self, item, done):
        self.store.mark(item, done)
        if done:
            self.steps_done += self.mode == "running"
            self.toasts.add_toast(Adw.Toast(title="Feito!", timeout=2))
        if item is self.task and done and self.mode == "setup":
            self.task = None
        GLib.idle_add(self.refresh)

    def refresh(self):
        if self.mode == "running":
            self.fill_details()
        elif self.mode != "break":
            self.render()

    def add_step(self, task, title):
        if self.store.add_step(task, title):
            self.focus_step = task["id"]
            GLib.idle_add(self.refresh)

    def remove_step(self, task, step):
        index = task["steps"].index(step)
        task["steps"].remove(step)
        self.store.save()
        self.undo_toast("Passo removido", lambda: task["steps"].insert(index, step))
        GLib.idle_add(self.refresh)

    def cycle_priority(self, task):
        i = PRIORITIES.index(task["priority"])
        task["priority"] = PRIORITIES[(i + 1) % len(PRIORITIES)]
        self.store.save()
        GLib.idle_add(self.render)

    def remove_task(self, task):
        if task is self.task and self.mode != "setup":
            self.toasts.add_toast(Adw.Toast(title="Encerre o bloco de foco antes de excluir."))
            return
        index = self.store.tasks.index(task)
        self.store.remove_task(task)
        if task is self.task:
            self.task = None

        self.undo_toast("Tarefa excluída", lambda: self.store.tasks.insert(index, task))
        GLib.idle_add(self.refresh)

    def choose(self, task):
        """Leva a tarefa para o cartão principal, no topo da tela."""
        self.task, self.minutes = task, self.store.settings["minutes"]
        self.shown = None  # volta ao topo
        self.render()

    # ---------- Foco
    def start(self):
        self.stop_sound()
        self.confetti.stop()  # nada se mexendo durante o foco
        self.store.save()
        self.mode, self.captured, self.steps_done = "running", [], 0
        self.resolved = 0
        self.halfway_sent = False
        self.blocker = self.leaving = None
        self.run_timer(self.minutes * 60)
        self.arm_blocker()

    # ---------- Bloqueio
    def arm_blocker(self):
        """Ao começar e ao fechar os ajustes: vale também para o bloco já em andamento."""
        settings = self.store.settings
        if (self.mode != "running" or self.blocker or not settings["block"]
                or not settings["blocked"]):
            return
        self.blocker = Blocker(settings["blocked"], self.warn_blocked)
        n = len(settings["blocked"])
        self.toasts.add_toast(Adw.Toast(
            title="Bloqueando 1 app" if n == 1 else f"Bloqueando {n} apps", timeout=3))
        self.render()

    def locked(self):
        return self.mode == "running" and self.blocker is not None

    def warn_blocked(self, app_id, can_extend):
        info = next((a for a in Gio.AppInfo.get_all() if a.get_id() == app_id + ".desktop"), None)
        name = info.get_display_name() if info else app_id
        note = Gio.Notification.new(f"{name} vai fechar em {GRACE} segundos")
        note.set_body("Você escolheu bloquear durante o foco. Salve o que precisar.")
        note.set_priority(Gio.NotificationPriority.URGENT)
        toast = Adw.Toast(title=f"{name} vai fechar em {GRACE} segundos", use_markup=False, timeout=GRACE,
                          priority=Adw.ToastPriority.HIGH)
        if can_extend:
            target = GLib.Variant("s", app_id)
            note.add_button_with_target("Mais 1 minuto", "app.more-time", target)
            toast.set_button_label("Mais 1 minuto")
            toast.connect("button-clicked", lambda *_: self.more_time(app_id))
        self.get_application().send_notification(f"block-{app_id}", note)
        self.toasts.add_toast(toast)

    def more_time(self, app_id):
        if self.blocker and self.blocker.more_time(app_id):
            self.toasts.add_toast(Adw.Toast(title="Certo, mais 1 minuto para salvar."))

    def leave(self):
        """Com bloqueio, sair leva 30 segundos: tempo de o impulso passar."""
        self.leaving = None if self.leaving else time.monotonic() + 30
        self.update_leave()
        self.show_controls()

    def update_leave(self):
        if self.leaving:  # aqui o texto faz falta: é uma contagem que dá para cancelar
            self.leave_button.set_label(
                f"Saindo em {max(0, math.ceil(self.leaving - time.monotonic()))} s. Ficar?")
        else:
            self.leave_button.set_icon_name("media-playback-stop-symbolic")

    def update_bridge(self):
        wanted = self.store.settings["browser"]
        if wanted and not self.bridge:
            try:
                self.bridge = Bridge(self.status)
            except OSError:
                self.toasts.add_toast(Adw.Toast(title="Não consegui conectar à extensão."))
        elif not wanted and self.bridge:
            self.bridge.stop()
            self.bridge = None

    def status(self):
        focus = self.mode == "running"
        return {"focus": focus, "seconds": math.ceil(self.timer.remaining) if focus else 0}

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
            self.toasts.add_toast(Adw.Toast(title="Metade do tempo. Ainda está na tarefa?"))
            self.notify_user("Metade do tempo", "Ainda está na tarefa? Se não, é só voltar.")
        self.update_clock()
        return GLib.SOURCE_CONTINUE

    def update_clock(self):
        left_s = math.ceil(self.timer.remaining)
        fraction = self.timer.remaining / self.timer.total
        # aparece na visão geral de janelas e no Alt+Tab
        name = "Pausa" if self.mode == "break" else self.task["title"]
        self.set_title(f"{left_s // 60:02d}:{left_s % 60:02d} · {name}")
        self.face.update(fraction, f"{left_s // 60:02d}:{left_s % 60:02d}")
        self.face.set_opacity(0.4 if self.timer.paused else 1)

    def page_running(self):
        self.pause_button = round_button("media-playback-pause-symbolic", "", self.toggle_pause)
        self.update_pause()
        if self.locked():
            self.leave_button = round_button("media-playback-stop-symbolic",
                                             "Preciso sair (espera 30 segundos)", self.leave)
            self.update_leave()
        else:
            self.leave_button = None
        more = round_button("list-add-symbolic", "Mais 5 minutos", self.extend)
        more.set_label("+5")
        return self.stage(self.pause_button, more,
                          round_button("view-list-symbolic", "Passo e notas", self.show_details),
                          self.leave_button or round_button("media-playback-stop-symbolic",
                                                            "Encerrar", self.finish))

    def update_pause(self):
        paused = self.timer.paused
        self.pause_button.set_icon_name(
            f"media-playback-{'start' if paused else 'pause'}-symbolic")
        self.pause_button.set_tooltip_text(f"{'Continuar' if paused else 'Pausar'} (Ctrl+P)")

    def show_details(self):
        self.details = Adw.Dialog(title="Passo e notas", content_width=460)
        self.details.connect("closed", self.details_closed)
        self.now_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        note = Adw.EntryRow(title="Veio outra coisa à cabeça? Anote e volte",
                            show_apply_button=True)
        note.connect("apply", self.capture)
        notes = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        notes.append(note)
        view = Adw.ToolbarView(content=column(self.now_box, notes))
        view.add_top_bar(Adw.HeaderBar())
        self.details.set_child(view)
        self.fill_details()
        self.details.present(self)

    def details_closed(self, *_):
        self.details = None
        self.show_controls()

    def fill_details(self):
        if not self.details:
            return
        while child := self.now_box.get_first_child():
            self.now_box.remove(child)
        step = self.store.next_step(self.task)
        now = line(self.check(step or self.task),
                   left(step["title"] if step else self.task["title"], "title-3", hexpand=True),
                   spacing=12)
        now.set_css_classes(["card", "now"])
        self.now_box.append(now)
        if self.task["done"]:
            self.now_box.append(label(
                "Tarefa concluída! Encerre o bloco ou use o tempo que sobrou.", "heading"))
        elif not step and self.task["steps"]:
            self.now_box.append(label("Todos os passos feitos. Marque acima se a tarefa acabou."))
        if self.store.settings["plan"] and self.task["plan"].strip():
            self.now_box.append(label(
                f"Se eu me distrair, então vou {self.task['plan'].strip()}", "dim-label"))

    def capture(self, entry):
        text = self.store.add_later(entry.get_text())
        entry.set_text("")
        if text:
            self.captured.append(text)
            self.toasts.add_toast(Adw.Toast(title="Guardado. Pode voltar.", timeout=2))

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
        self.last_seconds = self.timer.elapsed
        self.store.log_block(self.last_seconds, complete, self.timer.paused_seconds)
        self.mode, self.blocker, self.leaving = "done", None, None
        self.render()
        if complete:
            if self.store.settings["confetti"]:
                self.confetti.play()
            auto = self.store.settings["auto_break"]
            if auto:  # antes do aviso, porque trocar de tela silencia o som
                self.start_break()
            self.notify_user("Bloco concluído", "Hora da pausa." if auto else
                             "Hora de respirar. Quer fazer uma pausa?", sound="focus_sound")

    def page_done(self):
        minutes = int(self.last_seconds // 60)
        badge = Gtk.Image(icon_name="object-select-symbolic", pixel_size=44,
                          css_classes=["badge"], halign=Gtk.Align.CENTER)
        stats = line(spacing=12, halign=Gtk.Align.CENTER)
        for value, name in ((minutes or "<1", "min de foco"), (self.steps_done, "feitos"),
                            (len(self.captured) + self.resolved, "anotadas")):
            stat = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card", "stat"])
            stat.append(label(str(value), "value"))
            stat.append(label(name, "dim-label", "caption"))
            stats.append(stat)
        box = column(badge, label("Bloco encerrado", "title-1"),
                     label("Você começou, e isso conta."), stats)
        waiting, taken = [], set()
        for text in self.captured:  # o que foi anotado neste bloco e ainda não foi resolvido
            for i, item in enumerate(self.store.later):
                if item == text and i not in taken:
                    taken.add(i)
                    waiting.append(i)
                    break
        if waiting:
            box.append(label("Isto ainda importa?", "heading"))
            box.append(self.later_cards(waiting))
        box.append(with_icon(button("", self.start_break, "suggested-action"),
                             "media-playback-pause-symbolic",
                             f"Pausa de {self.store.settings['break']} min"))
        box.append(with_icon(button("", self.back_to_setup), "go-previous-symbolic",
                             "Voltar às tarefas"))
        return box

    def start_break(self):
        self.stop_sound()
        self.mode = "break"
        self.run_timer(self.store.settings["break"] * 60)

    def page_break(self):
        tip = Gtk.Label(label="Pausa: levante, beba água, alongue.", margin_start=10)
        return self.stage(tip, round_button("media-playback-stop-symbolic", "Encerrar a pausa",
                                            self.back_to_setup))

    def end_break(self):
        self.back_to_setup()
        self.notify_user("Fim da pausa", "Vamos ao próximo passo pequeno?", sound="break_sound")

    def back_to_setup(self):
        self.stop_sound()
        self.stop_tick()
        if self.mode == "break":  # no fim da pausa ou ao encerrar antes
            self.store.log_rest(self.timer.elapsed)
        self.mode = "setup"
        if self.task and self.task["done"]:
            self.task = None
        self.render()

    def stuck(self):
        small = Adw.EntryRow(title="Ação de até 2 minutos")
        thought = Adw.EntryRow(title="O que passa pela cabeça?")
        fair = Adw.EntryRow(title="Um olhar mais realista")
        rows = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        for row in (small, thought, fair):
            rows.append(row)
        dialog = Adw.AlertDialog(
            heading="Vamos diminuir",
            body="Travar é comum. Escolha uma ação bem pequena. Os pensamentos são "
                 "opcionais e não ficam salvos.", extra_child=rows)
        dialog.add_response("cancel", "Voltar")
        dialog.add_response("go", "Só 5 minutos")
        dialog.set_response_appearance("go", Adw.ResponseAppearance.SUGGESTED)

        def answer(_d, response):
            if response == "go":
                self.store.add_step(self.task, small.get_text(), first=True)
                self.minutes = 5
                self.start()
        dialog.connect("response", answer)
        dialog.present(self)

    # ---------- Anotado para depois
    def later_cards(self, indexes):
        cards = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        for i in indexes:
            card = line(left(self.store.later[i], "name", hexpand=True, margin_start=8),
                        icon_button("list-add-symbolic", "Virar tarefa",
                                    lambda i=i: self.resolve(self.store.later_to_task, i)),
                        icon_button("user-trash-symbolic", "Descartar",
                                    lambda i=i: self.resolve(self.store.drop_later, i)))
            card.set_css_classes(["card", "task"])
            cards.append(card)
        return cards

    def resolve(self, action, index):
        text = self.store.later[index]
        captured = text in self.captured
        action(index)
        if action == self.store.drop_later:
            def undo():
                self.store.later.insert(index, text)
                if captured and self.mode == "done":
                    self.captured.append(text)
                    self.resolved -= 1
            self.undo_toast("Anotação descartada", undo)
        if captured:
            self.captured.remove(text)
            self.resolved += 1
        GLib.idle_add(self.render)

    # ---------- Geral
    def notify_user(self, title, body, sound=None):
        note = Gio.Notification.new(title)
        note.set_body(body)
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
        dialog = Adw.AlertDialog(heading="Em que o Stepdoro se baseia", body=SCIENCE)
        dialog.add_response("ok", "Entendi")
        dialog.present(self)

    def confirm_close(self):
        dialog = Adw.AlertDialog(heading="Encerrar o bloco de foco?",
                                 body="Fechar o Stepdoro para o relógio. O tempo já feito fica salvo. "
                                      "Se quiser só tirar da frente, minimize.")
        dialog.add_response("stay", "Continuar focando")
        dialog.add_response("close", "Encerrar e fechar")
        dialog.set_default_response("stay")
        dialog.set_close_response("stay")

        def answer(_d, response):
            if response == "close":
                self.closing = True
                GLib.idle_add(self.close)  # depois que o diálogo sair
        dialog.connect("response", answer)
        dialog.present(self)

    def on_close(self, *_):
        if self.mode == "running" and not self.closing:
            if not self.get_visible_dialog():
                self.confirm_close()
            return True
        self.stop_sound()
        self.stop_tick()
        if getattr(self, "draft", None):
            self.draft.on_closed()
        if self.bridge:
            self.bridge.stop()
        if self.mode == "running":
            self.store.log_block(self.timer.elapsed, False, self.timer.paused_seconds)
        elif self.mode == "break":
            self.store.log_rest(self.timer.elapsed)
        self.store.save()
        return False


class App(Adw.Application):
    def __init__(self, store=None):
        super().__init__(application_id=APP_ID)
        self.store = store

    def do_activate(self):
        window = self.get_active_window()
        if not window:
            window = Window(self, self.store or Store())
        window.present()


def main():
    return App().run(sys.argv)
