"""Does a file that changes its colour tags part-way through read back at its true length?

media.load() resamples onto an even grid that starts at the file's zero
(`fps=…:start_time=0`). When a stream changes how it describes its picture
at some frame -- one clip tagged, the next not, joined without re-encoding --
ffmpeg starts its filters over there, and the grid filled in again from
zero: every frame before the change was counted twice. An export of 360
frames read back as 479, and every measurement after the change was late.

Two files that differ in one respect: the same three clips joined, with the
middle one's tags the same as its neighbours' (control) or different.

    python tests/test_media_tags.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cutgrammar import media  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="vibecut-media-tags-"))
failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def clip(name: str, src: str, tags: str = "") -> Path:
    out = TMP / name
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"{src}=s=320x180:r=30:d=4", "-vf", f"format=yuv420p{tags}",
                    "-c:v", "libx264", "-g", "15", str(out)], check=True)
    return out


def joined(name: str, parts: list[Path]) -> Path:
    lst = TMP / f"{name}.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    out = TMP / f"{name}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out)], check=True)
    return out


def packets(path: Path) -> int:
    return int(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries",
                               "stream=nb_read_packets", "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout.strip())


def naive(path: Path) -> int:
    """The same decode without the fix, to show the two files really differ."""
    raw = subprocess.run(["ffmpeg", "-v", "quiet", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-vf",
                          f"fps=30:start_time=0,scale={media.FRAME_W}:{media.FRAME_H}", "-fps_mode", "passthrough", "-"],
                         capture_output=True).stdout
    return len(raw) // (media.FRAME_W * media.FRAME_H * 3)


def main() -> int:
    a = clip("a.mp4", "testsrc2")
    same = clip("same.mp4", "testsrc")        # says nothing about its colour, like its neighbours
    other = clip("other.mp4", "testsrc", ",setparams=colorspace=bt470bg:range=tv")   # the same picture, tagged
    plain, mixed = joined("plain", [a, same, a]), joined("mixed", [a, other, a])
    check("both files hold 360 frames", packets(plain) == 360 and packets(mixed) == 360, f"{packets(plain)}, {packets(mixed)}")
    check("read without care, only the one whose tags change part-way comes back longer (the control stays 360)",
          naive(plain) == 360 and naive(mixed) > 360, f"{naive(plain)}, {naive(mixed)}")
    got_plain, got_mixed = media.load(str(plain)), media.load(str(mixed))
    check("media.load reads both at their true length", len(got_plain.frames) == 360 and len(got_mixed.frames) == 360,
          f"{len(got_plain.frames)}, {len(got_mixed.frames)}")
    # the picture after the change is the picture that is there, not a repeat of the start
    k = 300
    check("and frame 300 of the mixed file is the same picture as frame 300 of the control (the third clip, not the first again)",
          abs(int(got_mixed.frames[k].astype(int).mean()) - int(got_plain.frames[k].astype(int).mean())) <= 2
          and abs(got_mixed.frames[k].astype(int) - got_plain.frames[k].astype(int)).mean() < 6,
          f"mean difference {abs(got_mixed.frames[k].astype(int) - got_plain.frames[k].astype(int)).mean():.1f}")
    print()
    print(f"{len(failures)} failed: {failures}" if failures else "all passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
