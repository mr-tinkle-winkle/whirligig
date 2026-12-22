"""The window, driven with real clicks."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["WHIRLIGIG_SOUND"] = "off"

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QApplication, QWidget

from whirligig import qt_ui_kit as kit
from whirligig.gui import themes
from whirligig.gui.app import Window
from whirligig.gui.dialogs import PasteBox, Settings, ThemePicker
from whirligig.gui.parts import HeadButton, preview
from whirligig.gui.sounds import DIR
from whirligig.store import Store

ALL = list(themes.all_themes())


@pytest.fixture(scope="session")
def app():
    a = QApplication.instance() or QApplication([])
    themes.load_fonts()
    kit.install(a, themes.get("folk").kit_style())
    return a


@pytest.fixture
def win(app, tmp_path):
    w = Window(Store(tmp_path / "w.json"))
    w.show()
    QTest.qWait(20)
    yield w
    w.close()


def finish(w):
    """Run the spin through without waiting for it."""
    import time
    t = time.perf_counter()
    w.view.timer.stop()
    for i in range(4000):
        w.view.advance(.02, t + i * .02)
        if not w.view.running:
            return
    raise AssertionError("never finished")


def click(b):
    QTest.mouseClick(b, Qt.LeftButton)


def test_spin_and_history(win):
    click(win.go)
    assert win.view.running and not win.go.isEnabled()
    finish(win)
    name = win.store.wheel["history"][0]["name"]
    assert win.result.name == name and name in [e["name"] for e in win.store.wheel["entries"]]
    i = win.view.wheel.winner()
    assert win.on_wheel[i]["name"] == name          # what it says is what it's pointing at
    assert win.go.isEnabled()
    QTest.qWait(100)
    assert win.result.name == name                  # and it stays


def test_flick(win):
    v, r = win.view, win.view._square()
    c = QPoint(int(r.x() + r.width() / 2), int(r.y() + r.height() * .55))
    d = int(r.width() * .25)
    QTest.mousePress(v, Qt.LeftButton, pos=c + QPoint(-d, 0))
    assert v.wheel.held
    for p in (QPoint(-d, -d), QPoint(0, -d), QPoint(d, -d), QPoint(d, 0)):
        QTest.qWait(8)
        QTest.mouseMove(v, c + p)
    QTest.mouseRelease(v, Qt.LeftButton, pos=c + QPoint(d, 0))
    assert v.running and v.wheel.speed > 2
    finish(win)
    assert len(win.store.wheel["history"]) == 1


def test_turning_it_slowly_picks_nothing(win):
    v, r = win.view, win.view._square()
    c = QPoint(int(r.x() + r.width() / 2), int(r.y() + r.height() * .55))
    QTest.mousePress(v, Qt.LeftButton, pos=c + QPoint(0, 80))
    QTest.mouseMove(v, c + QPoint(6, 80))
    QTest.qWait(150)
    QTest.mouseRelease(v, Qt.LeftButton, pos=c + QPoint(6, 80))
    QTest.qWait(150)
    assert not v.running and not win.store.wheel["history"] and win.go.isEnabled()
    assert win.result.lead == win.words["ready"]


def test_space_spins_but_not_while_typing(win):
    win.add.setFocus()
    QTest.keyClicks(win.add, "a b")
    assert win.add.text() == "a b" and not win.view.running
    win.view.setFocus()
    QTest.keyClick(win, Qt.Key_Space)
    assert win.view.running


def test_weights_change_the_wheel(win):
    row = win.rows[0]
    before = win.view.wheel.edges[1]
    click(row.more)
    QTest.qWait(150)
    assert row.entry["weight"] == 3 and win.view.wheel.edges[1] > before
    assert sum(e["weight"] for e in win.store.live()) == 12 and row.odds.text() == "25%"


def test_editing_during_a_spin_waits(win):
    win.view.spin()
    edges = list(win.view.wheel.edges)
    click(win.rows[0].gone)
    QTest.qWait(200)
    assert win.view.wheel.edges == edges
    finish(win)
    QTest.qWait(200)
    assert len(win.view.entries) == 5


def test_remove_winners_until_none_are_left(win):
    click(win.remove)
    seen = []
    for _ in range(5):
        click(win.go)
        finish(win)
        seen.append(win.result.name)
    win.losing.stop()
    win._drop_winner()
    assert len(set(seen)) == 5 and len(win.store.live()) == 1
    assert win.go.text() == win.words["reset"] and win.go.isEnabled()
    click(win.go)
    assert len(win.store.live()) == 6 and not win.view.running


def test_add_remove_undo(win):
    win.add.setFocus()
    QTest.keyClicks(win.add, "Karaoke x4")
    QTest.keyClick(win.add, Qt.Key_Return)
    assert win.store.wheel["entries"][-1] == {"name": "Karaoke", "weight": 4, "off": False, "out": False}
    click(win.rows[0].gone)
    assert [e["name"] for e in win.store.wheel["entries"]][0] == "Board game"
    win._undo()
    assert [e["name"] for e in win.store.wheel["entries"]][0] == "Movie" and len(win.rows) == 7


def test_too_few_entries(win):
    for r in list(win.rows):
        click(r.gone)
    QTest.qWait(150)
    assert not win.go.isEnabled()
    win.view.grab()
    win._space()
    assert not win.view.running


def test_wheels_are_separate(win):
    first = win.store.wheel["id"]
    win.store.new("Second", [("a", 1), ("b", 1)])
    win._changed_wheel()
    assert len(win.view.entries) == 2 and win.combo.count() == 2
    win._switch(0)
    assert win.store.wheel["id"] == first and len(win.view.entries) == 6


def test_paste_box(app):
    b = PasteBox("a x2\nb")
    assert b.entries == [("a", 2), ("b", 1)] and "2 entries, 1 with a weight" == b.found.text()
    click(b.swap)
    assert b.replace


@pytest.mark.parametrize("k", ALL)
def test_theme(win, k):
    """It builds, fits, reads, draws, and makes noise."""
    win.store.set("theme", k)
    win.resize(800, 600)
    win._rebuild()
    QTest.qWait(40)
    t = win.theme
    assert t.id == k
    for w in win.centralWidget().findChildren(QWidget):         # nothing important runs off the window
        if isinstance(w, QAbstractButton) and w.isVisible() and not win.area.isAncestorOf(w):
            r = QRect(w.mapTo(win, QPoint(0, 0)), w.size())
            assert win.rect().contains(r), (w.text(), r)
    heads = [w for w in win.findChildren(HeadButton) if w.isVisible()]
    assert min(h.x() for h in heads) > 190                      # room for the title
    assert len({"entries", "history", "spin", "won", "elim", "reset", "add", "ready"} - set(t.words)) == 0
    win.view.spin()
    win.view.grab()
    finish(win)
    win.grab()
    for n in (1, 2, 3, 4, 5, 7, 13, 60):
        ids = list(range(n))
        c = t.colours(ids)
        assert len(c) == n
        if n > 1 and len(set(t.cols)) > 1:
            assert all(c[i] != c[(i + 1) % n] for i in range(n)), (n, c)
        win.view.show_entries([(i, f"Entry number {i}", 1 + i % 3) for i in ids])
        win.view.grab()
    if k != "plain":
        assert sorted(f.name for f in (DIR / k).glob("*.wav")) == ["tick1.wav", "tick2.wav", "tick3.wav", "win.wav"]
    assert not preview(themes.get(k), 270, 1.0).isNull()


def lum(c):
    v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in QColor(c).getRgbF()[:3]]
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]


def contrast(a, b):
    a, b = sorted((lum(a), lum(b)))
    return (b + .05) / (a + .05)


@pytest.mark.parametrize("k", ALL)
def test_text_can_be_read(app, k):
    t = themes.get(k)
    s = t.kit_style()
    pairs = [(s.text, x) for x in (s.window, s.base, s.surface)] + [(t.button[1], c) for c in t.button[0]] + [(t.result[1], c) for c in t.result[0]]
    for a, b in pairs:
        assert contrast(a, b) >= 4, (a, b, contrast(a, b))


@pytest.mark.parametrize("k", ALL)
def test_fonts_are_really_there(app, k):
    from PySide6.QtGui import QFontDatabase
    t = themes.get(k)
    for f in {t.body, t.display, t.label, getattr(t, "title_font", t.display)}:
        if f.family:
            assert f.family in QFontDatabase.families(), f.family
            assert f.weight in [QFontDatabase.weight(f.family, x) for x in QFontDatabase.styles(f.family)], (f.family, f.weight)


def test_picker_and_settings(win):
    d = ThemePicker("folk", False, win)
    d.show()
    while d.todo:
        QTest.qWait(20)
    got = []
    d.chosen.connect(got.append)
    click(next(c for c in d.cards if c.objectName() == "theme-lcd"))
    assert got == ["lcd"]
    s = Settings(win.store, win.sound, win)
    s.show()
    click(s.boxes["sound"])
    assert win.store.get("sound") is False and not s.boxes["ticks"].isVisible()


def test_theme_change_keeps_the_spin(win):
    win.view.spin()
    win.view.advance(.5, 0)
    a = win.view.wheel.angle
    win.store.set("theme", "clock")
    win._rebuild()
    assert win.view.running and win.view.wheel.angle >= a
    finish(win)
    assert len(win.store.wheel["history"]) == 1


def test_simplified_text(win):
    win.store.set("plain_text", True)
    win._rebuild()
    assert win.go.text() == "Spin" and win.remove.text() == "Remove winner after spin"
    for k in ALL:
        win.store.set("theme", k)
        win._rebuild()
        assert win.theme.title == "Whirligig" and [b.text() for b in win.tabs] == ["Entries", "History"]
    win.store.set("plain_text", False)
    win.store.set("theme", "news")
    win._rebuild()
    assert win.theme.title == "The Daily Whirligig" and win.go.text() == "Go to press"


def test_simplified_text_from_the_picker(win):
    d = ThemePicker("folk", False, win)
    got = []
    d.toned.connect(got.append)
    d.show()
    click(d.simple)
    assert got == [True] and all(c.simple for c in d.cards)
    d.close()


def test_turning_an_entry_off_and_on(win):
    click(win.rows[4].switch)                       # Video games, 3 of 11
    QTest.qWait(150)
    assert [n for _, n in win.view.entries] == ["Movie", "Board game", "Go for a walk", "Cook something", "Early night"]
    assert win.rows[4].odds.text() == "" and win.rows[0].odds.text() == "25%"
    assert Store(win.store.path).wheel["entries"][4]["name"] == "Video games"
    win.store.save()
    assert Store(win.store.path).wheel["entries"][4]["off"] is True
    click(win.rows[4].switch)
    QTest.qWait(150)
    assert len(win.view.entries) == 6 and win.rows[4].odds.text() == "27%"


def test_off_is_not_the_same_as_won(win):
    win.store.wheel["entries"][0]["off"] = True
    win.store.wheel["entries"][1]["out"] = True
    win.store.wheel["entries"][2]["out"] = True
    win._apply()
    click(win.rows[1].switch)                       # puts back just that winner
    assert not win.store.wheel["entries"][1]["out"] and win.store.wheel["entries"][2]["out"]
    win.store.put_back()
    assert win.store.wheel["entries"][0]["off"] and len(win.store.live()) == 5      # stays off


def test_all_turned_off(win):
    for r in win.rows:
        click(r.switch)
    QTest.qWait(150)
    assert not win.go.isEnabled() and win.result.lead.startswith("Turn on")
    win.view.grab()


def test_file_from_0_1_0(tmp_path):
    import json
    f = tmp_path / "w.json"
    f.write_text(json.dumps({"settings": {}, "current": "a", "wheels": [{"id": "a", "name": "Old", "remove": False, "history": [],
                                                                       "entries": [{"name": "x", "weight": 1, "out": False}]}]}))
    assert len(Store(f).live()) == 1


def test_long_list(win):
    win._extend([(f"Name {i}", 1) for i in range(150)])
    win.later.stop()
    win._apply()
    win.grab()
    assert len(win.view.entries) == 156
    win.view.spin()
    finish(win)


def test_no_unscoped_stylesheets(win):
    """One without a selector restyles everything inside it (see the kit's guide, 7.1)."""
    for w in [win, *win.findChildren(QWidget)]:
        s = w.styleSheet().strip()
        assert not s or "{" in s, (w, s)
