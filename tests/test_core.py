"""The physics, the odds, the lists and the saving.  No window."""
import json
import random

import pytest

from whirligig.engine import MAX_PEGS, TAU, Wheel
from whirligig.parse import parse_list
from whirligig.store import Store, entry, everything


def spin(w, limit=40):
    w.push()
    for _ in range(int(limit * 100)):
        w.step(24)
        if w.at_rest:
            return w.winner()
    raise AssertionError("it never stopped")


def far_off(counts, weights) -> float:
    """Chi squared against what the weights promise."""
    n, total = sum(counts), sum(weights)
    return sum((c - n * w / total) ** 2 / (n * w / total) for c, w in zip(counts, weights))


@pytest.mark.parametrize("weights, limit", [((1, 2, 3, 4, 2, 2), 20.5), ((7, 11, 13, 29), 16.3)])      # the second doesn't line up with its pegs
def test_odds_match_weights(weights, limit):
    counts = [0] * len(weights)
    for seed in range(300):
        w = Wheel(weights, random.Random(seed))
        w.angle = .1                        # always from the same place: the hard case
        counts[spin(w)] += 1
    assert far_off(counts, weights) < limit, counts            # 1 in 1000


@pytest.mark.parametrize("weights", [(1, 1), (1,) * MAX_PEGS, (1,) * 200, (99, 1), (5, 5, 5)])
def test_every_wheel_stops(weights):
    w = Wheel(weights, random.Random(2))
    for _ in range(4):
        assert 0 <= spin(w) < len(weights)
        assert abs(w.tilt) < .8


@pytest.mark.parametrize("weights, limit", [((1, 2, 3, 4, 2, 2), 20.5), ((7, 11, 13, 29), 16.3)])
def test_smooth_odds(weights, limit):
    counts = [0] * len(weights)
    for seed in range(300):
        w = Wheel(weights, random.Random(seed))
        w.set_smooth(True)
        w.angle = .1
        counts[spin(w)] += 1
        assert w.tilt == 0 and w.hits
    assert far_off(counts, weights) < limit, counts


@pytest.mark.parametrize("mount", [1.3, 3.14159])
def test_odds_wherever_the_marker_is(mount):
    weights, counts = (1, 2, 3, 4, 2, 2), [0] * 6
    for seed in range(300):
        w = Wheel(weights, random.Random(seed))
        w.mount, w.angle = mount, .1
        counts[spin(w)] += 1
    assert far_off(counts, weights) < 20.5, counts


def test_wheels_inside_entries(tmp_path):
    s = Store(tmp_path / "w.json")
    movie = s.wheel["entries"][0]
    s.open(movie)
    s.wheel["entries"] += [entry("Horror", 2), entry("Comedy")]
    s.won("Horror")
    horror = s.wheel["entries"][0]
    s.open(horror)
    s.wheel["entries"].append(entry("Old"))
    deep = s.wheel["id"]
    s.save()
    t = Store(s.path)
    assert not t.trail and t.go_to(deep) and [e["name"] for e in t.trail] == ["Movie", "Horror"] and t.title == "Horror"
    n = t.duplicate()
    ids = [e["sub"]["id"] for w in t.wheels for e in everything(w) if e.get("sub")]
    assert len(ids) == len(set(ids)) == 4 and n["entries"][0]["sub"]["history"] == []
    assert s.back() is horror and s.back() is movie and not s.trail


def test_an_empty_inside_wheel_is_forgotten(tmp_path):
    s = Store(tmp_path / "w.json")
    s.open(s.wheel["entries"][0])
    assert "sub" not in s.back()
    s.open(s.wheel["entries"][0])           # closed without going back
    assert not Store(s.path).wheel["entries"][0].get("sub")


def test_equal_weights_reduce():
    assert Wheel((5, 5, 5)).edges == Wheel((1, 1, 1)).edges


def test_pegs_push_the_marker_and_the_marker_pushes_back():
    w = Wheel((1,) * 12)
    w.launch(3)
    w.drag = 0
    tilted, slowed = 0, []
    for _ in range(3000):
        w.step()
        tilted = max(tilted, w.tilt)
        slowed.append(w.speed)
    assert tilted > .3 and w.hits
    assert min(slowed) < 3 - .3 * 3000 / 2400       # lost more than plain friction takes


