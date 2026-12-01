"""A crop with no face to keep still isn't left in the middle.

2026-11-29, sarah, on her London Live Photos turned wide: "now it's just
randomly cut in the middle and not so pretty". A vertical picture shows a
third of its height in a wide frame; the middle of a walk filmed from behind
is the hips, and the middle of a street can be half sky. Each case differs
from its control in one respect:

- someone seen from behind (a body box, no face): the window keeps the head
  and shoulders, the head BACK_HEAD_AT down; the middle window (control) cuts
  the head off. A person under MIN_BODY of the picture is scenery; a shot
  turned by hand isn't aimed; mirrored, the point flips;
- nobody in it: the window goes to the part with detail (texture at the top
  -> the top; at the bottom -> the bottom); the same picture evenly
  textured (control) keeps the middle; a plain one too;
- faces win over bodies, bodies over detail (`place`);
- a wide Make (make.fill_ops) aims a detail shot and leaves an even one in
  the middle; the export renders the window where the point says.

Needs ffmpeg. Takes ~10 s.

    python tests/test_aim_nobody.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TMP = Path(tempfile.mkdtemp(prefix="vibecut-aimnobody-"))
os.environ["VIBECUT_EXPORTS"] = str(TMP / "out")
os.environ.setdefault("VIBECUT_CACHE", str(TMP / "cache"))
os.environ.setdefault("VIBECUT_BED", "0")

from web.backend import aim, export, make, select as sel  # noqa: E402
from web.backend.indexer import clip_dir  # noqa: E402

failures: list[str] = []
WIN = (1.0, (9 / 16) ** 2)     # a vertical 9:16 picture filling a 16:9 frame: all its width, 0.316 of its height


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def window_top(p: tuple[float, float] | None) -> float:
    """The window's top (share of the picture) export._fit puts for a point, clamped as it clamps."""
    y = 0.5 if p is None else p[1]
    top = y - aim.HEAD_AT * WIN[1] if p is not None else (1 - WIN[1]) / 2
    return min(max(top, 0.0), 1 - WIN[1])


def bodies() -> None:
    print("someone seen from behind")
    c = {"samples": {"times": [0.0, 1.0, 2.0]}}
    it = {"src_start": 0.0, "src_end": 2.0}
    person = [0.4, 0.05, 0.2, 0.75]                 # bottom-left origin: top of the head at 0.2 down, feet at 0.95
    top, head = 0.2, 0.2 + aim.BODY_HEAD * 0.75
    p = aim.from_bodies(it, c, [[person]] * 3, WIN)
    t = window_top(p)
    check("the head is inside the window", p is not None and t <= top and head < t + WIN[1], f"{p} top {t:.3f}")
    check("…at about BACK_HEAD_AT down it", p is not None and abs((head - t) / WIN[1] - aim.BACK_HEAD_AT) < 0.05 or t == 0.0,
          f"{(head - t) / WIN[1]:.3f}")
    mid = window_top(None)
    check("control: the middle window cuts the head off", mid > top, f"middle top {mid:.3f} vs head top {top}")
    check("…and centred across on the person", p is not None and abs(p[0] - 0.5) < 1e-6, str(p))
    check("a tiny person is scenery, not the subject", aim.from_bodies(it, c, [[[0.4, 0.4, 0.03, 0.1]]] * 3, WIN) is None)
    c4 = {"samples": {"times": [0.0, 1.0, 2.0, 3.0]}}
    check("seen on too few samples: no subject", aim.from_bodies({"src_start": 0.0, "src_end": 3.0}, c4, [[person], [], [], []], WIN) is None)
    check("a shot turned by hand isn't aimed by bodies", aim.from_bodies({**it, "rotate": 90}, c, [[person]] * 3, WIN) is None)
    side = [0.1, 0.05, 0.2, 0.75]
    a = aim.from_bodies({**it}, c, [[side]] * 3, (0.5, 1.0))
    b = aim.from_bodies({**it, "mirror": True}, c, [[side]] * 3, (0.5, 1.0))
    check("mirrored, the point flips across", a is not None and b is not None and abs(a[0] + b[0] - 1) < 1e-6, f"{a} {b}")
    face = [[0.45, 0.6, 0.1, 0.08]]
    got = aim.place(it, c, [face] * 3, [[person]] * 3, WIN)
    check("a face wins over a body", got == aim.aim(it, c, [face] * 3, WIN), f"{got}")


