"""Toca os sons do fim do foco e da pausa. Os arquivos são gerados por data/sons.py."""
import array
import shutil
import subprocess
import threading
import wave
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


VOLUMES = {"low": 0.3, "medium": 0.6, "high": 1.0}


def raw_player(rate):
    """Comando que toca amostras de 16 bits recebidas pela entrada padrão."""
    args = {"pw-play": ["--raw", "--format=s16", "--channels=1", f"--rate={rate}", "-"],
            "paplay": ["--raw", "--format=s16le", "--channels=1", f"--rate={rate}"],
            "aplay": ["-q", "-t", "raw", "-f", "S16_LE", "-c", "1", "-r", str(rate)]}
    for name in PLAYERS:
        path = shutil.which(name)
        if path:
            return [path, *args[name]]
    return None


class Ambient:
    """Som de fundo contínuo. Repete o arquivo sem intervalo até stop()."""
    def __init__(self):
        self.process = self.playing = None

    def play(self, name, volume):
        if self.playing == (name, volume) and self.process.poll() is None:
            return
        self.stop()
        with wave.open(str(Path(__file__).with_name(f"{name}.wav"))) as f:
            samples, rate = array.array("h", f.readframes(f.getnframes())), f.getframerate()
        command = raw_player(rate)
        if not command:
            return
        data = array.array("h", (int(s * VOLUMES[volume]) for s in samples)).tobytes()
        try:
            self.process = subprocess.Popen(command, stdin=subprocess.PIPE,
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return
        self.playing = name, volume
        threading.Thread(target=self.feed, args=(self.process, data), daemon=True).start()

    @staticmethod
    def feed(process, data):
        try:
            while process.poll() is None:
                process.stdin.write(data)
        except (OSError, ValueError):
            pass  # o tocador foi encerrado
        finally:
            try:
                process.stdin.close()
            except OSError:
                pass
            process.wait()

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
        self.process = self.playing = None
