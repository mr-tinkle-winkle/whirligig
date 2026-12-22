"""The ten themes.  ``themes.py`` explains the hooks."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainter, QPainterPath

from .paint import at, font, gear, linear, radial, scatter, wedge
from .themes import REACH_PX, R, Theme, hub

TAU = math.tau


def turned(p, angle):
    p.q.rotate(math.degrees(angle))


class GameShow(Theme):
    hub = 32
    id, name, title = "show", "Game Show", "Whirligig!"
    blurb = "A TV studio wheel with a ring of chasing bulbs."
    words = dict(entries="Tonight's prizes", history="Past winners", spin="Big spin!", won="You've won", elim="One winner per prize",
                 reset="New show", add="Add a prize", ready="Give it a flick, or press Space!")
    body, display = font("Jost"), font("Bowlby One")
    body_px, title_px, head_px, button_px, won_px = 16, 23, 15, 19, 22
    style = dict(window="#3a0a63", base="#3a0a63", surface="#54157f", accent="#ffb703", secondary="#ff2e63", border="#9a5bc4", outline="#ffb703", text="#ffffff", corner_radius=14)
    header_text = "#3a0a63"
    button = (("#e2285a", "#cc1047"), "#fff", 12, None, 0, "#a3083a")
    result = (("#ffb703",), "#3a0a63", 10, None, 0)
    cols = ("#ff2e63", "#ffb703", "#08b2e3", "#57cc4b", "#ff7b00", "#d63af9")
    inks = ("#fff", "#3a0a63", "#fff", "#143d10", "#fff", "#fff")
    label = font("Bowlby One")
    peg, peg_edge = "#fff", "#3a0a63"

    def ground(self, p, w, h):
        p.box(0, 0, w, h, radial(w * .33, h * .5, max(w, h) * .62, "#7b1fa2", "#3a0a63"))

    def header(self, p, w, h):
        p.box(0, 0, w, h, "#ffb703")

    def back(self, p, w):
        p.circle(0, 0, 177, linear(0, -177, 0, 177, "#ffe08a", "#b86e00"))
        step = math.floor(w.angle * 5)
        for i in range(32):
            on = (i + step) % 2
            p.circle(*at(i / 32 * TAU, 168), 5.2 if on else 4, "#fffbe0" if on else "#c97a00")

    def disc(self, p, i, a, b, c, n):
        p.path(wedge(a, b, R), self.cols[c], "#fff", 3)

    def over(self, p):
        p.circle(0, 0, 30, radial(0, 0, 30, "#fff3b8", "#e79a00"), "#fff", 3)
        p.shape([at(i / 10 * TAU, 8 if i % 2 else 19) for i in range(10)], "#3a0a63")

    def marker(self, p):
        self.bar(p, 11, linear(-11, 0, 11, 0, "#ff5c86", "#b30a3f"), "#fff", 2)
        p.circle(0, 0, 9, "#ffe08a", "#8a4b00", 2)


class System1(Theme):
    id, name = "mac", "System 1"
    blurb = "A one-bit desktop from 1984, with every shade made of dots."
    words = dict(entries="Contents", history="Recent Items", spin="Spin", won="Selected", elim="Move winner to Trash",
                 reset="Empty Trash", add="New item", ready="Drag the wheel, or press Space")
    body, display = font("Pixelify Sans"), font("Pixelify Sans", 600)
    body_px, title_px, head_px, button_px, won_px = 16, 22, 17, 20, 24
    style = dict(window="#ffffff", base="#ffffff", surface="#ffffff", accent="#000000", secondary="#000000", border="#000000", outline="#000000", text="#000000", danger="#000000", corner_radius=6)
    header_text = "#000"
    rule = "#000"
    button = (("#fff",), "#000", 12, "#000", 2, "ring")
    result = (("#000",), "#fff", 0, None, 0)
    cols = ("#fff", "#707070", "#d0d0d0", "#303030", "#a8a8a8", "#505050")
    inks = ("#000",)
    label, label_px, label_box = font("Pixelify Sans", 600), 20, "#fff"
    peg, peg_edge = "#000", "#fff"
    flash = "#000000"
    pixels = ("mono", 1.5)

    def header(self, p, w, h):
        for y in range(6, h - 6, 4):
            p.box(0, y, w, 1, "#000")
        p.box(0, h - 2, w, 2, "#000")

    title_box = "#fff"

    def disc(self, p, i, a, b, c, n):
        p.path(wedge(a, b, R - 1), self.cols[c], "#000", 2.5)

    def over(self, p):
        p.circle(0, 0, 22, "#fff", "#000", 3)
        p.shape([(-6, -9), (8, 0), (-6, 9)], "#000")

    def marker(self, p):
        self.bar(p, 10, "#000", "#fff", 3)
        p.circle(0, 0, 8, "#fff", "#000", 3)


class Roulette(Theme):
    hub = 48
    id, name, title = "casino", "Roulette", "Maison Whirligig"
    blurb = "Green baize, polished wood and brass, dealt by a croupier."
    words = dict(entries="The table", history="Last calls", spin="Place your bets", won="The house calls", elim="Winner leaves the table",
                 reset="Open a new table", add="Seat someone", ready="Send it round, or press Space")
    body, display = font("Maison Display", 500), font("Maison Display", 800)
    body_px, title_px, head_px, button_px, won_px = 16, 24, 17, 20, 25
    style = dict(window="#07402a", base="#0a4a31", surface="#0b5337", accent="#d9ae4c", secondary="#8e6a22", border="#c99b3b", outline="#e3bb5e", text="#f6ecd0", corner_radius=10)
    header_text = "#f1cf7a"
    rule = "#f6ecd040"
    button = (("#f1cf7a", "#c0902f"), "#2c1505", 10, None, 0, None)
    result = (("#07301f",), "#f1cf7a", 8, "#c99b3b", 1)
    cols, inks = ("#b01722", "#151314", "#0c7a45"), ("#fff4d8",)
    label = font("Maison Display", 800)
    peg, peg_edge = "#f6dc95", "#7a5210"

    def ground(self, p, w, h):
        p.box(0, 0, w, h, radial(w * .33, h * .5, max(w, h) * .62, "#14764a", "#07402a"))

    def header(self, p, w, h):
        p.box(0, 0, w, h, linear(0, 0, 0, h, "#6b3518", "#43200d"))
        p.box(0, h - 3, w, 3, "#c99b3b")

    def colours(self, ids):
        n = len(ids)
        return [2 if n % 2 and n > 1 and j == n - 1 else j % 2 for j in range(n)]

    def back(self, p, w):
        p.circle(0, 0, 177, linear(-120, -150, 120, 150, "#9a5a2b", "#3c1a08"))
        p.circle(0, 0, 163, None, "#e3bb5e", 5)

    def disc(self, p, i, a, b, c, n):
        p.path(wedge(a, b, R), self.cols[c], "#e3bb5e", 2)

    def over(self, p):
        p.circle(0, 0, 46, radial(0, 0, 50, "#a4622f", "#4a210c"), "#e3bb5e", 3)
        for i in range(4):
            with p.kept():
                turned(p, i * TAU / 4)
                p.box(-3, -34, 6, 34, linear(-4, 0, 4, 0, "#fbe6a4", "#a8791f"))
                p.circle(0, -34, 5.5, "#f1cf7a", "#7a5210")
        p.circle(0, 0, 12, radial(0, 0, 13, "#fff2c4", "#b98424"), "#7a5210")

    def marker(self, p):
        self.bar(p, 9, linear(-9, 0, 9, 0, "#fffdf2", "#cfc3a0"), "#5a3a10")
        p.circle(0, 0, 9, "#e3bb5e", "#5a3a10", 2)


class Garden(Theme):
    hub = 46
    id, name = "folk", "Garden Whirligig"
    blurb = "The app's namesake: hand-painted wood on a windy fence post."
    words = dict(entries="Painted on the wheel", history="Earlier gusts", spin="Catch the wind", won="The wind picked", elim="Let the winner blow away",
                 reset="Paint it fresh", add="Paint a new one", ready="Give it a flick, or press Space")
    body, display = font("Grandstander", 500), font("Grandstander", 800)
    body_px, title_px, head_px, button_px, won_px = 16, 25, 17, 20, 24
    style = dict(window="#f3dfb2", base="#f8ebcb", surface="#fbf2da", accent="#1f6f78", secondary="#c4372b", border="#b79a62", outline="#1f6f78", text="#32251a", danger="#c4372b", corner_radius=14)
    header_text = "#fff3d6"
    rule = "#32251a33"
    button = (("#c4372b",), "#fff3d6", 24, None, 0, "#8b2219")
    result = (("#1f6f78",), "#fff3d6", 20, None, 0)
    cols = ("#c4372b", "#f0b93a", "#1f6f78", "#e9e0c4", "#dd7a34", "#58824a")
    inks = ("#fff3d6", "#32251a", "#fff3d6", "#32251a", "#32251a", "#fff3d6")
    label = font("Grandstander", 800)
    peg, peg_edge = "#fff3d6", "#32251a"

    def header(self, p, w, h):
        p.box(0, 0, w, h - 4, "#1f6f78")
        for i in range(int(w // 14) + 1):
            p.circle(7 + i * 14, h - 4, 3.5, "#e2a72e")

    def back(self, p, w):
        n = 14
        for i in range(n):
            with p.kept():
                turned(p, w.angle + (i + .5) / n * TAU)
                s = QPainterPath(QPointF(-12, -150))
                s.quadTo(-4, -182, 16, -174)
                s.lineTo(12, -150)
                p.path(s, "#c4372b" if i % 2 else "#1f6f78")

    def disc(self, p, i, a, b, c, n):
        w = wedge(a, b, R)
        p.path(w, self.cols[c])
        with p.kept():
            p.q.setClipPath(w)
            for k in range(-160, 160, 7):
                s = QPainterPath(QPointF(-160, k))
                s.cubicTo(-50, k + 8, 50, k - 8, 160, k + 3)
                p.path(s, None, "#00000018", 1)
        p.path(w, None, "#32251a", 2)

    def over(self, p):
        p.circle(0, 0, 44, "#fff3d6", "#32251a", 2)
        for i in range(8):
            with p.kept():
                turned(p, i / 8 * TAU)
                p.oval(0, -26, 7, 14, "#c4372b" if i % 2 else "#1f6f78")
        p.circle(0, 0, 13, "#f0b93a", "#32251a", 2)

    def marker(self, p):
        self.bar(p, 8, "#f0b93a", "#32251a", 2)
        p.oval(0, -7, 17, 14, "#c4372b", "#32251a", 2)
        for x in (-6, 6):
            p.circle(x, -9, 3.2, "#fff")
            p.circle(x, -8.5, 1.6, "#000")


class HiFi(Theme):
    hub = 45
    id, name = "vinyl", "Hi-Fi"
    blurb = "The wheel is a record, and the marker is a tonearm."
    words = dict(entries="Track list", history="Previously on side A", spin="Drop the needle", won="Now playing", elim="Don't repeat tracks",
                 reset="Flip the record", add="Add a track", ready="Spin it by hand, or press Space")
    body, display = font("Jost", 500), font("Jost", 600)
    title_font = font("Monoton")
    body_px, title_px, head_px, button_px, won_px = 16, 25, 17, 20, 24
    style = dict(window="#e9682c", base="#f0783d", surface="#f58b53", accent="#1d1210", secondary="#1d1210", border="#1d1210", outline="#1d1210", text="#1d1210", danger="#8f1010", corner_radius=16)
    header_text = "#1d1210"
    rule = "#1d121055"
    button = (("#1d1210",), "#ffd9a0", 30, None, 0, None)
    result = (("#ffd9a0",), "#1d1210", 0, None, 0)
    cols, inks = ("#e9682c", "#ffd9a0", "#3fa7a3", "#d8433b", "#f2ad3c", "#8f6bb0"), ("#fff",)
    label = font("Jost", 600)
    peg, peg_edge = "#fff", "#00000088"

    def header(self, p, w, h):
        for i, c in enumerate(("#ffd9a0", "#d8433b", "#1d1210")):
            p.box(0, h - 9 + i * 3, w, 3, c)

    def back(self, p, w):
        p.circle(0, 0, 176, linear(-100, -150, 100, 150, "#f3f1ec", "#8d8a84"))
        p.circle(0, 0, 164, "#4b4845")

    def disc(self, p, i, a, b, c, n):
        k = self.cols[c]
        p.path(wedge(a, b, R), "#171315")
        p.path(wedge(a, b, R - 3, R - 14), k)
        p.path(wedge(a, b, 44), k)
        p.path(wedge(a, b, R - 14, 44), k + "26", "#00000099", 2)

    def over(self, p):
        r = 48
        while r < R - 15:
            p.circle(0, 0, r, None, "#ffffff1c", .7)
            r += 3.4
        p.circle(0, 0, 18, "#ffd9a0")
        p.circle(0, 0, 5, "#1d1210")

    def front(self, p, w):
        for a in (-.75, 2.39):
            p.path(wedge(a, a + .42, R - 14, 44), radial(0, 0, R, "#ffffff05", "#ffffff2b"))

    def marker(self, p):
        p.box(-3.5, -20, 7, 34, "#d9d6cf")
        p.shape([(-9, 8), (9, 8), (7, 34), (1.5, REACH_PX), (-1.5, REACH_PX), (-7, 34)], "#1d1210", "#fff", 1.5)
        p.circle(0, 0, 10, "#c9c5bd", "#1d1210", 2)


class Clockwork(Theme):
    hub = 42
    rim = R - 12
    id, name = "clock", "Clockwork"
    blurb = "Pegs become gear teeth, and the marker is the pawl that catches them."
    words = dict(entries="Movements", history="Logbook", spin="Wind the spring", won="The mechanism rests on", elim="Remove the part once used",
                 reset="Reassemble", add="Fit a new part", ready="Turn it by hand, or press Space")
    body, display = font("Old Standard TT"), font("Metamorphous")
    body_px, title_px, head_px, button_px, won_px = 17, 22, 15, 18, 21
    style = dict(window="#1e1b1c", base="#262223", surface="#2f2a2a", accent="#b98a42", secondary="#6d4d20", border="#8d6428", outline="#d3a45a", text="#e8d3a6", corner_radius=4)
    header_text = "#1d1207"
    rule = "#e8d3a633"
    button = (("#dcae66", "#a67a3a"), "#1d1207", 4, "#3e2a10", 1, None)
    result = (("#0d0c0c",), "#f0c878", 3, "#8d6428", 1)
    cols = ("#b98a42", "#8e4f2c", "#7b7f82", "#9c7431", "#a3653c", "#5f6669")
    inks = ("#1b1006", "#ffe9c4", "#0e1011", "#1b1006", "#1b1006", "#fff")
    label, label_px = font("Metamorphous"), 18
    peg, peg_edge = "#ffe2a6", "#1d1207"

    def ground(self, p, w, h):
        p.box(0, 0, w, h, linear(0, 0, w, h, "#2c2a2b", "#171516"))

    def header(self, p, w, h):
        p.box(0, 0, w, h, linear(0, 0, 0, h, "#b98a42", "#7d5520"))
        p.box(0, h - 2, w, 2, "#3e2a10")

    def back(self, p, w):
        for x, y, r, n, k in ((-150, -150, 34, 14, -3.2), (152, 138, 38, 16, -2.8), (-152, 142, 30, 12, -3.6)):
            with p.kept():
                hx, hy = hub(w)
                p.q.translate(x + 200 - hx, y + 222 - hy)       # these stay put when the wheel makes room for the marker
                turned(p, w.angle * k)
                p.path(gear(r, n, 7), "#6d4d20", "#2b1c08", 1.5)
                p.circle(0, 0, r * .62, "#211d1c", "#2b1c08")
                for i in range(4):
                    with p.kept():
                        turned(p, i * TAU / 4)
                        p.box(-3, -r * .7, 6, r * .7, "#6d4d20")
                p.circle(0, 0, 7, "#c79650")

    def under(self, p, w):
        p.circle(0, 0, R - 6, "#8d6428", "#1d1207", 2)
        if w.smooth:                    # the teeth are its pegs
            return
        for i in range(w.pegs):
            with p.kept():
                turned(p, w.phase + i / w.pegs * TAU)
                p.shape([(-11, 10 - R), (-4, 1 - R), (4, 1 - R), (11, 10 - R)], "#d3a45a", "#1d1207", 1.5)

    def disc(self, p, i, a, b, c, n):
        p.path(wedge(a, b, R - 10), self.cols[c], "#1d1207", 2.5)
        for r in range(50, R - 14, 5):
            p.arc(0, 0, r, a - TAU / 4, b - a, "#ffffff14")

    def over(self, p):
        p.circle(0, 0, 40, linear(-30, -30, 30, 30, "#e2b66c", "#6d4a1a"), "#1d1207", 2)
        for i in range(6):
            p.circle(*at(i / 6 * TAU, 29), 4.5, "#3b2a12", "#e8c37c")
        p.path(gear(14, 10, 5), "#4d5356", "#101112", 1.5)
        p.circle(0, 0, 5, "#e8c37c")

    def marker(self, p):
        self.bar(p, 9, linear(-9, 0, 9, 0, "#dfe4e6", "#6b7275"), "#0f1011")
        p.circle(0, 0, 12, "#c79650", "#1d1207", 2)
        p.box(-7, -1.5, 14, 3, "#1d1207")


class LateEdition(Theme):
    hub = 32
    id, name, title = "news", "Late Edition", "The Daily Whirligig"
    blurb = "Newsprint with engraved hatching, set by a very serious editor."
    words = dict(entries="In contention", history="From the archive", spin="Go to press", won="Stop press", elim="Strike the winner",
                 reset="Print a new edition", add="Submit a contender", ready="Turn the wheel, or press Space")
    body, display = font("Old Standard TT"), font("Old Standard TT", 700)
    title_font = font("UnifrakturCook", 700)
    body_px, title_px, head_px, button_px, won_px = 17, 34, 18, 21, 26
    style = dict(window="#eee9dc", base="#f4f0e6", surface="#f8f5ec", accent="#16130f", secondary="#16130f", border="#16130f", outline="#16130f", text="#16130f", danger="#16130f", corner_radius=0, rounded_corners=False)
    header_text = "#16130f"
    header_h = 62
    rule = "#16130f55"
    button = (("#16130f",), "#eee9dc", 0, None, 0, None)
    result = (("#eee9dc",), "#16130f", 0, "#16130f", 2)
    cols, inks = ("#eee9dc",) * 6, ("#16130f",)
    label, label_px, label_box = font("Old Standard TT", 700), 20, "#eee9dc"
    peg, peg_edge = "#16130f", "#eee9dc"
    flash = "#16130f"

    def header(self, p, w, h):
        p.box(0, h - 5, w, 1.2, "#16130f")
        p.box(0, h - 2, w, 2, "#16130f")

    def back(self, p, w):
        p.circle(0, 0, 172, None, "#16130f", 4)
        p.circle(0, 0, 166, None, "#16130f", 1)

    HATCH = ((.3, 4, 1.1), (1.2, 7, 1.2), (0, 3.2, 1.5), (.9, 5.5, 1), (1.57, 9, 3.4), (.6, 4.6, 2))

    def disc(self, p, i, a, b, c, n):
        w = wedge(a, b, R)
        p.path(w, "#eee9dc")
        angle, gap, wide = self.HATCH[c]
        with p.kept():
            p.q.setClipPath(w)
            turned(p, (a + b) / 2 + angle)
            k = -170.0
            while k < 170:
                p.lines([(-170, k), (170, k)], "#16130f", wide)
                k += gap
        p.path(w, None, "#16130f", 2.5)

    def over(self, p):
        p.circle(0, 0, 30, "#eee9dc", "#16130f", 3)
        p.circle(0, 0, 25, None, "#16130f", 1)
        p.text("W", 0, 1, self.title_font, 34, "#16130f", Qt.AlignHCenter)

    def marker(self, p):
        self.bar(p, 9, "#16130f", "#eee9dc", 2.5)
        p.circle(0, 0, 9, "#eee9dc", "#16130f", 3)


class PocketLCD(Theme):
    hub = 29
    id, name, title = "lcd", "Pocket LCD", "WHIRLIGIG"
    blurb = "Four shades of green on a handheld screen, in chunky pixels."
    words = dict(entries="ITEMS", history="LOG", spin="PRESS A", won="GOT", elim="USE ITEM ONCE", reset="NEW GAME", add="NEW ITEM", ready="FLICK OR PRESS SPACE")
    body, display = font("Press Start 2P"), font("Press Start 2P")
    body_px, title_px, head_px, button_px, won_px = 12, 18, 12, 16, 16
    style = dict(window="#c3cfa1", base="#c3cfa1", surface="#d1dbb3", accent="#1f3d23", secondary="#1f3d23", border="#1f3d23", outline="#1f3d23", text="#1f3d23", danger="#1f3d23", corner_radius=0, rounded_corners=False)
    header_text = "#c3cfa1"
    frame = 16
    rule = "#8ba370"
    button = (("#1f3d23",), "#c3cfa1", 0, None, 0, None)
    result = (("#8ba370",), "#132616", 0, None, 0)
    cols, inks = ("#1f3d23", "#8ba370", "#567348", "#8ba370", "#1f3d23", "#567348"), ("#1f3d23",)
    label, label_px, label_box = font("Press Start 2P"), 19, "#c3cfa1"
    peg, peg_edge, peg_r = "#c3cfa1", "#1f3d23", 5
    flash = "#c3cfa1"
    pixels = ("lcd", 1.6, ("#c3cfa1", "#8ba370", "#567348", "#1f3d23"))

    def colours(self, ids):
        n, k = len(ids), (0, 1, 2)
        out = [k[j % 3] for j in range(n)]
        if n % 3 == 1 and n > 1:
            out[-1] = 1
        return out if n != 4 else [0, 1, 0, 2]

    def ground(self, p, w, h):
        p.box(0, 0, w, h, "#77727f")
        f = self.frame
        p.box(f, f, w - 2 * f, h - 2 * f, "#c3cfa1")

    def header(self, p, w, h):
        p.box(self.frame, self.frame, w - 2 * self.frame, h - self.frame, "#1f3d23")

    def back(self, p, w):
        p.circle(0, 0, 174, "#567348")

    def disc(self, p, i, a, b, c, n):
        p.path(wedge(a, b, R), self.cols[c], "#1f3d23", 4)

    def over(self, p):
        p.circle(0, 0, 26, "#c3cfa1", "#1f3d23", 5)
        p.box(-4, -13, 8, 26, "#1f3d23")
        p.box(-13, -4, 26, 8, "#1f3d23")

    def marker(self, p):
        self.bar(p, 13, "#1f3d23", "#c3cfa1", 4)
        p.circle(0, 0, 9, "#c3cfa1", "#1f3d23", 4)


class Pizzeria(Theme):
    hub = 22
    id, name, title = "pizza", "Pizzeria", "Whirligig's"
    blurb = "A whole pie on a wooden board. Heavier slices really are bigger slices."
    words = dict(entries="Tonight's slices", history="Already eaten", spin="Order up!", won="Fresh out of the oven", elim="Eat the winning slice",
                 reset="Bake another", add="Add a slice", ready="Spin the pie, or press Space")
    body, display = font("Nunito", 600), font("Lobster")
    body_px, title_px, head_px, button_px, won_px = 15, 29, 19, 24, 27
    style = dict(window="#ffffff", base="#fffaf0", surface="#fff3dc", accent="#c62f23", secondary="#2f7d3b", border="#d9a77f", outline="#c62f23", text="#3c1a10", danger="#8b1a10", corner_radius=14)
    header_text = "#fff6e6"
    panel = ("#fffaf0", 14)
    rule = "#3c1a1030"
    button = (("#2f7d3b",), "#fff", 26, None, 0, "#1e5527")
    result = (("#c62f23",), "#fff6e6", 12, None, 0)
    cols, inks = ("#b92a1c",) * 5, ("#3c1a10",)
    label, label_box = font("Nunito", 800), "#fffaf0"
    peg, peg_edge, peg_r = "#3b4a22", "#c8d49a", 4.6

    def ground(self, p, w, h):
        p.box(0, 0, w, h, "#fff")
        t = 24
        for y in range(int(h // t) + 1):
            for x in range(y % 2, int(w // t) + 1, 2):
                p.box(x * t, y * t, t, t, "#f6d5d0")

    def header(self, p, w, h):
        p.box(0, 0, w, h, "#c62f23")

    def back(self, p, w):
        p.circle(3, 5, 177, "#00000022")
        p.circle(0, 0, 176, "#b9793f", "#80491d", 3)
        for k in range(-154, 170, 22):
            x = math.sqrt(174 ** 2 - k * k)
            p.box(-x, k, 2 * x, 2, "#80491d33")

    def disc(self, p, i, a, b, c, n):
        whole, cheese = wedge(a, b, R), wedge(a, b, R - 18)
        p.path(whole, "#d68b3c")
        p.path(wedge(a, b, R - 13), "#c5391f")
        p.path(cheese, "#ffcf57" if i % 2 else "#fbc044")
        with p.kept():
            p.q.setClipPath(cheese)
            for k in range(max(4, min(22, round((b - a) * 7.5)))):
                x, y = at(a + (b - a) * (.12 + .76 * scatter(i * 17 + k)), 34 + 96 * math.sqrt(scatter(i * 31 + k * 3)))
                getattr(self, ("pepperoni", "olive", "basil", "mushroom", "pepper")[c])(p, x, y, k)
        p.path(whole, None, "#7c3f14", 3)

    def pepperoni(self, p, x, y, k):
        p.circle(x, y, 11, "#b92a1c", "#8b1a10", 1.5)
        p.circle(x - 3, y - 3, 2, "#e0644e")

    def olive(self, p, x, y, k):
        p.circle(x, y, 6.5, "#2c2430")
        p.circle(x, y, 2.6, "#ffcf57")

    def basil(self, p, x, y, k):
        with p.kept():
            p.q.translate(x, y)
            turned(p, k * 2)
            p.oval(0, 0, 11, 5, "#2f7d3b")
            p.lines([(-9, 0), (9, 0)], "#8fc77a")

    def mushroom(self, p, x, y, k):
        with p.kept():
            p.q.translate(x, y)
            turned(p, k)
            p.box(-3, -1, 6, 9, "#f2e3cb", "#a98a63")
            p.path(wedge(-TAU / 4, TAU / 4, 9), "#f2e3cb", "#a98a63")

    def pepper(self, p, x, y, k):
        p.arc(x, y, 8, k, 3.6, "#d6322a", 3.5)

    def over(self, p):
        p.circle(0, 0, 13, "#fff", "#c62f23", 3)
        p.circle(0, 0, 4, "#c62f23")

    def marker(self, p):
        self.bar(p, 13, linear(-13, 0, 13, 0, "#fff", "#a9b0b4"), "#5c6265")
        p.box(-7, -30, 14, 34, "#8a4a1f", r=6)
        p.circle(0, 0, 3, "#ffe2b0")


class RoseWindow(Theme):
    hub = 43
    id, name = "glass", "Rose Window"
    blurb = "Leaded stained glass, glowing in a dark stone cathedral."
    words = dict(entries="The panes", history="Past vespers", spin="Turn the rose", won="The light falls upon", elim="Darken the chosen pane",
                 reset="Relight the window", add="Lead in a new pane", ready="Turn it by hand, or press Space")
    body, display = font("Almendra"), font("Almendra", 700)
    body_px, title_px, head_px, button_px, won_px = 18, 27, 19, 21, 26
    style = dict(window="#1b1727", base="#221d32", surface="#2c2640", accent="#a51d3b", secondary="#4a1b7c", border="#55506a", outline="#f0c95c", text="#ece4f5", corner_radius=8)
    header_text = "#f0c95c"
    rule = "#ece4f530"
    button = (("#b52244", "#6c0f2b"), "#fff", 10, "#0d0b13", 2, None)
    result = (("#16418d", "#4a1b7c"), "#fff", 8, None, 0)
    cols = ("#d11f45", "#1c5ed6", "#e8a71b", "#7a2bc4", "#14935f", "#e2622a")
    inks = ("#fff", "#fff", "#241303", "#fff", "#fff", "#fff")
    label, label_px = font("Almendra", 700), 21
    peg, peg_edge = "#f0c95c", "#0d0b13"

    def ground(self, p, w, h):
        p.box(0, 0, w, h, radial(w * .33, h * .45, max(w, h) * .62, "#3b3550", "#14111d"))

    def header(self, p, w, h):
        p.box(0, 0, w, h, "#0d0b13")
        p.box(0, h - 2, w, 2, "#55506a")

    def back(self, p, w):
        p.circle(0, 0, 177, linear(-100, -160, 100, 160, "#8d879c", "#3f3a4e"), "#0d0b13", 2)
        for i in range(24):
            p.circle(*at(i / 24 * TAU, 168), 4.5, "#26222f")

    def disc(self, p, i, a, b, c, n):
        p.path(wedge(a, b, R), self.cols[c])
        k = max(2, round((b - a) / .24))
        for r, (inner, outer) in enumerate(((38, 84), (84, 132), (132, R))):
            for q in range(k):
                v = scatter(i * 9 + r * 5 + q)
                shade = f"#ffffff{int((v - .5) * 107):02x}" if v > .5 else f"#000014{int((.5 - v) * 128):02x}"
                p.path(wedge(a + (b - a) * q / k, a + (b - a) * (q + 1) / k, outer, inner), shade, "#0d0b13" if r == 2 else None, 2)
        p.arc(0, 0, 132, a - TAU / 4, b - a, "#0d0b13", 2.5)
        p.path(wedge(a, b, R), None, "#0d0b13", 5)

    def over(self, p):
        p.circle(0, 0, 42, "#0d0b13")
        for i in range(8):
            with p.kept():
                turned(p, i / 8 * TAU)
                p.oval(0, -25, 8, 13, "#f2c33c" if i % 2 else "#d11f45")
        p.circle(0, 0, 11, "#6fb6ff", "#0d0b13", 3)

    def front(self, p, w):
        with p.kept():
            p.q.setCompositionMode(QPainter.CompositionMode_Overlay)
            p.circle(0, 0, R, radial(0, 0, R, "#ffffffa0", "#00000048"))

    def marker(self, p):
        self.bar(p, 9, linear(-9, 0, 9, 0, "#ffe69a", "#a87814"), "#0d0b13", 2)
        p.circle(0, 0, 10, "#d11f45", "#0d0b13", 2.5)
        p.circle(-3, -3, 2.5, "#ffb3c4")


LOOKS = (Garden, GameShow, System1, Roulette, HiFi, Clockwork, LateEdition, PocketLCD, Pizzeria, RoseWindow)
