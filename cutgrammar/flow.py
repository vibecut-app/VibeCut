"""Which way the picture moves between two frames, and what the camera did.

`features.motion` is a frame difference: it says *how much* changed, never
which way. Editing decisions hang on the direction. A cut between two pans
to the right carries the eye across; the same two shots with one reversed
stop it dead. A push-in that continues through three locations is one
gesture; three unrelated moves are three shots. So this module measures
direction, on the same small frames everything else uses.

The method is phase correlation, twice: once on the whole frame (one shift,
robust to very large moves) and once on a grid of overlapping cells (a
coarse flow field). A camera model -- shift, zoom, roll -- is fitted to the
cells, and what the model can't explain is left as local motion: the
subject moving inside a steady frame.

Conventions, shared with features.motion: every per-frame array has one
value per frame and index i describes the change INTO frame i (index 0 is
zero). Shifts are in analysis pixels and say where the *picture content*
went: dx > 0 is content moving right, which is the camera panning left.
zoom > 0 is content spreading outwards from the centre -- a push-in or a
zoom in. `camera()` turns these into the words an editor uses.

numpy only. Every threshold that turns a number into a word is a prior.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

GRID = (7, 3)        # cells across, down
CELL = (64, 52)      # cell width, height in analysis pixels (the grid overlaps by about half)
FLAT_STD = 3.0       # a cell with less luma spread than this has nothing to follow
MIN_PEAK = 0.06      # a correlation peak under this is noise, not a shift
LOWPASS = 0.22       # cycles/pixel: compression noise above this is ignored
CHUNK = 192          # frame pairs worked on at once (memory)

# words
PAN_MIN = 0.02       # frame widths per second: slower than this is a steady frame [prior]
ZOOM_MIN = 0.03      # relative size change per second [prior]
ROLL_MIN = 0.02      # radians per second [prior]
WHIP = 1.5           # frame widths per second: a whip pan [prior]


def _window(h: int, w: int) -> np.ndarray:
    return (np.hanning(h)[:, None] * np.hanning(w)[None, :]).astype(np.float32)


def _weights(h: int, w: int) -> np.ndarray:
    """Gaussian low-pass over the rfft2 grid. Phase correlation whitens the
    spectrum, so without this the block noise of a compressed file votes as
    loudly as the picture does."""
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.rfftfreq(w)[None, :]
    return np.exp(-(fx * fx + fy * fy) / (2 * LOWPASS * LOWPASS)).astype(np.float32)


def shifts(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Phase correlation of stacks. a, b: (..., H, W) float32, same shape.

    Returns (dx, dy, peak): b is a moved by (dx, dy) pixels; peak in 0..1 is
    how much of the picture agrees on that one shift.
    """
    h, w = a.shape[-2:]
    win = _window(h, w)
    wt = _weights(h, w)
    fa = np.fft.rfft2((a - a.mean(axis=(-2, -1), keepdims=True)) * win)
    fb = np.fft.rfft2((b - b.mean(axis=(-2, -1), keepdims=True)) * win)
    r = np.conj(fa) * fb
    r /= np.abs(r) + 1e-6
    r *= wt
    c = np.fft.irfft2(r, s=(h, w))
    # the weights' own inverse transform peaks at this value for a perfect shift
    norm = float(np.fft.irfft2(wt.astype(np.complex64), s=(h, w))[0, 0])
    flat = c.reshape(*c.shape[:-2], h * w)
    k = flat.argmax(axis=-1)
    peak = np.take_along_axis(flat, k[..., None], axis=-1)[..., 0] / norm
    py, px = k // w, k % w

    def sub(axis_len: int, p: np.ndarray, along_x: bool) -> np.ndarray:
        """Parabola through the peak and its two neighbours on one axis."""
        lo, hi = (p - 1) % axis_len, (p + 1) % axis_len
        if along_x:
            y0 = np.take_along_axis(flat, (py * w + lo)[..., None], axis=-1)[..., 0]
            y2 = np.take_along_axis(flat, (py * w + hi)[..., None], axis=-1)[..., 0]
        else:
            y0 = np.take_along_axis(flat, (lo * w + px)[..., None], axis=-1)[..., 0]
            y2 = np.take_along_axis(flat, (hi * w + px)[..., None], axis=-1)[..., 0]
        y1 = peak * norm
        den = y0 - 2 * y1 + y2
        off = np.where(np.abs(den) > 1e-9, 0.5 * (y0 - y2) / np.where(np.abs(den) > 1e-9, den, 1), 0.0)
        return np.clip(off, -0.5, 0.5)

    dx = px + sub(w, px, True)
    dy = py + sub(h, py, False)
    dx = np.where(dx > w / 2, dx - w, dx)
    dy = np.where(dy > h / 2, dy - h, dy)
    return dx.astype(np.float32), dy.astype(np.float32), np.clip(peak, 0, 1).astype(np.float32)


