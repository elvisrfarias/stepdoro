"""Lembrete para começar: um timer do systemd do usuário, que funciona com o app fechado."""
import os
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from .core import SANDBOX

NAME = "io.github.stepdoro.Stepdoro.lembrete"
ARG = "--lembrete"
LATE = timedelta(hours=1)  # se o computador estava suspenso, ainda vale até aqui
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def available():
    return not SANDBOX and shutil.which("systemctl") is not None


def folder():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "systemd/user"


def units(times, project=None):
    """Conteúdo do serviço e do timer; times são 7 horários 'HH:MM', ou '' sem lembrete."""
    project = str(project or Path(__file__).resolve().parent.parent).replace("%", "%%")
    when = "".join(f"OnCalendar={day} *-*-* {t}:00\n" for day, t in zip(DAYS, times) if t)
    return {
        f"{NAME}.service": "[Unit]\nDescription=Lembrete do Stepdoro\n\n[Service]\n"
                           f"WorkingDirectory={project}\n"
                           f"ExecStart=/usr/bin/env python3 -m stepdoro {ARG}\n",
        f"{NAME}.timer": "[Unit]\nDescription=Horários do lembrete do Stepdoro\n\n[Timer]\n"
                         f"{when}AccuracySec=1s\n\n[Install]\nWantedBy=timers.target\n"}


def systemctl(*args):
    subprocess.run(["systemctl", "--user", *args], check=True, timeout=10, capture_output=True)


def apply(settings):
    """Deixa o timer igual aos ajustes. Dá OSError ou SubprocessError se não conseguir."""
    timer = f"{NAME}.timer"
    if settings["remind"] and any(settings["remind_times"]):
        wanted = units(settings["remind_times"])
        paths = {folder() / name: text for name, text in wanted.items()}
        if all(p.exists() and p.read_text("utf-8") == text for p, text in paths.items()):
            return
        folder().mkdir(parents=True, exist_ok=True)
        for path, text in paths.items():
            path.write_text(text, "utf-8")
        try:
            systemctl("daemon-reload")
            systemctl("enable", timer)
            systemctl("restart", timer)  # recalcula os horários
        except (OSError, subprocess.SubprocessError):
            for path in paths:  # senão a próxima tentativa acharia que já está pronto
                path.unlink(missing_ok=True)
            raise
    elif (folder() / timer).exists():
        systemctl("disable", "--now", timer)
        for name in units([""] * 7):
            (folder() / name).unlink(missing_ok=True)
        systemctl("daemon-reload")


def due(store, now=None):
    """É hora de lembrar? Não em folga, com a meta batida ou muito depois do horário."""
    now = now or datetime.now()
    chosen = store.settings["remind_times"][now.weekday()]
    if not store.settings["remind"] or not chosen:
        return False
    hour, minute = map(int, chosen.split(":"))
    late = now - now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    goal = store.goal(now.date())
    done = store.log.get(now.date().isoformat(), 0) // 60
    return timedelta(0) <= late <= LATE and done < goal
