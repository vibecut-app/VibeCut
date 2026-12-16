"""A song mastered into hard clipping goes under the edit mended
(KNOWN_ISSUES 4, cycle 38).

The same song, clean and hard-clipped at 60% of its peak: the clipped copy
has cut-off tops, the mended one has none and sits closer to the clean wave
than the clipped one did; the clean song comes back exactly as it was. Then
the same through `audiomix.song`, the path the mixer reads music by: a
clipped song file is mended, a clean one is the plain decode.

    python tests/test_declip.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-declip-")

import numpy as np  # noqa: E402

from cutgrammar import music  # noqa: E402
from web.backend import audiomix  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str) -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}: {got}")
    if not cond:
        failures.append(name)


def tune(sr: int, secs: float = 20.0) -> np.ndarray:
    t = np.arange(int(sr * secs)) / sr
    x = (0.5 * np.sin(2 * np.pi * 220 * t) + 0.3 * np.sin(2 * np.pi * 330 * t + 1)
         + 0.2 * np.sin(2 * np.pi * 550 * t + 2)) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.5 * t) ** 2)
    return (x * 0.9).astype(np.float32)


def main() -> int:
    sr = 48000
    x = tune(sr)
    pk = float(np.abs(x).max())
    c = np.clip(x, -0.6 * pk, 0.6 * pk)
    d, n = music.declip(c, sr)
    e_clip = float(np.sqrt(((c - x) ** 2).mean()))
    e_mend = float(np.sqrt(((d - x) ** 2).mean()))
    r_clip, r_mend = music.clipped_rate(c, sr), music.clipped_rate(d, sr)
    check("the clipped song has cut-off tops, the mended one none", r_clip > 1000 and r_mend == 0.0,
          f"{r_clip} -> {r_mend} a minute, {n} mended")
    check("the mended wave is at least twice as close to the clean one as the clipped", e_mend * 2 <= e_clip,
          f"error {e_clip:.4f} -> {e_mend:.4f}")
    same, n0 = music.declip(x, sr)
    check("a clean song comes back exactly as it was", n0 == 0 and np.array_equal(same, x), f"{n0} mended")
    st = np.stack([c, c * 0.8], axis=1)
    ds, ns = music.declip(st, sr)
    check("each channel of a stereo song is mended", ns >= 2 * n * 0.9 and music.clipped_rate(ds[:, 1], sr) == 0.0,
          f"{ns} mended")

    tmp = Path(tempfile.mkdtemp())
    for name, y in (("clean", x), ("clipped", c)):
        raw = np.stack([y, y], axis=1).astype("<f4").tobytes()
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-",
                        "-c:a", "pcm_s16le", str(tmp / f"{name}.wav")], input=raw, check=True)
    plain = np.asarray(audiomix.decode(str(tmp / "clipped.wav")))
    got = np.asarray(audiomix.song(str(tmp / "clipped.wav")))
    check("the mixer's song is the mended one for a clipped file",
          got.shape == plain.shape and music.clipped_rate(got[:, 0], sr) < 1 and music.clipped_rate(plain[:, 0], sr) > 1000,
          f"{music.clipped_rate(plain[:, 0], sr)} -> {music.clipped_rate(got[:, 0], sr)}")
    again = np.asarray(audiomix.song(str(tmp / "clipped.wav")))
    check("...and read from the cache the second time", np.array_equal(again, got), "same samples")
    cl = str(tmp / "clean.wav")
    check("a clean file is the plain decode", np.array_equal(np.asarray(audiomix.song(cl)), np.asarray(audiomix.decode(cl))),
          "same samples")

    print(f"\n{len(failures)} FAILED: {', '.join(failures)}" if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
