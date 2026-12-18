"""A reference video read closely: every event with its seconds, its frame
and the numbers behind it.

style.py answers "what is this video like on the whole" and remix.py takes
the median of several such answers, so the one cut somebody loved is gone by
the time anything is made. This module keeps the moments. It reads at three
sizes, each decoded once:

  low   48x27 at the native frame rate (media.load, shared with style.py):
        colour, fades and dissolves, and the sound at 16 kHz
  mid   320 px grey at the native frame rate, streamed and reduced as it
        goes to a few numbers a frame: how the camera moved, what moved
        against it, sharpness, where the detail sits, a 64x36 copy
  near  the frames either side of every cut at 480 px, and one still per
        shot at 960 px (written as files only when asked)

Nothing here recognises what is in the picture. A "match cut" is two frames
whose edges or whose movement agree across a cut; whether that is a door
matched to a door is for whoever looks at the two stills beside it.
Every limit is a prior.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

from . import features, media as media_mod, music, style

VERSION = 1

MID_W = 320            # the mid pass, grey
TILE = 48              # camera movement is read on tiles this size...
TINY = (36, 64)        # ...and every frame is kept this small
NEAR_W = 480           # frames either side of a cut
NEAR_N = 6             # how many each side
KEY_W = 960            # one still per shot

TEXTURE = 5.0          # a tile flatter than this (std, 0-255) says nothing about movement
AGREE_PX = 1.5         # a tile this far from the camera's movement is something else moving
MAX_TILE_SHIFT = TILE / 3

CUT_NCC = 0.55         # two frames this unlike are a cut candidate...
CUT_GAP = 0.2          # ...when the frames either side of them are this much more alike
NEAR_CUT = 8           # frames: two cut candidates this close are one cut and its wake when one is far the stronger
RUN_NCC = 0.7          # frames this unlike, several in a row, are a stretch with no single cut in it
PASSAGE_MIN = 5        # ...and this many of them with a different picture at the end is a passage
CUT_COMP = 9.0         # and moving one onto the other still leaves this much difference (0-255)
BLUR = 0.55            # a frame this soft against its shot is motion blur
HELD = 0.35            # frame to frame difference under this is the same picture again (0-255)

SHAPE = 0.32           # edges agree this well across a cut: a shape match [prior]
LAYOUT = 0.55          # light and dark sit in the same places: the composition is matched [prior]
SAME_SPOT = 0.09       # the detail sits this close (of the diagonal) on both sides
TIGHT = 0.24           # ...and is this concentrated, so there is a subject to speak of
MOVE = 0.12            # a camera moving this fast (frame widths a second) is moving
WHIP = 1.2             # ...and this fast is a whip
SAME_DIR = 0.8         # cosine between the movement before and after
INSET = 0.6            # the next picture is already inside this one...
INSET_OVER = 0.25      # ...and fits this much better than its mirror image does [prior]
ZOOM = 0.12            # scale change a second that reads as a push or a pull

FAST_SHOT = 0.5        # a run of shots shorter than this is a burst
RUN = 4                # how many make a run
BEAT_TOL = 0.06
RAMP = 2.5             # speed changing this many times inside one shot
STEP_SHARE = 0.4       # this share of frames repeating is stepped motion


# ---------------------------------------------------------------------------
# small tools
# ---------------------------------------------------------------------------

def _bins(src: int, dst: int) -> np.ndarray:
    return (np.arange(dst + 1) * src / dst).round().astype(int)


def shrink(img: np.ndarray, h: int, w: int) -> np.ndarray:
    """Area mean down to (h, w); the last two axes are the picture."""
    H, W = img.shape[-2:]
    r, c = _bins(H, h), _bins(W, w)
    x = np.add.reduceat(img, r[:-1], axis=-2) / np.diff(r)[:, None]
    return np.add.reduceat(x, c[:-1], axis=-1) / np.diff(c)


def grad(img: np.ndarray) -> np.ndarray:
    g = np.zeros(img.shape, np.float32)
    g[..., 1:-1, :] += np.abs(img[..., 2:, :] - img[..., :-2, :])
    g[..., :, 1:-1] += np.abs(img[..., :, 2:] - img[..., :, :-2])
    return g


def ncc(a: np.ndarray, b: np.ndarray) -> float:
    a = a - a.mean()
    b = b - b.mean()
    d = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / d) if d > 1e-6 else 0.0


def _peak(r: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Where each correlation surface in a stack peaks, to a part of a pixel."""
    n, h, w = r.shape
    flat = r.reshape(n, -1)
    k = flat.argmax(1)
    q = flat[np.arange(n), k]
    y, x = k // w, k % w

    def sub(axis_len, pos, lo, hi):
        d = lo - 2 * q + hi
        off = np.where(np.abs(d) > 1e-9, 0.5 * (lo - hi) / np.where(np.abs(d) > 1e-9, d, 1), 0.0)
        p = pos + np.clip(off, -0.5, 0.5)
        return np.where(p > axis_len / 2, p - axis_len, p)
    i = np.arange(n)
    dy = sub(h, y, r[i, (y - 1) % h, x], r[i, (y + 1) % h, x])
    dx = sub(w, x, r[i, y, (x - 1) % w], r[i, y, (x + 1) % w])
    return dx, dy, q


def _hann(h: int, w: int) -> np.ndarray:
    return np.outer(np.hanning(h), np.hanning(w)).astype(np.float32)


def phase_shift(fa: np.ndarray, fb: np.ndarray, shape: tuple[int, int]):
    """How far the picture moved from a to b (rfft2 of each given): (dx, dy,
    peak). dx > 0 = the content moved right."""
    R = np.conj(fa) * fb
    R /= np.abs(R) + 1e-3
    r = np.fft.irfft2(R, s=shape)
    return _peak(r if r.ndim == 3 else r[None])


# ---------------------------------------------------------------------------
# the mid pass
# ---------------------------------------------------------------------------

def mid_size(w: int, h: int) -> tuple[int, int]:
    return MID_W, max(2 * TILE, int(round(MID_W * h / max(1, w) / 2)) * 2)


def _grid(path: str) -> tuple[str, float, dict]:
    info = media_mod.probe(path)
    v = [s for s in info["streams"] if s.get("codec_type") == "video"][0]
    fps = media_mod._parse_fps(v)
    return media_mod._rate(v) or f"{fps:.6f}", fps, v


def _display(v: dict) -> tuple[int, int]:
    w, h = int(v.get("width", 0)), int(v.get("height", 0))
    return (h, w) if media_mod._rotation(v) in (90, 270) else (w, h)


