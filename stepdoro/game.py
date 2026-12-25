"""Pontos, sequência e conquistas, sem dependência da interface.

Tudo é calculado do histórico de foco: nada a mais fica salvo.
"""
import random
from datetime import date, timedelta

from .i18n import _

START_XP, GOAL_XP = 20, 50  # por começar o dia e por bater a meta; cada minuto de foco vale 1
START_MINUTES = 2  # foco mínimo para ganhar os pontos de começar o dia
SHIELD_EVERY, MAX_SHIELDS = 5, 2
MILESTONES = ((100, "Meta do dia batida! 🎉"), (75, "Reta final: 75% da meta! 🚀"),
              (50, "Metade da meta! 💪"), (25, "Um quarto da meta! 🌱"))
# título do fim de um bloco completo que não cruzou nenhum marco
PRAISE = ("Bloco concluído! ✅", "Mandou bem! 👏", "Mais um para a conta! 🙌",
          "Foco de respeito! 🎯", "Você conseguiu! ✨", "Um passo de cada vez! 👣")
# nome, o que fazer, medida em summary(), quanto precisa
ACHIEVEMENTS = (
    ("Primeiro passo", "Faça 25 minutos de foco", "minutes", 25),
    ("Meta batida", "Bata a meta de um dia", "goals", 1),
    ("Embalou", "Bata a meta 3 dias seguidos", "best", 3),
    ("Semana forte", "Bata a meta 7 dias seguidos", "best", 7),
    ("Mês de ferro", "Bata a meta 30 dias seguidos", "best", 30),
    ("Dez metas", "Bata a meta em 10 dias", "goals", 10),
    ("Cinquenta metas", "Bata a meta em 50 dias", "goals", 50),
    ("10 horas", "Some 10 horas de foco", "minutes", 600),
    ("50 horas", "Some 50 horas de foco", "minutes", 3000),
    ("100 horas", "Some 100 horas de foco", "minutes", 6000),
    ("300 horas", "Some 300 horas de foco", "minutes", 18000),
)


def level_floor(level):
    """Pontos para chegar ao nível: 0, 100, 300, 600, 1000…"""
    return 50 * level * (level - 1)


def summary(store, today=None):
    """Situação atual. Folga não quebra a sequência, e hoje só conta depois de batida.

    Cada 5 metas batidas dão um escudo, que cobre um dia sem meta.
    """
    today = today or date.today()
    log = {d: n for d, n in store.log.items() if n > 0 and d <= today.isoformat()}
    streak = best = goals = 0
    shields = 1  # o primeiro é de presente
    day = date.fromisoformat(min(log)) if log else today
    while day <= today:
        goal = store.goal(day)
        if goal and log.get(day.isoformat(), 0) // 60 >= goal:
            streak, goals = streak + 1, goals + 1
            best = max(best, streak)
            if goals % SHIELD_EVERY == 0:
                shields = min(MAX_SHIELDS, shields + 1)
        elif goal and day < today and streak:
            if shields:
                shields -= 1
            else:
                streak = 0
        day += timedelta(days=1)
    minutes = sum(n // 60 for n in log.values())
    started = sum(n >= START_MINUTES * 60 for n in log.values())
    xp = minutes + START_XP * started + GOAL_XP * goals
    level = 1
    while xp >= level_floor(level + 1):
        level += 1
    return {"xp": xp, "level": level, "streak": streak, "best": best, "goals": goals,
            "shields": shields, "minutes": minutes}


def unlocked(state):
    return [name for name, _how, key, need in ACHIEVEMENTS if state[key] >= need]


def milestone(before, after, goal):
    """Maior marco cruzado entre dois totais de minutos, ou None."""
    if not goal:
        return None
    return next((_(text) for percent, text in MILESTONES
                 if before * 100 < goal * percent <= after * 100), None)


def headline(reached, complete, last=None):
    """Título do fim do bloco: o marco, um elogio sorteado ou só o aviso, se parou antes.

    last é o título anterior, para o elogio não se repetir em seguida.
    """
    if complete:
        return reached or random.choice([p for p in map(_, PRAISE) if p != last])
    return reached or _("Bloco encerrado 👍")


def rewards(before, after):
    """O que o bloco rendeu, uma frase por item."""
    lines = []
    if after["level"] > before["level"]:
        lines.append(_("⭐ Você chegou ao nível {level}", level=after['level']))
    if after["streak"] > before["streak"]:
        n = after["streak"]
        lines.append(_("🔥 Sequência começada") if n == 1 else _("🔥 {n} metas seguidas", n=n))
    if after["shields"] > before["shields"]:
        lines.append(_("🛡️ Novo escudo: cobre um dia sem meta"))
    had = unlocked(before)
    lines += [_("🏆 Conquista: {name}", name=_(name)) for name in unlocked(after)
              if name not in had]
    return lines


def blocks_left(missing, minutes):
    """'Faltam 4 blocos de 25 min' para a meta."""
    n = -(-missing // minutes)
    if n == 1:
        return _("Falta 1 bloco de {minutes} min", minutes=minutes)
    return _("Faltam {n} blocos de {minutes} min", n=n, minutes=minutes)
