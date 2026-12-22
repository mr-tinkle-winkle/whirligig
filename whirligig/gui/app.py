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
from ..commands import Commands
from ..parse import parse_line
from ..store import Store, entry
from . import themes
from .dialogs import PasteBox, Settings, ThemePicker
from .parts import Go, HeadButton, Result, Row, Shell, Tab
from .sounds import Sound
from .wheelview import WheelView

SIDE = 428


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
        self.setMinimumSize(860, 600)
        self.resize(QSize(*store.get("size", (1120, 740))))
        self.undo: list = []                    # [(what, wheel id, entries before)]
        self.on_wheel: list = []                # the entries behind each slice right now
        self._tell = None                       # (lead, name) of the last result on this wheel
        self.later = QTimer(self, singleShot=True, interval=90, timeout=self._apply)
        self.saving = QTimer(self, singleShot=True, interval=500, timeout=self.store.save)
        self.losing = QTimer(self, singleShot=True, interval=1500, timeout=self._drop_winner)
        self._loser = None
        self.commands = Commands()
        self.watching = QTimer(self, interval=250, timeout=self._watch)
        self.left: dict = {}                    # how each wheel was left: id -> (result, angle)
        if store.get("random"):
            store.roll(themes.all_themes())
        self.build()
        for keys, do in (("Space", self._space), ("F11", self._full), ("Ctrl+Z", self._undo), ("Ctrl+N", self._new), ("Alt+Left", self._back), (QKeySequence.Paste, lambda: self._paste(QApplication.clipboard().text()))):
            QShortcut(QKeySequence(keys), self, activated=do)
        if store.trouble:
            QTimer.singleShot(0, lambda: kit.show_message(self, "Couldn't read your wheels", "The saved file was damaged. It's been kept next to the new one, with \"unreadable\" in its name."))

    # ---- building: once per theme
    def build(self) -> None:
        angle = self.view.wheel.angle if hasattr(self, "view") else -.3
        t = self.theme = themes.get(self.store.look())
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
        self.view.wheel.set_smooth(not self.store.get("marker", True))
        self.view.wheel.mount = float(self.store.get("mount", 0.0))
        self.view.sound_delay = self._delay()
        self.view.moved.connect(self._marker_moved)
        self.view.opened.connect(lambda j: self._open(self.on_wheel[j]))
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

        self.crumbs = QWidget()                 # only inside another wheel
        cl = QHBoxLayout(self.crumbs)
        cl.setContentsMargins(0, 0, 0, 0)
        back = self.up = kit.CustomButton("Back")
        back.setToolTip("Back to the wheel this one is in (Esc)")
        back.setFixedHeight(32)
        back.setMinimumWidth(back.fontMetrics().horizontalAdvance("Back") + 26)
        back.clicked.connect(self._back)
        self.where = QLabel()
        self.where.setTextFormat(Qt.PlainText)
        self.where.setMinimumWidth(1)
        cl.addWidget(back)
        cl.addWidget(self.where, 1)
        sl.addWidget(self.crumbs)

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
        self.combo.setCurrentIndex(self.store.wheels.index(self.store.top))
        self.combo.blockSignals(False)
        trail = [e["name"].strip() or "?" for e in self.store.trail]
        self.crumbs.setVisible(bool(trail))
        path = " / ".join(trail)
        self.where.setText(self.where.fontMetrics().elidedText(path, Qt.ElideLeft, SIDE - self.up.minimumWidth() - 14))
        self.where.setToolTip(escaped(" / ".join([self.store.top["name"], *trail])))
        self.setWindowTitle(f"{trail[-1]} - Whirligig" if trail else "Whirligig")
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
        r.opened.connect(lambda: self._open(e))
        r.tried.connect(lambda: self._run(e))
        r.saved.connect(self.saving.start)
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
        self.view.show_entries([(where[id(e)], e["name"].strip(), e["weight"]) for e in live], [where[id(e)] for e in live if e.get("sub")])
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

    def _marker_moved(self, where) -> None:
        self.store.set("mount", where)
        self._tell = None                       # it points at something else now
        self.left.clear()
        self._buttons()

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
        self._run(e)
        self._history()
        if self.store.wheel["remove"]:
            self._loser = e
            self.losing.start()
        self._buttons()

    def _delay(self) -> float:
        """Seconds to hold the picture back.  Nothing to wait for if there are no clicks."""
        return int(self.store.get("sound_delay", 45)) / 1000 if self.sound.on and self.sound.ticks else 0.0

    def _run(self, e) -> None:
        run = e.get("run", "").strip()
        if run:
            wrong = self.commands.run(run, e["name"].strip(), self.store.title)
            if wrong:
                self._complain(run, wrong)
            self.watching.start()

    def _watch(self) -> None:
        bad = self.commands.check()
        if not self.commands.going:
            self.watching.stop()
        for b in bad:
            self._complain(*b)

    def _complain(self, command, why) -> None:
        kit.show_message(self, "The command failed", f"{command}\n\n{why}")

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
            if self._still():
                self._leave()
                if self.store.go_to(wid):               # it may have been inside something deleted since
                    self.store.wheel["entries"] = was
                    self.store.save()
                self._arrive(fresh=True)

    def _removing(self, on) -> None:
        self.store.wheel["remove"] = on
        if not on and any(e["out"] for e in self.store.wheel["entries"]):
            self.store.put_back()
            self.later.start()
        self.saving.start()

    def _wipe(self) -> None:
        if kit.ask_confirm(self, "Clear history", f"Forget every result for {self.store.title}?", "Clear", danger=True):
            self.store.wheel["history"].clear()
            self.store.save()
            self._history()

    # ---- wheels
    def _leave(self) -> None:
        """Before showing another wheel: finish what's pending on this one and remember how it was left."""
        self.losing.stop()
        if self._loser is not None:
            self._loser["out"], self._loser = True, None
        self.later.stop()
        self.left[self.store.wheel["id"]] = (self._tell, self.view.wheel.angle, self.view._won)

    def _arrive(self, fresh=False) -> None:
        self._tell, angle, won = (None, -.3, None) if fresh else self.left.get(self.store.wheel["id"], (None, -.3, None))
        if self._dressed_wrong():
            self.build()                        # this wheel has another theme
        if self._tell and self._tell[1]:
            self._tell = (self.words["won"], self._tell[1])
        w = self.view.wheel
        w.angle, w.speed = angle, 0.0
        w.set_smooth(w.smooth)                  # settles the marker
        self.view.forget()
        self.load()
        self.view._won = won if w.smooth and self._tell else None

    def _changed_wheel(self) -> None:
        """The current wheel is another one, or was replaced."""
        self.losing.stop()
        self.later.stop()
        self._loser = None
        self._arrive()

    # ---- wheels inside entries
    def _open(self, e) -> None:
        if self._still():
            self._leave()
            self.store.open(e)
            self._arrive()
            self._page(0)
            self.view.setFocus() if self.store.wheel["entries"] else self.add.setFocus()

    def _back(self) -> None:
        if self.store.trail and self._still():
            self._leave()
            self.store.back()
            self._arrive()
            self.view.setFocus()

    def _unlink(self) -> None:
        name = self.store.title
        if kit.ask_confirm(self, "Remove this wheel", f"Remove the wheel inside {name}? {name} itself stays.", "Remove", danger=True) and self.store.trail:
            self._leave()
            e = self.store.trail.pop()
            self._keep(f"removing the wheel inside {name}")
            e.pop("sub", None)
            self.store.save()
            self._arrive()

    def _still(self) -> bool:
        """Changing wheels mid-spin would give the result to the wrong one."""
        return not self.view.busy

    def _switch(self, i) -> None:
        if self._still():
            self._leave()
            self.store.choose(self.combo.itemData(i))
            self._arrive()
        else:
            self.combo.setCurrentIndex(self.store.wheels.index(self.store.top))

    def _manage(self, button) -> None:
        if not self._still():
            return
        m = kit.themed_menu("", self)
        if self.store.trail:
            m.addAction(f"Remove the wheel inside {self.store.title}…".replace("&", "&&"), self._unlink)
            m.addSeparator()
        m.addAction("New wheel…", self._new)
        m.addAction("Rename…", self._rename)
        m.addAction("Duplicate", lambda: (self._leave(), self.store.duplicate(), self._arrive()))
        m.addAction("Delete…", self._delete)
        if self.undo:
            m.addSeparator()
            m.addAction(f"Undo {self.undo[-1][0]}".replace("&", "&&"), self._undo)
        m.exec(button.mapToGlobal(button.rect().bottomLeft()))

    def _new(self) -> None:
        if self._still():
            name = (kit.ask_text(self, "New wheel", "What's it for?", "", "Create") or "").strip()
            if name:
                self._leave()
                self.store.new(name)
                self._arrive()
                self.add.setFocus()

    def _rename(self) -> None:
        name = (kit.ask_text(self, "Rename wheel", "Name", self.store.top["name"], "Rename") or "").strip()
        if name:
            self.store.top["name"] = name
            self.store.save()
            self.load()

    def _delete(self) -> None:
        if kit.ask_confirm(self, "Delete wheel", f"Delete {self.store.top['name']}, everything inside it and its history? This can't be undone.", "Delete", danger=True):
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
        self.view.sound_delay = self._delay()
        self._show_mute()

    def pick_theme(self) -> None:
        before = bool(self.store.get("plain_text", False))
        ThemePicker(self.store, self).exec()
        if self._dressed_wrong() or bool(self.store.get("plain_text", False)) != before:
            self._rebuild()

    def _dressed_wrong(self) -> bool:
        return themes.get(self.store.look()).id != self.theme.id

    def _settings(self) -> None:
        d = Settings(self.store, self.sound, self)
        before = bool(self.store.get("plain_text", False))
        d.exec()
        self.store.save()
        self._show_mute()
        self.view.sound_delay = self._delay()
        smooth = not self.store.get("marker", True)
        if smooth != self.view.wheel.smooth:
            self.view.wheel.set_smooth(smooth)
            self.view._won = None
            self.view.wake()
        if bool(self.store.get("plain_text", False)) != before:
            self._rebuild()

    def _rebuild(self) -> None:
        """A new look needs new widgets.  A spin in progress carries on in them."""
        old, going, on, won = self.view, self.view.running, self.on_wheel, self.view._won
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
            self.view._won = won
            self._buttons()

    def _full(self) -> None:
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def keyPressEvent(self, e) -> None:
        if e.key() == Qt.Key_Escape:
            if self.store.trail:
                self._back()
            elif self.isFullScreen():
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
    kit.install(app, themes.get(store.look()).kit_style())
    w = Window(store)
    w.show()
    return app.exec()
