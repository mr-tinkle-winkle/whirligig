"""The wheel's physics.  No Qt.

The wheel is a flywheel with pegs near its rim.  The marker is a bar on a damped torsion spring, pivoted above the
wheel, whose tip reaches in past the pegs.  A peg that meets it pushes it aside until it slips off the tip; the push is
felt by the wheel too, so every peg costs a little energy and the last one can stop the wheel or throw it back.

**Nothing is decided beforehand.**  ``winner()`` reads which slice the marker's tip is over once everything is still.

Why it's fair: with evenly spaced pegs every gap between two pegs is the same as every other, so the wheel is equally
likely to stop in each.  ``set_weights`` gives each slice a whole number of gaps in proportion to its weight.  When the
weights are too many or too awkward for that, pegs stay even but don't line up with the slices, and ``launch`` turns
the ring of pegs by a random part of one gap, which makes the odds match the weights again.

Lengths are in wheel radii, angles in radians, clockwise from the top.
"""
from __future__ import annotations

import math
import random
from functools import reduce

TAU = math.tau
PEG_R = .95             # pegs sit this far out
PIVOT = 1.19            # the marker's pivot is this far above the centre
LENGTH = .295           # of the marker
PEG_SIZE = .016
DT = 1 / 2400
MAX_PEGS, FREE_PEGS = 36, 30

SPRING, MARKER_INERTIA, MARKER_DAMP = .42, .0004, .0062
STIFF, CONTACT_DAMP = 300, .02
DRAG, FRICTION = .13, .3
STOP = .95              # the marker can't swing further than this
STILL_FOR = .35         # seconds at rest before the result counts
_COS_REACH = (PEG_R ** 2 + PIVOT ** 2 - LENGTH ** 2) / (2 * PEG_R * PIVOT)
REACH = math.acos(_COS_REACH)       # a peg further round than this can't touch the marker


class Wheel:
    def __init__(self, weights=(1, 1), rng: "random.Random | None" = None):
        self.rng = rng or random.Random()
        self.angle = self.speed = 0.0           # of the wheel
        self.tilt = self.tilt_speed = 0.0       # of the marker; + means its tip is pushed clockwise
        self.drag = 1.0
        self.held = False                       # a hand is on it: speed is whatever the hand does
        self.still = 0.0
        self.clicks = 0                         # pegs that have slipped past the marker, ever
        self.phase = 0.0                        # how far the pegs are turned from the slices
        self.side: dict = {}
        self.set_weights(weights)

    def set_weights(self, weights) -> None:
        w = [max(1, int(x)) for x in weights] or [1]
        g = reduce(math.gcd, w)
        w = [x // g for x in w]
        total = sum(w)
        self.aligned = total <= MAX_PEGS
        self.pegs = total * math.ceil(10 / total) if self.aligned else FREE_PEGS
        self.spring = SPRING * 14 / self.pegs   # more pegs, softer spring: a spin lasts about as long either way
        self.edges, s = [0.0], 0
        for x in w:
            s += x
            self.edges.append(s / total * TAU)
        self.phase = 0.0 if self.aligned else self.phase
        self.side = {}
        self.still = 0.0

    def launch(self, speed: float) -> None:
        """Let go of the wheel at ``speed`` radians a second."""
        self.held, self.still, self.speed = False, 0.0, speed
        self.drag = self.rng.uniform(.35, 1.85)     # so the same push never means the same slice
        if not self.aligned:
            self.phase = self.rng.uniform(0, TAU / self.pegs)
            self.side = {}

    def push(self) -> None:
        """The button's spin: a random strength."""
        self.launch(self.rng.uniform(13, 24))

    def step(self, n: int = 1) -> None:
        gap, sin, cos, atan2, sqrt = TAU / self.pegs, math.sin, math.cos, math.atan2, math.sqrt
        spring, side, pp = self.spring, self.side, PEG_R * PIVOT
        for _ in range(n):
            on_marker = -spring * self.tilt - MARKER_DAMP * self.tilt_speed
            on_wheel = 0.0
            turned = self.angle + self.phase
            first, last = math.ceil((-REACH - turned) / gap), math.floor((REACH - turned) / gap)
            if side:
                for j in [j for j in side if not first <= j <= last]:
                    del side[j]
                    self.clicks += 1
            for j in range(first, last + 1):
                a = j * gap + turned
                ca = cos(a)
                x, y = PEG_R * sin(a), PIVOT - PEG_R * ca
                r2 = x * x + y * y
                at = atan2(x, y)                        # where the peg is, seen from the pivot
                s = side.get(j)
                if s is None:
                    s = side[j] = 1 if self.tilt >= at else -1
                deep = s * (at - self.tilt) + PEG_SIZE / sqrt(r2)
                if deep > 0:
                    lever = (pp * ca - PEG_R * PEG_R) / r2
                    t = STIFF * deep + CONTACT_DAMP * s * (lever * self.speed - self.tilt_speed)
                    if t > 0:
                        on_marker += s * t
                        on_wheel -= s * t * lever
            self.tilt_speed += on_marker / MARKER_INERTIA * DT
            self.tilt += self.tilt_speed * DT
            if abs(self.tilt) > STOP:
                self.tilt = math.copysign(STOP, self.tilt)
                self.tilt_speed *= -.3
            if self.held:
                self.angle += self.speed * DT
                continue
            v = self.speed + (on_wheel - DRAG * self.drag * self.speed) * DT
            self.speed = 0.0 if abs(v) <= FRICTION * DT else v - math.copysign(FRICTION * DT, v)
            self.angle += self.speed * DT
            self.still = self.still + DT if abs(self.speed) < .02 and abs(self.tilt_speed) < .2 else 0.0

    @property
    def at_rest(self) -> bool:
        return not self.held and self.still >= STILL_FOR

    def winner(self) -> int:
        """The slice under the marker's tip."""
        tip = math.atan2(LENGTH * math.sin(self.tilt), PIVOT - LENGTH * math.cos(self.tilt))
        a = (tip - self.angle) % TAU
        for i in range(len(self.edges) - 2):
            if a < self.edges[i + 1]:
                return i
        return len(self.edges) - 2
