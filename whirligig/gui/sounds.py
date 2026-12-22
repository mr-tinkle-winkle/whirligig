"""Sound.  ``mixer.py`` (from Saltus) plays it in a process of its own through pw-play: Qt's audio classes have
been silent on NixOS where pw-play works."""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QSocketNotifier, Signal

HERE = Path(__file__).resolve().parent.parent
DIR = HERE / "sounds"


class Sound(QObject):
    changed = Signal()

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store, self.theme, self.proc = store, "plain", None
        self.status, self._buf, self._awake, self._last = "starting", b"", False, 0
        self.refresh()
        if os.environ.get("WHIRLIGIG_SOUND") == "off":
            self.status = "off WHIRLIGIG_SOUND=off is set"
            return
        try:
            self.proc = subprocess.Popen([sys.executable, "-I", str(HERE / "mixer.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        except OSError as e:
            self.status = f"off {e}"
            return
        for f in (self.proc.stdin, self.proc.stdout):
            os.set_blocking(f.fileno(), False)
        self._hear = QSocketNotifier(self.proc.stdout.fileno(), QSocketNotifier.Read, self)
        self._hear.activated.connect(self._heard)

    def _heard(self, *_) -> None:
        got = self.proc.stdout.read() if self.proc else b""
        if not got:
            self._hear.setEnabled(False)
            self.status = "off the sound engine stopped"
        else:
            *lines, self._buf = (self._buf + got).split(b"\n")
            if not lines:
                return
            self.status = lines[-1].decode(errors="replace")
        self.changed.emit()

    def _send(self, *c) -> None:
        if self.proc is not None:
            try:
                os.write(self.proc.stdin.fileno(), (json.dumps(c) + "\n").encode())
            except OSError:             # it's gone, or so far behind that the sound would be late anyway
                pass

    def refresh(self) -> None:
        g = self.store.get
        self.on, self.ticks, self.fanfare = bool(g("sound", True)), bool(g("ticks", True)), bool(g("fanfare", True))
        self.volume = g("volume", 70) / 100
        self._send("awake", bool(self._awake and self.on))

    def use(self, theme_id: str) -> None:
        self.theme = theme_id if (DIR / theme_id).is_dir() else "plain"
        for f in (DIR / self.theme).glob("*.wav"):
            self._send("load", str(f))

    def awake(self, on: bool) -> None:
        """Keep the stream open while the app is in front, so the first click isn't late."""
        self._awake = on
        self._send("awake", bool(on and self.on))

    def describe(self) -> str:
        if self.status.startswith("off"):
            return f"Sound isn't working: {self.status[4:]}."
        return f"Playing through {self.status[3:]}." if self.status.startswith("on ") else ""

    def _play(self, name, gain, after=0.0) -> None:
        if self.on and self.volume > 0:
            self._send("play", str(DIR / self.theme / f"{name}.wav"), round(self.volume * gain, 3), False, round(after, 4))

    def tick(self, speed: float, after: float = 0.0) -> None:
        """A peg struck the marker.  Softer when they come fast, or they'd add up to a roar."""
        if self.ticks:
            self._last = random.choice([i for i in (1, 2, 3) if i != self._last])
            self._play(f"tick{self._last}", 1 / (1 + abs(speed) * .07), after)

    def win(self) -> None:
        if self.fanfare:
            self._play("win", .9)

    def close(self) -> None:
        if self.proc is not None:
            self._hear.setEnabled(False)
            p, self.proc = self.proc, None
            p.stdin.close()
            try:
                p.wait(1)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            p.stdout.close()
