"""The theme picker, the settings and the paste box."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QGridLayout, QHBoxLayout, QPlainTextEdit, QWidget

from .. import qt_ui_kit as kit
from ..parse import parse_list
from .parts import Drawn, Tab, crisp, preview
from .themes import all_themes, get

CARD, PIC = 286, 270


class ThemeCard(Drawn):
    def __init__(self, cls, simple):
        super().__init__(cls.name)
        self.cls, self.simple, self.pic = cls, simple, None
        self.now = False                # in use
        self.ticked = None              # for the random choice: True or False, or None when that isn't being shown
        self.setObjectName("theme-" + cls.id)
        self.setFixedSize(CARD, 226)
        self.setToolTip(cls.blurb)

    def show_state(self, now, ticked) -> None:
        self.now, self.ticked = now, ticked
        self.setAccessibleName(f"{self.cls.name}. {self.cls.blurb}" + (" In use." if now else " Included." if ticked else ""))
        self.update()

    def make(self) -> None:
        self.pic = preview(self.cls(), PIC, self.devicePixelRatioF(), self.simple)
        self.update()

    def paintEvent(self, _) -> None:
        q = QPainter(self)
        p, s = crisp(q), kit.current_style()
        r = min(10, s.corner_radius) if s.rounded_corners else 0
        on = self.now or bool(self.ticked)
        lit = on or self.hasFocus() or self.underMouse()
        p.box(1.5, 1.5, CARD - 3, 223, s.surface, s.outline if lit else s.border, 3 if on or self.hasFocus() else 1.5, r)
        if self.pic:
            q.setOpacity(.45 if self.ticked is False else 1)
            q.drawPixmap(8, 8, self.pic)
            q.setOpacity(1)
        q.setPen(QColor(s.text))
        f = QApplication.font()
        f.setBold(True)
        q.setFont(f)
        q.drawText(12, 188, CARD - 24, 32, Qt.AlignVCenter | Qt.AlignLeft, self.cls.name + ("  (in use)" if self.now else ""))
        if self.ticked is not None:
            x, y = CARD - 34, 194
            p.box(x, y, 20, 20, s.base, s.text, 1.6, 5 if s.rounded_corners else 0)
            if self.ticked:
                p.lines([(x + 4.5, y + 10.5), (x + 8.5, y + 14.5), (x + 15.5, y + 5.5)], s.text, 2.4)
        q.end()


class ThemePicker(kit.ThemedDialog):
    """Three ways to choose: one theme for everything, one for the wheel on screen, or a random one each time.

    It writes to the store; whoever opened it then compares ``store.look()`` with what's showing.
    """
    ALL, ONE, RANDOM = range(3)

    def __init__(self, store, parent=None):
        super().__init__("Themes", parent)
        self.store, self.known = store, list(all_themes())
        t = get(store.look())
        tabs = QHBoxLayout()
        tabs.setSpacing(0)
        self.tabs = [Tab(t, "All wheels"), Tab(t, "This wheel"), Tab(t, "Random")]
        for i, b in enumerate(self.tabs):
            b.setAutoExclusive(True)
            b.clicked.connect(lambda _=0, i=i: self.show_mode(i))
            tabs.addWidget(b, 1)
        self.lay.addLayout(tabs)

        self.on = kit.CustomCheckBox("Pick a random theme each time Whirligig opens")
        self.on.setChecked(bool(store.get("random", False)))
        self.on.toggled.connect(self._random)
        self.lay.addWidget(self.on)
        self.note = self.label("", dim=True)
        self.lay.addWidget(self.note)
        row = QHBoxLayout()
        self.none, self.every, self.now, self.off = (kit.CustomButton(x) for x in ("Untick all", "Tick all", "Pick one now", "Remove its theme"))
        for b, do in ((self.none, lambda: self._tick([])), (self.every, lambda: self._tick(self.known)), (self.now, self._roll), (self.off, lambda: self._wear(None))):
            b.setFixedHeight(32)
            b.setMinimumWidth(b.fontMetrics().horizontalAdvance(b.text()) + 26)
            b.clicked.connect(do)
            row.addWidget(b)
        row.addStretch(1)
        self.lay.addLayout(row)

        self.holder = QWidget()
        self.grid = QGridLayout(self.holder)
        self.grid.setContentsMargins(2, 2, 12, 2)
        self.grid.setSpacing(12)
        area = kit.SmoothScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(kit.SmoothScrollArea.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        area.setWidget(self.holder)
        for w in (area.viewport(), self.holder):
            w.setAutoFillBackground(False)
        self.lay.addWidget(area, 1)
        row = QHBoxLayout()
        self.simple = kit.CustomCheckBox("Simplified text")
        self.simple.setToolTip("Simple words, like Spin and Winner, instead of each theme's own")
        self.simple.setChecked(bool(store.get("plain_text", False)))
        self.simple.toggled.connect(self._simplify)
        close = kit.CustomButton("Close")
        close.setMinimumSize(96, 32)
        close.clicked.connect(self.reject)
        row.addWidget(self.simple)
        row.addStretch(1)
        row.addWidget(close)
        self.lay.addLayout(row)
        room = (parent.screen() if parent else self.screen()).availableGeometry()
        self.across = max(1, min(3, (room.width() - 140) // (CARD + 12)))
        self.resize(self.across * (CARD + 12) + 60, min(room.height() - 80, 830))
        self.cards = []
        for i, cls in enumerate(all_themes().values()):
            c = ThemeCard(cls, self.simple.isChecked())
            c.clicked.connect(lambda _=0, k=cls.id: self._pick(k))
            self.grid.addWidget(c, i // self.across, i % self.across)
            self.cards.append(c)
        self.todo = list(self.cards)
        self.timer = QTimer(self, interval=0, timeout=self._one)
        self.timer.start()
        close.setFocus()                # or the first tab gets it, and looks chosen
        self.show_mode(self.ONE if store.wheel.get("theme") else self.RANDOM if store.get("random") else self.ALL)

    def show_mode(self, mode) -> None:
        self.mode = mode
        self.tabs[mode].setChecked(True)
        s, own = self.store, self.store.wheel.get("theme")
        name = s.title
        stays = f" {name} keeps its own." if own else ""
        ticked = s.random_from(self.known)
        if mode == self.ALL:
            say = "Click a theme to use it for every wheel." + stays + (" This turns random off." if s.get("random") else "")
        elif mode == self.ONE:
            say = f"Click a theme to use it only for {name}" + (" and the wheels inside it." if any(e.get("sub") for e in s.wheel["entries"]) else ".")
        else:
            say = ("Tick at least one theme to choose from." if not ticked else f"{len(ticked)} of {len(self.known)} themes to choose from. Click to add or remove.") + stays
        self.note.setText(say)
        for w in (self.on, self.none, self.every, self.now):
            w.setVisible(mode == self.RANDOM)
        self.now.setEnabled(bool(ticked))
        self.off.setVisible(mode == self.ONE and bool(own))
        usual = (s.rolled or s.get("theme", "folk")) if s.get("random") else s.get("theme", "folk")
        for c in self.cards:
            k = c.cls.id
            if mode == self.RANDOM:
                c.show_state(False, k in ticked)
            else:
                c.show_state(k == (usual if mode == self.ALL else own), None)

    def _one(self) -> None:
        """One picture at a time, so the box opens at once."""
        if self.todo:
            self.todo.pop(0).make()
        else:
            self.timer.stop()

    def _simplify(self, on) -> None:
        self.store.set("plain_text", on)
        for c in self.cards:
            c.simple = on
        self.todo = list(self.cards)
        self.timer.start()

    def _pick(self, k) -> None:
        if self.mode == self.RANDOM:
            ticked = self.store.random_from(self.known)
            self._tick([x for x in self.known if (x in ticked) != (x == k)])
        elif self.mode == self.ONE:
            self._wear(k)
        else:
            self.store.set("random", False)
            self.store.set("theme", k)
            self.accept()

    def _wear(self, k) -> None:
        self.store.wear(k)
        self.accept()

    def _tick(self, which) -> None:
        self.store.set("random_from", list(which))
        self.show_mode(self.RANDOM)

    def _random(self, on) -> None:
        self.store.set("random", on)

    def _roll(self) -> None:
        self.on.setChecked(True)
        self.store.roll(self.known)
        self.accept()


class Settings(kit.ThemedDialog):
    changed = Signal(str)

    def __init__(self, store, sound, parent=None):
        super().__init__("Settings", parent)
        self.store, self.sound = store, sound
        self.setMinimumWidth(380)
        self.boxes = {}
        for key, name, default in (("sound", "Sounds", True), ("ticks", "Clicks as the pegs pass", True), ("fanfare", "Tune when something wins", True)):
            self._check(key, name, default)
            if key == "sound":
                self.bar = kit.VolumeBar()
                self.bar.set_value(int(store.get("volume", 70)))
                self.bar.value_changed.connect(self._volume)
                self.lay.addWidget(self.bar)
        self.late = QWidget()
        row = QHBoxLayout(self.late)
        row.setContentsMargins(0, 0, 0, 0)
        self.delay = kit.CustomSpinBox()
        self.delay.setRange(0, 400)
        self.delay.setSingleStep(5)
        self.delay.setSuffix(" ms")
        self.delay.setValue(int(store.get("sound_delay", 45)))
        self.delay.setMinimumWidth(110)
        self.delay.setToolTip("If clicks come after the pegs hit, raise this. If they come before, lower it. Bluetooth needs a lot more.")
        self.delay.valueChanged.connect(lambda v: self._set("sound_delay", v))
        words = self.label("Sound delay")
        words.setToolTip(self.delay.toolTip())
        row.addWidget(words, 1)
        row.addWidget(self.delay)
        self.lay.addWidget(self.late)
        self.lay.addSpacing(10)
        self._check("plain_text", "Simplified text", False)
        self._check("marker", "Show the marker and pegs", True)
        self.boxes["marker"].setToolTip("Without them the wheel coasts to a stop, and the slice at the top wins and lights up")
        self.status = self.label(sound.describe(), dim=True)
        sound.changed.connect(self._status)
        self.lay.addWidget(self.status)
        row = QHBoxLayout()
        row.addStretch(1)
        close = kit.CustomButton("Close")
        close.setMinimumSize(96, 32)
        close.clicked.connect(self.accept)
        row.addWidget(close)
        self.lay.addLayout(row)
        self._show_on()

    def _check(self, key, name, default) -> None:
        b = self.boxes[key] = kit.CustomCheckBox(name)
        b.setChecked(bool(self.store.get(key, default)))
        b.toggled.connect(lambda on: self._set(key, on))
        self.lay.addWidget(b)

    def _set(self, key, value) -> None:
        self.store.set(key, value)
        self.sound.refresh()
        self._show_on()
        self.changed.emit(key)

    def _volume(self, v) -> None:
        self.store.data["settings"]["volume"] = v
        self.sound.refresh()
        self.sound.tick(0)
        self.changed.emit("volume")

    def _show_on(self) -> None:
        on = self.boxes["sound"].isChecked()
        for w in (self.bar, self.boxes["ticks"], self.boxes["fanfare"], self.late):
            w.setVisible(on)

    def _status(self) -> None:
        self.status.setText(self.sound.describe())


class PasteBox(kit.ThemedDialog):
    """text -> entries.  ``entries`` and ``replace`` hold the answer."""

    def __init__(self, text="", parent=None):
        super().__init__("Paste a list", parent)
        self.entries, self.replace = [], False
        s = kit.current_style()
        self.lay.addWidget(self.label("One entry per line. Add x3 at the end to make something three times as likely.", dim=True))
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText("Pizza x3\nTacos x2\nLeftovers")
        self.edit.setStyleSheet(f"QPlainTextEdit {{ background: {s.surface}; color: {s.text}; border: 2px solid {s.border}; border-radius: "
                                f"{min(8, s.corner_radius)}px; padding: 6px; selection-background-color: {s.accent}; }}")
        self.edit.setMinimumSize(420, 240)
        self.edit.textChanged.connect(self._count)
        self.lay.addWidget(self.edit, 1)
        self.found = self.label("")
        self.lay.addWidget(self.found)
        row = QHBoxLayout()
        cancel, self.swap, self.add = (kit.CustomButton(x) for x in ("Cancel", "Replace all", "Add to wheel"))
        cancel.clicked.connect(self.reject)
        self.swap.clicked.connect(lambda: self._done(True))
        self.add.clicked.connect(lambda: self._done(False))
        row.addStretch(1)
        for b in (cancel, self.swap, self.add):
            b.setMinimumSize(100, 34)
            row.addWidget(b)
        self.lay.addLayout(row)
        self.edit.setPlainText(text)
        self._count()
        self.edit.setFocus()

    def _count(self) -> None:
        self.entries = parse_list(self.edit.toPlainText())
        n, heavy = len(self.entries), sum(w > 1 for _, w in self.entries)
        self.found.setText("Nothing to add yet." if not n else f"{n} {'entry' if n == 1 else 'entries'}" + (f", {heavy} with a weight" if heavy else ""))
        for b in (self.swap, self.add):
            b.setEnabled(bool(n))

    def _done(self, replace) -> None:
        self.replace = replace
        self.accept()