def cell_origins(h: int, w: int, grid=GRID, cell=CELL) -> tuple[np.ndarray, np.ndarray, int, int]:
    """Top-left corners of the cells, and the cell size actually used (a
    frame smaller than a cell gets smaller cells)."""
    cw, ch = min(cell[0], w), min(cell[1], h)
    xs = np.linspace(0, w - cw, grid[0]).round().astype(int)
    ys = np.linspace(0, h - ch, grid[1]).round().astype(int)
    return xs, ys, cw, ch


def _cells(y: np.ndarray, xs, ys, cw, ch) -> np.ndarray:
    """(n, H, W) -> (n, rows, cols, ch, cw) views stacked."""
    return np.stack([np.stack([y[:, r:r + ch, c:c + cw] for c in xs], axis=1) for r in ys], axis=1)


@dataclass
class Flow:
    """Per frame, describing the change INTO that frame. Lengths n_frames."""
    width: int
    height: int
    gdx: np.ndarray      # whole-frame shift, pixels
    gdy: np.ndarray
    gpeak: np.ndarray    # 0..1
    tx: np.ndarray       # camera model: shift, pixels
    ty: np.ndarray
    zoom: np.ndarray     # relative size change per frame (0.01 = 1% bigger)
    roll: np.ndarray     # radians per frame, positive = content turning clockwise on screen
    conf: np.ndarray     # 0..1: share of the textured cells the model explains
    cells: np.ndarray    # (n, rows, cols, 2) raw cell shifts (dx, dy)
    peaks: np.ndarray    # (n, rows, cols)
    local: np.ndarray    # (n, rows, cols) what the model doesn't explain, pixels
    cx: np.ndarray       # cell centres, pixels (cols,)
    cy: np.ndarray       # (rows,)

    @property
    def speed(self) -> np.ndarray:
        """Camera shift as a share of the frame width per frame."""
        return np.hypot(self.tx, self.ty) / self.width


