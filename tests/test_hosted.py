"""A hosted copy: no request reaches a file that isn't the person's, and the limits hold.

`VIBECUT_HOSTED=1` (hosted.py, budget.py, gateway.py's cookie). Everything
here runs in this process, with no network and no model; people being kept
apart *between* workers is tests/test_hosted_gateway.py.

Each refusal is paired with the same request that should pass, so a rule
that refuses everything doesn't count as safe:

- files: what an upload really is (a playlist named .mp4 is refused, the same
  bytes of a real clip are kept), names, whose a path is (inside the root,
  outside it, out through a symlink, out through ..);
- the request firewall: a path anywhere in a body or a query, the keys that
  carry sources, the plain words those keys also carry;
- links: off unless switched on, and then never a private address;
- the spend caps: held before a call, so over the cap the model is never
  asked; settled with what the call cost, also when it failed; a person's
  cap and everyone's;
- the session cookie: signed, dated, gone when its code is removed;
- through the API: import, ops, voiceover, references, templates, the
  desktop-only endpoints; upload size, count and quota; an upload in pieces;
- every ffmpeg run is bounded; left-over files are swept; people who don't
  come back are deleted after the days the invite form says.

    python tests/test_hosted.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

if __name__ == "__main__":   # the indexer's worker processes re-run this file: they keep this cache
    _root = tempfile.mkdtemp(prefix="vibecut-hosted-")
    os.environ["VIBECUT_CACHE"] = os.path.join(_root, "me", "cache")
    os.environ["VIBECUT_EXPORTS"] = os.path.join(_root, "me", "exports")
    os.environ["VIBECUT_TEST_ROOT"] = _root
    os.makedirs(os.environ["VIBECUT_CACHE"], exist_ok=True)
    os.makedirs(os.environ["VIBECUT_EXPORTS"], exist_ok=True)
os.environ["VIBECUT_HOSTED"] = "1"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ.pop("VIBECUT_HOSTED_AI", None)
os.environ.pop("VIBECUT_LINKS", None)
os.environ.pop("VIBECUT_WORKER_TOKEN", None)
os.environ.setdefault("VIBECUT_BED", "0")
os.environ["VIBECUT_REMIX_JUDGE"] = "0"
os.environ["VIBECUT_SECRET"] = "a-test-secret-for-signing-0001"
os.environ["VIBECUT_INVITE_CODES"] = "ana:first-code-123, ben:second-code-456"
os.environ["VIBECUT_SHARED_CODES"] = "everyone-789"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def refused(fn) -> str | None:
    from web.backend import hosted
    try:
        fn()
    except hosted.Refused as e:
        return e.detail
    return None


def clip(path: Path, seconds: float = 2.0, colour: str = "teal") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-nostdin", "-f", "lavfi", "-i",
                    f"testsrc2=s=320x180:r=30:d={seconds}", "-f", "lavfi", "-i", f"sine=f=330:d={seconds}",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                    str(path)], check=True)
    return path


# ---------------------------------------------------------------------------

def files_tests(root: Path) -> None:
    from web.backend import hosted
    print("what a file really is")
    real = clip(root / "elsewhere" / "real.mp4")
    head = real.read_bytes()[:64]
    playlist = b"#EXTM3U\n#EXT-X-MEDIA-SEQUENCE:0\n#EXTINF:10.0,\nfile:///etc/passwd\n#EXT-X-ENDLIST\n"
    concat = b"ffconcat version 1.0\nfile '/etc/passwd'\n"
    check("a real clip is a video", hosted.sniff(head) == "video" and hosted.kind_ok("a.mp4", head))
    check("a playlist named .mp4 is not", hosted.sniff(playlist) is None and not hosted.kind_ok("a.mp4", playlist))
    check("nor an ffconcat list", not hosted.kind_ok("a.mov", concat))
    check("a jpeg is a jpeg, and not a video", hosted.kind_ok("a.jpg", b"\xff\xd8\xff\xe0" + b"\0" * 20)
          and not hosted.kind_ok("a.mp4", b"\xff\xd8\xff\xe0" + b"\0" * 20))
    check("a png by its first bytes", hosted.kind_ok("a.png", b"\x89PNG\r\n\x1a\n" + b"\0" * 20))
    check("an svg named .png is refused", not hosted.kind_ok("a.png", b"<svg xmlns='http://www.w3.org/2000/svg'>"))

    print("names")
    check("a name keeps only its name", hosted.safe_name("../../etc/passwd") == "passwd"
          and hosted.safe_name("..\\..\\boot.ini") == "boot.ini" and hosted.safe_name(".hidden.mp4") == "hidden.mp4"
          and hosted.safe_name("a\x00b\n.mp4") == "ab.mp4" and hosted.safe_name("") == "clip",
          repr([hosted.safe_name("../../etc/passwd"), hosted.safe_name(".hidden.mp4")]))
    check("an ordinary name is unchanged", hosted.safe_name("IMG_4492 copy.MOV") == "IMG_4492 copy.MOV")

    print("whose a path is")
    mine = Path(os.environ["VIBECUT_CACHE"]) / "uploads" / "b" / "mine.mp4"
    mine.parent.mkdir(parents=True, exist_ok=True)
    mine.write_bytes(real.read_bytes())
    link = mine.parent / "out.mp4"
    if link.is_symlink():
        link.unlink()
    os.symlink(real, link)
    check("inside the root: the person's", hosted.owned(mine) and hosted.own(str(mine)) == str(mine))
    check("outside it: not", not hosted.owned(real) and refused(lambda: hosted.own(str(real))) is not None)
    check("out through a symlink: not", not hosted.owned(link))
    check("out through ..: not", not hosted.owned(str(mine.parent / ".." / ".." / ".." / ".." / "elsewhere" / "real.mp4")))
    check("the server's own files: not", not hosted.owned("/etc/passwd") and not hosted.owned("~/.ssh/id_rsa"))
    check("the root's sibling with the same prefix: not",
          not hosted.owned(os.environ["VIBECUT_CACHE"] + "-other/x.mp4"))

    print("the request firewall")
    ok = {"ops": [{"op": "overlay_style", "source": "defaults", "template": "bold"},
                  {"op": "add_overlay", "text": "7:40 am · walk to class / lunch", "kind": "caption"},
                  {"op": "add_audio", "path": str(mine)}],
          "label": "and/or", "message": "make the intro shorter, e.g. 2/3 of it", "paths": [str(mine)],
          "file": "take-001.wav", "links": []}
    check("an ordinary request passes", refused(lambda: hosted.scan(ok)) is None, str(refused(lambda: hosted.scan(ok))))
    for name, bad in [
        ("a server file anywhere in a body", {"ops": [{"op": "x", "note": "/etc/passwd"}]}),
        ("the server's home folder", {"message": "~/"}),
        ("a home path under a source key, there or not", {"folder": "~/.ssh/nothing-here"}),
        ("someone else's file under paths", {"paths": [str(real)]}),
        ("a file: address", {"anything": "file:///etc/passwd"}),
        ("ffmpeg's own concat: address", {"source": "concat:/etc/passwd|/etc/hosts"}),
        ("a climb out under a source key", {"source": "uploads/../../../../etc/passwd"}),
        ("a symlink that leaves", {"path": str(link)}),
        ("deep inside lists", {"a": [[{"b": [str(real)]}]]}),
    ]:
        check(name + ": refused", refused(lambda b=bad: hosted.scan(b)) is not None)

    print("desktop-only")
    for m, p in [("POST", "/api/music/folder"), ("POST", "/api/export/ab12/photos"), ("POST", "/api/export/ab12/reveal"),
                 ("POST", "/api/youtube/connect"), ("POST", "/api/export/ab12/youtube"),
                 ("POST", "/api/export/ab12/youtube/prepare")]:
        check(f"{m} {p}: refused", bool(hosted.desktop_only(m, p)))
    for m, p in [("GET", "/api/youtube"), ("GET", "/api/export/ab12/file"), ("POST", "/api/export"),
                 ("GET", "/api/music/options"), ("POST", "/api/make")]:
        check(f"{m} {p}: allowed", hosted.desktop_only(m, p) is None)


def link_tests() -> None:
    from web.backend import hosted
    print("links")
    check("off by default: any link refused", "switched off" in (refused(lambda: hosted.check_link("https://93.184.216.34/v")) or ""))
    os.environ["VIBECUT_LINKS"] = "1"
    try:
        check("switched on: a public address passes", refused(lambda: hosted.check_link("https://93.184.216.34/v")) is None)
        for url in ("http://127.0.0.1:8765/api/session", "http://localhost/x", "http://169.254.169.254/latest/meta-data/",
                    "http://10.0.0.5/", "http://192.168.1.1/", "http://[::1]/", "http://0.0.0.0/",
                    "ftp://93.184.216.34/x", "http:///nohost"):
            check(f"{url}: refused", refused(lambda u=url: hosted.check_link(u)) is not None)
        check("a private link under a source key is refused by the firewall",
              refused(lambda: hosted.scan({"links": ["http://127.0.0.1:1/x"]})) is not None)
    finally:
        os.environ.pop("VIBECUT_LINKS", None)


def budget_tests(root: Path) -> None:
    from web.backend import budget, oai
    print("the spend caps")
    os.environ["VIBECUT_LEDGER"] = str(root / "ledger.json")
    os.environ["VIBECUT_AI_USER_USD"] = "0.10"
    os.environ["VIBECUT_AI_TOTAL_USD"] = "0.15"
    asked: list[dict] = []

    def post(url, body, headers):
        asked.append(body)
        return {"model": "gpt-6.1-sol", "choices": [{"finish_reason": "stop", "message": {"content": "{\"ok\": true}"}}],
                "usage": {"prompt_tokens": 1000, "completion_tokens": 500}}      # $0.007

    def ask(max_tokens=4000, p=post):
        return oai.ask_json("s", [{"type": "text", "text": "hi"}], {"type": "object"}, "t", max_tokens=max_tokens, post=p)

    os.environ["OPENAI_API_KEY"] = "not-a-real-key"
    try:
        e = None
        try:
            ask()
        except oai.OAIError as x:
            e = x
        check("AI is off on a hosted copy until the owner turns it on: not asked", e is not None and not asked, str(e))
        check("a key alone isn't a yes", not oai.has_key() and not oai.enabled())

        os.environ["VIBECUT_HOSTED_AI"] = "1"
        check("turned on for the deployment: the key counts", oai.has_key())
        _ans, usage = ask()
        st = budget.state()
        check("a call is asked, and marked a stand-in, never live", len(asked) == 1 and usage["live"] is False
              and usage["endpoint"] == "stand-in", json.dumps({k: usage.get(k) for k in ("live", "endpoint", "cost")}))
        check("what it cost is on both ledgers, the hold gone", abs(st["user_spent"] - 0.007) < 1e-6
              and abs(st["total_spent"] - 0.007) < 1e-6 and abs(st["user_left"] - 0.093) < 1e-6, json.dumps(st))

        n = len(asked)
        e = None
        try:
            ask(max_tokens=12000)      # could cost $0.12: more than the $0.093 left
        except oai.OAIError as x:
            e = x
        check("a call that could pass the person's cap is never made", e is not None and len(asked) == n
              and "allowance" in str(e), str(e))
        check("and nothing stays held", abs(budget.state()["user_left"] - 0.093) < 1e-6, json.dumps(budget.state()))

        def broken(url, body, headers):
            asked.append(body)
            raise oai.OAIError("OpenAI is busy (HTTP 500)")
        e = None
        try:
            ask(p=broken)
        except oai.OAIError as x:
            e = x
        check("a failed call gives its hold back", e is not None and abs(budget.state()["user_left"] - 0.093) < 1e-6,
              json.dumps(budget.state()))

        # someone else: their own ledger, the same shared one
        mine = os.environ["VIBECUT_CACHE"]
        os.environ["VIBECUT_CACHE"] = str(root / "other" / "cache")
        os.environ["VIBECUT_AI_TOTAL_USD"] = "0.05"
        try:
            e, n = None, len(asked)
            for _ in range(12):
                try:
                    ask(max_tokens=1000)        # each could cost a cent, and costs $0.007
                except oai.OAIError as x:
                    e = x
                    break
            st = budget.state()
            check("everyone's cap stops the next person, who has room of their own",
                  e is not None and "shared" in str(e) and st["user_left"] > 0.04 and 0 < len(asked) - n < 12,
                  f"{e}; {json.dumps(st)}")
            check("the total is never passed", st["total_spent"] <= 0.05 + 1e-9, json.dumps(st))
        finally:
            os.environ["VIBECUT_CACHE"] = mine
    finally:
        os.environ["OPENAI_API_KEY"] = ""
        os.environ.pop("VIBECUT_HOSTED_AI", None)
        for k in ("VIBECUT_LEDGER", "VIBECUT_AI_USER_USD", "VIBECUT_AI_TOTAL_USD"):
            os.environ.pop(k, None)


def cookie_tests() -> None:
    from web.backend import gateway as gw
    print("the session cookie")
    ana, ben = gw.enter("first-code-123"), gw.enter("second-code-456")
    check("a code lets its person in, the same person each time", ana and ana == gw.enter(" first-code-123 ") and ana != ben)
    check("a wrong, short or empty code lets nobody in", gw.enter("first-code-124") is None and gw.enter("ana") is None
          and gw.enter("") is None and gw.enter("ana:first-code-123") is None)
    g1, g2 = gw.enter("everyone-789"), gw.enter("everyone-789")
    check("a shared code: each browser its own person", g1 and g2 and g1 != g2 and g1[0] == "g")
    c = gw.make_cookie(ana)
    check("the cookie proves who", gw.read_cookie(c) == ana)
    uid, exp, sig = c.split(".")
    check("another person's id under this signature: no", gw.read_cookie(f"{ben}.{exp}.{sig}") is None)
    check("a later date under this signature: no", gw.read_cookie(f"{uid}.{int(exp) + 99999}.{sig}") is None)
    check("a made-up signature, junk, nothing: no", gw.read_cookie(f"{uid}.{exp}.{'0' * 40}") is None
          and gw.read_cookie("x.y.z") is None and gw.read_cookie("") is None and gw.read_cookie(None) is None)
    old = int(time.time()) - 5
    check("a cookie past its date: no", gw.read_cookie(f"{uid}.{old}.{gw._sign(uid, old)}") is None)
    check("an id that isn't one (a path): no", gw.read_cookie(f"../x.{exp}.{gw._sign('../x', int(exp))}") is None)
    os.environ["VIBECUT_SECRET"] = "another-secret-entirely-0002"
    check("signed with another secret: no", gw.read_cookie(c) is None)
    os.environ["VIBECUT_SECRET"] = "a-test-secret-for-signing-0001"
    os.environ["VIBECUT_INVITE_CODES"] = "ben:second-code-456"
    check("a code the owner removed no longer gets in, the other still does",
          gw.read_cookie(c) is None and gw.read_cookie(gw.make_cookie(ben)) == ben)
    os.environ["VIBECUT_INVITE_CODES"] = "ana:first-code-123, ben:second-code-456"


def gate_tests() -> None:
    """The worker only answers the gateway: Firewall on a tiny app, with a token."""
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route
    from starlette.testclient import TestClient
    from web.backend import hosted
    print("the worker's door")

    async def echo(request):
        return JSONResponse({"got": (await request.body()).decode()})
    os.environ["VIBECUT_WORKER_TOKEN"] = "tok-123"
    try:
        inner = Starlette(routes=[Route("/api/echo", echo, methods=["GET", "POST"])])
        c = TestClient(hosted.Firewall(inner))
        check("no token: refused", c.get("/api/echo").status_code == 403)
        check("a wrong token: refused", c.get("/api/echo", headers={"x-vibecut-gate": "tok-124"}).status_code == 403)
        r = c.post("/api/echo", json={"message": "hello"}, headers={"x-vibecut-gate": "tok-123"})
        check("the gateway's token: answered, the body handed on whole", r.status_code == 200
              and json.loads(r.json()["got"]) == {"message": "hello"}, r.text)
        r = c.post("/api/echo", json={"path": "/etc/passwd"}, headers={"x-vibecut-gate": "tok-123"})
        check("with the token a server path is still refused", r.status_code == 403, r.text)
    finally:
        os.environ.pop("VIBECUT_WORKER_TOKEN", None)


def wait(c, job: dict) -> dict:
    for _ in range(2400):
        if job["stage"] in ("done", "error"):
            return job
        time.sleep(0.25)
        job = c.get(f"/api/jobs/{job['id']}").json()
    raise RuntimeError("import never finished")


def api_tests(root: Path) -> None:
    from fastapi.testclient import TestClient
    import web.backend.app as backend
    from web.backend import hosted
    print("through the app")
    real = root / "elsewhere" / "real.mp4"
    data = real.read_bytes()
    uploads = Path(os.environ["VIBECUT_CACHE"]) / "uploads"
    with TestClient(backend.app) as c:
        caps = c.get("/api/projects").json()["capabilities"]
        check("the page is told it is hosted, and the limits", caps.get("hosted") is True
              and caps["limits"]["upload_mb"] == 500 and caps["limits"]["links"] is False, json.dumps(caps.get("limits")))
        check("no cloud mirror, no YouTube posting, no links", not caps.get("cloud") and not caps.get("youtube")
              and not caps.get("links"))
        c.post("/api/projects", json={"name": "Mine"})

        print("uploads")
        r = c.post("/api/upload", content=data, headers={"x-relpath": "day/IMG_0001.mp4", "x-batch": "b1"})
        mine = r.json().get("path", "")
        check("a clip is kept under the person's own uploads", r.status_code == 200 and hosted.owned(mine)
              and Path(mine).read_bytes() == data, r.text[:200])
        r = c.post("/api/upload", content=data, headers={"x-relpath": "..%2F..%2F..%2Fevil.mp4", "x-batch": "../../x"})
        p = r.json().get("path", "")
        check("a name with folders in it lands inside all the same", r.status_code == 200 and hosted.owned(p)
              and Path(p).name == "evil.mp4" and str(uploads) in os.path.realpath(p), p)
        before = hosted.tree_bytes(uploads)[1]
        r = c.post("/api/upload", content=b"#EXTM3U\n#EXTINF:10,\n/etc/passwd\n", headers={"x-relpath": "clip.mp4"})
        check("a playlist named .mp4: refused and not kept", r.status_code == 400
              and hosted.tree_bytes(uploads)[1] == before, f"{r.status_code} {r.text[:120]}")
        r = c.post("/api/upload", content=data, headers={"x-relpath": "notes.txt"})
        check("not a video or photo by name: refused", r.status_code == 400)

        os.environ["VIBECUT_UPLOAD_MB"] = "0.01"        # 10 KB
        try:
            r = c.post("/api/upload", content=data, headers={"x-relpath": "big.mp4"})
            check("larger than a clip may be: refused before it is written", r.status_code == 413
                  and hosted.tree_bytes(uploads)[1] == before, f"{r.status_code} {r.text[:120]}")

            def gen():
                for k in range(0, len(data), 4096):
                    yield data[k:k + 4096]
            r = c.post("/api/upload", content=gen(), headers={"x-relpath": "big.mp4"})     # no length declared
            check("the same with no size given: stopped as it streams, nothing left", r.status_code == 413
                  and hosted.tree_bytes(uploads)[1] == before, f"{r.status_code} {r.text[:120]}")
            r = c.post("/api/upload/chunk", content=data[:100], headers={
                "x-relpath": "big.mp4", "x-upload": "abcdef0123", "x-offset": "0", "x-total": str(len(data))})
            check("in pieces: refused by its whole size", r.status_code == 413, f"{r.status_code} {r.text[:120]}")
        finally:
            os.environ.pop("VIBECUT_UPLOAD_MB", None)

        os.environ["VIBECUT_UPLOAD_FILES"] = str(before)
        try:
            r = c.post("/api/upload", content=data, headers={"x-relpath": "one-more.mp4"})
            check("more files than one person may keep: refused", r.status_code == 413 and "uploaded files" in r.text,
                  f"{r.status_code} {r.text[:120]}")
        finally:
            os.environ.pop("VIBECUT_UPLOAD_FILES", None)
        os.environ["VIBECUT_USER_GB"] = "0.00001"       # about 10 KB
        try:
            r = c.post("/api/upload", content=data, headers={"x-relpath": "one-more.mp4"})
            check("past the person's space: refused", r.status_code == 413 and "space" in r.text,
                  f"{r.status_code} {r.text[:120]}")
        finally:
            os.environ.pop("VIBECUT_USER_GB", None)
        r = c.post("/api/upload", content=data, headers={"x-relpath": "one-more.mp4"})
        check("with the limits back, the same upload is kept", r.status_code == 200)

        print("an upload in pieces")
        third = len(data) // 3
        pieces = [(0, data[:third]), (third, data[third:2 * third]), (2 * third, data[2 * third:])]
        h = {"x-relpath": "pieces.mp4", "x-upload": "0123456789abcdef", "x-total": str(len(data)), "x-batch": "b2"}
        r0 = c.post("/api/upload/chunk", content=pieces[0][1], headers={**h, "x-offset": "0"})
        check("the first piece: it says how much it has", r0.status_code == 200 and r0.json() == {"have": third}, r0.text)
        r = c.post("/api/upload/chunk", content=pieces[2][1], headers={**h, "x-offset": str(pieces[2][0])})
        check("a piece out of order: not written, told where the file stands", r.status_code == 409
              and r.json().get("have") == third, r.text)
        c.post("/api/upload/chunk", content=pieces[1][1], headers={**h, "x-offset": str(third)})
        r = c.post("/api/upload/chunk", content=pieces[2][1], headers={**h, "x-offset": str(2 * third)})
        whole = r.json().get("path", "")
        check("the last piece finishes the same file, byte for byte", r.status_code == 200 and hosted.owned(whole)
              and Path(whole).read_bytes() == data and not (uploads / "parts" / "0123456789abcdef.part").exists(), r.text[:200])
        r = c.post("/api/upload/chunk", content=b"#EXTM3U\n/etc/passwd\n" + b" " * 50,
                   headers={**h, "x-upload": "fedcba9876543210", "x-offset": "0", "x-total": "5000"})
        check("a first piece that isn't a clip: refused, nothing kept", r.status_code == 400
              and not (uploads / "parts" / "fedcba9876543210.part").exists(), f"{r.status_code} {r.text[:120]}")
        r = c.post("/api/upload/chunk", content=b"x", headers={**h, "x-upload": "../../etc/x", "x-offset": "0"})
        check("an upload id that is a path: refused", r.status_code == 400)

        print("paths in requests")
        for name, method, url, body in [
            ("import a server file", "post", "/api/import", {"paths": ["/etc/passwd"]}),
            ("import someone else's clip", "post", "/api/import", {"paths": [str(real)]}),
            ("import a folder by its path", "post", "/api/import", {"folder": str(real.parent)}),
            ("import a folder of your own by path", "post", "/api/import", {"folder": str(uploads)}),
            ("a sound strip from a server file", "post", "/api/ops",
             {"label": "x", "ops": [{"op": "add_audio", "path": str(real), "at": 0}]}),
            ("a voiceover by a server path", "post", "/api/voiceover", {"path": str(real)}),
            ("a reference by a server path", "post", "/api/references", {"source": str(real)}),
            ("a template from a server file", "post", "/api/templates/learn", {"source": str(real), "name": "t"}),
            ("a trending sound from a server file", "post", "/api/music/trend", {"source": str(real)}),
            ("polish a server file", "post", "/api/polish/open", {"path": str(real)}),
            ("a remix from server files", "post", "/api/remix", {"refs": [str(real)]}),
            ("a vibe from server files", "post", "/api/vibes", {"niche": "n", "links": [str(real)] * 3}),
            ("a link, with links off", "post", "/api/references", {"source": "https://93.184.216.34/v"}),
            ("a music folder", "post", "/api/music/folder", {"path": str(uploads)}),
            ("Show in Finder", "post", "/api/export/abc123/reveal", {}),
            ("Save to Photos", "post", "/api/export/abc123/photos", {}),
            ("YouTube sign-in", "post", "/api/youtube/connect", {}),
        ]:
            r = getattr(c, method)(url, json=body)
            check(f"{name}: refused", r.status_code in (400, 403) and r.status_code != 200, f"{r.status_code} {r.text[:110]}")
        r = c.post("/api/import", content=json.dumps({"paths": ["/etc/passwd"]}).encode())      # no content type
        check("JSON sent with no content type isn't read as JSON, so nothing slips past unread",
              r.status_code in (400, 403, 415, 422), f"{r.status_code} {r.text[:120]}")
        r = c.post("/api/ops", json={"label": "x", "ops": [{"op": "add_overlay", "kind": "caption", "text": "/"}]})
        check("a lone slash in a caption isn't mistaken for a path", r.status_code != 403, f"{r.status_code} {r.text[:120]}")
        r = c.get("/api/session", params={"path": "/etc/passwd"})
        check("a server path in a query: refused", r.status_code == 403)
        for url in ("/api/thumbs/%2e%2e/%2e%2e/passwd.jpg", "/api/thumbs/abcabcabcabc/..%2f..%2f..%2fetc%2fpasswd",
                    "/api/fonts/file/gf:inter/..%2f..%2fspend.json", "/api/exports/0/..%2f..%2fspend.json"):
            r = c.get(url)
            check(f"{url}: nothing served", r.status_code in (400, 404), str(r.status_code))
        r = c.post("/api/locate", json={"files": [{"relpath": "etc/passwd", "name": "passwd", "size": 1}]})
        check("where a moved clip went is never searched for on the server", r.status_code == 200
              and r.json().get("resolved") == {} and r.json().get("missing") == ["etc/passwd"], r.text[:160])

        print("the person's own clip still goes in")
        job = wait(c, c.post("/api/import", json={"paths": [mine]}).json())
        check("imported and read", len(backend.CLIPS) == 1 and not job.get("errors"), json.dumps(job)[:200])
        cid = next(iter(backend.CLIPS), "")
        r = c.get(f"/api/video/{cid}", headers={"range": "bytes=0-99"})
        check("and plays back (a byte range)", r.status_code == 206 and len(r.content) == 100, str(r.status_code))

        print("AI")
        ai = c.get("/api/ai").json()
        check("off, and it says so with the allowance", ai["available"] is False and ai["on"] is False
              and ai["budget"]["allowed"] is False and ai["budget"]["cap"] == 0.5, json.dumps(ai))
        check("it can't be switched on here", c.post("/api/ai", json={"on": True}).status_code == 409)
        r = c.post("/api/make", json={"format": "tall", "look": "cozy", "ai_ok": 0.2})
        check("a Make asked with AI isn't quietly made without it", r.status_code == 409 and "without AI" in r.text,
              f"{r.status_code} {r.text[:160]}")
        check("and nothing was made", backend.SESSION.board is None)
        r = c.post("/api/chat", json={"message": "make it shorter", "ai_ok": 0.05})
        check("the chat's price says nobody answers", c.get("/api/chat/estimate").json().get("on") is False)
        check("the worker says whether anything of this person's is running",
              "busy" in c.get("/api/_worker/busy").json())


def bounded_tests() -> None:
    from web.backend import hosted
    print("every ffmpeg run is bounded")
    os.environ["VIBECUT_FFMPEG_TIMEOUT_S"] = "3"
    try:
        hosted.watch_children()
        t0 = time.time()
        p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-re", "-f", "lavfi", "-i", "testsrc2=s=64x36:r=5",
                            "-t", "600", "-f", "null", "-"], capture_output=True)
        took = time.time() - t0
        check("one asked to run ten minutes is stopped", p.returncode != 0 and took < 90, f"{took:.1f} s, code {p.returncode}")
        t0 = time.time()
        p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "testsrc2=s=64x36:r=5:d=1",
                            "-f", "null", "-"], capture_output=True)
        check("a short one finishes as usual", p.returncode == 0, f"{time.time() - t0:.1f} s")
    finally:
        os.environ.pop("VIBECUT_FFMPEG_TIMEOUT_S", None)


def sweep_tests(root: Path) -> None:
    from web.backend import hosted
    print("what is left over is swept")
    d = root / "sweep"
    (d / "old-batch").mkdir(parents=True)
    (d / "kept-batch").mkdir()
    (d / "new-batch").mkdir()
    for p in (d / "old-batch" / "a.mp4", d / "kept-batch" / "b.mp4", d / "old.part", d / "new-batch" / "c.mp4"):
        p.write_bytes(b"x")
    long_ago = time.time() - 3 * 86400
    for p in (d / "old-batch" / "a.mp4", d / "old-batch", d / "kept-batch" / "b.mp4", d / "kept-batch", d / "old.part"):
        os.utime(p, (long_ago, long_ago))
    gone = hosted.sweep(d, 86400, keep={str(d / "kept-batch" / "b.mp4")})
    check("old and unused goes; in use or new stays", gone == 2 and not (d / "old-batch").exists()
          and not (d / "old.part").exists() and (d / "kept-batch" / "b.mp4").exists() and (d / "new-batch" / "c.mp4").exists(),
          f"{gone} gone, left: {sorted(x.name for x in d.iterdir())}")


def expiry_tests(root: Path) -> None:
    """People who haven't been back are deleted; the others are kept (gateway.Pool.sweep)."""
    from web.backend import gateway as gw
    print("people who don't come back")
    os.environ["VIBECUT_DATA"] = str(root / "data")
    os.environ["VIBECUT_KEEP_DAYS"] = "14"
    try:
        pool = gw.Pool()
        users = root / "data" / "users"
        for name, days in (("u" + "a" * 20, 30), ("u" + "b" * 20, 2), ("g" + "c" * 20, 15)):
            d = users / name / "cache" / "uploads"
            d.mkdir(parents=True)
            (d / "clip.mp4").write_bytes(b"x")
            (users / name / "tmp").mkdir()
            (users / name / "tmp" / "old.wav").write_bytes(b"x")
            os.utime(users / name / "tmp" / "old.wav", (time.time() - 7200, time.time() - 7200))
            (users / name / ".seen").write_text(str(int(time.time() - days * 86400)))
        got = pool.sweep()
        left = sorted(p.name[:2] for p in users.iterdir())
        check("gone after the days it says on the invite form; someone here two days ago stays",
              got["people_deleted"] == 2 and left == ["ub"], f"{got}, left {left}")
        check("and what was left in the stayer's temporary folder is cleared", got["tmp_deleted"] == 1
              and (users / ("u" + "b" * 20) / "cache" / "uploads" / "clip.mp4").exists(), str(got))
        pool.stop_all()
    finally:
        os.environ.pop("VIBECUT_DATA", None)
        os.environ.pop("VIBECUT_KEEP_DAYS", None)


def main() -> int:
    root = Path(os.environ["VIBECUT_TEST_ROOT"])
    files_tests(root)
    link_tests()
    budget_tests(root)
    cookie_tests()
    gate_tests()
    sweep_tests(root)
    expiry_tests(root)
    api_tests(root)
    bounded_tests()
    print(f"\n{'all passed' if not failures else f'{len(failures)} failed: ' + ', '.join(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
