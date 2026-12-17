"""Which cut between two recordings carries the motion through.

A cut is described by what the eye is following in the SPAN frames either
side of it: one 3-vector (across, down, towards) in output pixels a frame,
whether that is the **camera** or a **subject** moving against it, and, for a
subject, where it is and how much of the frame it covers. A match is the same
vector on both sides. Everything is measured by motion.py inside the 9:16
window that will be shown, and at the speed it will be shown: `step` 2 means
every second source frame, so the motion is twice as fast.

Nothing here knows what is in the picture. In particular these numbers do not
recognise a person turning; `turn_phase` is always reported as not read.

Weights and limits are priors, set by eye on one sample set.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .motion import Clip, Track, track

SPAN = 6                 # output frames compared either side of a cut
RADIUS = 620.0           # a zoom of z a frame moves the picture this many px x z, on average over a 9:16 frame
MIN_SPEED = 6.0          # px a frame: under this there is no motion to carry
SUBJECT_SIZE = 0.05      # a subject covers at least this share of the window...
SUBJECT_REL = 6.0        # ...and moves this much against the camera
BLUR_REL, BLUR_ABS = 0.42, 0.50
HELD = 0.8               # the busiest 16 px block changing less than this (of 255): the same frame twice
SAME = 0.985             # correlation of two tiny pictures over which the recordings show the same thing
COS_MIN = 0.90           # about 25 degrees: past this it is not the same movement
COS_REVERSED = -0.30
PASS = 0.62              # a pair under this isn't offered as a movement match
WEIGHTS = {"direction": 0.30, "speed": 0.24, "kind": 0.10, "position": 0.08, "scale": 0.06,
           "steady": 0.08, "sharp": 0.06, "energy": 0.08}


@dataclass
class Side:
    """One side of possible cuts in one window of one clip, at one step: row f
    is the cut with f as the last frame shown (out) or the first (in)."""
    clip: Clip
    anchor: float
    step: int
    vec: np.ndarray      # (n, 3)
    speed: np.ndarray
    kind: np.ndarray     # 0 camera, 1 subject
    pos: np.ndarray      # (n, 2)
    size: np.ndarray
    steady: np.ndarray
    sharp: np.ndarray
    ok: np.ndarray       # usable at all
    blur: np.ndarray
    held: np.ndarray
    cam: np.ndarray      # (n, 3) the camera's share, for the log
    sub: np.ndarray      # (n, 2)


def side(t: Track, step: int, out: bool) -> Side:
    c, n = t.clip, t.clip.n
    rows = SPAN * step
    w = np.linspace(0.5, 1.5, rows)
    if not out:
        w = w[::-1]
    w = w / w.sum()
    cam3 = np.c_[t.cam[:, 0], t.cam[:, 1], t.cam[:, 2] * RADIUS]
    rel = np.hypot(t.sub[:, 0] - t.cam[:, 0], t.sub[:, 1] - t.cam[:, 1])
    res = {k: np.zeros((n, d), np.float32) for k, d in (("vec", 3), ("pos", 2), ("cam", 3), ("sub", 2))}
    one = {k: np.zeros(n, np.float32) for k in ("speed", "kind", "size", "steady", "sharp")}
    ok, blur, held = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool)
    still = np.r_[False, c.change[1:] < HELD]
    for f in range(n):
        a, b = (f - rows, f) if out else (f, f + rows)       # motion rows a..b-1, frames a..b
        s0, s1 = c.shot_of(f)
        if a < s0 or b > s1 - 1:
            continue
        r = slice(a, b)
        cam = (w[:, None] * cam3[r]).sum(0) * step
        size = float(np.median(t.size[r]))
        isub = size >= SUBJECT_SIZE and np.median(rel[r]) * step >= SUBJECT_REL and np.mean(t.size[r] > 0) > 0.7
        sub = (w[:, None] * t.sub[r]).sum(0) * step
        cams, subs = np.linalg.norm(cam), np.hypot(*sub)
        # what the eye follows: a subject moving well against a quieter camera, else the camera
        use_sub = bool(isub and subs > 1.3 * cams)
        v = np.r_[sub, cam[2]] if use_sub else cam
        per = (np.c_[t.sub[r], cam3[r, 2]] if use_sub else cam3[r]) * step
        sp = float(np.linalg.norm(v))
        res["vec"][f], res["cam"][f], res["sub"][f] = v, cam, sub
        res["pos"][f] = (w[:, None] * t.pos[r]).sum(0)
        one["speed"][f], one["kind"][f], one["size"][f] = sp, use_sub, size
        one["steady"][f] = np.exp(-np.linalg.norm(per - per.mean(0), axis=1).mean() / (0.35 * sp + 2))
        one["sharp"][f] = np.median(t.sharp[a:b + 1])
        blur[f] = one["sharp"][f] < BLUR_REL or np.median(t.absharp[a:b + 1]) < BLUR_ABS
        held[f] = still[a + 1:b + 1].sum() >= max(1, rows // 6)
        ok[f] = t.known[r].mean() > 0.15
    return Side(clip=c, anchor=t.anchor, step=step, vec=res["vec"], cam=res["cam"], sub=res["sub"], pos=res["pos"],
                ok=ok, blur=blur, held=held, **one)


def same_recording(a: Clip, b: Clip) -> tuple[bool, float]:
    """The same file, the same file under another name, or the same pictures (played either way)."""
    if a.sha == b.sha:
        return True, 1.0
    r = float((a.sign[::4] @ b.sign[::4].T).max())
    if r < SAME:
        return False, r
    # one look-alike pair of frames can be chance: it is the same take when most of it is
    m = (a.sign[::4] @ b.sign[::4].T).max(1)
    return float(np.mean(m > SAME)) > 0.5, r


def score(o: Side, f: int, i: Side, g: int) -> dict:
    """One cut, in full: the components, the total, and every reason against it."""
    va, vb = o.vec[f], i.vec[g]
    sa, sb = float(o.speed[f]), float(i.speed[g])
    cos = float(va @ vb / (sa * sb + 1e-6)) if min(sa, sb) > 1 else 0.0
    both = bool(o.kind[f] and i.kind[g])
    parts = {
        "direction": max(0.0, (cos - 0.5) / 0.5),
        "speed": float(np.exp(-1.6 * abs(np.log((sa + 1) / (sb + 1))))),
        "kind": 1.0 if o.kind[f] == i.kind[g] else 0.4,
        "position": float(np.clip(1 - np.hypot(*(o.pos[f] - i.pos[g])) / 0.5, 0, 1)) if both else None,
        "scale": float((min(o.size[f], i.size[g]) + .02) / (max(o.size[f], i.size[g]) + .02)) if both else None,
        "steady": float(np.sqrt(o.steady[f] * i.steady[g])),
        "sharp": float(min(o.sharp[f], i.sharp[g])),
        "energy": float(np.clip((min(sa, sb) - 4) / 16, 0, 1)),
    }
    w = {k: WEIGHTS[k] for k, v in parts.items() if v is not None}
    total = sum(w[k] * parts[k] for k in w) / sum(w.values())
    why = []
    if not (o.ok[f] and i.ok[g]):
        why.append("no room or nothing to measure within 6 frames of the cut")
    if o.blur[f] or i.blur[g]:
        why.append("blurred: " + " and ".join(n for n, x in (("outgoing", o.blur[f]), ("incoming", i.blur[g])) if x))
    if o.held[f] or i.held[g]:
        why.append("held frames: " + " and ".join(n for n, x in (("outgoing", o.held[f]), ("incoming", i.held[g])) if x))
    if min(sa, sb) < MIN_SPEED:
        why.append("too little movement to carry")
    elif cos < COS_REVERSED:
        why.append("reversed: the movement turns back at the cut")
    elif cos < COS_MIN:
        why.append("the movement changes direction at the cut")
    dup, r = same_recording(o.clip, i.clip)
    if dup:
        why.append("the same recording on both sides")
    return {"total": round(total, 4), "accepted": not why and total >= PASS, "reasons": why,
            "parts": {k: None if v is None else round(v, 3) for k, v in parts.items()}, "cos": round(cos, 3),
            "turn_phase": None, "out": _say(o, f), "in": _say(i, g)}


def _say(s: Side, f: int) -> dict:
    return {"clip": s.clip.name, "frame": int(f), "seconds": round(f / s.clip.fps, 4), "anchor": s.anchor, "step": s.step,
            "follows": "subject" if s.kind[f] else "camera", "speed_px_per_frame": round(float(s.speed[f]), 1),
            "motion": [round(float(x), 1) for x in s.vec[f]], "camera": [round(float(x), 1) for x in s.cam[f]],
            "subject": [round(float(x), 1) for x in s.sub[f]], "subject_at": [round(float(x), 2) for x in s.pos[f]],
            "subject_share": round(float(s.size[f]), 3), "sharp": round(float(s.sharp[f]), 2)}


def sides(clips: list[Clip], steps=(1, 2)) -> tuple[list[Side], list[Side]]:
    outs, ins = [], []
    for c in clips:
        for a in c.anchors():
            t = track(c, a)
            for s in steps_for(c, steps):
                outs.append(side(t, s, True))
                ins.append(side(t, s, False))
    return outs, ins


def steps_for(c: Clip, steps=(1, 2)) -> list[int]:
    """Whole source frames per output frame, so no frame is ever shown twice
    or made up: 25 fps footage plays frame for frame (1.2x), 60 fps every
    second frame. Under 20 fps the file can't fill 30 distinct frames a second."""
    if c.fps < 20:
        return []
    k = max(1, round(c.fps / 30))
    return [k * s for s in steps]


