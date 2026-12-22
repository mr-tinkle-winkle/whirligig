"""The theme engine.  ``Theme`` is the base class and draws Plain; the ten themes in ``looks.py`` subclass it.

The wheel is drawn in its own units: the canvas is 400 x 400, the wheel's radius is 158 and ``hub()`` says where its centre is.
Inside ``back``, ``disc``, ``over``, ``front`` the origin is the hub; inside ``marker`` it's the marker's pivot, with the
tip straight down at y = REACH_PX.

  back     behind the wheel, drawn every frame, doesn't turn
  under    turns with the wheel, drawn every frame
  disc     one slice; cached, turns
  over     hub and decoration over the slices; cached, turns
  front    over the wheel, drawn every frame, doesn't turn
  marker   the marker
"""
from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFontDatabase, QPainterPath

from .. import qt_ui_kit as kit
from ..engine import LENGTH, PEG_R, PIVOT
from . import paint
from .paint import Pen, at, font, linear, wedge, width_of

R = 158
TALL, SHORT = 222, 178          # room needed from the hub: on the marker's side, and on the others
REACH_PX = LENGTH * R
FONT_DIR = Path(__file__).resolve().parent.parent / "fonts"

PLAIN_WORDS = dict(entries="Entries", history="History", spin="Spin", won="Winner", elim="Remove winner after spin",
                   reset="Put everyone back", add="Add an entry", ready="Flick the wheel, or press Space")


def hub(w) -> tuple:
    """The wheel's centre on the canvas.  It gives way to the marker, so everything fits wherever that is."""
    if w.smooth:
        return 200, 200
    x, y = math.sin(w.mount) * TALL, math.cos(w.mount) * TALL
    return 200 + (max(SHORT, -x) - max(SHORT, x)) / 2, 200 + (max(SHORT, y) - max(SHORT, -y)) / 2


