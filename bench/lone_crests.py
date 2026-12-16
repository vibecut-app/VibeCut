"""Cycle 39: how the file check's lone-crest rule (rendered.FLAT_NEAR_S) does on
the song library. python bench/lone_crests.py <step>; needs the library in
/tmp/bench/cache/music/library."""
import sys, glob, subprocess, numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cutgrammar import rendered as R, music
def dec(p, sr):
    b = subprocess.run(["ffmpeg","-v","quiet","-t","60","-i",p,"-ac","1","-ar",str(sr),"-f","f32le","-"],capture_output=True).stdout
    return np.frombuffer(b, np.float32)
def counts(x):
    old = R.FLAT_NEAR_S
    kept = len(R._plateaus(x))
    R.FLAT_NEAR_S = -1  # everything alone -> but alone() uses near; set huge to keep all
    R.FLAT_NEAR_S = 1e9
    allp = len(R._plateaus(x))
    R.FLAT_NEAR_S = old
    return kept, allp
rows = []
for p in sorted(glob.glob("/tmp/bench/cache/music/library/*.mp3"))[:: int(sys.argv[1])]:
    x16 = dec(p, 16000)
    if x16.size < 16000: continue
    cr = music.clipped_rate(x16, 16000) or 0
    x = dec(p, 48000); x = x / max(1e-4, np.abs(x).max()) * 0.7
    k, a = counts(x)
    rows.append((cr, k, a, p.split("/")[-1][:40]))
clip = [r for r in rows if r[0] >= 3]; clean = [r for r in rows if r[0] < 3]
for name, g in (("clipped", clip), ("clean", clean)):
    print(name, len(g), "songs; flagged with lone rule:", sum(r[1] > 0 for r in g), " without:", sum(r[2] > 0 for r in g),
          " lone tops dropped total:", sum(r[2]-r[1] for r in g))
for r in sorted(rows, reverse=True)[:6]: print(r)
for r in clean:
    if r[2] > 0: print("clean with tops:", r)
