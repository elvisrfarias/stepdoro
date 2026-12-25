"""Contas do resumo por período, sem dependência da interface."""
from calendar import monthrange
from datetime import date, timedelta

MAX_BARS = 62
FIELDS = ("focus", "rest", "full", "partial", "paused")
DAY = timedelta(days=1)


def month_end(day):
    return day.replace(day=monthrange(day.year, day.month)[1])


def months_back(day, months):
    """Primeiro dia do mês, tantos meses antes."""
    index = day.year * 12 + day.month - 1 - months
    return date(index // 12, index % 12 + 1, 1)


def whole(day, unit):
    """Dia, semana (domingo a sábado) ou mês inteiro que contém o dia."""
    if unit == "week":
        start = day - timedelta(days=(day.weekday() + 1) % 7)
        return start, start + 6 * DAY
    if unit == "month":
        return day.replace(day=1), month_end(day)
    return day, day


def buckets(start, end, unit):
    """Divide o período; a primeira e a última parte podem ficar incompletas."""
    parts = []
    while start <= end:
        last = min(end, whole(start, unit)[1])
        parts.append((start, last))
        start = last + DAY
    return parts


def units(start, end):
    """Divisões que cabem no gráfico."""
    days = (end - start).days + 1
    return [u for u, size in (("day", 1), ("week", 7), ("month", 28))
            if days / size <= MAX_BARS or u == "month"]


def first_record(store):
    days = [d for log in (store.log, store.stats) for d in log]
    return date.fromisoformat(min(days)) if days else None


def total(store, start, end):
    """Soma do período. unknown: foco de antes de o app contar pomodoros e descanso."""
    a, b = start.isoformat(), end.isoformat()
    result = dict.fromkeys(FIELDS, 0)
    for day, stats in store.stats.items():
        if a <= day <= b:
            for key in FIELDS:
                result[key] += stats.get(key, 0)
    logged = {d: n for d, n in store.log.items() if a <= d <= b and n > 0}
    result["unknown"] = max(0, sum(logged.values()) - result["focus"])
    result["focus"] = sum(logged.values())
    result["active"] = len(logged)
    result["days"] = (end - start).days + 1
    return result


def by_hour(store, start, end):
    """(segundos de foco em cada hora do dia, quantos dias têm esse registro)."""
    a, b = start.isoformat(), end.isoformat()
    result, days = [0] * 24, 0
    for day, hours in store.hours.items():
        if a <= day <= b:
            days += 1
            for hour, seconds in hours.items():
                result[int(hour)] += seconds
    return result, days


def extremes(parts, unit, first, today):
    """Posições da parte com mais foco e da com menos foco (ou None).

    A de menos foco só sai entre partes inteiras: nem a semana em andamento
    nem o tempo antes do primeiro uso contam como dia ruim.
    """
    best = max(range(len(parts)), key=lambda i: parts[i][2]["focus"], default=None)
    if best is None or not parts[best][2]["focus"] or first is None:
        return None, None
    fair = [i for i, (a, b, _t) in enumerate(parts)
            if (a, b) == whole(a, unit) and a >= first and b < today]
    worst = min(fair, key=lambda i: parts[i][2]["focus"], default=None)
    if worst is None or parts[worst][2]["focus"] >= parts[best][2]["focus"]:
        return (best, None) if sum(p[2]["focus"] > 0 for p in parts) > 1 else (None, None)
    return best, worst


def previous(start, end):
    """Período anterior comparável: mesmos dias do mês passado, ou o mesmo tamanho."""
    if start.day == 1 and (start.year, start.month) == (end.year, end.month):
        before = months_back(start, 1)
        last = month_end(before)
        return before, last if end == month_end(end) else min(last, before + (end - start))
    size = (end - start).days + 1
    if size <= 7 and start == whole(start, "week")[0]:
        size = 7
    return start - size * DAY, end - size * DAY
