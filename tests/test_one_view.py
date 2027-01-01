"""Each view once in a video, and an ending that lands (2026-12-10).

Make on her 42-clip day showed her friend on the library steps in three
parts and the evening lecture hall twice in a row, and ended on a 0.43 s
flash of its last shot (a one-beat ending the taste model picked). Each
fixture differs from its control in one respect:

- same_view: the same spot 40 minutes apart at 0.75 is the same view; the
  same spot at 0.65 (control), another spot at 0.80 (control) and one clip
  twice (the clip cap's business) are not; 0.90 anywhere is; the same
  numbers read from colours alone (no Vision) are not, only a retake is;
- one_view_each: of a twin pair in two stops the weaker goes; a chapter's
  setup or payoff stays over a stronger step; the hook always stays; a
  plan with no twins is left exactly as it was (control);
- the ending: on a fast song (0.43 s a beat) a vlog is never offered an
  ending under make.END_MIN_S, and the hold reaches it when the clip was
  filmed long enough; a 1.5 s beat still offers one beat, and with no
  floor asked two fast beats stand (controls).

    python tests/test_one_view.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from datetime import datetime, timedelta

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-oneview-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}{': ' + detail if detail else ''}")
    if not ok:
        failures.append(name)


T0 = datetime(2026, 9, 22, 12, 0)
STEPS = (40.8079, -73.9623)
ELSEWHERE = (40.8048, -73.9600)       # ~400 m away


def vec(cos: float, base: int = 0) -> np.ndarray:
    """A unit vector at cosine `cos` to axis `base` (axis 0 by default)."""
    v = np.zeros(8)
    v[base] = cos
    v[7] = float(np.sqrt(max(0.0, 1 - cos * cos)))
    return v


def shot(i: int, v: np.ndarray, minutes: float = 0.0, gps=STEPS, clip: str | None = None, score: float = 0.5):
    from web.backend import storyboard as sb
    cid = clip or f"c{i}"
    s = sb.Shot(id=f"{cid}:{i}", clip_id=cid, clip_name=f"IMG_{i}.MOV", index=i, start=0.0, end=8.0, thumb="",
                quality=score, aesthetic=None, utility=False, when=T0 + timedelta(minutes=minutes), gps=gps,
                labels={}, faces=0, face_area=0.0, activity=10.0, vec=v / np.linalg.norm(v))
    return s


def pick(s, role="hero", job=None, score=0.5, si=0):
    from web.backend import select as sel
    return sel.Pick(s, role, 1.0, 4.0, score, "", si, job=job)


def ids(plan) -> list[str]:
    return [p.shot.id for p in plan.hook] + [p.shot.id for s in plan.sessions for p in s]


def main() -> int:
    from web.backend import lookalike, make, select as sel, tastepick

    print("same_view")
    a = shot(1, vec(1.0))
    check("same spot, 40 min apart, 0.75: the same view", sel.same_view(a, shot(2, vec(0.75), 40)))
    check("same spot, 40 min apart, 0.65: two views (control)", not sel.same_view(a, shot(3, vec(0.65), 40)))
    check("another spot, 40 min apart, 0.80: two views (control)",
          not sel.same_view(a, shot(4, vec(0.80), 40, gps=ELSEWHERE)))
    check("another spot, hours apart, 0.90: the same picture", sel.same_view(a, shot(5, vec(0.90), 300, gps=ELSEWHERE)))
    check("one clip twice is not this rule's", not sel.same_view(a, shot(6, vec(1.0), 0, clip="c1")))

    # the same four cosines read from colours (no Vision: a hosted copy, or not a Mac): a retake
    # needs the layout of the frame to agree as well (lookalike.py, 2027-01-01)
    wide = lambda c: np.concatenate([vec(c), np.zeros(lookalike.HIST_DIM - 8)])  # noqa: E731
    frame = np.random.default_rng(1).normal(0, 20, (18, 32)).astype(np.float32)
    other = np.random.default_rng(2).normal(0, 20, (18, 32)).astype(np.float32)

    def laid(s, layout=frame):
        s.layout = layout
        return s
    h = laid(shot(1, wide(1.0)))
    check("colours only, hours apart, 0.90 or 0.97: two views",
          not sel.same_view(h, laid(shot(5, wide(0.90), 300))) and not sel.same_view(h, laid(shot(5, wide(0.97), 300))))
    check("colours only, same spot 40 min apart, 0.75: two views", not sel.same_view(h, laid(shot(2, wide(0.75), 40))))
    check("two minutes apart, 0.97 and the same layout: a retake (control)", sel.same_view(h, laid(shot(7, wide(0.97), 2))))
    check("two minutes apart, 0.97 but laid out another way: two views", not sel.same_view(h, laid(shot(7, wide(0.97), 2), other)))
    check("two minutes apart, 0.97 and no layout to compare: two views", not sel.same_view(h, shot(7, wide(0.97), 2)))
    check("two minutes apart, 0.90 and the same layout: two views", not sel.same_view(h, laid(shot(8, wide(0.90), 2))))

    print("one_view_each")
    twin = lambda: sel.Plan(  # noqa: E731
        hook=[pick(shot(10, vec(1.0, 3)), role="hook", job="hook", score=0.9)],
        sessions=[[pick(shot(1, vec(1.0)), score=0.6), pick(shot(11, vec(1.0, 4)), score=0.5)],
                  [pick(shot(2, vec(0.76), 40), score=0.4, si=1), pick(shot(12, vec(1.0, 5), 45), score=0.5, si=1)]],
        titles=["a", "b"])
    p = twin()
    gone = sel.one_view_each(p)
    check("of two stops' twins the weaker goes", ids(p) == ["c10:10", "c1:1", "c11:11", "c12:12"], f"{ids(p)}, gone {gone}")
    check("…and the plan says so", any("each view once" in n for n in p.notes), str(p.notes))

    p = twin()
    p.sessions[1][0].job, p.sessions[1][0].score = "payoff", 0.2
    sel.one_view_each(p)
    check("a payoff stays over a stronger step", "c2:2" in ids(p) and "c1:1" not in ids(p), str(ids(p)))

    p = twin()
    p.hook = [pick(shot(10, vec(0.8)), role="hook", job="hook", score=0.1)]
    sel.one_view_each(p)
    check("the hook always stays, its twins go", ids(p)[0] == "c10:10" and "c1:1" not in ids(p) and "c2:2" not in ids(p),
          str(ids(p)))

    clean = sel.Plan(hook=[pick(shot(10, vec(1.0, 3)), role="hook", score=0.9)],
                     sessions=[[pick(shot(1, vec(1.0))), pick(shot(11, vec(1.0, 4)))],
                               [pick(shot(2, vec(1.0, 2), 40), si=1)]], titles=["a", "b"])
    before = ids(clean)
    check("no twins: nothing changes (control)", sel.one_view_each(clean) == [] and ids(clean) == before and not clean.notes)

    print("the ending")
    fp = {"duration": 60.0}
    fast, slow = 60 / 140, 60 / 40             # a beat at 140 BPM (0.43 s) and at 40 (1.5 s)
    plan = sel.Plan(hook=[], sessions=[[pick(shot(1, vec(1.0)))]], titles=["a"])
    offered = lambda period: [v["name"] for v in tastepick.variants(plan, fp, "tall", mx={"period": period})]  # noqa: E731
    on_fast = offered(fast)
    least = make.end_min("tall", fp)
    check("a fast song offers no ending under the floor",
          all(int(n[4:]) * fast >= least - 1e-3 for n in on_fast if n.startswith("end_")), f"{on_fast}, floor {least}")
    check("a song slow enough still offers its one- and three-beat endings (control)",
          {"end_1", "end_3"} <= set(offered(slow)), str(offered(slow)))
    clips = {"c1": {"duration": 8.0, "signals": {}}}
    last = plan.sessions[-1][-1]
    last.start, last.end = 2.0, 2.4
    make.hold_ending(clips, plan, fast, 1, least=least)
    check("the last shot is held to the floor in whole beats", last.duration >= least - 1e-3
          and abs(last.duration / fast - round(last.duration / fast)) < 0.05, f"{last.duration:.2f} s")
    last.start, last.end = 2.0, 2.4
    make.hold_ending(clips, plan, fast, 2)
    check("no floor asked: two fast beats as before (control)", abs(last.duration - 2 * fast) < 0.05, f"{last.duration:.2f} s")

    print("all passed" if not failures else f"{len(failures)} failed: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
