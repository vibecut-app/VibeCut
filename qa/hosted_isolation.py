"""Two testers on one hosted copy never see each other's work.

Defensive checks against a hosted VibeCut (VIBECUT_HOSTED=1) that this script
starts itself on a local port, with a secret and two invite codes it makes up
for the run (never printed, never kept). Ordinary requests only.

    python qa/hosted_isolation.py [--repo <checkout>] [--port 8798] [--clip <video>]

Each check is PASS / FAIL; the exit code is the number of failures.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.parse import quote

ap = argparse.ArgumentParser()
ap.add_argument("--repo", default=str(Path(__file__).resolve().parents[1]))
ap.add_argument("--port", type=int, default=8798)
ap.add_argument("--clip", default="/tmp/vcqa/fx/base/clip-01.mp4")
A = ap.parse_args()
BASE = f"http://127.0.0.1:{A.port}"
fails: list[str] = []


def check(name: str, ok: bool, got: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}{': ' + got if got else ''}", flush=True)
    if not ok:
        fails.append(name)


class Who:
    """One browser: its own cookie jar."""

    def __init__(self) -> None:
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))

    def call(self, path: str, method: str = "GET", body=None, headers: dict | None = None, raw: bytes | None = None):
        h = {"Origin": BASE, **(headers or {})}
        data = raw
        if body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        req = urllib.request.Request(BASE + path, data=data, method=method, headers=h)
        try:
            with self.op.open(req, timeout=120) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def js(self, path: str, method: str = "GET", body=None, **kw):
        st, b = self.call(path, method, body, **kw)
        try:
            return st, json.loads(b)
        except ValueError:
            return st, {"_text": b[:200].decode("utf-8", "replace")}


if not (Path(A.repo) / "web" / "backend" / "gateway.py").exists():
    print("NOT TESTED: this checkout has no hosted mode (web/backend/gateway.py)")
    sys.exit(0)

data = tempfile.mkdtemp(prefix="vcqa-hosted-")
code_a, code_b = "qa-a-" + secrets.token_hex(8), "qa-b-" + secrets.token_hex(8)
env = {**os.environ, "VIBECUT_HOSTED": "1", "VIBECUT_SECRET": secrets.token_hex(24),
       "VIBECUT_INVITE_CODES": f"a:{code_a},b:{code_b}", "VIBECUT_DATA": data, "PORT": str(A.port),
       "VIBECUT_HOST": "127.0.0.1", "VIBECUT_BED": "0", "VIBECUT_HOSTED_AI": "",
       "OPENAI_API_KEY": "", "ANTHROPIC_API_KEY": "", "SUPABASE_URL": "", "SUPABASE_ANON_KEY": "", "POSTHOG_KEY": ""}
log = open(os.path.join(data, "server.log"), "w")
srv = subprocess.Popen([sys.executable, "-m", "web.backend"], cwd=A.repo, env=env, stdout=log, stderr=log)
try:
    up = False
    for _ in range(240):
        try:
            urllib.request.urlopen(BASE + "/healthz", timeout=2)
            up = True
            break
        except Exception:  # noqa: BLE001
            time.sleep(0.5)
    check("the hosted copy starts", up)
    if not up:
        raise SystemExit

    anon, a, b = Who(), Who(), Who()
    st, _ = anon.call("/api/projects")
    check("nobody signed in: the app's data is refused", st in (401, 403), str(st))
    st, _ = anon.call("/api/session")
    check("nobody signed in: the open project is refused", st in (401, 403), str(st))
    st, d = anon.js("/auth/enter", "POST", {"code": "not-a-code"})
    check("a wrong invite code is refused in plain words", st == 401 and "invite" in json.dumps(d), f"{st} {d}")
    st, _ = Who().call("/auth/enter", "POST", {"code": code_a}, headers={"Origin": "http://elsewhere.example"})
    check("signing in from another site's page is refused", st == 403, str(st))
    check("tester A gets in", a.js("/auth/enter", "POST", {"code": code_a})[0] == 200)
    check("tester B gets in", b.js("/auth/enter", "POST", {"code": code_b})[0] == 200)

    st, made = a.js("/api/projects", "POST", {})
    pid = (made.get("project") or made).get("id") if isinstance(made, dict) else None
    check("A makes a project", st == 200 and bool(pid), f"{st}")
    clip = Path(A.clip)
    path = None
    if clip.exists():
        st, up_ = a.js("/api/upload", "POST", raw=clip.read_bytes(),
                       headers={"x-relpath": quote(clip.name), "x-batch": "qa", "Content-Type": "application/octet-stream"})
        path = up_.get("path")
        check("A uploads a clip", st == 200 and bool(path), str(st))
        st, job = a.js("/api/import", "POST", {"paths": [path]})
        check("A adds it to the project", st == 200, f"{st} {str(job)[:80]}")
        for _ in range(120):
            st, s = a.js("/api/session")
            if (s.get("project") or {}).get("clips"):
                break
            time.sleep(1)
        check("A's project has its clip", (s.get("project") or {}).get("clips") == 1, str((s.get("project") or {}).get("clips")))

    st, lb = b.js("/api/projects")
    check("B's list of films is empty", st == 200 and lb.get("projects") == [], f"{st} {len(lb.get('projects') or [])} projects")
    st, sb = b.js("/api/session")
    check("B has no open project", st == 200 and not sb.get("project"), str((sb.get("project") or {}).get("id")))
    st, _ = b.js(f"/api/projects/{pid}/open", "POST", {})
    check("B cannot open A's project by its id", st in (403, 404), str(st))
    st, _ = b.call(f"/api/projects/{pid}", "DELETE")
    # deleting an id your own worker never had answers 200 (nothing to delete): what counts is A's list
    st, la = a.js("/api/projects")
    check("B's delete of A's project id removes nothing of A's", [p["id"] for p in la.get("projects", [])] == [pid], f"B got {st}")
    st, sa = a.js("/api/session")
    check("B's requests did not change what A has open", (sa.get("project") or {}).get("id") == pid)
    if path:
        st, d = b.js("/api/import", "POST", {"paths": [path]})
        st2, s2 = b.js("/api/session")
        check("B cannot bring in A's uploaded file by its path", st >= 400 and not (s2.get("project") or {}).get("clips"), f"{st} {str(d)[:90]}")
        st, d = b.js("/api/import", "POST", {"folder": str(clip.parent)})
        check("B cannot read a folder of the server's disk", st >= 400, f"{st} {str(d)[:90]}")
        cid = next(iter((sa.get("clips") or {})), None) if isinstance(sa.get("clips"), dict) else None
        st, tl = a.js("/api/project")
        ids = [c.get("id") for c in (tl.get("clips") or [])] if isinstance(tl, dict) else []
        if ids:
            st, _ = b.call(f"/api/video/{ids[0]}")
            check("B cannot play A's clip by its id", st in (403, 404), str(st))
    users = [p for p in Path(data).rglob("uploads") if p.is_dir()]
    check("each tester's files are under their own folder", len({str(p.parent) for p in users}) >= 1 and
          all("users" in p.parts for p in users), str(len(users)))

    st, _ = a.call("/auth/leave", "POST", {})
    st, _ = a.call("/api/projects")
    check("after leaving, A's data is refused again", st in (401, 403), str(st))
    check("A signs in again", a.js("/auth/enter", "POST", {"code": code_a})[0] == 200)
    st, la = a.js("/api/projects")
    check("the same code reaches the same project again", [p["id"] for p in la.get("projects", [])] == [pid])
finally:
    srv.terminate()
    try:
        srv.wait(20)
    except subprocess.TimeoutExpired:
        srv.kill()
    log.close()
    if fails:
        print("server log kept at", os.path.join(data, "server.log"))
    else:
        shutil.rmtree(data, ignore_errors=True)

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(len(fails))
