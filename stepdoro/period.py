"""Janela "Resumo por período": foco e descanso por dia, semana ou mês."""
from datetime import date

from gi.repository import Adw, GLib, Graphene, Gsk, Gtk, Pango

from . import report
from .days import blocks, duration, month, short, short_weekday, weekday
from .i18n import _, decimal

UNITS = {"day": ("Dia", "dia"), "week": ("Semana", "semana"), "month": ("Mês", "mês")}
PRESETS = ("Esta semana", "Semana passada", "Este mês", "Mês passado", "Últimos 3 meses",
           "Últimos 6 meses", "Este ano", "Personalizado")
CUSTOM = len(PRESETS) - 1
ENOUGH = 3  # dias para dizer qual é o melhor horário


def preset(index, today):
    """(início, fim, divisão) de cada opção de PRESETS."""
    week, month = report.whole(today, "week")[0], today.replace(day=1)
    return (
        (week, today, "day"),
        (week - 7 * report.DAY, week - report.DAY, "day"),
        (month, today, "week"),
        (report.months_back(today, 1), month - report.DAY, "week"),
        (report.months_back(today, 2), today, "week"),
        (report.months_back(today, 5), today, "month"),
        (today.replace(month=1, day=1), today, "month"),
    )[index]


def span(start, end):
    """'1 a 24 de dez', com o ano quando não é o atual."""
    year = "" if end.year == start.year == date.today().year else _(" de {year}", year=end.year)
    if start == end:
        return short(end) + year
    if (start.year, start.month) == (end.year, end.month):
        return _("{first} a {last} de {month}", first=start.day, last=end.day,
                 month=month(end)) + year
    first = _(" de {year}", year=start.year) if start.year != end.year else ""
    return _("{a} a {b}", a=short(start) + first, b=short(end) + year)


def name(start, end, unit):
    if unit == "day":
        return f"{weekday(start.weekday())}, {span(start, end)}"
    if unit == "month" and (start, end) == report.whole(start, unit):
        return _("{month} de {year}", month=month(start).capitalize(), year=start.year)
    return span(start, end)


def details(total, unit):
    lines = [_("Descanso: {time}", time=duration(total['rest'])), _("Pomodoros completos: {full}",
                                                       full=total['full'])]
    if unit != "day":
        lines.append(_("Dias com foco: {active} de {days}",
                       active=total['active'], days=total['days']))
    return lines


def rest_color(widget):
    """Cor do texto, mais fraca: contrasta com a de destaque em qualquer paleta."""
    color = widget.get_color().copy()
    color.alpha = 0.38
    return color


