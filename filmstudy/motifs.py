"""What comes back: a colour carried from shot to shot, a picture returned to.

A montage holds together by more than its cuts. One accent colour running
through a string of different subjects (red bibs, red gates, orange robes)
makes them one sentence; a place returned to gives the film a spine.

  colour threads   three or more shots close together (at most one shot
                   between them without it) whose strongest saturated
                   colour is the same, held against the same shots in
                   random order (a film that is red throughout has red
                   runs by accident)
  returns          a shot whose picture matches an earlier one that is not
                   its neighbour: the same place or the same set-up again
"""

from __future__ import annotations

import numpy as np

from . import lines

HUES = 12
SAT_MIN = 0.45       # a pixel this saturated and this bright counts as coloured
VAL_MIN = 0.25
ACCENT_MIN = 0.03    # share of the frame the accent colour must cover [prior]
THREAD = 3
NAMES = ["red", "orange", "yellow", "lime", "green", "spring", "cyan", "azure", "blue", "violet", "magenta", "rose"]
RETURN_EDGE = 0.5
RETURN_COLOUR = 0.55


def accent(frame: np.ndarray) -> dict | None:
    """The strongest saturated colour in a frame and how much of it there is."""
    f = frame.astype(np.float32) / 255.0
    mx, mn = f.max(axis=2), f.min(axis=2)
    d = mx - mn
    sat = d / (mx + 1e-6)
    on = (sat >= SAT_MIN) & (mx >= VAL_MIN)
    if on.mean() < ACCENT_MIN:
        return None
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    h = np.where(mx == r, ((g - b) / (d + 1e-6)) % 6, np.where(mx == g, (b - r) / (d + 1e-6) + 2, (r - g) / (d + 1e-6) + 4)) / 6.0
    bins = np.floor(((h[on] + 0.5 / HUES) % 1.0) * HUES).astype(int) % HUES
    hist = np.bincount(bins, minlength=HUES) / on.size
    # a colour and its two neighbours on the wheel are one accent
    wide = hist + np.roll(hist, 1) + np.roll(hist, -1)
    k = int(np.argmax(wide))
    if wide[k] < ACCENT_MIN:
        return None
    return {"hue": k, "name": NAMES[k], "share": round(float(wide[k]), 3)}


def _near(a: int, b: int) -> bool:
    return min((a - b) % HUES, (b - a) % HUES) <= 1


def _runs(hues: list[int | None]) -> list[tuple[int, int, int]]:
    """(first, last, how many carry it): shots sharing an accent with at most
    one shot between them that does not."""
    out = []
    i = 0
    while i < len(hues):
        if hues[i] is None:
            i += 1
            continue
        j, n = i, 1
        while True:
            if j + 1 < len(hues) and hues[j + 1] is not None and _near(hues[j + 1], hues[i]):
                j += 1; n += 1
            elif j + 2 < len(hues) and hues[j + 2] is not None and _near(hues[j + 2], hues[i]):
                j += 2; n += 1
            else:
                break
        if n >= THREAD:
            out.append((i, j, n))
        i = j + 1
    return out


def threads(accents: list[dict | None], seed: int = 6) -> dict:
    hues = [a["hue"] if a else None for a in accents]
    runs = _runs(hues)
    in_runs = sum(n for _, _, n in runs)
    rng = np.random.default_rng(seed)
    arr = np.array([-1 if h is None else h for h in hues])
    null = []
    for _ in range(1000):
        p = rng.permutation(arr)
        null.append(sum(n for _, _, n in _runs([None if v < 0 else int(v) for v in p])))
    null = np.array(null)
    return {"threads": [{"first_shot": a, "last_shot": b, "shots": n, "span": b - a + 1, "colour": NAMES[hues[a]]}
                        for a, b, n in runs],
            "shots_in_threads": in_runs, "if_shuffled": round(float(null.mean()), 1),
            "p": round(float((null >= in_runs).mean()), 4)}


def returns(mids: list[np.ndarray], hists: list[np.ndarray]) -> list[dict]:
    """Shots whose picture matches an earlier, non-neighbouring shot."""
    edge = [lines.thumb(lines.edges(g)) for g in mids]
    out = []
    for j in range(len(mids)):
        best = None
        for i in range(j - 1):
            e = lines._corr(edge[i], edge[j])
            c = float(np.minimum(hists[i], hists[j]).sum())
            if e >= RETURN_EDGE and c >= RETURN_COLOUR and (best is None or e > best[1]):
                best = (i, e, c)
        if best:
            out.append({"shot": j, "returns_to": best[0], "outlines": round(best[1], 3), "colour": round(best[2], 3)})
    return out
