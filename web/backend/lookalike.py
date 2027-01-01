"""Whether two shots are the same picture, when there is no Vision to ask.

On a Mac a shot carries Apple's feature print and the look-alike lines in
brief.py / select.py are read on it. Anywhere else (the hosted copies run on
Linux) a shot's vector is only its colour histogram, and colour can't answer
the question: a museum hall and a plate on a white table, or any two streets
at night, have the same colours. Until 2026-12-31 those lines were read on
the colours anyway and a 31-clip trip was cut down to 8 clips; the first fix
still let two different night shots filmed within a quarter of an hour pass
as a retake.

So off the Mac colours alone never throw a shot out. Two shots are the same
picture only when they were filmed within a quarter of an hour, their colours
agree AND what is where in the frame agrees: each best frame's 32x18 tone grid
(ink.py writes it when the clip is read, no frame is decoded again), its broad
light taken out so that "bright sky over dark ground" is not a match, compared
at every small offset a hand-held retake drifts by. With no layout to compare
the answer is no: showing a moment twice is a flaw she can see and delete,
losing one is silent.

Measured on her Mac against Apple's feature print (2027-01-01, 145 recordings,
17,799 pairs of shots from different files). The feature print calls 26 pairs
the same. The rule before PR 103 called 7,072; colours close in time (PR 103)
called 32, 16 of them clearly different pictures (feature print < 0.70); this
rule calls 4, all of them among the 26. Those 16 different pairs reach a
layout of 0.28 at most, 4 pairs filmed hours apart 0.45 to 0.53, and two drawn
scenes built to be confused (a round plate, a round face) 0.55, so the line
sits above all of them. The true pairs run from 0.28 to 0.74: most retakes
slip through, on purpose, and no different picture has been thrown out yet.
One creator's footage: a prior.
"""

from __future__ import annotations

import numpy as np

HIST_DIM = 64         # indexer.hist: 4 levels per channel
HIST_SAME = 0.95      # colour cosine two takes of one picture reach [prior]
LAYOUT_SAME = 0.6     # correlation of the two frames' layouts that is one picture [prior, see above]
SHIFT_X, SHIFT_Y = 5, 3       # how far a retake drifts, in grid cells (a sixth of the frame each way)
LIGHT = 3             # the broad light taken out: a box of 2 * LIGHT + 1 cells
FLAT = 1.5            # a layout varying less than this (of 255) has nothing in it to compare


def is_hist(s) -> bool:
    """The shot's vector is a colour histogram (no Vision feature print)."""
    return getattr(s.vec, "size", 0) == HIST_DIM


def layout_of(tone: np.ndarray) -> np.ndarray | None:
    """A frame's tone grid (rows, columns, RGB) -> what is where in it."""
    g = np.asarray(tone, dtype=np.float32) @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    n = 2 * LIGHT + 1
    c = np.cumsum(np.cumsum(np.pad(np.pad(g, LIGHT, mode="edge"), ((1, 0), (1, 0))), 0, dtype=np.float64), 1)
    out = g - (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / n ** 2
    return out.astype(np.float32) if float(out.std()) >= FLAT else None


def match(a: np.ndarray, b: np.ndarray) -> float:
    """Best correlation of two layouts over the offsets of a hand-held retake."""
    h, w = a.shape
    best = -1.0
    for dy in range(-SHIFT_Y, SHIFT_Y + 1):
        for dx in range(-SHIFT_X, SHIFT_X + 1):
            x = a[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)]
            y = b[max(0, -dy):h + min(0, -dy), max(0, -dx):w + min(0, -dx)]
            x, y = x - x.mean(), y - y.mean()
            best = max(best, float((x * y).sum() / (np.sqrt((x * x).sum() * (y * y).sum()) + 1e-6)))
    return best


def same_picture(a, b) -> bool:
    """Two shots with only colours to go by: one picture filmed twice?"""
    if not is_hist(a) or not is_hist(b) or float(a.vec @ b.vec) < HIST_SAME:
        return False
    la, lb = getattr(a, "layout", None), getattr(b, "layout", None)
    if la is None or lb is None or la.shape != lb.shape:
        return False
    from . import brief
    if not brief._close(a, b):
        return False
    return match(la, lb) >= LAYOUT_SAME


def likeness(a, b) -> float:
    """How alike, 0..1, on the scale the feature-print lines are read on. Off
    the Mac it is all or nothing, so no line meant for a feature print can be
    passed by colour."""
    if getattr(a, "vec", None) is None or getattr(b, "vec", None) is None or a.vec.shape != b.vec.shape or not a.vec.size:
        return 0.0
    if is_hist(a):
        return 1.0 if a.id == b.id or same_picture(a, b) else 0.0
    return float(np.dot(a.vec, b.vec))


def attach(shots: list, clips: dict[str, dict]) -> None:
    """Give each shot with only colours its best frame's layout. The grids are
    kept in memory per clip (ink.tones_for) and older clips get theirs from
    the sample pictures already on disk."""
    from . import ink
    for s in shots:
        rec = clips.get(s.clip_id)
        if not rec or not is_hist(s):
            continue
        times = (rec.get("samples") or {}).get("times") or []
        grids = ink.tones_for(rec, build=True) if times else None
        if grids is None or not len(grids):
            continue
        ts = np.asarray(times[:len(grids)], dtype=np.float64)
        t = rec["shots"][s.index].get("best_t")
        t = (s.start + s.end) / 2 if t is None else float(t)
        s.layout = layout_of(grids[int(np.argmin(np.abs(ts - t)))])
