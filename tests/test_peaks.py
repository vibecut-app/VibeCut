"""Sound waves on the timeline (peaks.py): a shot's wave is its own sound
where it plays, at its speed and direction; the music's starts at its
in-point. Fixtures: a file silent for 1 s, then loud for 1 s."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vcache-test_peaks"))
os.environ["VIBECUT_BED"] = "0"

from web.backend import peaks  # noqa: E402

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


tmp = Path(tempfile.mkdtemp())
clip = tmp / "quiet-then-loud.wav"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=1",
                "-f", "lavfi", "-i", "sine=f=440:r=48000:d=1", "-filter_complex",
                "[1]volume=6,aformat=channel_layouts=stereo[s];[0][s]concat=n=2:v=0:a=1", str(clip)], check=True)

pk = peaks.of_file(str(clip))
check("one pass gives SRC_RATE slices a second", pk is not None and abs(len(pk) - 2 * peaks.SRC_RATE) <= 2)
check("quiet then loud", pk is not None and pk[:150].max() < 0.01 and pk[250:].min() > 0.5)
check("cached: the second read is the same", (peaks.of_file(str(clip)) == pk).all())

clips = {"c": {"path": str(clip)}}
item = {"key": "c:0", "kind": "shot", "clip_id": "c", "src_start": 0.0, "src_end": 2.0, "seq_start": 0.0, "seq_end": 2.0}
w = peaks.lanes({}, [item], clips, None)["shots"]["c:0"]
n = len(w)
check("a 2 s shot: 2 s of slices", n == 2 * peaks.PER_S)
check("its wave is quiet then loud, where it plays", max(w[: n // 2 - 3]) < 5 and min(w[n // 2 + 3:]) > 100)

back = peaks.lanes({}, [{**item, "reverse": True}], clips, None)["shots"]["c:0"]
check("played backwards: loud first", min(back[: n // 2 - 3]) > 100 and max(back[n // 2 + 3:]) < 5)

fast = peaks.lanes({}, [{**item, "seq_end": 1.0, "speed": 2.0}], clips, None)["shots"]["c:0"]
check("at 2x: the same sound in half the slices", len(fast) == peaks.PER_S and max(fast[:20]) < 5 and min(fast[30:]) > 100)

trimmed = peaks.lanes({}, [{**item, "src_start": 1.0, "seq_end": 1.0}], clips, None)["shots"]["c:0"]
check("trimmed to the loud second: all loud", min(trimmed) > 100)

held = peaks.lanes({}, [{**item, "freeze": True}], clips, None)["shots"]["c:0"]
check("a held frame has no sound", max(held) == 0)

board = {"music": {"in": 1.0}, "sound": {"strips": [{"id": "a1", "shot": "c:0", "start": 0.5, "end": 1.5, "at": 3.0}]}}
lanes = peaks.lanes(board, [item], clips, str(clip))
m = lanes["music"]
check("the music from its in-point: loud from the start", m is not None and len(m) == n and min(m[3:45]) > 100)
check("past the song's end: silence", max(m[n // 2 + 3:]) == 0)
s = lanes["strips"]["a1"]
check("a sound strip: its own seconds", len(s) == peaks.PER_S and max(s[:20]) < 5 and min(s[30:]) > 100)

check("no file: no wave, no error", peaks.of_file(str(tmp / "missing.wav")) is None
      and peaks.lanes({}, [{**item, "clip_id": "x"}], clips, None)["shots"]["c:0"] == [0] * n)

print("all checks passed" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
