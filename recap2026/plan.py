"""From slots on the music to shots: which source frames fill which output frames.

A **plan** is one JSON file: every shot's clip, its first source frame, its
step (or an explicit frame map), where its 9:16 window sits, how it joins the
next, and the score behind that join. The renderer reads nothing else, so
changing a number in the file and rendering it again is how a cut is edited.

A **cue sheet** (cues/*.json) says what a person wants where: which clip,
roughly which seconds, and whether the cut must carry movement. The exact
frames are still found here, by the matcher, over every allowed start. With
no cue sheet the slots are filled from the footage by the same search.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import FPS, match as X
from .motion import Clip, track

HERE = Path(__file__).resolve().parent
TOTAL = 960
KICK, DROP = 120, 240
LOOP = 30
# Where the provided track really hits (measured: onsets in three bands). Its
# chords fall on 0, 0.75 and 1.25 s of each two-second bar, so fast cuts go
# there and not on the even grid of the cue list.
SLOTS = [(0, 120), (120, 60), (180, 60), (240, 60), (300, 22), (322, 15), (337, 23), (360, 60), (420, 30), (450, 30),
         (480, 22), (502, 15), (517, 23), (540, 60), (600, 150), (750, 30), (780, 22), (802, 15), (817, 23),
         (840, 22), (862, 15), (877, 23), (900, 30), (930, 30)]


def source_frames(shot: dict) -> list[int]:
    """Every source frame of a shot, in order. `map`: [[output offset, source
    frame], …] joined smoothly; each frame at least one past the last, so a
    ramp never holds a frame."""
    n = int(shot["frames"])
    if shot.get("map"):
        k, s = np.array(shot["map"], float).T
        out = [int(round(v)) for v in _smooth(k, s, np.arange(n))]
        for i in range(1, n):
            out[i] = max(out[i], out[i - 1] + 1)
        return out
    return [int(shot["src"]) + i * int(shot["step"]) for i in range(n)]


def _smooth(k: np.ndarray, s: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Monotone cubic through the points (Fritsch-Carlson): speed changes ease, time never runs back."""
    h, d = np.diff(k), np.diff(s) / np.diff(k)
    m = np.r_[d[0], [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(d, d[1:])], d[-1]]
    i = np.clip(np.searchsorted(k, x, side="right") - 1, 0, len(h) - 1)
    t = (x - k[i]) / h[i]
    return ((2 * t**3 - 3 * t**2 + 1) * s[i] + (t**3 - 2 * t**2 + t) * h[i] * m[i]
            + (-2 * t**3 + 3 * t**2) * s[i + 1] + (t**3 - t**2) * h[i] * m[i + 1])


def check(plan: dict, clips: dict[str, Clip]) -> list[str]:
    """What's wrong with a plan, in words; empty when it can be rendered as written."""
    bad, at = [], 0
    for s in plan["shots"]:
        n = f"{s['id']} ({s['clip']})"
        if s["at"] != at:
            bad.append(f"{n} starts at {s['at']}, the shot before ends at {at}")
        at = s["at"] + s["frames"]
        c = clips.get(s["clip"])
        if c is None:
            bad.append(f"{n}: that clip isn't in the folder")
            continue
        if s.get("sha") and s["sha"] != c.sha:
            bad.append(f"{n}: the file has changed since the plan was made")
        f = source_frames(s)
        if f[0] < 0 or f[-1] >= c.n:
            bad.append(f"{n} asks for source frames {f[0]}-{f[-1]}; the clip has 0-{c.n - 1}")
            continue
        if c.shot_of(f[0]) != c.shot_of(f[-1]):
            bad.append(f"{n} runs over a cut inside the file")
        if any(c.change[v] < X.HELD for v in f[1:]) and sum(c.change[v] < X.HELD for v in f[1:]) > len(f) // 10:
            bad.append(f"{n} has held frames")
    if at != plan["frames"]:
        bad.append(f"the shots fill {at} frames of {plan['frames']}")
    return bad


# -- filling slots ----------------------------------------------------------

class Pool:
    """Both sides of every possible cut, worked out once per clip, window and step."""

    def __init__(self, clips: dict[str, Clip]):
        self.clips, self._s, self._t = clips, {}, {}

    def track(self, name: str, anchor: float):
        k = (name, anchor)
        if k not in self._t:
            self._t[k] = track(self.clips[name], anchor)
        return self._t[k]

    def side(self, name: str, anchor: float, step: int, out: bool) -> X.Side:
        k = (name, anchor, step, out)
        if k not in self._s:
            self._s[k] = X.side(self.track(name, anchor), step, out)
        return self._s[k]


