"""A flat four-cornered surface (a mirror, a window, a screen) followed through
a shot, so the next shot can live inside it.

The four corners are given by hand on one frame. Patches on the surface's
rim and just around it are then found again in every other frame against that
same frame (never against the frame before, so nothing drifts), and one
homography is fitted to the patches that agree. The track is only called
reliable when enough patches agree closely in *every* frame that shows the
portal; otherwise the plan falls back to a plain cut and says why.

The inside of the quad is never used for tracking: what shows in a mirror or
a window moves on its own.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, replace

import numpy as np

PATCH = 40              # px at the tracking size
REACH = 22              # how far a patch may have moved from where it is expected
MIN_NCC = 0.72
MIN_INLIERS = 6
MAX_RESIDUAL = 1.6      # px at the tracking size
TRACK_H = 720


def decode_gray(path: str, a: int, b: int, h: int = TRACK_H) -> tuple[np.ndarray, float]:
    """Source frames a..b-1, grey, `h` tall, and the scale from source pixels."""
    from cutgrammar import media
    from .motion import _probe
    info = _probe(path)
    k = h / info["h"]
    w = int(round(info["w"] * k / 2)) * 2
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-vf",
                          f"select='between(n,{a},{b - 1})',scale={w}:{h}:flags=area,format=gray", "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-"], stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32), k


def homography(src: np.ndarray, dst: np.ndarray, weights: np.ndarray | None = None) -> np.ndarray:
    """3x3 H with dst ~ H src, least squares (normalised DLT)."""
    def norm(p):
        c = p.mean(0)
        s = np.sqrt(2) / (np.linalg.norm(p - c, axis=1).mean() + 1e-9)
        return np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1]]), (p - c) * s
    Ts, s = norm(np.asarray(src, float))
    Td, d = norm(np.asarray(dst, float))
    w = np.ones(len(s)) if weights is None else np.asarray(weights, float)
    A = []
    for (x, y), (u, v), q in zip(s, d, w):
        A.append(np.array([-x, -y, -1, 0, 0, 0, u * x, u * y, u]) * q)
        A.append(np.array([0, 0, 0, -x, -y, -1, v * x, v * y, v]) * q)
    H = np.linalg.svd(np.array(A))[2][-1].reshape(3, 3)
    H = np.linalg.inv(Td) @ H @ Ts
    return H / H[2, 2]


def apply(H: np.ndarray, p: np.ndarray) -> np.ndarray:
    q = np.c_[np.asarray(p, float), np.ones(len(p))] @ H.T
    return q[:, :2] / q[:, 2:]


def _similarity(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    A, b = [], []
    for (x, y), (u, v) in zip(src, dst):
        A += [[x, -y, 1, 0], [y, x, 0, 1]]
        b += [u, v]
    a, c, tx, ty = np.linalg.lstsq(np.array(A, float), np.array(b, float), rcond=None)[0]
    return np.array([[a, -c, tx], [c, a, ty], [0, 0, 1]])


def inside(p: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Which points are in a convex quad, whichever way round it was given."""
    s = np.stack([(q[(i + 1) % 4, 0] - q[i, 0]) * (p[:, 1] - q[i, 1]) - (q[(i + 1) % 4, 1] - q[i, 1]) * (p[:, 0] - q[i, 0])
                  for i in range(4)])
    return (s >= 0).all(0) | (s <= 0).all(0)


@dataclass
class Quad:
    first: int
    corners: np.ndarray        # (n, 4, 2) source pixels, one row a source frame
    inliers: np.ndarray
    residual: np.ndarray       # px at the tracking size
    reliable: bool
    why: str

    def at(self, f: int) -> np.ndarray:
        return self.corners[int(np.clip(f - self.first, 0, len(self.corners) - 1))]

    def report(self) -> dict:
        return {"first": self.first, "frames": len(self.corners), "reliable": self.reliable, "why": self.why,
                "fewest_patches_agreeing": int(self.inliers.min()), "worst_residual_px": round(float(self.residual.max()), 2),
                "corners_first": self.corners[0].round(1).tolist(), "corners_last": self.corners[-1].round(1).tolist()}


