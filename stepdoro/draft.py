"""Janela "Sugerir passos com IA": frase ou imagem vira um rascunho editável."""
import os
import tempfile
import threading

from gi.repository import Adw, Gdk, GLib, GObject, Gtk

from . import ai
from .core import PRIORITIES


class DraftDialog(Adw.Dialog):
    def __init__(self, window, text=""):
        super().__init__(title="Sugerir passos com IA", content_width=520, content_height=560)
        self.window, self.closed, self.assistant, self.job = window, False, None, 0
        self.clipboard = window.get_clipboard()
        self.toasts = Adw.ToastOverlay()
        view = Adw.ToolbarView(content=self.toasts)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)
        self.connect("closed", self.on_closed)

        self.buffer = Gtk.TextBuffer(text=text)
        self.ask_page = self.build_ask()
        self.toasts.set_child(self.ask_page)
        try:
            self.assistant = ai.Assistant()
        except (ai.AIError, OSError) as error:
            self.say(str(error) if isinstance(error, ai.AIError) else "A IA não iniciou.")
            self.go.set_sensitive(False)
        else:  # vai se preparando enquanto a pessoa escreve
            self.work(self.assistant.warm_up, lambda _r: None)

    def on_closed(self, *_):
        self.closed = True
        if self.assistant:
            self.assistant.stop()

    def say(self, text):
        self.toasts.add_toast(Adw.Toast(title=text, use_markup=False))

    def work(self, function, done, *args, failed=None):
        """Roda fora da interface; ignora o resultado se a janela fechou."""
        def finish(callback, value):
            if not self.closed and callback:
                callback(value)
            return GLib.SOURCE_REMOVE

        def run():
            try:
                result = function(*args)
            except ai.AIError as error:
                GLib.idle_add(finish, failed or self.say, str(error))
            else:
                GLib.idle_add(finish, done, result)
        threading.Thread(target=run, daemon=True).start()

    def page(self, *children):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_top=8,
                      margin_bottom=20, margin_start=20, margin_end=20)
        for child in children:
            box.append(child)
        return Gtk.ScrolledWindow(child=box, hscrollbar_policy=Gtk.PolicyType.NEVER)

    # ---------- Pedido
    def build_ask(self):
        hint = Gtk.Label(label="Conte do seu jeito. Também dá para arrastar ou colar "
                         "uma imagem com texto, como um print ou um aviso.", wrap=True, xalign=0,
                         css_classes=["dim-label"])
        field = Gtk.TextView(buffer=self.buffer, wrap_mode=Gtk.WrapMode.WORD_CHAR,
                             accepts_tab=False, top_margin=12, bottom_margin=12,
                             left_margin=14, right_margin=14, css_classes=["ask"])
        field.update_property([Gtk.AccessibleProperty.LABEL], ["O que você precisa fazer"])
        frame = Gtk.ScrolledWindow(child=field, min_content_height=170, vexpand=True,
                                   css_classes=["card"], overflow=Gtk.Overflow.HIDDEN)
        field.connect("paste-clipboard", self.on_paste)
        pick = Gtk.Button(icon_name="insert-image-symbolic", css_classes=["circular", "pick"],
                          tooltip_text="Escolher imagem", halign=Gtk.Align.END,
                          valign=Gtk.Align.END, margin_end=12, margin_bottom=12)
        pick.connect("clicked", lambda *_: self.pick_image())
        area = Gtk.Overlay(child=frame, vexpand=True)
        area.add_overlay(pick)
        area.add_overlay(self.build_drop_art())
        self.accept_drops(area, field)
        self.go = self.button("Sugerir passos", self.generate, "suggested-action")
        note = Gtk.Label(label="Experimental. Tudo acontece no seu computador.",
                         css_classes=["dim-label", "caption"])
        return self.page(hint, area, self.go, note)

    def button(self, text, callback, *css):
        b = Gtk.Button(label=text, css_classes=["pill", *css], halign=Gtk.Align.CENTER)
        b.connect("clicked", lambda *_: callback())
        return b

    def pick_image(self):
        images = Gtk.FileFilter(name="Imagens")
        images.add_pixbuf_formats()

        def chosen(dialog, result):
            try:
                self.load_image(dialog.open_finish(result).get_path())
            except GLib.Error:
                pass  # a pessoa cancelou
        Gtk.FileDialog(title="Escolher imagem", default_filter=images).open(
            self.window, None, chosen)

    # Arte que cobre o campo ao arrastar uma imagem e enquanto ela é lida
    def build_drop_art(self):
        self.art_icon = Gtk.Image(icon_name="insert-image-symbolic", pixel_size=56,
                                  css_classes=["badge"], halign=Gtk.Align.CENTER)
        self.art_spinner = Adw.Spinner(width_request=56, height_request=56, visible=False)
        self.art_text = Gtk.Label(css_classes=["title-3"])
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                      halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, vexpand=True)
        for child in (self.art_icon, self.art_spinner, self.art_text):
            box.append(child)
        zone = Gtk.Box(css_classes=["dropzone"])
        box.set_hexpand(True)
        zone.append(box)
        self.art = Gtk.Revealer(child=zone, can_target=False,
                                transition_type=Gtk.RevealerTransitionType.CROSSFADE)
        return self.art

    def show_art(self, text, reading=False):
        self.art_text.set_label(text)
        self.art_icon.set_visible(not reading)
        self.art_spinner.set_visible(reading)
        self.art.set_reveal_child(True)

    def accept_drops(self, area, field):
        # O campo de texto aceitaria o arquivo como texto e escreveria o caminho dele.
        controllers = field.observe_controllers()
        for i in range(controllers.get_n_items()):
            controller = controllers.get_item(i)
            if isinstance(controller, (Gtk.DropTarget, Gtk.DropTargetAsync)):
                controller.set_propagation_phase(Gtk.PropagationPhase.NONE)
        target = Gtk.DropTarget.new(GObject.TYPE_NONE, Gdk.DragAction.COPY)
        target.set_gtypes([Gdk.FileList, Gdk.Texture])

        def enter(*_):
            self.show_art("Solte a imagem aqui")
            return Gdk.DragAction.COPY
        target.connect("enter", enter)
        target.connect("leave", lambda *_: self.reading or self.art.set_reveal_child(False))
        target.connect("drop", lambda _t, value, _x, _y: self.take(value))
        area.add_controller(target)
        self.reading = False

    def take(self, value):
        """Recebe o que foi solto ou colado: arquivos ou a própria imagem."""
        if isinstance(value, Gdk.FileList):
            files = value.get_files()
            path = files[0].get_path() if files else None
            if path:
                self.load_image(path)
                return True
        elif isinstance(value, Gdk.Texture):
            handle, path = tempfile.mkstemp(suffix=".png")
            os.close(handle)
            value.save_to_png(path)
            self.load_image(path, temporary=True)
            return True
        self.art.set_reveal_child(False)
        self.say("Não consegui abrir essa imagem.")
        return False

    def on_paste(self, field):
        """Ctrl+V: arquivo ou imagem vai para a leitura; texto segue o caminho normal."""
        formats = self.clipboard.get_formats().union_deserialize_gtypes()
        if formats.contain_gtype(Gdk.FileList):
            kind = Gdk.FileList
        elif formats.contain_gtype(Gdk.Texture) and not formats.contain_gtype(GObject.TYPE_STRING):
            kind = Gdk.Texture
        else:
            return
        field.stop_emission_by_name("paste-clipboard")

        def pasted(clipboard, result):
            try:
                value = clipboard.read_value_finish(result)
            except GLib.Error:
                value = None
            if not self.closed:
                self.take(value)
        self.clipboard.read_value_async(kind, GLib.PRIORITY_DEFAULT, None, pasted)

    def load_image(self, source, temporary=False):
        def read():
            png = None
            try:
                png = ai.png_from_file(source)
                return ai.read_image(png)
            except GLib.Error as error:
                raise ai.AIError("Não consegui abrir essa imagem.") from error
            finally:
                for path in (png, source if temporary else None):
                    if path:
                        os.unlink(path)

        def finish(message):
            self.reading = False
            self.art.set_reveal_child(False)
            self.go.set_sensitive(self.assistant is not None)
            self.say(message)

        def done(text):
            self.buffer.set_text(text)
            finish("Confira o texto lido antes de continuar.")
        self.reading = True
        self.go.set_sensitive(False)
        self.show_art("Lendo a imagem…", reading=True)
        self.work(read, done, failed=finish)

    # ---------- Sugestão
    def generate(self):
        start, end = self.buffer.get_bounds()
        text = self.buffer.get_text(start, end, False).strip()
        if not text:
            self.say("Escreva uma frase ou use uma imagem.")
            return
        self.job += 1
        job = self.job
        waiting = Adw.StatusPage(title="Dividindo em passos…",
                                 description="Leva uns 10 segundos. Na primeira vez, até 30.",
                                 paintable=Adw.SpinnerPaintable())
        waiting.get_paintable().set_widget(waiting)
        waiting.set_child(self.button("Cancelar", self.back))
        self.toasts.set_child(waiting)

        def failed(message):
            if job == self.job:
                self.back()
                self.say(message)
        self.work(self.assistant.suggest, lambda d: job == self.job and self.show_draft(d),
                  text, failed=failed)

    def back(self):
        self.job += 1  # descarta uma resposta que ainda esteja a caminho
        self.toasts.set_child(self.ask_page)

    def show_draft(self, draft):
        self.name = Adw.EntryRow(title="Tarefa", text=draft["title"])
        title = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        title.append(self.name)
        self.priority = Adw.ToggleGroup(css_classes=["round"], halign=Gtk.Align.CENTER)
        for key, word in zip(PRIORITIES, ("Agora", "Logo", "Depois")):
            self.priority.add(Adw.Toggle(name=key, label=word))
        self.priority.set_active_name(draft["priority"])
        self.steps = Gtk.ListBox(css_classes=["boxed-list"],
                                 selection_mode=Gtk.SelectionMode.NONE)
        self.rows = []
        for step in draft["steps"]:
            self.add_row(step)
        warning = Gtk.Label(label="É só um rascunho e pode ter erros. "
                            "Mude ou apague o que não fizer sentido.", wrap=True,
                            justify=Gtk.Justification.CENTER, css_classes=["dim-label"])
        actions = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER)
        actions.append(self.button("Voltar", self.back))
        actions.append(self.button("Salvar tarefa", self.save, "suggested-action"))
        self.toasts.set_child(self.page(
            warning, title, self.priority, self.steps,
            self.button("Adicionar passo", lambda: self.add_row("").grab_focus(), "flat"),
            actions))

    def add_row(self, text):
        row = Adw.EntryRow(title="Passo", text=text)
        remove = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text="Remover passo",
                            valign=Gtk.Align.CENTER, css_classes=["flat"])

        def drop(*_):
            self.rows.remove(row)
            self.steps.remove(row)
        remove.connect("clicked", drop)
        row.add_suffix(remove)
        self.rows.append(row)
        self.steps.append(row)
        return row

    def save(self):
        store = self.window.store
        task = store.add_task(self.name.get_text(), self.priority.get_active_name())
        if not task:
            self.say("Dê um nome para a tarefa.")
            return
        for row in self.rows:
            store.add_step(task, row.get_text())
        self.window.new_entry.set_text("")
        self.window.expanded.add(task["id"])
        self.window.refresh()
        self.close()


