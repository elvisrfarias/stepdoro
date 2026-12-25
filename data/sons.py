"""Gera os sons do Stepdoro. Para mudar, edite as notas e rode: python3 data/sons.py"""
import array
import math
import random
import wave
from pathlib import Path

RATE, NOISE_RATE = 44100, 22050
OUT = Path(__file__).resolve().parent.parent / "stepdoro"
# (início em s, frequência em Hz, duração em s, força)
SOUNDS = {
    # brilho: arpejo que sobe e termina em um acorde aberto
    "brilho": [(0.00, 523.25, 0.5, .7), (0.13, 659.26, 0.5, .75), (0.26, 783.99, 0.6, .8),
               (0.42, 1046.50, 1.9, 1), (0.42, 783.99, 1.7, .5), (0.42, 659.26, 1.7, .45),
               (0.62, 1567.98, 1.5, .25)],
    # marimba: notas curtas e macias, em um balanço leve
    "marimba": [(0.00, 392.00, .45, 1), (0.18, 493.88, .45, .8), (0.36, 587.33, .45, .9),
                (0.63, 493.88, .45, .7), (0.81, 783.99, .8, 1)],
    # voltar: chamado calmo de duas notas, repetido, como quem diz "vamos?"
    "voltar": [(0.00, 392.00, 0.7, .8), (0.22, 587.33, 1.0, .9),
               (0.95, 392.00, 0.7, .8), (1.17, 587.33, 1.6, 1)],
}
# conquista: fanfarra curta de videogame antigo (8 bits), com melodia própria
CONQUISTA = {
    "pulse": [(0.00, 440.00, .09), (0.10, 587.33, .09), (0.20, 739.99, .09), (0.30, 880.00, .18),
              (0.50, 987.77, .09), (0.60, 783.99, .09), (0.70, 987.77, .09), (0.80, 1108.73, .18),
              (1.00, 1174.66, .75)],
    "harmony": [(0.30, 587.33, .18), (0.50, 783.99, .28), (0.80, 880.00, .18),
                # acorde final em notas bem rápidas, truque dos consoles antigos
                *((1.00 + i * .05, (587.33, 739.99, 880.00)[i % 3], .05) for i in range(15))],
    "bass": [(0.00, 146.83, .28), (0.30, 146.83, .18), (0.50, 196.00, .28), (0.80, 220.00, .18),
             (1.00, 146.83, .75)],
}
# fase: três avisos e a largada, como em "preparar... vai!"
FASE = {
    "pulse": [(0.00, 392.00, .12), (0.35, 392.00, .12), (0.70, 392.00, .12), (1.05, 783.99, .55)],
    "harmony": [(1.05, 587.33, .55)],
    "bass": [(0.00, 98.00, .12), (0.35, 98.00, .12), (0.70, 98.00, .12), (1.05, 196.00, .55)],
}
PARTIALS = ((1, 1, 1), (2, .28, 1.8), (3, .1, 2.6), (4, .05, 3.5))  # múltiplo, força, queda


def render(notes, peak=0.35):
    total = max(start + length for start, _f, length, _g in notes)
    out = [0.0] * int(total * RATE)
    for start, freq, length, gain in notes:
        first = int(start * RATE)
        for i in range(min(int(length * RATE), len(out) - first)):
            t = i / RATE
            shape = min(1, t / 0.008) * min(1, (length - t) / 0.08)  # sem estalos
            out[first + i] += gain * shape * sum(
                a * math.exp(-4.5 * d * t / length) * math.sin(math.tau * freq * m * t)
                for m, a, d in PARTIALS)
    return pack(out, peak)


def tone(kind, phase):
    """Uma onda simples: pulso (melodia) ou triângulo (baixo)."""
    if kind == "bass":
        return 1.3 * (4 * abs(phase - 0.5) - 1)
    return {"pulse": 0.55, "harmony": 0.28}[kind] * (1 if phase < (.25 if kind == "pulse" else .5)
                                                     else -1)


def render_game(voices, peak=0.22):  # onda quadrada soa mais alta: pico menor
    over = 4  # calcula com mais amostras e tira a média, para não chiar
    total = max(start + length for notes in voices.values() for start, _f, length in notes)
    out = [0.0] * (int(total * RATE) + 1)
    for kind, notes in voices.items():
        for start, freq, length in notes:
            first, count = int(start * RATE), int(length * RATE)
            for i in range(count):
                t = i / RATE
                shape = (min(1, t / 0.002) * min(1, (length - t) / 0.01)
                         * (1 - 0.6 * t / max(length, .3)))
                out[first + i] += shape / over * sum(
                    tone(kind, (t + k / over / RATE) * freq % 1) for k in range(over))
    return pack(out, peak)


def noise(kind, seconds=20, blend=2):
    """Som de fundo que recomeça sem emenda: o fim se mistura com o começo."""
    rng, count, extra = random.Random(7), seconds * NOISE_RATE, blend * NOISE_RATE
    out, slow, fast, last = [], 0.0, 0.0, 0.0
    drops = []  # chuva: [força, frequência, idade] de cada pingo que ainda soa
    for _ in range(count + extra):
        white = rng.uniform(-1, 1)
        slow += 0.02 * (white - slow)  # grave: ruído marrom
        if kind == "brown":
            out.append(slow)
            continue
        fast += 0.45 * (white - fast)  # chiado sem o grave e sem o agudo mais áspero
        last += 0.05 * (fast - last)
        if rng.random() < 45 / NOISE_RATE:
            drops.append([rng.uniform(.05, .35), rng.uniform(900, 3200), 0])
        value = (fast - last) * 0.5 + slow
        for drop in drops:
            t = drop[2] / NOISE_RATE
            value += drop[0] * math.exp(-180 * t) * math.sin(math.tau * drop[1] * t)
            drop[2] += 1
        drops = [d for d in drops if d[2] < NOISE_RATE * .04]
        out.append(value)
    for i in range(extra):
        x = i / extra * math.pi / 2  # mantém o volume igual durante a mistura
        out[i] = out[i] * math.sin(x) + out[count + i] * math.cos(x)
    return pack(out[:count], 0.5)


def pack(out, peak):
    scale = peak * 32767 / max(map(abs, out))
    return array.array("h", (int(v * scale) for v in out))


if __name__ == "__main__":
    sounds = {name: render(notes) for name, notes in SOUNDS.items()}
    sounds["conquista"] = render_game(CONQUISTA)
    sounds["fase"] = render_game(FASE)
    noises = {"rain": noise("rain"), "brown": noise("brown")}
    for name, samples in (sounds | noises).items():
        with wave.open(str(OUT / f"{name}.wav"), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(NOISE_RATE if name in noises else RATE)
            f.writeframes(samples.tobytes())