@pytest.mark.parametrize("weights", [(2, 2, 1, 2, 3, 1), (1,) * 36, (7, 11, 13, 29)])
def test_one_click_per_peg_as_it_reaches_the_marker(weights):
    """Not once it has slipped past, 9 degrees later."""
    import math
    w = Wheel(weights, random.Random(4))
    w.push()
    gap, start = TAU / w.pegs, w.angle
    while not w.at_rest:
        n = len(w.hits)
        w.step()
        if len(w.hits) > n:
            assert abs((w.angle + w.phase + gap / 2) % gap - gap / 2) < math.radians(1.3)
    assert abs(len(w.hits) - (w.angle - start) / gap) <= 2


def test_commands(tmp_path):
    import time
    from whirligig.commands import Commands, clean_env
    c, out = Commands(), tmp_path / "out"
    assert c.run(f'echo "$WHIRLIGIG_WHEEL:$WHIRLIGIG_ENTRY" > "{out}"', "Pizza & \"pie\"", "Lunch") == ""
    c.run("echo nope >&2; exit 3", "", "")
    bad = []
    for _ in range(100):
        bad += c.check()
        if not c.going:
            break
        time.sleep(.05)
    assert out.read_text() == 'Lunch:Pizza & "pie"\n' and bad == [("echo nope >&2; exit 3", "nope")]
    e = clean_env({"QT_PLUGIN_PATH": "/nix/store/x/lib:/run/current-system/sw/lib", "QML2_IMPORT_PATH": "/nix/store/y", "HOME": "/h"})
    assert e == {"QT_PLUGIN_PATH": "/run/current-system/sw/lib", "HOME": "/h"}


def test_mixer_can_wait():
    import array
    from whirligig.mixer import BLOCK, Mixer
    m = Mixer(print)
    m.voices = [[array.array("h", [1000] * 100), -(BLOCK + 50), 1.0, False, False]]
    x = array.array("h", m.block() + m.block())[::2]
    assert x.index(1000) == BLOCK + 50 and sum(v == 1000 for v in x) == 100 and not m.voices


def test_it_can_be_thrown_back():
    back = 0
    for seed in range(60):
        w = Wheel((1,) * 14, random.Random(seed))
        w.push()
        while not w.at_rest:
            w.step(24)
            back += w.speed < -.05
    assert back


def test_winner_reads_the_tip():
    w = Wheel((1, 1, 1, 1))
    for i in range(4):
        w.angle = -(i + .5) * TAU / 4
        assert w.winner() == i


@pytest.mark.parametrize("text, want", [
    ("Pizza x3\nTacos, 2\n- Subs\n2. Soup | 4", [("Pizza", 3), ("Tacos", 2), ("Subs", 1), ("Soup", 4)]),
    ("a, b, c x2", [("a", 1), ("b", 1), ("c", 2)]),
    ("Pizza, 3", [("Pizza", 3)]),
    ("3x Subs\nHalo 3\nGTA 5", [("Subs", 3), ("Halo 3", 1), ("GTA 5", 1)]),
    ("[ ] Milk\n\n  \n* Eggs: 0", [("Milk", 1), ("Eggs", 1)]),
    ("Name\t7\nBig x5000", [("Name", 7), ("Big", 99)]),
    ("Max\nLinux", [("Max", 1), ("Linux", 1)]),
    ("", []),
])
def test_paste(text, want):
    assert parse_list(text) == want


def test_store_keeps_everything(tmp_path):
    f = tmp_path / "deep" / "w.json"
    s = Store(f)
    s.new("Lunch", [("Pizza", 3)])
    s.won("Pizza")
    s.set("theme", "lcd")
    t = Store(f)
    assert t.wheel["name"] == "Lunch" and t.wheel["entries"][0]["weight"] == 3
    assert t.wheel["history"][0]["name"] == "Pizza" and t.get("theme") == "lcd" and len(t.wheels) == 2
    t.delete()
    t.delete()
    assert len(t.wheels) == 1               # never none


def test_a_damaged_file_is_kept(tmp_path):
    f = tmp_path / "w.json"
    f.write_text("{oops")
    s = Store(f)
    assert s.trouble and s.wheels
    assert [p.read_text() for p in tmp_path.glob("*unreadable*")] == ["{oops"]
    assert json.loads(f.read_text())["wheels"]
