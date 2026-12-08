"""Cut-off tops vs the rounded crests of a loud, clean mix (rendered._plateaus).

Bench 2026-12-07: once the mix was levelled to -14 LUFS by gain and a
limiter, the file check called bass crests with a little treble on them
"cut off flat" (56 a minute on a clean song). The same synthetic music
three ways through AAC: quiet and clean (control), levelled and limited
(clean, loud), and clipped (cut-off tops): only the last has flat tops.

    python tests/test_flat_tops.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from cutgrammar import rendered as rd  # noqa: E402
from web.backend import audiomix  # noqa: E402

SR = 48000
failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def through_aac(x: np.ndarray, d: Path, name: str) -> np.ndarray:
    p = d / f"{name}.wav"
    with wave.open(str(p), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    m = d / f"{name}.m4a"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(p), "-c:a", "aac", "-b:a", "192k", str(m)], check=True)
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(m), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, np.float32).reshape(-1, 2)[:, 0]


def music(seconds: float = 20.0) -> np.ndarray:
    """Bass notes with a kick, chords and a bright line on top: compound waves."""
    rng = np.random.default_rng(7)
    t = np.arange(int(SR * seconds)) / SR
    bass = np.zeros_like(t)
    for k, f in enumerate([55, 65.4, 49, 73.4] * int(seconds)):
        a = k * 0.5
        m = (t >= a) & (t < a + 0.5)
        bass[m] = np.sin(2 * np.pi * f * (t[m] - a)) * np.exp(-(t[m] - a) / 0.35)
    kick = np.sin(2 * np.pi * 50 * t) * np.exp(-((t % 0.5) / 0.06))
    chords = sum(0.15 * np.sin(2 * np.pi * f * t) for f in (220, 277, 330))
    lead = 0.12 * np.sin(2 * np.pi * 880 * t + 2 * np.sin(2 * np.pi * 3 * t))
    x = 0.45 * bass + 0.35 * kick + chords + lead + 0.01 * rng.standard_normal(len(t))
    return np.stack([x, x], axis=1).astype(np.float32) * 0.5


def main() -> int:
    d = Path(tempfile.mkdtemp(prefix="vibecut-flat-"))
    x = music()
    quiet = through_aac(x * 0.5, d, "quiet")
    loud = through_aac(audiomix.level_buf(x, d), d, "loud")
    clipped = through_aac(np.clip(x * 4, -1, 1), d, "clipped")
    down = through_aac(np.clip(x * 4, -1, 1) * 0.7, d, "down")   # a clipped recording, levelled down after
    n = {k: len(rd._plateaus(v)) for k, v in (("quiet", quiet), ("loud", loud), ("clipped", clipped), ("down", down))}
    print("   ", n, "loudest sample of the levelled mix:", round(float(np.abs(loud).max()), 3))
    check("a quiet clean mix has no cut-off tops (control)", n["quiet"] == 0)
    check("the same music levelled and limited has none either", n["loud"] == 0, str(n["loud"]))
    check("the same music clipped has many", n["clipped"] >= 20, str(n["clipped"]))
    check("clipped, then turned down under FLAT_HIGH: still many", n["down"] >= 20, str(n["down"]))
    # one level crest on its own under FLAT_HIGH (the bench's false note): not called
    lone = loud.copy()
    lone[SR * 5: SR * 5 + 13] = -0.66
    lone[SR * 5 - 8: SR * 5] = np.linspace(-0.52, -0.64, 8)
    lone[SR * 5 + 13: SR * 5 + 21] = np.linspace(-0.64, -0.52, 8)
    check("a lone level crest under FLAT_HIGH is not called cut off", len(rd._plateaus(lone)) == n["loud"],
          f"{len(rd._plateaus(lone))} vs {n['loud']}")
    print(f"\n{len(failures)} failure(s)")
    return 1 if failures else 0


def test_flat_tops() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
