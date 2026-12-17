"""A plan to an MP4, every output frame made from named source frames.

Frames are read in order from each clip, brought to one colour description by
the app's own export rules (export.colour_of / _to_one), graded once with one
of the app's looks, cut to the 9:16 window, and piped to a single encoder: one
encode between the footage and the file. Nothing is interpolated between
frames: a speed is whole source frames skipped.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

from . import FPS, SIZE, portal as P
from .motion import Clip
from .plan import source_frames

W, H = SIZE["w"], SIZE["h"]


def ease(t: float, kind: str = "inout") -> float:
    t = float(np.clip(t, 0, 1))
    return {"inout": t * t * (3 - 2 * t), "in": t ** 2.6, "out": 1 - (1 - t) ** 3, "linear": t, "push": t ** 1.9}[kind]


def view_at(shot: dict, k: int, aspect: float, surface: tuple[float, float] | None = None) -> tuple[float, float, float]:
    """The window at output offset k: its centre (shares of the picture) and zoom.
    `view`: [{"k", "x", "y", "z", "ease"}]; else the shot's anchor, held still.
    x or y "surface" keeps the middle of the tracked surface in the middle."""
    keys = shot.get("view")
    if not keys:
        return shot["anchor"], 0.5, 1.0
    full = [{"x": shot["anchor"], "y": 0.5, "z": 1.0, **v} for v in keys]
    for v in full:
        for i, axis in enumerate("xy"):
            if v[axis] == "surface":
                v[axis] = (shot["anchor"], 0.5)[i] if surface is None else surface[i]
    if k <= full[0]["k"]:
        return full[0]["x"], full[0]["y"], full[0]["z"]
    for a, b in zip(full, full[1:]):
        if k <= b["k"]:
            e = ease((k - a["k"]) / (b["k"] - a["k"]), b.get("ease", "inout"))
            z = a["z"] * (b["z"] / a["z"]) ** e
            # the centre moves with the zoom, so a push lands on its point instead of sliding past it
            g = e if a["z"] == b["z"] else (1 / a["z"] - 1 / z) / (1 / a["z"] - 1 / b["z"])
            return a["x"] + (b["x"] - a["x"]) * g, a["y"] + (b["y"] - a["y"]) * g, z
    return full[-1]["x"], full[-1]["y"], full[-1]["z"]


def push_in(q: np.ndarray, k: float, radius: float, frames: int, start: int) -> list[dict]:
    """The camera goes to the surface until it fills the frame, so the hand-over isn't a jump in size."""
    w = min(np.hypot(*(q[1] - q[0])), np.hypot(*(q[2] - q[3]))) * k
    h = min(np.hypot(*(q[3] - q[0])), np.hypot(*(q[2] - q[1]))) * k
    r = 0.6 * radius * k
    z = 1.04 * max(W / (w - r), H / (h - r))
    return [{"k": max(0, start - 4), "x": "surface", "y": "surface", "z": 1.0}, {"k": frames - 1, "x": "surface", "y": "surface", "z": round(float(z), 3), "ease": "push"}]