def _options(slot: dict, pool: Pool, used: dict[str, list]) -> list[dict]:
    """Every way a slot could be filled: clip, step, window, first frame."""
    out = []
    names = [slot["clip"]] if slot.get("clip") else list(pool.clips)
    n = slot["frames"]
    for name in names:
        if name not in pool.clips:
            continue
        c = pool.clips[name]
        base = X.steps_for(c, (1,))
        if not base and not slot.get("clip"):
            continue
        steps = [slot["step"]] if slot.get("step") else [base[0], base[0] * 2] if base else [1]
        anchors = slot.get("anchors") or c.anchors()
        for step in steps:
            if slot.get("map"):
                starts = [slot["map"][0][1]]
                reach = slot["map"][-1][1] - starts[0]
            else:
                reach = (n - 1) * step
                lo, hi = slot.get("src", [0, c.n])
                starts = range(lo, min(hi, c.n - 1 - reach) + 1, 1 if hi - lo < 24 else 2 if slot.get("clip") else 6)
            early = slot.get("lead", 0) * step           # frames seen before the cut, inside a portal
            for s in starts:
                if s < early or c.shot_of(s - early) != c.shot_of(min(c.n - 1, s + reach)):
                    continue
                if any(a < s + reach + 1 and s < b for a, b in used.get(name, [])):
                    continue
                for a in anchors:
                    t = pool.track(name, a)
                    r = slice(s, s + reach + 1)
                    if not slot.get("clip") and (np.median(t.sharp[r]) < X.BLUR_REL or np.median(t.absharp[r]) < X.BLUR_ABS
                                                 or (c.change[s + 1:s + reach + 1] < X.HELD).mean() > 0.1):
                        continue
                    sp = np.median(np.hypot(t.cam[r, 0], t.cam[r, 1]) + abs(t.cam[r, 2]) * X.RADIUS + 60 * t.size[r]) * step
                    size = min(1.0, c.h / 1920)
                    out.append({"clip": name, "step": step, "anchor": a, "src": int(s), "last": int(s + reach),
                                "worth": 0.25 * float(np.median(t.sharp[r])) + 0.15 * size + 0.2 * float(np.clip(sp / 20, 0, 1))})
    if not slot.get("clip") and len(out) > 240:
        by: dict = {}
        for o in sorted(out, key=lambda o: -o["worth"]):
            by.setdefault(o["clip"], [])
            if len(by[o["clip"]]) < 18:
                by[o["clip"]].append(o)
        out = [o for v in by.values() for o in v]
    return out


def join(pool: Pool, a: dict, b: dict) -> dict:
    return X.score(pool.side(a["clip"], a["anchor"], a["step"], True), a["last"],
                   pool.side(b["clip"], b["anchor"], b["step"], False), b["src"])


def solve(slots: list[dict], pool: Pool, width: int = 48) -> list[dict]:
    """Fill the slots in order with a beam search: the cut into each shot,
    plus a little for the shot itself. A slot's `join` "free" doesn't ask its
    cut to carry movement; every cut's score is written down either way."""
    held = {}                                # footage a later slot must have: the loop's tail, a portal's lead
    for k, slot in enumerate(slots):
        if slot.get("clip") and slot.get("src") and slot["src"][0] == slot["src"][1] and not slot.get("map"):
            a = slot["src"][0]
            held[k] = (slot["clip"], (a, a + (slot["frames"] - 1) * (slot.get("step") or 1) + 1))
    beams = [(0.0, [], {})]
    for k, slot in enumerate(slots):
        nxt = []
        for total, picks, used in beams:
            kept = {n: list(v) for n, v in used.items()}
            for j2, (n, r) in held.items():
                if j2 > k:
                    kept.setdefault(n, []).append(r)
            opts = _options(slot, pool, kept)
            if not opts:                     # a small folder runs out: footage may come back, and the plan says so
                opts = [{**o, "again": True, "worth": o["worth"] - .5} for o in _options(slot, pool, {})]
            for o in opts:
                j, gain = None, o.get("worth", 0)
                if picks:
                    j = join(pool, picks[-1], o)
                    gain += j["total"] if j["accepted"] else (0.0 if slot.get("join") == "free" else 0.35 * j["total"] - 0.2)
                    if not slot.get("clip") and o["clip"] in [p["clip"] for p in picks[-3:]]:
                        gain -= 0.8
                    if not slot.get("clip"):
                        gain -= 0.12 * len(used.get(o["clip"], []))
                nxt.append((total + gain, picks, used, o, j))
        if not nxt:
            raise ValueError(f"nothing in the folder can fill frames {slot['at']}-{slot['at'] + slot['frames'] - 1}"
                             + (f" ({slot['clip']})" if slot.get("clip") else ""))
        nxt.sort(key=lambda x: -x[0])
        beams, seen = [], {}
        for total, picks, used, o, j in nxt:
            key = (o["clip"],)
            if seen.get(key, 0) >= (width if slot.get("clip") else 4):
                continue
            seen[key] = seen.get(key, 0) + 1
            u = {**used, o["clip"]: used.get(o["clip"], []) + [(o["src"], o["last"] + 1)]}
            beams.append((total, picks + [{**o, "join": j}], u))
            if len(beams) >= width:
                break
    return beams[0][1]


def as_shot(slot: dict, p: dict, clip: Clip, k: int) -> dict:
    j = p.get("join")
    s = {"id": slot.get("id") or f"s{k:02d}", "at": slot["at"], "frames": slot["frames"], "clip": p["clip"], "sha": clip.sha,
         "src": p["src"], "step": p["step"], "src_seconds": [round(p["src"] / clip.fps, 4), round((p["last"] + 1) / clip.fps, 4)],
         "speed": round(p["step"] * FPS / clip.fps, 3), "anchor": p["anchor"]}
    if p.get("again"):
        s["seen_before"] = True
    for key in ("map", "view", "portal", "sound", "note", "why"):
        if slot.get(key) is not None:
            s[key] = slot[key]
    if j:
        s["cut_in"] = {"kind": "movement match" if j["accepted"] else slot.get("cut", "plain cut"),
                       "score": j["total"], "cos": j["cos"], "parts": j["parts"], "reasons_not_a_match": j["reasons"],
                       "out": j["out"], "in": j["in"], "turn_phase": None}
    return s


def load_cues(path: str | Path) -> dict:
    return json.loads(Path(path).read_text())