def fit(cells: np.ndarray, weight: np.ndarray, cx: np.ndarray, cy: np.ndarray,
        w: int, h: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Shift + zoom + roll fitted to cell shifts, robustly.

    cells (n, R, C, 2), weight (n, R, C). Returns params (n, 4) = tx, ty,
    zoom, roll; the per-cell misfit in pixels (n, R, C); and the share of
    weight the model explains (n,).

    u = tx + zoom * x - roll * y,  v = ty + zoom * y + roll * x, about the centre.
    """
    n = len(cells)
    X, Y = np.meshgrid(cx - w / 2, cy - h / 2)                 # (R, C)
    x, y = X.ravel(), Y.ravel()
    k = len(x)
    A = np.zeros((2 * k, 4), dtype=np.float64)
    A[:k, 0] = 1; A[:k, 2] = x; A[:k, 3] = -y
    A[k:, 1] = 1; A[k:, 2] = y; A[k:, 3] = x
    u = cells[..., 0].reshape(n, k).astype(np.float64)
    v = cells[..., 1].reshape(n, k).astype(np.float64)
    obs = np.concatenate([u, v], axis=1)                        # (n, 2k)
    w0 = weight.reshape(n, k).astype(np.float64)
    wt = w0.copy()
    p = np.zeros((n, 4))
    miss = np.zeros((n, k))
    for _ in range(4):
        W = np.concatenate([wt, wt], axis=1)                    # (n, 2k)
        AtWA = np.einsum("ki,nk,kj->nij", A, W, A) + 1e-6 * np.eye(4)
        AtWy = np.einsum("ki,nk->ni", A, W * obs)
        p = np.linalg.solve(AtWA, AtWy[..., None])[..., 0]
        res = obs - p @ A.T
        miss = np.hypot(res[:, :k], res[:, k:])
        # scale: the typical misfit of the cells that count, never under half a pixel
        s = np.array([np.median(m[ww > 0]) if (ww > 0).any() else 1.0 for m, ww in zip(miss, w0)])
        s = np.maximum(1.4826 * s, 0.5)[:, None]
        wt = w0 / (1.0 + (miss / (2.0 * s)) ** 2)
    total = w0.sum(axis=1)
    good = (w0 * (miss < 1.5)).sum(axis=1)
    share = np.where(total > 0, good / np.maximum(total, 1e-9), 0.0)
    # with fewer than three cells to go on, zoom and roll are not determined
    few = (w0 > 0).sum(axis=1) < 3
    p[few, 2:] = 0.0
    return p, miss.reshape(cells.shape[:3]), share


def measure(grey: np.ndarray, verbose: bool = False) -> Flow:
    """Flow for every frame of a film. grey: (n, H, W) uint8 or float luma."""
    n, h, w = grey.shape
    xs, ys, cw, ch = cell_origins(h, w)
    R, C = len(ys), len(xs)
    gdx = np.zeros(n, np.float32); gdy = np.zeros(n, np.float32); gpk = np.zeros(n, np.float32)
    cells = np.zeros((n, R, C, 2), np.float32)
    peaks = np.zeros((n, R, C), np.float32)
    tex = np.zeros((n, R, C), np.float32)
    for a in range(0, n - 1, CHUNK):
        y = grey[a:a + CHUNK + 1].astype(np.float32)
        dx, dy, pk = shifts(y[:-1], y[1:])
        m = len(dx)
        gdx[a + 1:a + 1 + m], gdy[a + 1:a + 1 + m], gpk[a + 1:a + 1 + m] = dx, dy, pk
        ca = _cells(y, xs, ys, cw, ch)
        dx, dy, pk = shifts(ca[:-1], ca[1:])
        cells[a + 1:a + 1 + m, ..., 0] = dx
        cells[a + 1:a + 1 + m, ..., 1] = dy
        peaks[a + 1:a + 1 + m] = pk
        tex[a + 1:a + 1 + m] = np.minimum(ca[:-1].std(axis=(-2, -1)), ca[1:].std(axis=(-2, -1)))
        if verbose and a % (CHUNK * 8) == 0:
            print(f"    flow {a}/{n}")
    weight = np.where((tex >= FLAT_STD) & (peaks >= MIN_PEAK), peaks, 0.0)
    cx = xs + cw / 2.0
    cy = ys + ch / 2.0
    p, miss, share = fit(cells, weight, cx, cy, w, h)
    # a frame with nothing to follow keeps the whole-frame shift and claims no more
    blind = weight.sum(axis=(1, 2)) <= 0
    p[blind, 0], p[blind, 1] = gdx[blind], gdy[blind]
    local = np.where(weight > 0, miss, 0.0).astype(np.float32)
    f = Flow(w, h, gdx, gdy, gpk, p[:, 0].astype(np.float32), p[:, 1].astype(np.float32),
             p[:, 2].astype(np.float32), p[:, 3].astype(np.float32), share.astype(np.float32),
             cells, peaks, local, cx, cy)
    for arr in (f.tx, f.ty, f.zoom, f.roll, f.conf, f.gdx, f.gdy, f.gpeak):
        arr[0] = 0.0
    return f


def matched(a: np.ndarray, b: np.ndarray, dx: float, dy: float) -> float:
    """How alike two frames are once b's shift is taken out: the correlation
    of their luma over the part both show, -1..1. A continuing shot stays
    high however fast the camera moves; a new picture doesn't."""
    h, w = a.shape
    ix, iy = int(round(dx)), int(round(dy))
    if abs(ix) > w * 0.6 or abs(iy) > h * 0.6:
        ix = iy = 0
    ax0, ax1 = max(0, -ix), min(w, w - ix)
    ay0, ay1 = max(0, -iy), min(h, h - iy)
    pa = a[ay0:ay1, ax0:ax1].astype(np.float32)
    pb = b[ay0 + iy:ay1 + iy, ax0 + ix:ax1 + ix].astype(np.float32)
    if pa.size < 64:
        return 0.0
    pa = pa - pa.mean(); pb = pb - pb.mean()
    den = float(np.sqrt((pa * pa).sum() * (pb * pb).sum()))
    return float((pa * pb).sum() / den) if den > 1e-6 else 0.0


def camera(f: Flow, a: int, b: int, fps: float) -> dict:
    """What the camera did over frames [a, b): numbers per second, and words.

    The median over the stretch, so one bad frame doesn't name the move.
    Words describe the camera, not the content: content sliding left is a
    pan right.
    """
    a = max(a, 1)
    if b - a < 1:
        return {"pan": 0.0, "tilt": 0.0, "zoom": 0.0, "roll": 0.0, "speed": 0.0, "conf": 0.0, "words": []}
    sl = slice(a, b)
    pan = -float(np.median(f.tx[sl])) / f.width * fps        # + = camera moves right
    tilt = float(np.median(f.ty[sl])) / f.width * fps        # + = camera tilts up (content moves down)
    zoom = float(np.median(f.zoom[sl])) * fps
    roll = float(np.median(f.roll[sl])) * fps
    speed = float(np.median(np.hypot(f.tx[sl], f.ty[sl]))) / f.width * fps
    conf = float(np.median(f.conf[sl]))
    words: list[str] = []
    if speed >= WHIP:
        words.append("whip")
    if abs(pan) >= PAN_MIN and abs(pan) >= abs(tilt):
        words.append("moves right" if pan > 0 else "moves left")
    elif abs(tilt) >= PAN_MIN:
        words.append("tilts up" if tilt > 0 else "tilts down")
    if abs(zoom) >= ZOOM_MIN:
        words.append("pushes in" if zoom > 0 else "pulls out")
    if abs(roll) >= ROLL_MIN:
        words.append("rolls")
    if not words:
        words.append("holds still")
    return {"pan": round(pan, 4), "tilt": round(tilt, 4), "zoom": round(zoom, 4), "roll": round(roll, 4),
            "speed": round(speed, 4), "conf": round(conf, 3), "words": words}