def search(outs: list[Side], ins: list[Side], before: int, after: int, every: int = 2, keep: int = 400,
           rejected: list | None = None) -> list[dict]:
    """The best cuts over every pair of recordings. `before` / `after`: output
    frames each side must have in one continuous take. Returns accepted cuts,
    best first, at most one per (outgoing clip, incoming clip)."""
    def alive(s: Side, first: np.ndarray, last: np.ndarray) -> np.ndarray:
        """Takes that don't stand still: at most a tenth of their frames repeat the one before."""
        n = np.r_[0, np.cumsum(np.r_[False, s.clip.change[1:] < HELD])]
        return n[last + 1] - n[first + 1] <= (last - first) * 0.1

    found: dict[tuple, tuple] = {}
    same: dict[tuple, bool] = {}
    for o in outs:
        fo = [f for f in range(0, o.clip.n, every) if o.ok[f] and f - (before - 1) * o.step >= o.clip.shot_of(f)[0]]
        if not fo:
            continue
        fo = np.array(fo)
        good = ~(o.blur[fo] | o.held[fo]) & (o.speed[fo] >= MIN_SPEED)
        fo = fo[good & alive(o, fo - (before - 1) * o.step, fo)]
        if not len(fo):
            continue
        for i in ins:
            key = (o.clip.name, i.clip.name)
            if key not in same:
                same[key] = same_recording(o.clip, i.clip)[0]
            if same[key]:
                continue
            gi = np.array([g for g in range(0, i.clip.n, every)
                           if i.ok[g] and g + (after - 1) * i.step < i.clip.shot_of(g)[1]
                           and not (i.blur[g] or i.held[g]) and i.speed[g] >= MIN_SPEED], int)
            gi = gi[alive(i, gi, gi + (after - 1) * i.step)] if len(gi) else gi
            if not len(gi):
                continue
            va, vb = o.vec[fo], i.vec[gi]
            cos = (va @ vb.T) / (o.speed[fo][:, None] * i.speed[gi][None] + 1e-6)
            sp = np.exp(-1.6 * np.abs(np.log((o.speed[fo][:, None] + 1) / (i.speed[gi][None] + 1))))
            en = np.clip((np.minimum(o.speed[fo][:, None], i.speed[gi][None]) - 4) / 16, 0, 1)
            q = .3 * np.clip((cos - .5) / .5, 0, 1) + .24 * sp + .08 * en + .08 * np.sqrt(o.steady[fo][:, None] * i.steady[gi][None])
            q[cos < COS_MIN] = -1
            for m in np.argsort(q, None)[::-1][:6]:
                a, b = np.unravel_index(m, q.shape)
                if q[a, b] < 0:
                    break
                s = score(o, int(fo[a]), i, int(gi[b]))
                if s["accepted"] and (key not in found or s["total"] > found[key][0]):
                    found[key] = (s["total"], s)
    return [s for _, s in sorted(found.values(), key=lambda x: -x[0])][:keep]