class Theme:
    id = "plain"
    name = "Plain"
    blurb = "Black and white, with no decoration."
    title = "Whirligig"
    words = PLAIN_WORDS

    # type
    body, display = font(""), font("", 700)
    body_px, title_px, head_px, button_px, won_px = 14, 20, 15, 18, 22
    # the window
    style = dict()                                  # qt_ui_kit Style fields
    header_text = "#fff"
    header_h = 52
    frame = 0                                       # a border inside the window's edge
    panel = None                                    # a card behind the side panel: (fill, radius)
    rule = "#ffffff33"                              # lines between entries
    # the spin button: fill (one colour or two, top to bottom), text, radius, edge colour, edge width, shadow colour
    button = (("#fff",), "#000", 12, None, 0, None)
    # the result: fill (one colour or two, left to right), text, radius, edge colour, edge width
    result = (("#161616",), "#fff", 12, None, 0)
    # the wheel
    cols, inks = ("#2c2c2c", "#f0f0f0", "#6b6b6b", "#161616", "#c8c8c8", "#484848"), ("#fff", "#000", "#fff", "#fff", "#000", "#fff")
    label, label_px, label_box = font("", 600), 19, None
    peg, peg_edge, peg_r = "#fff", "#000", 3.6
    hub = 26                                        # labels stay outside this
    rim = R - 4                                     # the winner lights up as far as this
    squeeze = .5                                    # how small a long label may get before it's cut short
    flash = "#ffffff"
    pixels = None                                   # ("mono", dot) or ("lcd", dot, four colours light to dark)

    def wording(self, simple: bool) -> dict:
        """The words to use.  ``simple`` swaps the theme's own for plain ones, its title included."""
        self.title = Theme.title if simple else type(self).title
        return PLAIN_WORDS if simple else self.words

    # ---- window
    def ground(self, p: Pen, w, h) -> None:
        p.box(0, 0, w, h, self.kit_style().window)

    def header(self, p: Pen, w, h) -> None:
        p.box(0, h - 1, w, 1, "#5c5c5c")

    def kit_style(self) -> kit.Style:
        return kit.Style(**self.style)

    # ---- wheel
    def back(self, p: Pen, w) -> None:
        pass

    under = back
    front = back

    def disc(self, p: Pen, i, a, b, c, n) -> None:
        """i: which entry this is.  c: which of ``cols`` (never the same as its neighbours').  n: slices on the wheel."""
        p.path(wedge(a, b, R), self.cols[c], "#000", 2)

    def over(self, p: Pen) -> None:
        p.circle(0, 0, 24, "#fff", "#000", 3)

    def marker(self, p: Pen) -> None:
        self.bar(p, 10, "#fff", "#000", 2)
        p.circle(0, 0, 8, "#000", "#fff", 3)

    def bar(self, p: Pen, w, fill, line=None, width=1.5) -> None:
        """The usual marker: a tapering bar whose point is exactly where the physics thinks it is."""
        s = QPainterPath()
        s.moveTo(-w, -4)
        s.quadTo(-w * .9, 24, -1.5, REACH_PX)
        s.lineTo(1.5, REACH_PX)
        s.quadTo(w * .9, 24, w, -4)
        s.closeSubpath()
        p.path(s, fill, line, width)

    def ink(self, c, i, n) -> str:
        return self.inks[c % len(self.inks)]

    def colours(self, ids) -> list:
        """A colour for each slice: its own if possible, but never the same as a neighbour's."""
        k, out = len(self.cols), []
        for j, i in enumerate(ids):
            ban = {out[-1]} if out else set()
            if j == len(ids) - 1 and j > 0:
                ban.add(out[0])
            out.append(next((i + t) % k for t in range(k) if (i + t) % k not in ban))
        return out

    def draw_disc(self, p: Pen, entries, wheel, links=()) -> list:
        """Everything that turns.  entries: [(index, name)] in the order of the wheel's edges; links: the indexes of
        those with a wheel inside, which get underlined.

        Returns where each label went, for clicking: (inner radius, outer radius, half its height), or None if there
        was no room for it.
        """
        n = len(entries)
        if not n:
            p.path(wedge(0, math.tau, R), "#80808055", "#80808099", 2)
            self.over(p)
            return []
        spots = []
        cols = self.colours([i for i, _ in entries])
        edges = wheel.edges
        for j, (i, _) in enumerate(entries):
            with p.kept():
                self.disc(p, i, edges[j], edges[j + 1], cols[j], n)
        for j, (i, name) in enumerate(entries):
            spots.append(self._label(p, name, edges[j], edges[j + 1], self.ink(cols[j], j, n), i in links))
        self.over(p)
        return spots

    def _label(self, p, name, a, b, ink, link):
        x = R * .84
        most = x - self.hub - (11 if self.label_box else 5)
        px = min(self.label_px, (b - a) * 62)
        w = width_of(name, self.label, px)
        if w > most:
            least = min(px, self.label_px * self.squeeze)
            px = max(least, px * most / w)
            while name and width_of(name, self.label, px) > most + .5:
                name = name.rstrip("…")[:-1].rstrip() + "…"
            w = width_of(name, self.label, px)
        if px < 4 or not name:
            return None
        with p.kept():
            p.q.rotate(math.degrees((a + b) / 2) - 90)
            if self.label_box:
                p.box(x - w - 5, -px * .64, w + 10, px * 1.28, self.label_box, ink, 1.2)
            p.text(name, x, 0, self.label, px, ink, Qt.AlignRight)
            if link:
                p.box(x - w, px * .44, w, max(1, px * .085), ink)
        return x - w, x, px * .64

    def draw_pegs(self, p: Pen, w) -> None:
        for j in range(w.pegs):
            x, y = at(w.phase + j / w.pegs * math.tau, PEG_R * R)
            p.circle(x, y, self.peg_r, self.peg, self.peg_edge, 1.4)


# --------------------------------------------------------------------------- choosing one
_loaded = False
_now: list = [None]


def load_fonts() -> None:
    global _loaded
    if not _loaded:
        _loaded = True
        paint.SYSTEM[0] = QFontDatabase.systemFont(QFontDatabase.GeneralFont).family()
        for f in sorted(FONT_DIR.glob("*.ttf")):
            QFontDatabase.addApplicationFont(str(f))


def all_themes() -> dict:
    from . import looks
    return {t.id: t for t in (*looks.LOOKS, Theme)}


def get(name) -> Theme:
    all_ = all_themes()
    return all_.get(name, all_["folk"])()


def fill_of(colours, x0, y0, x1, y1):
    return colours[0] if len(colours) == 1 else linear(x0, y0, x1, y1, *colours)
