"""The benchmark's "music heard" gate counts only where the music should play (cycle 21).

bench.e2e.music_heard correlates the chosen song with the file's sound in
2 s windows. A vlog steps the music out under someone talking to the lens
(vlog.talk_out, a dip to 0.05), so those windows don't hear it by design;
the gate leaves a window out when more than half of it sits in such a dip.
Here: a song mixed into a file with a 6 s stretch stepped out. Declared as a
step-out, every window that should hear it does; undeclared (control), the
same file reads lower; a file with no song in it fails either way.

Run: python tests/test_music_heard.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from bench import e2e  # noqa: E402

fails = []


def check(ok, what):
    print(("  PASS  " if ok else "  FAIL  ") + what)
    if not ok:
        fails.append(what)


def wav(path: Path, x: np.ndarray, sr: int) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
                    str(path)], input=x.astype(np.float32).tobytes(), check=True)


def main() -> int:
    sr = 48000
    T = 30.0
    rng = np.random.default_rng(3)
    t = np.arange(int(T * sr)) / sr
    song = 0.3 * np.sin(2 * np.pi * 220 * t) * (1 + 0.5 * np.sin(2 * np.pi * 2 * t)) + 0.05 * rng.standard_normal(t.size)
    room = 0.2 * rng.standard_normal(t.size)            # the clips' own sound, unrelated to the song
    gain = np.ones(t.size)
    gain[(t >= 10.0) & (t < 16.0)] = 0.05               # stepped out under talk
    mix = 0.5 * song * gain + 0.4 * room
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        wav(d / "song.wav", song, sr)
        wav(d / "mix.wav", mix, sr)
        wav(d / "none.wav", 0.4 * room, sr)
        spec = {"path": str(d / "song.wav"), "in": 0.0, "duck": [[10.0, 16.0, 0.05]]}
        bare = {**spec, "duck": []}
        a = e2e.music_heard(str(d / "mix.wav"), spec, T)
        b = e2e.music_heard(str(d / "mix.wav"), bare, T)
        c = e2e.music_heard(str(d / "none.wav"), spec, T)
        print(a, b, c, sep="\n")
        check(a["heard_share"] < 0.85, "the raw share misses the stepped-out stretch")
        check(a["heard_where_meant"] == 1.0, "declared step-out: heard everywhere it should play")
        check(b["heard_where_meant"] < a["heard_where_meant"], "undeclared (control): the same file reads lower")
        check(c["heard_where_meant"] < 0.2, "a file without the song still fails")
    print(f"\n{len(fails)} failure(s)" if fails else "\nall passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
