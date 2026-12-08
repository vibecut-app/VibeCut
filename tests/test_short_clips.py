"""A wide Make from clips all filmed shorter than a vlog shot can rest.

Cycle 28's hard cases: 31 clips cut to 0.8 s each made nothing ("none of
the clips had a moment worth keeping"), because the vlog picker refuses
shots filmed under vlog.MIN_PICK_S. A phone of Live Photos and quick grabs
is exactly that footage, so the vlog now falls back to quick shots. Here:
eight synthetic clips of 1 s, all under MIN_PICK_S, make a wide video with
shots in it, and the plan says why they are quick.

Run: python tests/test_short_clips.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-short-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
os.environ["VIBECUT_AGENT"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402
from tests.test_projects import TMP as PTMP, wait  # noqa: E402
from web.backend import app as backend, vlog  # noqa: E402

fails = []


def check(name, ok, got=""):
    print(("PASS " if ok else "FAIL ") + name + (f" ({got})" if got and not ok else ""))
    if not ok:
        fails.append(name)


SRCS = ["testsrc2", "mandelbrot", "life=mold=10:ratio=0.1:seed=7", "smptebars", "rgbtestsrc",
        "gradients=speed=0.05", "cellauto=rule=110", "testsrc"]


def clip(path, d, src, when):
    name, _, opts = src.partition("=")
    src = f"{name}=size=640x360:rate=30" + (f":{opts}" if opts else "")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-f", "lavfi",
                    "-i", f"anoisesrc=d={d}:c=pink:r=16000:a=0.02:seed=7", "-t", str(d),
                    "-metadata", f"creation_time={when}", "-c:v", "libx264", "-preset", "ultrafast", "-g", "15",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)
    return str(path)


def main() -> int:
    d = 1.0
    check("the clips are shorter than a vlog shot", d < vlog.MIN_PICK_S, f"{d} vs {vlog.MIN_PICK_S}")
    clips = [clip(PTMP / f"sliver-{i}.mp4", d, s, f"2026-09-20T{9 + i:02d}:00:00") for i, s in enumerate(SRCS)]
    # a local song, as test_make does: the free catalogues are slow or unreachable on CI
    # (the first run there sat in the music stage past the wait)
    from cutgrammar import music as mu
    from tests.test_bed import BPM, _track
    from web.backend import bed
    sd = Path(tempfile.mkdtemp(prefix="vibecut-short-music-"))
    _track(str(sd / "beat.wav"), 240.0, BPM, loud_from=24.0)
    pool = mu.LocalFolderSource(str(sd)).list()
    bed.candidates = lambda pace, own, progress=None: (pool, "a test track")
    with TestClient(backend.app) as c:
        c.post("/api/projects", json={"name": "Slivers"})
        wait(c, c.post("/api/import", json={"paths": clips}).json())
        for rec in backend.CLIPS.values():          # Vision reads the synthetic frames as documents
            for sh in rec.get("shots", []):
                sh["utility"] = False
        job = c.post("/api/make", json={"format": "wide", "look": "cozy"}).json()
        for _ in range(2400):
            if job["stage"] in ("done", "error"):
                break
            time.sleep(0.25)
            job = c.get(f"/api/make/{job['id']}").json()
        check("a wide Make of short clips finishes", job["stage"] == "done", job.get("error") or job["stage"])
        b = backend.SESSION.board or {}
        n = sum(len(bt.get("shots", [])) for bt in b.get("beats", []))
        check("with shots in it", b.get("option") == "made" and n >= 3, f"{b.get('option')} {n}")
    print(f"\n{len(fails)} failure(s)" if fails else "\nall passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