def scan(path: str, limit_s: float | None = None, progress=None) -> dict:
    """Every frame at 320 px, reduced to numbers as it streams.

    Per frame f (index on the same grid media.load uses; row 0 has no frame
    before it): gx, gy = how far the picture moved since f-1 in frame widths
    (the camera moved the other way), gq = how sure, zoom = scale change
    since f-1 (None where the camera moved too fast to tell), subj = share
    of the picture moving against the camera, sx, sy = where, diff = plain
    difference, comp = difference left after moving one onto the other,
    ncc (and cncc, the same once the camera's move is taken out), sharp, luma, cx, cy, spread = where the detail sits; tiny = the
    frame at 36x64.
    """
    rate, fps, v = _grid(path)
    W, H = mid_size(*_display(v))
    head = ["-t", f"{limit_s:.3f}"] if limit_s else []
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-reinit_filter", "0", "-i", path, *head, "-f", "rawvideo", "-pix_fmt", "gray",
                          "-vf", f"fps={rate}:start_time=0,scale={W}:{H}", "-fps_mode", "passthrough", "-"],
                         stdout=subprocess.PIPE)
    ty, tx = np.arange(0, H - TILE + 1, TILE) + (H % TILE) // 2, np.arange(0, W - TILE + 1, TILE) + (W % TILE) // 2
    cy = np.repeat(ty + TILE / 2 - H / 2, len(tx))
    cx = np.tile(tx + TILE / 2 - W / 2, len(ty))
    win, gwin = _hann(TILE, TILE), _hann(H // 2, W // 2)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cols = {k: [] for k in ("gx", "gy", "gq", "zoom", "subj", "sx", "sy", "diff", "comp", "ncc", "cncc", "sharp", "luma", "cx", "cy", "spread")}
    tiny: list[np.ndarray] = []
    prev = pt = pg = pts = None
    n = 0
    while True:
        raw = p.stdout.read(W * H)
        if len(raw) < W * H:
            break
        f = np.frombuffer(raw, np.uint8).reshape(H, W).astype(np.float32)
        g = grad(f)
        e = float(g.sum()) + 1e-6
        mx, my = float((g * xx).sum() / e), float((g * yy).sum() / e)
        spread = float(np.sqrt((g * ((xx - mx) ** 2 + (yy - my) ** 2)).sum() / e) / np.hypot(W, H))
        small = shrink(f, *TINY)
        tiles = np.stack([f[y:y + TILE, x:x + TILE] for y in ty for x in tx])
        tstd = tiles.std(axis=(1, 2))
        tf = np.fft.rfft2((tiles - tiles.mean(axis=(1, 2), keepdims=True)) * win)
        half = shrink(f, H // 2, W // 2)
        gf = np.fft.rfft2((half - half.mean()) * gwin)
        row = dict(gx=0.0, gy=0.0, gq=0.0, zoom=np.nan, subj=0.0, sx=0.5, sy=0.5, diff=0.0, comp=0.0, ncc=1.0, cncc=1.0,
                   sharp=float(g.mean()), luma=float(f.mean()), cx=mx / W, cy=my / H, spread=spread)
        if prev is not None:
            dx, dy, q = phase_shift(pg, gf, gwin.shape)
            gx, gy = 2 * float(dx[0]), 2 * float(dy[0])
            zoom, subj, sx, sy = np.nan, 0.0, 0.5, 0.5
            if np.hypot(gx, gy) < MAX_TILE_SHIFT:
                tdx, tdy, tq = phase_shift(pt, tf, (TILE, TILE))
                ok = (np.minimum(tstd, pts) > TEXTURE) & (tq > 0.08)
                if ok.sum() >= 4:
                    keep = ok.copy()
                    for _ in range(2):      # fit the camera, drop what disagrees, fit again
                        A = np.zeros((2 * keep.sum(), 3), np.float32)
                        A[0::2, 0], A[0::2, 2] = 1, cx[keep]
                        A[1::2, 1], A[1::2, 2] = 1, cy[keep]
                        b = np.empty(2 * keep.sum(), np.float32)
                        b[0::2], b[1::2] = tdx[keep], tdy[keep]
                        sol = np.linalg.lstsq(A, b, rcond=None)[0]
                        res = np.hypot(tdx - sol[0] - sol[2] * cx, tdy - sol[1] - sol[2] * cy)
                        nk = ok & (res < AGREE_PX)
                        if nk.sum() < 4:
                            break
                        keep = nk
                    gx, gy, zoom = float(sol[0]), float(sol[1]), float(sol[2])
                    out = ok & (res >= AGREE_PX)
                    subj = float(out.sum() / max(1, ok.sum()))
                    if out.any():
                        sx, sy = float((cx[out].mean() + W / 2) / W), float((cy[out].mean() + H / 2) / H)
            ix, iy = int(round(gx)), int(round(gy))
            a = prev[max(0, -iy):H - max(0, iy), max(0, -ix):W - max(0, ix)]
            b2 = f[max(0, iy):H - max(0, -iy), max(0, ix):W - max(0, -ix)]
            if a.size <= W * H / 4:
                a, b2 = prev, f
            comp = float(np.abs(a - b2).mean())
            cn = ncc(a[::3, ::3], b2[::3, ::3])       # how alike the two frames are once the camera's move is taken out
            row.update(gx=gx / W, gy=gy / W, gq=float(q[0]), zoom=zoom, subj=subj, sx=sx, sy=sy,
                       diff=float(np.abs(prev - f).mean()), comp=comp, ncc=ncc(tiny[-1], small), cncc=cn)
        for k, val in row.items():
            cols[k].append(val)
        tiny.append(small.astype(np.float32))
        prev, pt, pg, pts = f, tf, gf, tstd
        n += 1
        if progress and n % 200 == 0:
            progress(n)
    p.stdout.close()
    p.wait()
    out = {k: np.asarray(val, np.float32) for k, val in cols.items()}
    out.update(tiny=np.stack(tiny).astype(np.uint8) if tiny else np.zeros((0, *TINY), np.uint8), fps=fps, n=n, size=(W, H))
    return out


def cuts_of(sc: dict) -> tuple[list[int], list[tuple[int, int]], list[tuple[int, int]]]:
    """Where one picture ends and another begins: (cuts, whips, passages).
    A cut at f means frame f is the first of the new shot. A whip is a run
    of blurred frames nothing can be matched across; the join hides inside
    it. A passage is a run of sharp frames each unlike the last with no one
    frame to call the cut: one picture growing out of another (a push
    through a window, a wipe drawn by something in the shot)."""
    n = sc["n"]
    if n < 3:
        return [], [], []
    nc, comp, sharp = sc["cncc"], sc["comp"], sc["sharp"]
    med = np.array([np.median(comp[max(1, i - 12):i + 13]) for i in range(n)])
    soft = np.array([np.median(sharp[max(0, i - 24):i + 25]) for i in range(n)])
    cand = np.zeros(n, bool)
    for i in range(1, n):
        around = [nc[j] for j in (i - 1, i + 1) if 1 <= j < n]
        if nc[i] < CUT_NCC and comp[i] > max(CUT_COMP, 1.8 * med[i]) and (not around or nc[i] < max(around) - CUT_GAP):
            cand[i] = True
    blurred = sharp < BLUR * soft
    unlike = (nc < RUN_NCC) & (comp > CUT_COMP)
    tiny = sc["tiny"].astype(np.float32)
    cuts, whips, passages = [], [], []
    i = 1
    while i < n:
        if unlike[i]:
            j = i
            while j + 1 < n and (unlike[j + 1] or (j + 2 < n and unlike[j + 2])):
                j += 1
            if j - i + 1 >= 3:
                # a cut inside the run is a frame unlike the one before it with the frames after it settled
                settled = [k for k in range(i, j + 2) if k < n - 1 and cand[k]
                           and (nc[k + 1] >= 0.75 or comp[k] >= 1.5 * max(comp[k - 1], comp[k + 1]))]
                # a far bigger change a few frames away is the cut; the lesser one beside it is the camera
                # still swinging after it (a cut into a blurred move was read 6 frames late without this)
                settled = [k for k in settled if not any(m != k and abs(m - k) <= NEAR_CUT and comp[m] >= 1.5 * comp[k] and nc[m] <= nc[k] - CUT_GAP
                                                         for m in settled)]
                changed = ncc(tiny[max(0, i - 2)], tiny[min(n - 1, j + 2)]) < 0.5
                if settled:
                    clean = [k for k in settled if nc[k + 1] >= 0.75]
                    cuts += [int(k) for k in (clean or settled)]
                elif changed and blurred[i:j + 1].mean() >= 0.5:
                    whips.append((i, j))
                    cuts.append(int(min(range(i, j + 1), key=lambda k: nc[k])))
                elif changed and j - i + 1 >= PASSAGE_MIN:
                    passages.append((i, j))
                cand[i:j + 2] = False
                i = j + 2
                continue
        i += 1
    cuts += [int(k) for k in np.flatnonzero(cand)]
    return sorted(set(cuts)), whips, passages


def camera(sc: dict, a: int, b: int) -> dict:
    """How the camera moved over frames [a, b): frame widths a second."""
    a, b = max(1, a), max(a + 1, b)
    fps = sc["fps"]
    gx, gy, z = sc["gx"][a:b], sc["gy"][a:b], sc["zoom"][a:b]
    if not len(gx):
        return {"kind": "unknown", "vx": 0.0, "vy": 0.0, "speed": 0.0, "zoom": 0.0, "shake": 0.0}
    vx, vy = -float(np.median(gx)) * fps, -float(np.median(gy)) * fps
    zz = float(np.nanmedian(z) * fps) if np.isfinite(z).any() else 0.0     # scale change a second
    speed = float(np.hypot(vx, vy))
    shake = float(np.hypot(gx - np.median(gx), gy - np.median(gy)).mean() * fps)
    if speed >= WHIP:
        kind = "whip"
    elif speed >= MOVE:
        kind = ("pan right" if vx > 0 else "pan left") if abs(vx) >= abs(vy) else ("tilt down" if vy > 0 else "tilt up")
    elif abs(zz) >= ZOOM:
        kind = "push in" if zz > 0 else "pull out"
    elif shake > 0.06:
        kind = "handheld"
    else:
        kind = "still"
    return {"kind": kind, "vx": round(vx, 3), "vy": round(vy, 3), "speed": round(speed, 3), "zoom": round(zz, 3), "shake": round(shake, 3)}


# ---------------------------------------------------------------------------
# near: the frames either side of a cut, and stills
# ---------------------------------------------------------------------------

def frames_at(path: str, spans: list[tuple[int, int]], width: int, limit_s: float | None = None) -> list[np.ndarray]:
    """The frames of each [a, b] (inclusive, on scan's grid) as RGB arrays,
    one decode for all of them."""
    if not spans:
        return []
    rate, _, v = _grid(path)
    w, h = _display(v)
    H = int(round(width * h / max(1, w) / 2)) * 2
    order = sorted(range(len(spans)), key=lambda k: spans[k][0])
    merged: list[list[int]] = []
    for k in order:
        a, b = spans[k]
        if merged and a <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    out: dict[int, np.ndarray] = {}
    for c0 in range(0, len(merged), 120):                 # a filter string has a length it will take
        part = merged[c0:c0 + 120]
        sel = "+".join(f"between(n\\,{a}\\,{b})" for a, b in part)
        head = ["-t", f"{limit_s:.3f}"] if limit_s else []
        raw = subprocess.run(["ffmpeg", "-v", "error", "-reinit_filter", "0", "-i", path, *head, "-f", "rawvideo", "-pix_fmt", "rgb24",
                              "-vf", f"fps={rate}:start_time=0,select='{sel}',scale={width}:{H}", "-fps_mode", "passthrough", "-"],
                             capture_output=True).stdout
        fr = np.frombuffer(raw[:len(raw) // (width * H * 3) * width * H * 3], np.uint8).reshape(-1, H, width, 3)
        want = [f for a, b in part for f in range(a, b + 1)]
        for f, img in zip(want, fr):
            out[f] = img
    return [np.stack([out[f] for f in range(a, b + 1) if f in out]) if any(f in out for f in range(a, b + 1))
            else np.zeros((0, H, width, 3), np.uint8) for a, b in spans]


def write_stills(path: str, frames: list[int], folder: Path, width: int = KEY_W, limit_s: float | None = None) -> dict[int, str]:
    """One JPEG per frame asked for: {frame: file}. For a person to look at;
    they stay on this computer beside the reference."""
    folder.mkdir(parents=True, exist_ok=True)
    got = frames_at(path, [(f, f) for f in frames], width, limit_s)
    out = {}
    for f, img in zip(frames, got):
        if len(img):
            name = folder / f"f{f:06d}.jpg"
            jpeg(img[0], name)
            out[f] = name.name
    return out


def jpeg(img: np.ndarray, to: Path, q: int = 4) -> None:
    h, w = img.shape[:2]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-i", "-",
                    "-frames:v", "1", "-q:v", str(q), str(to)], input=np.ascontiguousarray(img).tobytes(), check=False)


# ---------------------------------------------------------------------------
# what agrees across a cut
# ---------------------------------------------------------------------------

def _grey(img: np.ndarray, h: int = 54, w: int = 96) -> np.ndarray:
    return shrink(img.astype(np.float32).mean(-1) if img.ndim == 3 else img.astype(np.float32), h, w)


def _best_shift(a: np.ndarray, b: np.ndarray, reach: int) -> tuple[float, int, int]:
    best = (-1.0, 0, 0)
    H, W = a.shape
    for dy in range(-reach, reach + 1, 2):
        for dx in range(-reach, reach + 1, 2):
            x = a[max(0, dy):H + min(0, dy), max(0, dx):W + min(0, dx)]
            y = b[max(0, -dy):H + min(0, -dy), max(0, -dx):W + min(0, -dx)]
            s = ncc(x, y)
            if s > best[0]:
                best = (s, dx, dy)
    return best


def inset(a: np.ndarray, b: np.ndarray) -> dict:
    """Is picture b already inside picture a, smaller? (a screen, a print, a
    window that the next shot turns out to be.) Best place and size, with
    how well it fits, and `null`: how well b fits there mirrored. A smooth
    sky fits a smooth sky either way round; only a real picture-in-picture
    fits much better the right way. Grey pictures of the same size."""
    H, W = a.shape
    best = {"fit": 0.0, "null": 0.0}
    A = np.fft.rfft2(a)
    c1 = np.pad(np.cumsum(np.cumsum(a, 0), 1), ((1, 0), (1, 0)))
    c2 = np.pad(np.cumsum(np.cumsum(a * a, 0), 1), ((1, 0), (1, 0)))

    def fit(t, h, w):
        t = t - t.mean()
        tn = float(np.sqrt((t * t).sum()))
        pad = np.zeros((H, W), np.float32)
        pad[:h, :w] = t
        num = np.fft.irfft2(A * np.conj(np.fft.rfft2(pad)), s=(H, W))[:H - h + 1, :W - w + 1]
        s1 = c1[h:, w:] - c1[:-h, w:] - c1[h:, :-w] + c1[:-h, :-w]
        s2 = c2[h:, w:] - c2[:-h, w:] - c2[h:, :-w] + c2[:-h, :-w]
        var = np.maximum(s2 - s1 * s1 / (h * w), 1e-6)
        r = np.where(var > (4.0 ** 2) * h * w, num / (np.sqrt(var) * tn + 1e-6), 0.0)     # a flat patch of a fits anything
        k = np.unravel_index(int(r.argmax()), r.shape)
        return float(r[k]), k
    for s in (0.25, 0.3, 0.36, 0.43, 0.5, 0.6, 0.7, 0.8):
        h, w = max(6, int(H * s)), max(8, int(W * s))
        t = shrink(b, h, w)
        if t.std() < 6:
            continue
        r, k = fit(t, h, w)
        if r > best["fit"]:
            best = {"fit": r, "null": fit(t[:, ::-1], h, w)[0], "scale": s, "x": round(float((k[1] + w / 2) / W), 3), "y": round(float((k[0] + h / 2) / H), 3)}
    return best


def match_at(before: np.ndarray, after: np.ndarray) -> dict:
    """What the last frame of one shot and the first of the next share.
    `before` / `after`: RGB frames either side of the cut, nearest last /
    first. Numbers only; the names come later (annotate)."""
    if not len(before) or not len(after):
        return {}
    a, b = _grey(before[-1]), _grey(after[0])
    ea, eb = shrink(grad(a), 27, 48), shrink(grad(b), 27, 48)
    ha, hb = _grey(before[-1], 90, 160), _grey(after[0], 90, 160)
    shape, sdx, sdy = _best_shift(ea, eb, 4)
    la, lb = shrink(a, 9, 16), shrink(b, 9, 16)
    ins, outs = inset(ha, hb), inset(hb, ha)

    def spot(g):
        g = g ** 2
        e = g.sum() + 1e-6
        yy, xx = np.mgrid[0:g.shape[0], 0:g.shape[1]]
        mx, my = (g * xx).sum() / e, (g * yy).sum() / e
        return mx / g.shape[1], my / g.shape[0], float(np.sqrt((g * ((xx - mx) ** 2 + (yy - my) ** 2)).sum() / e) / np.hypot(*g.shape))
    (ax, ay, asp), (bx, by, bsp) = spot(ea), spot(eb)
    ca, cb = before[-1].reshape(-1, 3).mean(0), after[0].reshape(-1, 3).mean(0)
    return {"shape": round(shape, 3), "shape_shift": [sdx / 48, sdy / 27], "layout": round(ncc(la, lb), 3),
            "plain": round(ncc(a, b), 3),
            "spot": {"from": [round(ax, 3), round(ay, 3)], "to": [round(bx, 3), round(by, 3)],
                     "apart": round(float(np.hypot(ax - bx, (ay - by) * 9 / 16)), 3), "tight": round(max(asp, bsp), 3)},
            "inset_next": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in ins.items()},
            "inset_prev": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in outs.items()},
            "colour_step": round(float(np.abs(ca - cb).mean()), 1), "luma_step": round(float(cb.mean() - ca.mean()), 1)}


