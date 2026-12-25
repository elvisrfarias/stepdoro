"""Tela de ajustes. Tudo vale na hora, sem botão de salvar."""
import subprocess
from datetime import date

from gi.repository import Adw, Gio, GLib, GObject, Gtk

from . import autostart, reminder
from .core import CHOICES, GOAL_MAX, SANDBOX, TIMES, clean_backup, parse_presets
from .days import WEEKDAYS, duration
from .sound import Ambient, play_sound
from .style import PALETTES

SOUND_NAMES = ("Conquista (jogo antigo)", "Nova fase (jogo antigo)", "Brilho", "Marimba", "Sino",
               "Chamado")
FLATPAK = "Não disponível na versão Flatpak"
NAMES = {
    "ambient": ("Som de fundo", ("Nenhum", "Chuva", "Ruído marrom")),
    "ambient_volume": ("Volume do som de fundo", ("Baixo", "Médio", "Alto")),
    "focus_sound": ("Fim do foco", SOUND_NAMES),
    "break_sound": ("Fim da pausa", SOUND_NAMES),
    "theme": ("Tema", ("Branco", "Preto")),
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


def reminder_page(window, on_change, toast):
    """Liga o lembrete e escolhe um horário para cada dia da semana."""
    store = window.store

    def apply():
        try:
            reminder.apply(store.settings)
        except (OSError, subprocess.SubprocessError):
            toast("Não consegui agendar o lembrete.")
            return False
        finally:
            on_change()
        return True
    ready = autostart.available() and reminder.available()
    switch = Adw.SwitchRow(title="Lembrar de começar", active=store.settings["remind"],
                           sensitive=ready or store.settings["remind"],
                           subtitle="Funciona também com o Stepdoro fechado" if ready else
                           FLATPAK if SANDBOX else "Precisa do systemd e do atalho criado por ./instalar.sh")

    def toggled(row, _p):
        if row.get_active() != store.settings["remind"]:
            store.set("remind", row.get_active())
            if not apply() and row.get_active():
                row.set_active(False)
    switch.connect("notify::active", toggled)
    first = Adw.PreferencesGroup()
    first.add(switch)
    group = Adw.PreferencesGroup(
        title="Horários", description="Não avisa em dia de folga, com a meta batida, "
                                      "nem durante o foco ou a pausa.")
    switch.bind_property("active", group, "sensitive", GObject.BindingFlags.SYNC_CREATE)

    def chosen(row, _p, i):
        times = list(store.settings["remind_times"])
        times[i] = ("", *TIMES)[row.get_selected()]
        store.set("remind_times", times)
        apply()
    for i, name in enumerate(WEEKDAYS):
        row = Adw.ComboRow(title=name, model=Gtk.StringList.new(("Sem lembrete", *TIMES)),
                           selected=("", *TIMES).index(store.settings["remind_times"][i]))
        row.connect("notify::selected", chosen, i)
        group.add(row)
    page = Adw.PreferencesPage()
    page.add(first)
    page.add(group)
    view = Adw.ToolbarView(content=page)
    view.add_top_bar(Adw.HeaderBar())
    return Adw.NavigationPage(title="Lembrete", child=view)


def backup_rows(window, dialog):
    """Exportar e restaurar tudo o que o app guarda, em um arquivo só."""
    store = window.store
    kind = Gtk.FileFilter(name="Backup do Stepdoro", patterns=["*.json"])

    def toast(text):
        dialog.add_toast(Adw.Toast(title=text))

    def export(*_):
        def chosen(files, result):
            try:
                file = files.save_finish(result)
            except GLib.Error:
                return  # desistiu
            try:
                file.replace_contents(store.dump().encode(), None, False,
                                      Gio.FileCreateFlags.PRIVATE, None)
                toast("Backup salvo 💾")
            except GLib.Error:
                toast("Não consegui salvar o backup nesse lugar.")
        Gtk.FileDialog(title="Exportar backup", default_filter=kind,
                       initial_name=f"stepdoro-backup-{date.today().isoformat()}.json",
                       ).save(window, None, chosen)

    def restore(*_):
        def chosen(files, result):
            try:
                file = files.open_finish(result)
            except GLib.Error:
                return
            try:
                data = clean_backup(file.load_contents(None)[1].decode())
            except (GLib.Error, ValueError, TypeError):
                toast("Esse arquivo não é um backup do Stepdoro.")
                return
            confirm_restore(window, dialog, data)
        Gtk.FileDialog(title="Restaurar backup", default_filter=kind).open(window, None, chosen)

    save = Adw.ActionRow(title="Exportar backup", activatable=True,
                         subtitle="Histórico, metas, anotações e ajustes em um arquivo")
    load = Adw.ActionRow(title="Restaurar backup", activatable=True,
                         subtitle="Troca os dados atuais pelos do arquivo",
                         sensitive=window.mode not in ("running", "break"))
    for row, icon, callback in ((save, "document-save-symbolic", export),
                                (load, "document-open-symbolic", restore)):
        row.add_suffix(Gtk.Image(icon_name=icon))
        row.connect("activated", callback)
    return save, load


def confirm_restore(window, dialog, data):
    store = window.store
    days = sum(n > 0 for n in data["log"].values())
    ask = Adw.AlertDialog(
        heading="Trocar os dados atuais?",
        body=f"O backup tem {days} {'dia' if days == 1 else 'dias'} de uso e "
             f"{duration(sum(data['log'].values()))} de foco. Ele substitui o histórico, as metas, "
             "as anotações e os ajustes. Uma cópia dos dados de agora fica guardada.")
    ask.add_response("cancel", "Cancelar")
    ask.add_response("restore", "Restaurar")
    ask.set_response_appearance("restore", Adw.ResponseAppearance.DESTRUCTIVE)
    ask.set_close_response("cancel")

    def answer(_d, response):
        if response != "restore":
            return
        try:
            store.restore(data)
        except OSError:
            dialog.add_toast(Adw.Toast(title="Não consegui restaurar o backup."))
            return
        text = "Backup restaurado ✅"
        try:
            reminder.apply(store.settings)
        except (OSError, subprocess.SubprocessError):
            text = "Backup restaurado, mas não consegui agendar o lembrete."
        window.minutes = store.settings["minutes"]
        dialog.force_close()  # os ajustes abertos ainda mostram os valores antigos
        window.back_to_setup()
        window.apply_settings()
        window.toasts.add_toast(Adw.Toast(title=text))
    ask.connect("response", answer)
    ask.present(dialog)


def goals_group(window):
    """Uma linha por dia da semana, em horas."""
    store = window.store
    group = Adw.PreferencesGroup(title="Meta de cada dia", description="Em horas. 0 é folga.")

    def changed(row, _p, i):
        goals = list(store.settings["goals"])
        goals[i] = round(row.get_value() * 60)
        if goals != store.settings["goals"]:
            store.set("goals", goals)
            if i == date.today().weekday():
                store.set_light(None)  # vale a escolha mais recente
            window.apply_settings()
    for i, name in enumerate(WEEKDAYS):
        row = Adw.SpinRow.new_with_range(0, GOAL_MAX / 60, 0.5)
        row.set_title(name)
        row.set_digits(2)  # aceita 1,25 (1 h 15 min) digitado
        row.set_value(store.settings["goals"][i] / 60)
        row.connect("notify::value", changed, i)
        group.add(row)
    return group


def open_goals(window):
    page = Adw.PreferencesPage()
    page.add(goals_group(window))
    view = Adw.ToolbarView(content=page)
    view.add_top_bar(Adw.HeaderBar())
    dialog = Adw.Dialog(title="Suas metas", content_width=460, content_height=600, child=view)
    dialog.present(window)
    return dialog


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
    for key, (name, *_colors) in PALETTES.items():
        dot = Gtk.ToggleButton(css_classes=["swatch", key], tooltip_text=name, group=first,
                               active=store.settings["palette"] == key,
                               valign=Gtk.Align.CENTER, margin_start=3, margin_end=3)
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

    page.add(goals_group(window))
    group("Aparência", combo("theme"), colors, combo("text"), combo("clock"),
          switch("days", "Mostrar “Seus dias”", "Quadro com os dias em que você usou o Stepdoro"))

    group("Motivação",
          switch("game", "Pontos, sequência e conquistas", "Mostra seu progresso como em um jogo"))
    group("Tempo", default, presets, pause,
          switch("auto_break", "Começar a pausa sozinho", "Quando o tempo do bloco acabar"))
    plan = Adw.EntryRow(title="Se eu me distrair, então vou… (ex.: anotar e voltar)",
                        show_apply_button=True, text=store.settings["plan_text"])
    plan.connect("apply", lambda r: change("plan_text", r.get_text().strip()))
    group("Durante o foco",
          switch("halfway", "Lembrete no meio do bloco", "Pergunta se você ainda está no foco"),
          plan,
          switch("confetti", "Confete", "Comemora quando o tempo do bloco acaba"))
    sound = switch("sound", "Tocar som",
                   "Repete até você voltar ao Stepdoro, no máximo 6 vezes")
    preview = Ambient()

    def listen_ambient(*_):
        preview.stop()
        if store.settings["ambient"] != "none" and window.mode != "running":
            preview.play(store.settings["ambient"], store.settings["ambient_volume"])
            GLib.timeout_add_seconds(5, stop_preview, preview.process)

    def stop_preview(process):
        if preview.process is process:  # outra escolha começou uma prévia nova
            preview.stop()
        return GLib.SOURCE_REMOVE
    background = combo("ambient"), combo("ambient_volume")
    background[0].set_subtitle("Toca só durante o foco")
    for row in background:
        row.connect("notify::selected", listen_ambient)
    dialog.connect("closed", lambda *_: preview.stop())
    group("Som", *background, sound, sound_combo("focus_sound"), sound_combo("break_sound"))

    ready = autostart.available()
    login = Adw.SwitchRow(title="Abrir ao ligar o computador", active=autostart.enabled(),
                          sensitive=ready, subtitle="Logo depois de entrar na sua conta" if ready
                          else FLATPAK if SANDBOX else "Antes, rode ./instalar.sh na pasta do projeto")

    def set_login(row, _p):
        try:
            autostart.set_enabled(row.get_active())
        except OSError:
            dialog.add_toast(Adw.Toast(title="Não consegui mudar o início automático."))
    login.connect("notify::active", set_login)

    remind = Adw.ActionRow(title="Lembrete para começar", activatable=True)
    remind.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))

    def show_remind():
        n = sum(map(bool, store.settings["remind_times"]))
        remind.set_subtitle("Desligado" if not store.settings["remind"] or not n else
                            "1 dia por semana" if n == 1 else f"{n} dias por semana")
    show_remind()
    remind.connect("activated", lambda *_: dialog.push_subpage(reminder_page(
        window, show_remind, lambda text: dialog.add_toast(Adw.Toast(title=text)))))
    group("Sistema", login, remind)
    group("Seus dados", *backup_rows(window, dialog))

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
        row.set_sensitive(not window.locked() and not (SANDBOX and row is not blocking[2]))
    if SANDBOX:
        blocking[0].set_subtitle(FLATPAK)
    group("Bloqueio", *blocking)

    dialog.connect("closed", lambda *_: window.arm_blocker())
    dialog.present(window)
    return dialog
