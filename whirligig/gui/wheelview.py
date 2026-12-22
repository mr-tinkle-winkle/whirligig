"""The wheel on screen: draws the engine's state and turns the mouse into pushes."""
from __future__ import annotations

import math
import time
from collections import deque
from types import SimpleNamespace

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..engine import DT, PIVOT, TAU, Wheel
from .paint import Pen, col, wedge
from .themes import R, TALL, Theme, hub

FASTEST, SLOWEST_FLICK = 26, 2.2
SNAP = TAU / 24                 # the marker moves in steps of 15 degrees, unless Shift is held
TICK_GAP = .012                 # seconds; quicker than this is a buzz
CATCH_UP = .15                  # how fast the picture falls back to wait for the sound, in seconds per second


def draw_layers(q: QPainter, theme: Theme, wheel: Wheel, disc, k: float, glow=None) -> None:
    """One frame, into a painter whose origin is the canvas's corner.  k: pixels per wheel unit."""
    p = Pen(q)

    hx, hy = hub(wheel)

    def home(x=hx, y=hy):
        q.restore()
        q.save()
        q.scale(k, k)
        q.translate(x, y)
    q.save()
    home()
    theme.back(p, wheel)
    q.rotate(math.degrees(wheel.angle))
    theme.under(p, wheel)
    q.drawPixmap(QRectF(-200, -200, 400, 400), disc, QRectF(disc.rect()))
    if glow:
        a, b, strength = glow
        c = col(theme.flash)
        c.setAlphaF(strength)
        p.path(wedge(a, b, theme.rim, theme.hub - 4), c)
    if not wheel.smooth:
        theme.draw_pegs(p, wheel)
    home()
    theme.front(p, wheel)
    if not wheel.smooth:
        home()
        q.rotate(math.degrees(wheel.mount))
        q.translate(0, -PIVOT * R)
        q.rotate(-math.degrees(wheel.tilt))
        theme.marker(p)
    q.restore()


def make_disc(theme: Theme, entries, wheel: Wheel, px: int, links=(), spots=None) -> QPixmap:
    """The turning part as a picture.  ``spots`` is a list to fill with where the labels are."""
    pm = QPixmap(px, px)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
    q.scale(px / 400, px / 400)
    q.translate(200, 200)
    got = theme.draw_disc(Pen(q), entries, wheel, links)
    if spots is not None:
        spots[:] = got
    q.end()
    return pm


def render(theme: Theme, wheel: Wheel, disc, px: int, glow=None) -> QImage:
    """The wheel as a picture px square, for the themes made of visible pixels."""
    kind, dot = theme.pixels[0], theme.pixels[1]
    small = max(120, round(px / dot))
    img = QImage(small, small, QImage.Format_RGB32)
    img.fill(QColor(theme.kit_style().window))
    q = QPainter(img)
    q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    draw_layers(q, theme, wheel, disc, small / 400, glow)
    q.end()
    if kind == "mono":
        return img.convertToFormat(QImage.Format_Mono, Qt.MonoOnly | Qt.OrderedDither)
    return img.convertToFormat(QImage.Format_Indexed8, [QColor(c).rgb() for c in theme.pixels[2]], Qt.ThresholdDither | Qt.AvoidDither)


def disc_px(theme: Theme, px: int) -> int:
    return max(120, round(px / theme.pixels[1])) if theme.pixels else max(64, px)


