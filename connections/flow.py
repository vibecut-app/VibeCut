"""How the picture moves between two frames.

A cut hides best inside a movement: the eye is already travelling, and if
the next shot's picture travels the same way at about the same speed the
two read as one gesture. To cut that way the direction of travel has to be
known at the frame of the cut, on both sides. The index only keeps how
*much* a clip moves each second (frame differencing, no direction); this
reads direction from a reel (frames.py).

Between two frames the whole picture's slide is found by phase correlation,
then the same again on a 3 x 3 grid of tiles; a slide, a push in or out and
a turn are fitted to the tiles. What the fit leaves over (`resid`) is
movement that is not the camera's: something in the scene moving on its own.

Everything is in shares of the frame per second, as the viewer sees it:
`vx` > 0 = the picture travels right (the camera pans left), `vy` > 0 = it
travels down, `zoom` > 0 = it grows (a push in, or walking forward), `turn`
in radians per second. numpy only; priors throughout.
"""

from __future__ import annotations

import numpy as np

GRID = 3
MOVING = 0.06       # shares of the frame per second: under this the picture is holding [prior]
PUSHING = 0.05      # growth per second that reads as a push in / pull back [prior]


def _hann(h: int, w: int) -> np.ndarray:
    return np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)


def shift(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    """(dx, dy, sureness): how far the picture in `a` has travelled to become
    `b`, in pixels (right and down positive). Sureness 0..1 is the height of
    the correlation peak: near 1 for a clean slide, near 0 for two frames
    that are not the same picture moved."""
    h, w = a.shape
    win = _hann(h, w)
    fa = np.fft.rfft2((a - a.mean()) * win)
    fb = np.fft.rfft2((b - b.mean()) * win)
    r = fb * np.conj(fa)
    r /= np.abs(r) + 1e-9
    c = np.fft.irfft2(r, s=(h, w))
    k = int(np.argmax(c))
    py, px = divmod(k, w)
    peak = float(c[py, px])

    def fine(vm: float, v0: float, vp: float) -> float:      # the peak between pixels
        d = vm - 2 * v0 + vp
        return 0.0 if abs(d) < 1e-9 else float(np.clip(0.5 * (vm - vp) / d, -0.5, 0.5))
    sx = fine(c[py, (px - 1) % w], c[py, px], c[py, (px + 1) % w])
    sy = fine(c[(py - 1) % h, px], c[py, px], c[(py + 1) % h, px])
    dx = px + sx - (w if px > w // 2 else 0)
    dy = py + sy - (h if py > h // 2 else 0)
    return float(dx), float(dy), max(0.0, min(1.0, peak))


def between(a: np.ndarray, b: np.ndarray, fps: float) -> dict:
    """The movement from gray frame `a` to `b` (0..1 floats, same size)."""
    h, w = a.shape
    dx, dy, sure = shift(a, b)
    out = {"vx": dx / w * fps, "vy": dy / h * fps, "zoom": 0.0, "turn": 0.0, "resid": 0.0, "sure": sure,
           "change": float(np.abs(b - a).mean())}
    if sure < 0.03:
        return out
    # the tiles, with the whole picture's slide already taken out of `b`
    b0 = np.roll(b, (-int(round(dy)), -int(round(dx))), axis=(0, 1))
    th, tw = h // GRID, w // GRID
    if th < 12 or tw < 12:
        return out
    rows = []
    for i in range(GRID):
        for j in range(GRID):
            ta, tb = a[i * th:(i + 1) * th, j * tw:(j + 1) * tw], b0[i * th:(i + 1) * th, j * tw:(j + 1) * tw]
            if ta.std() < 0.01:
                continue                      # a flat tile says nothing
            ex, ey, es = shift(ta, tb)
            cx, cy = (j + 0.5) * tw - w / 2, (i + 0.5) * th - h / 2
            rows.append((cx, cy, ex, ey, es))
    if len(rows) < 5:
        return out
    r = np.array(rows, np.float32)
    cx, cy, ex, ey, wt = r.T
    wt = np.maximum(wt, 1e-3)
    # e = t + z * c + q * perp(c): solve for (tx, ty, z, q)
    A = np.zeros((2 * len(r), 4), np.float32)
    A[0::2, 0], A[0::2, 2], A[0::2, 3] = 1, cx, -cy
    A[1::2, 1], A[1::2, 2], A[1::2, 3] = 1, cy, cx
    y = np.empty(2 * len(r), np.float32)
    y[0::2], y[1::2] = ex, ey
    sw = np.sqrt(np.repeat(wt, 2))
    sol, *_ = np.linalg.lstsq(A * sw[:, None], y * sw, rcond=None)
    left = (A @ sol - y).reshape(-1, 2)
    out.update(vx=(dx + float(sol[0])) / w * fps, vy=(dy + float(sol[1])) / h * fps, zoom=float(sol[2]) * fps,
               turn=float(sol[3]) * fps, resid=float(np.sqrt((left ** 2).sum(axis=1)).mean() / w * fps))
    return out


def track(grays: np.ndarray, fps: float) -> dict[str, np.ndarray]:
    """The movement between each frame of a reel and the next: arrays one
    shorter than the reel, keyed as `between`."""
    keys = ("vx", "vy", "zoom", "turn", "resid", "sure", "change")
    rows = [between(grays[i], grays[i + 1], fps) for i in range(len(grays) - 1)]
    return {k: np.array([r[k] for r in rows], np.float32) for k in keys}


def around(tr: dict[str, np.ndarray], i: int, fps: float, side: str, span_s: float = 0.4) -> dict:
    """The movement just before reel frame `i` (`side` "out": what the viewer
    is watching as the shot is cut away from) or just after it ("in").
    Readings weigh by how sure each was; `sure` is their mean."""
    n = len(tr["vx"])
    k = max(1, int(round(span_s * fps)))
    lo, hi = (max(0, i - k), min(n, i)) if side == "out" else (max(0, i), min(n, i + k))
    if hi <= lo:
        return {"vx": 0.0, "vy": 0.0, "zoom": 0.0, "turn": 0.0, "resid": 0.0, "sure": 0.0, "speed": 0.0}
    w = np.maximum(tr["sure"][lo:hi], 1e-3)
    out = {k_: float((tr[k_][lo:hi] * w).sum() / w.sum()) for k_ in ("vx", "vy", "zoom", "turn", "resid")}
    out["sure"] = float(tr["sure"][lo:hi].mean())
    out["speed"] = float(np.hypot(out["vx"], out["vy"]))
    return out


def word(m: dict) -> str:
    """The movement in an editor's words, or "" when the picture holds."""
    said = []
    if m["speed"] >= MOVING:
        if abs(m["vx"]) >= abs(m["vy"]):
            said.append("the picture travels right (a pan left)" if m["vx"] > 0 else "the picture travels left (a pan right)")
        else:
            said.append("the picture travels down (a tilt up)" if m["vy"] > 0 else "the picture travels up (a tilt down)")
    if m["zoom"] >= PUSHING:
        said.append("pushing in")
    elif m["zoom"] <= -PUSHING:
        said.append("pulling back")
    return ", ".join(said)
