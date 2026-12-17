"""Which pairs of shots are worth a close look.

A shoot of N shots has N x N ordered pairs, and looking at one pair properly
means decoding both shots at film rate and laying frame on frame. So every
pair is first scored from what the index already holds (one sample a second
per shot), several ways at once, and only the best go on:

    lines      the same edge directions in the same parts of the frame
    masses     light and dark sitting in the same places
    feature    both have the same kind of thing: stripes at the same angle,
               lines to the same point, a figure in the same spot, a frame
               within the frame, a horizon at the same height
    people     someone the same size in the same part of the frame
    moving     both move a lot (whether they move the *same way* needs a reel)
    colour     the same few colours
    kin        the pictures are of related things (Vision's feature print),
               without being the same view

Each way is turned into "how unusual is this for this shoot" (its place among
all the shoot's pairs), so no fixed number has to mean "similar" for every
kind of footage. A pair goes on if it is among the best of the whole shoot,
or among the best few for either of its shots: every shot gets a chance to
connect, and a shoot with one dominant look does not use up the budget.

Two shots that are the same view (select.same_view) are not a connection but
a repeat; they never pair, except a photograph and the moving scene it was
taken of, which is the point.

Costs a few matrix products; decodes nothing. Priors throughout.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import shape
from .shot import Rep

BUDGET = 320             # pairs looked at closely, for the whole shoot [prior]
PER_SHOT = 3             # ...and at least this many out of each shot
SAME_VIEW = 0.85         # select.SAME_VIEW: this alike and the viewer reads one shot twice
SAME_SPOT_M = 150.0      # brief.SAME_PLACE_M
SAME_SPOT_COS = 0.72
CONTINUED_S = 60.0       # a clip begun this soon after the last ended, on the same spot (CONTINUED_M)...
CONTINUED_M = 30.0
CONTINUED_COS = 0.5      # ...and this alike is the same take carried on [priors; two real pairs read 0.56 and 0.64]
WAYS = ("lines", "masses", "feature", "people", "moving", "colour", "kin")
WEIGHT = {"lines": 1.0, "masses": 0.7, "feature": 1.0, "people": 0.6, "moving": 0.6, "colour": 0.3, "kin": 0.5}


@dataclass
class Shortlist:
    pairs: list[tuple[int, int]]                 # (i, j): shot i cuts to shot j
    why: dict = field(default_factory=dict)      # (i, j) -> {way: how unusual, 0..1}
    scanned: int = 0                             # ordered pairs scored
    blocked: int = 0                             # same clip or the same view
    shots: list[int] = field(default_factory=list)   # shots that need a reel


def same_view(a: Rep, b: Rep) -> bool:
    if a.clip_id == b.clip_id:
        return True
    if a.when is not None and a.when == b.when and a.rec and b.rec and abs(
            float(a.rec.get("duration") or 0) - float(b.rec.get("duration") or -1)) < 0.02:
        return True                          # the same footage read twice (a copy of the file)
    if not a.vec.size or a.vec.shape != b.vec.shape:
        return False
    cos = float(a.vec @ b.vec)
    if cos >= SAME_VIEW:
        return True
    from .shot import gap_m
    d = gap_m(a, b)
    if d is not None and d <= SAME_SPOT_M and cos >= SAME_SPOT_COS:
        return True
    # one take, stopped and started again: filmed within a minute on the same spot and still the same kind
    # of picture. On the real shoot the "strongest graphic match" was this (the same window eight seconds
    # later); joined, it is a jump cut, and sarah's rule is no identical shots in an edit.
    if a.when is not None and b.when is not None and a.stop == b.stop and (d is None or d <= CONTINUED_M):
        first, second = (a, b) if a.when <= b.when else (b, a)
        wait = (second.when - first.when).total_seconds() - (first.end - first.start)
        return wait <= CONTINUED_S and cos >= CONTINUED_COS
    return False


def _feature(fa: dict, fb: dict) -> float:
    """0..1: the two frames have the same kind of thing in the same place."""
    best = 0.0
    sa, sb = fa["stripes"], fb["stripes"]
    if sa["strength"] > 0.2 and sb["strength"] > 0.2:
        d = abs(sa["angle"] - sb["angle"]) % 180.0
        d = min(d, 180.0 - d)
        ratio = min(sa["period"], sb["period"]) / max(sa["period"], sb["period"], 1e-6)
        best = max(best, min(sa["strength"], sb["strength"]) * max(0.0, 1 - d / 20.0) * (0.5 + 0.5 * ratio))
    ca, cb = fa["converge"], fb["converge"]
    if ca["strength"] > 0.2 and cb["strength"] > 0.2:
        d = float(np.hypot(ca["x"] - cb["x"], ca["y"] - cb["y"]))
        best = max(best, min(ca["strength"], cb["strength"]) * max(0.0, 1 - d / 0.3))
    ha, hb = fa["horizon"], fb["horizon"]
    if ha["strength"] > 0.3 and hb["strength"] > 0.3:
        best = max(best, 0.6 * min(ha["strength"], hb["strength"]) * max(0.0, 1 - abs(ha["y"] - hb["y"]) / 0.12))
    ga, gb = fa["figure"], fb["figure"]
    if ga["isolated"] > 0.3 and gb["isolated"] > 0.3:
        d = float(np.hypot(ga["x"] - gb["x"], ga["y"] - gb["y"]))
        size = min(ga["area"], gb["area"]) / max(ga["area"], gb["area"], 1e-6)
        best = max(best, min(ga["isolated"], gb["isolated"]) * max(0.0, 1 - d / 0.25) * (0.5 + 0.5 * size ** 0.5))
    ra, rb = fa["frame"], fb["frame"]
    if ra["strength"] > 0.3 and rb["strength"] > 0.3:
        best = max(best, min(ra["strength"], rb["strength"]) * _iou(ra, rb))
    return float(best)


def _iou(a: dict, b: dict) -> float:
    w = max(0.0, min(a["x1"], b["x1"]) - max(a["x0"], b["x0"]))
    h = max(0.0, min(a["y1"], b["y1"]) - max(a["y0"], b["y0"]))
    inter = w * h
    union = (a["x1"] - a["x0"]) * (a["y1"] - a["y0"]) + (b["x1"] - b["x0"]) * (b["y1"] - b["y0"]) - inter
    return inter / union if union > 0 else 0.0


def person(p: dict) -> list | None:
    """The main person of one sample as [centre x, centre y, height]: the
    largest face (its height times 3 standing for the figure's reach is not
    assumed: faces compare with faces, bodies with bodies)."""
    if p.get("faces"):
        f = max(p["faces"], key=lambda b: b[2] * b[3])
        return ["face", f[0] + f[2] / 2, f[1] + f[3] / 2, f[3]]
    if p.get("bodies"):
        f = max(p["bodies"], key=lambda b: b[2] * b[3])
        return ["body", f[0] + f[2] / 2, f[1] + f[3] / 2, f[3]]
    return None


def people_match(pa: list | None, pb: list | None) -> float:
    """0..1: someone the same size in the same part of the frame."""
    if not pa or not pb or pa[0] != pb[0]:
        return 0.0
    d = float(np.hypot(pa[1] - pb[1], pa[2] - pb[2]))
    size = min(pa[3], pb[3]) / max(pa[3], pb[3], 1e-6)
    return max(0.0, 1 - d / 0.2) * max(0.0, (size - 0.5) / 0.5)


def _unusual(m: np.ndarray, ok: np.ndarray) -> np.ndarray:
    """Each pair's place among the shoot's pairs, 0..1 (1 = the most alike)."""
    out = np.zeros_like(m, dtype=np.float32)
    vals = m[ok]
    if not len(vals):
        return out
    order = np.sort(vals)
    out[ok] = np.searchsorted(order, vals, side="left") / max(1, len(vals) - 1)
    # a way that barely fires says nothing by rank alone: a zero stays a zero
    out[m <= 1e-6] = 0.0
    return out


def score(reps: list[Rep]) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """Every ordered pair, every way: ({way: (n, n) how unusual}, allowed)."""
    n = len(reps)
    raw = {w: np.zeros((n, n), np.float32) for w in WAYS}
    ok = np.ones((n, n), bool)
    np.fill_diagonal(ok, False)
    # the samples of every shot, stacked: one matrix product per way
    idx, hogs, lays = [], [], []
    for i, r in enumerate(reps):
        idx += [i] * len(r.hog)
        hogs.append(r.hog)
        lays.append(r.layout)
    idx = np.array(idx)
    H = np.concatenate(hogs) if hogs else np.zeros((0, 96), np.float32)
    L = np.concatenate(lays) if lays else np.zeros((0, 96), np.float32)
    gh, gl = H @ H.T, L @ L.T
    where = [np.flatnonzero(idx == i) for i in range(n)]
    vecs = [r.vec for r in reps]
    for i, a in enumerate(reps):
        for j, b in enumerate(reps):
            if i == j:
                continue
            still_to_motion = a.photo and not b.photo
            if same_view(a, b) and not still_to_motion:
                ok[i, j] = False
                continue
            if len(where[i]) and len(where[j]):
                raw["lines"][i, j] = gh[np.ix_(where[i], where[j])].max()
                raw["masses"][i, j] = gl[np.ix_(where[i], where[j])].max()
            if a.vec.size and a.vec.shape == b.vec.shape:
                raw["kin"][i, j] = max(0.0, float(vecs[i] @ vecs[j]))
            raw["moving"][i, j] = min(a.camera.get("amount", 0.0), b.camera.get("amount", 0.0))
    # the ways that compare things rather than vectors, only where both shots have the thing
    for i, a in enumerate(reps):
        fa = [f for f in a.feats]
        pa = [person(p) for p in a.people]
        for j, b in enumerate(reps):
            if not ok[i, j]:
                continue
            if fa and b.feats:
                raw["feature"][i, j] = max(_feature(x, y) for x in _some(fa) for y in _some(b.feats)) if (
                    _has(a) and _has(b)) else 0.0
                raw["colour"][i, j] = max(0.0, 1.0 - shape.palette_gap(fa[-1]["palette"], b.feats[0]["palette"]))
            if any(pa) and any(b.people):
                raw["people"][i, j] = max(people_match(x, person(y)) for x in pa for y in b.people)
    return {w: _unusual(raw[w], ok) for w in WAYS}, ok


def _some(xs: list, k: int = 6) -> list:
    """Up to `k` of a shot's samples, spread over it (the cut can be anywhere in the shot)."""
    if len(xs) <= k:
        return xs
    return [xs[i] for i in np.linspace(0, len(xs) - 1, k).astype(int)]


