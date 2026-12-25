"""Abrir junto com o computador: uma cópia do atalho do menu na pasta de início da sessão."""
import os
from pathlib import Path

from .core import SANDBOX

FILE = "io.github.stepdoro.Stepdoro.desktop"


def paths():
    data = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    config = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(data) / "applications" / FILE, Path(config) / "autostart" / FILE


def available():
    return not SANDBOX and paths()[0].exists()  # o atalho é criado pelo instalar.sh


def enabled():
    return paths()[1].exists()


def set_enabled(on):
    menu, auto = paths()
    if on:
        auto.parent.mkdir(parents=True, exist_ok=True)
        auto.write_text(menu.read_text("utf-8"), "utf-8")
    else:
        auto.unlink(missing_ok=True)
