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

    print(f"\n{len(failures)} failure(s)")
    return 1 if failures else 0


def test_loudness() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
