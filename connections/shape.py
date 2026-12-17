"""What one frame is made of, as an editor looking for a match would see it.

A graphic match is never about what a thing *is*. Notebook lines and the
ledges of a building match because both are evenly spaced parallel lines;
a plane and a bird match because both are one small dark figure on an empty
sky; a train window and a studio mirror match because both are a bright
rectangle inside the frame. So each frame is reduced to the things a match
can be built on, every one a measurement with its own strength:

    orient      which way its edges run, and how much they agree
    stripes     evenly spaced parallel lines: direction, spacing, how many
    converge    lines that run to one point (a road, a corridor, steps)
    horizon     one line across the whole frame, and how high it sits
    figure      one thing standing out from an even ground: where, how big
    frame       a rectangle inside the picture: a window, a mirror, a door
    palette     its few colours and how much of each
    layout      where the light and dark masses sit
    edges       its edge picture by direction, for laying one frame on another

All positions are 0..1 of the frame given, x right and y down. numpy only.
Every threshold is a prior.
"""

from __future__ import annotations

import math

import numpy as np

VERSION = 2           # of the readings below: kept readings of an older version are read again
EDGE_W = 40           # the edge picture's width (its height follows the frame), pixels
BINS = 18             # edge directions, 10 degrees each
STRIPE_MIN_LINES = 3.0
OBLIQUE_LO, OBLIQUE_HI = 12.0, 78.0     # lines this far from level or upright can show perspective


def gray(rgb: np.ndarray) -> np.ndarray:
    return (rgb.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)) / 255.0


