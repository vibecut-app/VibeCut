"""Cut by what is heard, steadiness on a scale real hands have, every stop first.

Pairs that differ in one respect:

1. a laugh outside the prettiest seconds: the rough cut's window grows to
   hold it (no laugh, or the switch off: the window stays);
2. a shot's window slides to hold the laugh whole; off, the busiest second wins;
3. a window's end leaves a sentence; no voice heard by the classifier, it stays;
4. a clip with one steady stretch in the middle of ordinary handheld
   movement: the rough cut finds it, on the old scale it couldn't;
5. a two-second handheld clip is not a mis-tap; one thrown about is;
6. two stops, the first with all the pretty clips: a chapter shows both.

    python tests/test_ears.py
"""

from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-ears-"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def main() -> int:
    from bench import hard as H
    from cutgrammar import trim
    from web.backend import beats, cut, ears, select as sel, storyboard as sb
    rng = np.random.default_rng(0)

    def window(rec):
        return cut.compute({rec["id"]: rec}, ask=False).clips[rec["id"]]["shots"][f"{rec['id']}:0"]["window"]

    print("a laugh")
    laugh = H.clip("a", 0, rng, dur=14.0, laugh=[(10, 12)])
    laugh["signals"]["quality"] = [0.9] * 6 + [0.4] * 8
    quiet = {**laugh, "sound": {**laugh["sound"], "laughter": [0.0] * 14}}
    w, q = window(laugh), window(quiet)
    check("the rough cut keeps it whole, with what led to it", w[0] <= 9.0 and w[1] >= 12.0, f"{w}")
    check("nobody laughs: the pretty seconds, as before", q[1] <= 7.0, f"{q}")
    os.environ["VIBECUT_LAUGH"] = "0"
    check("switched off: as before", window(laugh) == q)
    del os.environ["VIBECUT_LAUGH"]
    check("a window never grows past the most it may", w[1] - w[0] <= ears.MOST_S, f"{w[1] - w[0]:.1f} s")

    clips = {"a": laugh}
    s = sb.shots_from_clips([laugh], (set(), {}))[0]
    laugh["signals"]["motion"][2] = 60.0
    a, b, _ = sel.window(clips, s, 3.0)
    os.environ["VIBECUT_LAUGH"] = "0"
    a0, b0, _ = sel.window(clips, s, 3.0)
    del os.environ["VIBECUT_LAUGH"]
    check("a 3 s shot holds the laugh, not the busiest second", a <= 10 and b >= 12 and abs(b - a - 3) < 1e-6 and b0 < 10, f"{a}-{b}, was {a0}-{b0}")

    print("a sentence")
    said = H.clip("t", 0, rng, dur=12.0, voiced=[(3.0, 5.6)])
    at = ears.settle(said, 2.4, 2.0, 0.0, 12.0)
    inside = lambda t: 3.0 + ears.CLIP_S < t < 5.6 - ears.CLIP_S  # noqa: E731
    check("the window leaves it", not inside(at) and not inside(at + 2.0) and abs(at - 2.4) <= ears.REACH_S, f"2.4 -> {at}")
    check("no classifier: the level alone moves nothing", ears.settle({**said, "sound": {}}, 2.4, 2.0, 0.0, 12.0) == 2.4)
    check("a sentence too far to spare: it stays put", ears.settle(H.clip("u", 0, rng, dur=30.0, voiced=[(2.0, 28.0)]), 12.0, 2.0, 0.0, 30.0) == 12.0)
    check("the rough cut lets it finish", ears.open_up(said, 1.0, 5.0, 0.0, 12.0) == (1.0, 5.65), str(ears.open_up(said, 1.0, 5.0, 0.0, 12.0)))

    print("steadiness, in a real hand")
    hand = H.clip("h", 0, rng, dur=16.0)
    hand["signals"]["motion"] = [38.0] * 8 + [22.0] * 4 + [38.0] * 4
    for k in ("quality", "subject", "edge"):
        hand["signals"][k] = [0.6] * 16
    old = (trim.SHAKY_FROM, trim.SHAKY_FULL)
    w = window(hand)
    trim.SHAKY_FROM, trim.SHAKY_FULL = 8.0, 20.0
    w0 = window(hand)
    trim.SHAKY_FROM, trim.SHAKY_FULL = old
    steady = lambda w: max(0.0, min(12, w[1]) - max(8, w[0])) / (w[1] - w[0])  # noqa: E731
    check("the steady stretch is found; on the old scale all of it was shaken", steady(w) > 0.7 > steady(w0) + 0.2, f"{w} against {w0}")
    tap = lambda m: cut.compute({"x": H.clip("x", 0, np.random.default_rng(4), dur=2.0, motion=m)}, ask=False).clips["x"]["code"]  # noqa: E731
    check("two seconds in a hand is a clip; two seconds thrown about is a mis-tap", tap(14.0) != "accident" and tap(60.0) == "accident", f"{tap(14.0)} / {tap(60.0)}")

    print("every stop first")
    day = {f"p{j}": H.clip(f"p{j}", j * 3, rng, place=0, labels=[f"x{j}"], q=0.9) for j in range(6)}
    day["far"] = H.clip("far", 60, rng, place=3, labels=["y"], q=0.45)
    shots = sb.shots_from_clips(list(day.values()), (set(), {}))
    weights = sel.idf(shots)
    val = {s.id: sel.hero_score(s, day, weights)[0] for s in shots}
    cands = [*[s for s in shots if s.clip_id != "far"][:3], *[s for s in shots if s.clip_id == "far"], *[s for s in shots if s.clip_id != "far"][3:]]
    far_in = lambda: "far" in {s.clip_id for s, job in beats.fill(cands, 4, val, day, set()) if job != "payoff"}  # noqa: E731
    keep = beats.STOP_NEW
    on = far_in()
    beats.STOP_NEW = 0.0
    off = far_in()
    beats.STOP_NEW = keep
    check("the plain clip from the other stop is in; without the rule it isn't", on and not off, f"{on} / {off}")

    print(f"\n{len(failures)} failed: {failures}" if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
