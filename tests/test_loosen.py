"""A short of her own isn't a metronome (make.loosen, 2026-12-07).

The file critic read 100% of a short's shot lengths on the half-beat grid
against the pro shorts' 20%. The same plan, cut by the old grid
(remix.quantise, the control) and by make.loosen: both put the hook and
every scene change on a whole beat; only loosen lets the shots inside take
lengths by what they show (a still shot longer than a busy one).

    python tests/test_loosen.py
"""

from __future__ import annotations

import copy
import os
import sys
from datetime import datetime, timedelta

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

os.environ.setdefault("VIBECUT_CUTS", "0")
from web.backend import make, remix, select as sel, storyboard as sb  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def pick(i: int, dur: float, activity: float, role: str = "filler", filmed: float = 8.0) -> sel.Pick:
    s = sb.Shot(id=f"c{i}:0", clip_id=f"c{i}", clip_name=f"IMG_{i}.MOV", index=0, start=0.0, end=filmed,
                thumb="", quality=0.8, aesthetic=0.2, utility=False, when=datetime(2026, 9, 22, 9) + timedelta(minutes=i),
                gps=None, labels={"street": 0.9}, faces=0, face_area=0.0, activity=activity,
                vec=np.eye(8)[i % 8].astype(np.float32), order=i)
    return sel.Pick(s, role, 1.0, 1.0 + dur, 0.6, "")


def on(t: float, unit: float, tol: float = 0.01) -> bool:
    return abs(t / unit - round(t / unit)) * unit <= tol


def main() -> int:
    period = 60 / 105
    acts = [5.0, 50.0, 25.0, 60.0, 8.0, 30.0, 45.0, 10.0]
    # the hook was filmed shorter than two beats: the scene changes count from its end (the drop)
    plan = sel.Plan(hook=[pick(0, 1.0, 20.0, "hook", filmed=1.0)],
                    sessions=[[pick(i, 1.0, acts[i - 1]) for i in range(1, 5)],
                              [pick(i, 1.0, acts[i - 1]) for i in range(5, 9)],
                              [pick(9, 1.0, 20.0, filmed=0.9), pick(10, 1.0, 20.0, filmed=0.9)]],
                    titles=["Morning", "Noon", "Short clips"])
    clips = {p.shot.clip_id: {"duration": p.shot.end, "signals": {"subject": [0.3] * 9, "motion": [10.0] * 9}}
             for p in plan.picks}
    grid, loose = copy.deepcopy(plan), copy.deepcopy(plan)
    remix.quantise(grid, clips, period)
    make.loosen(loose, clips, period)

    for name, pl in (("grid (control)", grid), ("loosen", loose)):
        print(name)
        t, changes = 0.0, []                      # from the drop at the hook's end
        for sess in pl.sessions:
            t += sum(p.duration for p in sess)
            changes.append(t)
        print("   ", [round(p.duration, 3) for p in pl.picks])
        if name == "loosen":
            check("loosen: the hook as long as it was filmed, under two beats", abs(pl.hook[0].duration - 1.0) < 1e-3,
                  f"{pl.hook[0].duration:.3f}")
        check(f"{name}: every scene change a whole number of beats after the drop", all(on(x, period) for x in changes),
              str([round(x / period, 3) for x in changes]))
        inner = [p.duration for sess in pl.sessions for p in sess]
        share = float(np.mean([on(x, period / 2, 0.04) for x in inner]))
        if name == "loosen":
            check("loosen: under half the shots sit on the half-beat grid (the grid: all)", share < 0.5, f"{share:.2f}")
            a, b = loose.sessions[0][0].duration, loose.sessions[0][1].duration
            check("loosen: a still shot holds longer than a busy one beside it", a > b, f"{a:.2f} vs {b:.2f}")
            check("loosen: never past what was filmed",
                  all(p.duration <= p.shot.end - p.shot.start + 1e-3 for p in pl.picks))
            check("loosen: never under its floor", min(inner) >= make.LOOSE_MIN_S - 1e-3, f"{min(inner):.3f}")
        else:
            check("grid: every shot on the half-beat grid", share == 1.0, f"{share:.2f}")
    print(f"\n{len(failures)} failure(s)")
    return 1 if failures else 0


def test_loosen() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
