"""The hosted beta end to end, as a tester's browser meets it: two people, kept apart.

Starts the real server (`VIBECUT_HOSTED=1 python -m web.backend`, the command
.replit runs) on a free local port with an empty data folder, and talks to it
over HTTP only, as a browser would. Nothing is reached in-process.

**Ana** (an invite code): uploads seven clips (whole and in pieces) → they
are read → an edit planned by AI → a chat revision → the preview's picture
and sound → an export with a caption frame → the file downloaded and probed.

**Ben** (another code): the sample clips offered on Home → an edit by the
rules. Then every id Ana's work produced (project, clips, pictures, import /
make / export jobs, the exported file, her upload's path) is asked for with
Ben's session: none is there. And the other way round.

**Was a real model asked?** By default no, and the test says so: OpenAI is
played by a small server of this test's own (`OPENAI_BASE_URL`), so every
answer's record reads `live: false` and its endpoint is 127.0.0.1. What is
real is everything around the model: the key reaching the worker only
because `VIBECUT_HOSTED_AI=1`, the price shown first, the hold against the
caps, the cost read from the reply's usage, the record kept on the video.

**A failed AI step is a failed step.** The stand-in is told to fail: the
Make ends in an error that says so and offers a retry, *nothing* lands
(above all not the rules' edit under the AI's name), the try is on the
video's record as failed; the same Make again then works. The same for a
chat message.

    python tests/test_hosted_gateway.py

`--live` asks the real model instead (no stand-in, no failure injection).
It spends money on the key in OPENAI_API_KEY: about $0.10, never more than
the $0.50 per-person cap it sets. It refuses to run without `--spend-ok`,
which is the owner's yes, not a default.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

LIVE = "--live" in sys.argv
failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}", flush=True)
    if not cond:
        failures.append(name)


# ---------------------------------------------------------------------------
# OpenAI, played by this test

STAND = {"calls": [], "fail": 0, "chat_ops": [], "reply": "Tightened the first part."}


def _plan(n: int) -> dict:
    """A story for n offered moments: two chapters, the last moment as the hook."""
    hook = n if n > 2 else None
    nums = [k for k in range(1, n + 1) if k != hook]
    half = max(1, len(nums) // 2)
    a, b = nums[:half], nums[half:]
    chapters = [{"title": "Morning", "subtitle": "slow start", "clock": False,
                 "shots": [{"n": k, "role": "setup" if j == 0 else "step", "seconds": 2.0, "caption": ""}
                           for j, k in enumerate(a)]}]
    if b:
        chapters.append({"title": "Evening", "subtitle": "winding down", "clock": False,
                         "shots": [{"n": k, "role": "payoff" if j == len(b) - 1 else "step", "seconds": 2.0,
                                    "caption": "what a day" if j == len(b) - 1 else ""} for j, k in enumerate(b)]})
    return {"video_title": "A day out", "hook": hook, "chapters": chapters}


def _cut(sheet: list[str]) -> dict:
    """The AI editor's answer (editorial.py), read off the sheet it was sent: real clip
    numbers, and seconds that are inside each clip."""
    durs = {int(m.group(1)): float(m.group(2)) for t in sheet
            for m in [re.match(r"CLIP C(\d+) · .*? · ([\d.]+) s long", t)] if m}
    n = sorted(durs)

    def shot(c: int, caption: str = "") -> dict:
        return {"clip": c, "in": 1.0, "out": round(min(3.4, durs[c] - 0.2), 2), "why": "the middle of it",
                "sound": "under", "join": "auto", "caption": caption, "said": False}
    half = max(1, len(n) // 2)
    return {"video_title": "A day out", "music": "calm", "opening": "it opens on the first light",
            "ending": "it stops on the last place", "removed": "nothing",
            "sequences": [{"name": "Morning", "idea": "getting going", "title": "", "subtitle": "", "clock": False,
                           "shots": [shot(c) for c in n[:half]]},
                          {"name": "Evening", "idea": "the rest of the day", "title": "Evening", "subtitle": "winding down",
                           "clock": False, "shots": [shot(c, "what a day" if c == n[-1] else "") for c in n[half:]]}]}


PLANS = ("editor_cut", "story_plan")      # the AI editor plans by default; VIBECUT_EDITOR=chapters asks the other


class StandIn(BaseHTTPRequestHandler):
    def log_message(self, *a):   # quiet
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
        name = ((body.get("response_format") or {}).get("json_schema") or {}).get("name", "")
        STAND["calls"].append({"name": name, "auth": bool(self.headers.get("authorization")), "path": self.path})
        if STAND["fail"] > 0:
            STAND["fail"] -= 1
            return self._send(500, {"error": {"message": "the stand-in was told to fail"}})
        if name == "editor_cut":
            sheet = [p["text"] for p in body["messages"][-1]["content"] if p.get("type") == "text"]
            ans, usage = _cut(sheet), {"prompt_tokens": 9000, "completion_tokens": 2500}
        elif name == "story_plan":
            n = sum(1 for p in body["messages"][-1]["content"] if p.get("type") == "text" and p["text"].startswith("#"))
            ans, usage = _plan(n), {"prompt_tokens": 9000, "completion_tokens": 2500}
        elif name == "edit_check":
            ans, usage = {"summary": "It holds up.", "issues": [], "fixes": []}, {"prompt_tokens": 6000, "completion_tokens": 2000}
        else:
            ans = {"reply": STAND["reply"], "question": None, "choices": [], "direction": None, "ops": STAND["chat_ops"]}
            usage = {"prompt_tokens": 6000, "completion_tokens": 900}
        self._send(200, {"model": body.get("model"), "usage": usage,
                         "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(ans)}}]})

    def _send(self, status: int, obj: dict) -> None:
        raw = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


# ---------------------------------------------------------------------------
# a browser, more or less

BASE = ""


def call(method: str, path: str, who: str | None = None, body=None, data: bytes | None = None,
         headers: dict | None = None, timeout: float = 600) -> tuple[int, dict, bytes]:
    """-> (status, headers, body). `who`: a session cookie's value."""
    h = dict(headers or {})
    if who:
        h["cookie"] = f"vc_session={who}"
    if body is not None:
        data = json.dumps(body).encode()
        h["content-type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()
    except urllib.error.URLError as e:
        if isinstance(e.reason, (BrokenPipeError, ConnectionResetError)):
            return -1, {}, b""      # the server stopped listening part-way through what was being sent
        raise


def js(method: str, path: str, who: str | None = None, body=None, **kw) -> tuple[int, dict]:
    status, _h, raw = call(method, path, who, body, **kw)
    try:
        return status, json.loads(raw or b"{}")
    except ValueError:
        return status, {"raw": raw[:200].decode("latin-1")}


def enter(code: str, ip: str | None = None) -> tuple[int, str | None]:
    status, h, _ = call("POST", "/auth/enter", body={"code": code}, headers={"x-forwarded-for": ip} if ip else None)
    cookie = h.get("set-cookie", "")
    return status, (cookie.split("vc_session=", 1)[1].split(";", 1)[0] if "vc_session=" in cookie else None)


def until(get, done, tries: int = 2400, pause: float = 0.5):
    out = get()
    for _ in range(tries):
        if done(out):
            return out
        time.sleep(pause)
        out = get()
    return out


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def probe(path: Path) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                        "-of", "json", str(path)], capture_output=True, text=True)
    return json.loads(p.stdout or "{}")