def through(run: np.ndarray, after: np.ndarray, f0: int) -> dict:
    """A passage: is the picture it ends on already inside the frames
    leading up to it, growing? -> the frame it fits best in, how well, and
    how its size changes on the way."""
    b = _grey(after, 90, 160)
    steps = []
    for k in range(0, len(run)):
        r = inset(_grey(run[k], 90, 160), b)
        if r.get("fit", 0) > 0:
            steps.append({"f": int(f0 + k), "fit": round(r["fit"], 3), "null": round(r["null"], 3), "scale": r["scale"], "x": r["x"], "y": r["y"]})
    good = [x for x in steps if x["fit"] >= INSET and x["fit"] - x["null"] >= INSET_OVER]
    out = {"steps": steps[-12:], "best": max(steps, key=lambda x: x["fit"] - x["null"]) if steps else None, "frames_it_fits": len(good)}
    if len(good) >= 2:
        out["grows"] = round(good[-1]["scale"] - good[0]["scale"], 2)
    return out


# ---------------------------------------------------------------------------
# sound
# ---------------------------------------------------------------------------

HOP = 0.05
DROPOUT_DB = 18.0      # this far under the usual level, for a moment, is the sound stepping out
DROP_DB = 8.0          # this much louder within a beat is a drop
HIT_PCT = 85           # an onset stronger than this share of the others is a hit
HIT_OVER = 4.0         # ...and this many times the sound's ordinary moment-to-moment change: hiss and room tone make
                       # onsets of their own, 1.0-1.4 times it on a made-up film, where a click was 470 and music's beats 9-13 [prior]
