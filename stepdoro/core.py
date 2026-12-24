"""Dados e temporizador, sem dependência da interface."""
import json
import os
import time
import uuid
from datetime import date
from pathlib import Path

PRIORITIES = ("A", "B", "C")
DEFAULTS = {
    "theme": "system", "palette": "tomate", "text": "normal", "clock": "ring",
    "minutes": 25, "presets": [5, 10, 15, 25, 30, 40, 50, 60], "break": 5, "auto_break": False,
    "halfway": False, "plan": True, "sound": True, "focus_sound": "conquista", "break_sound": "voltar", "confetti": True, "days": True,
    "block": False, "blocked": [], "browser": False,
    "ai": False, "version": 3,
}
SOUNDS = ("conquista", "fase", "brilho", "marimba", "sino", "voltar")
CHOICES = {
    "focus_sound": SOUNDS,
    "break_sound": SOUNDS,
    "theme": ("system", "light", "dark", "black"),
    "palette": ("tomate", "violeta", "oceano", "floresta", "poente", "grafite"),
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
    result = dict(DEFAULTS, presets=list(DEFAULTS["presets"]), blocked=[])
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
    for key, default in DEFAULTS.items():
        value = raw.get(key)
        if key in CHOICES:
            ok = value in CHOICES[key]
        elif key == "presets":
            value = parse_presets(" ".join(map(str, value))) if isinstance(value, list) else None
            ok = value is not None
        elif key == "blocked":
            ok = isinstance(value, list) and all(isinstance(v, str) for v in value)
        elif isinstance(default, bool):
            ok = isinstance(value, bool)
        else:
            ok = type(value) is int and 1 <= value <= (60 if key == "break" else 180)
        if ok:
            result[key] = value
    return result


def default_path():
    base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    return Path(base) / "stepdoro" / "dados.json"


class Store:
    def __init__(self, path=None):
        self.path = Path(path or default_path())
        self.tasks, self.later, self.log = [], [], {}
        self.done = {}  # itens concluídos por dia
        self.settings = clean_settings(None)
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text("utf-8"))
                self.tasks = data["tasks"]
                self.later = data["later"]
                self.log = data["log"]
                self.done = data.get("done", {})
                self.settings = clean_settings(data.get("settings"))
            except (ValueError, KeyError, TypeError):
                # Nunca sobrescreve um arquivo ilegível: guarda uma cópia.
                self.path.replace(self.path.with_suffix(f".{int(time.time())}.bak"))

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(
            {"tasks": self.tasks, "later": self.later, "log": self.log, "done": self.done,
             "settings": self.settings},
            ensure_ascii=False, indent=2), "utf-8")
        tmp.replace(self.path)

    def add_task(self, title, priority="B"):
        title = title.strip()
        if not title:
            return None
        task = {"id": uuid.uuid4().hex, "title": title, "priority": priority,
                "done": False, "plan": "", "steps": []}
        self.tasks.append(task)
        self.save()
        return task

    def get(self, task_id):
        return next((t for t in self.tasks if t["id"] == task_id), None)

    def rename(self, item, title):
        title = " ".join(title.split())
        if title and title != item["title"]:
            item["title"] = title
            self.save()

    def remove_task(self, task):
        self.tasks.remove(task)
        self.save()

    def add_step(self, task, title, first=False):
        title = title.strip()
        if not title:
            return None
        step = {"title": title, "done": False}
        task["steps"].insert(0 if first else len(task["steps"]), step)
        self.save()
        return step

    def next_step(self, task):
        return next((s for s in task["steps"] if not s["done"]), None)

    def ordered(self):
        return sorted(self.tasks, key=lambda t: (t["done"], t["priority"]))

    def add_later(self, text):
        text = text.strip()
        if text:
            self.later.append(text)
            self.save()
        return text

    def set(self, key, value):
        self.settings[key] = value
        self.save()

    def later_to_task(self, index):
        return self.add_task(self.later.pop(index))

    def drop_later(self, index):
        self.later.pop(index)
        self.save()

    def log_seconds(self, seconds):
        day = date.today().isoformat()
        self.log[day] = self.log.get(day, 0) + int(seconds)
        self.save()

    def mark(self, item, done):
        """Marca ou desmarca um passo ou tarefa e conta no dia de hoje."""
        if item["done"] != done:
            item["done"] = done
            day = date.today().isoformat()
            self.done[day] = max(0, self.done.get(day, 0) + (1 if done else -1))
        self.save()

    def minutes_today(self):
        return self.log.get(date.today().isoformat(), 0) // 60


class Timer:
    def __init__(self, seconds, clock=time.monotonic):
        self.total, self.clock = seconds, clock
        self._elapsed, self._since = 0.0, clock()

    @property
    def paused(self):
        return self._since is None

    @property
    def elapsed(self):
        run = 0 if self.paused else self.clock() - self._since
        return min(self.total, self._elapsed + run)

    @property
    def remaining(self):
        return self.total - self.elapsed

    def toggle(self):
        if self.paused:
            self._since = self.clock()
        else:
            self._elapsed, self._since = self.elapsed, None
