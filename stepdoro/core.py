"""Dados e temporizador, sem dependência da interface."""
import json
import os
import shutil
import time
from datetime import date, timedelta
from pathlib import Path

SANDBOX = Path("/.flatpak-info").exists()  # no Flatpak não dá para ver nem agendar outros programas
AWAY = 3  # dias sem foco para o app oferecer uma volta mais leve
DEFAULTS = {
    "theme": "light", "palette": "tomate", "text": "normal", "clock": "ring",
    "minutes": 25, "presets": [5, 10, 15, 25, 30, 40, 50, 60], "break": 5, "auto_break": False,
    "halfway": False, "plan_text": "", "sound": True, "focus_sound": "conquista",
    "break_sound": "voltar", "confetti": True, "days": True,
    "ambient": "none", "ambient_volume": "medium",
    "block": False, "blocked": [], "browser": False,
    "version": 3,
    "game": True,
    "remind": False, "remind_times": ["19:00"] * 7,  # de segunda a domingo; "" é sem lembrete
    "goals": [180] * 5 + [300] * 2,  # minutos de segunda a domingo; 0 é folga
}
GOAL_MAX = 16 * 60
TIMES = tuple(f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 30))
SOUNDS = ("conquista", "fase", "brilho", "marimba", "sino", "voltar")
CHOICES = {
    "ambient": ("none", "rain", "brown"),
    "ambient_volume": ("low", "medium", "high"),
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
                  goals=list(DEFAULTS["goals"]), remind_times=list(DEFAULTS["remind_times"]))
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
        elif key == "remind_times":
            ok = (isinstance(value, list) and len(value) == 7
                  and all(v == "" or v in TIMES for v in value))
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


def clean_backup(text):
    """Lê o texto de um backup. Dá ValueError se não for um backup do Stepdoro."""
    def seconds(value):
        return type(value) is int and value >= 0
    raw = json.loads(text)
    if not isinstance(raw, dict) or not {"log", "later", "settings"} <= raw.keys():
        raise ValueError("não é um backup do Stepdoro")
    log, later, stats = raw["log"], raw["later"], raw.get("stats", {})
    hours = raw.get("hours", {})
    if not (isinstance(log, dict) and all(map(seconds, log.values()))
            and isinstance(later, list) and all(isinstance(t, str) for t in later)
            and all(isinstance(days, dict)
                    and all(isinstance(d, dict) and all(map(seconds, d.values()))
                            for d in days.values()) for days in (stats, hours))
            and all(h in map(str, range(24)) for d in hours.values() for h in d)
            and isinstance(raw["settings"], dict)):
        raise ValueError("backup com dados inválidos")
    for day in (*log, *stats, *hours):
        if date.fromisoformat(day).isoformat() != day:
            raise ValueError("backup com data inválida")
    return {"log": log, "later": later, "stats": stats, "hours": hours,
            "block": clean_block(raw.get("block")),
            "settings": clean_settings(raw["settings"])}


def default_path():
    base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    return Path(base) / "stepdoro" / "dados.json"


class Store:
    def __init__(self, path=None):
        self.path = Path(path or default_path())
        self.later, self.log = [], {}
        self.stats = {}  # por dia: blocos, descanso, pausas e meta (ver add_stats)
        self.hours = {}  # segundos de foco em cada hora do dia: {"2026-12-25": {"14": 1500}}
        self.block = {}  # bloco em andamento: segundos de [foco, pausa] em cada dia
        self.settings = clean_settings(None)
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text("utf-8"))
                self.later = data["later"]
                self.log = data["log"]
                self.stats = data.get("stats", {})
                self.hours = data.get("hours", {})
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
        tmp.write_text(self.dump(), "utf-8")
        tmp.replace(self.path)

    def dump(self):
        """Tudo o que o app guarda, em JSON: é o arquivo de dados e também o backup."""
        hours = {day: {h: round(n) for h, n in found.items()} for day, found in self.hours.items()}
        return json.dumps(
            {"later": self.later, "log": self.log, "stats": self.stats, "hours": hours,
             "settings": self.settings, "block": self.block}, ensure_ascii=False, indent=2)

    def restore(self, data):
        """Troca tudo pelo que veio de clean_backup. Devolve a cópia do que havia antes."""
        self.save()
        copy = self.path.with_name(f"antes-de-restaurar-{time.strftime('%Y-%m-%d-%H%M%S')}.json")
        shutil.copy2(self.path, copy)
        for key, value in data.items():
            setattr(self, key, value)
        self.save()
        self.recover()
        return copy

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

    def log_block(self, seconds, complete, paused=0, count=True):
        """Fim de um bloco. O foco é líquido: não inclui o tempo pausado.

        Se passou da meia-noite, cada dia fica com a sua parte, e o bloco conta no dia com
        mais foco. count=False soma o foco sem contar um pomodoro (os 10 minutos a mais).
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
                               full=count and complete and day == main,
                               partial=count and not complete and day == main)
                # a meta pode mudar depois
                self.stats[day]["goal"] = self.goal(date.fromisoformat(day))
        self.save()

    def track(self, seconds, paused=0):
        """Põe no dia de hoje o que o bloco em andamento somou desde a última chamada."""
        focus, stopped = (sum(part[i] for part in self.block.values()) for i in (0, 1))
        today = self.block.setdefault(date.today().isoformat(), [0, 0])
        added = max(0, seconds - focus)
        today[0] += added
        if added:
            hours = self.hours.setdefault(date.today().isoformat(), {})
            hour = str(time.localtime().tm_hour)
            hours[hour] = hours.get(hour, 0) + added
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
        stats = self.stats.get(day.isoformat(), {})
        if "light" in stats:  # meta menor escolhida só para esse dia
            return stats["light"]
        saved = stats.get("goal")
        if saved is not None and day < date.today():
            return saved
        return self.settings["goals"][day.weekday()]

    def away(self):
        """Voltou hoje depois de alguns dias sem foco?"""
        used = [d for d, n in self.log.items() if n > 0]
        return bool(used) and max(used) <= (date.today() - timedelta(days=AWAY)).isoformat()

    def light_goal(self):
        """Meta menor para o dia da volta, ou None se ela já é pequena ou já foi reduzida."""
        goal = self.goal_today()
        small = max(15, min(60, goal // 15 * 5))
        reduced = "light" in self.stats.get(date.today().isoformat(), {})
        return small if small < goal and not reduced else None

    def set_light(self, minutes):
        """Muda a meta só de hoje; None volta à normal."""
        day = date.today().isoformat()
        if minutes is None:
            self.stats.get(day, {}).pop("light", None)
            if not self.stats.get(day, True):
                del self.stats[day]
        else:
            self.stats.setdefault(day, {})["light"] = minutes
        self.save()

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
