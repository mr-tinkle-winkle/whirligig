"""The wheel on screen: draws the engine's state and turns the mouse into pushes."""
from __future__ import annotations

import math
import time
from collections import deque

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..engine import DT, TAU, Wheel
from .paint import Pen, col, wedge
from .themes import HUB, PIVOT_Y, R, Theme

FASTEST, SLOWEST_FLICK = 26, 2.2
TICK_GAP = .026                 # seconds; quicker than this is a buzz


def draw_layers(q: QPainter, theme: Theme, wheel: Wheel, disc, k: float, glow=None) -> None:
    """One frame, into a painter whose origin is the canvas's corner.  k: pixels per wheel unit."""
    p = Pen(q)

    def home(x=HUB[0], y=HUB[1]):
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
        p.path(wedge(a, b, R - 4), c)
    theme.draw_pegs(p, wheel)
    home()
    theme.front(p, wheel)
    home(HUB[0], PIVOT_Y)
    q.rotate(-math.degrees(wheel.tilt))
    theme.marker(p)
    q.restore()


def make_disc(theme: Theme, entries, wheel: Wheel, px: int) -> QPixmap:
    pm = QPixmap(px, px)
    pm.fill(Qt.transparent)
    q = QPainter(pm)
    q.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
    q.scale(px / 400, px / 400)
    q.translate(200, 200)
    theme.draw_disc(Pen(q), entries, wheel)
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
    ticked = Signal(float)

    def __init__(self, theme: Theme, wheel: "Wheel | None" = None, parent=None):
        super().__init__(parent)
        self.theme, self.wheel = theme, wheel or Wheel()
        self.entries: list = []         # [(index, name)]
        self.running = False            # a spin that will have a winner
        self._disc, self._disc_for = None, None
        self._glow = None               # (from, to, when it began)
        self._last = self._ticked = 0.0
        self._owed = 0.0
        self._trail: deque = deque(maxlen=64)
        self._hand = self._want = 0.0
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(260, 260)
        self.setCursor(Qt.OpenHandCursor)
        self.setAccessibleName("Wheel")
        self.timer = QTimer(self, timerType=Qt.PreciseTimer, timeout=self._frame)

    # ---- what's on it
    def show_entries(self, entries) -> None:
        """entries: [(index, name, weight)]"""
        self.entries = [(i, n) for i, n, _ in entries]
        self.wheel.set_weights([w for *_, w in entries] or [1])
        self._disc = self._glow = None
        self.wake()

    @property
    def can_spin(self) -> bool:
        return len(self.entries) >= 2

    @property
    def busy(self) -> bool:
        return self.running or self.wheel.held

    # ---- turning it
    def spin(self) -> None:
        if self.can_spin and not self.busy:
            self.wheel.push()
            self._go()

    def _go(self) -> None:
        self.running, self._glow = True, None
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
        clicks = w.clicks
        if n:
            if w.held:
                w.speed = (self._want - w.angle) / (n * DT)
            w.step(n)
        if w.clicks > clicks and now - self._ticked >= TICK_GAP:
            self._ticked = now
            self.ticked.emit(w.speed)
        if self._glow and now - self._glow[2] > 1.8:
            self._glow = None
        if w.at_rest:
            if self.running:
                self.running = False
                i = w.winner()
                self._glow = (w.edges[i], w.edges[i + 1], now)
                self.finished.emit(i)
            elif not self._glow:
                self.timer.stop()
        self.update()

    # ---- the hand
    def _square(self) -> QRectF:
        s = min(self.width(), self.height())
        return QRectF((self.width() - s) / 2, (self.height() - s) / 2, s, s)

    def _from_hub(self, pos) -> tuple:
        r = self._square()
        k = r.width() / 400
        x, y = (pos.x() - r.x()) / k - HUB[0], (pos.y() - r.y()) / k - HUB[1]
        return math.atan2(x, -y), math.hypot(x, y)

    def mousePressEvent(self, e) -> None:
        a, dist = self._from_hub(e.position())
        if e.button() != Qt.LeftButton or dist > R + 22 or not self.can_spin:
            return super().mousePressEvent(e)
        self.setFocus(Qt.MouseFocusReason)
        self.setCursor(Qt.ClosedHandCursor)
        w = self.wheel
        w.held, w.speed, w.still = True, 0.0, 0.0
        self.running, self._glow = False, None
        self._hand, self._want = a, w.angle
        self._trail.clear()
        self._trail.append((time.perf_counter(), self._want))
        self.started.emit()
        self.wake()

    def mouseMoveEvent(self, e) -> None:
        if not self.wheel.held:
            return
        a, _ = self._from_hub(e.position())
        self._want += (a - self._hand + math.pi) % TAU - math.pi
        self._hand = a
        self._trail.append((time.perf_counter(), self._want))

    def mouseReleaseEvent(self, e) -> None:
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
            self._disc, self._disc_for = make_disc(self.theme, self.entries, self.wheel, disc_px(self.theme, px)), px
        glow = None
        if self._glow:
            t = time.perf_counter() - self._glow[2]
            glow = (*self._glow[:2], .55 * abs(math.sin(t * math.pi * 1.7)) * max(0, 1 - t / 1.8))
        q = QPainter(self)
        if self.theme.pixels:
            q.drawImage(r, render(self.theme, self.wheel, self._disc, px, glow))
        else:
            q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            q.translate(QPointF(r.x(), r.y()))
            draw_layers(q, self.theme, self.wheel, self._disc, r.width() / 400, glow)
        q.end()