def tail(path: Path, n: int = 25) -> str:
    try:
        return "\n".join(path.read_text(errors="replace").splitlines()[-n:])
    except OSError:
        return "(no log)"


# ---------------------------------------------------------------------------

def main() -> int:
    global BASE
    if LIVE and "--spend-ok" not in sys.argv:
        print("--live asks the real model and spends money on OPENAI_API_KEY (about $0.10, at most $0.50).\n"
              "That needs the owner's yes: run it again with --spend-ok once you have it.")
        return 2
    if LIVE and not os.environ.get("OPENAI_API_KEY"):
        print("--live needs OPENAI_API_KEY in the environment (never in a file).")
        return 2

    root = Path(tempfile.mkdtemp(prefix="vibecut-gateway-"))
    data = root / "data"
    stand = ThreadingHTTPServer(("127.0.0.1", 0), StandIn)
    threading.Thread(target=stand.serve_forever, daemon=True).start()

    port = free_port()
    BASE = f"http://127.0.0.1:{port}"
    env = dict(os.environ)
    env.update({
        "VIBECUT_HOSTED": "1", "VIBECUT_HOST": "127.0.0.1", "VIBECUT_PORT": str(port), "VIBECUT_DATA": str(data),
        "VIBECUT_SECRET": "a-test-secret-for-signing-0001",
        "VIBECUT_INVITE_CODES": "ana:ana-code-0001, ben:ben-code-0002", "VIBECUT_SHARED_CODES": "open-door-0003",
        "VIBECUT_BED": "0", "VIBECUT_REMIX_JUDGE": "0", "VIBECUT_MAX_WORKERS": "2", "VIBECUT_WORKER_START_S": "900",
        "VIBECUT_BODY_MB": "2", "VIBECUT_HOSTED_AI": "1", "VIBECUT_AI_USER_USD": "0.50", "VIBECUT_AI_TOTAL_USD": "1.00",
        "ANTHROPIC_API_KEY": "", "PYTHONUNBUFFERED": "1",
    })
    env.pop("PORT", None)
    env.pop("VIBECUT_LINKS", None)
    if not LIVE:
        # never the real endpoint, and never a real key: whatever this shell holds is replaced
        env["OPENAI_API_KEY"] = "stand-in-not-a-key"
        env["OPENAI_BASE_URL"] = f"http://127.0.0.1:{stand.server_address[1]}/v1"
    else:
        env.pop("OPENAI_BASE_URL", None)
    log = root / "server.log"
    with open(log, "wb") as out:
        server = subprocess.Popen([sys.executable, "-m", "web.backend"], cwd=str(REPO), env=env, stdout=out,
                                  stderr=subprocess.STDOUT)
    try:
        return run(root, data, server, log)
    finally:
        server.terminate()
        try:
            server.wait(timeout=20)
        except subprocess.TimeoutExpired:
            server.kill()
        stand.shutdown()
        if failures:
            print("\n--- server log ---\n" + tail(log, 40))
            for w in sorted(data.glob("users/*/worker.log")):
                print(f"\n--- {w.parent.name[:6]}…/worker.log ---\n" + tail(w, 30))
        shutil.rmtree(root, ignore_errors=True)


