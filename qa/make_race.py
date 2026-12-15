"""A Make started on one film must not land on another.

Through the API of a running local copy (AI off): film X starts a Make, the
creator goes Home and starts film Y from a different clip before X's Make
finishes. PASS = Y has no cut it did not ask for, and X's clips are not in Y.

    python qa/make_race.py [--base http://127.0.0.1:8790]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

ap = argparse.ArgumentParser()
ap.add_argument("--base", default="http://127.0.0.1:8790")
ap.add_argument("--fx", default="/tmp/vcqa/fx")
A = ap.parse_args()
fails: list[str] = []


def check(name: str, ok: bool, got: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}{': ' + got if got else ''}", flush=True)
    if not ok:
        fails.append(name)


def call(path: str, method: str = "GET", body=None, raw: bytes | None = None, headers: dict | None = None):
    h = dict(headers or {})
    data = raw
    if body is not None:
        data, h["Content-Type"] = json.dumps(body).encode(), "application/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(A.base + path, data=data, method=method, headers=h), timeout=300) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, {"_text": e.read()[:200].decode("utf-8", "replace")}


def film(files: list[Path], batch: str) -> str:
    st, made = call("/api/projects", "POST", {})
    pid = (made.get("project") or made)["id"]
    paths = []
    for f in files:
        st, up = call("/api/upload", "POST", raw=f.read_bytes(), headers={"x-relpath": quote(f.name), "x-batch": batch})
        paths.append(up["path"])
    call("/api/import", "POST", {"paths": paths})
    for _ in range(300):
        st, s = call("/api/session")
        if (s.get("project") or {}).get("clips") == len(files) and (s.get("workflow") or {}).get("state") not in (None, "intake", "indexing"):
            break
        time.sleep(1)
    return pid


caps = call("/api/projects")[1].get("capabilities", {})
if caps.get("llm") or caps.get("chat"):
    print("refusing: this server has an AI provider on")
    sys.exit(2)
base = sorted((Path(A.fx) / "base").glob("*.mp4"))
x = film(base[:4], "racex")
st, job = call("/api/make", "POST", {})
check("X's Make starts", st == 200 and job.get("id"), f"{st} {str(job)[:80]}")
y = film([Path(A.fx) / "edge" / "one-short.mp4"], "racey")
st, s = call("/api/session")
check("Y is the open film", (s.get("project") or {}).get("id") == y)
for _ in range(400):
    st, j = call(f"/api/make/{job['id']}")
    if j.get("stage") in ("done", "error") or st != 200:
        break
    time.sleep(1)
time.sleep(3)
st, s = call("/api/session")
items = (s.get("timeline") or {}).get("items") or []
turns = [t.get("text") for t in s.get("turns") or []]
check("Y is still the open film", (s.get("project") or {}).get("id") == y)
check("Y has no cut it did not ask for", not items, f"{len(items)} shots; turns: {turns}")
st, pj = call("/api/project")
mine = {c.get("id") for c in (pj.get("clips") or [])} if isinstance(pj, dict) else set()
alien = [it.get("clip") or it.get("shot_id", "").split(":")[0] for it in items]
check("no shot in Y comes from another film's clips", all(a in mine for a in alien) if mine else not alien, str(alien[:4]))
st, j2 = call("/api/make", "POST", {})
check("Y's own Make is a new job, not X's", st == 200 and j2.get("id") != job.get("id"), f"{st} {j2.get('id')} vs {job.get('id')}")
for _ in range(400):
    st, j = call(f"/api/make/{j2['id']}")
    if j.get("stage") in ("done", "error") or st != 200:
        break
    time.sleep(1)
time.sleep(2)
st, s = call("/api/session")
check("Y's own Make lands on Y", len((s.get("timeline") or {}).get("items") or []) > 0 and (s.get("project") or {}).get("id") == y, j.get("stage", ""))
for pid in (x, y):
    call(f"/api/projects/{pid}?family=true", "DELETE")
print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(len(fails))
