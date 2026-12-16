"""The front door of a hosted copy: who you are, and your own copy of the app behind it.

    VIBECUT_HOSTED=1 python -m web.backend      # serves 0.0.0.0:$PORT

VibeCut was built for one creator on their own Mac: one open project, and a
lot of state that lives in the process (app.py's session, lock, song list,
make job; habits, defaults, caption memory, resources … on disk under one
cache folder). Put on a server as it is, everyone would share one project.

So nobody reaches the app directly. This small server stands in front:

1. **An invite code** (`VIBECUT_INVITE_CODES`, from the host's secrets) gets a
   person in. No third-party sign-up. A personal code *is* the account: the
   same code on another device reaches the same projects. The browser then
   holds a signed cookie (`VIBECUT_SECRET`), nothing else.
2. **Each person gets their own worker**: the app itself, started as a
   separate process with its own storage root (`<data>/users/<id>/…` as its
   VIBECUT_CACHE and VIBECUT_EXPORTS), listening on a private Unix socket
   that only this server talks to. Every request is passed to the caller's
   own worker and to no other. So there is no shared mutable project state,
   and another person's project, clip, export or job id leads nowhere: it
   doesn't exist in your worker. Ownership isn't a check that an endpoint
   could forget; it is which process you are talking to.
3. **Workers come and go**: started on a person's first request, stopped
   when they have been idle (and nothing of theirs is rendering), at most
   `VIBECUT_MAX_WORKERS` at a time. A worker reopens the project that was
   open, so stopping one loses nothing.
4. **Housekeeping**: request bodies are capped as they stream, the session
   cookie never reaches a worker, keys reach a worker only when the owner
   has switched AI on for the deployment, and people's data is deleted
   `VIBECUT_KEEP_DAYS` after they were last seen.

Starlette only (it comes with FastAPI); the pass-through speaks HTTP/1.1 to
the worker's socket itself, so there is no extra dependency and nothing is
buffered: an upload streams from the browser to the worker's disk.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import html
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from contextlib import asynccontextmanager
from pathlib import Path

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response, StreamingResponse
from starlette.routing import Route
from starlette.staticfiles import StaticFiles

from . import budget, hosted

DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
COOKIE = "vc_session"
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer", "trailers",
       "transfer-encoding", "upgrade", "expect"}
# never passed to a worker: the session itself, and anything a browser could use to claim to be the gateway
STRIP_IN = HOP | {"cookie", "x-vibecut-gate", "x-vibecut-user", "x-forwarded-for", "forwarded", "x-real-ip",
                  "cf-connecting-ip", "x-forwarded-host", "x-forwarded-proto", "content-length"}
SECRET_WORDS = ("KEY", "SECRET", "TOKEN", "PASSWORD", "PASSWD", "CODES", "CREDENTIAL", "DATABASE_URL", "DB_URL",
                "PRIVATE", "COOKIE", "AUTH")


# ---------------------------------------------------------------------------
# configuration

def data_root() -> Path:
    return Path(os.environ.get("VIBECUT_DATA", str(hosted.REPO / ".data"))).expanduser().resolve()


def _secret() -> bytes:
    s = os.environ.get("VIBECUT_SECRET", "")
    if len(s) < 16:
        raise SystemExit("VIBECUT_SECRET must be set (16+ random characters) before a hosted copy starts: "
                         "it signs every session. Put it in the host's secrets, never in a file.")
    return s.encode()


def _codes(name: str) -> list[str]:
    raw = os.environ.get(name, "")
    out = []
    for part in raw.replace("\n", ",").replace(" ", ",").split(","):
        code = part.split(":", 1)[-1].strip()      # "label:code" lets the owner tell codes apart in the secret
        if len(code) >= 6:
            out.append(code)
    return out


def _uid_for(code: str) -> str:
    """A personal code is the account: the same code is the same person, on any device."""
    return "u" + hmac.new(_secret(), b"user|" + code.encode(), hashlib.sha256).hexdigest()[:20]


def session_seconds() -> float:
    return hosted._num("VIBECUT_SESSION_DAYS", 14) * 86400


def max_workers() -> int:
    return max(1, int(hosted._num("VIBECUT_MAX_WORKERS", 6)))


def idle_seconds() -> float:
    return hosted._num("VIBECUT_IDLE_MIN", 20) * 60


# ---------------------------------------------------------------------------
# the session cookie: "<uid>.<expiry>.<signature>"

def _sign(uid: str, exp: int) -> str:
    return hmac.new(_secret(), f"{uid}.{exp}".encode(), hashlib.sha256).hexdigest()[:40]


def make_cookie(uid: str) -> str:
    exp = int(time.time() + session_seconds())
    return f"{uid}.{exp}.{_sign(uid, exp)}"


def read_cookie(value: str | None) -> str | None:
    """-> the uid a cookie proves, or None. A personal code that the owner
    has since removed from the secret no longer gets in."""
    try:
        uid, exp, sig = (value or "").split(".")
        exp_i = int(exp)
    except ValueError:
        return None
    if exp_i < time.time() or not hmac.compare_digest(sig, _sign(uid, exp_i)):
        return None
    if not _valid_uid(uid):
        return None
    if uid.startswith("u") and uid not in {_uid_for(c) for c in _codes("VIBECUT_INVITE_CODES")}:
        return None
    return uid


def _valid_uid(uid: str) -> bool:
    return len(uid) == 21 and uid[0] in "ug" and all(ch in "0123456789abcdef" for ch in uid[1:])


def enter(code: str) -> str | None:
    """An invite code -> the uid it lets in, or None."""
    code = (code or "").strip()
    if len(code) < 6:
        return None
    hit = None
    for c in _codes("VIBECUT_INVITE_CODES"):
        if hmac.compare_digest(c.encode(), code.encode()):
            hit = _uid_for(c)
    for c in _codes("VIBECUT_SHARED_CODES"):
        # a shared code lets in whoever has it, each browser as a new person
        if hmac.compare_digest(c.encode(), code.encode()) and hit is None:
            hit = "g" + secrets.token_hex(10)
    return hit


# ---------------------------------------------------------------------------
# workers: one copy of the app per person

class Worker:
    def __init__(self, uid: str, root: Path, sock: str) -> None:
        self.uid, self.root, self.sock = uid, root, sock
        self.token = secrets.token_hex(24)
        self.proc: subprocess.Popen | None = None
        self.used = time.time()
        self.seen_written = 0.0

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def stop(self) -> None:
        if self.proc is None:
            return
        try:
            os.killpg(self.proc.pid, signal.SIGTERM)      # its ffmpeg children too
        except (OSError, ProcessLookupError):
            pass
        try:
            self.proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except (OSError, ProcessLookupError):
                pass
        self.proc = None
        try:
            os.remove(self.sock)
        except OSError:
            pass


class Full(Exception):
    pass


class Pool:
    def __init__(self) -> None:
        self.data = data_root()
        (self.data / "users").mkdir(parents=True, exist_ok=True)
        (self.data / "shared").mkdir(parents=True, exist_ok=True)
        # Unix socket paths are short (≈100 bytes): a private folder under /tmp, not the data root
        self.run = Path(tempfile.mkdtemp(prefix="vc-"))
        os.chmod(self.run, 0o700)
        self.workers: dict[str, Worker] = {}
        self.locks: dict[str, asyncio.Lock] = {}

    def root_of(self, uid: str) -> Path:
        return self.data / "users" / uid

    def _env(self, w: Worker) -> dict:
        env = {k: v for k, v in os.environ.items()
               if not any(word in k.upper() for word in SECRET_WORDS)}
        if budget.ai_allowed() and os.environ.get("OPENAI_API_KEY"):
            # the one key a worker ever holds, and only when the owner switched AI on for this deployment
            env["OPENAI_API_KEY"] = os.environ["OPENAI_API_KEY"]
        for sub in ("cache", "exports", "tmp"):
            (w.root / sub).mkdir(parents=True, exist_ok=True)
        env.update({
            "VIBECUT_HOSTED": "1", "VIBECUT_WORKER": "1", "VIBECUT_USER": w.uid,
            "VIBECUT_CACHE": str(w.root / "cache"), "VIBECUT_EXPORTS": str(w.root / "exports"),
            "TMPDIR": str(w.root / "tmp"),
            "VIBECUT_WORKER_SOCK": w.sock, "VIBECUT_WORKER_TOKEN": w.token,
            "VIBECUT_LEDGER": str(self.data / "spend.json"), "VIBECUT_SHARED_CACHE": str(self.data / "shared"),
            "PYTHONPATH": os.pathsep.join(p for p in (str(hosted.REPO), os.environ.get("PYTHONPATH", "")) if p),
            "PYTHONUNBUFFERED": "1",
        })
        return env

    def _spawn(self, w: Worker) -> None:
        log = w.root / "worker.log"
        try:
            if log.exists() and log.stat().st_size > 2_000_000:
                log.unlink()
        except OSError:
            pass
        out = open(log, "ab")
        try:
            w.proc = subprocess.Popen([sys.executable, "-m", "web.backend", "--worker"], cwd=str(hosted.REPO),
                                      env=self._env(w), stdout=out, stderr=subprocess.STDOUT,
                                      stdin=subprocess.DEVNULL, start_new_session=True)
        finally:
            out.close()

    async def _ready(self, w: Worker) -> bool:
        # a cold start reads ~120 modules; on a busy machine that is the slow part
        end = time.time() + hosted._num("VIBECUT_WORKER_START_S", 120)
        while time.time() < end:
            if not w.alive():
                return False
            try:
                _r, wr = await asyncio.open_unix_connection(w.sock)
                wr.close()
                return True
            except OSError:
                await asyncio.sleep(0.15)
        return False

    async def get(self, uid: str) -> Worker:
        lock = self.locks.setdefault(uid, asyncio.Lock())
        async with lock:
            w = self.workers.get(uid)
            if w and w.alive():
                w.used = time.time()
                return w
            if w:
                w.stop()
                self.workers.pop(uid, None)
            if sum(1 for x in self.workers.values() if x.alive()) >= max_workers():
                if not await self._evict():
                    raise Full()
            w = Worker(uid, self.root_of(uid), str(self.run / f"{uid}.sock"))
            w.root.mkdir(parents=True, exist_ok=True)
            self._spawn(w)
            if not await self._ready(w):
                w.stop()
                raise RuntimeError("the editor didn't start")
            self.workers[uid] = w
            print(f"gateway: worker up ({sum(1 for x in self.workers.values() if x.alive())} running)", flush=True)
            return w

    async def busy(self, w: Worker) -> bool:
        """Is something of this person's still running (an export, a make, an index)?"""
        try:
            status, _h, body = await fetch(w, "GET", "/api/_worker/busy")
            return status != 200 or bool(json.loads(body or b"{}").get("busy"))
        except Exception:  # noqa: BLE001 -- can't tell: leave it running
            return True

    async def _evict(self) -> bool:
        """Room for one more: stop whoever has been away longest and has nothing running."""
        for w in sorted(self.workers.values(), key=lambda x: x.used):
            if time.time() - w.used > 60 and w.alive() and not await self.busy(w):
                await asyncio.to_thread(w.stop)
                self.workers.pop(w.uid, None)
                return True
        return False

    async def reap(self) -> None:
        for uid, w in list(self.workers.items()):
            if not w.alive():
                self.workers.pop(uid, None)
            elif time.time() - w.used > idle_seconds() and not await self.busy(w):
                await asyncio.to_thread(w.stop)
                self.workers.pop(uid, None)
                print("gateway: idle worker stopped", flush=True)

    def touch(self, w: Worker) -> None:
        w.used = time.time()
        if w.used - w.seen_written > 60:
            w.seen_written = w.used
            try:
                (w.root / ".seen").write_text(str(int(w.used)))
            except OSError:
                pass

    def sweep(self) -> dict:
        """Expired people's data, and what was left in temporary folders. -> counts."""
        gone = tmp = 0
        keep_s = hosted.keep_days() * 86400
        for d in (self.data / "users").iterdir() if (self.data / "users").exists() else []:
            if not d.is_dir():
                continue
            w = self.workers.get(d.name)
            if w and w.alive():
                tmp += hosted.sweep(d / "tmp", 6 * 3600)
                continue
            try:
                seen = float((d / ".seen").read_text())
            except (OSError, ValueError):
                seen = d.stat().st_mtime
            if time.time() - seen > keep_s:
                shutil.rmtree(d, ignore_errors=True)
                gone += 1
            else:
                tmp += hosted.sweep(d / "tmp", 3600)
        return {"people_deleted": gone, "tmp_deleted": tmp}

    def stop_all(self) -> None:
        for w in list(self.workers.values()):
            w.stop()
        self.workers.clear()
        shutil.rmtree(self.run, ignore_errors=True)


