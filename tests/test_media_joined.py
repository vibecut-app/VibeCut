"""A file joined from unlike shots must still be read frame for frame.

VibeCut's own export renders each shot to its own file and joins them by
stream copy, so a shot keeps its clip's colour description: an edit of
clips from two cameras changes description at a cut. A reel stitched in an
app can change size the same way. At such a change ffmpeg rebuilds its
filter chain, and load()'s frame-rate grid, which starts at the file's
zero, started over: the first frame after the change was held all the way
back to the start. A 360-frame export read as 479 frames (the check in
tests/test_restyle.py that found this), with every cut after the change
4 s late.

Two fixtures, each with a hard cut every 2 s: one whose middle shot is
tagged with another colour matrix, joined the way export.py joins; one
whose second half is twice the size. Each is read twice: left to ffmpeg
(the control, which must show the fault or the fixture proves nothing) and
by load(), which must give the file's own frame count with every cut on
its frame and every frame its own picture.

    python tests/test_media_joined.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cutgrammar import media, shots  # noqa: E402

FPS = 30
SHOT_S = 2
X264 = ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"]
# what each colour is once decoded, near enough to tell the shots apart
RGB = {"crimson": (220, 20, 60), "navy": (0, 0, 128), "gold": (255, 215, 0)}


def _ff(args: list[str]) -> None:
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", *args], capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode()[:400])


def _colour(c: str, size: str = "320x180") -> list[str]:
    return ["-f", "lavfi", "-i", f"color=c={c}:size={size}:rate={FPS}:d={SHOT_S}"]


def build_tags(d: str) -> str:
    """crimson | navy | gold, the navy shot tagged BT.601 and the others
    untagged, joined by stream copy as export._run joins its shots."""
    parts = []
    for i, (c, tag) in enumerate([("crimson", []), ("navy", ["-colorspace", "smpte170m", "-color_range", "tv"]),
                                  ("gold", [])]):
        p = os.path.join(d, f"s{i}.mov")
        _ff([*_colour(c), *X264, *tag, p])
        parts.append(p)
    listing = os.path.join(d, "list.ffconcat")
    with open(listing, "w") as f:
        f.write("ffconcat version 1.0\n" + "".join(f"file '{os.path.basename(p)}'\n" for p in parts))
    out = os.path.join(d, "tags.mp4")
    _ff(["-f", "concat", "-safe", "0", "-i", listing, "-c", "copy", out])
    return out


def build_sizes(d: str) -> str:
    """crimson at 320x180, then gold at 640x360, in one transport stream."""
    a, b = os.path.join(d, "a.ts"), os.path.join(d, "b.ts")
    _ff([*_colour("crimson"), *X264, "-f", "mpegts", a])
    _ff([*_colour("gold", "640x360"), *X264, "-output_ts_offset", str(SHOT_S), "-f", "mpegts", b])
    out = os.path.join(d, "sizes.ts")
    with open(out, "wb") as f:
        for p in (a, b):
            with open(p, "rb") as g:
                f.write(g.read())
    return out


def in_file(path: str) -> int:
    """The frames the file itself holds."""
    out = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                          "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout
    return int(out.strip().split(",")[0].split()[0])


def left_alone(path: str) -> int:
    """The same decode load() does, with ffmpeg free to rebuild the chain."""
    raw = subprocess.run(["ffmpeg", "-v", "quiet", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-vf", f"fps={FPS}/1:start_time=0,scale={media.FRAME_W}:{media.FRAME_H}",
                          "-fps_mode", "passthrough", "-"], capture_output=True).stdout
    return len(raw) // (media.FRAME_W * media.FRAME_H * 3)


def main() -> int:
    failures = []

    def check(name: str, cond: bool, got: str) -> None:
        print(f"  {'PASS' if cond else 'FAIL'}  {name}: {got}")
        if not cond:
            failures.append(name)

    def read(path: str, colours: list[str], what: str) -> None:
        want = in_file(path)
        check(f"{what}: the fixture holds what was built", want == len(colours) * SHOT_S * FPS, f"{want} frames")
        alone = left_alone(path)
        # The control. An ffmpeg that doesn't rebuild on this change reads it
        # right either way, and then the checks below separate nothing.
        check(f"{what}: left alone, ffmpeg reads more frames than the file has", alone > want + 1,
              f"{alone} vs {want}")
        m = media.load(path)
        check(f"{what}: load() reads the file's own frames", abs(m.n_frames - want) <= 1,
              f"{m.n_frames} vs {want}")
        cuts = [s.start_t for s in shots.detect(m)[1:]]
        built = [float(SHOT_S * k) for k in range(1, len(colours))]
        check(f"{what}: every cut is on the frame it was made at",
              len(cuts) == len(built) and all(abs(a - b) <= 1 / FPS + 1e-6 for a, b in zip(cuts, built)),
              ", ".join(f"{t:.3f}" for t in cuts))
        # each shot's first and last frame is that shot, not a held copy of another
        off = []
        for k, c in enumerate(colours):
            for i in (k * SHOT_S * FPS, (k + 1) * SHOT_S * FPS - 1):
                if i >= m.n_frames:
                    off.append(f"frame {i} missing")
                    continue
                got = m.frames[i].reshape(-1, 3).mean(0)
                if float(np.abs(got - np.array(RGB[c])).max()) > 25:
                    off.append(f"frame {i} is {tuple(int(x) for x in got)}, not {c}")
        check(f"{what}: every frame is its own shot's picture", not off, "; ".join(off) or "first and last of each")

    with tempfile.TemporaryDirectory() as d:
        print("a shot with another colour description, joined by stream copy...")
        read(build_tags(d), ["crimson", "navy", "gold"], "colour tags")
        print("a second half at twice the size...")
        read(build_sizes(d), ["crimson", "gold"], "size")

    print()
    if failures:
        print(f"{len(failures)} failed: {', '.join(failures)}")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
