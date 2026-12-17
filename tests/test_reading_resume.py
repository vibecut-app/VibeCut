"""A reload while clips are being read gets the progress back.

Before, the page only knew about an import it had started itself: reloading
while the server was still reading clips showed an empty Clips page ("Add
your clips") until a second reload after the reading ended. Now the session
says which import of this project is still running (`reading`), and the page
follows it.

- While the clips are read, the open project's session names the job, with
  how far it is, and the job it names is the one /api/import started.
- Once the reading is done, `reading` is gone.
- Another project opened meanwhile doesn't see the first one's job.

    python tests/test_reading_resume.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-reading-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ["VIBECUT_BED"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def clip(path: Path, i: int) -> str:
    # long enough at 1080p that reading it takes a few seconds
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size=1920x1080:rate=30,hue=h={i * 60}",
                    "-f", "lavfi", "-i", "anoisesrc=d=40:a=0.02", "-t", "40", "-c:v", "libx264", "-preset", "ultrafast",
                    "-c:a", "aac", str(path)], check=True)
    return str(path)


def main() -> int:
    from fastapi.testclient import TestClient
    from web.backend import app as backend

    tmp = Path(os.environ["VIBECUT_CACHE"]) / "fx"
    tmp.mkdir(parents=True, exist_ok=True)
    paths = [clip(tmp / f"read-{i}.mp4", i) for i in range(3)]
    with TestClient(backend.app) as c:
        first = c.post("/api/projects", json={"name": ""}).json()["project"]["id"]
        job = c.post("/api/import", json={"paths": paths}).json()
        s = c.get("/api/session").json()
        r = s.get("reading")
        check("while it reads, the session names the import", bool(r) and r["id"] == job["id"] and r["total"] == 3, str(r))
        # another project opened meanwhile: not its job
        c.post("/api/projects", json={"name": ""})
        check("another project doesn't see it", c.get("/api/session").json().get("reading") is None)
        c.post(f"/api/projects/{first}/open")
        while job["stage"] not in ("done", "error"):
            time.sleep(0.3)
            job = c.get(f"/api/jobs/{job['id']}").json()
        time.sleep(0.5)
        s = c.get("/api/session").json()
        check("once read, nothing is reading", s.get("reading") is None, str(s.get("reading")))
        check("...and the clips are on the project", len(c.get("/api/project").json()["clips"]) == 3)
    print(f"\n{len(failures)} failed" if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