# ---------------------------------------------------------------------------
# talking to a worker over its socket

async def _open(w: Worker):
    return await asyncio.open_unix_connection(w.sock, limit=1 << 20)


async def _head(reader: asyncio.StreamReader) -> tuple[int, list[tuple[str, str]]]:
    raw = await reader.readuntil(b"\r\n\r\n")
    lines = raw.decode("latin-1").split("\r\n")
    status = int(lines[0].split(" ", 2)[1])
    headers = []
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers.append((k.strip(), v.strip()))
    return status, headers


async def _body(reader: asyncio.StreamReader, headers: list[tuple[str, str]], method: str, status: int):
    h = {k.lower(): v for k, v in headers}
    if method == "HEAD" or status in (204, 304) or 100 <= status < 200:
        return
    if "chunked" in h.get("transfer-encoding", "").lower():
        while True:
            size = int((await reader.readline()).split(b";")[0].strip() or b"0", 16)
            if size == 0:
                await reader.readline()
                return
            left = size
            while left:
                chunk = await reader.read(min(left, 65536))
                if not chunk:
                    return
                left -= len(chunk)
                yield chunk
            await reader.readline()
    elif "content-length" in h:
        left = int(h["content-length"])
        while left:
            chunk = await reader.read(min(left, 65536))
            if not chunk:
                return
            left -= len(chunk)
            yield chunk
    else:
        while True:
            chunk = await reader.read(65536)
            if not chunk:
                return
            yield chunk


