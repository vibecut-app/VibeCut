"""The 2026 recap (recap2026/), on synthetic clips whose motion is known.

Run: .venv/bin/python tests/test_recap2026.py      (about five minutes: it renders 1,440 frames)

Each check is a pair that differs in one thing: the same movement against the
same movement reversed, a moving clip against a held one, a surface that can
be followed against one that can't.
"""

import copy
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TMP = Path(tempfile.mkdtemp(prefix="recap2026-"))
os.environ.update(VIBECUT_CACHE=str(TMP / "cache"), VIBECUT_BED="0", OPENAI_API_KEY="", ANTHROPIC_API_KEY="")

import numpy as np  # noqa: E402

from recap2026 import __main__ as M, fixtures, match as X, motion, plan as PL, portal as P, render as R  # noqa: E402

N = [0, 0]


def song() -> Path:
    """The recap's own song when it is beside the code (it isn't in git), else a
    stand-in of the same length and tempo: a click on every beat at 120 a minute.
    No check here listens to the song; they hold the file's sound against the mix."""
    if M.TRACK.exists():
        return M.TRACK
    import wave
    sr, out = 48000, TMP / "stand-in-song.wav"
    x = np.zeros(32 * sr, np.float32)
    t = np.arange(int(.04 * sr)) / sr
    for b in range(64):
        x[b * sr // 2:b * sr // 2 + len(t)] += (.5 if b % 4 == 0 else .25) * np.sin(2 * np.pi * (110 if b % 4 == 0 else 220) * t) * np.exp(-t * 90)
    with wave.open(str(out), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes((np.repeat(x[:, None], 2, 1) * 32767).astype("<i2").tobytes())
    return out


def ok(what, good, extra=""):
    N[0 if good else 1] += 1
    print(("  ok  " if good else "  FAIL ") + what + (f"  [{extra}]" if extra or not good else ""))


def side(c, out, anchor=0.5, step=1):
    return X.side(motion.track(c, anchor), step, out)


def test_motion(C):
    print("what moves")
    t = motion.track(C["fx-A-blue-right"], .5)
    s = np.median(t.sub[20:120, 0][t.size[20:120] > 0])
    ok("a shape moving 3 px a frame in a 960-tall clip reads as 6 in the 1920-tall frame", abs(s - 6) < 1.0, f"{s:.2f}")
    ok("and the camera reads as still", np.abs(t.cam[20:120, 0]).mean() < .6, f"{np.abs(t.cam[20:120, 0]).mean():.2f}")
    t = motion.track(C["fx-F-campan"], .5)
    c = np.median(t.cam[20:120, 0])
    ok("a panning camera reads as the camera, with its speed", abs(abs(c) - 6) < 1.0, f"{c:.2f}")
    ok("and nothing is taken for a subject", np.median(t.size[20:120]) < X.SUBJECT_SIZE, f"{np.median(t.size[20:120]):.3f}")


def test_match(C):
    print("which cut carries the movement")
    # at double speed, so the shapes move as fast as people do
    def pair(a, b, step=2):
        o, i = side(C[a], True, step=step), side(C[b], False, step=step)
        return max((X.score(o, f, i, g) for f in range(60, C[a].n - 1, 5) for g in range(0, C[b].n - 40, 5) if o.ok[f] and i.ok[g]),
                   key=lambda s: s["total"] - len(s["reasons"]))
    good = pair("fx-A-blue-right", "fx-B-warm-right")
    ok("the same movement in two recordings is a match", good["accepted"], f"{good['total']} cos {good['cos']}")
    back = pair("fx-A-blue-right", "fx-C-green-left")
    ok("the same movement the other way is refused, as reversed", not back["accepted"] and any("reversed" in r for r in back["reasons"]), str(back["reasons"]))
    ok("and scores well under the match", good["total"] - back["total"] > .25, f"{good['total']} / {back['total']}")
    down = pair("fx-A-blue-right", "fx-K-pink-down")
    ok("a movement that turns a corner is refused", not down["accepted"] and any("direction" in r for r in down["reasons"]), str(down["reasons"]))
    dup = pair("fx-A-blue-right", "fx-A-reversed")
    ok("the same take played backwards is the same recording", any("same recording" in r for r in dup["reasons"]), str(dup["reasons"]))
    blur = pair("fx-A-blue-right", "fx-D-blur-right")
    ok("a blurred clip is refused, as blurred", not blur["accepted"] and any("blurred" in r for r in blur["reasons"]), str(blur["reasons"]))
    held = X.side(motion.track(C["fx-E-held"], .5), 1, False)
    moving = X.side(motion.track(C["fx-B-warm-right"], .5), 1, False)
    ok("a held picture is marked held", held.held[:60].all())
    ok("a small shape moving on a plain wall isn't", not moving.held[:60].any())
    ok("nobody is said to be turning", good["turn_phase"] is None)


def test_search(C):
    print("the kick: best, runner-up, and no match")
    pool = {k: C[k] for k in ("fx-A-blue-right", "fx-B-warm-right", "fx-C-green-left", "fx-K-pink-down", "fx-J-spin", "fx-G-mirror")}
    log = M.cut_at_kick(pool, 120, 60)
    a, b = log["picks"][:2]
    ok("two different pairs of recordings, best first", log["candidates_accepted"] >= 2 and a["total"] >= b["total"]
       and (a["out"]["clip"], a["in"]["clip"]) != (b["out"]["clip"], b["in"]["clip"]), f"{a['total']} {b['total']}")
    only = {k: C[k] for k in ("fx-I-lenscover", "fx-K-pink-down", "fx-N-friends")}
    log = M.cut_at_kick(only, 200, 100)
    ok("with nothing that matches, a cut is still made, and why is written down",
       log["candidates_accepted"] == 0 and log["picks"] and "no pair" in (log["why_not_a_match"] or ""), str(log["why_not_a_match"])[:90])
    p = log["picks"][0]
    ok("it is the covered lens, where there is one", p["kind"] == "lens cover" and p["out"]["clip"] == "fx-I-lenscover", p["kind"])
    ok("and it isn't called a movement match", not p["accepted"])
    plain = M.cut_at_kick({k: C[k] for k in ("fx-K-pink-down", "fx-N-friends")}, 120, 60)["picks"]
    ok("without a cover: a plain hard cut", plain and plain[0]["kind"] == "hard cut", plain[0]["kind"] if plain else "none")


def test_portal(F):
    print("the mirror")
    clip, mask = str(F / "fx-G-mirror.mp4"), str(F / "fx-G-mirror.mask.mp4")
    c0 = np.array([[150, 300], [400, 290], [405, 640], [145, 650]], float)
    q = P.track(clip, c0, 0, 0, 120, mask=mask)
    err = max(np.hypot(*(q.at(f) - (c0 + [f, .3 * f])).T).max() for f in range(0, 121, 5))
    ok("four corners given once are followed for 120 frames", q.reliable, q.why)
    ok("to within a pixel and a half of where they really are, a hand crossing", err < 1.5, f"{err:.2f} px")
    lost = P.track(str(F / "fx-I-lenscover.mp4"), [[150, 300], [400, 300], [400, 640], [150, 640]], 60, 30, 118)
    ok("a surface that disappears behind a covered lens is refused", not lost.reliable, lost.why)
    H = P.homography(c0, np.array([[0, 0], [100, 0], [100, 200], [0, 200]], float))
    ok("the warp puts the corners on the corners", np.abs(P.apply(H, c0) - [[0, 0], [100, 0], [100, 200], [0, 200]]).max() < 1e-6)


def test_plan(C):
    print("the plan")
    s = {"frames": 60, "map": [[0, 88], [6, 94], [37, 155], [59, 180]], "src": 88, "step": 1}
    f = PL.source_frames(s)
    ok("a speed change never shows a frame twice or goes back", all(b > a for a, b in zip(f, f[1:])) and f[0] == 88 and f[-1] == 180)
    shot = {"id": "x", "clip": "fx-A-blue-right", "at": 0, "frames": 60, "src": 0, "step": 1, "anchor": .5}
    ok("a plan that fits is fine", PL.check({"frames": 60, "shots": [shot]}, C) == [])
    ok("one asking for frames the clip hasn't got is refused", any("asks for" in x for x in PL.check({"frames": 60, "shots": [{**shot, "src": 190}]}, C)))
    ok("so is one with a gap", any("starts at" in x for x in PL.check({"frames": 70, "shots": [{**shot, "at": 10}]}, C)))


def test_render(C, F):
    print("a film of 960 frames, from the same search the real one uses")
    out = TMP / "out"
    out.mkdir()
    corners = {"clip": "fx-G-mirror", "frame": 0, "src": 60, "lead": 36, "corners": [[150, 300], [400, 290], [405, 640], [145, 650]],
               "mask": str(F / "fx-G-mirror.mask.mp4")}
    first = M.opening(C, "fx-G-mirror")
    proof = M.proof_plan(M.cut_at_kick(C, 240, 120)["picks"][0], C, 240, 120)
    rep = M.finish("proof", proof, C, out, None, TRACK, say=lambda *a: None)
    ok("the proof is 240 frames, 30 a second, H.264 yuv420p, AAC 48 kHz", rep["ok"] and rep["frames"] == 240, "; ".join(rep["problems"]))
    ok("the cut is on frame 120", rep["cuts"][0]["change"] == rep["cuts"][0]["biggest_nearby"], str(rep["cuts"][0]))
    plan = M.draft(C, first, None, corners)
    rep = M.finish("draft", plan, C, out, None, TRACK, say=lambda *a: None)
    ok("the draft is 960 frames and passes every check on the file", rep["ok"] and rep["frames"] == 960, "; ".join(rep["problems"]))
    ok("no black frames, and the sound is where it was mixed", not rep["black_frames"] and all(v is None or abs(v) < 2 for v in rep["sound_late_ms"].values()), str(rep["sound_late_ms"]))
    ok("the loop's last frame is the one filmed before its first", rep["loop"]["adjacent"], str(rep["loop"]["last"] + rep["loop"]["first"]))
    ok("the shot inside the mirror runs on through the hand-over", rep["portal"]["continuous"] and rep["portal"]["handoff_frame"] == 240, str(rep["portal"]["inside_before"]))
    # the hand passes in front: where the mask is white the mirror isn't drawn over it
    hand = None
    for g, pic, rec in R.frames_of(copy.deepcopy(plan), C, TMP, None, 236, 237):
        hand = pic
    bare = copy.deepcopy(plan)
    next(s for s in bare["shots"] if s.get("portal"))["portal"].pop("mask")
    for g, pic, rec in R.frames_of(bare, C, TMP, None, 236, 237):
        ok("a hand in front of the mirror stays in front of it", np.abs(pic.astype(int) - hand).max(-1).__gt__(40).sum() > 500,
           f"{int((np.abs(pic.astype(int) - hand).max(-1) > 40).sum())} px differ without the mask")
    # an edited plan renders as written
    p2 = json.loads((out / "proof.plan.json").read_text())
    p2["shots"][1]["src"] += 4
    (out / "mine.plan.json").write_text(json.dumps(p2))
    r = subprocess.run([sys.executable, "-m", "recap2026", "--media", str(F), "--out", str(out), "--plan", str(out / "mine.plan.json"), "--look", "none", "--music", str(TRACK)],
                       cwd=ROOT, capture_output=True, text=True)
    row = (out / "mine-edited.source-map.csv").read_text().splitlines()[121].split(",") if (out / "mine-edited.source-map.csv").exists() else []
    ok("a plan changed by hand renders with the change", r.returncode == 0 and row and int(row[4]) == p2["shots"][1]["src"], r.stdout[-200:] + r.stderr[-200:])


def test_project(F):
    print("the cut as an ordinary project")
    out = TMP / "out"
    r = subprocess.run([sys.executable, "-m", "recap2026.project", "--plan", str(out / "draft.plan.json"), "--media", str(F), "--out", str(out), "--music", str(TRACK)],
                       cwd=ROOT, capture_output=True, text=True)
    plan = json.loads((out / "draft.plan.json").read_text())
    ok("every shot goes over, 32 seconds, with the music", r.returncode == 0 and f"{len(plan['shots'])} shots, 32.00 s, music True" in r.stdout,
       (r.stdout + r.stderr)[-200:].strip())
    ok("what the timeline can't hold is written down", "plain cut" in (out / "manual.txt").read_text())


def test_no_portal(C):
    print("a surface that can't be followed")
    first = M.opening(C, "fx-G-mirror")
    plan = M.draft(C, first, None, {"clip": "fx-I-lenscover", "frame": 80, "lead": 40, "src": 60,
                                          "corners": [[150, 300], [400, 300], [400, 640], [150, 640]]})
    ok("no mirror effect is made, and the plan says why", not any(s.get("portal") for s in plan["shots"]) and any("no portal" in n for n in plan["notes"]),
       " ".join(plan["notes"])[:110])


def main():
    global TRACK
    TRACK = song()
    F = TMP / "fixtures"
    fixtures.build(F)
    C = M.read_all(F, TMP / "motion", say=lambda *a: None)
    test_motion(C)
    test_match(C)
    test_search(C)
    test_portal(F)
    test_plan(C)
    test_no_portal(C)
    test_render(C, F)
    test_project(F)
    print(f"{N[0]} passed, {N[1]} failed")
    return 1 if N[1] else 0


if __name__ == "__main__":
    sys.exit(main())
