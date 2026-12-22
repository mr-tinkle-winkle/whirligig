"""The physics, the odds, the lists and the saving.  No window."""
import json
import random

import pytest

from whirligig.engine import MAX_PEGS, TAU, Wheel
from whirligig.parse import parse_list
from whirligig.store import Store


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
    assert tilted > .3 and w.clicks >= 1
    assert min(slowed) < 3 - .3 * 3000 / 2400       # lost more than plain friction takes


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
