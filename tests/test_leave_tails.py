"""Room for an L cut (cycle 30; off by default).

vlog.leave_tails slides a shot's window earlier so 0.5 s of its clip is left
after it for its sound to run on under the next shot; the length is kept.
Here: a shot ending at its clip's last frame with seconds before it slides;
controls: one already with room, a shot starting at the clip's first frame
(nothing to give), talk, the last shot and the switch off stay put.

Run: python tests/test_leave_tails.py
"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vc-tails-")

from web.backend import select as sel, vlog  # noqa: E402

fails = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def pick(cid, a, b, lo=0.0, hi=6.0):
    s = SimpleNamespace(id=f"{cid}:0", clip_id=cid, activity=10.0, start=lo, end=hi)
    return sel.Pick(shot=s, role="filler", start=a, end=b, score=1.0, why="", job="step")


def main():
    clips = {k: {"duration": 6.0} for k in ("late", "roomy", "whole", "talk", "last")}
    ps = {"late": pick("late", 3.0, 6.0), "roomy": pick("roomy", 1.0, 4.0), "whole": pick("whole", 0.0, 6.0),
          "talk": pick("talk", 3.0, 6.0), "last": pick("last", 3.0, 6.0)}
    plan = sel.Plan(hook=[], sessions=[[ps[k] for k in ("late", "roomy", "whole", "talk", "last")]], titles=["a"])
    check(vlog.leave_tails(plan, clips, {"talk:0"}) == 0 and ps["late"].end == 6.0, "off by default: nothing moves")
    os.environ["VIBECUT_TAILS"] = "1"
    vlog.leave_tails(plan, clips, {"talk:0"})
    late = ps["late"]
    check(abs(late.end - 5.5) < 1e-6 and abs(late.duration - 3.0) < 1e-6, f"slid to leave 0.5 s, same length: {late.start}-{late.end}")
    check((ps["roomy"].start, ps["roomy"].end) == (1.0, 4.0), "control: already has room")
    check((ps["whole"].start, ps["whole"].end) == (0.0, 6.0), "control: the whole clip has nothing to give")
    check((ps["talk"].start, ps["talk"].end) == (3.0, 6.0), "control: talk keeps its words where they were")
    check((ps["last"].start, ps["last"].end) == (3.0, 6.0), "control: the last shot has no next shot")
    os.environ.pop("VIBECUT_TAILS")
    print(f"\n{len(fails)} failure(s)" if fails else "\nall passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
