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


def run(peaks, overs=()):
    """peaks: the file's true peak before the guard, after the dip, then after each
    further dip or turn-down; overs: what _overshoot finds each time it is asked."""
    seq, cuts, ov = list(peaks), [], [list(o) for o in overs]
    am.true_peak = lambda v: seq.pop(0) if seq else -9.0
    am._overshoot = lambda v, limit: ov.pop(0) if ov else []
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
    # cycle 33: the first dip moved the AAC's ringing to a new spot (+1.1 dBTP on the
    # dark clips' vertical vlog) and the whole file went 2.15 dB down; now the new
    # spot is dipped too and the rest keeps its level
    took, cuts = run([0.6, 1.1, -1.3], overs=[[(682, 1.6), (460, 0.59)], [(300, 2.0)]])
    check(cuts == [0.0, 0.0], f"a spike that moves is dipped again, nothing turned down whole: {cuts}")
    check(abs(took - 2.3) < 1e-6, f"reports the deepest dip ({took})")
    took, cuts = run([0.6, 1.1, 0.4, 0.3, 0.2, -1.5], overs=[[(1, 1.0)], [(2, 1.0)], [(3, 1.0)], [(4, 1.0)]])
    check(cuts[:1 + am.SHIP_DIP_TRIES] == [0.0] * (1 + am.SHIP_DIP_TRIES) and len(cuts) == 2 + am.SHIP_DIP_TRIES
          and cuts[-1] > 0, f"dips at most SHIP_DIP_TRIES more times, then turns down whole: {cuts}")
    am.true_peak, am._overshoot, am._mux = real
    print(f"\n{len(fails)} failure(s)" if fails else "\nall passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
