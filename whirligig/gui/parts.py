"""The window's own widgets.  Anything generic comes from ``qt_ui_kit``."""
from __future__ import annotations

import math

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPixmap
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QLineEdit, QSizePolicy, QVBoxLayout, QWidget

from ..engine import Wheel
from .. import qt_ui_kit as kit
from ..parse import MAX_WEIGHT
from ..store import on_wheel
from .paint import Pen, col, font, width_of
from .themes import Theme, fill_of
from .wheelview import disc_px, draw_layers, make_disc, render


def crisp(q: QPainter) -> Pen:
    q.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
    return Pen(q)


def fit(text, f: font, px, room, least=.6) -> tuple:
    """(text, size) that fits in ``room``: smaller first, then cut short."""
    w = width_of(text, f, px)
    if w <= room:
        return text, px
    size = max(px * least, px * room / w)
    while len(text) > 1 and width_of(text, f, size) > room + .5:
        text = text.rstrip("…")[:-1].rstrip() + "…"
    return text, size


# --------------------------------------------------------------------------- drawing shared with the previews
def title_font(t: Theme) -> font:
    return getattr(t, "title_font", t.display)


def draw_header(p: Pen, t: Theme, w, title_room=None) -> None:
    f, h = t.frame, t.header_h
    t.header(p, w, f + h)
    s, px = fit(t.title, title_font(t), t.title_px, title_room or w)
    box = getattr(t, "title_box", None)
    if box:
        p.box(f + 14, f + 5, width_of(s, title_font(t), px) + 16, h - 11, box)
    p.text(s, f + 22, f + h / 2 - 2, title_font(t), px, t.header_text)


def draw_go(p: Pen, t: Theme, r: QRectF, text, down=False, hover=False) -> None:
    fills, ink, radius, edge, edge_w, shadow = t.button
    if shadow == "ring":
        p.box(r.x() + 1.5, r.y() + 1.5, r.width() - 3, r.height() - 3, None, edge, 3, radius + 5)
        r = r.adjusted(6, 6, -6, -6)
    else:
        r = r.adjusted(1, 1, -1, -5)
        if shadow:
            p.box(r.x(), r.y() + 4, r.width(), r.height(), shadow, r=min(radius, r.height() / 2))
        if down:
            r = r.translated(0, 3)
    radius = min(radius, r.height() / 2)
    p.box(r.x(), r.y(), r.width(), r.height(), fill_of(fills, 0, r.y(), 0, r.bottom()), edge, edge_w, radius)
    if hover or down:
        light = QColor(col(fills[0])).lightness() < 128
        p.box(r.x(), r.y(), r.width(), r.height(), "#ffffff22" if light else "#00000014", r=radius)
    s, px = fit(text, t.display, t.button_px, r.width() - 24)
    p.text(s, r.center().x(), r.center().y(), t.display, px, ink, Qt.AlignHCenter)


def draw_result(p: Pen, t: Theme, r: QRectF, lead, name) -> None:
    fills, ink, radius, edge, edge_w = t.result
    r = r.adjusted(edge_w / 2, edge_w / 2, -edge_w / 2, -edge_w / 2)
    p.box(r.x(), r.y(), r.width(), r.height(), fill_of(fills, r.x(), 0, r.right(), 0), edge, edge_w, min(radius, r.height() / 2))
    room = r.width() - 32
    if not name:
        s, px = fit(lead, t.body, t.body_px + 1, room)
        p.text(s, r.center().x(), r.center().y(), t.body, px, ink, Qt.AlignHCenter)
        return
    lead, lead_px = fit(lead + ":", t.body, t.body_px + 1, room * .5)
    lw = width_of(lead, t.body, lead_px) + 10
    s, px = fit(name, t.display, t.won_px, room - lw)
    x = r.center().x() - (lw + width_of(s, t.display, px)) / 2
    p.text(lead, x, r.center().y(), t.body, lead_px, ink)
    p.text(s, x + lw, r.center().y(), t.display, px, ink)


SAMPLE = (("Movie", 2), ("Board game", 2), ("Long walk", 2), ("Cook", 2), ("Video games", 3), ("Early night", 1))


