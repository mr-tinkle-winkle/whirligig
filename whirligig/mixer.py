"""Whirligig's sound engine (from Saltus), run as its own process so drawing can't make it stutter.

It mixes every sound into one stream and feeds that to ``pw-play`` (or paplay, aplay), the same route Jeeves
and Afterglow use.  One open stream means a click is heard in a few hundredths of a second; starting a player
per click takes far longer.  Standard library only: it's started by file path, outside the package.

In  (a JSON list per line): ["load", path] ["play", path, gain, solo?, seconds from now?] ["bed", path, gain] ["level", gain] ["unbed"]
                            ["awake", bool] ["quit"]
Out (a line each):          "on <player>"   "off <why>"
"""
import array
import fcntl
import json
import os
import queue
import select
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave

RATE, BLOCK = 44100, 256
PIPE = 4096                     # what may wait in the pipe: 23 ms.  This is most of the delay, so keep it small
PLAYERS = [
    ("pw-play", ["--raw", "--format", "s16", "--rate", str(RATE), "--channels", "2", "--latency", "10ms",
                 "-P", '{ application.name = "Whirligig" node.name = "whirligig" media.name = "Whirligig" }', "-"]),
    ("paplay", ["--raw", "--format=s16le", f"--rate={RATE}", "--channels=2", "--latency-msec=30", "--client-name=Whirligig", "--stream-name=Whirligig"]),
    ("aplay", ["-q", "-t", "raw", "-f", "S16_LE", "-r", str(RATE), "-c", "2", "--buffer-time=40000", "-"]),
]


