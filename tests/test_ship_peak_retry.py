"""The shipped file's peak guard measures again after each turn-down (cycle 26).

AAC rings differently at every level, so one turn-down of the measured
overshoot left London's cycle 25 file at +0.2 dBTP (a hard fail). Here the
encoder is a stand-in whose file overshoots by a known amount after each
pass: the guard keeps turning down until the file is under the limit, adds
only the overshoot plus SHIP_MARGIN each time, and gives up after
SHIP_TRIES. Control: a file already under the limit is left alone.

Run: python tests/test_ship_peak_retry.py
"""
import sys
import tempfile
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from web.backend import audiomix as am  # noqa: E402

fails = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def run(peaks):
    """peaks: the file's true peak before the guard, after the dip, then after each turn-down."""
    seq, cuts = list(peaks), []
    am.true_peak = lambda v: seq.pop(0) if seq else -9.0
    am._overshoot = lambda v, limit: []
    am._mux = lambda v, w, total, down: cuts.append(down)
    d = Path(tempfile.mkdtemp(prefix="vc-tp-"))
    with wave.open(str(d / "mix.wav"), "wb") as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(am.SR)
        w.writeframes(np.zeros((am.SR, 2), "<i2").tobytes())
    took = am.ship_peak(d / "v.mp4", d / "mix.wav", 1.0)
    return took, cuts


def main():
    real = (am.true_peak, am._overshoot, am._mux)
    took, cuts = run([-2.0])
    check(took is None and not cuts, "control: under the limit, nothing re-encoded")

    took, cuts = run([0.4, 0.2, -0.7, -1.2])     # dip, one turn-down still over, the next under
    want1 = round(0.2 - am.SHIP_TP + am.SHIP_MARGIN, 2)
    want2 = round(want1 + (-0.7 - am.SHIP_TP) + am.SHIP_MARGIN, 2)
    check(cuts == [0.0, want1, want2], f"measured again and turned down again: {cuts} (want [0, {want1}, {want2}])")
    check(abs(took - want2) < 1e-6, f"reports the whole turn-down ({took})")

    took, cuts = run([0.5] * 20)                  # an encoder that never gets under
    check(len(cuts) == 1 + am.SHIP_TRIES, f"gives up after SHIP_TRIES ({len(cuts) - 1})")
    am.true_peak, am._overshoot, am._mux = real
    print(f"\n{len(fails)} failure(s)" if fails else "\nall passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
