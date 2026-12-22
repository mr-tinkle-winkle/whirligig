"""Makes whirligig/sounds/<theme>/{tick1,tick2,tick3,win}.wav.  Standard library only:  python tools/make_sounds.py"""
import array
import math
import random
import wave
from pathlib import Path

RATE = 22050
OUT = Path(__file__).resolve().parent.parent / "whirligig" / "sounds"
#  theme     tick: wave, Hz, seconds, noise     win: wave, notes, seconds between
SETS = {
    "show":   (("square", 900, .03, .25), ("square", (523, 659, 784, 1047, 784, 1047), .11)),
    "mac":    (("square", 1500, .012, .18), ("square", (660, 660, 880), .12)),
    "casino": (("triangle", 2100, .03, .5), ("triangle", (784, 988, 1175, 1568), .13)),
    "folk":   (("sine", 520, .045, .9), ("sine", (587, 740, 880, 740, 1175), .14)),
    "vinyl":  (("sine", 180, .05, 1.4), ("saw", (220, 277, 330, 415, 554), .12)),
    "clock":  (("triangle", 3200, .018, 1), ("triangle", (1047, 1319, 1568, 2093), .18)),
    "news":   (("square", 420, .02, 1.1), ("triangle", (392, 392, 523, 659), .14)),
    "lcd":    (("square", 620, .025, 0), ("square", (784, 988, 1175, 1568, 1976), .08)),
    "pizza":  (("sine", 340, .04, 1), ("triangle", (659, 784, 880, 1047, 880, 1047), .12)),
    "glass":  (("sine", 1250, .12, .1), ("sine", (523, 784, 1047, 1319, 1568), .24)),
    "plain":  (("sine", 800, .025, .6), ("sine", (660, 880), .14)),
}


def osc(kind, phase, f):
    """One sample, built from only the harmonics that fit, so high square waves don't whistle."""
    if kind == "sine":
        return math.sin(phase)
    top = int(RATE * .45 / f)
    if kind == "saw":
        return .6 * sum(math.sin(phase * k) / k for k in range(1, min(top, 14) + 1))
    odd = range(1, min(top, 15) + 1, 2)
    if kind == "square":
        return .5 * 1.27 * sum(math.sin(phase * k) / k for k in odd)
    return .81 * sum((-1) ** (k // 2) * math.sin(phase * k) / k ** 2 for k in odd)


def tick(kind, f, dur, noise, seed):
    r = random.Random(seed)
    f *= (.96, 1, 1.04)[seed]
    n, phase, out = int(RATE * (dur + .03)), 0.0, []
    for i in range(n):
        t = i / RATE
        now = max(f * .6, f * .6 ** (t / dur))
        phase += math.tau * now / RATE
        body = osc(kind, phase, now) * math.exp(-t / dur * 5)
        hiss = (r.random() * 2 - 1) * max(0, 1 - t / .03) ** 3 * noise
        out.append((body + hiss) * min(1, i / 6) * min(1, (n - i) / 40))
    return out


def win(kind, notes, gap):
    ring = gap * 3.2
    n = int(RATE * (gap * (len(notes) - 1) + ring))
    out = [0.0] * n
    for j, f in enumerate(notes):
        start, phase = int(j * gap * RATE), 0.0
        for i in range(int(ring * RATE)):
            if start + i >= n:
                break
            t = i / RATE
            phase += math.tau * f / RATE
            out[start + i] += osc(kind, phase, f) * min(1, t / .008) * math.exp(-t / ring * 5) * min(1, (ring - t) / .02)
    return out


def save(path, x, peak):
    k = peak * 32767 / max(map(abs, x))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        w.writeframes(array.array("h", [int(v * k) for v in x]).tobytes())


if __name__ == "__main__":
    for name, (t, w) in SETS.items():
        for i in range(3):
            save(OUT / name / f"tick{i + 1}.wav", tick(*t, i), .42)
        save(OUT / name / "win.wav", win(*w), .5 if w[0] in ("square", "saw") else .7)
    print("made", sum(1 for _ in OUT.rglob("*.wav")), "sounds")
