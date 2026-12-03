"""Is a shot that leads into a blend exactly as many frames as the timeline gives it?

A shot joined by a dissolve or a swipe is rendered with a few frames of
lead-in before its in point (export.plan_transitions' `head`). Its source is
read from `in point - head / 30`. Written to four decimals the usual way,
1.86666… became 1.8667, which is *after* the frame at that time: ffmpeg
started one frame late, and with the segment's length capped it came out one
frame short, so the whole export was one frame shorter than its timeline
(found 2026-11-30: an edit of 359 frames exported as 358).

Main fixed the same lost frame from the other end the same week: a segment's
time now starts at its first frame (`setpts=PTS-STARTPTS`), so it is its full
length wherever it began reading. With both in, a late seek no longer costs a
frame of length; it costs a frame of *picture*: the segment starts on the
next frame and every frame of it is one late. So the control looks at which
source frame the segment opens on.

The same shot rendered twice, differing only in how the seek time is written.

    python tests/test_export_frames.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-export-frames-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

from web.backend import export  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="vibecut-export-frames-fx-"))
failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def frames(path: Path) -> int:
    return int(subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                               "stream=nb_read_frames", "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout.strip())


def picture(path: Path, n: int) -> np.ndarray:
    """Frame `n` of a file, small and grey."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"select=eq(n\\,{n}),scale=64:36,format=gray",
                          "-frames:v", "1", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).astype(np.float32)


def opens_on(seg: Path, clip: Path, around: int) -> int:
    """Which frame of the source (near `around`) the segment's first frame is."""
    first = picture(seg, 0)
    return min(range(around - 3, around + 4), key=lambda k: float(np.abs(picture(clip, k) - first).mean()))


def main() -> int:
    print("the seek time is never past the moment asked for")
    worst = max(float(export._seek(k / 30 - h / 30)) - (k / 30 - h / 30) for k in range(8, 600) for h in range(0, 9))
    check("for every frame time and lead-in up to 8 frames, what is written is at or before it", worst <= 1e-9, f"latest by {worst:.2e}s")
    check("2.0 s less a 4-frame lead-in is written 1.8666, not 1.8667 (the frame is at 1.86666…)", export._seek(2.0 - 4 / 30) == "1.8666", export._seek(2.0 - 4 / 30))
    check("a time that is already whole stays itself, and a time before the file's start is its start",
          export._seek(5.015) == "5.0150" and export._seek(3.0) == "3.0000" and export._seek(-0.2) == "0.0000")

    print("a shot with a lead-in is as long as planned")
    clip = TMP / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=30:d=6", "-f", "lavfi", "-i", "sine=f=330:d=6",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-g", "15", "-c:a", "aac", "-shortest", str(clip)], check=True)
    it = {"kind": "shot", "clip_id": "c", "src_start": 2.0, "src_end": 4.0, "frames": 60, "seq_start": 0.0, "seq_end": 2.0}
    job = export.Job(id="frames", items=[it], clips={"c": {"path": str(clip)}}, size={"w": 320, "h": 180}, total=2.0, name="frames")
    tr = {"head": 4, "tail": 0, "fade_in": None, "fade_out": None}
    out = TMP / "seg.mov"
    export._shot(job, it, out, tr)
    check("60 frames and a 4-frame lead-in: 64 frames in the segment", frames(out) == 64, str(frames(out)))
    # 2.0 s is frame 60 of the clip; four frames of lead-in open the segment on frame 56
    check("and it opens on the frame the lead-in starts at (56)", opens_on(out, clip, 56) == 56, str(opens_on(out, clip, 56)))
    # control: the same render with the seek time written the old way, everything else alike
    real = export._seek
    export._seek = lambda t: f"{max(0.0, t):.4f}"
    try:
        old = TMP / "seg-old.mov"
        export._shot(job, it, old, tr)
    finally:
        export._seek = real
    check("control, the seek written to the nearest (1.8667): the segment opens one frame late (57), so the fixture can tell",
          opens_on(old, clip, 56) == 57, str(opens_on(old, clip, 56)))
    check("...and is still its full length, since a segment's time starts at its first frame", frames(old) == 64, str(frames(old)))
    plain = TMP / "seg-plain.mov"
    export._shot(job, it, plain, {**tr, "head": 0})
    check("control, no lead-in (the seek is 2.0000 either way): 60 frames", frames(plain) == 60, str(frames(plain)))

    print()
    print(f"{len(failures)} failed: {failures}" if failures else "all passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
