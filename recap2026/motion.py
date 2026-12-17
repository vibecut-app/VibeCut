"""What moves in a clip, frame by frame: the camera, and what moves against it.

One decode per clip (the repo's rule: pixels are touched once), grey, 320 px
tall. Every later question reads the small arrays kept here.

For each pair of neighbouring frames the picture is cut into overlapping
64 px tiles and each tile's shift is found by phase correlation (the method
of web/backend/stable.py's `_shift`, batched). Then, inside the 9:16 window
the viewer will see, a similarity model (pan, zoom, roll) is fitted robustly
to the tiles: that is the **camera**. Tiles that disagree with it are the
**subject**: their mean vector, their centre, and the share of the window
they cover. All speeds are in output pixels per frame (a 1920-tall frame).

What this can't say: it sees translation of patches, not bodies. It doesn't
know a person is turning, and a turn and a pan can look alike. The decision
log says so wherever a score could be read that way.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from cutgrammar import media

AH = 320                 # analysis height; 1 analysis px = 6 output px
WIN, STEP = 64, 32
OUT_H = 1920
CHUNK = 48               # frames per FFT batch
VERSION = 4


@dataclass
class Clip:
    path: str
    name: str
    sha: str
    fps: float
    n: int
    w: int                       # display size
    h: int
    aw: int                      # analysis width (height is AH)
    tx: np.ndarray = field(repr=False, default=None)      # (n-1, gy, gx) tile shift in analysis px, frame k -> k+1
    ty: np.ndarray = field(repr=False, default=None)
    conf: np.ndarray = field(repr=False, default=None)    # (n-1, gy, gx) correlation peak x texture
    sharp: np.ndarray = field(repr=False, default=None)   # (n, 3) edge energy for left / centre / right window
    diff: np.ndarray = field(repr=False, default=None)    # (n,) mean change from the frame before
    change: np.ndarray = field(repr=False, default=None)  # (n,) the most any 16 px block changed: a small thing moving isn't a held frame
    luma: np.ndarray = field(repr=False, default=None)    # (n, 3)
    sign: np.ndarray = field(repr=False, default=None)    # (n, 72) small normalised picture, for look-alikes
    cuts: list[int] = field(default_factory=list)         # first frames of new shots inside the file
    has_audio: bool = False

    @property
    def scale(self) -> float:
        return OUT_H / AH

    @property
    def win_w(self) -> int:
        """Width in analysis px of a 9:16 window at full height."""
        return min(self.aw, int(round(AH * 9 / 16)))

    def anchors(self) -> list[float]:
        """Where the 9:16 window may sit: its centre as a share of the width."""
        if self.aw <= self.win_w + 8:
            return [0.5]
        half = self.win_w / self.aw / 2
        return [round(half + 0.02, 3), 0.5, round(1 - half - 0.02, 3)]

    def shot_of(self, f: int) -> tuple[int, int]:
        """The continuous take frame f belongs to: [first, end)."""
        edges = [0, *self.cuts, self.n]
        for a, b in zip(edges, edges[1:]):
            if a <= f < b:
                return a, b
        return 0, self.n


def sha_of(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _probe(path: str) -> dict:
    info = media.probe(path)
    v = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    if v is None:
        raise ValueError("no picture")
    w, h = int(v["width"]), int(v["height"])
    if media._rotation(v) in (90, 270):
        w, h = h, w
    sar = media._fraction(str(v.get("sample_aspect_ratio", "1:1")).replace(":", "/")) or 1.0
    if abs(sar - 1) > 1e-3:
        w = int(round(w * sar))
    fps = media._fraction(v.get("avg_frame_rate", "")) or media._parse_fps(v)
    return {"w": w, "h": h, "fps": float(fps), "audio": any(s.get("codec_type") == "audio" for s in info["streams"])}


def _frames(path: str, w: int, h: int):
    """The file's own frames, none added and none dropped: a frame index here
    is the frame the renderer reads."""
    p = subprocess.Popen(["ffmpeg", "-hide_banner", "-v", "error", "-nostdin", "-i", path, "-map", "0:v:0",
                          "-vf", f"scale={w}:{h}:flags=area,format=gray", "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    out = []
    while True:
        b = p.stdout.read(w * h)
        if len(b) < w * h:
            break
        out.append(np.frombuffer(b, np.uint8).reshape(h, w))
    p.wait()
    if not out:
        raise ValueError("no frames could be read")
    return np.stack(out)


def _tiles(aw: int) -> tuple[np.ndarray, np.ndarray]:
    ys = np.arange(0, AH - WIN + 1, STEP)
    xs = np.arange(0, max(1, aw - WIN + 1), STEP)
    return ys, xs


def _cuts(fr: np.ndarray, diff: np.ndarray) -> list[int]:
    """Hard cuts inside a file: the picture changes far more than around it *and* its histogram jumps."""
    hist = np.stack([np.histogram(f[::2, ::2], 32, (0, 256))[0] for f in fr]).astype(np.float32)
    hist /= hist.sum(1, keepdims=True)
    hd = np.r_[0, 0.5 * np.abs(np.diff(hist, axis=0)).sum(1)]
    out = []
    for k in range(1, len(fr)):
        near = np.r_[diff[max(1, k - 8):k], diff[k + 1:k + 9]]
        base = np.median(near) if len(near) else 0
        if diff[k] > 12 and diff[k] > 3.5 * base + 4 and hd[k] > 0.12:
            out.append(k)
    return out


def read(path: str, cache: Path | None = None) -> Clip:
    path = str(path)
    sha = sha_of(path)
    keep = cache / f"{sha[:20]}.v{VERSION}.npz" if cache else None
    if keep and keep.exists():
        z = np.load(keep, allow_pickle=False)
        m = json.loads(str(z["meta"]))
        return Clip(path=path, name=Path(path).stem, sha=sha, **m,
                    **{k: z[k] for k in ("tx", "ty", "conf", "sharp", "diff", "change", "luma", "sign")})
    info = _probe(path)
    aw = max(WIN, int(round(AH * info["w"] / info["h"] / 2)) * 2)
    fr = _frames(path, aw, AH)
    n = len(fr)
    ys, xs = _tiles(aw)
    hann = np.hanning(WIN + 2)[1:-1]
    win = np.outer(hann, hann).astype(np.float32)
    tx = np.zeros((max(0, n - 1), len(ys), len(xs)), np.float32)
    ty, conf = np.zeros_like(tx), np.zeros_like(tx)

    def spectra(block: np.ndarray):
        t = np.stack([np.stack([block[:, y:y + WIN, x:x + WIN] for x in xs], 1) for y in ys], 1).astype(np.float32)
        t -= t.mean((-1, -2), keepdims=True)
        tex = t.std((-1, -2))
        return np.fft.rfft2(t * win).astype(np.complex64), tex

    prev = None
    for a in range(0, n, CHUNK):
        S, tex = spectra(fr[a:a + CHUNK])
        if prev is not None:
            S, tex = np.concatenate([prev[0], S]), np.concatenate([prev[1], tex])
        base = a - (1 if prev is not None else 0)
        prev = (S[-1:], tex[-1:])
        if len(S) < 2:
            continue
        R = S[1:] * np.conj(S[:-1])
        r = np.fft.irfft2(R / (np.abs(R) + 1e-6), s=(WIN, WIN))
        flat = r.reshape(*r.shape[:3], -1)
        arg = flat.argmax(-1)
        pk = np.take_along_axis(flat, arg[..., None], -1)[..., 0]
        y, x = np.divmod(arg, WIN)
        I = np.indices(arg.shape)

        def at(yy, xx):
            return r[I[0], I[1], I[2], yy % WIN, xx % WIN]

        def sub(cm, cp):
            d = cm - 2 * pk + cp
            return np.where(np.abs(d) < 1e-9, 0, np.clip(0.5 * (cm - cp) / np.where(np.abs(d) < 1e-9, 1, d), -0.5, 0.5))
        dx = x + sub(at(y, x - 1), at(y, x + 1))
        dy = y + sub(at(y - 1, x), at(y + 1, x))
        dx = np.where(dx >= WIN / 2, dx - WIN, dx)
        dy = np.where(dy >= WIN / 2, dy - WIN, dy)
        s = slice(base, base + len(R))
        tx[s], ty[s] = dx, dy
        conf[s] = pk * np.clip((np.minimum(tex[1:], tex[:-1]) - 3) / 9, 0, 1)

    diff, change = np.zeros(n, np.float32), np.zeros(n, np.float32)
    bw = aw // 16 * 16
    for k in range(1, n):
        d = np.abs(fr[k].astype(np.int16) - fr[k - 1])
        diff[k] = d.mean()
        change[k] = d[:, :bw].reshape(AH // 16, 16, bw // 16, 16).mean((1, 3)).max()
    c = Clip(path=path, name=Path(path).stem, sha=sha, fps=info["fps"], n=n, w=info["w"], h=info["h"], aw=aw,
             tx=tx, ty=ty, conf=conf, diff=diff, change=change, cuts=_cuts(fr, diff), has_audio=info["audio"])
    sharp, luma = np.zeros((n, 3), np.float32), np.zeros((n, 3), np.float32)
    an = c.anchors() if len(c.anchors()) == 3 else [0.5] * 3
    for j, ax in enumerate(an):
        x0 = int(np.clip(ax * aw - c.win_w / 2, 0, aw - c.win_w))
        f = fr[:, :, x0:x0 + c.win_w].astype(np.int16)
        lap = np.abs(4 * f[:, 1:-1, 1:-1] - f[:, :-2, 1:-1] - f[:, 2:, 1:-1] - f[:, 1:-1, :-2] - f[:, 1:-1, 2:])
        # the sharp edges there are, over the contrast there is: a dark clip isn't a blurred one
        sharp[:, j] = np.percentile(lap.reshape(n, -1), 98, axis=1) / (f.reshape(n, -1).std(1) + 4)
        luma[:, j] = f.reshape(n, -1).mean(1)
    c.sharp, c.luma = sharp, luma
    small = media.area_resize(fr[:, ::4, ::4, None], 9, 8)[..., 0].reshape(n, -1).astype(np.float32)
    small -= small.mean(1, keepdims=True)
    c.sign = small / (np.linalg.norm(small, axis=1, keepdims=True) + 1e-6)
    if keep:
        keep.parent.mkdir(parents=True, exist_ok=True)
        meta = {k: getattr(c, k) for k in ("fps", "n", "w", "h", "aw", "cuts", "has_audio")}
        np.savez(keep, meta=json.dumps(meta), tx=tx, ty=ty, conf=conf, sharp=sharp, diff=diff, change=change, luma=luma, sign=c.sign)
    return c


@dataclass
class Track:
    """The motion of one clip inside one 9:16 window. Row k = frame k to k+1,
    in output pixels (zoom: share of size a frame; roll: radians)."""
    clip: Clip
    anchor: float
    cam: np.ndarray       # (n-1, 4) pan x, pan y, zoom, roll of the *picture* on screen
    fit: np.ndarray       # (n-1,) share of confident tiles the camera model explains
    sub: np.ndarray       # (n-1, 2) the subject's own motion on screen (camera included: what the eye follows)
    pos: np.ndarray       # (n-1, 2) the subject's centre, 0-1 in the window
    size: np.ndarray      # (n-1,) share of the window it covers
    sharp: np.ndarray     # (n,) against this clip's own sharp frames, 0-1
    absharp: np.ndarray   # (n,)
    luma: np.ndarray      # (n,)
    known: np.ndarray     # (n-1,) how much texture there was to measure


def track(c: Clip, anchor: float = 0.5) -> Track:
    ys, xs = _tiles(c.aw)
    X0 = np.clip(anchor * c.aw - c.win_w / 2, 0, c.aw - c.win_w)
    cx = xs + WIN / 2
    use = (cx >= X0 + 10) & (cx <= X0 + c.win_w - 10)
    px = (cx[use] - X0 - c.win_w / 2)
    py = ys + WIN / 2 - AH / 2
    GX, GY = np.meshgrid(px, py)
    gx, gy = GX.ravel().astype(np.float64), GY.ravel().astype(np.float64)
    m = max(0, c.n - 1)
    U, V = c.tx[:, :, use].reshape(m, -1).astype(np.float64), c.ty[:, :, use].reshape(m, -1).astype(np.float64)
    C = c.conf[:, :, use].reshape(m, -1).astype(np.float64)
    C = np.where(C < 0.04, 0, C)
    k = len(gx)
    one, zero = np.ones(k), np.zeros(k)
    A = np.concatenate([np.stack([one, zero, gx, -gy], 1), np.stack([zero, one, gy, gx], 1)])   # (2k, 4)
    Y = np.concatenate([U, V], 1)
    # start from the confident median, so a large subject doesn't become "the camera" by least squares
    med = np.zeros((m, 2))
    for f in range(m):
        w = C[f]
        if w.sum() > 0:
            for j, v in enumerate((U[f], V[f])):
                o = np.argsort(v)
                med[f, j] = v[o][np.searchsorted(np.cumsum(w[o]), w.sum() / 2)]
    P = np.concatenate([med, np.zeros((m, 2))], 1)
    ridge = np.diag([1e-3, 1e-3, 40.0, 40.0])
    for it in range(8):
        res = Y - P @ A.T
        e = np.hypot(res[:, :k], res[:, k:])
        s = 1.5 if it < 3 else 0.8
        w = C / (1 + (e / s) ** 2) ** 2
        W = np.concatenate([w, w], 1)
        AtA = np.einsum("fi,ij,il->fjl", W, A, A) + ridge
        AtY = np.einsum("fi,ij,fi->fj", W, A, Y)
        P = np.linalg.solve(AtA, AtY[..., None])[..., 0]
    res = Y - P @ A.T
    e = np.hypot(res[:, :k], res[:, k:])
    off = (C > 0) & (e > np.maximum(0.7, 0.35 * np.hypot(P[:, 0], P[:, 1])[:, None]))
    tot = C.sum(1) + 1e-9
    fit = 1 - (C * off).sum(1) / tot
    w = C * off
    ws = w.sum(1) + 1e-9
    has = off.sum(1) >= 2
    S = c.scale
    sub = np.stack([(w * U).sum(1) / ws, (w * V).sum(1) / ws], 1) * S
    pos = np.stack([(w * (gx / c.win_w + 0.5)).sum(1) / ws, (w * (gy / AH + 0.5)).sum(1) / ws], 1)
    sub[~has], pos[~has] = 0, 0.5
    size = np.where(has, off.mean(1), 0)
    cam = np.stack([P[:, 0] * S, P[:, 1] * S, P[:, 2], P[:, 3]], 1)
    an = c.anchors()
    j = int(np.argmin([abs(a - anchor) for a in an])) if len(an) == 3 else 1
    top = np.percentile(c.sharp[:, j], 90) + 1e-6
    return Track(clip=c, anchor=anchor, cam=cam, fit=fit, sub=sub, pos=pos, size=size,
                 sharp=np.clip(c.sharp[:, j] / top, 0, 1), absharp=c.sharp[:, j], luma=c.luma[:, j], known=(C > 0).mean(1))