def blur(g: np.ndarray, k: int = 1) -> np.ndarray:
    """A (2k+1) box blur, edges held."""
    if k <= 0:
        return g
    p = np.pad(g, k, mode="edge")
    c = np.cumsum(np.cumsum(p, axis=0), axis=1)
    c = np.pad(c, ((1, 0), (1, 0)))
    n = 2 * k + 1
    return (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / (n * n)


def grad(g: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(strength, direction 0..pi of the brightness change, gx, gy). A line
    runs at right angles to its direction."""
    s = blur(g, 1)
    gy, gx = np.gradient(s)
    mag = np.hypot(gx, gy)
    ang = np.mod(np.arctan2(gy, gx), np.pi)
    return mag, ang, gx, gy


def orient(mag: np.ndarray, ang: np.ndarray) -> np.ndarray:
    k = np.minimum((ang / np.pi * BINS).astype(int), BINS - 1)
    h = np.bincount(k.ravel(), weights=mag.ravel(), minlength=BINS)
    return (h / (h.sum() + 1e-9)).astype(np.float32)


def hog(mag: np.ndarray, ang: np.ndarray, cells: int = 4, bins: int = 6) -> np.ndarray:
    """Edge directions by where they are in the frame: the frame's geometry as one vector."""
    h, w = mag.shape
    yy = np.minimum(np.arange(h) * cells // h, cells - 1)[:, None]
    xx = np.minimum(np.arange(w) * cells // w, cells - 1)[None, :]
    k = np.minimum((ang / np.pi * bins).astype(int), bins - 1)
    idx = (yy * cells + xx) * bins + k
    v = np.bincount(idx.ravel(), weights=mag.ravel(), minlength=cells * cells * bins).astype(np.float32)
    v = np.sqrt(v)
    return v / (np.linalg.norm(v) + 1e-9)


def edges(mag: np.ndarray, ang: np.ndarray, w: int = EDGE_W) -> np.ndarray:
    """(4, h, w): edge strength in four directions, small. Two frames whose
    edge pictures lie on each other have the same lines in the same places."""
    H, W = mag.shape
    h = max(8, int(round(w * H / W)))
    ch = np.minimum((np.mod(ang + np.pi / 8, np.pi) / (np.pi / 4)).astype(int), 3)
    ys = np.minimum(np.arange(H) * h // H, h - 1)[:, None]
    xs = np.minimum(np.arange(W) * w // W, w - 1)[None, :]
    idx = (ch * h + ys) * w + xs
    e = np.bincount(idx.ravel(), weights=mag.ravel(), minlength=4 * h * w).reshape(4, h, w).astype(np.float32)
    e = np.stack([blur(c, 1) for c in e])
    return e / (np.sqrt((e ** 2).sum()) + 1e-9)


def _autocorr(p: np.ndarray) -> np.ndarray:
    p = p - p.mean()
    n = len(p)
    f = np.fft.rfft(p, 2 * n)
    ac = np.fft.irfft(f * np.conj(f))[:n]
    return ac / (ac[0] + 1e-9)


def stripes(mag: np.ndarray, ang: np.ndarray) -> dict:
    """Evenly spaced parallel lines. `strength` 0..1 is how regular the
    spacing is times how much of the frame's edges belong to them; `angle` is
    the lines' own direction in degrees (0 = level, 90 = upright); `period`
    their spacing as a share of the frame's short side; `lines` how many
    cross the frame."""
    o = orient(mag, ang)
    k = int(np.argmax(o))
    share = float(o[k] + o[(k - 1) % BINS] + o[(k + 1) % BINS])
    theta = (k + 0.5) * np.pi / BINS
    d = np.abs(np.mod(ang - theta + np.pi / 2, np.pi) - np.pi / 2)
    wgt = mag * (d < np.pi / 12)
    # the direction to a fraction of a degree: a tenth of the frame off and the lines smear into each other
    if wgt.sum() > 0:
        theta = float(np.mod(0.5 * np.arctan2((wgt * np.sin(2 * ang)).sum(), (wgt * np.cos(2 * ang)).sum()), np.pi))
    h, w = mag.shape
    yy, xx = np.mgrid[0:h, 0:w]
    u = xx * math.cos(theta) + yy * math.sin(theta)
    u = np.round(u - u.min()).astype(int)
    prof = np.bincount(u.ravel(), weights=wgt.ravel())
    cnt = np.bincount(u.ravel()).astype(np.float32)
    prof = prof / np.maximum(cnt, 1.0)
    L = len(prof)
    out = {"strength": 0.0, "angle": float(np.degrees(theta + np.pi / 2) % 180.0), "period": 0.0, "lines": 0.0, "share": share}
    if L < 12 or prof.sum() <= 0:
        return out
    ac = _autocorr(prof)
    best, lag = 0.0, 0
    for j in range(3, L // int(STRIPE_MIN_LINES)):
        if ac[j] > ac[j - 1] and ac[j] >= ac[j + 1] and ac[j] > best:
            # a real rhythm comes round again at twice the spacing
            again = ac[2 * j] if 2 * j < L else 0.0
            if again > 0.4 * ac[j]:
                best, lag = float(ac[j]), j
    if lag:
        out.update(strength=float(max(0.0, best) * min(1.0, share / 0.5)), period=lag / float(min(h, w)), lines=L / lag)
    return out


def converge(mag: np.ndarray, ang: np.ndarray) -> dict:
    """Lines that run to one point. `strength` 0..1: the share of the frame's
    slanted edges that point at (`x`, `y`), counted only as far as lines come
    in from both sides (one diagonal is not a perspective)."""
    h, w = mag.shape
    deg = np.degrees(np.mod(ang + np.pi / 2, np.pi))             # the line's own direction
    lean = np.minimum(deg, 180.0 - deg)
    obl = (lean > OBLIQUE_LO) & (lean < OBLIQUE_HI)
    wgt = mag * obl
    total = float(mag.sum()) + 1e-9
    share = float(wgt.sum()) / total
    out = {"strength": 0.0, "x": 0.5, "y": 0.5, "oblique": share}
    if share < 0.08:
        return out
    flat = wgt.ravel()
    n = min(600, int((flat > 0).sum()))
    if n < 40:
        return out
    pick = np.argpartition(flat, -n)[-n:]
    py, px = np.divmod(pick, w)
    pw = flat[pick]
    a = ang.ravel()[pick]
    dx, dy = -np.sin(a), np.cos(a)                                 # along the line
    rising = (dx * dy) < 0                                         # which way it leans on screen
    def votes(gx: np.ndarray, gy: np.ndarray, sigma: float):
        VX, VY = np.meshgrid(gx, gy)
        rx = VX.ravel()[:, None] - px[None, :]
        ry = VY.ravel()[:, None] - py[None, :]
        dist = np.hypot(rx, ry) + 1e-6
        sin = np.abs(rx * dy[None, :] - ry * dx[None, :]) / dist
        vote = np.exp(-(sin / sigma) ** 2) * pw[None, :] * (dist > 0.08 * w)
        up = vote[:, rising].sum(axis=1)
        dn = vote[:, ~rising].sum(axis=1)
        return 2.0 * np.minimum(up, dn) / (pw.sum() + 1e-9), VX.ravel(), VY.ravel()
    # coarse over the frame and a little beyond it, then fine around the best point
    both, VX, VY = votes(np.linspace(-0.15, 1.15, 12) * w, np.linspace(-0.15, 1.15, 12) * h, 0.16)
    k = int(np.argmax(both))
    cx, cy = VX[k], VY[k]
    fine, FX, FY = votes(cx + np.linspace(-0.07, 0.07, 7) * w, cy + np.linspace(-0.07, 0.07, 7) * h, 0.06)
    j = int(np.argmax(fine))
    # against what any point collects from edges this slanted: lines in all directions point everywhere a little
    lift = float(fine[j] - np.median(both) * 0.4)
    out.update(strength=float(max(0.0, min(1.0, (lift - 0.12) / 0.5)) * min(1.0, share / 0.25)),
               x=float(FX[j] / w), y=float(FY[j] / h), raw=lift)
    return out


def horizon(gy: np.ndarray, mag: np.ndarray) -> dict:
    """One line across the frame: `y` where, `strength` 0..1 how much it owns the frame."""
    h, w = gy.shape
    row = np.abs(gy.mean(axis=1))                 # the same change all the way across
    lo, hi = int(0.12 * h), int(0.88 * h)
    if hi - lo < 3:
        return {"strength": 0.0, "y": 0.5}
    k = lo + int(np.argmax(row[lo:hi]))
    s = float(row[k] / (mag.mean() + 1e-6))
    # ...and it has to be there all the way: the top of a window is a line across half the frame
    band = gy[max(0, k - 1):k + 2]
    sign = np.sign(gy[k].mean())
    cover = float(((band * sign).max(axis=0) > 0.4 * row[k]).mean())
    return {"strength": float(max(0.0, min(1.0, (s - 1.0) / 3.0)) * max(0.0, min(1.0, (cover - 0.7) / 0.25))), "y": (k + 0.5) / h}


def _largest(mask: np.ndarray) -> tuple[np.ndarray, int]:
    """The largest 4-connected blob of a small boolean mask."""
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    best, best_n, cur = 0, 0, 0
    for y0, x0 in zip(*np.nonzero(mask)):
        if lab[y0, x0]:
            continue
        cur += 1
        stack, n = [(y0, x0)], 0
        lab[y0, x0] = cur
        while stack:
            y, x = stack.pop()
            n += 1
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = cur
                    stack.append((yy, xx))
        if n > best_n:
            best, best_n = cur, n
    return lab == best, best_n


def figure(rgb: np.ndarray) -> dict:
    """One thing standing out from an even ground: a plane on the sky, a cup
    on a table, a person against a wall. `isolated` 0..1 is how clean the
    ground is times how much of what stands out is one piece."""
    from .frames import resize
    h0, w0 = rgb.shape[:2]
    w = 48
    h = max(8, int(round(w * h0 / w0)))
    im = resize(rgb, w, h).astype(np.float32)
    b = max(1, int(0.1 * min(h, w)))
    ring = np.concatenate([im[:b].reshape(-1, 3), im[-b:].reshape(-1, 3), im[:, :b].reshape(-1, 3), im[:, -b:].reshape(-1, 3)])
    ground = np.median(ring, axis=0)
    dist = np.sqrt(((im - ground) ** 2).sum(axis=2))
    even = float((np.sqrt(((ring - ground) ** 2).sum(axis=1)) < 30.0).mean())     # the ring agrees on one colour
    out = {"isolated": 0.0, "x": 0.5, "y": 0.5, "w": 0.0, "h": 0.0, "area": 0.0, "ground": even}
    thr = max(38.0, float(dist.mean() + 1.2 * dist.std()))
    mask = dist > thr
    n_all = int(mask.sum())
    if n_all < 3:
        return out
    blob, n = _largest(mask)
    ys, xs = np.nonzero(blob)
    area = n / float(h * w)
    one = n / float(n_all)
    out.update(x=float((xs.mean() + 0.5) / w), y=float((ys.mean() + 0.5) / h),
               w=float((xs.max() - xs.min() + 1) / w), h=float((ys.max() - ys.min() + 1) / h), area=area,
               isolated=float(max(0.0, min(1.0, (even - 0.5) / 0.4)) * one * (1.0 if 0.002 < area < 0.3 else 0.0)))
    return out


def _peaks(p: np.ndarray, gap: int, k: int = 4) -> list[int]:
    out: list[int] = []
    for i in np.argsort(p)[::-1]:
        if all(abs(int(i) - j) >= gap for j in out):
            out.append(int(i))
        if len(out) >= k:
            break
    return out


def frame_in_frame(mag: np.ndarray, ang: np.ndarray) -> dict:
    """A rectangle inside the picture (a window, a mirror, a doorway, a
    screen). `strength` 0..1: how much of each of its four sides is really
    drawn, times how strong the weakest side is against the frame's edges.
    A side is judged along its own length only: a screen's edge runs a
    quarter of the frame's height, and averaged down the whole column it
    would vanish (it did, on real lecture-hall screens)."""
    h, w = mag.shape
    c, s = np.abs(np.cos(ang)), np.abs(np.sin(ang))
    upright = mag * (c > 0.92)                    # a brightness change sideways = an upright line
    level = mag * (s > 0.92)
    col, row = upright.mean(axis=0), level.mean(axis=1)
    base = float(mag.mean()) + 1e-6
    out = {"strength": 0.0, "x0": 0.0, "y0": 0.0, "x1": 1.0, "y1": 1.0}
    m = 2
    cmed, rmed = float(np.median(col)) + 1e-6, float(np.median(row)) + 1e-6
    xs = [x + m for x in _peaks(col[m:w - m], max(2, w // 10), 5) if col[x + m] > max(2.5 * cmed, 0.35 * base)]
    ys = [y + m for y in _peaks(row[m:h - m], max(2, h // 10), 6) if row[y + m] > max(2.5 * rmed, 0.35 * base)]
    best = 0.0
    for i, xa in enumerate(xs):
        for xb in xs[i + 1:]:
            x0, x1 = sorted((xa, xb))
            if not 0.2 <= (x1 - x0) / w <= 0.92:
                continue
            for j, ya in enumerate(ys):
                for yb in ys[j + 1:]:
                    y0, y1 = sorted((ya, yb))
                    if not 0.12 <= (y1 - y0) / h <= 0.92:
                        continue
                    sides = [upright[y0:y1, max(0, x0 - 1):x0 + 2].max(axis=1), upright[y0:y1, max(0, x1 - 1):x1 + 2].max(axis=1),
                             level[max(0, y0 - 1):y0 + 2, x0:x1].max(axis=0), level[max(0, y1 - 1):y1 + 2, x0:x1].max(axis=0)]
                    drawn = min(float((sd > base).mean()) for sd in sides)
                    power = min(float(sd.mean()) for sd in sides) / base
                    sc = max(0.0, (drawn - 0.5) / 0.4) * min(1.0, max(0.0, (power - 1.0) / 2.0))
                    if sc > best:
                        best = sc
                        out.update(strength=float(min(1.0, sc)), x0=x0 / w, y0=y0 / h, x1=x1 / w, y1=y1 / h)
    return out


def palette(rgb: np.ndarray, k: int = 4) -> dict:
    """Its few colours (k-means on a small copy) and how the whole frame reads:
    bright 0..1, warm -1..1 (red over blue), sat 0..1."""
    from .frames import resize
    im = resize(rgb, 24, 24).reshape(-1, 3).astype(np.float32)
    lum = im @ np.array([0.299, 0.587, 0.114], np.float32)
    cen = im[np.argsort(lum)[np.linspace(0, len(im) - 1, k).astype(int)]].copy()
    for _ in range(6):
        d = ((im[:, None, :] - cen[None, :, :]) ** 2).sum(axis=2)
        a = d.argmin(axis=1)
        for j in range(k):
            if (a == j).any():
                cen[j] = im[a == j].mean(axis=0)
    wts = np.bincount(a, minlength=k) / float(len(im))
    o = np.argsort(wts)[::-1]
    mx, mn = im.max(axis=1), im.min(axis=1)
    return {"colours": cen[o].round(1).tolist(), "weights": wts[o].round(3).tolist(), "bright": float(lum.mean() / 255.0),
            "warm": float((im[:, 0] - im[:, 2]).mean() / 255.0), "sat": float(((mx - mn) / (mx + 1.0)).mean())}


def palette_gap(a: dict, b: dict) -> float:
    """0 = the same colours in the same amounts; about 1 = nothing shared."""
    ca, cb = np.array(a["colours"], np.float32), np.array(b["colours"], np.float32)
    wa, wb = np.array(a["weights"], np.float32), np.array(b["weights"], np.float32)
    d = np.sqrt(((ca[:, None, :] - cb[None, :, :]) ** 2).sum(axis=2)) / 255.0
    return float(0.5 * ((d.min(axis=1) * wa).sum() + (d.min(axis=0) * wb).sum()) / 0.6)


def layout(rgb: np.ndarray) -> np.ndarray:
    """Where the light and dark masses sit (8 x 8), with the colour of each quarter."""
    from .frames import resize
    g = resize(gray(rgb), 8, 8).ravel()
    g = (g - g.mean()) / (g.std() + 1e-6)
    c = resize(rgb, 4, 4).astype(np.float32).reshape(-1, 3) / 255.0
    ch = np.concatenate([c[:, 0] - c[:, 1], (c[:, 0] + c[:, 1]) / 2 - c[:, 2]])
    v = np.concatenate([g, 2.0 * ch]).astype(np.float32)
    return v / (np.linalg.norm(v) + 1e-9)


def read(rgb: np.ndarray, full: bool = True) -> dict:
    """Everything above for one frame. `full` False leaves out the slower
    readings (figure, frame within the frame, where lines converge)."""
    g = gray(rgb)
    mag, ang, _gx, gy = grad(g)
    out = {"orient": orient(mag, ang), "hog": hog(mag, ang), "edges": edges(mag, ang), "stripes": stripes(mag, ang),
           "horizon": horizon(gy, mag), "palette": palette(rgb), "layout": layout(rgb),
           "detail": float(mag.mean() * 255.0)}
    if full:
        out.update(converge=converge(mag, ang), figure=figure(rgb), frame=frame_in_frame(mag, ang))
    return out


# --------------------------------------------------------------------------
# laying one frame on another
# --------------------------------------------------------------------------

SCALES = (0.8, 0.9, 1.0, 1.1, 1.25)     # how much the first frame may be pushed in or pulled back to fit
MAX_SHIFT = 0.12                         # ...and slid, as a share of the frame


def _zoom(e: np.ndarray, s: float) -> np.ndarray:
    """An edge picture pushed in (s > 1) or pulled back about its centre, same size."""
    if abs(s - 1.0) < 1e-3:
        return e
    _, h, w = e.shape
    ys = (np.arange(h) + 0.5 - h / 2) / s + h / 2 - 0.5
    xs = (np.arange(w) + 0.5 - w / 2) / s + w / 2 - 0.5
    ok = ((ys >= 0) & (ys <= h - 1))[:, None] & ((xs >= 0) & (xs <= w - 1))[None, :]
    yi = np.clip(np.round(ys).astype(int), 0, h - 1)
    xi = np.clip(np.round(xs).astype(int), 0, w - 1)
    return e[:, yi][:, :, xi] * ok[None]


def align(ea: np.ndarray, eb: np.ndarray, scales=SCALES, max_shift: float = MAX_SHIFT) -> dict:
    """How well the first frame's edge picture lies on the second's once it
    is pushed in / out and slid. `score` -1..1 (1 = the same lines in the
    same places); `scale`, `dx`, `dy` (shares of the frame; the first frame
    moved by this lands on the second); `plain` the score with nothing moved."""
    if ea.shape != eb.shape:
        raise ValueError("align: two edge pictures of different shape (compare frames in one view)")
    _, h, w = eb.shape
    b = eb - eb.mean(axis=(1, 2), keepdims=True)
    nb = math.sqrt(float((b ** 2).sum())) + 1e-9
    fb = np.conj(np.fft.rfft2(b))
    my, mx = max(1, int(round(max_shift * h))), max(1, int(round(max_shift * w)))
    best = {"score": -1.0, "scale": 1.0, "dx": 0.0, "dy": 0.0, "plain": 0.0}
    for s in scales:
        a = _zoom(ea, s)
        a = a - a.mean(axis=(1, 2), keepdims=True)
        na = math.sqrt(float((a ** 2).sum())) + 1e-9
        cc = np.fft.irfft2(np.fft.rfft2(a) * fb, s=(h, w)).sum(axis=0) / (na * nb)
        if abs(s - 1.0) < 1e-3:
            best["plain"] = float(cc[0, 0])
        # cc[dy, dx]: a rolled by (-dy, -dx) on b; look only at small moves
        rows, cols = np.arange(-my, my + 1), np.arange(-mx, mx + 1)
        sub = cc[np.ix_(rows % h, cols % w)]
        k = int(np.argmax(sub))
        v = float(sub.flat[k])
        if v > best["score"]:
            best.update(score=v, scale=float(s), dx=-float(cols[k % len(cols)]) / w, dy=-float(rows[k // len(cols)]) / h)
    return best


def lands(ea: np.ndarray, eb: np.ndarray, scale: float = 1.0) -> float:
    """How well the first frame lies on the second pushed in by `scale` and
    not slid at all: what a push into the middle of the frame can reach."""
    a = _zoom(ea, scale)
    a = a - a.mean(axis=(1, 2), keepdims=True)
    b = eb - eb.mean(axis=(1, 2), keepdims=True)
    return float((a * b).sum() / (math.sqrt(float((a ** 2).sum())) * math.sqrt(float((b ** 2).sum())) + 1e-9))