def preview(theme: Theme, width: int, dpr: float, simple: bool = False) -> QPixmap:
    """A small picture of the window in this theme."""
    W, H = 900, 590
    words = theme.wording(simple)
    pm = QPixmap(round(width * dpr), round(width * dpr * H / W))
    k = pm.width() / W
    q = QPainter(pm)
    p = crisp(q)
    q.scale(k, k)
    theme.ground(p, W, H)
    draw_header(p, theme, W)
    top, f, side = theme.frame + theme.header_h, theme.frame, 500
    size = H - top - f - 84
    wheel = Wheel([w for _, w in SAMPLE])
    wheel.angle = -.2
    disc = make_disc(theme, [(i, n) for i, (n, _) in enumerate(SAMPLE)], wheel, disc_px(theme, round(size * k * 1.5)))
    at = QRectF(f + 26, top + 6, size, size)
    if theme.pixels:
        q.drawImage(at, render(theme, wheel, disc, round(size * k * 1.5)))
    else:
        q.save()
        q.translate(at.topLeft())
        draw_layers(q, theme, wheel, disc, size / 400)
        q.restore()
    ink, w = theme.kit_style().text, W - side - f - 26
    if theme.panel:
        p.box(side - 14, top + 14, w + 28, H - top - f - 96, theme.panel[0], r=theme.panel[1])
    y = top + 42
    p.text(words["entries"], side, y, theme.display, theme.head_px * 1.45, ink)
    for n, v in SAMPLE:
        y += 41
        p.text(n, side, y, theme.body, theme.body_px * 1.35, ink)
        p.text(str(v), side + w, y, theme.body, theme.body_px * 1.35, ink, Qt.AlignRight)
        p.box(side, y + 19, w, 1.2, theme.rule)
    draw_go(p, theme, QRectF(side, y + 38, w, 66), words["spin"])
    draw_result(p, theme, QRectF(f + 26, H - f - 68, W - 2 * f - 52, 50), words["won"], "Movie")
    q.end()
    pm.setDevicePixelRatio(dpr)
    return pm


# --------------------------------------------------------------------------- widgets
class Shell(QWidget):
    """The painted window: ground, header band and title."""

    def __init__(self, theme: Theme):
        super().__init__()
        self.theme, self._cache = theme, None
        self.title_room = None
        self.panel = None               # the side panel, if the theme puts a card behind it

    def resizeEvent(self, e) -> None:
        self._cache = None
        super().resizeEvent(e)

    def paintEvent(self, _) -> None:
        dpr = self.devicePixelRatioF()
        if self._cache is None or self._cache.devicePixelRatio() != dpr:
            pm = QPixmap(round(self.width() * dpr), round(self.height() * dpr))
            pm.setDevicePixelRatio(dpr)
            q = QPainter(pm)
            p = crisp(q)
            self.theme.ground(p, self.width(), self.height())
            draw_header(p, self.theme, self.width(), self.title_room() if self.title_room else None)
            if self.theme.panel and self.panel:
                g = self.panel.geometry().adjusted(-12, -10, 12, 10)
                p.box(g.x(), g.y(), g.width(), g.height(), self.theme.panel[0], r=self.theme.panel[1])
            q.end()
            self._cache = pm
        q = QPainter(self)
        q.drawPixmap(0, 0, self._cache)
        q.end()


class Drawn(QAbstractButton):
    """A button that paints itself; the base handles hover and size."""

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self.setText(text)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)
        self.setFocusPolicy(Qt.TabFocus)

    def ring(self, p: Pen, colour) -> None:
        if self.hasFocus():
            p.box(1, 1, self.width() - 2, self.height() - 2, None, colour, 2, 4)


