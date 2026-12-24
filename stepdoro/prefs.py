"""Tela de ajustes. Tudo vale na hora, sem botão de salvar."""
from gi.repository import Adw, Gio, GObject, Gtk

from . import autostart
from .core import CHOICES, parse_presets
from .draft import model_row
from .sound import play_sound
from .style import PALETTES

SOUND_NAMES = ("Conquista (jogo antigo)", "Nova fase (jogo antigo)", "Brilho", "Marimba", "Sino",
               "Chamado")
NAMES = {
    "focus_sound": ("Fim do foco", SOUND_NAMES),
    "break_sound": ("Fim da pausa", SOUND_NAMES),
    "theme": ("Tema", ("Igual ao sistema", "Claro", "Escuro", "Preto total")),
    "text": ("Tamanho do texto", ("Normal", "Grande", "Maior")),
    "clock": ("Relógio", ("Anel com números", "Anel sem números", "Barra", "Só números")),
}


def installed_apps(own_id):
    """[(id, nome, ícone)] dos apps que aparecem no menu, em ordem alfabética."""
    apps = {}
    for info in Gio.AppInfo.get_all():
        app_id = (info.get_id() or "").removesuffix(".desktop")
        if app_id and app_id != own_id and info.should_show():
            apps[app_id] = (info.get_display_name(), info.get_icon())
    return sorted(((i, n, icon) for i, (n, icon) in apps.items()), key=lambda a: a[1].casefold())


def apps_page(window, on_change):
    store = window.store
    group = Adw.PreferencesGroup(
        description="Marque só o que distrai. Deixe de fora o que você usa para estudar.")
    rows = []
    for app_id, name, icon in installed_apps(window.get_application().get_application_id()):
        row = Adw.SwitchRow(use_markup=False, title=name,
                            active=app_id in store.settings["blocked"])
        row.add_prefix(Gtk.Image(gicon=icon, pixel_size=32))

        def toggled(r, _p, app_id=app_id):
            chosen = [a for a in store.settings["blocked"] if a != app_id]
            store.set("blocked", chosen + [app_id] if r.get_active() else chosen)
            on_change()
        row.connect("notify::active", toggled)
        group.add(row)
        rows.append((name.casefold(), row))
    search = Gtk.SearchEntry(placeholder_text="Buscar app", margin_start=12, margin_end=12,
                             margin_bottom=6)
    search.connect("search-changed", lambda e: [
        r.set_visible(e.get_text().casefold() in n) for n, r in rows])
    page = Adw.PreferencesPage()
    page.add(group)
    view = Adw.ToolbarView(content=page)
    view.add_top_bar(Adw.HeaderBar())
    view.add_top_bar(search)
    return Adw.NavigationPage(title="Apps bloqueados", child=view)


