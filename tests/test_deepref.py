"""The close reader of a reference (cutgrammar/deepref.py): does each
reading move when the film changes in the one respect it is about?

Films are made up (tests/ref_films.py) so the truth is known to the frame.
Each check has a control that differs in one thing:

- cuts are found on their frames; one long pan with no cut (control) has none;
- a pan's speed comes back as built; a still shot (control) reads still;
- two shots panning the same way across a cut read as movement carried
  across it; the second panning the other way (control) doesn't;
- a sharp sound on a cut reads as a hit on the cut; the same sound 0.4 s
  later (control) doesn't;
- pictures held three frames each read as stepped motion; smooth (control) not;
- every reading names seconds and frames inside the film, and its evidence.

Needs ffmpeg. About 20 s.

    python tests/test_deepref.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cutgrammar import deepref, media  # noqa: E402
from tests import ref_films as F  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="vibecut-deepref-"))
failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def read(path: str) -> dict:
    return deepref.read(path, media.load(path))


def kinds(tl: dict, kind: str, near: float | None = None) -> list[dict]:
    return [a for a in tl["annotations"] if a["kind"] == kind and (near is None or a["t0"] - 0.05 <= near <= a["t1"] + 0.05)]


def main() -> int:
    print("a film with three cuts, a matched pan and a sound on a cut")
    tl = read(F.film(TMP / "film.mp4"))
    cuts = [j["f"] for j in tl["joins"]]
    check("the cuts are on their frames", cuts == [60, 120, 150], str(cuts))
    check("…as plain cuts", all(j["kind"] == "cut" for j in tl["joins"]), str([j["kind"] for j in tl["joins"]]))
    check("four shots, with their seconds", [round(s["t0"], 2) for s in tl["shots"]] == [0.0, 2.0, 4.0, 5.0], str([s["t0"] for s in tl["shots"]]))
    cam = [s["camera"] for s in tl["shots"]]
    built = 4.0 * F.FPS / F.W
    check("the pan's speed comes back as built", abs(cam[0]["speed"] - built) < 0.15 * built, f"{cam[0]['speed']:.3f} vs {built:.3f} frame widths a second")
    check("control: a still shot reads still", cam[2]["kind"] == "still" and cam[2]["speed"] < deepref.MOVE / 2, f"{cam[2]['kind']} {cam[2]['speed']:.3f}")
    check("both pans go the same way", cam[0]["kind"] == cam[1]["kind"] and cam[0]["kind"].startswith("pan"), f"{cam[0]['kind']} / {cam[1]['kind']}")
    mm = kinds(tl, "motion_match", 2.0)
    check("the same pan either side of a cut is movement carried across it", len(mm) == 1, str([(a["name"], a["t0"]) for a in tl["annotations"]]))
    hit = [a for a in kinds(tl, "sound_on_cut", 4.0) if a["name"] == "A hit on the cut"]
    check("a sharp sound on the cut is a hit on the cut", len(hit) == 1, str([(a["name"], a["t0"]) for a in kinds(tl, "sound_on_cut")]))
    if hit:
        dt = tl["joins"][hit[0]["joins"][0]]["sound"]["onset_dt"]
        check("…and it says how far from the cut the sound is", dt is not None and abs(dt) <= 0.05, f"{dt}")
    check("the silent cut has no hit", not [a for a in kinds(tl, "sound_on_cut", 5.0) if a["name"] == "A hit on the cut"])

    print("the same film, the second pan the other way and the sound 0.4 s late")
    tc = read(F.film(TMP / "control.mp4", second_px=-4.0, click_at=4.4))
    check("the cuts are still found", [j["f"] for j in tc["joins"]] == [60, 120, 150], str([j["f"] for j in tc["joins"]]))
    check("control: opposite pans are not a match", not kinds(tc, "motion_match", 2.0), str([(a["name"], a["t0"]) for a in kinds(tc, "motion_match")]))
    check("control: a sound after the cut is not a hit on it", not [a for a in kinds(tc, "sound_on_cut", 4.0) if a["name"] == "A hit on the cut"],
          str([(a["name"], a["t0"]) for a in kinds(tc, "sound_on_cut")]))

    print("one long fast pan")
    tp = read(F.write(TMP / "pan.mp4", [F.shot(5, 3.0, 9.0, start=200)], F.sound(3.0)))
    check("control: a fast pan with no cut in it has no cut", tp["joins"] == [] and len(tp["shots"]) == 1, str([(j["f"], j["kind"]) for j in tp["joins"]]))

    print("stepped motion")
    ts = read(F.write(TMP / "stepped.mp4", [F.shot(6, 3.0, 3.0, hold=3)], F.sound(3.0)))
    tm = read(F.write(TMP / "smooth.mp4", [F.shot(6, 3.0, 3.0)], F.sound(3.0)))
    check("pictures held three frames each read as stepped", len(kinds(ts, "stepped")) == 1, str([a["name"] for a in ts["annotations"]]))
    check("control: the same move, smooth, doesn't", not kinds(tm, "stepped"), str([a["name"] for a in tm["annotations"]]))

    print("every reading can be traced")
    dur, n = tl["source"]["duration"], tl["source"]["frames"]
    ok = all(0 <= a["t0"] <= a["t1"] <= dur + 0.3 and 0 <= a["f0"] <= a["f1"] <= n + 10 and a["evidence"] and 0 <= a["confidence"] <= 1 for a in tl["annotations"])
    check("each names its seconds, its frames and the numbers it rests on", ok and len(tl["annotations"]) >= 2)
    check("each join names its frame and second on the film's own clock", all(abs(j["t"] - j["f"] / tl["source"]["fps"]) < 1e-3 for j in tl["joins"]))
    check("what couldn't be read is said, not left out", tl["text_read"] is False and tl["transcript_read"] is False and tl["text"] == [])

    print(f"\n{len(failures)} failed" if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
