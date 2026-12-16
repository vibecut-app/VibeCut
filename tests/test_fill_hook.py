"""A thin shoot's opening holds longer (cycle 32; off by default).

When every body shot already runs as long as it was filmed and the vlog is
still short of its length, vlog.fill may hold the hook longer too, up to
FILL_MAX_S and never past its clip. On the four-clip benchmark that lost on
both judges, so it is off (VIBECUT_FILL_HOOK=1). Here: switch on, the hook
grows; controls: switch off, a talking hook, a body with room to spare.

Run: python tests/test_fill_hook.py
"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vc-fillhook-")

from web.backend import select as sel, vlog  # noqa: E402

fails = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def window(clips, s, want):
    a = s.start
    b = min(s.end, a + want)
    return a, b, b - a < want - 0.01


def pick(cid, b, hi, role="filler"):
    s = SimpleNamespace(id=f"{cid}:0", clip_id=cid, activity=10.0, start=0.0, end=hi, labels={}, sound={})
    return sel.Pick(shot=s, role=role, start=0.0, end=b, score=1.0, why="", job="step")


def plan(body_hi=2.0):
    p = sel.Plan(hook=[pick("hook", 3.0, 5.4, "hook")], sessions=[[pick("a", 2.0, body_hi), pick("b", 2.0, body_hi)]],
                 titles=[], notes=[])
    return p


def main():
    sel.window = window
    vlog._talks = lambda p, talking: p.shot.clip_id in (talking or set())
    clips = {}
    vlog.FILL_HOOK = True
    p = plan()
    vlog.fill(p, clips, 14.0)
    check(abs(p.hook[0].duration - 5.0) < 0.01, f"switch on: the hook holds up to FILL_MAX_S ({p.hook[0].duration:.2f})")
    p = plan()
    vlog.fill(p, clips, 14.0, talking={"hook"})
    check(abs(p.hook[0].duration - 3.0) < 0.01, "talk keeps its own length")
    p = plan(body_hi=6.0)
    vlog.fill(p, clips, 10.0)
    check(abs(p.hook[0].duration - 3.0) < 0.01, f"body with room fills first, the hook stays ({p.hook[0].duration:.2f})")
    vlog.FILL_HOOK = False
    p = plan()
    vlog.fill(p, clips, 14.0)
    check(abs(p.hook[0].duration - 3.0) < 0.01, "switch off: the hook stays")
    print("\n" + ("all passed" if not fails else f"{len(fails)} failed"))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
