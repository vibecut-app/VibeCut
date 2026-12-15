"""A made-up shoot to try the app with, for someone who has no clips to hand.

Offered on Home in the hosted beta ("Try it with sample clips"), never
forced, and plainly called made-up. Every frame is drawn by ffmpeg's own
generators (fields of colour that drift and turn, with plain shapes over
them: a sun, a window, a path, market stalls, a skyline) and every
sound is a tone: nothing here was filmed, so there is nobody's footage or
face to have the right to. The clips carry recording times spread over one
day, so the app finds a morning, a midday and an evening in them the way
it does in a real day.

They are made once (a few seconds of ffmpeg) into a shared folder and
copied into the asking person's own uploads, so from then on they are that
person's clips like any others: imported, edited, deleted with the project.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from pathlib import Path

VERSION = 5
W, H, FPS = 720, 1280, 30


def _boxes(rows: list[tuple[int, int, int, int, str]]) -> str:
    """Filled rectangles over the picture: (x, y, w, h, colour)."""
    return "".join(f",drawbox=x={x}:y={y}:w={w}:h={h}:c={c}:t=fill" for x, y, w, h, c in rows)


def _skyline(colour: str, lit: str, heights: list[int], top: int = 1280) -> str:
    """A row of buildings along the bottom, a few windows lit."""
    out, x, w = [], 0, 720 // len(heights)
    for k, hgt in enumerate(heights):
        out.append((x, top - hgt, w - 8, hgt, colour))
        for j in range(2 + k % 3):
            out.append((x + 18 + (j % 2) * (w // 2 - 10), top - hgt + 40 + 70 * j, 26, 34, lit))
        x += w
    return _boxes(out)


_G = "gradients=s={s}:r={r}:"
# (name, seconds, hour of the day it "was filmed", picture, tone Hz). A field of colour alone reads
# as a blurred shot and the rough cut leaves it out (as it should), so each has hard-edged shapes
# over it: a sun over a horizon, a window, a path, market stalls, three doors, a skyline, a night street.
CLIPS = [
    ("sample-01-dawn.mp4", 7, 7,
     _G + "c0=0x26355e:c1=0xf2a65a:c2=0xf7d9a8:c3=0x3b4f8a:x0=0:y0=0:x1={w}:y1={h}:speed=0.012"
     + _boxes([(0, 900, 720, 380, "0x1d2a44@0.95"), (290, 700, 140, 140, "0xfff1c1@0.95"), (0, 892, 720, 8, "0xffd9a0@0.9")]), 220),
    ("sample-02-morning.mp4", 8, 9,
     _G + "c0=0xf6e7c1:c1=0x9ed0e6:c2=0xfdf6e3:c3=0x6fb1d6:speed=0.02:type=radial"
     + ",drawgrid=x=90:y=200:w=270:h=300:t=14:c=0x5b4636@0.95"
     + _boxes([(0, 0, 90, 1280, "0x5b4636@0.95"), (630, 0, 90, 1280, "0x5b4636@0.95"), (0, 1100, 720, 180, "0x8a6f57@0.95")]), 262),
    ("sample-03-walk.mp4", 6, 11,
     _G + "c0=0x74c69d:c1=0x1b4332:c2=0xd8f3dc:c3=0x40916c:speed=0.06:type=linear:x0=0:y0=0:x1=0:y1={h}"
     + _boxes([(300, 500, 120, 780, "0xe9e2d0@0.95"), (60, 300, 60, 420, "0x3a2a1c@0.95"), (20, 180, 140, 160, "0x2d6a4f@0.95"),
               (590, 380, 60, 420, "0x3a2a1c@0.95"), (550, 250, 140, 170, "0x2d6a4f@0.95"), (340, 640, 40, 40, "0xc9b79c@0.95"),
               (340, 860, 40, 40, "0xc9b79c@0.95"), (340, 1080, 40, 40, "0xc9b79c@0.95")]), 330),
    ("sample-04-noon.mp4", 7, 13,
     _G + "c0=0x2e8b6d:c1=0xd7e8a0:c2=0x1f5f4a:c3=0xf4f1c9:speed=0.03:type=circular"
     + _boxes([(40 + 170 * (k % 4), 420 + 260 * (k // 4), 130, 90, c) for k, c in enumerate(
         ["0xe63946@0.95", "0xf1faee@0.95", "0xffb703@0.95", "0x457b9d@0.95", "0xf1faee@0.95", "0xe63946@0.95",
          "0x457b9d@0.95", "0xffb703@0.95"])]
         + [(40 + 170 * (k % 4), 510 + 260 * (k // 4), 130, 110, "0x3d2b1f@0.9") for k in range(8)]), 294),
    ("sample-05-afternoon.mp4", 8, 16,
     _G + "c0=0xe9724c:c1=0xffc857:c2=0xc5283d:c3=0xf7e1b5:speed=0.018:type=spiral"
     + _boxes([(70, 520, 160, 420, "0x7a2e2e@0.95"), (280, 440, 160, 500, "0xfff4dc@0.95"), (490, 560, 160, 380, "0x2d4a6b@0.95"),
               (0, 940, 720, 340, "0x4a1d1f@0.95"), (330, 640, 60, 60, "0xc5283d@0.95"), (120, 700, 60, 60, "0xffc857@0.95"),
               (540, 720, 60, 60, "0xffc857@0.95")]), 349),
    ("sample-06-dusk.mp4", 7, 19,
     _G + "c0=0x3a1c71:c1=0xd76d77:c2=0xffaf7b:c3=0x1b1340:x0=0:y0={h}:x1={w}:y1=0:speed=0.01"
     + _skyline("0x140f2d@0.97", "0xffd166@0.95", [420, 640, 360, 760, 520, 300]), 196),
    ("sample-07-night.mp4", 6, 21,
     _G + "c0=0x16264f:c1=0x3a506b:c2=0x243a73:c3=0x5bc0be:speed=0.015:type=radial"
     + _skyline("0x0b132b@0.97", "0xf8f4a6@0.95", [300, 520, 420, 360, 600, 460, 340, 500])
     + _boxes([(0, 1180, 720, 100, "0x1c2541@0.97"), (60, 1222, 120, 14, "0xf2f2f2@0.9"), (300, 1222, 120, 14, "0xf2f2f2@0.9"),
               (540, 1222, 120, 14, "0xf2f2f2@0.9"), (120, 140, 10, 10, "0xffffff@0.95"), (420, 90, 8, 8, "0xffffff@0.95"),
               (600, 220, 10, 10, "0xffffff@0.95"), (280, 260, 6, 6, "0xffffff@0.95")]), 147),
]


class SampleError(Exception):
    pass


def shared_dir() -> Path:
    root = Path(os.environ.get("VIBECUT_SHARED_CACHE") or os.environ.get("VIBECUT_CACHE", str(Path.home() / ".cache" / "vibecut")))
    return root / "sample" / f"v{VERSION}"


def _make(dest: Path, seconds: int, hour: int, source: str, hz: int) -> None:
    src = source.format(s=f"{W}x{H}", r=FPS, w=W, h=H)
    # a slow drift across the frame so the picture moves as a held shot does, and a tone
    # that swells and fades so the sound has a shape to read
    video = f"{src},format=yuv420p,vignette=PI/5"
    audio = f"sine=f={hz}:sample_rate=48000,tremolo=f=0.4:d=0.6,volume=0.25"
    tmp = dest.with_suffix(".part.mp4")
    cmd = ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-nostdin",
           "-f", "lavfi", "-i", video, "-f", "lavfi", "-i", audio, "-t", str(seconds),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-g", str(FPS),
           "-c:a", "aac", "-b:a", "128k", "-ac", "2",
           # the time as a phone writes it, with its zone, so the day reads dawn to night
           # wherever the server's own clock is set
           "-metadata", f"com.apple.quicktime.creationdate=2026-06-14T{hour:02d}:12:00-0400",
           "-movflags", "+faststart+use_metadata_tags", str(tmp)]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=180)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as e:
        tmp.unlink(missing_ok=True)
        why = (getattr(e, "stderr", b"") or b"").decode(errors="replace").strip().splitlines()
        raise SampleError("The sample clips couldn't be made" + (f": {why[-1][:160]}" if why else ".")) from e
    os.replace(tmp, dest)


def ensure() -> list[Path]:
    """The sample clips, made if they aren't there yet. -> their paths, in the day's order."""
    d = shared_dir()
    d.mkdir(parents=True, exist_ok=True)
    out = []
    for name, seconds, hour, source, hz in CLIPS:
        p = d / name
        if not p.exists() or p.stat().st_size == 0:
            _make(p, seconds, hour, source, hz)
        out.append(p)
    return out


def copy_into(uploads: Path) -> list[str]:
    """The sample clips as this person's own uploads (copies: theirs to delete). -> paths."""
    dest = uploads / "sample" / uuid.uuid4().hex[:8]
    dest.mkdir(parents=True, exist_ok=True)
    paths = []
    for src in ensure():
        to = dest / src.name
        shutil.copyfile(src, to)
        shutil.copystat(src, to)
        paths.append(str(to))
    return paths
