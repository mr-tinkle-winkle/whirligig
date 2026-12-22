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


def card(d, k):
    return next(c for c in d.cards if c.cls.id == k)


def test_picker_and_settings(win):
    d = ThemePicker(win.store, win)
    d.show()
    while d.todo:
        QTest.qWait(20)
    assert d.mode == d.ALL and card(d, "folk").now
    click(card(d, "lcd"))
    assert win.store.look() == "lcd" and not d.isVisible()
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
    d = ThemePicker(win.store, win)
    d.show()
    click(d.simple)
    assert win.store.get("plain_text") is True and all(c.simple for c in d.cards)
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


def inside(win, i=0, names=("Horror", "Comedy", "Heist")):
    click(win.rows[i].inside)
    win._extend([(n, 1) for n in names])
    QTest.qWait(150)


def on_label(win, j):
    """Where slice j's name is, in the view."""
    import math
    from PySide6.QtCore import QPointF
    from whirligig.gui.themes import hub
    v, w = win.view, win.view.wheel
    v.grab()
    while not w.at_rest:
        w.step(24)
    a = w.angle + (w.edges[j] + w.edges[j + 1]) / 2
    r, sq = sum(v._spots[j][:2]) / 2, v._square()
    k, (hx, hy) = sq.width() / 400, hub(w)
    return QPointF(sq.x() + (hx + math.sin(a) * r) * k, sq.y() + (hy - math.cos(a) * r) * k).toPoint()


def test_make_and_leave_an_inside_wheel(win):
    assert not win.crumbs.isVisible() and not win.rows[0].inside.lit
    inside(win)
    assert win.crumbs.isVisible() and win.where.text() == "Movie" and len(win.view.entries) == 3
    click(win.go)
    finish(win)
    won = win.result.name
    assert won in ("Horror", "Comedy", "Heist")
    click(win.up)
    assert not win.crumbs.isVisible() and len(win.view.entries) == 6 and win.rows[0].inside.lit
    assert win.view.links == {0} and not win.store.wheel["history"]
    click(win.rows[0].inside)
    assert win.result.name == won                   # just as it was left
    QTest.keyClick(win, Qt.Key_Escape)
    assert not win.store.trail


def test_clicking_the_name_on_the_wheel(win):
    inside(win)
    win._back()
    click(win.go)
    finish(win)
    result, angle = win.result.name, win.view.wheel.angle
    QTest.mouseClick(win.view, Qt.LeftButton, pos=on_label(win, 1))        # Board game: nothing inside
    QTest.qWait(150)
    assert not win.store.trail
    win._tell, win.view.wheel.angle = ("x", result), angle
    QTest.mouseClick(win.view, Qt.LeftButton, pos=on_label(win, 0))
    assert [e["name"] for e in win.store.trail] == ["Movie"]
    win._back()
    assert win.result.name == result and win.view.wheel.angle == angle


def test_a_flick_that_starts_on_a_link_is_still_a_flick(win):
    inside(win)
    win._back()
    at = on_label(win, 0)
    v = win.view
    QTest.mousePress(v, Qt.LeftButton, pos=at)
    assert not v.wheel.held
    for d in (12, 40, 90, 150):
        QTest.qWait(8)
        QTest.mouseMove(v, at + QPoint(d, 0))
    assert v.wheel.held
    QTest.mouseRelease(v, Qt.LeftButton, pos=at + QPoint(150, 0))
    assert not win.store.trail and v.running


def test_not_during_a_spin(win):
    win.view.spin()
    click(win.rows[0].inside)
    assert not win.store.trail and win.view.running


def test_winner_with_a_wheel_inside_is_still_removed(win):
    win.remove.setChecked(True)
    click(win.go)
    finish(win)
    e = win._loser
    win._open(e)
    assert e["out"]
    win._back()
    assert len(win.view.entries) == 5


def test_unlink_and_undo(win, monkeypatch):
    inside(win)
    monkeypatch.setattr(kit, "ask_confirm", lambda *a, **k: True)
    win._unlink()
    assert not win.store.trail and not win.rows[0].inside.lit
    win._undo()
    assert win.rows[0].inside.lit and len(win.store.wheel["entries"][0]["sub"]["entries"]) == 3


def test_undo_reaches_into_an_inside_wheel(win):
    inside(win)
    click(win.rows[1].gone)
    win._back()
    win._undo()
    assert [e["name"] for e in win.store.trail] == ["Movie"] and len(win.rows) == 3