class HeadButton(Drawn):
    """Text on the header band."""

    def __init__(self, theme: Theme, text, tip=""):
        super().__init__(text)
        self.theme = theme
        self.setToolTip(tip)
        self.setFixedHeight(32)

    def setText(self, s) -> None:
        super().setText(s)
        self.updateGeometry()

    def sizeHint(self) -> QSize:
        return QSize(round(width_of(self.text(), self.theme.body, self.theme.body_px)) + 26, 32)

    def paintEvent(self, _) -> None:
        q = QPainter(self)
        p, t = crisp(q), self.theme
        ink = QColor(col(t.header_text))
        r = 0 if not t.kit_style().rounded_corners else min(9, t.kit_style().corner_radius)
        fill = getattr(t, "title_box", None)
        if self.isDown() or self.underMouse():
            fill = QColor(ink)
            fill.setAlphaF(.28 if self.isDown() else .16)
            if getattr(t, "title_box", None):
                p.box(1, 1, self.width() - 2, self.height() - 2, t.title_box)
        edge = QColor(ink)
        edge.setAlphaF(1 if self.hasFocus() else .55)
        p.box(1, 1, self.width() - 2, self.height() - 2, fill, edge, 2 if self.hasFocus() else 1.3, r)
        p.text(self.text(), self.width() / 2, self.height() / 2, t.body, t.body_px, ink, Qt.AlignHCenter)
        q.end()


class Go(Drawn):
    def __init__(self, theme: Theme):
        super().__init__()
        self.theme = theme
        self.setFixedHeight(62)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(200, 62)

    def paintEvent(self, _) -> None:
        q = QPainter(self)
        p = crisp(q)
        q.setOpacity(1 if self.isEnabled() else .45)
        draw_go(p, self.theme, QRectF(self.rect()), self.text(), self.isDown(), self.underMouse() and self.isEnabled())
        self.ring(p, self.theme.kit_style().text)
        q.end()


class Tab(Drawn):
    def __init__(self, theme: Theme, text):
        super().__init__(text)
        self.theme = theme
        self.setCheckable(True)
        self.setFixedHeight(34)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(80, 34)

    def paintEvent(self, _) -> None:
        q = QPainter(self)
        p, t = crisp(q), self.theme
        ink = QColor(t.kit_style().text)
        on = self.isChecked()
        ink.setAlphaF(1 if on else .85 if self.underMouse() else .68)
        s, px = fit(self.text(), t.display, t.head_px, self.width() - 8)
        p.text(s, self.width() / 2, 15, t.display, px, ink, Qt.AlignHCenter)
        p.box(0, 31, self.width(), 3 if on else 1, ink)
        self.ring(p, ink)
        q.end()


class Sign(Drawn):
    """+, -, x, a little wheel or an arrow, drawn, so no font can lack it.  ``lit`` fills the wheel in."""
    lit = open = False

    def __init__(self, theme: Theme, kind, tip):
        super().__init__()
        self.theme, self.kind = theme, kind
        self.setToolTip(tip)
        self.setAccessibleName(tip)
        self.setFixedSize(28, 34)

    def paintEvent(self, _) -> None:
        q = QPainter(self)
        p = crisp(q)
        s = self.theme.kit_style()
        ink = QColor(s.text)
        ink.setAlphaF(.3 if not self.isEnabled() else 1 if self.underMouse() else .75)
        if self.underMouse() and self.isEnabled():
            back = QColor(s.text)
            back.setAlphaF(.22 if self.isDown() else .12)
            p.box(1, 4, 26, 26, back, r=6 if s.rounded_corners else 0)
        x, y, a = 14, 17, 5.5
        if self.kind == "wheel":
            if not self.lit:
                ink.setAlphaF(.75 if self.underMouse() else .42)
            p.circle(x, y, 8, ink if self.lit else None, ink, 1.6)
            spoke = QColor(s.window) if self.lit else ink
            for i in range(3):
                dx, dy = math.sin(i * math.pi / 3 + .5) * 8, math.cos(i * math.pi / 3 + .5) * 8
                p.lines([(x - dx, y - dy), (x + dx, y + dy)], spoke, 1.4)
            self.ring(p, ink)
            q.end()
            return
        if self.kind == "v":
            up = -1 if self.open else 1
            p.lines([(x - 5, y - 2.5 * up), (x, y + 2.5 * up), (x + 5, y - 2.5 * up)], ink, 2)
            if self.lit:                                    # it has a command
                p.circle(x + 9, y - 8, 3, s.text)
            self.ring(p, ink)
            q.end()
            return
        if self.kind == "x":
            a = 4.5
            p.lines([(x - a, y - a), (x + a, y + a)], ink, 1.8)
            p.lines([(x - a, y + a), (x + a, y - a)], ink, 1.8)
        else:
            p.lines([(x - a, y), (x + a, y)], ink, 2)
            if self.kind == "+":
                p.lines([(x, y - a), (x, y + a)], ink, 2)
        self.ring(p, ink)
        q.end()


