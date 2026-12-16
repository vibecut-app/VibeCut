"""The file reader remembers each window's verdict by its pixels (cycle 20).

style._dissolves and style._wipes judge windows of frames one at a time; a
window's verdict depends only on its own frames, so it is kept by their
content (style._SEEN). The editor pass reads dozens of copies of one edit
that differ in one shot, and every other window is the same pixels moved.
Here: an edit with a dissolve and a swipe, read fresh and read again after
one shot in the middle changed length (everything after it moved), gives
exactly what a reader with nothing remembered gives, and the second read
judges far fewer windows.

Run: python tests/test_reader_memo.py
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from cutgrammar import shots, style  # noqa: E402
from cutgrammar.media import Media  # noqa: E402
from taste import describe as D  # noqa: E402

fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


rng = np.random.default_rng(3)


def shot(n, seed):
    """A textured picture drifting sideways, so every frame moves a little."""
    base = np.random.default_rng(seed).integers(0, 255, (27, 96, 3))
    return np.stack([np.roll(base, k, axis=1)[:, :48] for k in range(n)]).astype(np.uint8)


def edit(middle):
    a, b, c, d = shot(60, 1), shot(middle, 2), shot(60, 3), shot(60, 4)
    dis = np.stack([((1 - p) * a[-1].astype(float) + p * b[0]) for p in np.linspace(0, 1, 14)]).astype(np.uint8)
    swipe = D._blend(c[-16:], d[:16], "swipe").astype(np.uint8)
    return np.concatenate([a, dis, b, c, swipe, d])


def read(frames):
    m = Media(path="", fps=30.0, duration=len(frames) / 30, width=48, height=27, creation_time=None,
              location=None, frames=frames, audio=np.zeros(0, np.float32))
    return style.transitions(m, shots.detect(m))


first, second = edit(45), edit(70)
style._SEEN.clear()
fresh1 = read(first)
style._SEEN.clear()
fresh2 = read(second)
style._SEEN.clear()
t0 = time.time()
kept1 = read(first)
n1 = len(style._SEEN)
t1 = time.time()
kept2 = read(second)
n2 = len(style._SEEN) - n1
t2 = time.time()
print(f"  read {t1 - t0:.3f} s judging {n1} windows; the changed copy {t2 - t1:.3f} s judging {n2} new ones; "
      f"joins {[(x['kind'], x['t']) for x in fresh2]}")
check(kept1 == fresh1, "the first read is the same with the memory on")
check(kept2 == fresh2, "the changed copy, read with the first one remembered, is the same as read fresh")
check(any(x["kind"] == "dissolve" for x in fresh2) and any(x.get("via") == "swipe" for x in fresh2),
      "  and it holds a dissolve and a swipe, both found")
check(n2 < n1 / 2, "the changed copy judges under half as many windows again")

print("FAILED: " + "; ".join(fails) if fails else "all passed")
sys.exit(1 if fails else 0)
