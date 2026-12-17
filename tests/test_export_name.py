"""The Export dialog's File name box names the file.

A pair: the same edit exported once with no name (the file takes the
video's own name, which /api/export/name offers the box) and once with a
name she typed (the file takes hers, made safe for a file system). Both
files are rendered and must exist where the export says.

    python tests/test_export_name.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-name-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ["VIBECUT_BED"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_hand_edits import check, failures, made  # noqa: E402


def export(c, **body) -> dict:
    job = c.post("/api/export", json={"music": False, **body}).json()
    c.post(f"/api/export/{job['id']}/start", json={"schedule": []})
    for _ in range(3000):
        job = c.get(f"/api/export/{job['id']}").json()
        if job["stage"] in ("done", "error"):
            break
        time.sleep(0.2)
    return job


def main() -> int:
    from fastapi.testclient import TestClient
    from tests.test_director import SRCS, TMP, WHEN, clip
    from web.backend import app as backend

    paths = [clip(TMP / f"name-{i}.mp4", 4, SRCS[i], WHEN[i]) for i in range(4)]
    with TestClient(backend.app) as c:
        c.post("/api/projects", json={"name": ""})
        job = c.post("/api/import", json={"paths": paths}).json()
        while job["stage"] not in ("done", "error"):
            time.sleep(0.3)
            job = c.get(f"/api/jobs/{job['id']}").json()
        for rec in backend.CLIPS.values():
            for sh in rec.get("shots", []):
                sh["utility"] = False
        backend._refresh_catalog()
        check("a video was made", made(c, format="wide", music=False)["stage"] == "done")
        offered = c.get("/api/export/name").json()["name"]
        check("the box is offered the video's own name", bool(offered), offered)
        plain = export(c)
        check("control: without a typed name the file has the video's name",
              plain["stage"] == "done" and Path(plain["path"]).name.startswith(offered[:20]), str(plain.get("path")))
        mine = export(c, name="  Lunch with Mia / take 2  ")
        check("with her name the file has it, made safe", mine["stage"] == "done"
              and Path(mine["path"]).name.startswith("Lunch with Mia take 2"), str(mine.get("path")))
        check("...and the file is there", mine.get("path") and Path(mine["path"]).is_file())
        blank = c.post("/api/export", json={"music": False, "name": "   "}).json()
        check("a blank name falls back to the video's", not blank.get("error") and bool(blank.get("id")), str(blank)[:120])
    print(f"\n{len(failures)} failed" if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
