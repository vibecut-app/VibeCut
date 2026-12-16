"""The screening: an edit's faults read from the rendered file
(web/backend/screening.py).

Each file is rendered by ffmpeg from test patterns (no footage), with the
board it was "made from" beside it; each differs from its control in one
respect, and the note must name the second where it was built in:

- eight shots of one length read as mechanical pacing; the same eight
  shots at uneven lengths don't;
- the same pattern twice in a row is "same picture again" at the second
  shot's start; different patterns in a row aren't;
- a last shot of 0.8 s is a weak ending; the same shot held 3 s isn't;
- a shot that ends inside a word is interrupted dialogue at that cut; one
  that ends in the pause after it isn't;
- a file a second longer than its timeline is "plan and file differ";
- music under every second at one level is said; the same file's board
  with the music out of the way for a stretch isn't;
- a shot whose own sound should lead: a file whose loudness follows the
  clip's is fine; another sound in its place, or silence, is "kept sound
  missing" at that shot; under music at full level the question isn't asked;
- the sheets of the file carry its frames in order (as many as its
  seconds), and nothing in the board changes.

    python tests/test_screening.py
"""

from __future__ import annotations

import copy
import os
import subprocess
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="vibecut-screening-")
os.environ["VIBECUT_CACHE"] = TMP
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fake_shoot as fs  # noqa: E402
from web.backend import screening as sc  # noqa: E402