async def fetch(w: Worker, method: str, path: str) -> tuple[int, list[tuple[str, str]], bytes]:
    """A small request of the gateway's own to a worker (no body)."""
    reader, writer = await _open(w)
    try:
        writer.write((f"{method} {path} HTTP/1.1\r\nhost: worker\r\nx-vibecut-gate: {w.token}\r\n"
                      "connection: close\r\n\r\n").encode())
        await writer.drain()
        status, headers = await _head(reader)
        body = b"".join([c async for c in _body(reader, headers, method, status)])
        return status, headers, body
    finally:
        writer.close()


class TooLarge(Exception):
    pass


def body_cap(path: str) -> int:
    """Clips are the only large thing a browser sends; they have their own, larger cap."""
    if path in ("/api/upload", "/api/upload/chunk"):
        return hosted.upload_bytes() + 1024 * 1024
    return hosted.body_bytes()


async def forward(request: Request, w: Worker) -> Response:
    method, path = request.method, request.url.path
    cap = body_cap(path)
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > cap:
        return JSONResponse({"detail": f"That is larger than the {round(cap / 1024 / 1024)} MB the beta takes at once."},
                            status_code=413)
    reader, writer = await _open(w)
    try:
        target = request.scope.get("raw_path", path.encode()).decode("latin-1")
        if request.url.query:
            target += "?" + request.url.query
        lines = [f"{method} {target} HTTP/1.1"]
        for k, v in request.headers.items():
            if k.lower() not in STRIP_IN and "\r" not in v and "\n" not in v:
                lines.append(f"{k}: {v}")
        lines += [f"x-vibecut-gate: {w.token}", "connection: close"]
        has_body = method in ("POST", "PUT", "PATCH", "DELETE")
        fixed = declared and declared.isdigit()
        if has_body:
            lines.append(f"content-length: {declared}" if fixed else "transfer-encoding: chunked")
        writer.write(("\r\n".join(lines) + "\r\n\r\n").encode("latin-1"))
        if has_body:
            sent = 0
            try:
                async for chunk in request.stream():
                    if not chunk:
                        continue
                    sent += len(chunk)
                    if sent > cap:
                        raise TooLarge()
                    writer.write(chunk if fixed else b"%x\r\n%s\r\n" % (len(chunk), chunk))
                    await writer.drain()         # the worker writes to disk as fast as this reads: nothing piles up
                if not fixed:
                    writer.write(b"0\r\n\r\n")
                await writer.drain()
            except TooLarge:
                writer.close()
                return JSONResponse({"detail": f"That is larger than the {round(cap / 1024 / 1024)} MB the beta "
                                               "takes at once."}, status_code=413)
            except (BrokenPipeError, ConnectionResetError):
                pass        # the worker answered before the end (a refusal): read what it said
        status, headers = await _head(reader)
    except (OSError, asyncio.IncompleteReadError, ValueError, IndexError):
        writer.close()
        return JSONResponse({"detail": "The editor stopped answering. Try that again."}, status_code=502)

    out = {}
    for k, v in headers:
        if k.lower() in HOP or k.lower() in ("server", "date"):
            continue
        if k.lower() == "cache-control":
            v = v.replace("public", "private")      # a person's pictures are theirs: no shared cache keeps them
        out[k] = v

    async def stream():
        try:
            async for chunk in _body(reader, headers, method, status):
                yield chunk
        finally:
            writer.close()

    return StreamingResponse(stream(), status_code=status, headers=out)


