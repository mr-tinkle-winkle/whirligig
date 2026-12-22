"""Saved wheels and settings, in one JSON file under $XDG_DATA_HOME/whirligig.  No Qt."""
from __future__ import annotations

import json
import os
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


def on_wheel(e: dict) -> bool:
    return not e["off"] and not e["out"]


class Store:
    def __init__(self, path=None):
        self.path = Path(path) if path else data_file()
        self.data = {"settings": {}, "wheels": [], "current": None}
        self.trouble = ""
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
            for e in w["entries"]:
                e.setdefault("off", False)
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

    # ---- wheels
    @property
    def wheels(self) -> list:
        return self.data["wheels"]

    @property
    def wheel(self) -> dict:
        return next((w for w in self.wheels if w["id"] == self.data["current"]), self.wheels[0])

    def choose(self, wid) -> None:
        self.data["current"] = wid
        self.save()

    def new(self, name: str, entries=()) -> dict:
        w = {"id": uuid.uuid4().hex, "name": name, "remove": False, "entries": [entry(*e) for e in entries], "history": []}
        self.wheels.append(w)
        self.data["current"] = w["id"]
        self.save()
        return w

    def duplicate(self) -> dict:
        w = self.wheel
        n = self.new(w["name"] + " copy", [(e["name"], e["weight"]) for e in w["entries"]])
        n["remove"] = w["remove"]
        for new, old in zip(n["entries"], w["entries"]):
            new["off"] = old["off"]
        self.save()
        return n

    def delete(self) -> None:
        self.wheels.remove(self.wheel)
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