def run(root: Path, data: Path, server: subprocess.Popen, log: Path) -> int:
    print("the front door")
    up = until(lambda: (server.poll() is None and _ok("/healthz")), lambda ok: ok or server.poll() is not None, 600, 0.5)
    check("the server is up on its port and answers the health check", bool(up), tail(log, 5) if not up else "")
    if not up:
        return 1
    status, h, raw = call("GET", "/")
    check("with no session the page is the invite form, not the app", status == 200 and b"invite code" in raw.lower()
          and b"assets/" not in raw, str(status))
    status, body = js("GET", "/api/projects")
    check("and the API says to sign in", status == 401 and body.get("signed_out") is True, f"{status} {body}")
    check("a wrong code gets nobody in", enter("ana-code-0009", ip="203.0.113.9")[0] == 401)
    for _ in range(9):
        last = enter("guess-guess", ip="203.0.113.77")[0]
    check("many wrong tries from one address are stopped for a while", last == 429, str(last))
    s_ana, ana = enter("ana-code-0001")
    s_ben, ben = enter("ben-code-0002")
    check("an invite code gets a signed session", s_ana == 200 and s_ben == 200 and bool(ana) and bool(ben) and ana != ben)
    if not (ana and ben):
        return 1
    uid, exp, sig = ana.split(".")
    ben_uid = ben.split(".")[0]
    check("someone else's id under your own signature: signed out", js("GET", "/api/projects", f"{ben_uid}.{exp}.{sig}")[0] == 401)
    check("a later date under your own signature: signed out", js("GET", "/api/projects", f"{uid}.{int(exp) + 9}.{sig}")[0] == 401)

    print("Ana's editor starts")
    t0 = time.time()
    status, home = js("GET", "/api/projects", ana, timeout=1200)
    caps = home.get("capabilities") or {}
    check("her own copy of the app answers", status == 200 and caps.get("hosted") is True and home.get("projects") == [],
          f"{status} after {time.time() - t0:.0f} s")
    if status != 200:
        return 1
    status, _h, raw = call("GET", "/", ana)
    check("signed in, the page is the app", (status == 200 and b"assets/" in raw) or (status == 503 and b"been built" in raw),
          f"{status}" + (" (the page isn't built here: cd web/frontend && npm run build)" if status == 503 else ""))
    check("the worker's own endpoints aren't reachable from outside", call("GET", "/api/_worker/busy", ana)[0] == 404)
    status, _h, _ = call("POST", "/api/projects", ana, {"name": "x"}, headers={"origin": "https://evil.example"})
    check("a change asked for by another site's page is refused", status == 403, str(status))
    status, _h, _ = call("POST", "/api/chat", ana, data=b'{"message": "' + b"a" * (3 * 1024 * 1024) + b'"}',
                         headers={"content-type": "application/json"})
    check("a request body past the limit is refused (or the connection closed on it)", status in (413, -1), str(status))
    check("and the server is still there", js("GET", "/api/projects", ana)[0] == 200)

    print("upload")
    os.environ["VIBECUT_SHARED_CACHE"] = str(root / "made")
    from web.backend import sample_clips
    clips = sample_clips.ensure()
    js("POST", "/api/projects", ana, {"name": "Ana's day"})
    paths = []
    for i, src in enumerate(clips):
        blob = src.read_bytes()
        if i % 2 == 0:
            status, body = js("POST", "/api/upload", ana, data=blob, headers={"x-relpath": f"day/{src.name}", "x-batch": "day"})
        else:   # in pieces, as the hosted page sends them
            upid, size, piece = f"{i:08x}abcdef", len(blob), max(1, len(blob) // 3 + 1)
            for off in range(0, size, piece):
                status, body = js("POST", "/api/upload/chunk", ana, data=blob[off:off + piece], headers={
                    "x-relpath": f"day/{src.name}", "x-batch": "day", "x-upload": upid, "x-offset": str(off), "x-total": str(size)})
        paths.append(body.get("path"))
    ana_root = data / "users" / uid
    check("seven clips uploaded, whole and in pieces, into her own folder", all(paths) and all(
        str(ana_root) in os.path.realpath(p) and Path(p).read_bytes() == src.read_bytes() for p, src in zip(paths, clips)),
        f"{sum(bool(p) for p in paths)} of {len(clips)}")
    status, body = js("POST", "/api/upload", ana, data=b"#EXTM3U\n#EXTINF:5,\n/etc/passwd\n", headers={"x-relpath": "x.mp4"})
    check("a playlist dressed as a clip is refused", status == 400, f"{status} {body}")

    print("analyze")
    status, job = js("POST", "/api/import", ana, {"paths": paths})
    imp = job.get("id")
    job = until(lambda: js("GET", f"/api/jobs/{imp}", ana)[1], lambda j: j.get("stage") in ("done", "error"))
    status, proj = js("GET", "/api/project", ana)
    ana_clips = [c["id"] for c in proj.get("clips", [])]
    check("every clip was read by ffmpeg on the server", job.get("stage") == "done" and len(ana_clips) == 7
          and not job.get("errors"), json.dumps(job)[:200])
    if len(ana_clips) != 7:
        return 1
    pid = (js("GET", "/api/projects", ana)[1].get("open")) or ""

    print("AI edit")
    status, ai = js("GET", "/api/ai", ana)
    check("AI is on for this deployment, with her allowance", ai.get("available") is True and ai.get("on") is True
          and ai["budget"]["cap"] == 0.5 and ai["budget"]["spent"] == 0, json.dumps(ai))
    status, est = js("GET", "/api/make/estimate", ana)
    check("the price is shown before anything is sent", status == 200 and est.get("dollars", 0) > 0
          and est.get("moments", 0) > 0 and not STAND["calls"], json.dumps({k: est.get(k) for k in ("moments", "dollars", "plan", "check")}))
    want = {"format": "tall", "look": "cozy", "music": False, "ai_ok": est.get("dollars")}

    def make(who, body):
        status, mj = js("POST", "/api/make", who, body)
        if status != 200:
            return {"stage": "refused", "status": status, **mj}
        return until(lambda: js("GET", f"/api/make/{mj['id']}", who)[1], lambda j: j.get("stage") in ("done", "error"))

    if not LIVE:
        STAND["fail"] = 1
        bad = make(ana, want)
        status, sess = js("GET", "/api/session", ana)
        check("the model fails: the Make fails, and says so with a way on", bad.get("stage") == "error"
              and bool(bad.get("ai_failed")) and "Try again" in (bad.get("error") or "")
              and "without AI" in (bad.get("error") or ""), json.dumps(bad)[:300])
        check("the model really was asked (once)", len(STAND["calls"]) == 1 and STAND["calls"][0]["name"] in PLANS
              and STAND["calls"][0]["auth"], json.dumps(STAND["calls"]))
        check("nothing landed: no edit by the rules under the AI's name", sess.get("board") is None,
              "a board landed" if sess.get("board") else "")
        status, logd = js("GET", "/api/ai/log", ana)
        rows = logd.get("calls", [])
        check("the failed try is on the video's record as failed", len(rows) == 1 and rows[0]["kind"] == "make"
              and rows[0]["failed"] is True and bool(rows[0]["error"]), json.dumps(rows))

    made = make(ana, want)
    ai_made = made.get("ai") or {}
    check("the same Make again works: an edit planned by AI" if not LIVE else "an edit planned by AI",
          made.get("stage") == "done" and made.get("planner") == "ai" and ai_made.get("cost", 0) > 0,
          json.dumps({k: made.get(k) for k in ("stage", "planner", "error", "ai")})[:300])
    status, sess = js("GET", "/api/session", ana)
    board = sess.get("board") or {}
    beats = board.get("beats") or []
    check("it is on the timeline as chapters of her clips", len(beats) >= 1 and sess.get("timeline", {}).get("total", 0) > 3,
          f"{len(beats)} parts, {sess.get('timeline', {}).get('total')} s")
    if not beats:
        return 1
    if LIVE:
        check("the real model answered (live, api.openai.com)", ai_made.get("live") is True
              and ai_made.get("endpoint") == "api.openai.com", json.dumps(ai_made))
    else:
        check("its record says a stand-in answered, not the real model", ai_made.get("live") is False
              and ai_made.get("endpoint") == "127.0.0.1" and abs(ai_made.get("cost", 0) - 0.043) < 1e-6, json.dumps(ai_made))

    print("chat revision")
    status, cest = js("GET", "/api/chat/estimate", ana)
    top = (cest.get("usd") or [0, 0])[1]
    check("a message shows its price first", cest.get("on") is True and top > 0, json.dumps(cest)[:160])
    rev0, turns0 = sess["version"]["rev"], len(sess["turns"])
    if not LIVE:
        from web.backend import llm
        fields = llm.SCHEMA["properties"]["ops"]["items"]["required"]
        asked_for = {"op": "set_pace", "beat": beats[0]["id"], "direction": "tighter", "amount": "a_little"}
        STAND["chat_ops"] = [{k: asked_for.get(k) for k in fields}]
        status, body = js("POST", "/api/chat", ana, {"message": "make the first part a little tighter"})
        check("a message without its price isn't sent to the model", status == 409, f"{status} {str(body)[:120]}")
        STAND["fail"] = 1
        n_calls = len(STAND["calls"])
        status, body = js("POST", "/api/chat", ana, {"message": "make the first part a little tighter", "ai_ok": top})
        status2, sess2 = js("GET", "/api/session", ana)
        check("the model fails: the message fails, said as an error, nothing changed", status == 502
              and len(STAND["calls"]) == n_calls + 1 and sess2["version"]["rev"] == rev0 and len(sess2["turns"]) == turns0,
              f"{status} {str(body)[:160]}")
    status, sess = js("POST", "/api/chat", ana, {"message": "make the first part a little tighter", "ai_ok": top})
    turn = (sess.get("turns") or [{}])[-1]
    check("sent again it is answered: one more turn on the edit, with its cost", status == 200
          and len(sess.get("turns", [])) == turns0 + 1 and turn.get("kind") == "chat" and (turn.get("cost") or 0) > 0,
          f"{status} {json.dumps({k: turn.get(k) for k in ('kind', 'reply', 'cost')})[:200]}")
    if not LIVE:
        check("and the edit changed as asked", sess["version"]["rev"] != rev0 and turn.get("reply") == STAND["reply"]
              and bool(turn.get("diff") or turn.get("ops") or turn.get("lines")), json.dumps(turn)[:200])

    status, logd = js("GET", "/api/ai/log", ana)
    rows = logd.get("calls", [])
    status, ai = js("GET", "/api/ai", ana)
    total = round(sum(r["cost"] for r in rows), 4)
    print("    AI calls on this video: " + "; ".join(
        f"{r['kind']} ${r['cost']:.4f} {'FAILED' if r['failed'] else 'ok'} live={r['live']} via {r['endpoint']}" for r in rows))
    check("every AI call is on the record with its cost, and they add up to what she spent",
          {r["kind"] for r in rows} >= {"make", "chat"} and abs(total - logd.get("spent", -1)) < 0.002
          and abs(ai["budget"]["spent"] - total) < 0.002 and ai["budget"]["left"] < 0.5, f"rows {total}, spent {logd.get('spent')}, "
          f"allowance {json.dumps(ai['budget'])}")
    real = [r for r in rows if r.get("live")]
    if LIVE:
        check("the real model was invoked", len(real) >= 2, f"{len(real)} live calls")
        print(f"    REAL MODEL INVOKED: yes, {len(real)} calls to api.openai.com, ${total:.4f} read from the replies' usage.")
    else:
        check("no call is marked live", not real and all(r.get("endpoint") in ("127.0.0.1", None) for r in rows))
        print("    REAL MODEL INVOKED: no. Every answer came from this test's stand-in at 127.0.0.1 (live=false);\n"
              "    the dollar figures are the stand-in's token counts at the model's price, and nothing was spent.")

    print("preview")
    status, sess = js("GET", "/api/session", ana)
    items = sess.get("timeline", {}).get("items") or []
    first = next((it for it in items if it.get("clip_id") in ana_clips), {})
    status, h, raw = call("GET", f"/api/video/{first.get('clip_id')}", ana, headers={"range": "bytes=0-65535"})
    check("the picture: a clip of the edit streams by byte range", status == 206 and len(raw) == 65536
          and raw[4:8] == b"ftyp", f"{status}, {len(raw)} bytes")
    check("served as hers alone (no shared cache may keep it)", "public" not in h.get("cache-control", ""), h.get("cache-control", ""))
    audio = (sess.get("mix") or {}).get("audio")
    status, h, raw = call("GET", audio or "/api/mix/none.wav", ana)
    check("the sound: the edit's own mix", status == 200 and raw[:4] == b"RIFF" and len(raw) > 100_000, f"{status}, {len(raw)} bytes")
    thumb = next((s.get("thumb") for b in (sess.get("board") or {}).get("beats", []) for s in b.get("shots", []) if s.get("thumb")), None)
    if thumb:
        status, h, raw = call("GET", thumb if thumb.startswith("/") else "/" + thumb, ana)
        check("and its pictures", status == 200 and raw[:3] == b"\xff\xd8\xff", f"{status} {thumb}")

    print("export and download")
    status, ex = js("POST", "/api/export", ana, {"music": False})
    jid = ex.get("id")
    size = ex.get("size") or {}
    w, hgt = (size.get("w"), size.get("h")) if isinstance(size, dict) else (size[0], size[1])
    png = root / "frame.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-nostdin", "-f", "lavfi", "-i", f"color=c=black@0.0:s={w}x{hgt},format=rgba",
                    "-frames:v", "1", str(png)], check=True)
    status, _ = js("POST", f"/api/export/{jid}/frames/0", ana, data=png.read_bytes(), headers={"content-type": "image/png"})
    check("a caption frame drawn by the page is taken", status == 200, str(status))
    status, _ = js("POST", f"/api/export/{jid}/frames/1", ana, data=b"GIF89a not a png", headers={"content-type": "image/png"})
    check("one that isn't a PNG is not", status == 400, str(status))
    js("POST", f"/api/export/{jid}/start", ana, {"schedule": [{"frame": 0, "start": 0.5, "end": 1.5}]})
    ex = until(lambda: js("GET", f"/api/export/{jid}", ana)[1], lambda j: j.get("stage") in ("done", "error", "cancelled"))
    check("the export finishes on the server", ex.get("stage") == "done", json.dumps({k: ex.get(k) for k in ("stage", "error", "notes")})[:300])
    status, h, video = call("GET", f"/api/export/{jid}/file", ana)
    got = root / "download.mp4"
    got.write_bytes(video)
    info = probe(got)
    kinds = sorted(s.get("codec_type") for s in info.get("streams", []))
    dur = float((info.get("format") or {}).get("duration") or 0)
    check("the download is the whole file: a video with sound, as long as the timeline",
          status == 200 and kinds == ["audio", "video"] and abs(dur - float(ex.get("total") or 0)) < 0.2
          and len(video) == int(h.get("content-length") or len(video)),
          f"{status}, {len(video)} bytes, {kinds}, {dur:.2f} s against {ex.get('total')} s")
    saved = ex.get("path") or ""
    check("kept in her own folder on the server", str(ana_root) in os.path.realpath(saved) and Path(saved).read_bytes() == video)
    check("desktop-only ways out are refused, not broken", js("POST", f"/api/export/{jid}/reveal", ana)[0] == 403
          and js("POST", f"/api/export/{jid}/photos", ana)[0] == 403)

    print("Ben: the sample clips, an edit by the rules")
    calls_before = len(STAND["calls"])
    status, sm = js("POST", "/api/sample", ben, timeout=1800)
    check("the sample clips arrive as his own uploads", status == 200 and len(sm.get("paths", [])) == 7
          and all(str(data / "users" / ben_uid) in os.path.realpath(p) for p in sm.get("paths", [])), f"{status} {str(sm)[:160]}")
    status, job = js("POST", "/api/import", ben, {"paths": sm.get("paths", [])})
    ben_imp = job.get("id")
    until(lambda: js("GET", f"/api/jobs/{ben_imp}", ben)[1], lambda j: j.get("stage") in ("done", "error"))
    plain = make(ben, {"format": "tall", "look": "cozy", "music": False})
    status, bsess = js("GET", "/api/session", ben)
    check("made without AI: by the rules, said so, and the model not asked", plain.get("stage") == "done"
          and plain.get("planner") == "rules" and not plain.get("ai") and bool(bsess.get("board"))
          and len(STAND["calls"]) == calls_before and js("GET", "/api/ai/log", ben)[1].get("calls") == [],
          json.dumps({k: plain.get(k) for k in ("stage", "planner", "error")}))
    ben_pid = js("GET", "/api/projects", ben)[1].get("open")
    ben_clip = (js("GET", "/api/project", ben)[1].get("clips") or [{}])[0].get("id")

    print("kept apart")
    mine = js("GET", "/api/projects", ben)[1]
    check("Ben's list has his video and not hers", [p["id"] for p in mine.get("projects", [])] == [ben_pid]
          and pid not in json.dumps(mine) and "Ana" not in json.dumps(mine), json.dumps([p.get("name") for p in mine.get("projects", [])]))
    asks = [
        ("open her project", "POST", f"/api/projects/{pid}/open", None),
        ("rename her project", "PATCH", f"/api/projects/{pid}", {"name": "mine now"}),
        ("delete her project", "DELETE", f"/api/projects/{pid}", None),
        ("delete her project's family", "DELETE", f"/api/projects/{pid}?family=true", None),
        ("her project's picture", "GET", f"/api/projects/{pid}/picture", None),
        ("her project's poster", "GET", f"/api/projects/{pid}/poster", None),
        ("a clip of hers", "GET", f"/api/video/{ana_clips[0]}", None),
        ("a sample frame of her clip", "GET", f"/api/samples/{ana_clips[0]}/0", None),
        ("her import job", "GET", f"/api/jobs/{imp}", None),
        ("her make job", "GET", f"/api/make/{made.get('id')}", None),
        ("her export job", "GET", f"/api/export/{jid}", None),
        ("her exported file", "GET", f"/api/export/{jid}/file", None),
        ("cancel her export", "POST", f"/api/export/{jid}/cancel", None),
        ("the words to post her export with", "GET", f"/api/export/{jid}/share", None),
        ("a still of her export", "GET", f"/api/export/{jid}/still/500", None),
        ("her sound mix", "GET", audio or "/api/mix/x.wav", None),
    ]
    if thumb:
        asks.append(("a picture of her clip", "GET", thumb if thumb.startswith("/") else "/" + thumb, None))
    for name, method, path, body in asks:
        status, _h, raw = call(method, path, ben, body)
        if method == "DELETE":
            # deleting an id that isn't in his folder deletes nothing and answers with his own list
            check(f"Ben asks to {name}: nothing of hers is touched or shown", status == 404
                  or (status == 200 and pid.encode() not in raw and b"Ana" not in raw), f"{status} {raw[:80]!r}")
        else:
            check(f"Ben asks for {name}: not there", status == 404, f"{status} {raw[:80]!r}")
    for name, body, path in [
        ("import her upload by its path", {"paths": [paths[0]]}, "/api/import"),
        ("put her export under his video as sound", {"label": "x", "ops": [{"op": "add_audio", "path": saved, "at": 0}]}, "/api/ops"),
        ("use her clip as a reference", {"source": paths[0]}, "/api/references"),
        ("narrate with her clip", {"path": paths[0]}, "/api/voiceover"),
    ]:
        status, got_ = js("POST", path, ben, body)
        check(f"Ben tries to {name}: refused", status == 403, f"{status} {str(got_)[:100]}")
    status, got_ = js("GET", f"/api/video/{ben_clip}", ana)
    check("and the other way round: his clip isn't there for her", status == 404, str(status))
    check("nor his project", js("POST", f"/api/projects/{ben_pid}/open", ana)[0] == 404)

    status, after = js("GET", "/api/session", ana)
    names = [p["name"] for p in js("GET", "/api/projects", ana)[1].get("projects", [])]
    check("after all that her video is as she left it", status == 200 and after["version"]["rev"] == sess["version"]["rev"]
          and names == ["Ana's day"] and call("GET", f"/api/export/{jid}/file", ana)[2] == video, json.dumps(names))
    people = sorted(p.name for p in (data / "users").iterdir())
    hers = {str(p) for p in ana_root.rglob("*.mp4")}
    his = {str(p) for p in (data / "users" / ben_uid).rglob("*.mp4")}
    check("on disk: two people, two folders, nothing of one inside the other", people == sorted([uid, ben_uid])
          and hers and his and not (hers & his), f"{len(people)} folders, {len(hers)} / {len(his)} files")
    kept = (data / "spend.json").exists() and json.loads((data / "spend.json").read_text())
    check("one shared ledger holds what everyone's AI cost", bool(kept) and abs(kept.get("spent", -1) - total) < 0.002
          and kept.get("held", 1) < 1e-9, json.dumps(kept))
    leaked = [k for k in ("server.log", f"users/{uid}/worker.log", f"users/{ben_uid}/worker.log")
              if env_key() and env_key() in ((data / k) if k != "server.log" else log).read_text(errors="replace")]
    check("the key is in no log", not leaked, str(leaked))
    keyed = b"stand-in-not-a-key" in json.dumps([home, ai, logd, after]).encode()
    check("and in nothing the page was sent", not keyed)

    print("room and leaving")
    s3, guest = enter("open-door-0003")
    status, body = js("GET", "/api/projects", guest)
    check("a third person while two editors are busy is told the beta is full, not given someone's",
          s3 == 200 and status == 503 and "full" in str(body), f"{status} {str(body)[:120]}")
    status, h, _ = call("POST", "/auth/leave", ana)
    check("signing out clears the session", status == 200 and "vc_session=" in h.get("set-cookie", "")
          and ("Max-Age=0" in h.get("set-cookie", "") or "expires=" in h.get("set-cookie", "").lower()), h.get("set-cookie", ""))

    print(f"\n{'all passed' if not failures else f'{len(failures)} failed: ' + ', '.join(failures)}")
    return 1 if failures else 0


def env_key() -> str:
    return os.environ.get("OPENAI_API_KEY", "") if LIVE else "stand-in-not-a-key"


def _ok(path: str) -> bool:
    try:
        return call("GET", path, timeout=5)[0] == 200
    except OSError:
        return False


if __name__ == "__main__":
    sys.exit(main())
