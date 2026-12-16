"""A byte copy of a clip is left out of the rough cut, talking or not (cycle 40).

The hard case "repeated" (bench/cases.py), cut wide with the scene grammar,
showed a copy beside its original: with no Vision, the level-only talk
reading called the copy a retake and kept it. Discrimination: the same two
talking clips are a copy when their files are the same bytes (one left out)
and a retake when they aren't (both kept, the second flagged)."""
from __future__ import annotations

import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from cutgrammar.signals import ClipSignals  # noqa: E402
from web.backend import cut  # noqa: E402

N = 8


def _rec(cid: str, name: str, path: str) -> dict:
    sig = ClipSignals(duration=float(N), quality=[0.7] * N, sharpness=[0.8] * N, luma=[120.0] * N,
                      contrast=[0.8] * N, motion=[2.0] * N, subject=[0.8] * N, edge=[0.0] * N,
                      speech=[0.9] * N, voiced=[[0.0, float(N)]], thumb=[0.5] * 144)
    return {"id": cid, "name": name, "path": path, "duration": float(N), "capture_time": "2026-12-01T10:00:00",
            "signals": sig.to_json(), "shots": [{"index": 0, "start": 0.0, "end": float(N), "quality": 0.7}]}


def main() -> int:
    d = tempfile.mkdtemp(prefix="vc-copies-")
    try:
        a = os.path.join(d, "IMG_1.mov")
        with open(a, "wb") as f:
            f.write(os.urandom(3 << 20))
        copy = os.path.join(d, "IMG_1 2.mov")
        shutil.copyfile(a, copy)
        other = os.path.join(d, "IMG_2.mov")      # another take: same size, other bytes
        with open(other, "wb") as f:
            f.write(os.urandom(3 << 20))

        assert cut._digest(a) == cut._digest(copy) != "", "a byte copy has the original's digest"
        assert cut._digest(a) != cut._digest(other), "another file of the same size doesn't"
        assert cut._digest(os.path.join(d, "missing.mov")) == "" and cut._digest(None) == ""

        ids = cut.compute({"c1": _rec("c1", "IMG_1.mov", a), "c2": _rec("c2", "IMG_1 2.mov", copy)}, ask=False).clips
        assert not ids["c1"]["rejected"], ids["c1"]
        assert ids["c2"]["rejected"] and ids["c2"]["code"] == "copy", ids["c2"]
        assert "IMG_1.mov" in ids["c2"]["en"], ids["c2"]

        # control: the same readings, different bytes = a retake of talk, kept
        ids = cut.compute({"c1": _rec("c1", "IMG_1.mov", a), "c3": _rec("c3", "IMG_2.mov", other)}, ask=False).clips
        assert not ids["c1"]["rejected"] and not ids["c3"]["rejected"], ids
        assert any(fl.get("code") == "retake" for fl in ids["c3"].get("flags", [])), ids["c3"]
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print("ok: a byte copy is left out as a copy; another take of the same talk stays")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
