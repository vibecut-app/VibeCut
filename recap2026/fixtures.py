"""Synthetic clips with known motion, for testing the recap's logic.

These are *fixtures*, labelled as such: every file is named `fx-…`, every
frame carries a three-stripe tag in its top-left corner, and `fixtures.json`
beside them records the motion that was built in (direction and speed in
pixels per frame, the laugh's seconds, the mirror's corners, where the lens
is covered). Nothing here is footage; the recap command builds them only
when no media folder was given, and says so in its log.

Each clip exists to exercise one rule of the matcher or the plan:

  fx-A-blue-right      a figure crossing right at 3 px/f, static camera (the outgoing side)
  fx-B-warm-right      the same figure and motion in another room (the positive match)
  fx-L-teal-right-fast the same direction at 5 px/f (a runner-up: speed mismatch)
  fx-C-green-left      the figure crossing *left* (reversed motion: rejected)
  fx-A-reversed        fx-A played backwards (reversed and a duplicate picture: rejected)
  fx-D-blur-right      fx-B's motion through a heavy blur (blur: rejected)
  fx-E-held            one still frame (held frames: rejected)
  fx-F-campan          a still scene under a camera pan (camera motion, not subject motion)
  fx-G-mirror          a room with a mirror quad that drifts, a hand crossing it (the portal)
  fx-H-laugh           a candid figure with a laugh burst in its sound at 1.5-2.5 s
  fx-I-lenscover       motion, then a hand covering the lens from frame 100
  fx-J-spin            an arm turning a full circle every 120 frames (the loop)
  fx-K-pink-down       the figure moving down (a different direction for the chain)
  fx-N-friends         three figures together (the "friends" shot)
"""

from __future__ import annotations

import json
import subprocess
import wave
from pathlib import Path

import numpy as np

from . import FPS

W, H = 540, 960          # fixture size, 9:16; the renderer scales to the output size
TAG = 3                  # stripes of the fixture tag