failures: list[str] = []
PATTERNS = ["testsrc2", "smptebars", "rgbtestsrc", "yuvtestsrc", "pal75bars", "testsrc", "smptehdbars", "pal100bars"]


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def render(name: str, shots: list[tuple[str, float]], extra_s: float = 0.0) -> str:
    """One file: each (pattern, seconds) in turn, a quiet tone under it."""
    out = os.path.join(TMP, name + ".mp4")
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for pat, s in shots:
        cmd += ["-f", "lavfi", "-t", f"{s:.3f}", "-i", f"{pat}=size=320x180:rate=30"]
    total = sum(s for _p, s in shots) + extra_s
    cmd += ["-f", "lavfi", "-t", f"{total:.3f}", "-i", "sine=frequency=220:sample_rate=16000"]
    n = len(shots)
    pad = f",tpad=stop_mode=clone:stop_duration={extra_s}" if extra_s else ""
    cmd += ["-filter_complex", "".join(f"[{k}:v]" for k in range(n)) + f"concat=n={n}:v=1:a=0{pad}[v]",
            "-map", "[v]", "-map", f"{n}:a", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", out]
    subprocess.run(cmd, check=True)
    return out


def board(shots: list[tuple[str, float, float]], music: dict | None = None) -> dict:
    """A board of (clip id, in, out) shots in one part."""
    b = {"axis": "made", "title": "t", "beats": [{"id": "b1", "title": "One", "shots": [
        {"id": f"{c}:0", "start": a, "end": e, **({"key": f"{c}:0~{k}"} if any(x[0] == c for x in shots[:k]) else {})}
        for k, (c, a, e) in enumerate(shots)]}]}
    if music:
        b["music"] = music
    return b


CLIPS = {c["id"]: c for c in [fs.clip(f"c{k}", seconds=20, hour=9 + k) for k in range(8)]}
said = fs.sentence("this is the best coffee here", 2.0)             # 2.0 .. 3.8; "coffee" is 3.2-3.5
CLIPS["talk"] = fs.clip("talk", seconds=20, words=said, voice=[0, 0, .9, .9, 0] + [0] * 15)
# the same shot, but what sits across the cut is a full stop the recogniser gave a time to (2.9 .. 3.6)
CLIPS["dot"] = fs.clip("dot", seconds=20, words=fs.sentence("this is fine", 2.0) + [(".", 2.9, 3.6)], voice=[0, 0, .9, 0, 0] + [0] * 15)


def kinds(rep):
    return [n["kind"] for n in rep["notes"]]


def at(rep, kind):
    return [n["t"] for n in rep["notes"] if n["kind"] == kind]


print("a metronome is heard as one")
even = [(PATTERNS[k], 2.0) for k in range(8)]
varied = [(PATTERNS[k], s) for k, s in enumerate([0.9, 4.5, 1.2, 3.0, 0.8, 2.6, 1.0, 2.0])]
f_even, f_var = render("even", even), render("varied", varied)
b_even = board([(f"c{k}", 1.0, 3.0) for k in range(8)])
b_var = board([(f"c{k}", 1.0, 1.0 + s) for k, (_p, s) in enumerate(varied)])
before = copy.deepcopy(b_even)
r_even, r_var = sc.screen(f_even, b_even, CLIPS, listen=False), sc.screen(f_var, b_var, CLIPS, listen=False)
check("eight shots of 2.0 s: mechanical pacing", "mechanical pacing" in kinds(r_even), str(r_even["stats"]))
check("the same shots at uneven lengths: not", "mechanical pacing" not in kinds(r_var), str(r_var["stats"]))
check("the unevenness is the number built in (0 against > 0.5)", r_even["stats"]["unevenness"] == 0.0 and r_var["stats"]["unevenness"] > 0.5,
      f"{r_even['stats']['unevenness']} / {r_var['stats']['unevenness']}")
check("the file's length is read from the file", abs(r_even["seconds"] - 16.0) < 0.1 and abs(r_var["seconds"] - 16.0) < 0.1)
check("screening changes nothing in the board", b_even == before)
check("neither clean file is said to differ from its plan", "plan and file differ" not in kinds(r_even) + kinds(r_var))

print("the same picture twice in a row")
twice = [(PATTERNS[0], 2.0), (PATTERNS[1], 3.0), (PATTERNS[1], 1.5), (PATTERNS[3], 2.5)]
r_twice = sc.screen(render("twice", twice), board([("c0", 1, 3), ("c1", 1, 4), ("c2", 1, 2.5), ("c3", 1, 3.5)]), CLIPS, listen=False)
check("the repeated pattern is found where its second shot starts (5.0 s)", at(r_twice, "same picture again") == [5.0],
      str(at(r_twice, "same picture again")))
check("different patterns in a row are not (control: the varied file)", "same picture again" not in kinds(r_var), str(kinds(r_var)))

print("an ending that stops against one that ends")
short = [(PATTERNS[0], 2.0), (PATTERNS[1], 3.0), (PATTERNS[2], 0.8)]
held = [(PATTERNS[0], 2.0), (PATTERNS[1], 3.0), (PATTERNS[2], 3.0)]
r_short = sc.screen(render("short", short), board([("c0", 1, 3), ("c1", 1, 4), ("c2", 1, 1.8)]), CLIPS, listen=False)
r_held = sc.screen(render("held", held), board([("c0", 1, 3), ("c1", 1, 4), ("c2", 1, 4.0)]), CLIPS, listen=False)
check("a last shot of 0.8 s is a weak ending, at 5.0 s", at(r_short, "weak ending") == [5.0], str(r_short["notes"]))
check("held 3 s it isn't", "weak ending" not in kinds(r_held))

print("a cut inside a word")
two = [(PATTERNS[0], 2.3), (PATTERNS[1], 3.0)]
f_two = render("two", two)
r_in = sc.screen(f_two, board([("talk", 1.0, 3.3), ("c1", 1, 4)]), CLIPS, listen=False)
two_ok = [(PATTERNS[0], 3.0), (PATTERNS[1], 3.0)]
r_out = sc.screen(render("two_ok", two_ok), board([("talk", 1.0, 4.0), ("c1", 1, 4)]), CLIPS, listen=False)
cut = [n for n in r_in["notes"] if n["kind"] == "interrupted dialogue"]
check("a shot that ends inside “coffee” is interrupted dialogue at that cut (2.3 s)", any(n["t"] == 2.3 and "coffee" in n["text"] for n in cut),
      str(cut))
check("and the sentence it cut off is said, with how much was lost (0.5 s)", any(n["value"] == 0.5 for n in cut), str(cut))
check("ending in the pause after the sentence: nothing", "interrupted dialogue" not in kinds(r_out), str(r_out["notes"]))
r_dot = sc.screen(f_two, board([("dot", 1.0, 3.3), ("c1", 1, 4)]), CLIPS, listen=False)
check("a cut across a full stop the recogniser timed is not a cut inside a word",
      not any("inside the word" in n["text"] for n in r_dot["notes"]), str(r_dot["notes"]))

print("the file against its timeline")
r_long = sc.screen(render("long", held, extra_s=1.0), board([("c0", 1, 3), ("c1", 1, 4), ("c2", 1, 4.0)]), CLIPS, listen=False)
diff = [n for n in r_long["notes"] if n["kind"] == "plan and file differ"]
check("a file a second longer than its timeline is said, with the second", len(diff) == 1 and abs(diff[0]["value"] - 1.0) < 0.1, str(diff))
check("the same shots at the timeline's length: not (control)", "plan and file differ" not in kinds(r_held))

print("music that never moves")
flat = {"track": "trk", "in": 0.0, "gain": 0.5, "original": 1.0, "duck": []}
moves = dict(flat, duck=[[2.0, 5.0, 0.08]])
r_flat = sc.screen(f_even, dict(b_even, music=flat), CLIPS, listen=False)
r_moves = sc.screen(f_even, dict(b_even, music=moves), CLIPS, listen=False)
check("one level under everything is said", "music at one level" in kinds(r_flat), str(r_flat["stats"]))
check("out of the way for 3 s of 16: not, and the seconds are counted", "music at one level" not in kinds(r_moves)
      and r_moves["stats"]["music_out_of_the_way_s"] == 3.0, str(r_moves["stats"]))
check("no music on the board: nothing said about music", "music at one level" not in kinds(r_even)
      and r_even["stats"]["music_out_of_the_way_s"] is None)

print("sound that should lead is in the file, or it is said")
import numpy as np  # noqa: E402
from web.backend import reading  # noqa: E402


def with_sound(name: str, af: str) -> str:
    """Six seconds of one pattern with the given sound."""
    out = os.path.join(TMP, name + ".mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-t", "6", "-i", "testsrc2=size=320x180:rate=30",
                    "-f", "lavfi", "-t", "6", "-i", af, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", out], check=True)
    return out


lv = np.full(200, -50.0, np.float32)                               # the clip as filmed: loud for half of every second
for k in range(20):
    lv[k * 10:k * 10 + 5] = -15.0
CLIPS["beat"] = fs.clip("beat", seconds=20, level=lv)
gated = "sine=frequency=330:sample_rate=16000,volume='if(lt(mod(t,1),0.5),1,0.003)':eval=frame"
b_beat = board([("beat", 0.0, 6.0)])
r_there = sc.screen(with_sound("there", gated), b_beat, CLIPS, listen=False)
r_other = sc.screen(with_sound("other", "sine=frequency=330:sample_rate=16000,tremolo=f=0.37:d=0.9"), b_beat, CLIPS, listen=False)
r_dead = sc.screen(with_sound("dead", "anullsrc=r=16000:cl=mono"), b_beat, CLIPS, listen=False)
check("the file's sound follows the clip's: nothing said (control)", "kept sound missing" not in kinds(r_there), str(r_there["notes"]))
check("another sound in its place is said, at the shot", at(r_other, "kept sound missing") == [0.0], str(r_other["notes"]))
check("silence in its place is said", at(r_dead, "kept sound missing") == [0.0] and "silent" in
      [n for n in r_dead["notes"] if n["kind"] == "kept sound missing"][0]["text"], str(r_dead["notes"]))
under_music = dict(b_beat, music={"track": "trk", "in": 0.0, "gain": 0.5, "duck": []})
check("under music at its own level the question isn't asked (the song is what's heard)",
      "kept sound missing" not in kinds(sc.screen(with_sound("other2", "sine=frequency=330:sample_rate=16000"), under_music, CLIPS,
                                                  listen=False)))

print("the sheets are the file's own frames")
fr, ts = sc.frames(f_var, 1.0)
check("one frame a second of the file, in order", len(ts) == 16 and ts == sorted(ts) and abs(ts[1] - ts[0] - 1.0) < 1e-6, str(ts[:4]))
pages = sc.sheets(f_var, 1.0, marks=r_var["cuts"])
check("and they draw to a JPEG sheet", len(pages) == 1 and pages[0][:2] == b"\xff\xd8", f"{len(pages)} pages")

print("one bounded revision from the notes")
from web.backend import board as bd, timeline as tl  # noqa: E402

CAT = bd.Catalog.from_clips(list(CLIPS.values()))


def after(b, ops):
    out, refused = copy.deepcopy(b), []
    for k, o in enumerate(ops):
        try:
            out, _ = bd.apply(out, o, CAT, None, new_id=lambda k=k: f"x{k}")
        except Exception as e:  # noqa: BLE001
            refused.append(str(e))
    return out, refused


def shots_of(b):
    return [(it["clip_id"], round(it["seq_end"] - it["seq_start"], 2)) for it in tl.layout(b) if it["kind"] == "shot"]


b_twice = board([("c0", 1, 3), ("c1", 1, 4), ("c2", 1, 2.5), ("c3", 1, 3.5)])
ops, said, left = sc.revise(r_twice, b_twice, CLIPS, listen=False)
b2, refused = after(b_twice, ops)
check("the repeated picture's second shot is taken out, and only it", [c for c, _ in shots_of(b2)] == ["c0", "c1", "c3"] and not refused,
      f"{shots_of(b2)} {refused} {said}")
ops0, said0, _ = sc.revise(r_var, b_var, CLIPS, listen=False)
check("a file with nothing to fix gets no ops (control)", not [o for o in ops0 if o["op"] == "drop_shot"], str(said0))
b_short = board([("c0", 1, 3), ("c1", 1, 4), ("c2", 1, 1.8)])
ops, said, _ = sc.revise(r_short, b_short, CLIPS, listen=False)
b2, refused = after(b_short, ops)
check("an ending of 0.8 s is held 2.0 s", shots_of(b2)[-1][1] == sc.END_TO_S and not refused, f"{shots_of(b2)} {refused}")
ops, said, _ = sc.revise(r_held, board([("c0", 1, 3), ("c1", 1, 4), ("c2", 1, 4.0)]), CLIPS, listen=False)
check("an ending held 3 s is left alone (control)", not ops, str(said))
b_in = board([("talk", 1.0, 3.3), ("c1", 1, 4)])
ops, said, left = sc.revise(r_in, b_in, CLIPS, listen=False)
b2, refused = after(b_in, ops)
check("a sentence cut off by 0.5 s is let finish", abs(shots_of(b2)[0][1] - (2.3 + 0.5 + 0.2)) < 0.05 and not refused, f"{shots_of(b2)} {said} {refused}")
many = {"notes": [{"t": float(k), "at": "0:00", "kind": "weak opening", "text": "", "value": None} for k in range(3)]}
ops, said, left = sc.revise(many, b_even, CLIPS, listen=False)
check("a judgment about the whole cut is left for a person, not 'fixed'", not ops and len(left) == 3)
flood = {"notes": [{"t": it["seq_start"], "at": "x", "kind": "same picture again", "text": "", "value": 0.9}
                   for it in tl.layout(b_even) if it["kind"] == "shot"]}
ops, said, left = sc.revise(flood, b_even, CLIPS, listen=False)
n_shots = len(shots_of(b_even))
check("however many notes, at most a quarter of the shots go", 0 < len([o for o in ops if o["op"] == "drop_shot"]) <= n_shots * sc.MAX_DROP_SHARE,
      f"{len(ops)} of {n_shots}")

print()
print("ALL PASS" if not failures else f"{len(failures)} FAILED: " + "; ".join(failures))
sys.exit(1 if failures else 0)