class Reader:
    """A shot's frames, scaled so the picture covers the frame, in order, RGB uint8."""

    def __init__(self, clip: Clip, frames: list[int], lut: str | None = None, gain: dict | None = None, over: float = 1.0):
        from web.backend import export
        self.frames = frames
        k = max(W / clip.w, H / clip.h) * over
        self.w, self.h = int(np.ceil(clip.w * k / 2)) * 2, int(np.ceil(clip.h * k / 2)) * 2
        colour = export.colour_of(clip.path)
        up = k > 1.25
        g = gain or {}
        tone = f",lutrgb=r='clip(val*{g.get('r', 1):.4f},0,255)':g='clip(val*{g.get('g', 1):.4f},0,255)':b='clip(val*{g.get('b', 1):.4f},0,255)'" if gain else ""
        vf = (f"{colour['assume']}select='between(n,{frames[0]},{frames[-1]})',scale={self.w}:{self.h}:flags=lanczos"
              f"{export._to_one(colour)}" + (",unsharp=5:5:0.55:3:3:0" if up else "")
              + f",scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=gbrp{tone}"
              + (f",lut3d=file='{export._esc(lut)}':interp=tetrahedral" if lut else "") + ",format=rgb24")
        self.p = subprocess.Popen(["ffmpeg", "-hide_banner", "-v", "error", "-nostdin", "-i", clip.path, "-map", "0:v:0",
                                   "-vf", vf, "-fps_mode", "passthrough", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
        self.next, self.name, self.cur = frames[0], clip.name, None

    def get(self, f: int) -> np.ndarray:
        if self.cur is not None and f == self.next - 1:
            return self.cur
        while self.next <= f:
            b = self.p.stdout.read(self.w * self.h * 3)
            if len(b) < self.w * self.h * 3:
                raise RuntimeError(f"{self.name}: source frame {self.next} couldn't be read")
            self.next += 1
        self.cur = np.frombuffer(b, np.uint8).reshape(self.h, self.w, 3)
        return self.cur

    def close(self):
        self.p.stdout.close()
        self.p.kill()
        self.p.wait()


def crop(img: np.ndarray, x: float, y: float, z: float) -> np.ndarray:
    h, w = img.shape[:2]
    if z == 1.0:
        x0, y0 = int(round(np.clip(x * w - W / 2, 0, w - W))), int(round(np.clip(y * h - H / 2, 0, h - H)))
        return img[y0:y0 + H, x0:x0 + W]
    M = np.array([[1 / z, 0, x * w - W / 2 / z], [0, 1 / z, y * h - H / 2 / z], [0, 0, 1]])
    return P.warp(img, M, W, H)


def quad_on_screen(q: np.ndarray, k: float, x: float, y: float, z: float, w: int, h: int) -> np.ndarray:
    """Source corners to output pixels, through the shot's window."""
    return np.stack([(q[:, 0] * k - x * w) * z + W / 2, (q[:, 1] * k - y * h) * z + H / 2], 1)


class Title:
    """One line of type standing behind what is in front of the sky: it shows
    only where the sky does, so towers and girders pass in front of it."""

    def __init__(self, spec: dict, tmp: Path):
        import json
        from web.backend import remix
        self.spec = spec
        png = tmp / "title.png"
        line = {"text": spec["text"], "size": float(spec["size"]), "y": float(spec["y"]), "weight": spec.get("weight", "bold"), "alpha": 1.0}
        subprocess.run([str(remix.text_tool()), str(png), str(W), str(H), json.dumps({"lines": [line]})], check=True)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(png), "-f", "rawvideo", "-pix_fmt", "rgba", "-"], stdout=subprocess.PIPE, check=True).stdout
        a = np.frombuffer(raw, np.uint8).reshape(H, W, 4).astype(np.float32)
        # the helper draws a soft shadow under its letters: here only the letters are wanted
        self.alpha = np.clip((a[..., 3] / 255) * (a[..., :3].max(-1) / 255 - 0.25) / 0.7, 0, 1)
        if spec.get("dx"):
            self.alpha = np.roll(self.alpha, int(spec["dx"]), 1)
        ys = np.nonzero(self.alpha.max(1) > 0.02)[0]
        self.y0, self.y1 = int(ys[0]), int(ys[-1]) + 1

    def sky(self, img: np.ndarray) -> np.ndarray:
        """How much each pixel in the title's band is sky: near the sky's own colour at that height."""
        b = img[self.y0:self.y1].astype(np.float32)
        s = b[::4, ::4]
        blue = (s[..., 2] > s[..., 0] + 8) & (s.mean(-1) > 110)
        if blue.mean() < 0.08:
            return np.zeros(b.shape[:2], np.float32)
        yy, xx = np.mgrid[0:s.shape[0], 0:s.shape[1]] / 100.0
        A = np.stack([np.ones(blue.sum()), yy[blue], xx[blue], yy[blue] ** 2], 1)
        co = np.linalg.lstsq(A, s[blue], rcond=None)[0]
        for _ in range(3):       # sky only: drop the blue-ish glass of towers and fit again
            e = np.abs(s[blue] - A @ co).max(-1) < 22
            if e.sum() > 50:
                co = np.linalg.lstsq(A[e], s[blue][e], rcond=None)[0]
        Y, X = np.mgrid[0:b.shape[0], 0:b.shape[1]].astype(np.float32) / 400.0
        fit = np.stack([np.ones_like(Y), Y, X, Y ** 2], -1) @ co.astype(np.float32)
        d = np.abs(b - fit).max(-1)
        return np.clip((46 - d) / 20, 0, 1)

    def draw(self, img: np.ndarray, k: int) -> np.ndarray:
        """k: output frame. Returns a new frame when the title is up."""
        s = self.spec
        a, b = s["at"], s["at"] + s["frames"]
        if not a <= k < b:
            return img
        up = ease((k - a + 1) / s.get("in", 8), "out") * ease((b - k) / s.get("out", 10), "linear")
        m = (self.alpha[self.y0:self.y1] * self.sky(img) * up)[..., None]
        out = np.array(img, np.float32)
        out[self.y0:self.y1] = out[self.y0:self.y1] * (1 - m) + np.array(s.get("colour", [255, 250, 240]), np.float32) * m
        return out