class WheelView(QWidget):
    finished = Signal(int)          # position on the wheel of the slice that won
    started = Signal()
    ticked = Signal(float, float)   # speed, and how many seconds into the coming frame
    moved = Signal(float)           # the marker was put down here
    opened = Signal(int)            # position of a slice whose name was clicked, and which has a wheel inside

    def __init__(self, theme: Theme, wheel: "Wheel | None" = None, parent=None):
        super().__init__(parent)
        self.theme, self.wheel = theme, wheel or Wheel()
        self.entries: list = []         # [(index, name)]
        self.running = False            # a spin that will have a winner
        self.links: set = set()         # the indexes of entries with a wheel inside
        self._spots: list = []          # where the labels are
        self._pressed = None            # (position, slice): on a link, but it might be the start of a flick
        self._won = None                # without a marker, the slice that won stays lit: (from, to)
        self._disc, self._disc_for = None, None
        self._glow = None               # (from, to, when it began)
        self._last = self._ticked = 0.0
        self.sound_delay = .045         # sound takes this long to come out, so a free wheel is drawn that far behind
        self._lag = 0.0
        self._past: deque = deque(maxlen=400)       # (time, angle, tilt), to draw it from
        self._owed = 0.0
        self._trail: deque = deque(maxlen=64)
        self._hand = self._want = self._aim = 0.0
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(260, 260)
        self.setMouseTracking(True)
        self.setCursor(Qt.OpenHandCursor)
        self.setAccessibleName("Wheel")
        self.timer = QTimer(self, timerType=Qt.PreciseTimer, timeout=self._frame)

    # ---- what's on it
    def show_entries(self, entries, links=()) -> None:
        """entries: [(index, name, weight)]"""
        self.entries = [(i, n) for i, n, _ in entries]
        self.wheel.set_weights([w for *_, w in entries] or [1])
        self.links = set(links)
        self._disc = self._glow = self._won = None
        self.wake()

    @property
    def can_spin(self) -> bool:
        return len(self.entries) >= 2

    @property
    def busy(self) -> bool:
        return self.running or self.wheel.held or self.wheel.moving

    # ---- turning it
    def spin(self) -> None:
        if self.can_spin and not self.busy:
            self.wheel.push()
            self._go()

    def _go(self) -> None:
        self.running, self._glow, self._won = True, None, None
        self.started.emit()
        self.wake()

    def wake(self) -> None:
        if not self.timer.isActive():
            self._last, self._owed = time.perf_counter(), 0.0
            rate = self.screen().refreshRate() if self.screen() else 60
            self.timer.start(max(4, int(1000 / max(30, rate))))
        self.update()

    def _frame(self) -> None:
        now = time.perf_counter()
        self.advance(min(.05, now - self._last), now)
        self._last = now

    def advance(self, seconds: float, now: float) -> None:
        w = self.wheel
        self._owed += seconds
        n = int(self._owed / DT)
        self._owed -= n * DT
        began = w.time
        if n:
            if w.held:
                w.speed = (self._want - w.angle) / (n * DT)
            elif w.moving:
                w.mount_speed = max(-15, min(15, (self._aim - w.mount) / (n * DT)))
            w.step(n)
        for t in w.hits:
            if t - self._ticked >= TICK_GAP:
                self._ticked = t
                self.ticked.emit(w.speed or w.mount_speed, t - began)
        w.hits.clear()
        self._past.append((w.time, w.angle, w.tilt))
        if w.held or w.moving:          # the hand can't wait
            self._lag = 0.0
        else:
            self._lag = min(self.sound_delay, self._lag + seconds * CATCH_UP)
        if self._glow and now - self._glow[2] > 1.8:
            self._glow = None
        if w.at_rest:
            if self.running:
                self.running = False
                i = w.winner()
                self._glow = (w.edges[i], w.edges[i + 1], now)
                self._won = self._glow[:2] if w.smooth else None
                self.finished.emit(i)
            elif not self._glow:
                self.timer.stop()
        self.update()

    def seen(self) -> SimpleNamespace:
        """The wheel as it should look now: a moment ago, so that a peg is seen to land as its click is heard."""
        w = self.wheel
        angle, tilt = w.angle, w.tilt
        if self._lag > 0 and len(self._past) > 1 and self._past[-1][0] == w.time:
            t = w.time - self._lag
            after = self._past[-1]
            for before in reversed(self._past):
                if before[0] <= t:
                    f = (t - before[0]) / (after[0] - before[0]) if after[0] > before[0] else 0
                    angle, tilt = before[1] + (after[1] - before[1]) * f, before[2] + (after[2] - before[2]) * f
                    break
                after = before
        return SimpleNamespace(angle=angle, tilt=tilt, mount=w.mount, pegs=w.pegs, phase=w.phase, smooth=w.smooth, edges=w.edges)

    def forget(self) -> None:
        """The wheel was set to another position: don't glide there."""
        self._past.clear()
        self._lag = 0.0

    # ---- the hand
    def _square(self) -> QRectF:
        s = min(self.width(), self.height())
        return QRectF((self.width() - s) / 2, (self.height() - s) / 2, s, s)

    def _from_hub(self, pos) -> tuple:
        r = self._square()
        k = r.width() / 400
        x, y = (pos.x() - r.x()) / k - hub(self.wheel)[0], (pos.y() - r.y()) / k - hub(self.wheel)[1]
        return math.atan2(x, -y), math.hypot(x, y)

    def link_at(self, pos) -> "int | None":
        """The slice whose underlined name is here."""
        w = self.wheel
        if self.busy or not w.at_rest or self._disc is None:
            return None
        a, dist = self._from_hub(pos)
        for j, spot in enumerate(self._spots):
            if spot and self.entries[j][0] in self.links:
                off = (a - w.angle - (w.edges[j] + w.edges[j + 1]) / 2 + math.pi) % TAU - math.pi
                along, across = dist * math.cos(off), dist * math.sin(off)
                if spot[0] - 5 <= along <= spot[1] + 5 and abs(across) <= max(9, spot[2] + 3):
                    return j
        return None

    def on_marker(self, pos) -> bool:
        w = self.wheel
        if w.smooth or self.busy or not w.at_rest:
            return False
        a, dist = self._from_hub(pos)
        along, across = dist * math.cos(a - w.mount), dist * math.sin(a - w.mount)
        return R - 6 <= along <= TALL + 6 and abs(across) <= 17

    def _carry_to(self, a, free) -> None:
        self._want += (a - self._hand + math.pi) % TAU - math.pi
        self._hand = a
        self._aim = self._want if free else round(self._want / SNAP) * SNAP

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.LeftButton and self.on_marker(e.position()):
            self._hand, self._want = self._from_hub(e.position())[0], self.wheel.mount
            self._aim = self._want
            self._glow = self._won = None
            self.wheel.carry(True)
            self.setCursor(Qt.ClosedHandCursor)
            self.wake()
            return
        link = self.link_at(e.position()) if e.button() == Qt.LeftButton else None
        if link is not None:
            self._pressed = (e.position(), link)
            return
        a, dist = self._from_hub(e.position())
        if e.button() != Qt.LeftButton or dist > R + 22 or not self.can_spin:
            return super().mousePressEvent(e)
        self._grab_at(a)

    def _grab_at(self, a) -> None:
        self.setFocus(Qt.MouseFocusReason)
        self.setCursor(Qt.ClosedHandCursor)
        w = self.wheel
        w.held, w.speed, w.still = True, 0.0, 0.0
        self.running, self._glow, self._won = False, None, None
        self._hand, self._want = a, w.angle
        self._trail.clear()
        self._trail.append((time.perf_counter(), self._want))
        self.started.emit()
        self.wake()

    def mouseMoveEvent(self, e) -> None:
        if self.wheel.moving:
            self._carry_to(self._from_hub(e.position())[0], bool(e.modifiers() & Qt.ShiftModifier))
            return
        if self._pressed and (e.position() - self._pressed[0]).manhattanLength() > 7:
            at, self._pressed = self._pressed[0], None
            if self.can_spin:               # not a click after all
                self._grab_at(self._from_hub(at)[0])
        if not self.wheel.held:
            if not self._pressed:
                grab = self.on_marker(e.position())
                self.setToolTip("Drag to move the marker. Hold Shift to put it anywhere." if grab else "")
                self.setCursor(Qt.SizeAllCursor if grab else Qt.PointingHandCursor if self.link_at(e.position()) is not None else Qt.OpenHandCursor)
            return
        a, _ = self._from_hub(e.position())
        self._want += (a - self._hand + math.pi) % TAU - math.pi
        self._hand = a
        self._trail.append((time.perf_counter(), self._want))

    def mouseReleaseEvent(self, e) -> None:
        if self.wheel.moving:
            self.wheel.mount = self._aim            # it may still have been catching up
            self.wheel.carry(False)
            self.setCursor(Qt.OpenHandCursor)
            self.moved.emit(self.wheel.mount)
            self.wake()
            return
        if self._pressed:
            link, self._pressed = self._pressed[1], None
            self.opened.emit(link)
            return
        if not self.wheel.held:
            return
        self.setCursor(Qt.OpenHandCursor)
        self.release(time.perf_counter())

    def release(self, now) -> None:
        recent = [t for t in self._trail if now - t[0] < .1]
        v = 0.0
        if len(recent) > 1:
            v = (recent[-1][1] - recent[0][1]) / max(.016, recent[-1][0] - recent[0][0])
        v = max(-FASTEST, min(FASTEST, v))
        if abs(v) >= SLOWEST_FLICK:
            self.wheel.launch(v)
            self._go()
        else:                           # just turned by hand: no winner
            self.wheel.held, self.wheel.speed, self.wheel.still = False, v, 0.0
            self.wake()

    # ---- drawing
    def paintEvent(self, _) -> None:
        r, dpr = self._square(), self.devicePixelRatioF()
        px = max(1, round(r.width() * dpr))
        if self._disc is None or self._disc_for != px:
            self._disc, self._disc_for = make_disc(self.theme, self.entries, self.wheel, disc_px(self.theme, px), self.links, self._spots), px
        glow = (*self._won, .3) if self._won else None
        if self._glow:
            t = time.perf_counter() - self._glow[2]
            glow = (*self._glow[:2], .55 * abs(math.sin(t * math.pi * 1.7)) * max(0, 1 - t / 1.8) + (.3 * min(1, t / 1.8) if self._won else 0))
        q = QPainter(self)
        if self.theme.pixels:
            q.drawImage(r, render(self.theme, self.seen(), self._disc, px, glow))
        else:
            q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            q.translate(QPointF(r.x(), r.y()))
            draw_layers(q, self.theme, self.seen(), self._disc, r.width() / 400, glow)
        q.end()
