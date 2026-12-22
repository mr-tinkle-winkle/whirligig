"""The window."""
from __future__ import annotations

import sys
import time

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractButton, QApplication, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QPlainTextEdit,
                               QStackedWidget, QVBoxLayout, QWidget)

from .. import __version__
from .. import qt_ui_kit as kit
from ..parse import parse_line
from ..store import Store, entry
from . import themes
from .dialogs import PasteBox, Settings, ThemePicker
from .parts import Go, HeadButton, Result, Row, Shell, Tab
from .sounds import Sound
from .wheelview import WheelView

SIDE = 380


def ago(at: int) -> str:
    t, now = time.localtime(at), time.localtime()
    clock = time.strftime("%H:%M", t)
    if t[:3] == now[:3]:
        return clock
    return time.strftime("%b ", t) + f"{t.tm_mday}, {clock}"


def scroller(inner: QWidget) -> kit.SmoothScrollArea:
    a = kit.SmoothScrollArea()
    a.setWidgetResizable(True)
    a.setFrameShape(kit.SmoothScrollArea.NoFrame)
    a.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    a.setWidget(inner)
    for w in (a.viewport(), inner):
        w.setAutoFillBackground(False)
    return a


class Window(QMainWindow):
    def __init__(self, store: Store):
        super().__init__()
        self.store = store
        self.sound = Sound(store, self)
        self.setWindowTitle("Whirligig")
        self.setMinimumSize(800, 600)
        self.resize(QSize(*store.get("size", (1080, 740))))
        self.undo: list = []                    # [(what, wheel id, entries before)]
        self.on_wheel: list = []                # the entries behind each slice right now
        self._tell = None                       # (lead, name) of the last result on this wheel
        self.later = QTimer(self, singleShot=True, interval=90, timeout=self._apply)
        self.saving = QTimer(self, singleShot=True, interval=500, timeout=self.store.save)
        self.losing = QTimer(self, singleShot=True, interval=1500, timeout=self._drop_winner)
        self._loser = None
        self.build()
        for keys, do in (("Space", self._space), ("F11", self._full), ("Ctrl+Z", self._undo), ("Ctrl+N", self._new), (QKeySequence.Paste, lambda: self._paste(QApplication.clipboard().text()))):
            QShortcut(QKeySequence(keys), self, activated=do)
        if store.trouble:
            QTimer.singleShot(0, lambda: kit.show_message(self, "Couldn't read your wheels", "The saved file was damaged. It's been kept next to the new one, with \"unreadable\" in its name."))

    # ---- building: once per theme
    def build(self) -> None:
        angle = self.view.wheel.angle if hasattr(self, "view") else -.3
        t = self.theme = themes.get(self.store.get("theme", "folk"))
        app = QApplication.instance()
        kit.set_style(t.kit_style())
        kit.apply_palette(app)
        app.setFont(t.body(t.body_px))
        self.sound.use(t.id)
        words = self.words = t.wording(bool(self.store.get("plain_text", False)))

        shell = Shell(t)
        f = t.frame
        root = QVBoxLayout(shell)
        root.setContentsMargins(f, f, f, f)
        root.setSpacing(0)
        head = QWidget()
        head.setFixedHeight(t.header_h)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(16, 0, 16, 5)
        hl.setSpacing(8)
        hl.addStretch(1)
        self.mute = HeadButton(t, "", "Turn sounds on or off")
        self.mute.clicked.connect(self._mute)
        looks = HeadButton(t, "Themes")
        looks.clicked.connect(self.pick_theme)
        prefs = HeadButton(t, "Settings")
        prefs.clicked.connect(self._settings)
        for b in (self.mute, looks, prefs):
            hl.addWidget(b)
        root.addWidget(head)
        shell.title_room = lambda: self.mute.x() - 40

        body = QHBoxLayout()
        body.setContentsMargins(18, 14, 24 if t.panel else 20, 18)
        body.setSpacing(24)
        root.addLayout(body, 1)
        left = QVBoxLayout()
        left.setSpacing(10)
        self.view = WheelView(t)
        self.view.wheel.angle = angle
        self.view.ticked.connect(self.sound.tick)
        self.view.finished.connect(self._finished)
        self.view.started.connect(self._started)
        self.result = Result(t)
        left.addWidget(self.view, 1)
        left.addWidget(self.result)
        body.addLayout(left, 1)

        side = shell.panel = QWidget()
        side.setFixedWidth(SIDE)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(8)
        body.addWidget(side)
        pick = QHBoxLayout()
        self.combo = kit.CustomComboBox()
        self.combo.setMinimumHeight(34)
        self.combo.setMinimumWidth(100)
        self.combo.setAccessibleName("Saved wheels")
        self.combo.activated.connect(self._switch)
        manage = kit.CustomButton("Manage")
        manage.setToolTip("New, rename, duplicate or delete a wheel")
        manage.setFixedHeight(34)
        manage.setMinimumWidth(manage.fontMetrics().horizontalAdvance("Manage") + 26)
        manage.clicked.connect(lambda: self._manage(manage))
        pick.addWidget(self.combo, 1)
        pick.addWidget(manage)
        sl.addLayout(pick)

        tabs = QHBoxLayout()
        tabs.setSpacing(0)
        self.tabs = [Tab(t, words["entries"]), Tab(t, words["history"])]
        self.pages = QStackedWidget()
        for i, b in enumerate(self.tabs):
            b.setAutoExclusive(True)
            b.clicked.connect(lambda _=0, i=i: self._page(i))
            tabs.addWidget(b, 1)
        sl.addLayout(tabs)
        sl.addWidget(self.pages, 1)

        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(0, 0, 0, 0)
        holder = QWidget()
        self.list = QVBoxLayout(holder)
        self.list.setContentsMargins(0, 0, 8, 0)
        self.list.setSpacing(0)
        self.list.addStretch(1)
        self.area = scroller(holder)
        pl.addWidget(self.area, 1)
        more = QHBoxLayout()
        self.add = kit.CustomLineEdit()
        self.add.setPlaceholderText(words["add"])
        self.add.setFixedHeight(36)
        self.add.returnPressed.connect(self._add)
        paste = kit.CustomButton("Paste list")
        paste.setFixedHeight(36)
        paste.setMinimumWidth(paste.fontMetrics().horizontalAdvance("Paste list") + 24)
        paste.clicked.connect(lambda: self._paste(""))
        more.addWidget(self.add, 1)
        more.addWidget(paste)
        pl.addLayout(more)
        self.pages.addWidget(page)

        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(0, 0, 0, 0)
        holder = QWidget()
        self.past = QVBoxLayout(holder)
        self.past.setContentsMargins(0, 4, 8, 0)
        self.past.setSpacing(4)
        self.past.addStretch(1)
        pl.addWidget(scroller(holder), 1)
        self.wipe = kit.CustomButton("Clear history")
        self.wipe.setFixedHeight(36)
        self.wipe.clicked.connect(self._wipe)
        pl.addWidget(self.wipe)
        self.pages.addWidget(page)

        self.remove = kit.CustomCheckBox(words["elim"])
        self.remove.toggled.connect(self._removing)
        sl.addWidget(self.remove)
        self.go = Go(t)
        self.go.clicked.connect(self._go)
        sl.addWidget(self.go)

        self.rows: list = []
        old = self.centralWidget()
        self.setCentralWidget(shell)
        if old:
            old.hide()
            old.deleteLater()
        self._show_mute()
        self._page(0)
        self.load()
        self.view.setFocus()

    # ---- showing the current wheel
    def load(self) -> None:
        self.combo.blockSignals(True)
        self.combo.clear()
        for w in self.store.wheels:
            self.combo.addItem(w["name"], w["id"])
        self.combo.setCurrentIndex(self.store.wheels.index(self.store.wheel))
        self.combo.blockSignals(False)
        self.remove.blockSignals(True)
        self.remove.setChecked(self.store.wheel["remove"])
        self.remove.blockSignals(False)
        self._rows()
        self._history()
        self._apply()

    def _rows(self) -> None:
        for r in self.rows:
            self.list.removeWidget(r)
            r.hide()
            r.deleteLater()
        self.rows = []
        for e in self.store.wheel["entries"]:
            self._row(e)

    def _row(self, e) -> Row:
        r = Row(self.theme, e)
        r.edited.connect(self._edited)
        r.removed.connect(lambda: self._remove(r))
        self.rows.append(r)
        self.list.insertWidget(self.list.count() - 1, r)
        return r

    def _history(self) -> None:
        while self.past.count() > 1:
            w = self.past.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        h = self.store.wheel["history"]
        self.wipe.setVisible(bool(h))
        for x in h[:100] or [None]:
            lab = QLabel(f"{ago(x['at'])}    {x['name']}" if x else "Nothing yet.")
            lab.setTextFormat(Qt.PlainText)
            lab.setToolTip(escaped(x["name"]) if x else "")
            lab.setMinimumWidth(1)
            self.past.insertWidget(self.past.count() - 1, lab)

    def _page(self, i) -> None:
        self.tabs[i].setChecked(True)
        self.pages.setCurrentIndex(i)

    def _edited(self) -> None:
        self._odds()
        self.later.start()
        self.saving.start()

    def _odds(self) -> None:
        total = sum(e["weight"] for e in self.store.live()) or 1
        for r in self.rows:
            r.show_state(r.entry["weight"] / total if r.entry["name"].strip() else 0)

    def _apply(self) -> None:
        """Put the entries on the wheel.  Waits for a spin to finish: slices never change under the marker."""
        self._odds()
        if self.view.busy or self.losing.isActive():
            self.later.start()
            return
        all_, live = self.store.wheel["entries"], self.store.live()
        self.on_wheel = live
        where = {id(e): i for i, e in enumerate(all_)}
        self.view.show_entries([(where[id(e)], e["name"].strip(), e["weight"]) for e in live])
        self._buttons()

    def _spent(self) -> bool:
        """Nothing left to spin for, because the winners were taken off."""
        return len(self.store.live()) < 2 and any(e["out"] for e in self.store.wheel["entries"])

    def _buttons(self) -> None:
        spent = self._spent()
        self.go.setText(self.words["reset"] if spent else self.words["spin"])
        self.go.setEnabled(not self.view.running and (spent or self.view.can_spin))
        self.go.update()
        if self._tell:
            self.result.show_text(*self._tell)
        elif self.view.can_spin:
            self.result.show_text(self.words["ready"])
        elif spent:
            self.result.show_text("Only one left", self.on_wheel[0]["name"]) if self.on_wheel else self.result.show_text("Everything's been picked")
        else:
            some_off = any(e["off"] for e in self.store.wheel["entries"])
            self.result.show_text("Turn on at least two entries to spin" if some_off else "Add at least two entries to spin")

    # ---- spinning
    def _space(self) -> None:
        f = QApplication.focusWidget()
        if isinstance(f, QAbstractButton) and f is not self.go and f.hasFocus():
            f.click()
        else:
            self._go()

    def _go(self) -> None:
        if self.view.busy:
            return
        if self.losing.isActive():
            self.losing.stop()
            self._drop_winner()
        if self._spent():
            self.store.put_back()
            self._tell = None
            self._apply()
        else:
            if self.later.isActive():
                self.later.stop()
                self._apply()
            self.view.spin()

    def _started(self) -> None:
        if self.losing.isActive():              # flicked again before the last winner left
            self.losing.stop()
            self._loser = None
        self.go.setEnabled(False)
        self._tell = ("…", "")
        self.result.show_text("…")
        QTimer.singleShot(0, self._let_go)

    def _let_go(self) -> None:
        """A wheel turned slowly by hand never gets a winner, so watch for that."""
        if self.view.wheel.held:
            QTimer.singleShot(60, self._let_go)
        elif not self.view.running and self._tell == ("…", ""):      # not if it's already been won
            self._tell = None
            self._buttons()

    def _finished(self, i) -> None:
        e = self.on_wheel[i]
        self.store.won(e["name"].strip())
        self._tell = (self.words["won"], e["name"].strip())
        self.sound.win()
        self._history()
        if self.store.wheel["remove"]:
            self._loser = e
            self.losing.start()
        self._buttons()

    def _drop_winner(self) -> None:
        if self._loser is not None:
            self._loser["out"] = True
            self._loser = None
            self.store.save()
        self._apply()

    # ---- entries
    def _keep(self, what) -> None:
        self.undo.append((what, self.store.wheel["id"], [dict(e) for e in self.store.wheel["entries"]]))
        del self.undo[:-30]

    def _add(self) -> None:
        got = parse_line(self.add.text())
        if got:
            self.add.clear()
            self._extend([got])

    def _extend(self, got) -> None:
        for g in got:
            e = entry(*g)
            self.store.wheel["entries"].append(e)
            self._row(e)
        self._edited()
        QTimer.singleShot(30, lambda: self.area.verticalScrollBar().setValue(self.area.verticalScrollBar().maximum()))

    def _remove(self, r) -> None:
        self._keep(f"removing {r.entry['name'].strip() or 'an entry'}")
        self.store.wheel["entries"] = [e for e in self.store.wheel["entries"] if e is not r.entry]
        self.rows.remove(r)
        self.list.removeWidget(r)
        r.hide()
        r.deleteLater()
        self._edited()

    def _paste(self, text) -> None:
        box = PasteBox(text, self)
        if box.exec() and box.entries:
            self._keep("the pasted list")
            if box.replace:
                self.store.wheel["entries"] = []
                self._rows()
                self._tell = None
            self._extend(box.entries)
            self._page(0)

    def _undo(self) -> None:
        if self.undo:
            _, wid, was = self.undo.pop()
            for w in self.store.wheels:
                if w["id"] == wid:
                    w["entries"] = was
                    self.store.choose(wid)
                    self._tell = None
                    self.load()

    def _removing(self, on) -> None:
        self.store.wheel["remove"] = on
        if not on and any(e["out"] for e in self.store.wheel["entries"]):
            self.store.put_back()
            self.later.start()
        self.saving.start()

    def _wipe(self) -> None:
        if kit.ask_confirm(self, "Clear history", f"Forget every result for {self.store.wheel['name']}?", "Clear", danger=True):
            self.store.wheel["history"].clear()
            self.store.save()
            self._history()

    # ---- wheels
    def _changed_wheel(self) -> None:
        self._tell = self._loser = None
        self.losing.stop()
        self.load()

    def _still(self) -> bool:
        """Changing wheels mid-spin would give the result to the wrong one."""
        return not self.view.busy

    def _switch(self, i) -> None:
        if self._still():
            self.store.choose(self.combo.itemData(i))
            self._changed_wheel()
        else:
            self.combo.setCurrentIndex(self.store.wheels.index(self.store.wheel))

    def _manage(self, button) -> None:
        if not self._still():
            return
        m = kit.themed_menu("", self)
        m.addAction("New wheel…", self._new)
        m.addAction("Rename…", self._rename)
        m.addAction("Duplicate", lambda: (self.store.duplicate(), self._changed_wheel()))
        m.addAction("Delete…", self._delete)
        if self.undo:
            m.addSeparator()
            m.addAction(f"Undo {self.undo[-1][0]}".replace("&", "&&"), self._undo)
        m.exec(button.mapToGlobal(button.rect().bottomLeft()))

    def _new(self) -> None:
        if self._still():
            name = (kit.ask_text(self, "New wheel", "What's it for?", "", "Create") or "").strip()
            if name:
                self.store.new(name)
                self._changed_wheel()
                self.add.setFocus()

    def _rename(self) -> None:
        name = (kit.ask_text(self, "Rename wheel", "Name", self.store.wheel["name"], "Rename") or "").strip()
        if name:
            self.store.wheel["name"] = name
            self.store.save()
            self.load()

    def _delete(self) -> None:
        if kit.ask_confirm(self, "Delete wheel", f"Delete {self.store.wheel['name']} and its history? This can't be undone.", "Delete", danger=True):
            self.store.delete()
            self._changed_wheel()

    # ---- the header
    def _show_mute(self) -> None:
        self.mute.setText("Sound on" if self.store.get("sound", True) else "Sound off")
        if self.centralWidget():
            self.centralWidget()._cache = None

    def _mute(self) -> None:
        self.store.set("sound", not self.store.get("sound", True))
        self.sound.refresh()
        self._show_mute()

    def pick_theme(self) -> None:
        d = ThemePicker(self.theme.id, bool(self.store.get("plain_text", False)), self)
        before = d.plain_text
        d.toned.connect(lambda on: self.store.set("plain_text", on))
        d.chosen.connect(lambda k: self.store.set("theme", k))
        d.exec()
        if self.store.get("theme", "folk") != self.theme.id or d.plain_text != before:
            self._rebuild()

    def _settings(self) -> None:
        d = Settings(self.store, self.sound, self)
        before = bool(self.store.get("plain_text", False))
        d.exec()
        self.store.save()
        self._show_mute()
        if bool(self.store.get("plain_text", False)) != before:
            self._rebuild()

    def _rebuild(self) -> None:
        """A new look needs new widgets.  A spin in progress carries on in them."""
        old, going, on = self.view, self.view.running, self.on_wheel
        told = bool(self._tell and self._tell[1])
        old.timer.stop()
        self.later.stop()
        self.build()
        if told:
            self._tell = (self.words["won"], self._tell[1])
        if going:
            self.view.wheel, self.on_wheel = old.wheel, on
            self.view._go()
        else:
            self._buttons()

    def _full(self) -> None:
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key_Escape and self.isFullScreen():
            self.showNormal()
        super().keyPressEvent(e)

    def changeEvent(self, e) -> None:
        if e.type() == QEvent.ActivationChange and hasattr(self, "sound"):
            self.sound.awake(QApplication.activeWindow() is not None)
        super().changeEvent(e)

    def closeEvent(self, e) -> None:
        if self._loser is not None:
            self._loser["out"] = True
        if not (self.isFullScreen() or self.isMaximized()):
            self.store.data["settings"]["size"] = [self.width(), self.height()]
        self.store.save()
        self.sound.close()
        super().closeEvent(e)


def escaped(s) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;")


def main() -> int:
    if "--version" in sys.argv:
        print("whirligig", __version__)
        return 0
    app = QApplication(sys.argv)
    app.setApplicationName("whirligig")
    app.setApplicationDisplayName("Whirligig")
    app.setDesktopFileName("whirligig")
    app.setWindowIcon(QIcon.fromTheme("whirligig"))
    themes.load_fonts()
    store = Store()
    kit.install(app, themes.get(store.get("theme", "folk")).kit_style())
    w = Window(store)
    w.show()
    return app.exec()