def _patches(img: np.ndarray, quad: np.ndarray, rim: float, seen: np.ndarray | None = None) -> np.ndarray:
    """Patch centres with detail, on the rim and just outside it. `seen`: only detail here counts."""
    h, w = img.shape
    c = quad.mean(0)
    big = c + (quad - c) * (1 + 2 * rim)
    small = c + (quad - c) * 0.99
    r = PATCH // 2 + REACH + 2
    ys, xs = np.mgrid[r:h - r:10, r:w - r:10]
    p = np.stack([xs.ravel(), ys.ravel()], 1).astype(float)
    p = p[inside(p, big) & ~inside(p, small)]
    gy, gx = np.gradient(img)
    if seen is not None:
        gy, gx = gy * seen, gx * seen
    out = []
    for x, y in p.astype(int):
        s = np.s_[y - PATCH // 2:y + PATCH // 2, x - PATCH // 2:x + PATCH // 2]
        a, b, d = (gx[s] ** 2).mean(), (gy[s] ** 2).mean(), (gx[s] * gy[s]).mean()
        mid, off = (a + b) / 2, np.sqrt(((a - b) / 2) ** 2 + d ** 2)
        # a patch on a straight edge slides along it: what's wanted has detail in every direction
        out.append(mid - off if mid - off > 0.06 * (mid + off) else 0.0)
    order = np.argsort(out)[::-1]
    keep: list[int] = []
    for k in order:
        if out[k] < 1.0 or len(keep) >= 28:
            break
        if all(np.hypot(*(p[k] - p[j])) > PATCH * 0.45 for j in keep):
            keep.append(int(k))
    return p[keep]


def _find(img: np.ndarray, tpl: np.ndarray, at: np.ndarray, wt: np.ndarray | None = None) -> tuple[np.ndarray, float]:
    """Where a template is in img near `at`: normalised cross-correlation, to a fraction of a pixel.
    `wt`: which of the template's pixels belong to the surface; the others aren't compared."""
    h, w = img.shape
    ph, R = PATCH // 2, REACH
    x, y = int(round(at[0])), int(round(at[1]))
    if x - ph - R < 0 or y - ph - R < 0 or x + ph + R > w or y + ph + R > h:
        return at, -1.0
    win = np.lib.stride_tricks.sliding_window_view(img[y - ph - R:y + ph + R, x - ph - R:x + ph + R], (2 * ph, 2 * ph))
    if wt is None:
        t = tpl - tpl.mean()
        v = win - win.mean((-1, -2), keepdims=True)
        ncc = np.einsum("abij,ij->ab", v, t) / (np.sqrt((v ** 2).sum((-1, -2)) * (t ** 2).sum()) + 1e-6)
    else:
        g = wt / wt.sum()
        t = tpl - (tpl * g).sum()
        m, m2 = np.einsum("abij,ij->ab", win, g), np.einsum("abij,ij->ab", win ** 2, g)
        ncc = np.einsum("abij,ij->ab", win, t * g) / (np.sqrt(np.maximum(m2 - m ** 2, 0) * (t ** 2 * g).sum()) + 1e-6)
    j, i = np.unravel_index(int(ncc.argmax()), ncc.shape)
    dx = dy = 0.0
    if 0 < i < ncc.shape[1] - 1 and 0 < j < ncc.shape[0] - 1:
        def sub(a, b, c):
            d = a - 2 * b + c
            return 0.0 if abs(d) < 1e-9 else float(np.clip(0.5 * (a - c) / d, -0.5, 0.5))
        dx, dy = sub(ncc[j, i - 1], ncc[j, i], ncc[j, i + 1]), sub(ncc[j - 1, i], ncc[j, i], ncc[j + 1, i])
    return np.array([x - R + i + dx, y - R + j + dy]), float(ncc[j, i])


EDGE = 0.02               # how far past the given corners the frame itself reaches, as a share of the diagonal
APART = 4.0               # source px: the frame and what's around it have come apart


def track(path: str, corners, frame: int, first: int, last: int, rim: float = 0.22, mask: str | None = None,
          on: str | None = None) -> Quad:
    """Follow `corners` (source pixels, given on `frame`) over frames first..last.
    `mask`: a video, white where something passes in front; patches under it aren't asked.

    `on`: what to hold on to. "around" = the surface with what it is set in (a
    window in a door, a mirror on its wall). "frame" = the rim alone (a mirror
    in someone's hand, where the wall behind moves differently). Not said: both
    are tried, and if both hold but disagree, neither is believed."""
    a, b = min(first, frame), max(last, frame) + 1
    fr, k = decode_gray(path, a, b)
    cover = decode_gray(mask, a, b)[0] if mask else None
    got = {w: _follow(fr, k, cover, a, corners, frame, first, last, rim, w) for w in ([on] if on else ["around", "frame"])}
    held = [q for q in got.values() if q.reliable]
    if len(held) == 2:
        gap = float(np.hypot(*(held[0].corners - held[1].corners).reshape(-1, 2).T).max())
        if gap > APART:
            return replace(held[0], reliable=False, why=f"the frame and what's around it move apart by {gap:.0f} px: say which to follow with \"on\"")
    return held[0] if held else next(iter(got.values()))


def _follow(fr, k, cover, a, corners, frame, first, last, rim, on) -> Quad:
    ref = np.asarray(corners, float) * k
    seen = None
    if on == "frame":
        h, w = fr.shape[1:]
        ys, xs = np.mgrid[0:h, 0:w]
        c, out_by = ref.mean(0), EDGE * float(np.hypot(*(ref[2] - ref[0])))
        far = np.hypot(*(ref - c).T)[:, None]
        seen = inside(np.stack([xs.ravel(), ys.ravel()], 1).astype(float), c + (ref - c) * (1 + out_by / far)).reshape(h, w).astype(np.float32)
    pts = _patches(fr[frame - a], ref, rim, seen)
    n = last - first + 1
    out, inl, res = np.zeros((n, 4, 2)), np.zeros(n, int), np.full(n, 99.0)
    if len(pts) < MIN_INLIERS:
        out[:] = ref / k
        return Quad(first, out, inl, res, False, f"only {len(pts)} textured patches around the corners")
    cut = [np.s_[int(y) - PATCH // 2:int(y) + PATCH // 2, int(x) - PATCH // 2:int(x) + PATCH // 2] for x, y in pts]
    tpl = [fr[frame - a][c] for c in cut]
    wts = [None if seen is None else seen[c] for c in cut]
    for way in (range(frame, last + 1), range(frame, first - 1, -1)):
        H = np.eye(3)
        for f in way:
            near = apply(H, pts)
            hit = [_find(fr[f - a], t, p, g) for t, p, g in zip(tpl, near, wts)]
            got, q = np.array([h[0] for h in hit]), np.array([h[1] for h in hit])
            ok = q > MIN_NCC
            if cover is not None:
                m = cover[min(f - a, len(cover) - 1)]
                ok &= np.array([m[max(0, int(y) - PATCH // 2):int(y) + PATCH // 2, max(0, int(x) - PATCH // 2):int(x) + PATCH // 2].max(initial=0) < 40 for x, y in near])
            if ok.sum() >= 4:
                # agree on a shift first (a patch that jumped to a look-alike is out), then a similarity, then the plane
                mv = got - near
                ok &= np.hypot(*(mv - np.median(mv[ok], 0)).T) < 5
                # then the few that slid along an edge or sit on something behind the surface: out, and fit again
                for _ in range(4):
                    if ok.sum() < 4:
                        break
                    e = np.hypot(*(apply(_similarity(pts[ok], got[ok]), pts) - got).T)
                    keep = ok & (e < max(0.7, 2.5 * np.median(e[ok])))
                    if keep.sum() < 4 or (keep == ok).all():
                        break
                    ok = keep
                ok &= e < 3.0
            if ok.sum() >= 3:
                S = _similarity(pts[ok], got[ok])
                # a full plane needs spread-out points; with few, a similarity is the steadier answer
                H = homography(pts[ok], got[ok]) if ok.sum() >= 12 and np.ptp(pts[ok], 0).min() > 80 else S
                # a homography that wanders from the similarity at the corners is fitting noise
                if np.hypot(*(apply(H, ref) - apply(S, ref)).T).max() > 4:
                    H = S
                r = float(np.sqrt((np.hypot(*(apply(H, pts[ok]) - got[ok]).T) ** 2).mean()))
            else:
                r = 99.0
            if first <= f <= last:
                out[f - first], inl[f - first], res[f - first] = apply(H, ref) / k, int(ok.sum()), r
    # corners are smoothed over three frames: a tenth of a pixel of jitter shows on a hard edge
    sm = out.copy()
    if n > 2:
        sm[1:-1] = (out[:-2] + 2 * out[1:-1] + out[2:]) / 4
    bad = int(np.argmax((inl < MIN_INLIERS) | (res > MAX_RESIDUAL)))
    good = bool(((inl >= MIN_INLIERS) & (res <= MAX_RESIDUAL)).all())
    why = (f"{int(inl.min())} or more patches agree within {res.max():.2f} px in every frame" if good else
           f"lost at source frame {first + bad}: {int(inl[bad])} patches agree, {res[bad]:.1f} px apart")
    return Quad(first, sm, inl, res, good, why)


# -- drawing ----------------------------------------------------------------

def warp(img: np.ndarray, H: np.ndarray, w: int, h: int, box: tuple[int, int, int, int] | None = None) -> np.ndarray:
    """Output pixel (x, y) takes img at H (x, y): bilinear, edges held. `box` = x0, y0, x1, y1 to fill only that."""
    x0, y0, x1, y1 = box or (0, 0, w, h)
    X, Y = np.meshgrid(np.arange(x0, x1, dtype=np.float32) + 0.5, np.arange(y0, y1, dtype=np.float32) + 0.5)
    H = H.astype(np.float32)
    d = H[2, 0] * X + H[2, 1] * Y + H[2, 2]
    U = (H[0, 0] * X + H[0, 1] * Y + H[0, 2]) / d - 0.5
    V = (H[1, 0] * X + H[1, 1] * Y + H[1, 2]) / d - 0.5
    ih, iw = img.shape[:2]
    U, V = np.clip(U, 0, iw - 1.001), np.clip(V, 0, ih - 1.001)
    i, j = U.astype(np.int32), V.astype(np.int32)
    fu, fv = (U - i)[..., None], (V - j)[..., None]
    flat = img.reshape(-1, img.shape[2]).astype(np.float32)
    k = j * iw + i
    top = flat[k] * (1 - fu) + flat[k + 1] * fu
    bot = flat[k + iw] * (1 - fu) + flat[k + iw + 1] * fu
    return top * (1 - fv) + bot * fv


def rounded(quad: np.ndarray, aspect_px: tuple[float, float], radius: float, w: int, h: int) -> np.ndarray:
    """Coverage (h, w) 0-1 of a rounded rectangle lying on the quad; radius in the surface's own pixels."""
    qw, qh = aspect_px
    H = homography(quad, np.array([[0, 0], [qw, 0], [qw, qh], [0, qh]], float)).astype(np.float32)
    X, Y = np.meshgrid(np.arange(w, dtype=np.float32) + 0.5, np.arange(h, dtype=np.float32) + 0.5)
    d = H[2, 0] * X + H[2, 1] * Y + H[2, 2]
    U, V = (H[0, 0] * X + H[0, 1] * Y + H[0, 2]) / d, (H[1, 0] * X + H[1, 1] * Y + H[1, 2]) / d
    qx, qy = np.abs(U - qw / 2) - (qw / 2 - radius), np.abs(V - qh / 2) - (qh / 2 - radius)
    sd = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - radius
    per = np.hypot(*(quad[1] - quad[0])) / qw          # output px per surface px
    return np.clip(0.5 - sd * per / 1.6, 0, 1)
