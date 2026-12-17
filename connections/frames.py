"""A shot as small frames at film rate, and stills to look at.

The index keeps one frame a second, which is enough to know what a shot
shows and far too coarse to say on which frame a cut should fall or which
way the picture is moving when it does. A *reel* is the shot decoded once at
`FPS` frames a second, `LONG` pixels on its long side, kept beside the
clip's index. It is only made for shots that reached the shortlist
(search.py), so the cost follows the number of promising shots, not the size
of the shoot.

HDR clips are toned the way the thumbnails are (media.to_sdr), so colours
compare as the creator saw them.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import numpy as np

from cutgrammar import bestframe, media

from . import VERSION

FPS = 12.0          # frames a second in a reel: fine enough to place a cut within a frame or two of 30 fps [prior]
LONG = 128          # a reel frame's long side, pixels
MAX_S = 45.0        # a shot longer than this is read to here (a long take's later part is not searched)
MAX_FRAMES = 360


def _size(rec: dict, long: int) -> tuple[int, int]:
    w, h = int(rec.get("width") or 16), int(rec.get("height") or 9)
    if w >= h:
        return long, max(2, int(round(long * h / w / 2)) * 2)
    return max(2, int(round(long * w / h / 2)) * 2), long


def _meta(rec: dict) -> dict:
    """The clip's colour description, for the HDR tone map (probed once per call site)."""
    try:
        streams = media.probe(rec["path"]).get("streams", [])
        v = next(s for s in streams if s.get("codec_type") == "video")
        return {"transfer": v.get("color_transfer"), "primaries": v.get("color_primaries"), "matrix": v.get("color_space")}
    except Exception:  # noqa: BLE001 -- unread colour = shown as decoded
        return {}


def _decode(path: str, start: float, dur: float, w: int, h: int, fps: float) -> np.ndarray:
    cmd = ["ffmpeg", "-v", "error", "-hwaccel", "videotoolbox", "-ss", f"{max(0.0, start):.3f}", "-t", f"{dur:.3f}", "-i", path,
           "-vf", f"fps={fps:.4f},scale={w}:{h}:flags=area", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode != 0 or len(p.stdout) < w * h * 3:
        # no hardware decoder (not a Mac, or a codec it refuses): the software one
        p = subprocess.run([c for c in cmd if c not in ("-hwaccel", "videotoolbox")], capture_output=True)
    n = len(p.stdout) // (w * h * 3)
    return np.frombuffer(p.stdout[: n * w * h * 3], np.uint8).reshape(n, h, w, 3)


def reel(rec: dict, start: float, end: float, cache: Path | None = None) -> dict:
    """{"t": seconds in the clip's own file, "rgb": (n, h, w, 3) uint8, "fps"}.
    `cache`: the folder to keep it in (the clip's index folder)."""
    start = max(0.0, float(start))
    end = min(float(end), start + MAX_S)
    dur = max(0.2, end - start)
    fps = min(FPS, MAX_FRAMES / dur)
    f = None
    if cache is not None:
        f = cache / "connect" / f"reel{VERSION}_{int(start * 100)}_{int(end * 100)}_{LONG}.npz"
        if f.exists():
            try:
                z = np.load(f)
                return {"t": z["t"], "rgb": z["rgb"], "fps": float(z["fps"])}
            except (OSError, ValueError, KeyError):
                pass
    w, h = _size(rec, LONG)
    rgb = _decode(rec["path"], start, dur, w, h, fps)
    if len(rgb):
        rgb = media.to_sdr(rgb, _meta(rec))
    t = start + np.arange(len(rgb), dtype=np.float32) / fps
    if f is not None and len(rgb):
        f.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(f, t=t, rgb=rgb, fps=np.float32(fps))
    return {"t": t, "rgb": rgb, "fps": fps}


def samples(rec: dict, folder: Path, long: int = LONG) -> np.ndarray:
    """The index's own sample frames of a clip (about one a second), small:
    (n, h, w, 3) uint8. Already toned when they were written. One ffmpeg call
    a clip; nothing of the original is decoded."""
    files = (rec.get("samples") or {}).get("files") or []
    if not files:
        return np.zeros((0, 2, 2, 3), np.uint8)
    w, h = _size(rec, long)
    p = subprocess.run(["ffmpeg", "-v", "error", "-start_number", "0", "-i", str(folder / "samples" / "%04d.jpg"),
                        "-vf", f"scale={w}:{h}:flags=area", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True)
    n = len(p.stdout) // (w * h * 3)
    return np.frombuffer(p.stdout[: n * w * h * 3], np.uint8).reshape(n, h, w, 3)


def still(rec: dict, t: float, long: int = 480) -> np.ndarray | None:
    """One frame of the original at `t`, big enough to look at, toned for an SDR screen."""
    w, h = _size(rec, long)
    for seek in (max(0.0, t), max(0.0, t - 0.2)):
        p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{seek:.3f}", "-i", rec["path"], "-frames:v", "1",
                            "-vf", f"scale={w}:{h}:flags=area", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True)
        if p.returncode == 0 and len(p.stdout) >= w * h * 3:
            img = np.frombuffer(p.stdout[: w * h * 3], np.uint8).reshape(1, h, w, 3)
            return media.to_sdr(img, _meta(rec))[0]
    return None


def jpeg(img: np.ndarray, quality: int = 4) -> bytes:
    with tempfile.TemporaryDirectory() as d:
        f = str(Path(d) / "x.jpg")
        bestframe.write_jpegs([img], [f], quality=quality)
        return Path(f).read_bytes()


def view(img: np.ndarray, aspect: float) -> np.ndarray:
    """The middle of a frame cut to `aspect` (width / height): what the
    viewer sees when a shot filmed one way fills a frame of another, as
    Make's fill does. Two frames are only ever compared in the same view."""
    h, w = img.shape[:2]
    if w / h > aspect * 1.02:
        nw = max(2, int(round(h * aspect)))
        x = (w - nw) // 2
        return img[:, x:x + nw]
    if w / h < aspect / 1.02:
        nh = max(2, int(round(w / aspect)))
        y = (h - nh) // 2
        return img[y:y + nh]
    return img


def resize(img: np.ndarray, w: int, h: int) -> np.ndarray:
    """Nearest-area resize for small float or uint8 images (grids this small need nothing finer)."""
    ih, iw = img.shape[:2]
    if (ih, iw) == (h, w):
        return img
    ys = np.minimum((np.arange(h) + 0.5) * ih / h, ih - 1).astype(int)
    xs = np.minimum((np.arange(w) + 0.5) * iw / w, iw - 1).astype(int)
    return img[ys][:, xs]