def open_prefs(window):
    store = window.store
    dialog = Adw.PreferencesDialog(title="Ajustes", content_height=640)
    page = Adw.PreferencesPage()
    dialog.add(page)

    def change(key, value):
        if store.settings[key] != value:
            store.set(key, value)
            window.apply_settings()

    def group(title, *rows):
        g = Adw.PreferencesGroup(title=title)
        for row in rows:
            g.add(row)
        page.add(g)

    def combo(key):
        title, names = NAMES[key]
        row = Adw.ComboRow(title=title, model=Gtk.StringList.new(names),
                           selected=CHOICES[key].index(store.settings[key]))
        row.connect("notify::selected",
                    lambda r, _p: change(key, CHOICES[key][r.get_selected()]))
        return row

    def switch(key, title, subtitle=""):
        row = Adw.SwitchRow(title=title, subtitle=subtitle, active=store.settings[key])
        row.connect("notify::active", lambda r, _p: change(key, r.get_active()))
        return row

    def sound_combo(key):
        row = combo(key)
        row.connect("notify::selected", lambda *_: play_sound(store.settings[key]))
        listen = Gtk.Button(icon_name="media-playback-start-symbolic", tooltip_text="Ouvir",
                            valign=Gtk.Align.CENTER, css_classes=["flat"])
        listen.connect("clicked", lambda *_: play_sound(store.settings[key]))
        row.add_suffix(listen)
        sound.bind_property("active", row, "sensitive", GObject.BindingFlags.SYNC_CREATE)
        return row

    colors = Adw.ActionRow(title="Cor")
    first = None
    for key, (name, _a, _b) in PALETTES.items():
        dot = Gtk.ToggleButton(css_classes=["swatch", key], tooltip_text=name, group=first,
                               active=store.settings["palette"] == key,
                               valign=Gtk.Align.CENTER, margin_start=5, margin_end=5)
        first = first or dot
        dot.connect("toggled", lambda d, k=key: d.get_active() and change("palette", k))
        colors.add_suffix(dot)

    presets = Adw.EntryRow(title="Atalhos de tempo, em minutos (até 8)", show_apply_button=True,
                           text=", ".join(map(str, store.settings["presets"])))

    def set_presets(row):
        values = parse_presets(row.get_text())
        if values:
            row.remove_css_class("error")
            change("presets", values)
        else:
            row.add_css_class("error")
            dialog.add_toast(Adw.Toast(title="Use até 8 números de 1 a 180. Ex.: 5, 15, 30"))
    presets.connect("apply", set_presets)

    default = Adw.SpinRow.new_with_range(1, 180, 5)
    default.set_title("Tempo padrão do foco")
    default.set_subtitle("Em minutos. O Pomodoro clássico usa 25")
    default.set_value(store.settings["minutes"])

    def set_default(row, _p):
        window.minutes = int(row.get_value())
        change("minutes", window.minutes)
    default.connect("notify::value", set_default)

    pause = Adw.SpinRow.new_with_range(1, 60, 1)
    pause.set_title("Duração da pausa")
    pause.set_subtitle("Em minutos")
    pause.set_value(store.settings["break"])
    pause.connect("notify::value", lambda r, _p: change("break", int(r.get_value())))

    group("Aparência", combo("theme"), colors, combo("text"), combo("clock"),
          switch("days", "Mostrar “Seus dias”", "Quadro com os dias em que você usou o Stepdoro"))
    group("Tempo", default, presets, pause,
          switch("auto_break", "Começar a pausa sozinho", "Quando o tempo do bloco acabar"))
    group("Durante o foco",
          switch("halfway", "Lembrete no meio do bloco", "Pergunta se você ainda está na tarefa"),
          switch("plan", "Plano “se… então…”", "Mostra o campo antes de começar"),
          switch("confetti", "Confete", "Comemora quando o tempo do bloco acaba"))
    sound = switch("sound", "Tocar som",
                   "Repete até você voltar ao Stepdoro, no máximo 6 vezes")
    group("Som", sound, sound_combo("focus_sound"), sound_combo("break_sound"))

    ready = autostart.available()
    login = Adw.SwitchRow(title="Abrir ao ligar o computador", active=autostart.enabled(),
                          sensitive=ready, subtitle="Logo depois de entrar na sua conta" if ready
                          else "Antes, rode ./instalar.sh na pasta do projeto")

    def set_login(row, _p):
        try:
            autostart.set_enabled(row.get_active())
        except OSError:
            dialog.add_toast(Adw.Toast(title="Não consegui mudar o início automático."))
    login.connect("notify::active", set_login)
    group("Sistema", login)

    apps = Adw.ActionRow(title="Apps bloqueados", activatable=True)
    apps.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))

    def count():
        n = len(store.settings["blocked"])
        apps.set_subtitle("Nenhum escolhido" if not n else
                          "1 escolhido" if n == 1 else f"{n} escolhidos")
    count()
    apps.connect("activated", lambda *_: dialog.push_subpage(apps_page(window, count)))
    blocking = (switch("block", "Bloquear apps durante o foco",
                       "Avisa 5 segundos antes de fechar. Salve seu trabalho."),
                apps,
                switch("browser", "Conectar à extensão do Firefox",
                       "Bloqueia sites junto com o foco. A conexão não sai do computador."))
    for row in blocking:  # sem atalho para burlar no meio do bloco
        row.set_sensitive(not window.locked())
    group("Bloqueio", *blocking)

    helper = switch("ai", "Sugerir passos com IA",
                    "Cria um rascunho a partir de uma frase ou imagem. Pode errar.")

    def model_ready(ready):
        helper.set_sensitive(ready)
        if not ready:
            helper.set_active(False)
    group("Assistente (experimental)", helper, model_row(model_ready))
    dialog.connect("closed", lambda *_: window.arm_blocker())
    dialog.present(window)
    return dialog