class Result(QWidget):
    def __init__(self, theme: Theme):
        super().__init__()
        self.theme, self.lead, self.name = theme, "", ""
        self.setFixedHeight(56)

    def show_text(self, lead, name="") -> None:
        self.lead, self.name = lead, name
        self.setAccessibleName(f"{lead}: {name}" if name else lead)
        self.update()

    def paintEvent(self, _) -> None:
        q = QPainter(self)
        draw_result(crisp(q), self.theme, QRectF(self.rect()), self.lead, self.name)
        q.end()


class NameEdit(QLineEdit):
    """Looks like plain text until you click it."""

    def __init__(self, theme: Theme, text):
        super().__init__(text)
        self.theme, self._look = theme, None
        self.setFont(theme.body(theme.body_px))
        self.look(True, False)
        self.setCursorPosition(0)

    def focusOutEvent(self, e) -> None:
        super().focusOutEvent(e)
        self.setCursorPosition(0)

    def look(self, on, struck) -> None:
        """Faded when it's not on the wheel; struck through when that's because it won."""
        if self._look == (on, struck):
            return
        self._look = on, struck
        s = self.theme.kit_style()
        c = QColor(s.text)
        self.setStyleSheet(f"QLineEdit {{ background: transparent; border: none; color: rgba({c.red()}, {c.green()}, {c.blue()}, {255 if on else 150}); "
                           f"padding: 0; selection-background-color: {s.accent}; }}")
        f = self.font()
        f.setStrikeOut(struck)
        self.setFont(f)


