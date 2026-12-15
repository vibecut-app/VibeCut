"""An uploaded file stays inside the uploads folder, whatever it is called.

Defensive checks on /api/upload (beta QA, 2026-12-14), each against a plain
upload as the control:

- a name with ../ in it, a batch with ../ in it and an absolute name all land
  under the uploads folder, and nothing is written beside it;
- a file that is not a video or a photo is refused with a readable reason
  and nothing is written.

    python tests/test_upload_safety.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

CACHE = tempfile.mkdtemp(prefix="vibecut-upload-")
os.environ["VIBECUT_CACHE"] = CACHE
os.environ["VIBECUT_EXPORTS"] = os.path.join(CACHE, "out")
os.environ["VIBECUT_BED"] = "0"
for k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "SUPABASE_URL", "SUPABASE_ANON_KEY"):
    os.environ[k] = ""
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient  # noqa: E402

from web.backend import app as A  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def files_under(root: Path) -> set[str]:
    return {str(p) for p in root.rglob("*") if p.is_file()}


client = TestClient(A.app)
uploads = Path(A.UPLOADS).resolve()
outside = Path(CACHE).resolve().parent
before_outside = {p.name for p in outside.iterdir()}
body = b"\x00\x00\x00\x18ftypmp42" + b"0" * 64


def put(rel: str, batch: str = "qa"):
    return client.post("/api/upload", content=body, headers={"x-relpath": quote(rel), "x-batch": batch})


r = put("holiday/clip.mp4")
check("control: a plain upload is kept", r.status_code == 200, str(r.status_code))
plain = Path(r.json()["path"]).resolve()
check("control: it is inside the uploads folder", uploads in plain.parents, str(plain))
check("control: it keeps its own name", plain.name == "clip.mp4", plain.name)

for label, rel, batch in (
    ("a name that climbs out", "../../../../tmp/vcqa-evil.mp4", "qa"),
    ("a batch that climbs out", "clip.mp4", "../../outside"),
    ("an absolute name", "/tmp/vcqa-evil-abs.mp4", "qa"),
    ("a Windows-style name", "..\\..\\evil.mp4", "qa"),
):
    r = put(rel, batch)
    ok = r.status_code == 200
    p = Path(r.json()["path"]).resolve() if ok else None
    check(f"{label}: stays inside the uploads folder", ok and uploads in p.parents, str(p or r.text[:80]))

check("nothing was written beside the cache", {p.name for p in outside.iterdir()} == before_outside)
check("nothing was written to /tmp by name", not Path("/tmp/vcqa-evil.mp4").exists() and not Path("/tmp/vcqa-evil-abs.mp4").exists())

had = files_under(uploads)
for rel in ("notes.txt", "run.sh", "page.html", "clip.mp4.exe", ""):
    r = put(rel)
    check(f"{rel or 'no name'}: refused", r.status_code == 400, str(r.status_code))
    check(f"{rel or 'no name'}: with a reason a person can read", "videos" in r.text and "Traceback" not in r.text, r.text[:90])
check("a refused file leaves nothing behind", files_under(uploads) == had)

print(f"\n{len(failures)} failed" if failures else "\nall passed")
sys.exit(1 if failures else 0)