def read(path):
    with wave.open(path, "rb") as w:
        n, rate = w.getnchannels(), w.getframerate()
        x = array.array("h", w.readframes(w.getnframes()))
    if n == 2:
        x = x[::2]
    if rate * 2 == RATE:
        y = array.array("h", bytes(len(x) * 4))
        y[::2] = x
        y[1::2] = array.array("h", ((a + b) // 2 for a, b in zip(x, x[1:] + x[:1])))     # wraps, so loops stay seamless
        x = y
    return x


class Mixer:
    def __init__(self, say):
        self.say, self.q = say, queue.Queue()
        self.voices, self.bed, self.bed_at, self.bed_gain, self.bed_want = [], None, 0, 0.0, 0.0
        self.cache = {}
        self.proc, self.fd, self.err, self.which = None, -1, None, 0
        self.awake, self.quiet, self.told, self.failed_at = False, time.monotonic(), None, -99.0
        self.fed = 0

    # ---- commands (called from the reading thread, so a slow load never holds up the sound)
    def command(self, c):
        if c[0] in ("load", "play", "bed"):
            try:
                key = (c[1], os.stat(c[1]).st_mtime_ns)
                if key not in self.cache:
                    if len(self.cache) > 160:
                        self.cache.pop(next(iter(self.cache)))
                    self.cache[key] = read(c[1])
                self.q.put((c[0], self.cache[key], c[2] if len(c) > 2 else 1.0, time.monotonic(), len(c) > 3 and c[3], c[4] if len(c) > 4 else 0.0))
            except (OSError, EOFError, wave.Error) as e:
                print(f"whirligig: can't read {c[1]}: {e}", file=sys.stderr)
        else:
            self.q.put(tuple(c))

    def _do(self, c):
        if c[0] == "play":
            if time.monotonic() - c[3] < .6:            # don't let sounds from a stuck moment all come out at once
                if c[4]:
                    for v in self.voices:
                        v[4] = v[3]                       # two notes at once would beat against each other
                self.voices = self.voices[-11:] + [[c[1], -int(max(0.0, c[5] - (time.monotonic() - c[3])) * RATE), c[2], c[4], False]]
        elif c[0] == "bed":
            self.bed, self.bed_at, self.bed_gain, self.bed_want = c[1], 0, c[2], c[2]
        elif c[0] == "level":
            self.bed_want = c[1]
        elif c[0] == "unbed":
            self.bed_want, self.bed_gain = -1.0, self.bed_gain     # fades out, then goes
        elif c[0] == "awake":
            self.awake = c[1]
        return c[0] != "quit"

    @property
    def busy(self):
        return bool(self.voices) or self.bed is not None

    # ---- the player
    def _open(self):
        found = [(n, a) for n, a in PLAYERS if shutil.which(n)]
        if not found:
            return self._fail("no audio player (pw-play, paplay or aplay) was found")
        if self.which >= len(found):
            self.which = 0
            return self._fail(self.why or "every audio player failed")
        self.name, args = found[self.which]
        self.err = tempfile.TemporaryFile()
        try:
            self.proc = subprocess.Popen([self.name, *args], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=self.err)
        except OSError as e:
            self.why, self.which, self.proc = f"{self.name}: {e}", self.which + 1, None
            return self._open()
        self.fd, self.fed = self.proc.stdin.fileno(), 0
        try:
            fcntl.fcntl(self.fd, 1031, PIPE)            # F_SETPIPE_SZ
        except OSError:
            pass
        os.set_blocking(self.fd, False)
        return True

    why = ""

    def _fail(self, why):
        self.failed_at, self.voices = time.monotonic(), []
        self._tell("off " + why)
        return False

    def _tell(self, s):
        if s != self.told:
            self.told = s
            self.say(s)

    def _close(self):
        if self.proc:
            try:
                self.proc.stdin.close()
            except OSError:
                pass
            p, self.proc = self.proc, None
            try:
                p.wait(.3)
            except subprocess.TimeoutExpired:
                p.terminate()
                threading.Thread(target=p.wait, daemon=True).start()

    def _died(self):
        self.err.seek(0)
        last = self.err.read().decode(errors="replace").strip().splitlines()[-1:]
        self.why = f"{self.name} stopped" + (f": {last[0]}" if last else "")
        self._close()
        self.which = self.which + 1 if self.fed < RATE * 4 else 0     # worked for a while: the sound server restarted, so try it again

    def _write(self, data):
        waited = 0.0
        while data:
            if not select.select([], [self.fd], [], .25)[1]:
                if self.proc.poll() is not None:
                    self._died()
                    return
                waited += .25
                if waited >= 1.5:
                    self._tell(f"off {self.name} is open but isn't playing (is there an output device?)")
                    self.voices = []
                if not self.q.empty() and waited >= .5:
                    return                                # still listening for "quit"
                continue
            try:
                n = os.write(self.fd, data)
            except BlockingIOError:
                continue
            except OSError:
                self.proc.wait()
                self._died()
                return
            self.fed += n
            data = data[n:]
        if self.fed > 65536 * 1.2:                        # more than any buffer: something is really taking it
            self._tell("on " + self.name)

    # ---- the sound
    def block(self):
        out, keep = None, []
        for v in self.voices:
            if v[1] <= -BLOCK:                              # not yet
                v[1] += BLOCK
                keep.append(v)
                continue
            s, g = v[0][max(0, v[1]):v[1] + BLOCK], v[2]
            if v[1] < 0:
                s = array.array("h", bytes(-2 * v[1])) + s
            v[1] += BLOCK
            if v[1] < len(v[0]):
                keep.append(v)
            if len(s) < BLOCK:
                s.extend([0] * (BLOCK - len(s)))
            if v[4]:
                keep = [k for k in keep if k is not v]
                s = [x * (BLOCK - i) / BLOCK for i, x in enumerate(s)]
            out = [x * g for x in s] if out is None else [o + x * g for o, x in zip(out, s)]
        self.voices = keep
        if self.bed is not None:
            s = self.bed[self.bed_at:self.bed_at + BLOCK]
            self.bed_at += BLOCK
            if len(s) < BLOCK:
                self.bed_at = BLOCK - len(s)
                s.extend(self.bed[:self.bed_at])
            a = self.bed_gain
            self.bed_gain += max(-.02, min(.02, max(0.0, self.bed_want) - a))
            d = (self.bed_gain - a) / BLOCK
            out = [x * (a + d * i) for i, x in enumerate(s)] if out is None else [o + x * (a + d * i) for i, (o, x) in enumerate(zip(out, s))]
            if self.bed_want < 0 and self.bed_gain <= 0:
                self.bed = None
        if out is None:
            return bytes(BLOCK * 4)
        mono = array.array("h", [max(-32767, min(32767, int(x))) for x in out])
        st = array.array("h", bytes(BLOCK * 4))
        st[::2] = st[1::2] = mono
        return st.tobytes()

    def run(self):
        while True:
            wait = self.proc is None and not (self.busy or self.awake and time.monotonic() - self.failed_at > 3)
            try:
                while self._do(self.q.get(timeout=3 if self.awake else None) if wait else self.q.get_nowait()):
                    wait = False
                self._close()
                return
            except queue.Empty:
                pass
            if self.busy:
                self.quiet = time.monotonic()
            if self.proc is None:
                if (self.busy or self.awake) and time.monotonic() - self.failed_at > 3:
                    self._open()
                else:
                    self.voices = []
                    self.bed = None if self.bed_want < 0 else self.bed
                    time.sleep(.02)
                continue
            if not self.awake and time.monotonic() - self.quiet > 4:
                self._close()                             # nobody is looking: let the sound card sleep
                continue
            self._write(self.block())


def main():
    def say(s):
        try:
            print(s, flush=True)
        except OSError:
            pass
    m = Mixer(say)

    def listen():
        for line in sys.stdin:
            try:
                m.command(json.loads(line))
            except ValueError:
                pass
        m.q.put(("quit",))                                # Whirligig has gone
    threading.Thread(target=listen, daemon=True).start()
    m.run()


if __name__ == "__main__":
    main()