def encoder(out: Path, wav: Path | None, n: int) -> subprocess.Popen:
    from web.backend import export
    args = ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-nostdin", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
            "-r", str(FPS), "-i", "-"]
    if wav:
        args += ["-i", str(wav)]
    args += ["-map", "0:v"] + (["-map", "1:a"] if wav else []) + [
        "-vf", f"scale=in_range=pc:out_color_matrix=bt709:out_range=tv,format=yuv420p,{export.TAGGED}",
        "-frames:v", str(n), "-r", str(FPS), "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-profile:v", "high", "-g", "30",
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
    if wav:
        args += ["-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2"]
    return subprocess.Popen(args + ["-movflags", "+faststart", str(out)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)


def frames_of(plan: dict, clips: dict[str, Clip], tmp: Path, lut: str | None = None, first: int = 0, last: int | None = None, say=print):
    """Yield (output frame, RGB uint8 picture, source record)."""
    last = plan["frames"] if last is None else last
    titles = [Title(t, tmp) for t in plan.get("titles", [])]
    shots = plan["shots"]
    for s, shot in enumerate(shots):
        a, b = shot["at"], shot["at"] + shot["frames"]
        if b <= first or a >= last:
            continue
        c = clips[shot["clip"]]
        src = source_frames(shot)
        rd = Reader(c, src, lut, shot.get("gain"))
        hole = shot.get("portal")
        inner = quad = None
        if hole:
            nx = shots[s + 1]
            nc = clips[nx["clip"]]
            lead = b - (a + hole["from"])
            # the next shot is already running inside the surface: its first frame on the cut is `src`,
            # so `lead` frames before the cut it is that many steps earlier
            early = [nx["src"] - (lead - i) * nx["step"] for i in range(lead)]
            if early[0] < 0:
                raise ValueError("the next shot has no footage before its first frame to show inside the portal")
            inner = Reader(nc, early, lut, nx.get("gain"))
            quad = P.track(c.path, hole["corners"], hole["frame"], src[hole["from"]], src[-1], mask=hole.get("mask"), on=hole.get("on"))
            hole["track"] = quad.report()
            if not quad.reliable:
                raise ValueError("the portal's surface can't be followed: " + quad.why)
            if not shot.get("view"):
                shot = {**shot, "view": push_in(quad.corners[-1], rd.h / c.h, hole.get("radius", 0), shot["frames"], hole["from"])}
            mask = _mask_frames(hole, src, rd) if hole.get("mask") else None
        try:
            for k in range(shot["frames"]):
                g = a + k
                if g >= last:
                    break
                img = rd.get(src[k])
                if g < first and not inner:
                    continue
                x, y, z = view_at(shot, k, c.w / c.h, tuple(quad.at(src[k]).mean(0) / (c.w, c.h)) if quad else None)
                if z != 1.0:                       # the window stays inside the picture that was filmed
                    x, y = (float(np.clip(v, e / 2 / z, 1 - e / 2 / z)) for v, e in ((x, W / rd.w), (y, H / rd.h)))
                pic = crop(img, x, y, z)
                rec = {"frame": g, "shot": shot["id"], "clip": shot["clip"], "source_frame": src[k], "source_s": round(src[k] / c.fps, 4)}
                if inner and k >= hole["from"]:
                    i = k - hole["from"]
                    nimg = inner.get(early[i])
                    npic = crop(nimg, *view_at(nx, -(lead - i), nc.w / nc.h))
                    for t in titles:
                        npic = t.draw(npic, g)
                    q = quad_on_screen(quad.at(src[k]), rd.h / c.h, x, y, z, rd.w, rd.h)
                    e = ease((i + 1 - hole.get("settle", 0)) / (lead - hole.get("settle", 0)), "inout")
                    full = np.array([[0, 0], [W, 0], [W, H], [0, H]], float)
                    C = q * (1 - e) + full * e                 # lies on the surface first, fills the frame at the cut
                    qs = quad.at(src[k]) * rd.h / c.h
                    qsize = (np.hypot(*(qs[1] - qs[0])), np.hypot(*(qs[3] - qs[0])))
                    m = P.rounded(q, qsize, hole.get("radius", 0) * rd.h / c.h, W, H)
                    if mask is not None:
                        m = m * (1 - crop(mask[src[k]], x, y, z)[..., 0].astype(np.float32) / 255)
                    ys, xs = np.nonzero(m > 0.002)
                    if len(ys):
                        box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
                        small = np.asarray(npic, np.float32)
                        shrink = np.hypot(*(C[1] - C[0])) / W
                        r = 1
                        if shrink < 0.7:                        # drawn smaller: average first, or fine detail shimmers
                            small = (small[0::2, 0::2] + small[1::2, 0::2] + small[0::2, 1::2] + small[1::2, 1::2]) / 4
                            r = 2
                        Hm = P.homography(C, full / r)
                        fill = P.warp(small, Hm, W, H, box)
                        mm = m[box[1]:box[3], box[0]:box[2], None]
                        flash = hole.get("open", 4)
                        mm = mm * min(1.0, (i + 1) / flash)
                        pic = np.array(pic, np.float32)
                        pic[box[1]:box[3], box[0]:box[2]] = pic[box[1]:box[3], box[0]:box[2]] * (1 - mm) + fill * mm
                    rec["inside"] = {"clip": nx["clip"], "source_frame": early[i], "source_s": round(early[i] / nc.fps, 4)}
                else:
                    for t in titles:
                        pic = t.draw(pic, g)
                if g >= first:
                    yield g, (pic if pic.dtype == np.uint8 else np.clip(pic + 0.5, 0, 255).astype(np.uint8)), rec
        finally:
            rd.close()
            if inner:
                inner.close()


def _mask_frames(hole: dict, src: list[int], rd: Reader) -> dict[int, np.ndarray]:
    """A foreground mask video, white where something passes in front of the surface, frame for frame with the shot."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", hole["mask"], "-vf",
                          f"select='between(n,{src[0]},{src[-1]})',scale={rd.w}:{rd.h},format=gray", "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-"], stdout=subprocess.PIPE, check=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, rd.h, rd.w, 1)
    return {src[0] + i: f for i, f in enumerate(fr)}


def render(plan: dict, clips: dict[str, Clip], out: Path, wav: Path | None, tmp: Path, lut: str | None = None, say=print) -> list[dict]:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp.mkdir(parents=True, exist_ok=True)
    enc = encoder(out, wav, plan["frames"])
    recs = []
    try:
        for g, pic, rec in frames_of(plan, clips, tmp, lut, say=say):
            enc.stdin.write(np.ascontiguousarray(pic).tobytes())
            recs.append(rec)
            if g % 120 == 119:
                say(f"  {g + 1} of {plan['frames']} frames")
    finally:
        enc.stdin.close()
        err = enc.stderr.read().decode(errors="replace")
        enc.wait()
    if enc.returncode:
        raise RuntimeError("the encoder stopped: " + err[-400:])
    return recs


def contact_sheet(video: Path, at: int, out: Path, reach: int = 6, h: int = 480) -> None:
    """The finished file's own frames either side of a cut: at-reach … at+reach, the first new frame outlined."""
    w = h * 9 // 16 // 2 * 2
    n = 2 * reach + 1
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"select='between(n,{at - reach},{at + reach})',scale={w}:{h}",
                          "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, check=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
    cols, gap = 7, 10
    rows = int(np.ceil(n / cols))
    sheet = np.full((rows * (h + gap) + gap, cols * (w + gap) + gap, 3), 24, np.uint8)
    for i, f in enumerate(fr):
        y, x = gap + (i // cols) * (h + gap), gap + (i % cols) * (w + gap)
        if i == reach:
            sheet[y - 5:y + h + 5, x - 5:x + w + 5] = (199, 181, 255)
        sheet[y:y + h, x:x + w] = f
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{sheet.shape[1]}x{sheet.shape[0]}",
                    "-i", "-", "-frames:v", "1", "-update", "1", str(out)], input=sheet.tobytes(), check=True)