# ---------------------------------------------------------------------------
# the server

POOL: Pool | None = None
_tries: dict[str, list[float]] = {}
TRIES, TRY_WINDOW_S = 8, 600


def _client(request: Request) -> str:
    """Who is asking, for the limit on wrong codes: the address the proxy in front saw (the
    last one in X-Forwarded-For; the earlier ones are whatever the caller chose to send)."""
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[-1].strip() if fwd else "") or (request.client.host if request.client else "?")


def _secure(request: Request) -> bool:
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").split(",")[0].strip() == "https"


def _same_origin(request: Request) -> bool:
    """A change may only be asked for by the app's own page (the cookie is
    SameSite=Lax; this closes what that leaves)."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return True
    origin = request.headers.get("origin")
    if origin:
        host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
        return origin.split("://", 1)[-1].lower() == host.split(",")[0].strip().lower()
    return request.headers.get("sec-fetch-site", "same-origin") in ("same-origin", "none")


def open_to_all() -> bool:
    """VIBECUT_OPEN=1: no invite code; anyone with the link gets their own editor.
    The AI caps, upload limits and worker limit still hold."""
    return os.environ.get("VIBECUT_OPEN", "") == "1"


GUESTS_PER_HOUR = 20
_guests: dict[str, list[float]] = {}


def _guest(request: Request) -> str | None:
    """A new person for this browser, or None when one address makes too many."""
    ip = _client(request)
    now = time.time()
    made = [t for t in _guests.get(ip, []) if now - t < 3600]
    if len(made) >= int(hosted._num("VIBECUT_GUESTS_PER_HOUR", GUESTS_PER_HOUR)):
        _guests[ip] = made
        return None
    made.append(now)
    _guests[ip] = made
    return "g" + secrets.token_hex(10)


def _who(request: Request) -> str | None:
    return read_cookie(request.cookies.get(COOKIE))


async def auth_enter(request: Request) -> Response:
    if not _same_origin(request):
        return JSONResponse({"detail": "Not from this page."}, status_code=403)
    ip = _client(request)
    now = time.time()
    tries = [t for t in _tries.get(ip, []) if now - t < TRY_WINDOW_S]
    if len(tries) >= TRIES:
        return JSONResponse({"detail": "Too many tries. Wait ten minutes and try again."}, status_code=429)
    try:
        code = str((await request.json()).get("code") or "")
    except (ValueError, AttributeError):
        code = ""
    uid = enter(code)
    if not uid:
        _tries[ip] = tries + [now]
        return JSONResponse({"detail": "That code isn't one of the beta's invite codes."}, status_code=401)
    _tries.pop(ip, None)
    r = JSONResponse({"ok": True})
    r.set_cookie(COOKIE, make_cookie(uid), max_age=int(session_seconds()), httponly=True, samesite="lax",
                 secure=_secure(request), path="/")
    return r


async def auth_leave(request: Request) -> Response:
    r = JSONResponse({"ok": True})
    r.delete_cookie(COOKIE, path="/")
    return r


async def auth_me(request: Request) -> Response:
    uid = _who(request)
    return JSONResponse({"signed_in": bool(uid), "hosted": True, "limits": hosted.limits_public(),
                         "ai": budget.ai_allowed() and bool(os.environ.get("OPENAI_API_KEY"))},
                        headers={"Cache-Control": "no-store"})


async def spend_status(_: Request) -> Response:
    """Everyone's AI spend so far against the shared cap: totals only, nobody's data,
    so the owner's spend report can read it without a key."""
    path = (POOL.data if POOL else data_root()) / "spend.json"
    try:
        d = json.loads(path.read_text())
    except (OSError, ValueError):
        d = {}
    spent = float(d.get("spent") or 0.0)
    held = float(d.get("held") or 0.0)
    return JSONResponse({"ai_spent_usd": round(spent, 4), "ai_held_usd": round(held, 4),
                         "ai_cap_usd": budget.total_cap(),
                         "ai_on": budget.ai_allowed() and bool(os.environ.get("OPENAI_API_KEY"))},
                        headers={"Cache-Control": "no-store"})