class Chart(Gtk.Widget):
    """Uma barra por parte do período: foco embaixo, descanso em cima."""
    LEFT, TOP, BOTTOM = 40, 8, 22

    def __init__(self, parts, unit, tone):
        super().__init__(hexpand=True, height_request=200, has_tooltip=True,
                         accessible_role=Gtk.AccessibleRole.IMG)
        self.parts, self.unit, self.tone = parts, unit, tone
        self.update_property([Gtk.AccessibleProperty.LABEL], [
            _("Gráfico de foco e descanso. Os mesmos valores estão na lista "
              "abaixo.")])
        self.connect("query-tooltip", self.on_tooltip)

    def slot(self):
        return (self.get_width() - self.LEFT) / len(self.parts)

    def text(self, text):
        layout = self.create_pango_layout(text)
        font = self.get_pango_context().get_font_description().copy()
        font.set_size(int(8.5 * Pango.SCALE))
        layout.set_font_description(font)
        return layout, *layout.get_pixel_size()

    def put(self, snapshot, layout, x, y):
        color = self.get_color().copy()
        color.alpha = 0.7
        snapshot.save()
        snapshot.translate(Graphene.Point().init(x, y))
        snapshot.append_layout(layout, color)
        snapshot.restore()

    def block(self, snapshot, x, y, width, height, color, rounded):
        rect = Graphene.Rect().init(x, y, width, height)
        radius = min(4, width / 2, height) if rounded else 0
        top, flat = Graphene.Size().init(radius, radius), Graphene.Size().init(0, 0)
        clip = Gsk.RoundedRect()
        clip.init(rect, top, top, flat, flat)
        snapshot.push_rounded_clip(clip)
        snapshot.append_color(color, rect)
        snapshot.pop()

    def tag(self, start):
        if self.unit == "month":
            return month(start)
        if self.unit == "day" and len(self.parts) <= 7:
            return short_weekday(start.weekday())
        return _("{day}/{number}", day=start.day, number=start.month, name=month(start))

    def do_snapshot(self, snapshot):
        width, floor = self.get_width(), self.get_height() - self.BOTTOM
        height = floor - self.TOP
        most = max(t["focus"] + t["rest"] for _a, _b, t in self.parts)
        minutes = [15, 30, 60, 120, 180, 300, 600, 1200, 1800, 3000, 6000]
        step = next((m * 60 for m in minutes if m * 60 * 4 >= most), max(most / 4, 1))
        ticks = max(1, -int(-most // step))
        scale = height / (ticks * step)
        grid = self.get_color().copy()
        grid.alpha = 0.12
        for i in range(ticks + 1):
            y = floor - i * step * scale
            snapshot.append_color(grid, Graphene.Rect().init(
                self.LEFT, round(y), width - self.LEFT, 1))
            value = i * step / 60
            layout, w, h = self.text(f"{value:.0f} min" if step < 3600 and ticks * step < 3600
                                     else decimal(f"{value / 60:.4g} h"))
            self.put(snapshot, layout, self.LEFT - 6 - w, max(0, y - h / 2))
        slot, free = self.slot(), 0
        bar = max(2, min(40, slot * 0.68))
        for i, (start, _end, total) in enumerate(self.parts):
            x, y = self.LEFT + i * slot + (slot - bar) / 2, floor
            focus, rest = total["focus"] * scale, total["rest"] * scale
            if focus:
                focus = max(2, focus)
                y -= focus
                self.block(snapshot, x, y, bar, focus, self.tone.get_color(), not rest)
            if rest:
                y -= 2 if focus else 0
                rest = max(2, rest - 2 if focus else rest)
                self.block(snapshot, x, y - rest, bar, rest, rest_color(self), True)
            layout, w, _h = self.text(self.tag(start))
            place = min(x + bar / 2 - w / 2, width - w)
            if w and place >= free:  # pula os nomes que não cabem
                self.put(snapshot, layout, place, floor + 5)
                free = place + w + 8

    def on_tooltip(self, _widget, x, _y, _keyboard, tooltip):
        index = int((x - self.LEFT) // self.slot())
        if not 0 <= index < len(self.parts):
            return False
        start, end, total = self.parts[index]
        tooltip.set_text("\n".join([name(start, end, self.unit),
                                    _("Foco líquido: {time}", time=duration(total['focus'])),
                                    *details(total, self.unit)]))
        return True


def clock(hour):
    return _("{hour}h", hour=hour)


class HourChart(Chart):
    """Foco somado em cada hora do dia."""
    def __init__(self, hours, tone):
        super().__init__([(h, h, {"focus": n, "rest": 0}) for h, n in enumerate(hours)], "hour",
                         tone)
        busy = [f"{clock(h)}: {duration(n)}" for h, n in enumerate(hours) if n]
        self.update_property([Gtk.AccessibleProperty.LABEL],
                             [_("Foco em cada hora do dia. ") + ", ".join(busy)])

    def tag(self, start):
        return clock(start) if start % 3 == 0 else ""

    def on_tooltip(self, _widget, x, _y, _keyboard, tooltip):
        index = int((x - self.LEFT) // self.slot())
        if not 0 <= index < len(self.parts):
            return False
        tooltip.set_text(_("Das {a} às {b}", a=clock(index), b=clock(index + 1)) + "\n"
                         + _("Foco: {time}", time=duration(self.parts[index][2]["focus"])))
        return True


class Swatch(Gtk.Widget):
    """Quadradinho da legenda."""
    def __init__(self, color):
        super().__init__(width_request=12, height_request=12, valign=Gtk.Align.CENTER)
        self.color = color

    def do_snapshot(self, snapshot):
        snapshot.append_color(self.color(), Graphene.Rect().init(0, 0, 12, 12))


def text(value, *css, **props):
    return Gtk.Label(label=value, css_classes=list(css), wrap=True, xalign=0, **props)


class PeriodDialog(Adw.Dialog):
    def __init__(self, store):
        super().__init__(title=_("Resumo por período"), content_width=660, content_height=720)
        self.store, self.today = store, date.today()
        self.busy = False  # evita reagir às mudanças feitas pelo próprio código
        self.start, self.end, self.unit = preset(2, self.today)
        self.choice = Gtk.DropDown.new_from_strings([_(p) for p in PRESETS])
        self.choice.set_selected(2)
        self.choice.connect("notify::selected", self.on_preset)
        self.from_button, self.from_calendar = self.date_button("start")
        self.to_button, self.to_calendar = self.date_button("end")
        filters = Adw.WrapBox(child_spacing=8, line_spacing=8)
        for child in (self.choice, Gtk.Label(label=_("De")), self.from_button,
                      Gtk.Label(label=_("até")), self.to_button):
            filters.append(child)
        self.toggles = Adw.ToggleGroup(halign=Gtk.Align.START)
        for key, (title, _name) in UNITS.items():
            self.toggles.add(Adw.Toggle(name=key, label=_(title)))
        self.toggles.connect("notify::active-name", self.on_unit)
        self.body = Adw.Bin()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_top=6,
                      margin_bottom=24, margin_start=18, margin_end=18)
        for child in (filters, self.toggles, self.body):
            box.append(child)
        view = Adw.ToolbarView(content=Gtk.ScrolledWindow(
            child=box, hscrollbar_policy=Gtk.PolicyType.NEVER))
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)
        self.refresh()

    def date_button(self, edge):
        calendar = Gtk.Calendar()
        popover = Gtk.Popover(child=calendar)
        title = _("Data inicial") if edge == "start" else _("Data final")
        control = Gtk.MenuButton(popover=popover, tooltip_text=title)

        def picked(_calendar):
            if self.busy:
                return
            chosen = calendar.get_date()
            popover.popdown()
            self.set_edge(edge, date(chosen.get_year(), chosen.get_month(),
                                     chosen.get_day_of_month()))
        calendar.connect("day-selected", picked)
        return control, calendar

    def set_edge(self, edge, day):
        """Datas futuras viram hoje; se as pontas se cruzam, a outra acompanha."""
        day = min(day, self.today)
        setattr(self, edge, day)
        if self.start > self.end:
            self.start = self.end = day
        self.busy = True
        self.choice.set_selected(CUSTOM)
        self.busy = False
        self.refresh()

    def on_preset(self, *_args):
        index = self.choice.get_selected()
        if not self.busy and index != CUSTOM:
            self.start, self.end, self.unit = preset(index, self.today)
            self.refresh()

    def on_unit(self, *_args):
        if not self.busy:
            self.unit = self.toggles.get_active_name()
            self.refresh()

    def refresh(self):
        self.busy = True
        allowed = report.units(self.start, self.end)
        if self.unit not in allowed:
            self.unit = allowed[0]
        for key in UNITS:
            self.toggles.get_toggle_by_name(key).set_enabled(key in allowed)
        self.toggles.set_active_name(self.unit)
        for day, control, calendar in ((self.start, self.from_button, self.from_calendar),
                                       (self.end, self.to_button, self.to_calendar)):
            control.set_label(day.strftime(_("%d/%m/%Y")))
            calendar.set_date(GLib.DateTime.new_local(day.year, day.month, day.day, 0, 0, 0))
        self.busy = False
        self.body.set_child(self.build())

    def build(self):
        total = report.total(self.store, self.start, self.end)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        tone = Gtk.Image(icon_name="x-office-calendar-symbolic", css_classes=["clock"])
        parts = [(a, b, report.total(self.store, a, b))
                 for a, b in report.buckets(self.start, self.end, self.unit)]
        chart = Chart(parts, self.unit, tone)
        tiles = Gtk.Box(spacing=12, homogeneous=True)
        for title, key, color in ((_("Foco líquido"), "focus", tone.get_color),
                                  (_("Descanso"), "rest", lambda: rest_color(box))):
            head = Gtk.Box(spacing=8)
            head.append(Swatch(color))
            head.append(text(title, "dim-label"))
            tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4,
                           css_classes=["card", "total"])
            tile.append(head)
            tile.append(text(duration(total[key]), "value"))
            tiles.append(tile)
        box.append(tiles)
        facts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for fact in self.facts(total):
            facts.append(text(fact))
        box.append(facts)
        heading = Gtk.Box(spacing=8)
        heading.append(tone)
        heading.append(text(_("Por {unit}", unit=_(UNITS[self.unit][1])), "heading"))
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                       css_classes=["card", "days"])
        card.append(heading)
        if total["focus"] or total["rest"]:
            card.append(chart)
        else:
            card.append(text(_("Nenhum foco registrado neste período."), "dim-label"))
        box.append(card)
        hours, days = report.by_hour(self.store, self.start, self.end)
        if any(hours):
            box.append(self.hours_card(hours, days, tone))
        rows = self.rows(parts)
        if rows:
            box.append(rows)
        return box

    def hours_card(self, hours, days, tone):
        best = hours.index(max(hours))
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                       css_classes=["card", "days"])
        card.append(text(_("Seus horários"), "heading"))
        card.append(text(_("Você foca mais das {a} às {b}.", a=clock(best), b=clock(best + 1))
                         if days >= ENOUGH else
                         _("Com {ENOUGH} dias de registro, aqui aparece o seu melhor "
                           "horário.", ENOUGH=ENOUGH),
                         "dim-label"))
        card.append(HourChart(hours, tone))
        return card

    def facts(self, total):
        facts = [blocks(total["full"], total["partial"]),
                 _("Dias com foco: {active} de {days}", active=total["active"],
                   days=total["days"])]
        if total["active"]:
            facts.append(_("Média por dia com foco: {time}",
                           time=duration(total["focus"] / total["active"])))
        first = report.first_record(self.store)
        before = report.previous(self.start, self.end)
        if first and before[0] >= first:
            change = total["focus"] - report.total(self.store, *before)["focus"]
            facts.append(_("Mesmo foco de {span}", span=span(*before)) if abs(change) < 60 else
                         _("{time} a mais de foco do que em {span}" if change > 0 else
                           "{time} a menos de foco do que em {span}",
                           time=duration(abs(change)), span=span(*before)))
        if total["unknown"]:
            facts.append(_("{time} de foco são de antes de o app registrar pomodoros e "
                           "descanso", time=duration(total['unknown'])))
        return facts

    def rows(self, parts):
        """Lista do mais recente ao mais antigo, a partir do primeiro uso."""
        first = report.first_record(self.store)
        best, worst = report.extremes(parts, self.unit, first, self.today)
        group = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        for i, (start, end, total) in reversed(list(enumerate(parts))):
            if not first or end < first:
                continue
            row = Adw.ActionRow(use_markup=False, title=name(start, end, self.unit),
                                subtitle=" · ".join(details(total, self.unit)))
            mark = (_("Mais foco") if i == best else _("Menos foco") if i == worst else
                    _("Em andamento") if end == self.today else "")
            if mark:
                row.add_suffix(Gtk.Label(label=mark, valign=Gtk.Align.CENTER, css_classes=[
                    "prio", *(["top"] if i == best else [])]))
            row.add_suffix(Gtk.Label(label=duration(total["focus"]), css_classes=["heading"]))
            group.append(row)
        return group if group.get_first_child() else None
