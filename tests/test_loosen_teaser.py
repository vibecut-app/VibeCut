"""A vlog's teaser isn't a metronome (vlog.loosen_teaser, cycle 23).

On London (cycle 22) the teaser's four to six glimpses were each a whole
number of beats, all exactly 1.17 s, so most of the vlog's lengths sat on
the half-beat grid (31-41% against the pros' 18%). Only the teaser as a
whole must be whole beats (the drop lands at its end). The same teaser cut
with the switch off (the default and the control: every glimpse whole
beats) and on (VIBECUT_TEASE_LOOSE=1). Off by default since the critic
read the quickening as swinging lengths (cycle 23).

    python tests/test_loosen_teaser.py
"""

from __future__ import annotations

import copy
import os
import sys
from datetime import datetime, timedelta

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from web.backend import select as sel, storyboard as sb, vlog  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def glimpse(i: int, activity: float, room: tuple[float, float] = (2.0, 6.0)) -> sel.Pick:
    s = sb.Shot(id=f"c{i}:0", clip_id=f"c{i}", clip_name=f"IMG_{i}.MOV", index=0, start=0.0, end=8.0,
                thumb="", quality=0.8, aesthetic=0.2, utility=False, when=datetime(2026, 9, 22, 9) + timedelta(hours=i),
                gps=None, labels={"street": 0.9}, faces=0, face_area=0.0, activity=activity,
                vec=np.eye(8)[i % 8].astype(np.float32), order=i)
    mid = (room[0] + room[1]) / 2
    return sel.Pick(s, "teaser", mid - 0.5, mid + 0.5, 0.6, "", room=room)


def on(t: float, unit: float, tol: float = 0.04) -> bool:
    k = round(t / unit)
    return k >= 1 and abs(t - k * unit) <= tol


def main() -> int:
    period = 60 / 102.7
    acts = [5.0, 50.0, 25.0, 60.0, 10.0]
    base = sel.Plan(hook=[], sessions=[], titles=[], teaser=[glimpse(i, a) for i, a in enumerate(acts)])
    runs = {}
    for name, env in (("whole beats (control)", "0"), ("loosened", "1")):
        os.environ["VIBECUT_TEASE_LOOSE"] = env
        pl = copy.deepcopy(base)
        vlog.phrase(pl, {}, period)
        runs[name] = pl.teaser
        d = [round(p.duration, 3) for p in pl.teaser]
        total = sum(p.duration for p in pl.teaser)
        print(name, d)
        check(f"{name}: the teaser is a whole number of beats (the drop lands)",
              abs(total / period - round(total / period)) * period < 0.005, f"{total / period:.3f} beats")
        check(f"{name}: every glimpse inside its own seconds",
              all(p.room[0] - 1e-3 <= p.start and p.end <= p.room[1] + 1e-3 for p in pl.teaser))
    os.environ.pop("VIBECUT_TEASE_LOOSE", None)
    pl = copy.deepcopy(base)
    vlog.phrase(pl, {}, period)
    check("off by default: whole-beat glimpses", all(abs(p.duration - 2 * period) < 0.01 for p in pl.teaser))
    grid = np.mean([on(p.duration, period / 2) for p in runs["whole beats (control)"]])
    loose = np.mean([on(p.duration, period / 2) for p in runs["loosened"]])
    check("control: every glimpse on the half-beat grid", grid == 1.0, f"{grid:.2f}")
    check("loosened: under half the glimpses on the grid", loose < 0.5, f"{loose:.2f}")
    g = runs["loosened"]
    check("loosened: each glimpse quicker than the one before (into the drop, no swinging)",
          all(a.duration > b.duration for a, b in zip(g, g[1:])), str([round(p.duration, 2) for p in g]))
    check("loosened: no glimpse under the floor", min(p.duration for p in g) >= vlog.TEASE_MIN_S - 1e-3)

    # glimpses with no seconds to spare: falls back to whole beats, unchanged
    tight = sel.Plan(hook=[], sessions=[], titles=[],
                     teaser=[glimpse(i, a, room=(2.0, 3.17)) for i, a in enumerate(acts)])
    pl = copy.deepcopy(tight)
    os.environ["VIBECUT_TEASE_LOOSE"] = "1"
    vlog.phrase(pl, {}, period)
    os.environ.pop("VIBECUT_TEASE_LOOSE", None)
    total = sum(p.duration for p in pl.teaser)
    check("tight rooms: still whole beats in all", abs(total / period - round(total / period)) * period < 0.005,
          f"{total / period:.3f}")

    print("all passed" if not failures else f"{len(failures)} failed: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
