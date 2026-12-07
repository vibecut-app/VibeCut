"""Jump cuts at Make (cycle 26; off by default).

A long steady b-roll clip can be told in two touching pieces with its slow
middle left out (vlog.jump_cuts sets Pick.skip; remix.pieces_of lays the
pieces out). Here: a still clip with footage to spare gets one, as long in
all as the pick, the second piece exactly `skip` later in the same clip and
keyed apart; controls: a walking clip, a clip with no footage to spare, a
talking shot, a montage clip and the switch off get none; a pick the beat
fit lengthened past what the clip holds falls back to one piece.

Run: python tests/test_jump_cuts.py
"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vc-jump-")

from web.backend import inner, remix, select as sel, vlog  # noqa: E402

fails = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def shot(cid, act, a=0.0, b=3.0):
    return SimpleNamespace(id=f"{cid}:0", clip_id=cid, activity=act, start=a, end=b)


def pick(cid, act, d=2.4, a=0.0, b=3.0):
    return sel.Pick(shot=shot(cid, act, a, b), role="filler", start=a, end=a + d, score=1.0, why="", job="step")


def main():
    vlog.forget_motion()
    # durations as filmed; the rough cut's windows (shot start/end) are shorter
    clips = {"still": {"duration": 12.0}, "walk": {"duration": 12.0}, "tight": {"duration": 2.5},
             "talk": {"duration": 12.0}, "mont": {"duration": 12.0}}
    inner._HELD.clear()
    for k in clips:
        inner._HELD[k] = {"fps": 30.0, "cuts": [4.0] if k == "mont" else [], "motion": []}
    picks = {k: pick(k, 50.0 if k == "walk" else 5.0) for k in clips}
    plan = sel.Plan(hook=[], sessions=[list(picks.values()) + [pick(f"x{i}", 5.0) for i in range(8)]],
                    titles=["a"])
    old = vlog.JUMP_SHARE
    vlog.JUMP_SHARE = 0.5      # room for every shot that qualifies

    check(vlog.jump_cuts(plan, clips, {"talk:0"}) == 0, "off by default: none")
    os.environ["VIBECUT_JUMP"] = "1"
    n = vlog.jump_cuts(plan, clips, {"talk:0"})
    got = {k for k, p in picks.items() if p.skip > 0}
    check(got == {"still"}, f"only the still clip with spare footage gets one: {sorted(got)} (n={n})")

    p = picks["still"]
    es = remix.pieces_of(p)
    check(len(es) == 2, "two pieces on the board")
    if len(es) == 2:
        a, b = es
        total = (a["end"] - a["start"]) + (b["end"] - b["start"])
        check(abs(total - p.duration) < 0.01, f"as long in all as the pick ({total:.2f} vs {p.duration:.2f})")
        check(abs((b["start"] - a["end"]) - p.skip) < 0.01, f"the second piece {p.skip} s later in the clip")
        check(b["id"] == a["id"] and b.get("key") and b["key"] != a["id"], "same clip, its own key")
        check(b["end"] <= clips["still"]["duration"] + 1e-6, "inside the clip as filmed")
    check(len(remix.pieces_of(picks["walk"])) == 1, "control: a walk stays one piece")

    p.end = p.start + 11.0       # the beat fit lengthened it past what the clip can give
    check(len(remix.pieces_of(p)) == 1, "no room left: back to one piece")

    # runs (cycle 27, VIBECUT_JUMP=2): quick pieces spread over the whole take
    for q in picks.values():
        q.skip, q.span, q.end = 0.0, None, q.start + 2.4
    check(vlog.jump_runs(plan, clips, {"talk:0"}) == 0, "runs: off unless the switch says 2")
    os.environ["VIBECUT_JUMP"] = "2"
    vlog.jump_runs(plan, clips, {"talk:0"})
    got = {k for k, p in picks.items() if p.pieces}
    check(got == {"still", "walk"}, f"runs: b-roll with room, moving or not: {sorted(got)}")
    r = picks["walk"]
    es = remix.pieces_of(r)
    check(len(es) == r.pieces >= 2, f"runs: {r.pieces} pieces on the board")
    total = sum(e["end"] - e["start"] for e in es)
    check(abs(total - r.duration) < 0.02, f"runs: as long in all as the pick ({total:.2f})")
    check(abs(es[0]["start"]) < 1e-6 and abs(es[-1]["end"] - 12.0) < 0.02, "runs: from the take's start to its end")
    check(len({e.get("key", e["id"]) for e in es}) == len(es), "runs: each piece its own key")

    os.environ.pop("VIBECUT_JUMP")
    vlog.JUMP_SHARE = old
    inner._HELD.clear()
    print(f"\n{len(fails)} failure(s)" if fails else "\nall passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
