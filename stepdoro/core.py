"""Dados e temporizador, sem dependência da interface."""
import json
import os
import shutil
import time
from datetime import date
from pathlib import Path

DEFAULTS = {
    "theme": "light", "palette": "tomate", "text": "normal", "clock": "ring",
    "minutes": 25, "presets": [5, 10, 15, 25, 30, 40, 50, 60], "break": 5, "auto_break": False,
    "halfway": False, "plan_text": "", "sound": True, "focus_sound": "conquista",
    "break_sound": "voltar", "confetti": True, "days": True,
    "block": False, "blocked": [], "browser": False,
    "version": 3,
    "game": True,
    "goals": [180] * 5 + [300] * 2,  # minutos de segunda a domingo; 0 é folga
}
GOAL_MAX = 16 * 60
SOUNDS = ("conquista", "fase", "brilho", "marimba", "sino", "voltar")
CHOICES = {
    "focus_sound": SOUNDS,
    "break_sound": SOUNDS,
    "theme": ("light", "black"),
    "palette": ("tomate", "poente", "amarelo", "limao", "floresta", "ciano", "oceano", "violeta",
                "rosa", "grafite"),
    "text": ("normal", "large", "larger"),
    "clock": ("ring", "ring_only", "bar", "digits"),
}


def parse_presets(text):
    """'5, 10 25' -> [5, 10, 25]; None se houver algo inválido."""
    parts = text.replace(",", " ").replace(";", " ").split()
    if not parts or not all(p.isascii() and p.isdigit() for p in parts):
        return None
    values = sorted({int(p) for p in parts})
    return values if len(values) <= 8 and 1 <= values[0] and values[-1] <= 180 else None


def clean_settings(raw):
    """Aplica os padrões a tudo que faltar ou for inválido."""
    result = dict(DEFAULTS, presets=list(DEFAULTS["presets"]), blocked=[],
                  goals=list(DEFAULTS["goals"]))
    if not isinstance(raw, dict):
        return result
    if "version" not in raw:  # até a versão 1 o padrão era 10 min e quatro atalhos
        raw = {k: v for k, v in raw.items()
               if (k, v) not in (("minutes", 10), ("presets", [5, 10, 15, 25]))}
    version = raw.get("version", 1)
    if type(version) is not int or version < 3:
        # violeta era o padrão; as outras cores foram escolhidas pela pessoa e ficam
        raw = {k: v for k, v in raw.items()
               if k != "version" and (k, v) != ("palette", "violeta")}
    if raw.get("theme") == "dark":  # os temas agora são só branco e preto
        raw = dict(raw, theme="black")
    for key, default in DEFAULTS.items():
        value = raw.get(key)
        if key in CHOICES:
            ok = value in CHOICES[key]
        elif key == "presets":
            value = parse_presets(" ".join(map(str, value))) if isinstance(value, list) else None
            ok = value is not None
        elif key == "blocked":
            ok = isinstance(value, list) and all(isinstance(v, str) for v in value)
        elif key == "goals":
            if value is None and "goal_week" in raw:  # antes era uma meta só de segunda a sexta
                value = [raw["goal_week"]] * 5 + [raw.get("goal_sat"), raw.get("goal_sun")]
            ok = (isinstance(value, list) and len(value) == 7
                  and all(type(v) is int and 0 <= v <= GOAL_MAX for v in value))
        elif isinstance(default, str):
            ok = isinstance(value, str)
        elif isinstance(default, bool):
            ok = isinstance(value, bool)
        else:
            ok = type(value) is int and 1 <= value <= (60 if key == "break" else 180)
        if ok:
            result[key] = value
    return result


def clean_block(raw):
    """Bloco salvo pela metade; vazio se houver algo inválido."""
    try:
        return {date.fromisoformat(day).isoformat(): [max(0, float(focus)), max(0, float(paused))]
                for day, (focus, paused) in sorted(raw.items())}
    except (AttributeError, TypeError, ValueError):
        return {}


def default_path():
    base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    return Path(base) / "stepdoro" / "dados.json"


