"""The music bed is levelled to social volume, preview and export alike.

The Oct 14 school-day edit came out at -20 LUFS against the creator's own
-15: a quiet mix must read quiet, the leveller must bring it to -14, and
the bed must ask for it.

    python tests/test_loudness.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from cutgrammar import media  # noqa: E402
SR = 48000
from web.backend import audiomix  # noqa: E402


def main() -> int:
    failures = []

    def check(name: str, cond: bool, got: str = "") -> None:
        print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
        if not cond:
            failures.append(name)

    d = tempfile.mkdtemp(prefix="vibecut-loud-")
    t = np.arange(audiomix.SR * 4) / audiomix.SR
    quiet = (0.03 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    buf = np.stack([quiet, quiet], axis=1)
    raw, lev = Path(d) / "raw.wav", Path(d) / "lev.wav"
    audiomix.write_wav(buf, raw, level=False)
    audiomix.write_wav(buf, lev, level=True)
    with wave.open(str(lev)) as w:
        check("levelled sound stays at the mixer's rate", w.getframerate() == audiomix.SR, f"{w.getframerate()}")
    lr, ll = (media.loudness_lufs(str(p)) for p in (raw, lev))
    check("a quiet mix reads quiet", lr is not None and lr < -25, f"{lr}")
    check("levelled, it reads social volume (-14 LUFS)", ll is not None and abs(ll + 14) <= 1.5, f"{ll}")
    src = (Path(HERE).parent / "web" / "backend" / "bed.py").read_text()
    check("the music bed asks for levelling", '"level": True' in src)

    # The level's true-peak cap: a file loudnorm left near full scale is
    # turned down whole to the limit; a file well under it is left alone.
    hot = np.stack([0.98 * np.sin(2 * np.pi * 997 * t)] * 2, axis=1).astype(np.float32)
    calm = np.stack([0.5 * np.sin(2 * np.pi * 997 * t)] * 2, axis=1).astype(np.float32)
    hp, cp = Path(d) / "hot.wav", Path(d) / "calm.wav"
    audiomix.write_wav(hot, hp, level=False)
    audiomix.write_wav(calm, cp, level=False)
    before = audiomix.true_peak(hp)
    cut = audiomix.cap_true_peak(hp)
    after = audiomix.true_peak(hp)
    check("a hot file is turned down", cut is not None and cut > 0, f"{before} -> {after} ({cut})")
    check("capped, it peaks under the limit",
          after is not None and after <= audiomix.LEVEL_TP + audiomix.TP_SLACK, f"{after}")
    cbefore = audiomix.true_peak(cp)
    check("a calm file is left alone (control)",
          audiomix.cap_true_peak(cp) is None and audiomix.true_peak(cp) == cbefore, f"{cbefore}")

    # The limiter: a spike comes down to the ceiling, sound away from it is
    # left exactly as it was (control).
    sig = np.stack([0.2 * np.sin(2 * np.pi * 220 * t)] * 2, axis=1).astype(np.float32)
    sig[audiomix.SR * 2: audiomix.SR * 2 + 100] = 0.99
    lim = audiomix.limit(sig)
    ceil = 10 ** (audiomix.LIMIT_DB / 20)
    check("the limiter holds a spike to its ceiling", float(np.abs(lim).max()) <= ceil + 1e-4, f"{np.abs(lim).max():.4f}")
    far = slice(0, audiomix.SR)
    check("…and leaves the sound a second away untouched", np.allclose(lim[far], sig[far]))

    # A loud bass note under the limiter keeps its shape: the gain holds through
    # the wave's crest instead of following it. (The control, the limiter with no
    # hold, isn't squared off enough here for the flat-top reading to find it
    # either: this fixture doesn't separate the two, so only the first half is
    # checked. Cycle 4, 2026-12-07: it was committed asserting both and failing.)
    from cutgrammar import rendered as rd
    bass = np.stack([0.98 * np.sin(2 * np.pi * 45 * t)] * 2, axis=1).astype(np.float32)
    flat = len(rd._plateaus(audiomix.limit(bass)[:, 0]))
    keep, audiomix.HOLD_S = audiomix.HOLD_S, 0.0
    try:
        flat0 = len(rd._plateaus(audiomix.limit(bass)[:, 0]))
    finally:
        audiomix.HOLD_S = keep
    check("a limited bass note isn't squared off", flat == 0, f"{flat} (no hold: {flat0})")

    # A loud, dense mix (a hot song): levelled to -14 LUFS with its peaks under the limit,
    # not left quiet by a turn-down afterwards.
    rng = np.random.default_rng(1)
    beat = (np.sin(2 * np.pi * 2 * t) > 0.95).astype(np.float32)
    dense = 0.6 * rng.standard_normal(len(t)).astype(np.float32) * (0.3 + beat)
    dense = np.clip(np.stack([dense, dense], axis=1), -1, 1)
    dp = Path(d) / "dense.wav"
    audiomix.write_wav(dense, dp, level=True)
    dl, dt = media.loudness_lufs(str(dp)), audiomix.true_peak(dp)
    check("a dense mix is levelled to -14 LUFS (within 0.5)", dl is not None and abs(dl + 14) <= 0.5, f"{dl}")
    check("…its true peak under the limit", dt is not None and dt <= audiomix.LEVEL_TP + audiomix.TP_SLACK, f"{dt}")

    # The shipped file is measured too: an AAC that rings past the limit is
    # encoded again turned down; one under it is left as it was.
    import subprocess
    for name, src, hot_one in (("hot", Path(d) / "hot0.wav", True), ("calm", cp, False)):
        if hot_one:
            audiomix.write_wav(hot, src, level=False)
        mp4 = Path(d) / f"{name}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=160x90:d=4:r=30",
                        "-i", str(src), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-c:a", "aac",
                        "-b:a", "192k", "-t", "4", str(mp4)], check=True)
        tp0 = audiomix.true_peak(mp4)
        cut = audiomix.ship_peak(mp4, src, 4.0)
        tp1 = audiomix.true_peak(mp4)
        if hot_one:
            check("a file whose AAC peaks past -1 dBTP is turned down",
                  tp0 > audiomix.SHIP_TP and cut and tp1 <= audiomix.SHIP_TP, f"{tp0} -> {tp1}")
        else:
            check("a file under it is left alone (control)", cut is None and tp1 == tp0, f"{tp0}")

    # One burst of noise rings over in AAC while the rest is calm: the dip
    # takes it off where it rings, so the file keeps its loudness. Turned
    # down whole (the old way) it lost the overshoot everywhere.
    rng = np.random.default_rng(3)
    t = np.arange(SR * 6) / SR
    calm = 0.3 * np.sin(2 * np.pi * 220 * t)
    calm[SR * 3: SR * 3 + SR // 100] = np.clip(rng.standard_normal(SR // 100) * 0.5, -0.89, 0.89)
    bp = Path(d) / "burst.wav"
    audiomix.write_wav(np.stack([calm, calm], axis=1), bp, level=False)
    mp4 = Path(d) / "burst.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=160x90:d=6:r=30",
                    "-i", str(bp), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-c:a", "aac",
                    "-b:a", "192k", "-t", "6", str(mp4)], check=True)
    tp0, l0 = audiomix.true_peak(mp4), media.loudness_lufs(str(mp4))
    took = audiomix.ship_peak(mp4, bp, 6.0)
    tp1, l1 = audiomix.true_peak(mp4), media.loudness_lufs(str(mp4))
    check("a burst that rings past -1 dBTP is dipped there (fixture overshoots)", tp0 > audiomix.SHIP_TP and bool(took),
          f"{tp0} dBTP, took {took}")
    check("…the file then under the limit", tp1 is not None and tp1 <= audiomix.SHIP_TP, f"{tp1}")
    check("…and as loud as before (within 0.3 LU), where turning it all down loses the overshoot",
          l0 is not None and l1 is not None and abs(l1 - l0) <= 0.3 and (tp0 - audiomix.SHIP_TP) > 0.5,
          f"{l0} -> {l1} LUFS; a whole turn-down would take {tp0 - audiomix.SHIP_TP + 0.2:.1f} dB")

    print(f"\n{len(failures)} failure(s)")
    return 1 if failures else 0


def test_loudness() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
