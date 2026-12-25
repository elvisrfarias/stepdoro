"""Toca os sons do fim do foco e da pausa. Os arquivos são gerados por data/sons.py."""
import shutil
from pathlib import Path

from gi.repository import Gio, GLib

from .core import SANDBOX

# O pw-play existe no Flatpak, mas lá só a saída do PulseAudio é liberada.
PLAYERS = ("paplay",) if SANDBOX else ("pw-play", "paplay", "aplay")


def play_sound(name):
    player = next(filter(None, map(shutil.which, PLAYERS)), None)
    if player:
        try:
            Gio.Subprocess.new([player, str(Path(__file__).with_name(f"{name}.wav"))],
                               Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            pass  # sem som não é motivo para interromper o foco
