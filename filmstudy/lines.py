"""How a frame is composed, as far as numbers can say.

Four readings of one small luma frame, each chosen because a cut can
*match* on it:

  layout     the frame as a coarse map of light and dark. Two frames with
             the same map are a graphic match whatever they show.
  symmetry   how alike the left and right halves are. A centred corridor,
             a road dead ahead, a face square to the lens.
  lines      the direction most edges run, and how strongly.
  vanishing  where the slanted lines of the frame meet, when they do: the
             point a road, a corridor or a pair of rails leads the eye to.

None of this knows what is in the picture. Where the eye is drawn by a
person or an object is Apple's saliency reading (hear.py), kept beside
these as its own evidence. Every limit is a prior.
"""

from __future__ import annotations

import numpy as np

THUMB = (32, 14)          # layout map, cells across and down
VP_MIN_LINES = 60         # slanted edge points needed before a meeting point is looked for
VP_NEAR = 0.025           # a line passes "through" the point within this share of the frame width
VP_SUPPORT = 0.38         # share of slanted lines that must agree
VP_TRIES = 250
OBLIQUE = (10.0, 80.0)    # degrees from horizontal a line must slant to vote
COHERENT = 0.55           # how line-like a neighbourhood must be


def _box(a: np.ndarray, k: int) -> np.ndarray:
    """Mean over a k x k window, same shape (edges padded)."""
    p = k // 2
    x = np.pad(a, ((p, p), (p, p)), mode="edge").astype(np.float64)
    c = np.cumsum(np.cumsum(x, axis=0), axis=1)
    c = np.pad(c, ((1, 0), (1, 0)))
    h, w = a.shape
    return ((c[k:k + h, k:k + w] - c[:h, k:k + w] - c[k:k + h, :w] + c[:h, :w]) / (k * k)).astype(np.float32)


def thumb(grey: np.ndarray, size=THUMB) -> np.ndarray:
    """The frame as size[0] x size[1] cells of mean luma."""
    h, w = grey.shape
    ys = np.linspace(0, h, size[1] + 1).astype(int)
    xs = np.linspace(0, w, size[0] + 1).astype(int)
    g = grey.astype(np.float32)
    return np.array([[g[ys[r]:ys[r + 1], xs[c]:xs[c + 1]].mean() for c in range(size[0])]
                     for r in range(size[1])], dtype=np.float32)


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    a = a - a.mean(); b = b - b.mean()
    den = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / den) if den > 1e-6 else 0.0


def edges(grey: np.ndarray) -> np.ndarray:
    g = _box(grey.astype(np.float32), 3)
    e = np.zeros_like(g)
    e[1:-1, 1:-1] = np.abs(g[1:-1, 2:] - g[1:-1, :-2]) + np.abs(g[2:, 1:-1] - g[:-2, 1:-1])
    return e


def layout_match(a: np.ndarray, b: np.ndarray) -> dict:
    """How alike two frames are as shapes: their light maps, and their edge
    maps (the second ignores which side is bright, so a white shape on black
    matches a black one on white)."""
    return {"light": round(_corr(thumb(a), thumb(b)), 3),
            "edge": round(_corr(thumb(edges(a)), thumb(edges(b))), 3)}


def symmetry(grey: np.ndarray) -> float:
    t = thumb(grey)
    return round(_corr(t, t[:, ::-1]), 3)


def weight(grey: np.ndarray) -> dict:
    """Where the detail of the frame sits: the centre of its edge energy,
    0..1 from the top-left, and how spread it is."""
    e = edges(grey) ** 2
    s = float(e.sum())
    if s < 1e-6:
        return {"x": 0.5, "y": 0.5, "spread": 0.0}
    h, w = grey.shape
    yy, xx = np.mgrid[0:h, 0:w]
    x = float((e * xx).sum() / s) / w
    y = float((e * yy).sum() / s) / h
    sp = float(np.sqrt((e * (((xx / w) - x) ** 2 + ((yy / h) - y) ** 2)).sum() / s))
    return {"x": round(x, 3), "y": round(y, 3), "spread": round(sp, 3)}