def _has(r: Rep) -> bool:
    return bool(r.shapes) or any(a["kind"] in ("figure", "frame") for a in r.anchors) or any(
        f["stripes"]["strength"] > 0.2 or f["converge"]["strength"] > 0.2 or f["figure"]["isolated"] > 0.3
        or f["frame"]["strength"] > 0.3 or f["horizon"]["strength"] > 0.3 for f in r.feats)


def shortlist(reps: list[Rep], budget: int = BUDGET, per_shot: int = PER_SHOT) -> Shortlist:
    n = len(reps)
    if n < 2:
        return Shortlist(pairs=[])
    ways, ok = score(reps)
    # a pair is promising when it is unusual in *some* way, more so in several
    stack = np.stack([ways[w] * WEIGHT[w] for w in WAYS])
    top = np.sort(stack, axis=0)
    total = top[-1] + 0.5 * top[-2] + 0.25 * top[-3]
    total[~ok] = -1.0
    picked: dict[tuple[int, int], float] = {}
    for i in range(n):                                        # every shot's own best ways out, and in
        for j in np.argsort(total[i])[::-1][:per_shot]:
            if total[i, j] > 0:
                picked[(i, int(j))] = float(total[i, j])
        for j in np.argsort(total[:, i])[::-1][:1]:
            if total[j, i] > 0:
                picked[(int(j), i)] = float(total[j, i])
    flat = np.argsort(total, axis=None)[::-1]
    for k in flat:
        if len(picked) >= budget:
            break
        i, j = divmod(int(k), n)
        if total[i, j] <= 0:
            break
        picked.setdefault((i, j), float(total[i, j]))
    pairs = sorted(picked, key=lambda p: -picked[p])[:max(budget, 0) or None]
    why = {p: {w: round(float(ways[w][p]), 3) for w in WAYS if ways[w][p] >= 0.9} for p in pairs}
    return Shortlist(pairs=pairs, why=why, scanned=int(ok.sum()), blocked=int(n * (n - 1) - ok.sum()),
                     shots=sorted({i for p in pairs for i in p}))
