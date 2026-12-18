"""Made-up films for the tests of the close reader (cutgrammar/deepref.py)
and of saved techniques (web/backend/refintel.py): textured pictures that
pan at a known speed, cut on known frames, and click at known seconds. Every
helper sets one thing, so a test can build two films that differ in one
respect. Needs ffmpeg."""

from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

W, H, FPS, SR = 320, 180, 30, 16000


def place(seed: int, wide: int = 2400) -> np.ndarray:
    """A picture of somewhere, much wider than the frame: detail at three sizes, its own brightness."""
    rng = np.random.default_rng(seed)
    out = np.zeros((H, wide), np.float32)
    for size, amp in ((6, 22.0), (20, 34.0), (60, 30.0)):
        small = rng.normal(0, 1, (H // size + 2, wide // size + 2)).astype(np.float32)
        out += amp * np.kron(small, np.ones((size, size), np.float32))[:H, :wide]
    return np.clip(70 + 25 * (seed % 5) + out, 0, 255)


def shot(seed: int, seconds: float, px: float = 0.0, start: int = 900, hold: int = 1) -> np.ndarray:
    """`seconds` of one place. `px`: how far the picture slides each frame
    (positive = the window moves right over it); `hold`: each picture shown
    this many frames in a row (3 = stepped, as stop motion is)."""
    p = place(seed)
    n = int(round(seconds * FPS))
    xs = [int(round(start + px * (k // hold) * hold)) for k in range(n)]
    return np.stack([p[:, x:x + W] for x in xs]).astype(np.uint8)


def sound(seconds: float, clicks=(), level: float = 0.003, click: float = 0.8, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = rng.normal(0, level, int(seconds * SR)).astype(np.float32)
    for c in clicks:
        k = int(c * SR)
        n = int(0.03 * SR)
        x[k:k + n] += (rng.normal(0, click, n) * np.hanning(2 * n)[n:]).astype(np.float32)[:len(x[k:k + n])]
    return np.clip(x, -1, 1)


def write(path: Path, shots: list[np.ndarray], audio: np.ndarray | None = None) -> str:
    frames = np.concatenate(shots)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if audio is not None:
        wav = path.with_suffix(".wav")
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1), w.setsampwidth(2), w.setframerate(SR)
            w.writeframes((audio * 32000).astype(np.int16).tobytes())
        cmd += ["-i", str(wav), "-c:a", "aac", "-b:a", "128k"]
    cmd += ["-c:v", "libx264", "-crf", "16", "-g", "15", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(cmd, input=frames.tobytes(), check=True)
    return str(path)


def film(path: Path, second_px: float = 4.0, click_at: float = 4.0) -> str:
    """Four shots, cuts at 2.0, 4.0 and 5.0 s: a pan, a second place panning
    (`second_px`: the same way by default), then two still places; one sharp
    sound at `click_at` (on the second cut by default)."""
    return write(path, [shot(1, 2.0, 4.0), shot(2, 2.0, second_px, start=1200), shot(3, 1.0), shot(4, 1.0)], sound(6.0, [click_at]))


def clip(folder: Path, cid: str, seed: int, px: float = 0.0, seconds: float = 3.0, clicks=(), start: int = 900) -> dict:
    """One of "her" clips, as the app's record of it."""
    p = write(folder / f"{cid}.mp4", [shot(seed, seconds, px, start=start)], sound(seconds, clicks, seed=seed))
    return {"id": cid, "name": f"{cid}.mp4", "path": p, "duration": seconds, "width": W, "height": H,
            "capture_time": f"2026-05-02T10:{seed % 60:02d}:00+0000", "gps": None,
            "shots": [{"index": 0, "start": 0.0, "end": seconds, "thumb": "shot000.jpg", "best_t": seconds / 2, "quality": 0.6,
                       "aesthetic": None, "utility": False, "labels": [], "faces": 0, "face_area": 0.0,
                       "embedding": [1.0 if j == seed % 8 else 0.0 for j in range(8)]}]}
