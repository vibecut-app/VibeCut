"""A loud place is turned down to the rest of the edit (cycle 22).

Phone clips of one day differ by 30 dB and more in their own sound; with
the music at one level a loud street buried the song (KNOWN_ISSUES 26).
vlog.place_levels turns a shot's own sound down to the edit's middle place
sound + PLACE_OVER_DB, never up, and leaves a talking shot as filmed.
Here: four clips of noise at known levels, one 20 dB louder. The loud one
gets the gain that brings it to the cap (within 0.5 dB); the others get
nothing; the same clip marked as talking keeps its sound; an edit whose
shots are all alike (control) gets nothing.

Run: python tests/test_place_levels.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TMP = Path(tempfile.mkdtemp(prefix="vc-place-"))
os.environ["VIBECUT_CACHE"] = str(TMP / "cache")

import numpy as np  # noqa: E402

from web.backend import vlog  # noqa: E402

fails = []


def check(ok, what):
    print(("  PASS  " if ok else "  FAIL  ") + what)
    if not ok:
        fails.append(what)


def clip(name: str, db: float, seconds: float = 4.0) -> str:
    sr = 48000
    rng = np.random.default_rng(len(name))
    x = rng.standard_normal(int(seconds * sr)).astype(np.float32)
    x *= 10 ** (db / 20) / np.sqrt(np.mean(x ** 2))
    p = TMP / f"{name}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", str(p)],
                   input=x.tobytes(), check=True)
    return str(p)


def board_of(ids: list[str]) -> dict:
    return {"beats": [{"id": "r1", "title": "day", "shots": [{"id": f"{c}:0", "start": 0.5, "end": 3.0} for c in ids]}]}


def main() -> int:
    levels = {"a": -30.0, "b": -28.0, "c": -32.0, "d": -29.0, "street": -9.0}
    clips = {k: {"path": clip(k, v)} for k, v in levels.items()}
    b = board_of(list(levels))
    ops = vlog.place_levels(b, clips, set())
    print(ops)
    got = {o["shot"]: o["gain"] for o in ops}
    check(set(got) == {"street:0"}, "only the loud shot is turned down")
    cap = float(np.median(list(levels.values()))) + vlog.PLACE_OVER_DB
    if "street:0" in got:
        after = levels["street"] + 20 * np.log10(got["street:0"])
        want = max(cap, levels["street"] + 20 * np.log10(vlog.PLACE_MIN_GAIN))
        check(abs(after - want) < 0.5, f"to the cap or the floor: {after:.1f} dB (want {want:.1f})")
        check(got["street:0"] >= vlog.PLACE_MIN_GAIN, "never under PLACE_MIN_GAIN")
    mild = dict(clips, cafe={"path": clip("cafe", -22.0)})
    gm = {o["shot"]: o["gain"] for o in vlog.place_levels(board_of(["a", "b", "c", "d", "cafe"]), mild, set())}
    cap2 = float(np.median([-30, -28, -32, -29, -22])) + vlog.PLACE_OVER_DB
    check("cafe:0" in gm and abs(-22.0 + 20 * np.log10(gm["cafe:0"]) - cap2) < 0.5,
          f"a shot a little loud comes down to the cap ({cap2:.1f} dB), not the floor")
    check(not vlog.place_levels(b, clips, {"street:0"}), "someone talking keeps the sound as filmed")
    even = {k: {"path": clip(k + "e", -25.0)} for k in "abcd"}
    check(not vlog.place_levels(board_of(list("abcd")), even, set()), "control: shots alike, nothing changes")
    check(not vlog.place_levels(board_of(["a", "street"]), clips, set()), "too few shots to have a middle: nothing")
    print(f"\n{len(fails)} failure(s)" if fails else "\nall passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
