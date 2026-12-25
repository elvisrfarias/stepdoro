"""Quadro "Seus dias": um quadradinho por dia, mais forte quanto mais foco."""
from datetime import date, timedelta

from gi.repository import Graphene, Gsk, Gtk, Pango

MONTHS = ("jan", "fev", "mar", "abr", "mai", "jun",
          "jul", "ago", "set", "out", "nov", "dez")
WEEKDAYS = ("Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo")
CELL, GAP, LEFT, TOP, WEEKS = 17, 4, 34, 20, 27
STEP = CELL + GAP
SHADES = (0.10, 0.27, 0.46, 0.68, 1.0)


def level(seconds, goal=0):
    """0 a 4; 4 é meta batida. Sem meta (folga), conta por minutos."""
    if seconds <= 0:
        return 0
    minutes = seconds / 60
    steps = (goal / 3, goal * 2 / 3, goal) if goal else (15, 45, 90)
    return 1 + sum(minutes >= step for step in steps)


def first_day(today, weeks):
    """Domingo da semana mais antiga mostrada."""
    return today - timedelta(days=(today.weekday() + 1) % 7 + 7 * (weeks - 1))


def duration(seconds):
    minutes = int(seconds // 60)
    if minutes >= 60:
        return f"{minutes // 60} h" + (f" {minutes % 60:02d} min" if minutes % 60 else "")
    return f"{minutes} min" if minutes or seconds <= 0 else "menos de 1 min"


def describe(day, seconds, goal, stats):
    """Texto ao passar o mouse, uma informação por linha."""
    lines = [f"{WEEKDAYS[day.weekday()]}, {day.day} de {MONTHS[day.month - 1]}"]
    if not (seconds > 0 or stats):
        return f"{lines[0]}\nSem registro"
    lines.append(f"Foco líquido: {duration(seconds)}")
    if goal:
        lines.append(f"Meta: {duration(goal * 60)}" + (" (batida)" if seconds >= goal * 60 else ""))
    if stats:
        full, partial = stats.get("full", 0), stats.get("partial", 0)
        blocks = f"Pomodoros completos: {full}"
        if partial:
            blocks += f" (+ {partial} {'interrompido' if partial == 1 else 'interrompidos'})"
        lines += [blocks, f"Descanso: {duration(stats.get('rest', 0))}"]
        if stats.get("paused", 0) > 0:
            lines.append(f"Foco pausado: {duration(stats['paused'])}")
    missing = seconds - stats.get("focus", 0)
    if missing > 0:  # foco de antes de o app contar blocos e descanso
        lines.append("Pomodoros e descanso não eram registrados" if not stats else
                     f"{duration(missing)} de foco sem registro de pomodoros e descanso")
    return "\n".join(lines)


class DaysGrid(Gtk.Widget):
    def __init__(self, store, tone):
        super().__init__(hexpand=True, width_request=LEFT + 8 * STEP,
                         height_request=TOP + 7 * STEP + 24, has_tooltip=True)
        self.store, self.tone = store, tone  # tone: elemento que já tem a cor de destaque
        self.connect("query-tooltip", self.on_tooltip)

    def weeks(self):
        return max(1, min(WEEKS, (self.get_width() - LEFT + GAP) // STEP))

    def data(self, day):
        return self.store.log.get(day.isoformat(), 0), self.store.goal(day)

    def write(self, snapshot, text, x, y, color):
        layout = self.create_pango_layout(text)
        font = self.get_pango_context().get_font_description().copy()
        font.set_size(int(8.5 * Pango.SCALE))
        layout.set_font_description(font)
        snapshot.save()
        snapshot.translate(Graphene.Point().init(x, y))
        snapshot.append_layout(layout, color)
        snapshot.restore()
        return layout.get_pixel_size()[0]

    def cell(self, snapshot, x, y, shade):
        color = (self.tone if shade else self).get_color().copy()
        color.alpha = SHADES[shade]
        bounds = Graphene.Rect().init(x, y, CELL, CELL)
        clip = Gsk.RoundedRect()
        clip.init_from_rect(bounds, 4)
        snapshot.push_rounded_clip(clip)
        snapshot.append_color(color, bounds)
        snapshot.pop()

    def do_snapshot(self, snapshot):
        today, weeks = date.today(), self.weeks()
        start = first_day(today, weeks)
        soft = self.get_color().copy()
        soft.alpha = 0.7
        for row, name in ((1, "seg"), (3, "qua"), (5, "sex")):
            self.write(snapshot, name, 0, TOP + row * STEP + 1, soft)
        month, free = None, 0
        for week in range(weeks):
            sunday, x = start + timedelta(days=7 * week), LEFT + week * STEP
            if sunday.month != month:
                month = sunday.month
                # não escreve por cima do mês anterior nem corta o último
                if x >= free and x + 26 <= self.get_width():
                    free = x + self.write(snapshot, MONTHS[month - 1], x, 0, soft) + 6
            for row in range(7):
                day = sunday + timedelta(days=row)
                if day <= today:
                    self.cell(snapshot, x, TOP + row * STEP, level(*self.data(day)))
        y = TOP + 7 * STEP + 5
        x = LEFT + self.write(snapshot, "Menos", LEFT, y + 1, soft) + 6
        for shade in range(5):
            self.cell(snapshot, x, y, shade)
            x += STEP
        self.write(snapshot, "Mais", x + 2, y + 1, soft)

    def on_tooltip(self, _widget, x, y, _keyboard, tooltip):
        week, row = int((x - LEFT) // STEP), int((y - TOP) // STEP)
        if not (0 <= week < self.weeks() and 0 <= row < 7):
            return False
        day = first_day(date.today(), self.weeks()) + timedelta(days=7 * week + row)
        if day > date.today():
            return False
        stats = self.store.stats.get(day.isoformat(), {})
        tooltip.set_text(describe(day, *self.data(day), stats))
        return True


def week_card(store, change_goal):
    """A semana, de domingo a sábado: uma barra por dia, cheia quando bate a meta."""
    today = date.today()
    row = Gtk.Box(spacing=8, homogeneous=True)
    total = wanted = 0
    for i in range(7):
        day = first_day(today, 1) + timedelta(days=i)
        seconds, goal = store.log.get(day.isoformat(), 0), store.goal(day)
        total, wanted = total + seconds, wanted + goal * 60
        hit = seconds > 0 and seconds >= goal * 60
        name = Gtk.Label(label=WEEKDAYS[day.weekday()][:3].lower(),
                         css_classes=["caption", "heading" if day == today else "dim-label"])
        bar = Gtk.ProgressBar(orientation=Gtk.Orientation.VERTICAL, inverted=True, vexpand=True,
                              halign=Gtk.Align.CENTER, css_classes=["week"],
                              fraction=1 if hit else seconds / (goal * 60) if goal else 0)
        foot = (Gtk.Image(icon_name="object-select-symbolic", css_classes=["clock"]) if hit else
                Gtk.Label(label=hours(goal * 60) if goal else "folga",
                          css_classes=["caption", "dim-label"]))
        column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, height_request=96,
                         tooltip_text=f"{WEEKDAYS[day.weekday()]}: {duration(seconds)}"
                         + (f" de {duration(goal * 60)}" if goal else " (folga)"))
        for child in (name, bar, foot):
            column.append(child)
        row.append(column)
    head = Gtk.Box(spacing=8)
    head.append(Gtk.Label(label="Esta semana", css_classes=["heading"], xalign=0, hexpand=True))
    head.append(Gtk.Label(css_classes=["dim-label", "caption"], label=duration(total) + (
        f" de {duration(wanted)}" if wanted else "")))
    change = Gtk.Button(label="Mudar metas", css_classes=["mini"], valign=Gtk.Align.CENTER)
    change.connect("clicked", lambda *_: change_goal())
    head.append(change)
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, css_classes=["card", "days"],
                   width_request=390)
    card.append(head)
    card.append(row)
    return card


def hours(seconds):
    """'3 h' ou '2,5 h', para caber embaixo da barra."""
    return f"{seconds / 3600:.3g} h".replace(".", ",")


def days_card(store, open_period):
    since = first_day(date.today(), WEEKS).isoformat()
    active = {d for d, n in store.log.items() if n > 0 and d >= since}
    icon = Gtk.Image(icon_name="x-office-calendar-symbolic", css_classes=["clock"])
    title = Gtk.Label(label="Seus dias", css_classes=["heading"], xalign=0, hexpand=True)
    n = len(active)
    total = Gtk.Label(css_classes=["dim-label", "caption"], label=(
        "Seu primeiro bloco acende um quadradinho" if not n else
        "1 dia nos últimos 6 meses" if n == 1 else f"{n} dias nos últimos 6 meses"))
    head = Gtk.Box(spacing=8)
    for child in (icon, title, total):
        head.append(child)
    more = Gtk.Button(label="Ver por período", css_classes=["mini"], valign=Gtk.Align.CENTER,
                      tooltip_text="Foco e descanso por dia, semana ou mês (Ctrl+R)")
    more.connect("clicked", lambda *_: open_period())
    head.append(more)
    grid = DaysGrid(store, icon)
    grid.update_property([Gtk.AccessibleProperty.LABEL], [f"Seus dias. {total.get_label()}"])
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, css_classes=["card", "days"])
    card.append(head)
    card.append(grid)
    return card
