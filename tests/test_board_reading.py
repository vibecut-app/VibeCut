"""A plan read as its file is read (describe.from_board with the clips'
frame-rate reading, cycle 18; KNOWN_ISSUES 25).

The taste pick and the editor pass score a plan, the critic scores the
rendered file. On the London benchmark the plan's motion (the index's one
reading a second) ranked the shots in no relation to the file's, and the
plan missed the cuts inside a montage clip, so the two disagreed by 12
points on the same edit. Here: the same three shots read from the plan and
from a file cut from the same seconds agree on the shots and on which moves
most; with the reading switched off, or missing for one clip, the plan is
read from the index as before.

Run: python tests/test_board_reading.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TMP = tempfile.mkdtemp(prefix="vc-boardread-")
os.environ["VIBECUT_CACHE"] = TMP
os.environ.pop("VIBECUT_FINE", None)

import numpy as np  # noqa: E402

from taste import describe as D  # noqa: E402
from web.backend import board as bd, inner  # noqa: E402

fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def ff(args, out):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args, out], check=True)
    return out


ENC = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30"]
still = ff(["-f", "lavfi", "-i", "rgbtestsrc=s=320x180:r=30:d=4", *ENC], os.path.join(TMP, "still.mp4"))
move = ff(["-f", "lavfi", "-i", "mandelbrot=size=320x180:rate=30", "-t", "4", *ENC], os.path.join(TMP, "move.mp4"))
# a montage: a still picture, then a moving one, cut at 2.0 s
mont = ff(["-f", "lavfi", "-i", "smptehdbars=s=320x180:r=30:d=2",
           "-f", "lavfi", "-i", "mandelbrot=size=320x180:rate=30",
           "-filter_complex", "[1]trim=duration=2,setpts=PTS-STARTPTS[b];[0][b]concat=n=2:v=1[v]",
           "-map", "[v]", *ENC], os.path.join(TMP, "mont.mp4"))


def clip(cid, path, motion):
    # the index's one-a-second motion, given here in the WRONG order on purpose:
    # the still clip reads busy, the moving one calm
    return {"id": cid, "name": f"{cid}.mp4", "duration": 4.0, "path": path,
            "capture_time": "2026-05-02T10:00:00+0900", "gps": None,
            "shots": [{"index": 0, "start": 0.0, "end": 4.0, "thumb": "t.jpg", "best_t": 2.0, "quality": 0.6,
                       "aesthetic": 0.3, "utility": False, "labels": [["sky", 0.9]], "faces": 0, "face_area": 0.0,
                       "embedding": [1.0, 0, 0, 0]}],
            "signals": {"motion": motion, "quality": [0.6] * 4}, "faces": [], "marks": []}


clips = {"stil0001": clip("stil0001", still, [9.0] * 4), "mont0001": clip("mont0001", mont, [5.0] * 4),
         "move0001": clip("move0001", move, [1.0] * 4)}
SPANS = [("stil0001", 0.0, 3.0), ("mont0001", 0.5, 3.5), ("move0001", 0.0, 3.0)]
snap = {"option": "made", "name": "Made", "structure": "", "beats": [
    {"id": "r0", "title": "Day", "detail": "", "shots": [{"id": f"{c}:0", "start": a, "end": b} for c, a, b in SPANS]}]}
cat = bd.Catalog.from_clips(list(clips.values()))
board, _ = bd.apply(None, {"op": "choose_option", "option": "made", "snapshot": snap}, cat, None, lambda: "o1")

# the same seconds as a file, read by the critic's reader
parts = []
for i, (c, a, b) in enumerate(SPANS):
    parts.append(ff(["-ss", f"{a}", "-i", clips[c]["path"], "-t", f"{b - a}", *ENC, "-an"], os.path.join(TMP, f"p{i}.mp4")))
lst = Path(TMP) / "list.txt"
lst.write_text("".join(f"file '{p}'\n" for p in parts))
cut = ff(["-f", "concat", "-safe", "0", "-i", str(lst), *ENC], os.path.join(TMP, "cut.mp4"))
fd, _ = D.from_video(cut, group="long", mac=False, log=lambda *a, **k: None)


def ranks(xs):
    return list(np.argsort(np.argsort(np.asarray(xs, float))))


print("before the clips are read: the index's reading, as before")
d0 = D.from_board(board, clips, cat, "wide")
check(len(d0["shots"]) == 3, f"three shots ({len(d0['shots'])})")
check(d0["shots"][0]["motion"] > d0["shots"][2]["motion"], "the index's (wrong) order: the still clip reads busiest")

print("read closely (inner.warm)")
n = inner.warm(clips, ["stil0001", "mont0001"])
check(n == 2, "two clips read")
d_part = D.from_board(board, clips, cat, "wide")
check(len(d_part["shots"]) == 3 and d_part["shots"][0]["motion"] == d0["shots"][0]["motion"],
      "one clip still unread: the whole plan stays on the index's scale (never two scales in one edit)")
inner.warm(clips)
d1 = D.from_board(board, clips, cat, "wide")
lens = [round(s["d"], 2) for s in d1["shots"]]
check(len(d1["shots"]) == 4, f"the montage plays as its two pieces: four shots ({lens})")
check(abs(d1["shots"][2]["t"] - 4.5) < 0.05, f"  the montage's own cut lands at 4.5 s ({d1['shots'][2]['t']})")
check(abs(sum(s["d"] for s in d1["shots"]) - 9.0) < 0.05, f"  the lengths still add up to the edit ({sum(lens):.2f})")
check(len(d1["joins"]) == 3 and d1["joins"][1]["kind"] == "cut" and abs(d1["joins"][1]["t"] - 4.5) < 0.05,
      f"  a hard cut there ({d1['joins']})")
check(len(fd["shots"]) == 4 and all(abs(a["t"] - b["t"]) < 0.1 for a, b in zip(fd["shots"], d1["shots"])),
      f"the file's reader finds the same four shots ({[s['t'] for s in fd['shots']]} vs {[s['t'] for s in d1['shots']]})")
mp, mf = [s["motion"] for s in d1["shots"]], [s["motion"] for s in fd["shots"]]
check(ranks(mp) == ranks(mf), f"  and the same order of how much each moves (plan {mp}, file {mf})")
check(d1["shots"][0]["motion"] < d1["shots"][3]["motion"], "the still clip now reads calmer than the moving one")

print("a swipe as the file draws it")
# two still, textured pictures joined by a swipe: the slide is movement the file's
# reader sees at the ends of both shots, and it reads one join, not two (cycle 19)
from cutgrammar.media import Media
rng = np.random.default_rng(0)
A = np.repeat(rng.integers(0, 255, (1, 27, 48, 3)), 60, 0).astype(np.uint8)
B = np.repeat(rng.integers(0, 255, (1, 27, 48, 3)), 60, 0).astype(np.uint8)
E = np.concatenate([A[:52], D._blend(A[:16], B[:16], "swipe"), B[:52]]).astype(np.uint8)
md = Media(path="", fps=30.0, duration=len(E) / 30, width=48, height=27, creation_time=None, location=None,
           frames=E, audio=np.zeros(0, np.float32))
js, fades = D.joins_of(md, log=lambda *a, **k: None)
check(1 <= len(js) <= 2 and all(1.7 < x["t"] < 2.3 for x in js), f"  read as a cut inside the move, nowhere else ({js})")
mo, sk = D._motion(md, js, fades)
still = D._mean(mo, sk, 0.1, 1.6, 30) or 0.0
check((D._mean(mo, sk, 1.73, 2.27, 30) or 0) > 5 * max(still, 0.01),
      "  the frames of the move read as movement, the still pictures either side as still")

print("switched off")
os.environ["VIBECUT_FINE"] = "0"
d2 = D.from_board(board, clips, cat, "wide")
check(len(d2["shots"]) == 3 and [s["motion"] for s in d2["shots"]] == [s["motion"] for s in d0["shots"]],
      "VIBECUT_FINE=0: read from the index, as before")
os.environ.pop("VIBECUT_FINE")
check((Path(TMP) / "clips" / "mont0001" / "inner_cuts.json").exists(), "each clip's reading is kept beside its index")

print("FAILED: " + "; ".join(fails) if fails else "all passed")
sys.exit(1 if fails else 0)
