"""A vlog's holds follow movement read at frame rate (cycle 25).

The index reads a clip once a second; on London it ranked the shots almost
unlike the frame-rate reading (rank correlation 0.34), and its long steady
clips read as half-way to a walk, so they were cut to 1.3-2 s and every
length sat at 1.5-3 s. vlog.read_motion puts each shot's frame-rate
movement on the index's scale by rank within the shoot.
Here: four clips whose index reading says "a" is the stillest and "d" the
busiest, while their frame-rate motion says the opposite. After read_motion
"d" is the still one (stillness and the scene's rest follow it) and "a" the
busy one; the scale keeps the index's values (same sorted set). Controls:
VIBECUT_FINE_HOLD=0, one clip unread, and forget_motion leave the index's
reading; a clip with cuts of its own (a montage) keeps its index reading.

Run: python tests/test_fine_hold.py
"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vc-finehold-")
os.environ.pop("VIBECUT_FINE", None)

import numpy as np  # noqa: E402

from web.backend import inner, vlog  # noqa: E402

fails = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


INDEX = {"a": 5.0, "b": 12.0, "c": 30.0, "d": 50.0}      # index: a still ... d a walk
FINE = {"a": 6.0, "b": 3.0, "c": 1.5, "d": 0.3}          # frame rate: the other way round
FPS = 30.0


def clips_of(keys):
    return {k: {"id": k, "shots": [{"index": 0, "start": 0.0, "end": 4.0, "activity": INDEX[k]}]} for k in keys}


def hold(keys, montage=()):
    inner._HELD.clear()
    rng = np.random.default_rng(1)
    for k in keys:
        mo = np.abs(rng.normal(FINE[k], 0.05 * FINE[k], int(4 * FPS)))
        inner._HELD[k] = {"fps": FPS, "cuts": [1.0, 2.0] if k in montage else [], "motion": mo.tolist()}


def shot(k):
    return SimpleNamespace(id=f"{k}:0", activity=INDEX[k])


def pick(k):
    return SimpleNamespace(shot=SimpleNamespace(id=f"{k}:0", activity=INDEX[k], clip_id=k, start=0.0, end=4.0))


def main():
    keys = list(INDEX)
    clips = clips_of(keys)

    # control: before any reading, the index's
    vlog.forget_motion()
    check(vlog.activity(shot("a")) == 5.0 and vlog.stillness(shot("a")) == vlog.STILL_HOLD,
          "control: unread, the index's reading (a is still)")

    hold(keys)
    n = vlog.read_motion(clips)
    check(n == 4, f"all four shots read ({n})")
    acts = {k: vlog.activity(shot(k)) for k in keys}
    check(acts["d"] < acts["c"] < acts["b"] < acts["a"], f"ranked by frame-rate motion: {acts}")
    check(sorted(acts.values()) == sorted(INDEX.values()), "on the index's scale (same values, new order)")
    check(vlog.stillness(shot("d")) > vlog.stillness(shot("a")), "the steady clip now holds longer than the walk")
    sess = [pick(k) for k in keys]
    check(vlog.rest_of(sess, set()).shot.id == "d:0", "the scene's rest is the clip steady at frame rate")

    vlog.forget_motion()
    check(vlog.activity(shot("d")) == 50.0, "forget_motion: back to the index")

    os.environ["VIBECUT_FINE_HOLD"] = "0"
    check(vlog.read_motion(clips) == 0 and vlog.activity(shot("d")) == 50.0, "VIBECUT_FINE_HOLD=0: the index")
    os.environ.pop("VIBECUT_FINE_HOLD")

    hold(keys[:3])
    check(vlog.read_motion(clips) == 0 and vlog.activity(shot("d")) == 50.0,
          "one clip unread: the whole shoot on the index")

    hold(keys, montage=("d",))
    vlog.read_motion(clips)
    check(vlog.activity(shot("d")) == 50.0, "a montage clip keeps its index reading")
    a3 = {k: vlog.activity(shot(k)) for k in "abc"}
    check(a3["c"] < a3["b"] < a3["a"], f"the others still ranked at frame rate: {a3}")

    vlog.forget_motion()
    inner._HELD.clear()
    print(f"\n{len(fails)} failure(s)" if fails else "\nall passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