def _bg(rng: np.random.Generator, base: tuple[int, int, int], w: int = W, h: int = H) -> np.ndarray:
    """A room: a soft gradient with fixed texture, so phase correlation has something to hold."""
    y = np.linspace(0, 1, h)[:, None, None]
    col = np.array(base, np.float32)[None, None, :]
    img = col * (0.75 + 0.25 * y)
    tex = rng.normal(0, 7, (h, w, 1)).astype(np.float32)
    # a few "furniture" bars
    for _ in range(6):
        x0, y0 = int(rng.integers(0, w - 60)), int(rng.integers(0, h - 60))
        bw, bh = int(rng.integers(40, 160)), int(rng.integers(20, 120))
        img[y0:y0 + bh, x0:x0 + bw] *= 0.8
    # and plaster: texture coarse enough to survive being read at 320 px, as a real wall's does
    coarse = rng.normal(0, 11, (h // 10 + 1, w // 10 + 1, 1)).astype(np.float32)
    tex += np.repeat(np.repeat(coarse, 10, 0), 10, 1)[:h, :w]
    return np.clip(img + tex, 0, 255)


def _figure(img: np.ndarray, cx: float, cy: float, colour=(230, 190, 150), scale: float = 1.0) -> None:
    """A standing figure: a body ellipse under a head circle, centred at (cx, cy)."""
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    bw, bh = 34 * scale, 80 * scale
    body = ((xx - cx) / bw) ** 2 + ((yy - cy) / bh) ** 2 <= 1
    head = (xx - cx) ** 2 + (yy - (cy - bh - 22 * scale)) ** 2 <= (26 * scale) ** 2
    img[body] = np.array((70, 90, 160), np.float32) * 0.9
    # a striped shirt with a check in it: cloth has texture, and a flat shape can't be followed
    check = body & ((((yy - cy) // (9 * scale)) + ((xx - cx) // (11 * scale))) % 2 == 0)
    img[check] = np.array((120, 140, 215), np.float32)
    img[head] = np.array(colour, np.float32)


def _tag(img: np.ndarray) -> None:
    for k in range(TAG):
        img[8 + k * 14:8 + k * 14 + 8, 8:68] = (255, 255, 255) if k % 2 == 0 else (255, 80, 80)


def _write(frames, path: Path, audio: np.ndarray | None = None, n: int | None = None) -> None:
    """Frames (an iterable of (H, W, 3) uint8) to an H.264 file; `audio` mono float at 48 kHz, else silence."""
    path.parent.mkdir(parents=True, exist_ok=True)
    wav = path.with_suffix(".tmp.wav")
    total = n if n is not None else None
    if audio is None:
        audio = np.zeros(int((total or 150) / FPS * 48000), np.float32)
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(48000)
        f.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    cmd = ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-nostdin",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", str(wav), "-map", "0:v", "-map", "1:a", "-shortest",
           "-c:v", "libx264", "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for fr in frames:
        p.stdin.write(np.ascontiguousarray(fr, np.uint8).tobytes())
    p.stdin.close()
    err = p.stderr.read().decode(errors="replace")
    p.wait()
    wav.unlink(missing_ok=True)
    if p.returncode != 0:
        raise RuntimeError(f"fixture {path.name}: {err[-300:]}")


def _crossing(bg: np.ndarray, n: int, x0: float, y0: float, vx: float, vy: float, bob: float = 1.5,
              blur: float = 0.0, scale: float = 1.9):
    for k in range(n):
        img = bg.copy()
        _figure(img, x0 + vx * k, y0 + vy * k + bob * np.sin(k / 6), scale=scale)
        _tag(img)
        if blur:
            img = _blur(img, blur)
        yield img.astype(np.uint8)


def _blur(img: np.ndarray, sigma: float) -> np.ndarray:
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    out = img
    for ax in (0, 1):
        out = np.apply_along_axis(lambda m: np.convolve(np.pad(m, r, mode="edge"), k, mode="valid"), ax, out)
    return out


def _laugh(seconds: float, at: tuple[float, float], sr: int = 48000) -> np.ndarray:
    """A 'ha-ha-ha': noise bursts at 5 a second with a voiced tone under them."""
    n = int(seconds * sr)
    t = np.arange(n) / sr
    rng = np.random.default_rng(7)
    env = np.zeros(n, np.float32)
    on = (t >= at[0]) & (t < at[1])
    env[on] = (0.5 + 0.5 * np.sin(2 * np.pi * 5 * t[on] - np.pi / 2)) ** 2
    voice = 0.4 * np.sin(2 * np.pi * 220 * t) + 0.2 * np.sin(2 * np.pi * 440 * t)
    return (env * (0.5 * rng.normal(0, 0.3, n).astype(np.float32) + voice)).astype(np.float32) * 0.6


def build(out: Path) -> dict:
    """Write every fixture under `out` and return the record (`fixtures.json`)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rooms = {
        "blue": _bg(np.random.default_rng(1), (90, 120, 200)),
        "warm": _bg(np.random.default_rng(2), (210, 150, 110)),
        "green": _bg(np.random.default_rng(3), (110, 170, 120)),
        "grey": _bg(np.random.default_rng(4), (150, 150, 160)),
        "pink": _bg(np.random.default_rng(5), (220, 150, 190)),
        "teal": _bg(np.random.default_rng(6), (90, 170, 170)),
        "night": _bg(np.random.default_rng(8), (60, 60, 90)),
    }
    recs: list[dict] = []

    def add(name: str, **meta) -> Path:
        p = out / f"{name}.mp4"
        recs.append({"name": p.name, "path": str(p), **meta})
        return p

    # A: the outgoing side; a figure crossing right at 3 px/f for 200 frames
    _write(_crossing(rooms["blue"], 200, 40, 560, 3, 0), add("fx-A-blue-right", frames=200, motion={"kind": "subject", "vx": 3, "vy": 0}), n=200)
    # B: the same motion in another room: the positive match
    _write(_crossing(rooms["warm"], 180, 110, 575, 3, 0), add("fx-B-warm-right", frames=180, motion={"kind": "subject", "vx": 3, "vy": 0}), n=180)
    # L: same direction, faster: a runner-up with a speed mismatch
    _write(_crossing(rooms["teal"], 150, -90, 560, 5, 0), add("fx-L-teal-right-fast", frames=150, motion={"kind": "subject", "vx": 5, "vy": 0}), n=150)
    # C: reversed direction
    _write(_crossing(rooms["green"], 180, 480, 570, -3, 0), add("fx-C-green-left", frames=180, motion={"kind": "subject", "vx": -3, "vy": 0}), n=180)
    # A reversed: ffmpeg's reverse of A
    rev = add("fx-A-reversed", frames=200, motion={"kind": "subject", "vx": -3, "vy": 0}, reversed_of="fx-A-blue-right.mp4")
    subprocess.run(["ffmpeg", "-hide_banner", "-v", "error", "-y", "-i", str(out / "fx-A-blue-right.mp4"),
                    "-vf", "reverse", "-af", "areverse", "-c:v", "libx264", "-preset", "fast", "-crf", "14",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(rev)], check=True)
    # D: B's motion through a heavy blur
    _write(_crossing(rooms["warm"], 150, 110, 575, 3, 0, blur=5.0), add("fx-D-blur-right", frames=150, motion={"kind": "subject", "vx": 3, "vy": 0}, blurred=True), n=150)
    # E: a held frame
    still = rooms["grey"].copy()
    _figure(still, 270, 560)
    _tag(still)
    _write((still.astype(np.uint8) for _ in range(150)), add("fx-E-held", frames=150, motion={"kind": "none", "vx": 0, "vy": 0}, held=True), n=150)
    # F: a camera pan over a still scene (the scene has a figure standing still)
    wide = _bg(np.random.default_rng(9), (170, 160, 140), w=W + 3 * 150 + 20)
    _figure(wide, 500, 560)

    def pan():
        for k in range(150):
            x = 10 + 3 * k
            img = wide[:, x:x + W].copy()
            _tag(img)
            yield img.astype(np.uint8)
    _write(pan(), add("fx-F-campan", frames=150, motion={"kind": "camera", "vx": -3, "vy": 0}), n=150)
    # G: a mirror quad drifting right, a hand crossing it late; the mask is the hand
    quad0 = np.array([[150, 300], [400, 290], [405, 640], [145, 650]], np.float32)
    mask_frames: list[np.ndarray] = []

    def mirror():
        for k in range(150):
            img = rooms["night"].copy()
            q = quad0 + np.array([1.0 * k, 0.3 * k], np.float32)
            yy, xx = np.mgrid[0:H, 0:W]
            inside = _in_quad(xx, yy, q)
            border = _in_quad(xx, yy, _grow(q, 9)) & ~inside
            img[inside] = (40, 42, 48)
            img[border] = (235, 225, 200)
            m = np.zeros((H, W), np.uint8)
            if 90 <= k < 135:
                hx, hy = 120 + 6 * (k - 90), 620 - 2 * (k - 90)
                hand = (xx - hx) ** 2 + (yy - hy) ** 2 <= 48 ** 2
                img[hand] = (120, 80, 60)
                m[hand] = 255
            mask_frames.append(m)
            _tag(img)
            yield img.astype(np.uint8)
    gp = add("fx-G-mirror", frames=150, motion={"kind": "quad", "vx": 1.0, "vy": 0.3},
             corners={"frame": 0, "corners": quad0.tolist()}, mask="fx-G-mirror.mask.mp4",
             hand_frames=[90, 135])
    _write(mirror(), gp, n=150)
    _write((np.repeat(m[:, :, None], 3, axis=2) for m in mask_frames), out / "fx-G-mirror.mask.mp4", n=150)
    # H: a candid figure, a laugh in the sound at 1.5-2.5 s
    _write(_crossing(rooms["pink"], 150, 270, 580, 0, 0, bob=4.0), add("fx-H-laugh", frames=150, motion={"kind": "subject", "vx": 0, "vy": 0}, laugh=[1.5, 2.5]),
           audio=_laugh(150 / FPS, (1.5, 2.5)), n=150)
    # I: motion, then a hand covering the lens from frame 100 (dark grey, not black)
    def cover():
        for k in range(120):
            img = rooms["teal"].copy()
            _figure(img, 100 + 3 * k, 560)
            if k >= 85:
                r = 40 + 30 * (k - 85)
                yy, xx = np.mgrid[0:H, 0:W]
                disc = (xx - 270) ** 2 + (yy - 1100) ** 2 <= r ** 2
                img[disc] = (22, 18, 16)
            _tag(img)
            yield img.astype(np.uint8)
    _write(cover(), add("fx-I-lenscover", frames=120, motion={"kind": "subject", "vx": 3, "vy": 0}, dark_from=100), n=120)
    # J: an arm turning a full circle every 120 frames: a continuous action for the loop
    def spin():
        yy, xx = np.mgrid[0:H, 0:W]
        for k in range(240):
            img = rooms["grey"].copy()
            a = 2 * np.pi * k / 120
            cx, cy = 270, 520
            _figure(img, cx, cy + 60)
            ex, ey = cx + 190 * np.cos(a), cy + 190 * np.sin(a)
            # the arm: points within 10 px of the segment centre -> (ex, ey)
            dx, dy = ex - cx, ey - cy
            t = np.clip(((xx - cx) * dx + (yy - cy) * dy) / (dx * dx + dy * dy), 0, 1)
            d2 = (xx - (cx + t * dx)) ** 2 + (yy - (cy + t * dy)) ** 2
            img[d2 <= 100] = (240, 200, 160)
            img[(xx - ex) ** 2 + (yy - ey) ** 2 <= 20 ** 2] = (250, 230, 60)
            _tag(img)
            yield img.astype(np.uint8)
    _write(spin(), add("fx-J-spin", frames=240, motion={"kind": "spin", "period": 120}), n=240)
    # K: the figure moving down
    _write(_crossing(rooms["pink"], 150, 300, 300, 0, 3, bob=0), add("fx-K-pink-down", frames=150, motion={"kind": "subject", "vx": 0, "vy": 3}), n=150)
    # N: three figures together, swaying
    def friends():
        for k in range(150):
            img = rooms["green"].copy()
            for j, x in enumerate((130, 270, 410)):
                _figure(img, x + 6 * np.sin(k / 9 + j), 580 + 3 * np.cos(k / 7 + j), scale=0.9)
            _tag(img)
            yield img.astype(np.uint8)
    _write(friends(), add("fx-N-friends", frames=150, motion={"kind": "subject", "vx": 0, "vy": 0}, people=3), n=150)

    rec = {"fixtures": True, "note": "Synthetic fixtures with known motion (recap2026/fixtures.py). Not footage.",
           "size": [W, H], "fps": FPS, "clips": recs,
           "corners": {"fx-G-mirror.mp4": {"frame": 0, "corners": quad0.tolist(), "mask": str(out / "fx-G-mirror.mask.mp4")}},
           "laughs": {"fx-H-laugh.mp4": [1.5, 2.5]}, "people": {"fx-N-friends.mp4": 3}}
    (out / "fixtures.json").write_text(json.dumps(rec, indent=1))
    (out / "FIXTURES.md").write_text("These clips are synthetic fixtures built by recap2026/fixtures.py, not footage. "
                                     "Every frame carries a striped tag top-left. fixtures.json records the motion built in.\n")
    return rec


def _in_quad(xx: np.ndarray, yy: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Pixels inside a convex quad given clockwise (image coordinates)."""
    inside = np.ones(xx.shape, bool)
    for i in range(4):
        x0, y0 = q[i]
        x1, y1 = q[(i + 1) % 4]
        inside &= ((x1 - x0) * (yy - y0) - (y1 - y0) * (xx - x0)) >= 0
    return inside


def _grow(q: np.ndarray, px: float) -> np.ndarray:
    c = q.mean(axis=0)
    d = q - c
    return c + d * (1 + px / np.linalg.norm(d, axis=1, keepdims=True).mean())


if __name__ == "__main__":
    import sys
    build(Path(sys.argv[1] if len(sys.argv) > 1 else "out/recap2026/fixtures"))