@pytest.mark.parametrize("k", ALL)
def test_without_marker_and_pegs(win, k):
    win.store.set("marker", False)
    win.store.set("theme", k)
    win._rebuild()
    assert win.view.wheel.smooth
    win.view.spin()
    win.view.grab()
    finish(win)
    w = win.view.wheel
    i = w.winner()
    assert w.edges[i] <= -w.angle % (2 * 3.141592653589793) <= w.edges[i + 1]     # the one at the top
    assert win.view._won and win.result.name == win.on_wheel[i]["name"]
    win.view.grab()


def test_marker_setting(win):
    s = Settings(win.store, win.sound, win)
    s.show()
    click(s.boxes["marker"])
    assert win.store.get("marker") is False


def drag_marker(win, to_degrees, shift=False):
    import math
    from PySide6.QtCore import QPointF
    from PySide6.QtTest import QTest as T
    from whirligig.gui.themes import hub
    v, w = win.view, win.view.wheel
    v.grab()
    while not w.at_rest:
        w.step(24)

    def spot(a):
        sq, (hx, hy) = v._square(), hub(w)
        k = sq.width() / 400
        return QPointF(sq.x() + (hx + math.sin(a) * 190) * k, sq.y() + (hy - math.cos(a) * 190) * k).toPoint()
    start, end = w.mount, math.radians(to_degrees)
    T.mousePress(v, Qt.LeftButton, pos=spot(start))
    assert w.moving
    mods = Qt.ShiftModifier if shift else Qt.NoModifier
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QMouseEvent
    for i in range(1, 13):
        at = QPointF(spot(start + (end - start) * i / 12))
        QApplication.sendEvent(v, QMouseEvent(QEvent.MouseMove, at, v.mapToGlobal(at), Qt.NoButton, Qt.LeftButton, mods))
        v.advance(.03, i)
    T.mouseRelease(v, Qt.LeftButton, pos=spot(end))


def test_marker_moves_in_steps(win):
    import math
    angle, heard = win.view.wheel.angle, []
    win.view.ticked.connect(lambda *_: heard.append(1))
    drag_marker(win, 97)
    w = win.view.wheel
    assert abs(math.degrees(w.mount) - 90) < .01 and len(heard) >= 2
    assert abs(w.angle - angle) < .3 and not win.view.running and not win.store.wheel["history"]
    assert abs(win.store.get("mount") - w.mount) < 1e-9
    click(win.go)
    finish(win)
    tip = (w.mount - w.angle) % (2 * math.pi)
    i = w.winner()
    middle = (w.edges[i] + w.edges[i + 1]) / 2
    off = (tip - middle + math.pi) % (2 * math.pi) - math.pi
    assert abs(off) < middle - w.edges[i] + .2 and win.result.name == win.on_wheel[i]["name"]


def test_marker_goes_anywhere_with_shift(win):
    import math
    drag_marker(win, 97, shift=True)
    assert 94 < math.degrees(win.view.wheel.mount) < 100 and abs(math.degrees(win.view.wheel.mount) - 90) > 3


def test_moving_the_marker_forgets_the_result(win):
    click(win.go)
    finish(win)
    drag_marker(win, 180)
    assert win.result.name == "" and len(win.store.wheel["history"]) == 1


def test_everything_fits_wherever_the_marker_is():
    import math
    from whirligig.engine import Wheel
    from whirligig.gui.themes import hub
    w = Wheel((1, 1))
    for d in range(0, 360, 5):
        w.mount = math.radians(d)
        x, y = hub(w)
        ends = [(x + math.sin(w.mount) * 218, y - math.cos(w.mount) * 218), (x - 177, y - 177), (x + 177, y + 177)]
        assert all(0 <= v <= 400 for e in ends for v in e), (d, ends)


def test_the_picture_waits_for_the_sound(win):
    v = win.view
    v.timer.stop()
    v.sound_delay = .1
    v.spin()
    v.timer.stop()
    for i in range(60):
        v.advance(1 / 60, i / 60)
    w, seen = v.wheel, v.seen()
    assert abs(v._lag - .1) < 1e-9 and 0 < w.angle - seen.angle < abs(w.speed) * .1 * 1.4
    v.wheel.held, v._want = True, w.angle
    v.advance(1 / 60, 2)
    assert v.seen().angle == w.angle                # not while it's in the hand
    w.held = False