async def healthz(_: Request) -> Response:
    return PlainTextResponse("ok")


LOGIN = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>VibeCut beta</title>
<style>
html,body{height:100%;margin:0;background:#111820;color:#E3E9F0;font:16px/1.5 "Space Grotesk",system-ui,-apple-system,"Segoe UI",sans-serif}
main{min-height:100%;display:grid;place-items:center;padding:24px;box-sizing:border-box}
form{width:min(420px,100%);display:grid;gap:14px}
h1{font-size:15px;letter-spacing:.32em;font-weight:500;margin:0 0 6px}
p{margin:0;color:#B8CDE2}
input{font:inherit;padding:13px 14px;border-radius:8px;border:1px solid #28394C;background:#18222d;color:#F3F5F7;outline:none}
input:focus{border-color:#B8CDE2}
button{font:inherit;font-weight:600;padding:13px 14px;border-radius:8px;border:0;background:#F3F5F7;color:#111820;cursor:pointer}
button:disabled{opacity:.6;cursor:default}
#why{min-height:1.5em;color:#F0B9A8}
small{color:#7595B5}
</style></head><body><main><form id="f">
<h1>VIBECUT</h1>
<p>This is a private beta. Enter the invite code you were sent.</p>
<input id="code" name="code" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Invite code" required minlength="6" autofocus>
<button id="go" type="submit">Come in</button>
<div id="why" role="alert">__NOTE__</div>
<small>Your clips are uploaded to this server so it can edit them, and are deleted __DAYS__ days after you were last here. Only you can open them.</small>
</form></main><script>
const f=document.getElementById('f'),why=document.getElementById('why'),go=document.getElementById('go');
f.addEventListener('submit',async e=>{e.preventDefault();go.disabled=true;why.textContent='';
 try{const r=await fetch('/auth/enter',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({code:document.getElementById('code').value})});
  if(r.ok){location.reload();return}
  why.textContent=(await r.json().catch(()=>({}))).detail||'That did not work.'}
 catch{why.textContent='Could not reach the server.'}
 go.disabled=false});
</script></body></html>"""


def _login_page(note: str = "") -> HTMLResponse:
    days = hosted.keep_days()
    page = LOGIN.replace("__NOTE__", html.escape(note)).replace("__DAYS__", f"{days:g}")
    return HTMLResponse(page, headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"})


class _UI(StaticFiles):
    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        if r.headers.get("content-type", "").startswith("text/html"):
            r.headers["Cache-Control"] = "no-cache"
        return r


_ui = _UI(directory=DIST, html=True) if DIST.exists() else None


async def everything(request: Request) -> Response:
    path = request.url.path
    if ".." in path.split("/") or "\\" in path or "\x00" in path:
        return JSONResponse({"detail": "Bad address."}, status_code=400)
    uid = _who(request)
    fresh = None
    if uid is None and not path.startswith("/api/") and open_to_all():
        # open beta: whoever has the link is a new person in this browser, no code asked
        fresh = _guest(request)
        if fresh is None:
            return HTMLResponse("Too many new visitors from your network just now. Try again in a while.",
                                status_code=429, headers={"Retry-After": "600"})
        uid = fresh
    if not path.startswith("/api/"):
        if uid is None:
            open_ = bool(_codes("VIBECUT_INVITE_CODES") or _codes("VIBECUT_SHARED_CODES"))
            return _login_page("" if open_ else "The beta isn't open yet: no invite codes have been set.")
        if _ui is None:
            return PlainTextResponse("The app hasn't been built (cd web/frontend && npm run build).", status_code=503)
        r = await _ui.get_response(path.lstrip("/") or "index.html", request.scope) \
            if (DIST / path.lstrip("/")).is_file() else await _ui.get_response("index.html", request.scope)
        if fresh:
            r.set_cookie(COOKIE, make_cookie(fresh), max_age=int(session_seconds()), httponly=True,
                         samesite="lax", secure=_secure(request), path="/")
        return r
    if uid is None:
        return JSONResponse({"detail": "Enter your invite code first.", "signed_out": True}, status_code=401)
    if path.startswith("/api/_worker"):
        return JSONResponse({"detail": "Not found"}, status_code=404)
    if not _same_origin(request):
        return JSONResponse({"detail": "Not from this page."}, status_code=403)
    assert POOL is not None
    try:
        w = await POOL.get(uid)
    except Full:
        return JSONResponse({"detail": "The beta is full right now: everyone's editor is busy. "
                                       "Try again in a few minutes."}, status_code=503, headers={"Retry-After": "120"})
    except RuntimeError:
        return JSONResponse({"detail": "Your editor didn't start. Try again in a moment."}, status_code=503)
    POOL.touch(w)
    r = await forward(request, w)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Referrer-Policy"] = "same-origin"
    return r


async def _housekeeping() -> None:
    last_sweep = 0.0
    while True:
        await asyncio.sleep(30)
        try:
            assert POOL is not None
            await POOL.reap()
            if time.time() - last_sweep > 3600:
                last_sweep = time.time()
                got = await asyncio.to_thread(POOL.sweep)
                if got["people_deleted"] or got["tmp_deleted"]:
                    print(f"gateway: swept {got}", flush=True)
        except Exception as e:  # noqa: BLE001 -- housekeeping never takes the server down
            print(f"gateway: housekeeping: {e!r}", flush=True)


def _warm_songs() -> None:
    """VibeCut's own backup songs, rendered once for everyone (workers skip it)."""
    if os.environ.get("VIBECUT_BED", "1") == "0":
        return
    try:
        os.environ.setdefault("VIBECUT_SHARED_CACHE", str(data_root() / "shared"))
        from cutgrammar import songpack
        songpack.warm()
    except Exception as e:  # noqa: BLE001 -- the bed renders what's missing when it needs it
        print(f"gateway: song pack: {e!r}", flush=True)


@asynccontextmanager
async def lifespan(_: Starlette):
    global POOL
    _secret()                       # refuse to start unsigned
    POOL = Pool()
    n = len(_codes("VIBECUT_INVITE_CODES")) + len(_codes("VIBECUT_SHARED_CODES"))
    print(f"gateway: hosted beta up; data at {POOL.data}; {n} invite code(s); "
          f"AI {'on (capped)' if budget.ai_allowed() and os.environ.get('OPENAI_API_KEY') else 'off'}; "
          f"up to {max_workers()} people at once", flush=True)
    task = asyncio.create_task(_housekeeping())
    asyncio.get_running_loop().run_in_executor(None, _warm_songs)
    try:
        yield
    finally:
        task.cancel()
        POOL.stop_all()


METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]
app = Starlette(lifespan=lifespan, routes=[
    Route("/healthz", healthz),
    Route("/status/spend", spend_status),
    Route("/auth/enter", auth_enter, methods=["POST"]),
    Route("/auth/leave", auth_leave, methods=["POST"]),
    Route("/auth/me", auth_me),
    Route("/{rest:path}", everything, methods=METHODS),
])
