"""Different scenes with the same colours are never thrown out as repeats.

2027-01-01, her brief: "Ensure distinct clips with similar colour
distributions are not incorrectly discarded on Linux. Add regression tests
using visually similar but semantically different footage."

The footage here is rendered so the question can't be dodged: six scenes (a
street of buildings, a plate on a table, a face, a bridge, a market stall, a
row of train windows) painted from ONE set of pixels. Every scene has exactly
the same amount of every colour, so a colour histogram can't tell any two
apart (cosine 1.00); only what is where in the frame differs. A seventh clip
is the plate filmed again a minute later by a hand that drifted, a little
brighter. All are real files, read by the app's own indexer with no Vision
(as on Linux), minutes apart at one spot, so every rule that looks for
repeats is switched on.

Each check against its control: the six survive each place a repeat is
looked for (the rough cut, the picker's dedupe and novelty, one view each,
the AI editor's checks, an edit that already exists, look-alikes kept apart),
while the plate filmed twice is still caught by every one of them. The colour
rule alone is read on the same clips to show that it would call all 15 pairs
repeats.

    python tests/test_lookalike.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

TMP = tempfile.mkdtemp(prefix="vibecut-lookalike-")
os.environ["VIBECUT_CACHE"] = os.path.join(TMP, "cache")
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

W, H, FPS, SECONDS = 480, 270, 30, 3
T0 = datetime(2026, 11, 26, 14, 0)
PALETTE = np.array([[24, 22, 30], [58, 48, 52], [120, 86, 60], [176, 132, 92], [214, 188, 150], [240, 232, 218]], float)
failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}{': ' + str(detail) if detail else ''}")
    if not ok:
        failures.append(name)


def fields() -> dict[str, np.ndarray]:
    """What is where in each scene, as a height map: higher = lighter."""
    y, x = np.mgrid[0:H, 0:W] / H                   # x runs 0..1.78
    rng = np.random.default_rng(5)
    out = {}
    tall = 0.25 + 0.6 * rng.random(12)
    col = np.minimum((x / 1.78 * 12).astype(int), 11)
    out["street"] = np.where(y > 1 - tall[col], 1 + col % 3, 0) + 0.8 * ((np.sin(x * 60) > 0.5) & (np.sin(y * 50) > 0.5))
    r = np.hypot(x - 0.89, y - 0.5)
    out["plate"] = np.where(r < 0.38, 3, 0) + np.where(r < 0.2, -2, 0) + 0.7 * (np.sin(np.arctan2(y - 0.5, x - 0.89) * 7) > 0) * (r < 0.2)
    head, body = np.hypot((x - 1.15) / 0.75, y - 0.38) < 0.26, (np.hypot(x - 1.15, (y - 1.05) / 0.9) < 0.42)
    out["face"] = 3.0 * head + 1.5 * body - 1.5 * (np.hypot(x - 1.05, y - 0.34) < 0.04) - 1.5 * (np.hypot(x - 1.25, y - 0.34) < 0.04)
    out["bridge"] = 3.0 * (np.abs(y - 0.72) < 0.05) + 2.0 * (np.abs((y - 0.1) - np.abs(x - 0.89) * 0.7) < 0.03) + 1.0 * (y > 0.8)
    out["market"] = 2.0 * (np.sin(x * 22) * np.sin(y * 24) > 0.2) + 1.2 * (y > 0.55)
    out["train"] = 3.0 * ((np.abs(y - 0.4) < 0.15) & (np.sin(x * 11) > -0.3)) - 1.0 * (y > 0.7)
    # broad shade inside each flat area (grain finer than the index's small frames would blend the colours)
    coarse = np.random.default_rng(6).random((7, 12))
    gy, gx = np.linspace(0, 5.999, H), np.linspace(0, 10.999, W)
    i, j, fy, fx = gy.astype(int), gx.astype(int), (gy % 1)[:, None], (gx % 1)[None]
    c = lambda a, b: coarse[i + a][:, j + b]  # noqa: E731
    shade = (c(0, 0) * (1 - fx) + c(0, 1) * fx) * (1 - fy) + (c(1, 0) * (1 - fx) + c(1, 1) * fx) * fy
    return {k: v + 0.45 * shade for k, v in out.items()}


def painted(field: np.ndarray) -> np.ndarray:
    """The scene in the one set of pixels: its lightest places take the
    lightest pixels, so every scene holds the same pixels, moved."""
    n = W * H
    ramp = np.linspace(0, len(PALETTE) - 1, n)
    lo = ramp.astype(int).clip(0, len(PALETTE) - 2)
    px = PALETTE[lo] + (PALETTE[lo + 1] - PALETTE[lo]) * (ramp - lo)[:, None]
    out = np.zeros((n, 3))
    out[np.argsort(field.ravel(), kind="stable")] = px
    return out.reshape(H, W, 3)


def film(name: str, pic: np.ndarray, minute: float) -> str:
    """The picture as a clip: a hand that sways by a pixel or two."""
    path = os.path.join(TMP, f"{name}.mp4")
    frames = b"".join(np.roll(pic, (int(round(np.sin(k / 9))), int(round(1.5 * np.sin(k / 13)))), (0, 1))
                      .clip(0, 255).astype(np.uint8).tobytes() for k in range(FPS * SECONDS))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                    "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-shortest", "-c:v", "libx264", "-g", "15",
                    "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-metadata",
                    f"creation_time={(T0 + timedelta(minutes=minute)).isoformat()}Z", path], input=frames, check=True)
    return path


def main() -> int:
    from web.backend import board as bd, brief, cut, editorial as ed, indexer, lookalike, select as sel, selfcheck, storyboard as sb, vlog

    scenes = {k: painted(f) for k, f in fields().items()}
    names = list(scenes)
    paths = [film(k, scenes[k], 1.5 * i) for i, k in enumerate(names)]
    again = np.roll(scenes["plate"], (9, -18), (0, 1)) * 1.03 + np.random.default_rng(8).normal(0, 3, (H, W, 3))
    paths.append(film("plate-again", again, 2.5))
    recs = {}
    for p in paths:
        r = indexer.index_clip(p)
        r["shots"] = [{**s, "embedding": None} for s in r["shots"]]     # as read on Linux, wherever this runs
        recs[r["id"]] = r
    shots = {Path(s.clip_name).stem: s for s in sb.shots_from_clips(list(recs.values()))}
    six, twice = [shots[k] for k in names], (shots["plate"], shots["plate-again"])
    pairs = [(a, b) for i, a in enumerate(six) for b in six[:i]]

    print("the footage asks the question")
    cos = [float(a.vec @ b.vec) for a, b in pairs]
    check("seven clips, one shot each, no Vision print, all within a quarter of an hour", len(shots) == 7
          and all(lookalike.is_hist(s) for s in shots.values()) and all(brief._close(a, b) for a, b in pairs))
    check("every pair of scenes has the same colours", min(cos) >= lookalike.HIST_SAME, f"lowest cosine {min(cos):.3f}")
    check("control: by colours alone all 15 pairs would be repeats", sum(c >= 0.95 for c in cos) == 15)
    lay = [lookalike.match(a.layout, b.layout) for a, b in pairs]
    check("what is where tells them apart, and the plate filmed again is the same picture",
          max(lay) < lookalike.LAYOUT_SAME <= lookalike.match(twice[0].layout, twice[1].layout),
          f"different scenes up to {max(lay):.2f}, the plate again {lookalike.match(twice[0].layout, twice[1].layout):.2f}")

    print("each place a repeat is looked for")
    check("the same view (select, the AI editor's check, a direction)", not any(sel.same_view(a, b) for a, b in pairs)
          and sel.same_view(*twice))
    check("look-alikes in a part and in an edit (brief.alike)", not any(brief.alike(a, b) for a, b in pairs) and brief.alike(*twice))
    kept, dropped = sel.dedupe(list(shots.values()))
    check("the picker's first pass drops the second plate and nothing else", dropped == 1 and
          {Path(s.clip_name).stem.replace("-again", "") for s in kept} == set(names), [s.clip_name for s in kept])
    check("novelty: each scene is new beside the other five", all(sel._novel(s, [o for o in six if o is not s]) >= sel.NOVELTY_MIN for s in six)
          and sel._novel(twice[1], six) < sel.NOVELTY_MIN)
    one = brief.one_per_moment(list(shots.values()), lambda s: s.score)
    check("one shot per moment keeps the six", len(one) == 6, [s.clip_name for s in one])
    check("kept apart on the timeline only when they are the same picture (vlog)",
          max(vlog._sim(a, b) for a, b in pairs) < vlog.LOOKALIKE <= vlog._sim(*twice))
    plan = sel.choose(list(shots.values()), recs, 7, min_s=1.0)
    sel.one_view_each(plan)
    got = {Path(p.shot.clip_name).stem.replace("-again", "") for p in plan.hook + [p for s in plan.sessions for p in s]}
    check("the picker asked for seven moments hands back all six scenes", got == set(names), sorted(got))
    rough = cut.compute(recs)
    gone = {Path(recs[c]["name"]).stem for c, v in rough.clips.items() if v.get("code") in ("duplicate", "copy")}
    check("the rough cut calls no scene a duplicate", not gone - {"plate", "plate-again"}, sorted(gone))

    print("the AI editor's plan and an edit that already exists")
    items, _ = ed.offered(recs, None)
    n = {Path(o.rec["name"]).stem: o.n for o in items}
    sheet = {Path(o.rec["name"]).stem: ed.describe(o) for o in items}
    said = {k for k, v in sheet.items() if "looks like" in v}
    check("the sheet tells the model only the two plates look alike", said <= {"plate", "plate-again"} and said, sorted(said))

    def planned(which: list[str]) -> dict:
        ans = {"video_title": "", "music": "calm", "opening": "", "ending": "", "removed": "", "sequences": [
            {"name": "the day", "idea": "", "title": "", "subtitle": "", "clock": False,
             "shots": [{"clip": n[k], "in": 0.5, "out": 2.0, "why": "", "sound": "under", "join": "auto", "caption": "", "said": False}
                       for k in which]}]}
        return ed.plan_from(ans, items, "wide", 30.0)[3]
    all_six = planned(names)
    check("a plan using all six keeps all six", all_six["alike"] == 0 and all_six["shots"] == 6, (all_six["shots"], all_six["alike"]))
    check("a plan showing the plate twice loses one", planned(["street", "plate", "plate-again"])["alike"] == 1)
    cat = bd.Catalog.from_clips(list(recs.values()))
    board = lambda ks: {"beats": [{"id": "b1", "title": "a", "shots": [  # noqa: E731
        {"id": shots[k].id, "start": 0.5, "end": 2.0} for k in ks]}]}
    check("an edit of the six is left alone; the plate twice loses one", brief.repeat_ops(board(names), cat)[0] == []
          and len(brief.repeat_ops(board(names + ["plate-again"]), cat)[0]) == 1)
    its = [{"n": i + 1, "shot_id": shots[k].id, "clip_id": shots[k].clip_id, "src_start": 0.5, "src_end": 2.0}
           for i, k in enumerate(names + ["plate-again"])]
    check("the model checking the cut is told of one look-alike, not sixteen", len(selfcheck.hints(its, cat)) == 1, selfcheck.hints(its, cat))

    print("nothing to compare")
    import dataclasses
    a, b = (dataclasses.replace(s, layout=None) for s in twice)
    check("no layout on record: both stay", not sel.same_view(a, b) and not brief.alike(a, b))
    late = dataclasses.replace(twice[1], when=twice[1].when + timedelta(hours=3))
    check("the same picture hours later is another moment", not sel.same_view(twice[0], late))

    print()
    print("ALL PASS" if not failures else f"{len(failures)} FAILED: {failures}")
    return 1 if failures else 0


def test_lookalike():
    assert main() == 0


if __name__ == "__main__":
    raise SystemExit(main())