class Store:
    def __init__(self, path=None):
        self.path = Path(path or default_path())
        self.later, self.log = [], {}
        self.stats = {}  # por dia: blocos, descanso, pausas e meta (ver add_stats)
        self.block = {}  # bloco em andamento: segundos de [foco, pausa] em cada dia
        self.settings = clean_settings(None)
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text("utf-8"))
                self.later = data["later"]
                self.log = data["log"]
                self.stats = data.get("stats", {})
                self.settings = clean_settings(data.get("settings"))
                self.block = clean_block(data.get("block"))
                if "tasks" in data:  # versão com tarefas: guarda uma cópia antes de mudar
                    copy = self.path.with_name("dados-com-tarefas.json")
                    if not copy.exists():
                        shutil.copy2(self.path, copy)
            except (ValueError, KeyError, TypeError):
                # Nunca sobrescreve um arquivo ilegível: guarda uma cópia.
                self.path.replace(self.path.with_suffix(f".{int(time.time())}.bak"))

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(
            {"later": self.later, "log": self.log, "stats": self.stats, "settings": self.settings,
             "block": self.block},
            ensure_ascii=False, indent=2), "utf-8")
        tmp.replace(self.path)

    def add_later(self, text):
        text = text.strip()
        if text:
            self.later.append(text)
            self.save()
        return text

    def set(self, key, value):
        self.settings[key] = value
        self.save()

    def drop_later(self, index):
        self.later.pop(index)
        self.save()

    def add_stats(self, day=None, **values):
        """Soma no dia (hoje, se não vier outro): full e partial em blocos; focus, paused e rest em segundos."""
        day = self.stats.setdefault(day or date.today().isoformat(), {})
        for key, value in values.items():
            day[key] = day.get(key, 0) + int(value)

    def log_block(self, seconds, complete, paused=0):
        """Fim de um bloco. O foco é líquido: não inclui o tempo pausado.

        Se passou da meia-noite, cada dia fica com a sua parte, e o bloco conta no dia com
        mais foco.
        """
        self.track(seconds, paused)
        block, self.block, rest = self.block, {}, int(seconds)
        parts = {}
        for i, (day, (focus, _paused)) in enumerate(block.items(), 1):
            # o último dia fica com o resto, para o arredondamento não perder segundos
            parts[day] = rest if i == len(block) else min(rest, int(focus + 0.001))
            rest -= parts[day]
        main = max(parts, key=parts.get)
        for day, focus in parts.items():
            if focus > 0:
                self.log[day] = self.log.get(day, 0) + focus
                self.add_stats(day, focus=focus, paused=block[day][1],
                               full=complete and day == main,
                               partial=not complete and day == main)
                # a meta pode mudar depois
                self.stats[day]["goal"] = self.goal(date.fromisoformat(day))
        self.save()

    def track(self, seconds, paused=0):
        """Põe no dia de hoje o que o bloco em andamento somou desde a última chamada."""
        focus, stopped = (sum(part[i] for part in self.block.values()) for i in (0, 1))
        today = self.block.setdefault(date.today().isoformat(), [0, 0])
        today[0] += max(0, seconds - focus)
        today[1] += max(0, paused - stopped)

    def recover(self):
        """Registra o bloco que ficou aberto se o app parou sem aviso. Devolve os segundos."""
        seconds, paused = (sum(part[i] for part in self.block.values()) for i in (0, 1))
        if self.block:
            self.log_block(seconds, False, paused)
        return int(seconds)

    def log_rest(self, seconds):
        if int(seconds) > 0:
            self.add_stats(rest=seconds)
        self.save()

    def minutes_today(self):
        return self.log.get(date.today().isoformat(), 0) // 60

    def goal(self, day):
        """Meta do dia em minutos; 0 é folga. Dias passados guardam a meta que valia."""
        saved = self.stats.get(day.isoformat(), {}).get("goal")
        if saved is not None and day < date.today():
            return saved
        return self.settings["goals"][day.weekday()]

    def goal_today(self):
        return self.goal(date.today())


class Timer:
    def __init__(self, seconds, clock=time.monotonic):
        self.total, self.clock = seconds, clock
        self._elapsed, self._since = 0.0, clock()
        self._paused, self._stopped = 0.0, None  # tempo parado e início da pausa atual

    @property
    def paused(self):
        return self._since is None

    @property
    def elapsed(self):
        run = 0 if self.paused else self.clock() - self._since
        return min(self.total, self._elapsed + run)

    @property
    def paused_seconds(self):
        return self._paused + (self.clock() - self._stopped if self.paused else 0)

    @property
    def remaining(self):
        return self.total - self.elapsed

    def toggle(self):
        if self.paused:
            self._paused, self._stopped = self.paused_seconds, None
            self._since = self.clock()
        else:
            self._elapsed, self._since = self.elapsed, None
            self._stopped = self.clock()