def picture(cid: str, w: int, h: int, where: str) -> dict:
    """A clip whose index samples are plain grey with texture `where`
    (top / bottom / all / none). The clip file is a still of the same."""
    d = clip_dir(cid)
    (d / "samples").mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1)
    img = np.full((h, w, 3), 128, np.uint8)
    band = {"top": slice(0, int(0.3 * h)), "bottom": slice(int(0.7 * h), h), "all": slice(0, h), "none": slice(0, 0)}[where]
    img[band] = rng.integers(0, 255, img[band].shape, dtype=np.uint8)
    files = []
    for i in range(3):
        f = f"samples/{i:04d}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-i", "-",
                        "-q:v", "3", str(d / f)], input=img.tobytes(), check=True)
        files.append(f)
    path = TMP / f"{cid}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", str(d / files[0]), "-t", "3", "-r", "30",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)], check=True)
    return {"id": cid, "path": str(path), "width": w, "height": h, "duration": 3.0,
            "samples": {"times": [0.0, 1.0, 2.0], "files": files}}


def detail() -> dict:
    print("nobody in it: where the detail is")
    clips = {k: picture(k, 360, 640, k) for k in ("top", "bottom", "all", "none")}
    it = {"src_start": 0.0, "src_end": 3.0}
    tp = aim.from_detail(it, clips["top"], WIN)
    bt = aim.from_detail(it, clips["bottom"], WIN)
    check("detail at the top: the window goes up", tp is not None and window_top(tp) < 0.05, f"{tp} top {window_top(tp):.3f}")
    check("detail at the bottom: the window goes down", bt is not None and window_top(bt) > 1 - WIN[1] - 0.05,
          f"{bt} top {window_top(bt):.3f}")
    check("control: evenly textured keeps the middle", aim.from_detail(it, clips["all"], WIN) is None)
    check("…and a plain picture too", aim.from_detail(it, clips["none"], WIN) is None)
    check("no samples on disk: the middle", aim.from_detail(it, {**clips["top"], "id": "missing"}, WIN) is None)
    check("bodies win over detail", aim.place(it, clips["top"], None, [[[0.4, 0.05, 0.2, 0.75]]] * 3, WIN)
          == aim.from_bodies(it, clips["top"], [[[0.4, 0.05, 0.2, 0.75]]] * 3, WIN))
    return clips


def pick(cid: str) -> sel.Pick:
    shot = SimpleNamespace(id=f"{cid}:0", start=0.0, end=3.0, clip_id=cid, clip_name=cid, when=None, gps=None, labels={})
    return sel.Pick(shot, "hero", 0.0, 3.0, 0.5, "", 0)


def through_make(clips: dict) -> None:
    print("a wide Make and its export")
    plan = sel.Plan(hook=[], sessions=[[pick("top"), pick("all")]], titles=["a"])
    ops = {op["shot"]: op for op in make.fill_ops(plan, clips, "wide")}
    check("the detail shot is filled and aimed", ops.get("top:0", {}).get("fill") and ops["top:0"].get("aim"), json.dumps(ops.get("top:0")))
    check("control: the even one is filled, middle kept", ops.get("all:0", {}).get("fill") and "aim" not in ops["all:0"],
          json.dumps(ops.get("all:0")))

    items = [{"kind": "shot", "clip_id": "top", "seq_start": 0.0, "seq_end": 2.0, "src_start": 0.5, "src_end": 2.5}]
    job = export.create(items, clips, "aimnobody", None, want="wide", crop=True)   # the other-frame version
    export.start(job, [])
    for _ in range(400):
        if job.stage in ("done", "error"):
            break
        time.sleep(0.1)
    check("exported", job.stage == "done", str(job.error))
    if job.stage != "done":
        return
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1", "-i", job.path, "-frames:v", "1", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    g = np.frombuffer(raw, np.uint8).reshape(1080, 1920).astype(float)
    rows = np.abs(np.diff(g, axis=1)).mean(axis=1)
    busy = (rows > 3).mean()     # noise upscaled from the small file is soft: plain grey reads ~0
    check("the wide frame shows the textured part, not the plain middle", busy > 0.8, f"{busy:.2f} of rows textured")
    check("the note says what it was kept on", any("on what there is to see" in n for n in job.notes), str(job.notes))


def main() -> int:
    bodies()
    clips = detail()
    through_make(clips)
    print(f"\n{'all passed' if not failures else str(len(failures)) + ' failed: ' + ', '.join(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
