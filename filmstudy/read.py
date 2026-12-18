"""One decode of a finished film, at the size the study works on.

cutgrammar's `media.load()` keeps 48x27: enough for histograms and frame
differences, too small to follow a road to its vanishing point or to tell
a push-in from a pan. A film studied for its editing is read once at
`WIDE` pixels across, every frame, at its own frame rate. Everything the
study measures comes from these arrays; the file is opened again only to
make pictures for a person to look at (sheets.py).

The same read also yields a cutgrammar `Media` (the 48x27 grid is derived
in memory), so the existing measurements -- dissolves, dips, the tempo --
run on it without a second decode.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field

import numpy as np

from cutgrammar import media as cg_media

WIDE = 256            # analysis width in pixels
SR = 22_050           # the study's sound: mono, enough to hear hats and clicks (to 11 kHz)
BAR_LUMA = 20         # a row or column never brighter than this is a letterbox bar
BAR_SAMPLES = 200


@dataclass
class Film:
    path: str
    fps: float
    rate: str                 # the frame rate as the file states it, "24000/1001"
    duration: float
    width: int                # source pixels
    height: int
    frames: np.ndarray        # (n, H, W, 3) uint8, bars cropped off
    grey: np.ndarray          # (n, H, W) uint8 luma
    audio: np.ndarray         # mono float32 at SR
    media: cg_media.Media     # the same film as cutgrammar reads it
    bars: tuple[int, int, int, int] = (0, 0, 0, 0)   # top, bottom, left, right, in analysis pixels
    meta: dict = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.frames)

    def t(self, frame: int) -> float:
        return frame / self.fps


def _luma(frames: np.ndarray) -> np.ndarray:
    out = np.zeros(frames.shape[:3], dtype=np.uint8)
    for a in range(0, len(frames), 512):
        f = frames[a:a + 512].astype(np.float32)
        out[a:a + 512] = np.clip(0.2126 * f[..., 0] + 0.7152 * f[..., 1] + 0.0722 * f[..., 2] + 0.5, 0, 255)
    return out


def _bars(frames: np.ndarray) -> tuple[int, int, int, int]:
    """Letterbox / pillarbox bars baked into the picture, in pixels."""
    n = len(frames)
    pick = np.linspace(0, n - 1, min(n, BAR_SAMPLES)).astype(int)
    top_luma = frames[pick].max(axis=(0, 3))         # (H, W): the brightest each pixel ever gets
    rows = top_luma.max(axis=1) > BAR_LUMA
    cols = top_luma.max(axis=0) > BAR_LUMA
    if not rows.any() or not cols.any():
        return 0, 0, 0, 0
    r = np.flatnonzero(rows); c = np.flatnonzero(cols)
    return int(r[0]), int(len(rows) - 1 - r[-1]), int(c[0]), int(len(cols) - 1 - c[-1])


def load(path: str, verbose: bool = False, limit_s: float | None = None) -> Film:
    info = cg_media.probe(path)
    v = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    if v is None:
        raise ValueError(f"no video stream in {path}")
    has_audio = any(s.get("codec_type") == "audio" for s in info["streams"])
    rate = cg_media._rate(v) or "30/1"
    fps = cg_media._parse_fps(v)
    w, h = int(v["width"]), int(v["height"])
    aw = WIDE
    ah = max(2, int(round(WIDE * h / w / 2)) * 2)
    head = ["-t", f"{limit_s:.3f}"] if limit_s else []
    if verbose:
        print(f"  decoding {path} at {aw}x{ah}, {fps:.3f} fps")
    # The same grid rules as media.load(): one even grid at the stated rate
    # from the file's zero, kept through any change of frame properties.
    raw = cg_media._run([
        "ffmpeg", "-v", "error", "-reinit_filter", "0", "-i", path, *head,
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-vf", f"fps={rate}:start_time=0,scale={aw}:{ah}:flags=area",
        "-fps_mode", "passthrough", "-",
    ])
    stride = aw * ah * 3
    n = len(raw) // stride
    frames = np.frombuffer(raw[: n * stride], dtype=np.uint8).reshape(n, ah, aw, 3)
    del raw
    top, bottom, left, right = _bars(frames)
    if top or bottom or left or right:
        frames = np.ascontiguousarray(frames[:, top:ah - bottom, left:aw - right])

    def sound(sr: int) -> np.ndarray:
        if not has_audio:
            return np.zeros(0, dtype=np.float32)
        a = subprocess.run(["ffmpeg", "-v", "error", "-i", path, *head, "-map", "0:a:0",
                            "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"], capture_output=True)
        if a.returncode != 0:
            raise RuntimeError(f"ffmpeg failed on the sound: {a.stderr.decode()[:300]}")
        return np.frombuffer(a.stdout, dtype=np.float32).copy()

    duration = float(info["format"].get("duration") or n / fps)
    if limit_s:
        duration = min(duration, limit_s)
    small = np.concatenate([cg_media.area_resize(frames[a:a + 256], cg_media.FRAME_W, cg_media.FRAME_H)
                            for a in range(0, n, 256)]) if n else np.zeros((0, 27, 48, 3), np.uint8)
    tags = {**info["format"].get("tags", {}), **v.get("tags", {})}
    m = cg_media.Media(path=path, fps=fps, duration=duration, width=w, height=h,
                       creation_time=tags.get("creation_time"), location=None,
                       frames=small, audio=sound(cg_media.AUDIO_SR),
                       meta={"tags": tags, "codec": v.get("codec_name")})
    return Film(path=path, fps=fps, rate=rate, duration=duration, width=w, height=h,
                frames=frames, grey=_luma(frames), audio=sound(SR), media=m,
                bars=(top, bottom, left, right),
                meta={"codec": v.get("codec_name"), "analysis": [frames.shape[2], frames.shape[1]],
                      "bitrate": info["format"].get("bit_rate"), "size": info["format"].get("size")})
