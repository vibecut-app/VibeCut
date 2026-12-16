"""A shot's own position, size and angle in the frame (board `transform`,
CapCut's Transform / Premiere's Motion): the exported picture lands where
the numbers put it, and the default is exactly the old picture.

    python tests/test_transform.py
"""
from __future__ import annotations
import json

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TMP = Path(tempfile.mkdtemp(prefix="vibecut-transform-"))
os.environ["VIBECUT_CACHE"] = str(TMP / "cache")
os.environ["VIBECUT_EXPORTS"] = str(TMP / "out")
os.environ.setdefault("VIBECUT_BED", "0")

from web.backend import board as bd  # noqa: E402
from web.backend import export  # noqa: E402
from web.backend import timeline  # noqa: E402

failures: list[str] = []
W, H = 160, 90   # the frame read back, small


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def shot(cid: str) -> dict:
    return {"id": cid, "name": f"{cid}.MOV", "capture_time": None, "gps": None, "duration": 3.0,
            "shots": [{"index": 0, "start": 0.0, "end": 3.0, "thumb": "shot000.jpg", "best_t": 1.5,
                       "quality": 0.6, "aesthetic": None, "utility": False, "labels": [["x", 0.8]],
                       "faces": 0, "face_area": 0.0, "embedding": [1.0] + [0.0] * 7}]}


def frame(path: str, t: float = 1.5) -> np.ndarray:
    p = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", path, "-frames:v", "1", "-vf", f"scale={W}:{H}",
                        "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.uint8).reshape(H, W).astype(float)


def white_box(g: np.ndarray) -> tuple[float, float, float, float]:
    """Where the white picture is, as shares of the frame: x0, x1, y0, y1."""
    ys, xs = np.nonzero(g > 128)
    return xs.min() / W, (xs.max() + 1) / W, ys.min() / H, (ys.max() + 1) / H


def main() -> int:
    A = TMP / "a.mov"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=white:s=320x180:r=30:d=3",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "3", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "pcm_s16le", str(A)], check=True)
    clips = {"A": {"id": "A", "path": str(A), "duration": 3.0, "width": 320, "height": 180}}
    cat = bd.Catalog.from_clips([shot("A")])
    option = {"key": "o", "name": "One", "summary": "", "beats": [{"title": "All", "detail": "", "shots": [
        {"id": "A:0", "start": 0.0, "end": 3.0}]}]}
    mk = lambda d: {"options": [option]}  # noqa: E731
    s = bd.Session()
    s.add({"kind": "chat", "text": "go", "ops": [], "direction": {"text": "go"}}, cat, mk)
    s.add({"kind": "direct", "text": "pick", "ops": [{"op": "choose_option", "option": "o"}]}, cat, mk)

    def export_now(name: str) -> str:
        job = export.create(timeline.layout(s.board), clips, name, None, want="wide")
        export._run(job)
        assert job.stage == "done", job.error
        return str(job.path)

    print("as filmed")
    g = frame(export_now("plain"))
    check("a white 16:9 clip fills the wide frame", g.mean() > 240, f"{g.mean():.0f}")

    print("half size, moved a quarter of the frame right")
    t = s.add({"kind": "direct", "text": "t", "ops": [{"op": "set_shot", "shot": "A:0", "transform": {"scale": 0.5, "x": 0.25}}]}, cat, mk)
    check("the turn says what moved", any("50% of its size" in x["text"] and "right" in x["text"] for x in t.lines),
          str([x["text"] for x in t.lines]))
    box = white_box(frame(export_now("moved")))
    want = (0.5, 1.0, 0.25, 0.75)
    check("the picture sits at x 0.5–1.0, y 0.25–0.75 of the frame (black around it)",
          all(abs(a - b) <= 0.02 for a, b in zip(box, want)), str([round(v, 3) for v in box]))

    print("turned 90°, at its own size")
    s.toggle(t.id, cat, mk)
    s.add({"kind": "direct", "text": "t", "ops": [{"op": "set_shot", "shot": "A:0", "transform": {"angle": 90}}]}, cat, mk)
    box = white_box(frame(export_now("turned")))
    # turned as it is (CapCut / Premiere): the picture keeps its size, so on its side it is
    # 9/16 of the frame wide and runs past the top and bottom
    w = 9 / 16
    check("on its side at its own size: 9/16 of the frame wide, centred, past top and bottom", abs(box[1] - box[0] - w) <= 0.03 and box[2] <= 0.02 and box[3] >= 0.98
          and abs((box[0] + box[1]) / 2 - 0.5) <= 0.02, str([round(v, 3) for v in box]))

    print("the plain values are no transform at all")
    s.add({"kind": "direct", "text": "t", "ops": [{"op": "set_shot", "shot": "A:0", "transform": {"angle": 0, "scale": 1, "x": 0}}]}, cat, mk)
    e = s.board["beats"][0]["shots"][0]
    check("set back to plain: the field is gone", "transform" not in e or e["transform"] is None, str(e))
    s.add({"kind": "direct", "text": "t", "ops": [{"op": "set_shot", "shot": "A:0", "transform": {"x": 0.3, "scale": 0.5}}]}, cat, mk)
    s.add({"kind": "direct", "text": "Back to as filmed", "ops": [{"op": "set_shot", "shot": "A:0", "transform": None}]}, cat, mk)
    e = s.board["beats"][0]["shots"][0]
    check("Back to as filmed (transform null) takes it off", not e.get("transform"), str(e))
    check("...and History says what changed, not \"No change\"", "No change" not in json.dumps(s.turns[-1].lines), json.dumps(s.turns[-1].lines))
    check("out-of-range numbers are held to the sliders' ends",
          bd._transform({"scale": 9, "x": -3, "angle": 400}) == {"scale": 4.0, "x": -1.0, "angle": 180.0})

    print()
    if failures:
        print(f"{len(failures)} failed: {', '.join(failures)}")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
