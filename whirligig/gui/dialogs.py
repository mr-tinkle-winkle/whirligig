"""The theme picker, the settings and the paste box."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QGridLayout, QHBoxLayout, QPlainTextEdit, QWidget

from .. import qt_ui_kit as kit
from ..parse import parse_list
from .parts import Drawn, crisp, preview
from .themes import PLAIN_WORDS, all_themes

CARD, PIC = 286, 270


class ThemeCard(Drawn):
    def __init__(self, cls, now, words):
        super().__init__(cls.name)
        self.cls, self.now, self.words, self.pic = cls, now, words, None
        self.setObjectName("theme-" + cls.id)
        self.setAccessibleName(f"{cls.name}. {cls.blurb}")
        self.setFixedSize(CARD, 226)
        self.setToolTip(cls.blurb)

    def make(self) -> None:
        self.pic = preview(self.cls(), PIC, self.devicePixelRatioF(), self.words)
        self.update()

    def paintEvent(self, _) -> None:
        q = QPainter(self)
        p, s = crisp(q), kit.current_style()
        r = min(10, s.corner_radius) if s.rounded_corners else 0
        lit = self.now or self.hasFocus() or self.underMouse()
        p.box(1.5, 1.5, CARD - 3, 223, s.surface, s.outline if lit else s.border, 3 if self.now or self.hasFocus() else 1.5, r)
        if self.pic:
            q.drawPixmap(8, 8, self.pic)
        q.setPen(QColor(s.text))
        f = QApplication.font()
        f.setBold(True)
        q.setFont(f)
        q.drawText(12, 188, CARD - 24, 32, Qt.AlignVCenter | Qt.AlignLeft, self.cls.name + ("  (in use)" if self.now else ""))
        q.end()


class ThemePicker(kit.ThemedDialog):
    """Click a picture to use that theme."""
    chosen = Signal(str)
    toned = Signal(bool)

    def __init__(self, now: str, plain_text: bool, parent=None):
        super().__init__("Themes", parent)
        self.now, self.plain_text = now, plain_text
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
        box = kit.CustomCheckBox("Toned-down text")
        box.setToolTip("Plain words instead of each theme's own")
        box.setChecked(plain_text)
        box.toggled.connect(self._tone)
        close = kit.CustomButton("Close")
        close.setMinimumSize(96, 32)
        close.clicked.connect(self.reject)
        row.addWidget(box)
        row.addStretch(1)
        row.addWidget(close)
        self.lay.addLayout(row)
        room = (parent.screen() if parent else self.screen()).availableGeometry()
        self.across = max(1, min(3, (room.width() - 140) // (CARD + 12)))
        self.resize(self.across * (CARD + 12) + 60, min(room.height() - 80, 830))
        self.timer = QTimer(self, interval=0, timeout=self._one)
        self._fill()

    def _fill(self) -> None:
        self.cards = []
        for i, cls in enumerate(all_themes().values()):
            c = ThemeCard(cls, cls.id == self.now, PLAIN_WORDS if self.plain_text else cls.words)
            c.clicked.connect(lambda _=0, k=cls.id: self._pick(k))
            self.grid.addWidget(c, i // self.across, i % self.across)
            self.cards.append(c)
        self.todo = list(self.cards)
        self.timer.start()

    def _one(self) -> None:
        """One picture at a time, so the box opens at once."""
        if self.todo:
            self.todo.pop(0).make()
        else:
            self.timer.stop()

    def _tone(self, on) -> None:
        self.plain_text = on
        for c in self.cards:
            c.words = PLAIN_WORDS if on else c.cls.words
        self.todo = list(self.cards)
        self.timer.start()
        self.toned.emit(on)

    def _pick(self, k) -> None:
        self.chosen.emit(k)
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
        self.lay.addSpacing(10)
        self._check("plain_text", "Toned-down text (plain words instead of the theme's)", False)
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
        for w in (self.bar, self.boxes["ticks"], self.boxes["fanfare"]):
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
