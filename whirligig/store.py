"""Saved wheels and settings, in one JSON file under $XDG_DATA_HOME/whirligig.  No Qt."""
from __future__ import annotations

import copy
import json
import os
import random
import time
import uuid
from pathlib import Path

HISTORY = 500
SAMPLE = ("What to do tonight", [("Movie", 2), ("Board game", 2), ("Go for a walk", 1), ("Cook something", 2), ("Video games", 3), ("Early night", 1)])


def data_file() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    return Path(base) / "whirligig" / "whirligig.json"


def entry(name: str, weight: int = 1) -> dict:
    """``off``: switched off by hand.  ``out``: taken off by winning, until everyone's put back."""
    return {"name": name, "weight": int(weight), "off": False, "out": False}


def everything(wheel: dict):
    """Every entry of a wheel and of the wheels inside it."""
    for e in wheel["entries"]:
        yield e
        if e.get("sub"):
            yield from everything(e["sub"])


def on_wheel(e: dict) -> bool:
    return not e["off"] and not e["out"]


class Store:
    def __init__(self, path=None):
        self.path = Path(path) if path else data_file()
        self.data = {"settings": {}, "wheels": [], "current": None}
        self.trouble = ""
        self.rolled = None              # the random theme for this run
        self.trail: list = []           # the entries opened to get to the current wheel; empty at the top
        try:
            got = json.loads(self.path.read_text("utf-8"))
            if not isinstance(got, dict) or not isinstance(got.get("wheels"), list):
                raise ValueError("not a Whirligig file")
            self.data.update(got)
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:          # keep the unreadable file: it's someone's wheels
            self.trouble = str(e)
            try:
                self.path.rename(self.path.with_name(f"{self.path.stem}-unreadable-{int(time.time())}.json"))
            except OSError:
                pass
        for w in self.wheels:                       # files from 0.1.0 have no "off"
            for e in everything(w):
                e.setdefault("off", False)
                self._tidy(e)
        if not self.wheels:
            self.new(SAMPLE[0], SAMPLE[1])

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)

    # ---- settings
    def get(self, key, default=None):
        return self.data["settings"].get(key, default)

    def set(self, key, value) -> None:
        self.data["settings"][key] = value
        self.save()

    # ---- themes
    def look(self) -> str:
        """The theme to show: the wheel's own, or that of the wheel it's in, or this run's random one, or the usual one."""
        own = [e["sub"].get("theme") for e in reversed(self.trail)] + [self.top.get("theme")]
        return next(filter(None, own), None) or (self.get("random") and self.rolled) or self.get("theme", "folk")

    def random_from(self, known) -> list:
        """The themes ticked for the random choice.  All of them until some are unticked."""
        ticked = self.get("random_from")
        return [k for k in known if ticked is None or k in ticked]

    def roll(self, known, rng=random) -> None:
        """Choose this run's random theme: not last time's, if there's another."""
        among = self.random_from(known)
        last = self.get("last_random")
        self.rolled = rng.choice([k for k in among if k != last] or among) if among else None
        if self.rolled:
            self.set("last_random", self.rolled)

    def wear(self, theme) -> None:
        """Give the current wheel its own theme, or with None take it away."""
        if theme:
            self.wheel["theme"] = theme
        else:
            self.wheel.pop("theme", None)
        self.save()

    # ---- wheels
    @property
    def wheels(self) -> list:
        return self.data["wheels"]

    @property
    def wheel(self) -> dict:
        """The one on screen, which may be inside an entry of another."""
        return self.trail[-1]["sub"] if self.trail else self.top

    @property
    def title(self) -> str:
        return (self.trail[-1]["name"].strip() or "this entry") if self.trail else self.top["name"]

    # ---- wheels inside entries
    def open(self, e: dict) -> None:
        if not e.get("sub"):
            e["sub"] = {"id": uuid.uuid4().hex, "remove": False, "entries": [], "history": []}
        self.trail.append(e)
        self.save()

    def back(self) -> dict:
        """Up one.  Returns the entry just left."""
        e = self.trail.pop()
        self._tidy(e)
        self.save()
        return e

    @staticmethod
    def _tidy(e) -> None:
        """A wheel nobody put anything on was a stray click."""
        s = e.get("sub")
        if s is not None and not s["entries"] and not s["history"]:
            del e["sub"]

    def go_to(self, wid) -> bool:
        """Show the wheel with this id, wherever it is."""
        def look(w, trail):
            if w["id"] == wid:
                return trail
            for e in w["entries"]:
                if e.get("sub"):
                    got = look(e["sub"], [*trail, e])
                    if got is not None:
                        return got
            return None
        for w in self.wheels:
            t = look(w, [])
            if t is not None:
                self.data["current"], self.trail = w["id"], t
                return True
        return False

    @property
    def top(self) -> dict:
        return next((w for w in self.wheels if w["id"] == self.data["current"]), self.wheels[0])

    def choose(self, wid) -> None:
        self.trail = []
        self.data["current"] = wid
        self.save()

    def new(self, name: str, entries=()) -> dict:
        w = {"id": uuid.uuid4().hex, "name": name, "remove": False, "entries": [entry(*e) for e in entries], "history": []}
        self.wheels.append(w)
        self.trail = []
        self.data["current"] = w["id"]
        self.save()
        return w

    def duplicate(self) -> dict:
        w = self.top
        n = self.new(w["name"] + " copy")
        if w.get("theme"):
            n["theme"] = w["theme"]
        n["remove"], n["entries"] = w["remove"], copy.deepcopy(w["entries"])
        for e in everything(n):
            e["out"] = False
            if e.get("sub"):
                e["sub"].update(id=uuid.uuid4().hex, history=[])
        self.save()
        return n

    def delete(self) -> None:
        self.wheels.remove(self.top)
        self.trail = []
        if not self.wheels:
            self.new("New wheel")
        self.data["current"] = self.wheels[0]["id"]
        self.save()

    # ---- the current wheel
    def live(self) -> list:
        """Entries still on the wheel."""
        return [e for e in self.wheel["entries"] if on_wheel(e) and e["name"].strip()]

    def won(self, name: str) -> None:
        h = self.wheel["history"]
        h.insert(0, {"name": name, "at": int(time.time())})
        del h[HISTORY:]
        self.save()

    def put_back(self) -> None:
        for e in self.wheel["entries"]:
            e["out"] = False
        self.save()
