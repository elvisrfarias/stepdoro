"""Toca os sons do fim do foco e da pausa. Os arquivos são gerados por data/sons.py."""
import shutil
from pathlib import Path

from gi.repository import Gio, GLib


def play_sound(name):
    player = next(filter(None, map(shutil.which, ("pw-play", "paplay", "aplay"))), None)
    if player:
        try:
            Gio.Subprocess.new([player, str(Path(__file__).with_name(f"{name}.wav"))],
                               Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            pass  # sem som não é motivo para interromper o foco
