"""A song shorter than the video still covers it, on the beat.

Before 2026-12-06 the pickers (remix.rank_from) refused every track shorter
than the video, so with only short songs to hand -- the composed pack's
~20 s songs whenever the free catalogues can't be reached -- a Make came out
silent, and a song that ran out mid-video stopped dead. Now a song with a
steady beat is carried on by repeating a stretch of it cut on bar lines
(audiomix.extend), and a song that plays straight through still wins.

1. rank_from picks a 30 s song for a 60 s edit (it returned nothing).
2. Given a 30 s and a 120 s song of the same kind, it picks the 120 s one.
3. extend() returns the whole length, and every click of the looped
   stretch still sits on the song's beat grid (the discrimination: a loop
   cut off the bar line, as without the grid, puts clicks off the grid).
4. The seam has no jump in level (no click, no gap).

    python tests/test_music_cover.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-cover-"))
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cutgrammar import music as mu  # noqa: E402
from web.backend import audiomix, remix  # noqa: E402

failures: list[str] = []
BPM = 120.0


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def clicks(path: Path, seconds: float) -> None:
    beat = 60.0 / BPM
    expr = f"0.6*exp(-60*mod(t\\,{beat:.6f}))*sin(2*PI*880*t)+0.15*sin(2*PI*220*t)"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc={expr}:s=48000:d={seconds}",
                    "-ac", "2", str(path)], check=True)


def onsets(buf: np.ndarray) -> np.ndarray:
    """Seconds where a click starts (level jumps up)."""
    x = np.abs(buf[:, 0])
    hop = 48
    env = np.array([x[i:i + hop].max() for i in range(0, len(x) - hop, hop)])
    up = np.where((env[1:] > 0.4) & (env[:-1] <= 0.4))[0]
    return (up + 1) * hop / audiomix.SR


def main() -> int:
    d = Path(tempfile.mkdtemp(prefix="cover-songs-"))
    short, long_ = d / "short.wav", d / "long.wav"
    clicks(short, 30.0)
    clicks(long_, 120.0)
    tracks = mu.LocalFolderSource(str(d)).list()
    by = {Path(t.path).name: t for t in tracks}
    ts = by["short.wav"]
    print(f"read: short {ts.duration:.1f} s at {ts.bpm} BPM, phase {(ts.meta.get('tempo') or {}).get('phase')}")
    fp = {"bpm": (100.0, 140.0), "energy": None}

    print("picking")
    got = remix.rank_from([ts], fp, 64.0, 2.0)
    check("a 30 s song is picked for a 60 s edit", len(got) == 1 and got[0]["looped"], str([(g['track'].title, g['looped']) for g in got]))
    both = remix.rank_from([ts, by["long.wav"]], fp, 64.0, 2.0)
    check("a song that plays through wins over a looped one", bool(both) and Path(both[0]["track"].path).name == "long.wav",
          str([Path(g['track'].path).name for g in both]))

    print("carrying it on")
    track = audiomix.decode(str(short))
    grid = remix.grid_of(got[0])
    n = 70 * audiomix.SR
    i0 = int(got[0]["in"] * audiomix.SR)
    out = audiomix.extend(track, i0, n, grid)
    check("covers the whole 70 s", len(out) == n, f"{len(out) / audiomix.SR:.2f} s")
    beat = 60.0 / BPM
    on = onsets(out) + i0 / audiomix.SR          # in track time
    ph = grid["phase"]
    err = np.abs(((on - ph) / beat - np.round((on - ph) / beat)) * beat)
    late = err[on - i0 / audiomix.SR > (len(track) - i0) / audiomix.SR]   # only clicks after the song ran out
    check("every click after the song ran out is on its beat (< 10 ms)", late.size > 20 and float(late.max()) < 0.010,
          f"{late.size} clicks, worst {1000 * float(late.max()) if late.size else -1:.1f} ms")
    off = audiomix.extend(track, i0, n, {"bpm": BPM * 1.07, "phase": grid["phase"]})   # a loop cut off the bar line
    on2 = onsets(off) + i0 / audiomix.SR
    err2 = np.abs(((on2 - ph) / beat - np.round((on2 - ph) / beat)) * beat)
    late2 = err2[on2 - i0 / audiomix.SR > (len(track) - i0) / audiomix.SR]
    check("control: a loop off the bar line puts clicks off the beat", late2.size > 0 and float(late2.max()) > 0.03,
          f"worst {1000 * float(late2.max()):.1f} ms")
    rms = np.sqrt(np.convolve(out[:, 0] ** 2, np.ones(4800) / 4800, mode="valid"))
    body = rms[int(3 * audiomix.SR):]
    check("no gap: level never falls under half its median", float(body.min()) > 0.5 * float(np.median(body)),
          f"min {body.min():.3f} vs median {np.median(body):.3f}")

    print("a master cut off flat")
    sr = 16000
    tt = np.arange(sr * 10) / sr
    clean = mu.clipped_rate(0.8 * np.sin(2 * np.pi * 60 * tt), sr)
    hard = mu.clipped_rate(np.clip(1.6 * np.sin(2 * np.pi * 220 * tt), -1, 1), sr)
    check("a deep clean tone reads as no clipping, the same tone driven into clipping as plenty",
          clean == 0.0 and hard > 1000, f"{clean} vs {hard}")
    import copy
    bad = copy.deepcopy(by["long.wav"])
    bad.meta = {**bad.meta, "clipped": 500.0}
    ok = copy.deepcopy(by["long.wav"])
    ok.meta = {**ok.meta}
    ok.path = ok.path.replace("long.wav", "long2.wav")
    import shutil
    shutil.copy(long_, d / "long2.wav")
    picked = remix.rank_from([bad, ok], fp, 64.0, 2.0)
    check("of two equal songs, the clipped master is left out", [Path(g["track"].path).name for g in picked] == ["long2.wav"],
          str([Path(g["track"].path).name for g in picked]))

    print("\nall checks passed" if not failures else f"\n{len(failures)} failed: {', '.join(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