def test_command_runs_when_it_wins(win, tmp_path):
    out = tmp_path / "won"
    for r in win.rows:
        click(r.drop)
        QTest.keyClicks(r.command, f'echo "$WHIRLIGIG_ENTRY" >> "{out}"')
        assert r.drop.lit and r.test.isEnabled()
    click(win.go)
    assert not out.exists()
    finish(win)
    for _ in range(100):
        QTest.qWait(20)
        if out.exists() and out.read_text():
            break
    assert out.read_text().strip() == win.result.name
    win.store.save()
    assert "won" in Store(win.store.path).wheel["entries"][0]["run"]


def test_a_failing_command_says_so(win, monkeypatch):
    said = []
    monkeypatch.setattr(kit, "show_message", lambda *a, **k: said.append(a))
    click(win.rows[0].drop)
    QTest.keyClicks(win.rows[0].command, "echo oh no >&2; false")
    click(win.rows[0].test)
    for _ in range(100):
        QTest.qWait(30)
        if said:
            break
    assert "oh no" in said[0][2] and not win.watching.isActive()


def test_command_line_opens_and_closes(win):
    r = win.rows[2]
    assert r.more_line is None and r.height() == 40
    click(r.drop)
    QTest.qWait(30)
    assert r.more_line.isVisible() and r.height() == 82
    click(r.drop)
    QTest.qWait(30)
    assert r.height() == 40


def test_random_theme(win, tmp_path):
    d = ThemePicker(win.store, win)
    d.show()
    click(d.tabs[2])
    click(d.none)
    assert not d.now.isEnabled()
    for k in ("lcd", "mac", "news"):
        click(card(d, k))
    click(card(d, "news"))
    click(d.on)
    d.close()
    assert win.store.get("random_from") == ["mac", "lcd"] and win.store.look() == "folk"      # nothing changes until it's opened again
    seen = []
    for _ in range(4):
        w = Window(Store(win.store.path))
        seen.append(w.theme.id)
        w.close()
    assert set(seen) == {"mac", "lcd"} and all(a != b for a, b in zip(seen, seen[1:]))


def test_pick_one_now_and_back_to_one_theme(win):
    win.store.set("random_from", ["pizza"])
    d = ThemePicker(win.store, win)
    d.show()
    click(d.tabs[2])
    click(d.now)
    assert win.store.look() == "pizza" and win.store.get("random")
    d = ThemePicker(win.store, win)
    d.show()
    assert d.mode == d.RANDOM
    click(d.tabs[0])
    assert card(d, "pizza").now
    click(card(d, "glass"))
    assert win.store.look() == "glass" and not win.store.get("random")


def test_a_wheel_with_its_own_theme(win):
    d = ThemePicker(win.store, win)
    d.show()
    click(d.tabs[1])
    assert not d.off.isVisible()
    click(card(d, "casino"))
    win._rebuild()
    assert win.theme.id == "casino" and win.store.get("theme", "folk") == "folk"
    click(win.go)
    finish(win)
    won = win.result.name
    first = win.store.top["id"]
    win._leave()
    win.store.new("Plain one", [("a", 1), ("b", 1)])
    win._arrive()
    assert win.theme.id == "folk" and win.go.text() == "Catch the wind"
    win._switch(0)
    assert win.store.top["id"] == first and win.theme.id == "casino" and (win.result.lead, win.result.name) == ("The house calls", won)
    d = ThemePicker(win.store, win)
    d.show()
    assert d.mode == d.ONE and card(d, "casino").now
    click(d.off)
    assert win.store.look() == "folk"


def test_themes_of_inside_wheels(win):
    win.store.wear("casino")
    win._rebuild()
    inside(win)
    assert win.theme.id == "casino"                 # from the wheel it's in
    win.store.wear("lcd")
    win._rebuild()
    assert win.theme.id == "lcd" and len(win.view.entries) == 3
    click(win.up)
    assert win.theme.id == "casino" and len(win.view.entries) == 6
    click(win.rows[0].inside)
    QTest.qWait(50)
    assert win.theme.id == "lcd" and win.crumbs.isVisible()
    n = win.store.duplicate()
    assert n["theme"] == "casino" and n["entries"][0]["sub"]["theme"] == "lcd"


def test_unknown_theme_in_the_file(win):
    win.store.wear("gone")
    win._rebuild()
    assert win.theme.id == "folk" and not win._dressed_wrong()
