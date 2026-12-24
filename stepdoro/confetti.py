"""Confete do fim do bloco: cai uma vez por cima da janela e some, sem travar os cliques."""
import math
import random

from gi.repository import Gdk, GLib, Graphene, Gtk

COLORS = ("#ff5d5d", "#ffb52e", "#3ecf8e", "#3aa8ff", "#a77bff", "#ff7ac0")
PIECES, SECONDS, FADE = 140, 4.5, 0.8


class Piece:
    def __init__(self, rng):
        self.side = rng.choice((0, 1))  # sai do canto esquerdo ou do direito
        self.reach = rng.uniform(0.05, 0.75)  # até onde vai, em parte da largura
        self.rise = rng.uniform(0.55, 1.15)  # até onde sobe, em parte da altura
        self.delay = rng.uniform(0, 0.35)
        self.sway, self.phase = rng.uniform(6, 22), rng.uniform(0, math.tau)
        self.spin, self.flip = rng.uniform(-260, 260), rng.uniform(5, 11)
        self.w, self.h = rng.uniform(7, 11), rng.uniform(10, 16)
        self.color = Gdk.RGBA()
        self.color.parse(rng.choice(COLORS))

    def at(self, t, width, height):
        """Posição no instante t: sobe rápido, perde força e cai balançando."""
        t = max(0, t - self.delay)
        push = 1 - math.exp(-2.6 * t)
        x = self.reach * width * push + self.sway * math.sin(2.5 * t + self.phase) * push
        y = height * (1 - self.rise * push + 0.11 * t * t)
        return (width - x if self.side else x), y


class Confetti(Gtk.Widget):
    def __init__(self):
        super().__init__(can_target=False, can_focus=False, visible=False,
                         overflow=Gtk.Overflow.HIDDEN,
                         accessible_role=Gtk.AccessibleRole.PRESENTATION)
        self.pieces, self.tick_id, self.began, self.time = [], 0, None, 0

    def play(self):
        self.stop()
        if not self.get_settings().get_property("gtk-enable-animations"):
            return  # a pessoa pediu menos movimento no sistema
        self.pieces = [Piece(random) for _ in range(PIECES)]
        self.began, self.time = None, 0
        self.set_visible(True)
        self.tick_id = self.add_tick_callback(self.on_frame)

    def stop(self):
        if self.tick_id:
            self.remove_tick_callback(self.tick_id)
            self.tick_id = 0
        self.pieces = []
        self.set_visible(False)

    def on_frame(self, _widget, clock):
        now = clock.get_frame_time() / 1e6
        if self.began is None:
            self.began = now
        self.time = now - self.began
        if self.time >= SECONDS:
            self.tick_id = 0
            self.stop()
            return GLib.SOURCE_REMOVE
        self.queue_draw()
        return GLib.SOURCE_CONTINUE

    def do_snapshot(self, snapshot):
        width, height, t = self.get_width(), self.get_height(), self.time
        snapshot.push_opacity(min(1, max(0, (SECONDS - t) / FADE)))
        for p in self.pieces:
            if t < p.delay:
                continue
            x, y = p.at(t, width, height)
            snapshot.save()
            snapshot.translate(Graphene.Point().init(x, y))
            snapshot.rotate(p.spin * t)
            snapshot.scale(1, max(0.12, abs(math.cos(p.flip * t + p.phase))))  # vira no ar
            snapshot.append_color(p.color, Graphene.Rect().init(-p.w / 2, -p.h / 2, p.w, p.h))
            snapshot.restore()
        snapshot.pop()