class Row(QWidget):
    """One entry: on or off, name, its chance, weight, remove."""
    edited = Signal()
    removed = Signal()
    opened = Signal()
    tried = Signal()
    saved = Signal()

    def __init__(self, theme: Theme, entry: dict):
        super().__init__()
        self.theme, self.entry = theme, entry
        whole = QVBoxLayout(self)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.setSpacing(0)
        line = QWidget()
        line.setFixedHeight(40)
        whole.addWidget(line)
        self.more_line = None                   # made when it's first opened
        lay = QHBoxLayout(line)
        lay.setContentsMargins(2, 0, 0, 2)
        lay.setSpacing(0)
        self.switch = kit.CustomCheckBox()
        self.switch.setFixedSize(28, 34)
        self.switch.setAccessibleName("On the wheel")
        self.switch.clicked.connect(self._switched)
        self.name = NameEdit(theme, entry["name"])
        self.name.setAccessibleName("Entry name")
        self.name.textEdited.connect(self._named)
        self.name.returnPressed.connect(self.name.clearFocus)
        self.odds = QLabel()
        self.odds.setFont(theme.body(max(11, theme.body_px - 3)))
        self.odds.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.odds.setFixedWidth(QFontMetrics(self.odds.font()).horizontalAdvance("100%") + 4)
        self.odds.setToolTip("Chance of winning")
        self.less, self.more = Sign(theme, "-", "Lower weight"), Sign(theme, "+", "Raise weight")
        self.weight = QLabel()
        self.weight.setFont(theme.body(theme.body_px))
        self.weight.setAlignment(Qt.AlignCenter)
        self.weight.setFixedWidth(QFontMetrics(self.weight.font()).horizontalAdvance("99") + 6)
        for b, d in ((self.less, -1), (self.more, 1)):
            b.setAutoRepeat(True)
            b.clicked.connect(lambda _=0, d=d: self._weigh(d))
        self.inside = Sign(theme, "wheel", "")
        self.inside.clicked.connect(self.opened)
        self.drop = Sign(theme, "v", "")
        self.drop.clicked.connect(self._drop)
        self.gone = Sign(theme, "x", "Remove")
        self.gone.clicked.connect(self.removed)
        lay.addWidget(self.switch)
        lay.addWidget(self.name, 1)
        lay.addWidget(self.inside)
        lay.addWidget(self.drop)
        for x in (self.odds, self.less, self.weight, self.more, self.gone):
            lay.addWidget(x)
        self.show_state(0)

    def _drop(self) -> None:
        """Open or close the line for the entry's command."""
        if self.more_line is None:
            t = self.theme
            self.more_line = QWidget()
            self.more_line.setFixedHeight(42)
            lay = QHBoxLayout(self.more_line)
            lay.setContentsMargins(30, 0, 2, 8)
            lay.setSpacing(6)
            self.command = kit.CustomLineEdit()
            self.command.setText(self.entry.get("run", ""))
            self.command.setPlaceholderText("Command to run when it wins")
            self.command.setAccessibleName("Command to run when it wins")
            self.command.setToolTip("Runs in your shell. $WHIRLIGIG_ENTRY and $WHIRLIGIG_WHEEL hold the names.")
            self.command.setFixedHeight(32)
            self.command.setCursorPosition(0)
            self.command.textEdited.connect(self._commanded)
            self.test = kit.CustomButton("Test")
            self.test.setToolTip("Run it now")
            self.test.setFixedHeight(32)
            self.test.setFont(t.body(t.body_px))
            self.test.setMinimumWidth(self.test.fontMetrics().horizontalAdvance("Test") + 24)
            self.test.clicked.connect(self.tried)
            lay.addWidget(self.command, 1)
            lay.addWidget(self.test)
            self.layout().addWidget(self.more_line)
            self.more_line.hide()
        self.drop.open = not self.drop.open
        self.more_line.setVisible(self.drop.open)
        self._command_state()
        if self.drop.open:
            self.command.setFocus()

    def _commanded(self, s) -> None:
        if s.strip():
            self.entry["run"] = s
        else:
            self.entry.pop("run", None)
        self._command_state()
        self.saved.emit()

    def _command_state(self) -> None:
        run = self.entry.get("run", "").strip()
        self.drop.lit = bool(run)
        tip = f"Runs when it wins: {run}" if run else "Run a command when this wins"
        self.drop.setToolTip(tip.replace("&", "&amp;").replace("<", "&lt;"))
        self.drop.setAccessibleName(tip)
        self.drop.update()
        if self.more_line:
            self.test.setEnabled(bool(run))

    def _named(self, s) -> None:
        self.entry["name"] = s
        self.edited.emit()

    def _switched(self, on) -> None:
        self.entry["off"] = not on
        self.entry["out"] = False           # ticking a past winner puts just that one back
        self.edited.emit()

    def _weigh(self, d) -> None:
        v = max(1, min(MAX_WEIGHT, self.entry["weight"] + d))
        if v != self.entry["weight"]:
            self.entry["weight"] = v
            self.edited.emit()

    def show_state(self, chance) -> None:
        on = on_wheel(self.entry)
        self.switch.setChecked(on)
        self.switch.setToolTip("On the wheel" if on else "Already won. Tick to put it back" if self.entry["out"] else "Off. Tick to put it on the wheel")
        self._command_state()
        self.inside.lit = bool(self.entry.get("sub"))
        tip = "Open the wheel inside" if self.inside.lit else "Put a wheel inside this entry"
        self.inside.setToolTip(tip)
        self.inside.setAccessibleName(tip)
        self.inside.update()
        self.weight.setText(str(self.entry["weight"]))
        self.less.setEnabled(self.entry["weight"] > 1)
        self.more.setEnabled(self.entry["weight"] < MAX_WEIGHT)
        self.odds.setText("" if not on or not chance else "<1%" if chance < .01 else f"{chance:.0%}")
        self.name.look(on, self.entry["out"])

    def paintEvent(self, _) -> None:
        q = QPainter(self)
        Pen(q).box(0, self.height() - 1, self.width(), 1, self.theme.rule)
        q.end()
