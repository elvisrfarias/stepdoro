"""Fecha, com aviso, os apps que a pessoa escolheu bloquear durante o foco.

Cada app aberto pelo menu do GNOME (ou via Snap/Flatpak) roda numa unidade do
systemd com o nome dele. É isso que usamos para saber quem é quem. Vários apps do
GNOME (Arquivos, Relógios...) são abertos pelo D-Bus e ficam sem unidade própria;
esses, e os abertos pelo terminal, são reconhecidos pelo programa que está rodando.
Só enviamos SIGTERM (pedido para fechar), nunca SIGKILL.
"""
import os
import re
import shutil
import signal
import time
from pathlib import Path

from gi.repository import Gio, GLib

GRACE, EXTRA, RETRY = 10, 60, 30
SNAP = re.compile(r"^snap\.([^.]+)\..+\.(?:scope|service)$")
UNITS = (re.compile(r"^app-(?:gnome-|flatpak-)?(.+)-\d+\.scope$"),
         re.compile(r"^app-(?:gnome-|flatpak-)?(.+?)(?:@.*)?\.service$"),
         re.compile(r"^dbus-:[\d.]+-(.+)@\d+\.service$"))


def matches(app_id, unit):
    snap = SNAP.match(unit)
    if snap:
        return "_" in app_id and app_id.split("_")[0] == snap[1]
    for pattern in UNITS:
        found = pattern.match(unit)
        if found:
            name = re.sub(r"\\x([0-9a-f]{2})", lambda m: chr(int(m[1], 16)), found[1])
            return name == app_id
    return False


def units_of(pid, proc=Path("/proc")):
    try:
        text = (proc / str(pid) / "cgroup").read_text()
    except OSError:
        return []
    return [part for part in text.strip().split("/")
            if part.endswith((".scope", ".service"))]


INTERPRETERS = re.compile(r"^(python[\d.]*|gjs|gjs-console|perl|sh|bash|dash|env)$")
SERVICE = "--gapplication-service"


def program_of(app_id):
    """Caminho real do programa de um app, ou None se ele não identifica o app."""
    info = next((a for a in Gio.AppInfo.get_all() if a.get_id() == app_id + ".desktop"), None)
    path = shutil.which(info.get_executable() or "") if info else None
    if not path or path.startswith("/snap/"):  # Snap sempre tem unidade própria
        return None
    path = os.path.realpath(path)
    name = os.path.basename(path)
    return None if INTERPRETERS.match(name) or name in ("flatpak", "snap") else path


def runs(argv, program):
    """O comando argv é o programa? Vale também para scripts: python3 /usr/bin/app."""
    if argv and INTERPRETERS.match(os.path.basename(argv[0])):
        argv = [a for a in argv[1:] if not a.startswith("-")]
    if not argv:
        return False
    path = argv[0] if "/" in argv[0] else shutil.which(argv[0]) or ""
    return os.path.realpath(path) in (program, program + ".bin")  # .bin: LibreOffice


def has_window(app_id):
    """Apps do D-Bus também rodam escondidos (busca do GNOME); só importa se há janela."""
    path = "/" + app_id.replace(".", "/").replace("-", "_") + "/window"
    try:
        xml = Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
            app_id, path, "org.freedesktop.DBus.Introspectable", "Introspect", None, None,
            Gio.DBusCallFlags.NO_AUTO_START, 300).unpack()[0]
    except GLib.Error:
        return False
    return "<node name=" in xml


def argv_of(pid, proc=Path("/proc")):
    try:
        return (proc / str(pid) / "cmdline").read_bytes().decode(errors="replace").split("\0")[:-1]
    except OSError:
        return []


def scan(app_ids, proc=Path("/proc"), programs=None, has_window=has_window):
    """{app: [pids]} dos apps pedidos que estão abertos, só do próprio usuário."""
    found, own = {}, units_of(os.getpid())[-1:]
    programs = programs or {}
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            if entry.stat().st_uid != os.getuid():
                continue
        except OSError:
            continue
        units = units_of(entry.name, proc)
        if units[-1:] == own:  # nunca fecha o próprio Stepdoro
            continue
        named = [a for a in app_ids if any(matches(a, unit) for unit in units)]
        argv = argv_of(entry.name, proc) if programs else []
        if not named and argv:
            named = [a for a in app_ids if programs.get(a) and runs(argv, programs[a])][:1]
        for app_id in named:
            if SERVICE not in argv or has_window(app_id):
                found.setdefault(app_id, []).append(int(entry.name))
    return found


class Blocker:
    def __init__(self, app_ids, warn, scan=None, kill=os.kill, clock=time.monotonic):
        self.app_ids, self.warn = list(app_ids), warn
        if not scan:
            programs = {a: program_of(a) for a in self.app_ids}
            scan = lambda ids: globals()["scan"](ids, programs=programs)  # noqa: E731
        self.scan, self.kill, self.clock = scan, kill, clock
        self.deadlines, self.extended = {}, set()

    def poll(self):
        running, now = self.scan(self.app_ids), self.clock()
        self.deadlines = {a: d for a, d in self.deadlines.items() if a in running}
        for app_id, pids in running.items():
            if app_id not in self.deadlines:
                self.deadlines[app_id] = now + GRACE
                self.warn(app_id, app_id not in self.extended)
            elif now >= self.deadlines[app_id]:
                for pid in pids:
                    try:
                        self.kill(pid, signal.SIGTERM)
                    except OSError:
                        pass
                self.deadlines[app_id] = now + RETRY

    def more_time(self, app_id):
        """Mais um minuto para salvar, uma vez por app em cada bloco."""
        if app_id not in self.deadlines or app_id in self.extended:
            return False
        self.extended.add(app_id)
        self.deadlines[app_id] = self.clock() + EXTRA
        return True