RISE_DB = 6.0


def _spec(a: np.ndarray, sr: int, hop_s: float = 0.01, n: int = 1024) -> tuple[np.ndarray, np.ndarray]:
    hop = int(sr * hop_s)
    if len(a) < n + hop:
        return np.zeros((0, 24), np.float32), np.zeros(0, np.float32)
    idx = np.arange(0, len(a) - n, hop)
    w = np.hanning(n).astype(np.float32)
    bands = np.unique(np.geomspace(2, n // 2, 25).astype(int))
    out, cen = [], []
    fr = np.arange(n // 2 + 1) * sr / n
    for c0 in range(0, len(idx), 4000):
        fr_idx = idx[c0:c0 + 4000]
        m = np.abs(np.fft.rfft(a[fr_idx[:, None] + np.arange(n)] * w, axis=1)).astype(np.float32)
        out.append(np.add.reduceat(m, bands[:-1], axis=1))
        cen.append((m * fr).sum(1) / (m.sum(1) + 1e-6))
    return np.concatenate(out), np.concatenate(cen)


def sound(media, joins_t: list[float]) -> dict:
    """The sound over time, and what it does at each cut."""
    a = media.audio
    sr = media_mod.AUDIO_SR
    if a is None or len(a) < sr:
        return {"have": False}
    hop = int(sr * HOP)
    nh = len(a) // hop
    rms = np.sqrt((a[:nh * hop].reshape(nh, hop) ** 2).mean(1) + 1e-12)
    db = 20 * np.log10(rms + 1e-9)
    loud = db[db > -55]
    ref = float(np.median(loud)) if len(loud) else -60.0
    k = max(1, int(1.0 / HOP))
    smooth = np.convolve(db, np.ones(k) / k, mode="same")
    flux = features.spectral_flux(media, 0.01).astype(np.float64)
    on = style.onsets(media)
    stren = np.array([flux[max(0, int(t / 0.01) - 4):int(t / 0.01) + 2].max() if len(flux) else 0 for t in on])
    lim = float(np.percentile(stren, HIT_PCT)) if len(stren) else 0.0
    # a hit is judged against the others, so in a film with no real hit the strongest of nothing would pass: it must also stand out of the sound itself
    floor = HIT_OVER * float(np.median(flux)) if len(flux) else 0.0
    stren = np.where(stren >= floor, stren, 0.0)
    bpm, info = music.estimate_bpm(media)
    beats = []
    if bpm and info.get("phase") is not None:
        per = 60.0 / bpm
        beats = [round(float(t), 3) for t in np.arange(info["phase"] % per, media.duration, per)]
    spec, cen = _spec(a, sr)

    events = []
    for t, s in zip(on, stren):
        if s >= lim and s > 0:
            events.append({"kind": "hit", "t": round(float(t), 3), "strength": round(float(s / (lim + 1e-9)), 2)})
    quiet = smooth < ref - DROPOUT_DB
    for s, e in style._runs(quiet):
        t0, t1 = s * HOP, e * HOP
        if 0.25 <= t1 - t0 <= 12 and t0 > 0.5 and t1 < media.duration - 0.5:
            events.append({"kind": "drop_out", "t": round(t0, 2), "t1": round(t1, 2), "db_under": round(float(ref - smooth[s:e].mean()), 1)})
    b = max(1, int(1.0 / HOP))
    for i in range(b, nh - b):
        before, after = float(db[i - b:i].mean()), float(db[i:i + b].mean())
        if after - before >= DROP_DB and db[i] - db[i - 1] >= 3 and after > ref - 3 and not any(x["kind"] == "drop" and abs(x["t"] - i * HOP) < 2 for x in events):
            events.append({"kind": "drop", "t": round(i * HOP, 2), "db_up": round(after - before, 1)})
    # a riser: level and brightness both climbing into a hit or a cut
    targets = sorted({x["t"] for x in events if x["kind"] in ("hit", "drop")} | {round(t, 2) for t in joins_t})
    for t in targets:
        for span in (2.0, 1.2, 0.7):
            i0, i1 = int((t - span) / HOP), int(t / HOP)
            if i0 < 0 or i1 - i0 < 6 or i1 > nh:
                continue
            x = np.arange(i1 - i0)
            lv = db[i0:i1]
            c0, c1 = int((t - span) / 0.01), int(t / 0.01)
            cc = cen[c0:c1] if c1 <= len(cen) else cen[c0:]
            if len(cc) < 10 or np.std(lv) < 1e-6:
                continue
            r_lv = float(np.corrcoef(x, lv)[0, 1])
            r_c = float(np.corrcoef(np.arange(len(cc)), cc)[0, 1])
            rise = float(lv[-3:].mean() - lv[:3].mean())
            if r_lv > 0.8 and r_c > 0.5 and rise >= RISE_DB:
                if not any(e["kind"] == "riser" and abs(e["t1"] - t) < 0.3 for e in events):
                    events.append({"kind": "riser", "t": round(t - span, 2), "t1": round(float(t), 2), "db_up": round(rise, 1), "brighter": round(r_c, 2)})
                break
    events.sort(key=lambda x: x["t"])

    # what the sound does at each cut, against the same measure everywhere else
    def change(t: float) -> float:
        i = int(t / 0.01)
        if i < 30 or i + 30 > len(spec):
            return 0.0
        x, y = spec[i - 30:i - 5].mean(0), spec[i + 5:i + 30].mean(0)
        return float(1 - (x * y).sum() / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-9))
    base = np.array([change(t) for t in np.arange(1.0, max(1.1, media.duration - 1), 0.37)])
    usual = float(np.percentile(base, 90)) if len(base) else 0.0
    at = []
    for t in joins_t:
        near = float(on[np.abs(on - t).argmin()] - t) if len(on) else None
        ks = int(np.abs(on - t).argmin()) if len(on) else None
        bt = min(beats, key=lambda x: abs(x - t)) - t if beats else None
        i = int(t / HOP)
        step = float(db[i:i + 6].mean() - db[max(0, i - 6):i].mean()) if 6 <= i < nh - 6 else 0.0
        ch = change(t)
        at.append({"onset_dt": None if near is None else round(near, 3),
                   "onset_strength": None if ks is None else round(float(stren[ks] / (lim + 1e-9)), 2),
                   "beat_dt": None if bt is None else round(float(bt), 3),
                   "change": round(ch, 3), "change_usual": round(usual, 3), "level_step": round(step, 1)})
    sec = max(1, int(1 / HOP))
    per_s = [round(float(db[i:i + sec].mean()), 1) for i in range(0, nh, sec)]
    return {"have": True, "level_ref": round(ref, 1), "level": per_s, "bpm": bpm, "phase": info.get("phase"), "beats": beats,
            "onsets": [round(float(t), 3) for t in on], "events": events, "at_joins": at,
            "energy": [round(float(x), 3) for x in np.clip((np.array(per_s) - (ref - 30)) / 36, 0, 1)]}


# ---------------------------------------------------------------------------
# the timeline
# ---------------------------------------------------------------------------

def _hex(c) -> str:
    return "#%02x%02x%02x" % tuple(int(np.clip(v, 0, 255)) for v in c)


def colour(frames: np.ndarray) -> dict:
    px = frames.reshape(-1, 3).astype(np.float32)
    if not len(px):
        return {}
    mx, mn = px.max(1), px.min(1)
    q = (px // 52).astype(int)
    key = q[:, 0] * 25 + q[:, 1] * 5 + q[:, 2]
    top = np.bincount(key, minlength=125).argsort()[::-1][:3]
    pal = [_hex(px[key == k].mean(0)) for k in top if (key == k).any()]
    y = px @ np.array([0.299, 0.587, 0.114], np.float32)
    return {"mean": _hex(px.mean(0)), "palette": pal, "luma": round(float(y.mean()), 1), "contrast": round(float(y.std()), 1),
            "saturation": round(float(((mx - mn) / (mx + 1e-6)).mean()), 3), "warmth": round(float((px[:, 0] - px[:, 2]).mean()), 1)}


def composition(sc: dict, f: int) -> dict:
    t = sc["tiny"][f].astype(np.float32)
    cx, cy = float(sc["cx"][f]), float(sc["cy"][f])
    third = min(abs(cx - 1 / 3), abs(cx - 2 / 3), abs(cx - 0.5))
    return {"x": round(cx, 3), "y": round(cy, 3), "spread": round(float(sc["spread"][f]), 3),
            "symmetry": round(ncc(t, t[:, ::-1]), 3),
            "sits": "centre" if abs(cx - 0.5) <= min(abs(cx - 1 / 3), abs(cx - 2 / 3)) else ("left third" if cx < 0.5 else "right third"),
            "off_line": round(float(third), 3)}


def _stepped(sc: dict, a: int, b: int) -> dict | None:
    d = sc["diff"][a + 1:b]
    if len(d) < 8:
        return None
    held = d < HELD
    share = float(held.mean())
    moving = d[~held]
    if share >= STEP_SHARE and len(moving) >= 3 and float(np.median(moving)) > 4 * HELD:
        return {"held_share": round(share, 2), "frames_per_step": round(float(len(d) / max(1, (~held).sum())), 2)}
    return None


def _ramp(sc: dict, a: int, b: int) -> dict | None:
    """Does the movement speed up or slow down steadily through the shot?
    Only frames where the camera's move was read with some certainty."""
    ok = sc["gq"][a + 1:b] > 0.25
    if ok.sum() < 12:
        return None
    sp = (np.hypot(sc["gx"][a + 1:b], sc["gy"][a + 1:b]) * sc["fps"])[ok]
    sp = np.array([np.median(sp[max(0, i - 2):i + 3]) for i in range(len(sp))])
    k = max(3, len(sp) // 4)
    first, last = float(np.median(sp[:k])), float(np.median(sp[-k:]))
    lo, hi = max(min(first, last), 0.03), max(first, last)
    r = float(np.corrcoef(np.arange(len(sp)), sp)[0, 1]) if sp.std() > 1e-6 else 0.0
    if hi >= MOVE and hi / lo >= RAMP and abs(r) >= 0.75:
        return {"from": round(first, 3), "to": round(last, 3), "times": round(hi / lo, 1), "steady": round(abs(r), 2)}
    return None


def structure(shots: list[dict], snd: dict, sc: dict, duration: float) -> dict:
    """How it builds, as measured: cutting rate, loudness and movement, a
    second at a time, cut into parts where they change together. This is
    how intense the film is, never what it means."""
    n = max(1, int(np.ceil(duration)))
    rate = np.zeros(n)
    for s in shots[1:]:
        rate[min(n - 1, int(s["t0"]))] += 1
    fps = sc["fps"]
    mot = np.array([float(sc["diff"][int(i * fps):int((i + 1) * fps)].mean()) if int(i * fps) < sc["n"] else 0.0 for i in range(n)])
    lev = np.array((snd.get("energy") or [0.0] * n)[:n] + [0.0] * max(0, n - len(snd.get("energy") or [])))

    def z(x, w):
        x = np.convolve(x, np.ones(min(w, len(x))) / min(w, len(x)), mode="same")       # a film shorter than the window is smoothed over what there is
        return (x - x.mean()) / (x.std() + 1e-6)
    parts = [z(rate, 5), z(mot, 3)] + ([z(lev, 3)] if snd.get("have") else [])
    inten = np.mean([p[:n] for p in parts], axis=0)
    w = int(np.clip(duration / 12, 3, 8))
    score = np.array([abs(inten[i:i + w].mean() - inten[max(0, i - w):i].mean()) if w <= i <= n - w else 0.0 for i in range(n)])
    cuts_at, least = [], max(4, int(duration / 10))
    for i in np.argsort(score)[::-1]:
        if score[i] < 0.6:
            break
        if all(abs(i - c) >= least for c in cuts_at) and least <= i <= n - least:
            cuts_at.append(int(i))
    edges = [0, *sorted(cuts_at), n]
    secs = []
    means = [float(inten[a:b].mean()) for a, b in zip(edges[:-1], edges[1:])]
    top = int(np.argmax(means)) if means else 0
    for k, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        slope = float(np.polyfit(np.arange(b - a), inten[a:b], 1)[0]) if b - a >= 3 else 0.0
        if k == top and len(means) > 1:
            name = "peak"
        elif k == 0:
            name = "opening"
        elif k == len(means) - 1:
            name = "ending"
        elif k < top and (slope > 0.03 or means[k] > means[k - 1] + 0.2):
            name = "build"
        elif means[k] < means[k - 1] - 0.4:
            name = "breath"
        else:
            name = "middle"
        in_it = [s for s in shots if a <= s["t0"] < b]
        secs.append({"name": name, "t0": float(a), "t1": float(min(b, duration)), "intensity": round(means[k], 2), "slope": round(slope, 3),
                     "shots": len(in_it), "shot_s": round(float(np.median([s["dur"] for s in in_it])), 2) if in_it else None,
                     "level": round(float(lev[a:b].mean()), 2) if snd.get("have") else None,
                     "movement": round(float(mot[a:b].mean()), 1)})
    return {"sections": secs, "intensity": [round(float(x), 2) for x in inten],
            "how": "cutting rate, movement and loudness a second at a time, each against the film's own average; measured, not understood"}


# what kind of thing each reading is, for whoever looks for it again in other footage (refintel.py)
KIND = {"Movement carried across the cut": "motion_match", "Whip transition": "motion_match",
        "Push through the cut": "zoom_through", "Pull back through the cut": "zoom_through",
        "The next shot is already in the frame": "inset", "The shot turns out to be a picture in the next": "inset",
        "The next shot grows out of this one": "inset", "A join with no single cut": "passage",
        "Shape match": "shape_match", "Composition match": "shape_match", "Subject in the same place": "shape_match",
        "A hit on the cut": "sound_on_cut", "The sound changes with the picture": "sound_on_cut",
        "A burst of quick shots": "rhythm", "Cuts on the beat": "rhythm", "Shots getting shorter": "rhythm",
        "Stepped motion": "stepped", "Speed change inside the shot": "speed_ramp",
        "The sound steps out": "sound_shape", "A drop": "sound_shape", "A rise into the moment": "sound_shape",
        "A title on screen": "words"}


def _conf(value: float, limit: float, full: float) -> float:
    """How far past its limit a reading is, 0.5 at the limit and 1 at
    `full`. A margin, not a probability: nothing here was calibrated."""
    return round(float(np.clip(0.5 + 0.5 * (value - limit) / max(1e-6, full - limit), 0.0, 1.0)), 2)


def annotate(tl: dict) -> list[dict]:
    """Editing techniques, each tied to the joins and shots it was read from."""
    out: list[dict] = []
    fps = tl["source"]["fps"]

    def add(cat, name, t0, t1, summary, evidence, conf, joins=(), shots=(), lib=None):
        out.append({"id": f"a{len(out):03d}", "category": cat, "kind": KIND.get(name, "soft_join" if cat == "cut" else cat), "name": name, "t0": round(float(t0), 3), "t1": round(float(t1), 3),
                    "f0": int(round(t0 * fps)), "f1": int(round(t1 * fps)), "summary": summary, "evidence": evidence,
                    "confidence": conf, "joins": list(joins), "shots": list(shots), "library": lib})
    shots, joins = tl["shots"], tl["joins"]
    for j in joins:
        m, t, k = j.get("match") or {}, j["t"], j["i"]
        a, b = j.get("out") or {}, j.get("in") or {}
        span = (max(0.0, t - 0.5), t + 0.5)
        if j["kind"] in ("dissolve", "dip_black", "flash", "fade_in", "fade_out", "wipe"):
            names = {"dissolve": "Dissolve", "dip_black": "Dip to black", "flash": "White flash", "fade_in": "Fade in", "fade_out": "Fade out", "wipe": "Swipe"}
            add("cut", names[j["kind"]], t - j["dur"] / 2, t + j["dur"] / 2, f"{names[j['kind']]} over {j['dur']:.2f} s.",
                {"kind": j["kind"], "dur": j["dur"]}, 0.7, [k])
            continue
        if j["kind"] == "passage":
            th = j.get("through") or {}
            best = th.get("best") or {}
            if best.get("fit", 0) >= INSET and best["fit"] - best.get("null", 0) >= INSET_OVER and th.get("frames_it_fits", 0) >= 1:
                add("cut", "The next shot grows out of this one", t - j["dur"], t + 0.2,
                    f"No cut: for {j['dur']:.2f} s the next picture sits inside the frame, small, and grows until it is the frame.",
                    {"fit": best["fit"], "mirrored_fit": best.get("null"), "frames_it_fits": th.get("frames_it_fits"), "scale_at_best": best["scale"], "at": [best["x"], best["y"]], "grows": th.get("grows"), "frames": [j["f"] - int(round(j["dur"] * fps)), j["f"]]},
                    round(min(_conf(best["fit"] - best.get("null", 0), INSET_OVER, 0.6), 0.5 + 0.1 * th.get("frames_it_fits", 0)), 2), [k])
            else:
                add("cut", "A join with no single cut", t - j["dur"], t + 0.2,
                    f"The picture changes over {j['dur']:.2f} s of sharp frames with no one frame to call the cut (something crossing the lens, or a drawn transition).",
                    {"best_inset_fit": best.get("fit"), "frames": [j["f"] - int(round(j["dur"] * fps)), j["f"]]}, 0.5, [k])
            continue
        if j.get("whip"):
            add("motion", "Whip transition", *span, "The cut hides inside a run of motion-blurred frames.",
                {"blurred_frames": j["whip"], "speed_out": a.get("speed"), "speed_in": b.get("speed")}, 0.7, [k], lib="whip_or_match_cut")
        if not m:
            continue
        sa, sb = a.get("speed") or 0.0, b.get("speed") or 0.0
        if sa >= MOVE and sb >= MOVE:
            cos = (a["vx"] * b["vx"] + a["vy"] * b["vy"]) / (sa * sb + 1e-9)
            ratio = min(sa, sb) / max(sa, sb)
            if cos >= SAME_DIR and ratio >= 0.4:
                add("motion", "Movement carried across the cut", *span,
                    f"The camera is {a['kind']} at {sa:.2f} frame widths a second before the cut and {b['kind']} at {sb:.2f} after: one move over two shots.",
                    {"out": a, "in": b, "direction_agreement": round(float(cos), 2), "speed_ratio": round(float(ratio), 2)},
                    _conf(cos * ratio, SAME_DIR * 0.4, 0.9), [k], lib="whip_or_match_cut")
        za, zb = a.get("zoom") or 0.0, b.get("zoom") or 0.0
        if abs(za) >= ZOOM and abs(zb) >= ZOOM and za * zb > 0:
            add("motion", "Push through the cut" if za > 0 else "Pull back through the cut", *span,
                "Both shots are zooming the same way at the cut.", {"zoom_out": za, "zoom_in": zb}, _conf(min(abs(za), abs(zb)), ZOOM, 3 * ZOOM), [k])
        nxt, prv = m.get("inset_next") or {}, m.get("inset_prev") or {}
        if nxt.get("fit", 0) >= INSET and nxt["fit"] - nxt.get("null", 0) >= INSET_OVER and m.get("plain", 1) < nxt["fit"] - 0.1:
            add("cut", "The next shot is already in the frame", *span,
                f"The first frame of the next shot sits inside the last frame of this one at {nxt['scale']:.0%} of its size, then fills the screen.",
                {"fit": nxt["fit"], "mirrored_fit": nxt.get("null"), "scale": nxt["scale"], "at": [nxt["x"], nxt["y"]], "whole_frames_alike": m.get("plain")},
                _conf(nxt["fit"], INSET, 0.92), [k])
        elif prv.get("fit", 0) >= INSET and prv["fit"] - prv.get("null", 0) >= INSET_OVER and m.get("plain", 1) < prv["fit"] - 0.1:
            add("cut", "The shot turns out to be a picture in the next", *span,
                f"The last frame of this shot sits inside the first frame of the next at {prv['scale']:.0%} of its size.",
                {"fit": prv["fit"], "mirrored_fit": prv.get("null"), "scale": prv["scale"], "at": [prv["x"], prv["y"]], "whole_frames_alike": m.get("plain")},
                _conf(prv["fit"], INSET, 0.92), [k])
        if m.get("shape", 0) >= SHAPE and m.get("colour_step", 0) + abs(m.get("luma_step", 0)) > 6:
            add("cut", "Shape match", *span,
                f"The outlines line up across the cut (edges agree {m['shape']:.2f}) while the picture itself changes.",
                {"edges_agree": m["shape"], "layout_agree": m.get("layout"), "colour_step": m.get("colour_step")},
                _conf(m["shape"], SHAPE, 0.6), [k], lib="whip_or_match_cut")
        elif m.get("layout", 0) >= LAYOUT:
            add("cut", "Composition match", *span, f"Light and dark sit in the same places either side of the cut ({m['layout']:.2f}).",
                {"layout_agree": m["layout"], "edges_agree": m.get("shape")}, _conf(m["layout"], LAYOUT, 0.85), [k], lib="whip_or_match_cut")
        sp = m.get("spot") or {}
        if sp and sp["apart"] <= SAME_SPOT and sp["tight"] <= TIGHT:
            add("cut", "Subject in the same place", *span,
                f"The detail sits at the same spot before and after ({sp['from'][0]:.0%}, {sp['from'][1]:.0%} of the frame).",
                sp, _conf(SAME_SPOT - sp["apart"], 0.0, SAME_SPOT), [k], lib="whip_or_match_cut")
        s = j.get("sound") or {}
        if s.get("onset_dt") is not None and abs(s["onset_dt"]) <= BEAT_TOL and (s.get("onset_strength") or 0) >= 1.0:
            add("sound", "A hit on the cut", t - 0.15, t + 0.25, f"A strong sound lands {s['onset_dt'] * 1000:+.0f} ms from the cut.",
                {"onset_dt": s["onset_dt"], "strength": s["onset_strength"]}, _conf(s["onset_strength"], 1.0, 2.0), [k], lib="sound_effects")
        if s.get("change_usual") and s.get("change", 0) > 1.5 * s["change_usual"]:
            add("sound", "The sound changes with the picture", t - 0.3, t + 0.3,
                f"The sound's make-up changes at this cut {s['change'] / s['change_usual']:.1f} times more than it usually does in a moment.",
                {"change": s["change"], "usual": s["change_usual"], "level_step_db": s.get("level_step")}, _conf(s["change"] / s["change_usual"], 1.5, 3.0), [k])
    # runs of shots
    i = 0
    while i < len(shots):
        r = i
        while r < len(shots) and shots[r]["dur"] < FAST_SHOT:
            r += 1
        if r - i >= RUN:
            add("timing", "A burst of quick shots", shots[i]["t0"], shots[r - 1]["t1"],
                f"{r - i} shots in {shots[r - 1]['t1'] - shots[i]['t0']:.1f} s, each under {FAST_SHOT} s.",
                {"shots": r - i, "lengths": [s["dur"] for s in shots[i:r]]}, _conf(r - i, RUN, 2 * RUN), shots=list(range(i, r)))
            i = r
        else:
            i += 1
    on = [j for j in joins if (j.get("sound") or {}).get("beat_dt") is not None and abs(j["sound"]["beat_dt"]) <= BEAT_TOL]
    idx = [j["i"] for j in on]
    k = 0
    while k < len(idx):
        r = k
        while r + 1 < len(idx) and idx[r + 1] == idx[r] + 1:
            r += 1
        if r - k + 1 >= RUN:
            a, b = joins[idx[k]], joins[idx[r]]
            add("timing", "Cuts on the beat", a["t"], b["t"], f"{r - k + 1} cuts in a row land within {BEAT_TOL * 1000:.0f} ms of the beat ({tl['audio'].get('bpm')} BPM).",
                {"cuts": r - k + 1, "bpm": tl["audio"].get("bpm"), "offsets_ms": [round(joins[x]["sound"]["beat_dt"] * 1000) for x in idx[k:r + 1]]},
                _conf(r - k + 1, RUN, 3 * RUN), joins=idx[k:r + 1])
        k = r + 1
    k = 0
    while k + RUN <= len(shots):
        r = k
        while r + 1 < len(shots) and shots[r + 1]["dur"] < shots[r]["dur"] * 0.92:
            r += 1
        if r - k + 1 >= RUN and shots[k]["dur"] >= 1.8 * shots[r]["dur"]:
            add("timing", "Shots getting shorter", shots[k]["t0"], shots[r]["t1"],
                f"{r - k + 1} shots, each shorter than the last: {shots[k]['dur']:.2f} s down to {shots[r]['dur']:.2f} s.",
                {"lengths": [s["dur"] for s in shots[k:r + 1]]}, _conf(shots[k]["dur"] / shots[r]["dur"], 1.8, 4.0), shots=list(range(k, r + 1)))
        k = max(r, k + 1)
    for s in shots:
        if s.get("stepped"):
            add("motion", "Stepped motion", s["t0"], s["t1"],
                f"The picture moves in steps: a new frame about every {s['stepped']['frames_per_step']:.1f} frames (stop motion, or a low frame rate on purpose).",
                s["stepped"], _conf(s["stepped"]["held_share"], STEP_SHARE, 0.75), shots=[s["i"]])
        if s.get("ramp"):
            r = s["ramp"]
            add("motion", "Speed change inside the shot", s["t0"], s["t1"],
                f"The movement changes speed {r['times']:.1f} times over inside one shot (a speed ramp, or the camera itself speeding up).",
                r, _conf(r["times"], RAMP, 6.0), shots=[s["i"]], lib="speed_ramp")
    for e in tl["audio"].get("events") or []:
        if e["kind"] == "drop_out":
            add("sound", "The sound steps out", e["t"], e["t1"], f"The level falls {e['db_under']:.0f} dB under its usual for {e['t1'] - e['t']:.1f} s.", e,
                _conf(e["db_under"], DROPOUT_DB, 36), lib="music_drop_out")
        elif e["kind"] == "drop":
            add("sound", "A drop", e["t"] - 0.3, e["t"] + 1.0, f"The sound comes in {e['db_up']:.0f} dB louder within a second.", e, _conf(e["db_up"], DROP_DB, 20))
        elif e["kind"] == "riser":
            add("sound", "A rise into the moment", e["t"], e["t1"], f"Level and brightness climb together for {e['t1'] - e['t']:.1f} s (+{e['db_up']:.0f} dB).", e,
                _conf(e["db_up"], RISE_DB, 18), lib="sound_effects")
    for x in tl.get("text") or []:
        if x.get("big"):
            add("words", "A title on screen", x["t0"], x["t1"], f"Words fill {x['area']:.0%} of the frame for {x['t1'] - x['t0']:.1f} s.", {"area": x["area"], "band": x.get("band")}, 0.7, lib="chapter_cards")
    out.sort(key=lambda a: (a["t0"], a["id"]))
    for n, a in enumerate(out):
        a["id"] = f"a{n:03d}"
    return out


def _wordlike(s: str) -> bool:
    """Signs and textures read as stray marks; a word has letters in a row."""
    import re
    return bool(re.search(r"[^\W\d_]{3,}|\d{4}", s))


def text_runs(events: list[dict] | None) -> list[dict]:
    """Sampled words on screen ([{t, items: [{text, box, conf}]}]) as runs:
    the same words from when they appear to when they go."""
    if not events:
        return []
    step = float(np.median(np.diff([e["t"] for e in events]))) if len(events) > 1 else 0.5
    runs: list[dict] = []
    live: dict[str, dict] = {}
    for e in events:
        seen = set()
        for it in e.get("items") or []:
            if (it.get("conf") or 0) < 0.5 or not _wordlike(it.get("text") or ""):
                continue
            key = " ".join(it["text"].lower().split())
            seen.add(key)
            box = it.get("box") or [0, 0, 0, 0]
            area = float(box[2] * box[3]) if len(box) == 4 else 0.0
            if key in live:
                live[key]["t1"] = e["t"] + step
                live[key]["area"] = max(live[key]["area"], area)
            else:
                live[key] = {"t0": e["t"], "t1": e["t"] + step, "text": it["text"].strip(), "area": area,
                             "box": [round(float(v), 3) for v in box],
                             "band": "bottom" if len(box) == 4 and box[1] + box[3] / 2 < 0.33 else ("top" if len(box) == 4 and box[1] + box[3] / 2 > 0.66 else "middle")}
        for key in [k for k in live if k not in seen]:
            runs.append(live.pop(key))
    runs += list(live.values())
    for r in runs:
        r["t0"], r["t1"], r["area"] = round(r["t0"], 2), round(r["t1"], 2), round(r["area"], 4)
        r["big"] = r["area"] >= 0.03 and r["t1"] - r["t0"] >= 0.9
    return sorted(runs, key=lambda r: r["t0"])


def read(path: str, media=None, text: list[dict] | None = None, transcript: list[dict] | None = None,
         limit_s: float | None = None, stills: Path | None = None, progress=None) -> dict:
    """The whole timeline of one video. `media` = media.load(path) when the
    caller has it. `text` = sampled words on screen, `transcript` = what is
    said, both read elsewhere (they need the Mac's helpers). `stills`: a
    folder to write one 960 px still per shot and the two frames either
    side of every join into."""
    say = progress or (lambda *_: None)
    m = media or media_mod.load(path, limit_s=limit_s)
    say("frames", 0.1)
    sc = scan(path, limit_s)
    fps, n = sc["fps"], sc["n"]
    say("cuts", 0.45)
    cuts, whips, passages = cuts_of(sc)
    # fades, dissolves, dips and swipes are style.py's readings on the low pass
    soft = [x for x in style.transitions(m) if x["kind"] != "cut"]

    def in_soft(f):
        t = f / fps
        return any(abs(t - x["t"]) <= max(0.12, x["dur"] / 2 + 0.05) for x in soft)
    cuts = [c for c in cuts if not in_soft(c)]
    passages = [(a, b) for a, b in passages if not in_soft(a) and not in_soft(b)]
    marks = sorted([(c, "cut", 0.0) for c in cuts] + [(b + 1, "passage", (b - a + 1) / fps) for a, b in passages if b + 1 < n]
                   + [(int(round(x["t"] * fps)), x["kind"], float(x["dur"])) for x in soft if 0 < x["t"] * fps < n])
    bounds = [0] + [f for f, k, _ in marks if k not in ("fade_in", "fade_out")] + [n]
    bounds = sorted(set(bounds))
    low_n = m.n_frames
    shots = []
    for i, (a, b) in enumerate(zip(bounds[:-1], bounds[1:])):
        third = range(a + (b - a) // 3, max(a + (b - a) // 3 + 1, b - (b - a) // 3))
        key = int(max(third, key=lambda f: sc["sharp"][f]))
        cam = camera(sc, a + 1, b)
        la, lb = min(a, low_n - 1), max(min(a, low_n - 1) + 1, min(b, low_n))
        s = {"i": i, "t0": round(a / fps, 3), "t1": round(b / fps, 3), "f0": int(a), "f1": int(b), "dur": round((b - a) / fps, 3),
             "key_f": key, "key_t": round(key / fps, 3), "camera": cam,
             "subject": {"share": round(float(sc["subj"][a + 1:b].mean()) if b - a > 1 else 0.0, 3),
                         "x": round(float(np.median(sc["sx"][a:b])), 3), "y": round(float(np.median(sc["sy"][a:b])), 3)},
             "colour": colour(m.frames[la:lb]), "composition": composition(sc, min(key, n - 1)),
             "sharp": round(float(np.median(sc["sharp"][a:b])), 2)}
        st, rp = _stepped(sc, a, b), _ramp(sc, a, b)
        if st:
            s["stepped"] = st
        if rp:
            s["ramp"] = rp
        shots.append(s)
    say("near", 0.6)
    real = [(f, k, d) for f, k, d in marks if k not in ("fade_in", "fade_out")]
    spans = [(max(0, f - NEAR_N - (int(round(d * fps)) if k == "passage" else 0)), min(n - 1, f + NEAR_N - 1)) for f, k, d in real]
    near = frames_at(path, spans, NEAR_W, limit_s)
    joins = []
    whip_at = {c: (a, b) for a, b in whips for c in cuts if a <= c <= b + 1}
    for i, ((f, kind, dur), (a0, _), fr) in enumerate(zip(real, spans, near)):
        cutk = f - a0
        j = {"i": i, "t": round(f / fps, 3), "f": int(f), "kind": kind, "dur": round(dur, 3),
             "out": camera(sc, f - NEAR_N, f), "in": camera(sc, f + 1, f + 1 + NEAR_N),
             "from_shot": next((s["i"] for s in shots if s["f1"] == f), None), "to_shot": next((s["i"] for s in shots if s["f0"] == f), None)}
        if kind == "cut" and len(fr) > cutk > 0:
            j["match"] = match_at(fr[:cutk], fr[cutk:])
            j["blur"] = round(float(min(sc["sharp"][max(0, f - 2):f + 2]) / (np.median(sc["sharp"][max(0, f - 24):f + 24]) + 1e-6)), 2)
        if kind == "passage" and len(fr) > cutk > 0:
            j["through"] = through(fr[:cutk], fr[cutk:][min(2, len(fr) - cutk - 1)], f - cutk)
        if f in whip_at:
            j["whip"] = int(whip_at[f][1] - whip_at[f][0] + 1)
        joins.append(j)
    say("sound", 0.75)
    snd = sound(m, [j["t"] for j in joins])
    for j, s in zip(joins, snd.get("at_joins") or []):
        j["sound"] = s
    snd.pop("at_joins", None)
    step = max(1, int(round(fps / 10)))
    track = {"hz": round(fps / step, 3),
             "vx": [round(float(-sc["gx"][i:i + step].mean() * fps), 3) for i in range(0, n, step)],
             "vy": [round(float(-sc["gy"][i:i + step].mean() * fps), 3) for i in range(0, n, step)],
             "zoom": [round(float(np.nan_to_num(np.nanmean(sc["zoom"][i:i + step]) if np.isfinite(sc["zoom"][i:i + step]).any() else 0.0) * fps), 3) for i in range(0, n, step)],
             "subject": [round(float(sc["subj"][i:i + step].mean()), 3) for i in range(0, n, step)],
             "change": [round(float(sc["diff"][i:i + step].mean()), 2) for i in range(0, n, step)]}
    tl = {"version": VERSION,
          "source": {"duration": round(n / fps, 3), "fps": round(fps, 4), "frames": int(n), "width": m.width, "height": m.height},
          "passes": {"low": "48x27 at the native frame rate: colour, fades and dissolves, sound at 16 kHz",
                     "mid": f"{sc['size'][0]}x{sc['size'][1]} grey at the native frame rate: camera and subject movement, sharpness, cuts",
                     "near": f"{NEAR_N} frames either side of each of {len(real)} joins at {NEAR_W} px: what agrees across the cut",
                     "stills": f"one per shot at {KEY_W} px" if stills else "not written"},
          "shots": shots, "joins": joins, "motion": track, "audio": snd,
          "text": text_runs(text), "text_read": text is not None,
          "transcript": transcript or [], "transcript_read": transcript is not None}
    tl["structure"] = structure(shots, snd, sc, n / fps)
    tl["annotations"] = annotate(tl)
    if stills is not None:
        say("stills", 0.85)
        want = sorted({s["key_f"] for s in shots} | {max(0, j["f"] - 1) for j in joins} | {j["f"] for j in joins})
        names = write_stills(path, want, stills, KEY_W, limit_s)
        for s in shots:
            s["still"] = names.get(s["key_f"])
        for j in joins:
            j["stills"] = [names.get(max(0, j["f"] - 1)), names.get(j["f"])]
    say("done", 1.0)
    return tl