def fallback(outs: list[Side], ins: list[Side], before: int, after: int) -> list[dict]:
    """When no movement carries over. First a real cover: the outgoing shot
    goes dark because something is on the lens. Then a gesture or a body
    filling the frame, which hides the join. Then a plain cut between two
    sharp shots that are both calm. Nothing is put over it."""
    out = []
    for o in outs:
        c = o.clip
        col = 0 if o.anchor < .4 else 2 if o.anchor > .6 else 1
        luma = c.luma[:, col]
        usual = float(np.median(luma))
        for f in range((before - 1) * o.step, c.n):
            if f - (before - 1) * o.step < c.shot_of(f)[0]:
                continue
            if luma[f] < 0.35 * usual and luma[f] < 45:
                kind, q = "lens cover", .9 + .1 * (1 - float(luma[f]) / 45)
            elif o.ok[f] and not (o.held[f] or o.blur[f]) and o.kind[f] and o.size[f] > .4 and o.speed[f] > 8:
                kind, q = "occlusion", .6 + .3 * float(o.size[f])
            elif f == c.shot_of(f)[1] - 1 or f % 10 == 0:
                if o.blur[f] or o.held[f]:
                    continue
                kind, q = "hard cut", .3 + .1 * float(o.sharp[f]) - .002 * float(o.speed[f])
            else:
                continue
            out.append((q, kind, o, f))
    out.sort(key=lambda x: -x[0])
    picks, seen = [], set()
    said = {"lens cover": "cut while the lens is covered", "occlusion": "cut while something fills the frame",
            "hard cut": "a plain hard cut between two clear shots; nothing is laid over it"}
    for q, kind, o, f in out[:400]:
        best = None
        for i in ins:
            if same_recording(o.clip, i.clip)[0] or (o.clip.name, i.clip.name) in seen:
                continue
            for g in range(0, i.clip.n, 5):
                if g + (after - 1) * i.step >= i.clip.shot_of(g)[1] or i.blur[g] or i.held[g] or i.clip.luma[g].mean() < 30:
                    continue
                s = score(o, f, i, g)
                # never a movement thrown back at the cut
                v = float(i.sharp[g]) - (.6 if any("reversed" in r for r in s["reasons"]) else 0) + .3 * s["total"]
                if best is None or v > best[0]:
                    best = (v, s)
        if best:
            s = {**best[1], "accepted": False, "kind": kind, "why": said[kind]}
            seen.add((s["out"]["clip"], s["in"]["clip"]))
            picks.append(s)
        if len(picks) >= 2:
            break
    return picks


def rejections(outs: list[Side], ins: list[Side], picks: list[dict], limit: int = 12) -> list[dict]:
    """For the log: from the chosen outgoing frame, the nearest miss of every other recording and why it lost."""
    if not picks:
        return []
    p = picks[0]["out"]
    o = next(s for s in outs if s.clip.name == p["clip"] and s.anchor == p["anchor"] and s.step == p["step"])
    best: dict[str, dict] = {}
    for i in ins:
        for g in range(0, i.clip.n, 6):
            if not i.ok[g]:
                continue
            s = score(o, p["frame"], i, g)
            if s["reasons"] and (i.clip.name not in best or s["total"] > best[i.clip.name]["total"]):
                best[i.clip.name] = s
    return sorted(best.values(), key=lambda s: -s["total"])[:limit]
