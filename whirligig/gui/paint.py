"""A small drawing layer over QPainter, so the themes read like drawings rather than Qt calls.

Colours are CSS style: "#rgb", "#rrggbb" or "#rrggbbaa" (Qt itself would read the last as #aarrggbb).
Angles are radians clockwise from the top, like the engine's.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QGradient, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient

TAU = math.tau


def col(c) -> QColor:
    if isinstance(c, QColor):
        return c
    if len(c) == 9:
        q = QColor(c[:7])
        q.setAlpha(int(c[7:], 16))
        return q
    return QColor(c)


def _stops(g: QGradient, colours) -> QGradient:
    for i, c in enumerate(colours):
        g.setColorAt(i / (len(colours) - 1), col(c))
    return g


def linear(x0, y0, x1, y1, *colours) -> QGradient:
    return _stops(QLinearGradient(x0, y0, x1, y1), colours)


def radial(x, y, r, *colours) -> QGradient:
    return _stops(QRadialGradient(x, y, r), colours)


def at(angle, r) -> tuple:
    return math.sin(angle) * r, -math.cos(angle) * r


def wedge(a, b, r, r0=0.0) -> QPainterPath:
    """The slice from angle a to b; with r0, a piece of ring."""
    p = QPainterPath()
    start, sweep = 90 - math.degrees(a), -math.degrees(b - a)
    box = QRectF(-r, -r, 2 * r, 2 * r)
    whole = b - a > TAU - 1e-6
    if whole:
        p.addEllipse(box)
        if r0:
            p.addEllipse(QRectF(-r0, -r0, 2 * r0, 2 * r0))
        return p
    if r0:
        p.arcMoveTo(box, start)
        p.arcTo(box, start, sweep)
        p.arcTo(QRectF(-r0, -r0, 2 * r0, 2 * r0), start + sweep, -sweep)
    else:
        p.moveTo(0, 0)
        p.arcTo(box, start, sweep)
    p.closeSubpath()
    return p


SYSTEM = [""]           # the desktop's own font, before any theme replaced the app's


class font:
    """A family and weight; ``font(...)(px)`` is a QFont of that size."""

    def __init__(self, family, weight=400, spacing=0.0):
        self.family, self.weight, self.spacing = family, weight, spacing

    def __call__(self, px) -> QFont:
        f = QFont(self.family or SYSTEM[0])
        f.setWeight(QFont.Weight(self.weight))
        f.setPixelSize(max(1, round(px)))
        if self.spacing:
            f.setLetterSpacing(QFont.AbsoluteSpacing, self.spacing)
        return f


class Pen:
    """Wraps a QPainter.  ``with pen.kept():`` saves and restores."""

    def __init__(self, qp: QPainter):
        self.q = qp

    def kept(self):
        return _Kept(self.q)

    def path(self, path, fill=None, line=None, width=1.0) -> None:
        q = self.q
        q.setBrush(Qt.NoBrush if fill is None else QBrush(fill if isinstance(fill, QGradient) else col(fill)))
        q.setPen(Qt.NoPen if line is None else QPen(QBrush(line if isinstance(line, QGradient) else col(line)), width, Qt.SolidLine, Qt.FlatCap, Qt.MiterJoin))
        q.drawPath(path)

    def circle(self, x, y, r, fill=None, line=None, width=1.0) -> None:
        self.oval(x, y, r, r, fill, line, width)

    def oval(self, x, y, rx, ry, fill=None, line=None, width=1.0) -> None:
        p = QPainterPath()
        p.addEllipse(QPointF(x, y), rx, ry)
        self.path(p, fill, line, width)

    def shape(self, points, fill=None, line=None, width=1.0) -> None:
        p = QPainterPath()
        p.addPolygon(QPolygonF([QPointF(*t) for t in points]))
        p.closeSubpath()
        self.path(p, fill, line, width)

    def box(self, x, y, w, h, fill=None, line=None, width=1.0, r=0.0) -> None:
        p = QPainterPath()
        p.addRoundedRect(QRectF(x, y, w, h), r, r) if r else p.addRect(QRectF(x, y, w, h))
        self.path(p, fill, line, width)

    def lines(self, points, colour, width=1.0) -> None:
        p = QPainterPath(QPointF(*points[0]))
        for t in points[1:]:
            p.lineTo(*t)
        self.path(p, None, colour, width)

    def arc(self, x, y, r, start, sweep, colour, width=1.0) -> None:
        """start and sweep clockwise from three o'clock, in radians."""
        box = QRectF(x - r, y - r, 2 * r, 2 * r)
        p = QPainterPath()
        p.arcMoveTo(box, -math.degrees(start))
        p.arcTo(box, -math.degrees(start), -math.degrees(sweep))
        self.path(p, None, colour, width)

    def text(self, s, x, y, f: font, px, colour, align=Qt.AlignLeft) -> float:
        """Text centred on y.  Any size, not just whole pixels.  Returns its width."""
        big = f(100)
        m, k = QFontMetricsF(big), px / 100
        w = m.horizontalAdvance(s)
        q = self.q
        q.save()
        q.translate(x, y)
        q.scale(k, k)
        q.setFont(big)
        q.setPen(col(colour))
        dx = -w if align & Qt.AlignRight else -w / 2 if align & Qt.AlignHCenter else 0
        q.drawText(QPointF(dx, (m.ascent() - m.descent()) / 2), s)
        q.restore()
        return w * k


class _Kept:
    def __init__(self, q):
        self.q = q

    def __enter__(self):
        self.q.save()

    def __exit__(self, *_):
        self.q.restore()


def width_of(s, f: font, px) -> float:
    return QFontMetricsF(f(100)).horizontalAdvance(s) * px / 100


def gear(r, teeth, tall) -> QPainterPath:
    p = QPainterPath()
    n = teeth * 4
    for i in range(n):
        a = (i - .5) / n * TAU - TAU / teeth / 8
        x, y = at(a, r + tall if i % 4 < 2 else r)
        p.lineTo(x, y) if i else p.moveTo(x, y)
    p.closeSubpath()
    return p


def scatter(n) -> float:
    """The same 'random' number in 0..1 for the same n."""
    x = math.sin(n * 127.1 + 3) * 43758.5
    return x - math.floor(x)