def _tensor(grey: np.ndarray):
    g = _box(grey.astype(np.float32), 3)
    gx = np.zeros_like(g); gy = np.zeros_like(g)
    gx[:, 1:-1] = (g[:, 2:] - g[:, :-2]) / 2
    gy[1:-1, :] = (g[2:, :] - g[:-2, :]) / 2
    jxx = _box(gx * gx, 5); jyy = _box(gy * gy, 5); jxy = _box(gx * gy, 5)
    energy = jxx + jyy
    coh = np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2) / (energy + 1e-6)
    theta = 0.5 * np.arctan2(2 * jxy, jxx - jyy)       # direction of the gradient
    return energy, coh, theta


def lines(grey: np.ndarray) -> dict:
    """The direction most edges run (degrees from horizontal, -90..90, a
    line rising to the right is positive) and how much they agree (0..1)."""
    energy, coh, theta = _tensor(grey)
    w = energy * coh
    if float(w.sum()) < 1e-6:
        return {"angle": 0.0, "strength": 0.0}
    line = theta + np.pi / 2                            # edges run across the gradient
    c = float((w * np.cos(2 * line)).sum()); s = float((w * np.sin(2 * line)).sum())
    ang = 0.5 * np.degrees(np.arctan2(s, c))
    # image y grows downwards: flip so "rising to the right" is positive
    return {"angle": round(-ang, 1), "strength": round(float(np.hypot(c, s) / w.sum()), 3)}


def vanishing(grey: np.ndarray, seed: int = 0) -> dict | None:
    """Where the frame's slanted lines meet, as 0..1 of the frame (it may lie
    a little outside), with the share of those lines that pass through it.
    None when there are too few slanted lines or they don't agree."""
    h, w = grey.shape
    energy, coh, theta = _tensor(grey)
    line = theta + np.pi / 2
    slant = np.degrees(np.abs(np.arctan(np.tan(line))))
    ok = (coh >= COHERENT) & (slant >= OBLIQUE[0]) & (slant <= OBLIQUE[1])
    ok[:3, :] = ok[-3:, :] = False; ok[:, :3] = ok[:, -3:] = False
    if ok.sum() < VP_MIN_LINES:
        return None
    thr = np.percentile(energy[ok], 50)
    ok &= energy >= max(thr, 4.0)
    ys, xs = np.nonzero(ok)
    if len(xs) < VP_MIN_LINES:
        return None
    rng = np.random.default_rng(seed)
    if len(xs) > 600:
        pick = rng.choice(len(xs), 600, replace=False)
        ys, xs = ys[pick], xs[pick]
    px = xs.astype(np.float64); py = ys.astype(np.float64)
    dx = np.cos(line[ys, xs]).astype(np.float64); dy = np.sin(line[ys, xs]).astype(np.float64)
    near = VP_NEAR * w
    best, best_in = None, None
    n = len(px)
    for _ in range(VP_TRIES):
        i, j = rng.integers(0, n, 2)
        den = dx[i] * dy[j] - dy[i] * dx[j]
        if abs(den) < 0.05:                              # nearly parallel: they meet nowhere useful
            continue
        t = ((px[j] - px[i]) * dy[j] - (py[j] - py[i]) * dx[j]) / den
        X = px[i] + t * dx[i]; Y = py[i] + t * dy[i]
        if not (-0.5 * w <= X <= 1.5 * w and -0.75 * h <= Y <= 1.75 * h):
            continue
        dist = np.abs(dx * (Y - py) - dy * (X - px))
        inl = dist < near
        c = int(inl.sum())
        if best is None or c > best:
            best, best_in = c, inl
    if best is None or best / n < VP_SUPPORT:
        return None
    # least squares over the agreeing lines: the point closest to all of them
    nx, ny = -dy[best_in], dx[best_in]
    A = np.stack([nx, ny], axis=1); b = nx * px[best_in] + ny * py[best_in]
    sol, *_ = np.linalg.lstsq(A, b, rcond=None)
    # the agreeing lines must come from both sides of the point, or it is one edge, not a meeting
    side = np.sign(px[best_in] - sol[0])
    if abs(float(side.mean())) > 0.9:
        return None
    return {"x": round(float(sol[0]) / w, 3), "y": round(float(sol[1]) / h, 3),
            "support": round(best / n, 3), "lines": int(n)}


def describe(grey: np.ndarray) -> dict:
    return {"symmetry": symmetry(grey), "weight": weight(grey), "lines": lines(grey),
            "vanishing": vanishing(grey)}
