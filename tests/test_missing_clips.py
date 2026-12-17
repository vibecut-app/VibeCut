"""A clip whose file moved stays in the video and can be pointed at again.

Before, opening a video whose clip had been moved dropped that clip from the
project and saved it that way: even with the file put back, the clip was
gone for good, its shot played black and nothing on the edit page said why.

- **Kept**: reopened with one clip's file moved away, the project still lists
  that clip (saved and reloaded), and the session names it as missing, with
  where it was and that a shot of it is in the video. Control: the same
  project with every file in place names nothing.
- **The wrong file is refused**: a clip of another length is not taken and
  the reply says the two lengths.
- **Found again**: the moved file is taken, the clip is back, its shot plays
  (the player's video address answers), nothing is missing, the edit is the
  same edit (same shots, same seconds), and the project remembers the new
  place after reopening.

    python tests/test_missing_clips.py
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-missing-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ["VIBECUT_BED"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def shape(s: dict) -> list:
    return [(i["shot_id"], round(i["src_start"], 3), round(i["src_end"], 3)) for i in s["timeline"]["items"]]


def main() -> int:
    from fastapi.testclient import TestClient
    from tests.test_director import SRCS, TMP, WHEN, clip
    from web.backend import app as backend

    paths = [clip(TMP / f"miss-{i}.mp4", 6 + i % 3, SRCS[i], WHEN[i]) for i in range(5)]
    other = clip(TMP / "miss-other.mp4", 15, SRCS[6], WHEN[6])
    with TestClient(backend.app) as c:
        pid = c.post("/api/projects", json={"name": ""}).json()["project"]["id"]
        job = c.post("/api/import", json={"paths": paths}).json()
        while job["stage"] not in ("done", "error"):
            time.sleep(0.3)
            job = c.get(f"/api/jobs/{job['id']}").json()
        for rec in backend.CLIPS.values():
            for sh in rec.get("shots", []):
                sh["utility"] = False
        backend._refresh_catalog()
        job = c.post("/api/make", json={"format": "wide", "music": False}).json()
        while job["stage"] not in ("done", "error"):
            time.sleep(0.2)
            job = c.get(f"/api/make/{job['id']}").json()
        made = c.get("/api/session").json()
        used = {i["clip_id"] for i in made["timeline"]["items"]}
        gone_id = sorted(used)[0]
        gone = backend.CLIPS[gone_id]["path"]

        c.post("/api/projects/close")
        c.post(f"/api/projects/{pid}/open")
        check("control: every file in place, nothing is named missing", c.get("/api/session").json()["missing"] == [])

        moved = gone + ".moved.mp4"
        shutil.move(gone, moved)
        c.post("/api/projects/close")
        c.post(f"/api/projects/{pid}/open")
        s = c.get("/api/session").json()
        m = s["missing"]
        check("reopened with its file moved: the clip is named missing", len(m) == 1 and m[0]["id"] == gone_id and m[0]["path"] == gone, str(m))
        check("...and it says a shot of it is in the video", bool(m) and m[0]["in_edit"])
        c.post("/api/projects/close")
        c.post(f"/api/projects/{pid}/open")
        check("closed and opened again: the project still has the clip (it isn't dropped)",
              gone_id in c.get("/api/session").json()["missing"][0]["id"] and gone_id in backend.pj.load(pid).clips)

        r = c.post(f"/api/clips/{gone_id}/relink", json={"path": other})
        check("another clip is refused, and the reply says both lengths", r.status_code == 409 and "15.0 s" in r.text and " s." in r.text, r.text[:200])
        check("...and nothing changed", c.get("/api/session").json()["missing"][0]["id"] == gone_id)

        r = c.post(f"/api/clips/{gone_id}/relink", json={"path": moved})
        s = r.json()
        check("the moved file is taken", r.status_code == 200 and s["missing"] == [], r.text[:200])
        check("...the edit is the same edit", shape(s) == shape(made), f"{shape(s)} vs {shape(made)}")
        check("...its shot plays again", c.get(f"/api/video/{gone_id}", headers={"Range": "bytes=0-99"}).status_code in (200, 206))
        c.post("/api/projects/close")
        c.post(f"/api/projects/{pid}/open")
        check("reopened: it remembers where the file is now", backend.pj.load(pid).clips.get(gone_id) == moved
              and c.get("/api/session").json()["missing"] == [])
    print(f"\n{len(failures)} failed" if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