def model_row(on_ready):
    """Linha dos ajustes que mostra o que falta e baixa o modelo."""
    row = Adw.ActionRow(title="Modelo Qwen3.5 2B")
    action = Gtk.Button(valign=Gtk.Align.CENTER)
    row.add_suffix(action)
    state = {"busy": False, "cancel": False}
    row.connect("destroy", lambda *_: state.update(cancel=True))

    def refresh(message=None):
        packages = ai.missing_tools()
        ready = ai.has_model()
        action.set_visible(not ready and not packages)
        action.set_label("Baixar")
        row.set_subtitle_selectable(bool(packages))
        row.set_subtitle(message or (
            "Antes, no terminal: sudo apt install " + " ".join(packages) if packages else
            "Pronto para usar" if ready else "1,3 GB, só uma vez. Usa uns 2 GB de memória."))
        on_ready(ready and not packages)

    def clicked(*_):
        if state["busy"]:
            state["cancel"] = True
            return
        state.update(busy=True, cancel=False)
        action.set_label("Cancelar")
        shown = [-1]

        def progress(fraction):
            percent = int(fraction * 100)
            if percent != shown[0]:
                shown[0] = percent
                GLib.idle_add(row.set_subtitle, f"Baixando: {percent}%")

        def finish(message):
            state["busy"] = False
            refresh(message)

        def run():
            message = None
            try:
                ai.download(progress, lambda: state["cancel"])
            except ai.AIError as error:
                message = str(error)
            GLib.idle_add(finish, message)
        threading.Thread(target=run, daemon=True).start()
    action.connect("clicked", clicked)
    refresh()
    return row
