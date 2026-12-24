"""O relógio da tela de foco: pequeno e no centro, com espaço vazio em volta."""
import math

from gi.repository import Graphene, Gsk, Gtk, Pango


class Face(Gtk.Widget):
    SIZE = 300  # não cresce com a janela, nem em tela cheia

    def __init__(self, kind):
        super().__init__(width_request=220, height_request=220, hexpand=True, vexpand=True,
                         css_classes=["clock"], accessible_role=Gtk.AccessibleRole.IMG)
        self.kind, self.fraction, self.text = kind, 1.0, ""

    def update(self, fraction, text):
        if (fraction, text) == (self.fraction, self.text):
            return
        if text != self.text:
            self.update_property([Gtk.AccessibleProperty.LABEL], [text])
        self.fraction, self.text = fraction, text
        self.queue_draw()

    def do_snapshot(self, snapshot):
        width, height = self.get_width(), self.get_height()
        w, h = min(width, self.SIZE), min(height, self.SIZE)
        snapshot.save()
        snapshot.translate(Graphene.Point().init((width - w) / 2, (height - h) / 2))
        if self.kind in ("ring", "ring_only"):
            radius = min(w, h) * 0.42
            self.ring(snapshot, w / 2, h / 2, radius)
            if self.kind == "ring":
                self.digits(snapshot, w / 2, h / 2, radius * 1.4, radius)
        elif self.kind == "bar":
            self.digits(snapshot, w / 2, h * 0.42, w * 0.8, h * 0.6)
            self.bar(snapshot, w * 0.1, h * 0.72, w * 0.8, 8)
        else:
            self.digits(snapshot, w / 2, h / 2, w * 0.88, h * 0.85)
        snapshot.restore()

    def digits(self, snapshot, x, y, max_width, max_height):
        layout = self.create_pango_layout(None)
        font = self.get_pango_context().get_font_description().copy()
        font.set_absolute_size(100 * Pango.SCALE)
        layout.set_font_description(font)
        attrs = Pango.AttrList()
        attrs.insert(Pango.attr_font_features_new("tnum"))
        layout.set_attributes(attrs)
        layout.set_text(self.text, -1)
        width, height = layout.get_pixel_size()
        if not width or not height:
            return
        size = 100 * min(max_width / width, max_height / height)
        font.set_absolute_size(size * Pango.SCALE)
        layout.set_font_description(font)
        width, height = layout.get_pixel_size()
        snapshot.save()
        snapshot.translate(Graphene.Point().init(x - width / 2, y - height / 2))
        snapshot.append_layout(layout, self.get_color())
        snapshot.restore()

    def stroke(self, snapshot, path, length, width):
        color = self.get_color()
        faded = color.copy()
        faded.alpha = 0.16
        track = Gsk.Stroke.new(width)
        track.set_line_cap(Gsk.LineCap.ROUND)
        snapshot.append_stroke(path, track, faded)
        if self.fraction > 0:
            left = Gsk.Stroke.new(width)
            left.set_line_cap(Gsk.LineCap.ROUND)
            left.set_dash([length * self.fraction, length * 2])
            snapshot.append_stroke(path, left, color)

    def ring(self, snapshot, x, y, radius):
        builder = Gsk.PathBuilder.new()
        builder.add_circle(Graphene.Point().init(0, 0), radius)
        snapshot.save()
        snapshot.translate(Graphene.Point().init(x, y))
        snapshot.rotate(-90)
        self.stroke(snapshot, builder.to_path(), 2 * math.pi * radius, radius * 0.07)
        snapshot.restore()

    def bar(self, snapshot, x, y, width, height):
        builder = Gsk.PathBuilder.new()
        builder.move_to(x, y)
        builder.line_to(x + width, y)
        self.stroke(snapshot, builder.to_path(), width, height)
