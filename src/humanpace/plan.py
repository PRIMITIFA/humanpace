"""Pure planning functions: no browser, no sleeping, fully testable.

A plan is a list of small steps. The sync and async drivers in ``driver.py``
just walk a plan and call Playwright, so both share the exact same behaviour.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import List, Tuple

Point = Tuple[float, float]


# --------------------------------------------------------------------------- mouse


@dataclass(frozen=True)
class MoveStep:
    x: float
    y: float
    delay: float  # seconds to wait before this move


def smootherstep(t: float) -> float:
    """Ease in and out (zero velocity and acceleration at both ends)."""
    t = min(1.0, max(0.0, t))
    return t * t * t * (t * (t * 6 - 15) + 10)


def _bezier(p0: Point, p1: Point, p2: Point, p3: Point, t: float) -> Point:
    u = 1 - t
    a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
    return (
        a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
        a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1],
    )


def move_duration(distance: float, target_width: float = 40.0, speed: float = 1.0) -> float:
    """Fitts-law style: farther and smaller targets take longer."""
    seconds = 0.15 + 0.12 * math.log2(distance / max(target_width, 4.0) + 1)
    return seconds / max(speed, 0.01)


def _curve(
    start: Point, end: Point, rng: random.Random, duration: float, curviness: float
) -> List[MoveStep]:
    dx, dy = end[0] - start[0], end[1] - start[1]
    dist = math.hypot(dx, dy)
    if dist < 1:
        return [MoveStep(end[0], end[1], 0.0)]
    nx, ny = -dy / dist, dx / dist  # unit normal
    off1 = rng.gauss(0, dist * 0.08 * curviness)
    off2 = rng.gauss(0, dist * 0.08 * curviness)
    p1 = (start[0] + dx * 0.3 + nx * off1, start[1] + dy * 0.3 + ny * off1)
    p2 = (start[0] + dx * 0.7 + nx * off2, start[1] + dy * 0.7 + ny * off2)
    n = max(8, int(duration * 80))
    delay = duration / n
    steps: List[MoveStep] = []
    for i in range(1, n + 1):
        u = i / n
        x, y = _bezier(start, p1, p2, end, smootherstep(u))
        if i < n:  # a little hand tremor, fading out near the target
            tremor = math.sin(math.pi * u) * 0.6
            x += rng.gauss(0, tremor)
            y += rng.gauss(0, tremor)
        steps.append(MoveStep(round(x, 2), round(y, 2), delay * rng.uniform(0.8, 1.2)))
    steps[-1] = MoveStep(end[0], end[1], steps[-1].delay)  # always land exactly
    return steps


def mouse_path(
    start: Point,
    end: Point,
    rng: random.Random,
    *,
    speed: float = 1.0,
    target_width: float = 40.0,
    overshoot: bool = True,
    curviness: float = 1.0,
) -> List[MoveStep]:
    """Plan a curved, eased path from ``start`` to ``end``.

    Long moves sometimes overshoot the target a little and come back, like a
    real hand. The last step is always exactly ``end``.
    """
    dist = math.hypot(end[0] - start[0], end[1] - start[1])
    duration = move_duration(dist, target_width, speed)
    if overshoot and dist > 250 and rng.random() < 0.5:
        k = rng.uniform(0.02, 0.06)
        over = (
            end[0] + (end[0] - start[0]) * k,
            end[1] + (end[1] - start[1]) * k,
        )
        first = _curve(start, over, rng, duration, curviness)
        back = _curve(over, end, rng, rng.uniform(0.12, 0.25) / max(speed, 0.01), 0.3)
        return first + back
    return _curve(start, end, rng, duration, curviness)


def click_point(box: dict, rng: random.Random) -> Point:
    """A random point inside an element box, biased toward the middle.

    ``box`` is Playwright's ``bounding_box()`` dict (x, y, width, height).
    """
    w, h = box["width"], box["height"]
    px = min(max(rng.gauss(0.5, 0.15), 0.12), 0.88)
    py = min(max(rng.gauss(0.5, 0.15), 0.2), 0.8)
    return (round(box["x"] + w * px, 2), round(box["y"] + h * py, 2))


# --------------------------------------------------------------------------- typing


@dataclass(frozen=True)
class KeyStep:
    kind: str  # "key" (type this text) or "backspace"
    text: str
    delay: float  # seconds to wait before this key


_LAYOUTS = {
    "qwerty": (["qwertyuiop", "asdfghjkl", "zxcvbnm"], set("qwertasdfgzxcvb12345`")),
    "qwertz": (["qwertzuiop", "asdfghjkl", "yxcvbnm"], set("qwertasdfgyxcvb12345`")),
    "azerty": (["azertyuiop", "qsdfghjklm", "wxcvbn"], set("azertqsdfgwxcvb12345`")),
    "dvorak": (["pyfgcrl", "aoeuidhtns", "qjkxbmwvz"], set("pyfgcaoeuiqjkxb12345`")),
}


def _build_neighbors(rows: list[str]) -> dict[str, list[str]]:
    neighbors: dict[str, list[str]] = {}
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            near = []
            if c > 0:
                near.append(row[c - 1])
            if c < len(row) - 1:
                near.append(row[c + 1])
            for rr in (r - 1, r + 1):
                if 0 <= rr < len(rows):
                    near += [k for k in rows[rr][max(0, c - 1) : c + 1] if k]
            neighbors[ch] = near
    return neighbors


_NEIGHBOR_TABLES = {name: _build_neighbors(rows) for name, (rows, _) in _LAYOUTS.items()}
_NEIGHBORS = _NEIGHBOR_TABLES["qwerty"]
_LEFT = _LAYOUTS["qwerty"][1]


def _hand(ch: str, layout: str = "qwerty") -> str:
    left = _LAYOUTS.get(layout.lower(), _LAYOUTS["qwerty"])[1]
    return "L" if ch.lower() in left else "R"


def _key_delay(prev: str, ch: str, rng: random.Random, base: float) -> float:
    sigma = 0.35
    d = rng.lognormvariate(math.log(base) - sigma * sigma / 2, sigma)
    if prev:
        if prev.lower() == ch.lower():
            d *= 1.25  # same finger twice in a row
        elif prev.isalpha() and ch.isalpha() and _hand(prev) != _hand(ch):
            d *= 0.85  # hands alternate: faster
    if ch.isupper():
        d *= 1.2  # shift
    if not ch.isalnum() and ch != " ":
        d *= 1.3  # symbols are slower
    return max(d, 0.02)


def _boundary_pause(prev: str, rng: random.Random) -> float:
    if prev == " " and rng.random() < 0.08:
        return rng.uniform(0.1, 0.35)
    if prev in ",;:":
        return rng.uniform(0.12, 0.4)
    if prev in ".!?":
        return rng.uniform(0.25, 0.7)
    if prev == "\n":
        return rng.uniform(0.3, 0.8)
    if rng.random() < 0.015:  # a moment of thought
        return rng.uniform(0.4, 1.1)
    return 0.0


def _wrong_key(ch: str, rng: random.Random) -> str:
    near = _NEIGHBORS.get(ch.lower())
    if not near:
        return ch
    wrong = rng.choice(near)
    return wrong.upper() if ch.isupper() else wrong


def typing_plan(
    text: str,
    rng: random.Random,
    *,
    wpm: float = 55.0,
    speed: float = 1.0,
    typo_rate: float = 0.0,
) -> List[KeyStep]:
    """Plan keystrokes for ``text`` with a human rhythm.

    With ``typo_rate > 0`` some letters are hit wrong; after a beat (and maybe a
    few more characters) the typist notices, deletes back and retypes. Replaying
    the plan always produces exactly ``text``.
    """
    base = 60.0 / (max(wpm, 1.0) * 5.0)
    speed = max(speed, 0.01)
    steps: List[KeyStep] = []
    prev = ""
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        extra = _boundary_pause(prev, rng)
        if ch.isalpha() and rng.random() < typo_rate and _NEIGHBORS.get(ch.lower()):
            run = min(rng.choice([0, 0, 1, 2]), n - i - 1)
            run_text = text[i + 1 : i + 1 + run]
            if all(c.isalpha() for c in run_text):
                first = _key_delay(prev, ch, rng, base) + extra
                steps.append(KeyStep("key", _wrong_key(ch, rng), first / speed))
                last = ch
                for c in run_text:
                    steps.append(KeyStep("key", c, _key_delay(last, c, rng, base) / speed))
                    last = c
                steps.append(KeyStep("backspace", "", rng.uniform(0.25, 0.6) / speed))
                for _ in range(run):
                    steps.append(KeyStep("backspace", "", rng.uniform(0.05, 0.12) / speed))
                last = ""
                for c in text[i : i + 1 + run]:
                    steps.append(
                        KeyStep(
                            "key",
                            c,
                            (_key_delay(last, c, rng, base) + (0.1 if not last else 0)) / speed,
                        )
                    )
                    last = c
                prev = last
                i += 1 + run
                continue
        steps.append(KeyStep("key", ch, (_key_delay(prev, ch, rng, base) + extra) / speed))
        prev = ch
        i += 1
    return steps


def replay(steps: List[KeyStep]) -> str:
    """What a plan types, as plain text (used by tests and for dry runs)."""
    out: List[str] = []
    for s in steps:
        if s.kind == "backspace":
            if out:
                out.pop()
        else:
            out.append(s.text)
    return "".join(out)
