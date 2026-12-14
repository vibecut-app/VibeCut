"""Run VibeCut against a MOCK AI provider, to test chat editing and AI failures
without a key and without spending anything.

    VIBECUT_CACHE=/tmp/vcqa/cache VIBECUT_EXPORTS=/tmp/vcqa/out VIBECUT_PORT=8790 \
        .venv/bin/python qa/mock_ai_server.py

What is real: the whole app, its chat gate and price estimate, `oai._post`
(the real HTTP client, pointed at a local stand-in), `llm.expand`, the board.
What is NOT real: the model. A small script answers a handful of phrases with
valid ops, so this proves what the app does with an answer (applies exactly
those ops, shows a diff, can undo, survives errors); it proves nothing about
what a live model would answer. Results from this harness are MOCKED.

The stand-in listens on 127.0.0.1:$MOCK_AI_PORT (default 8791):
    POST /v1/chat/completions      the provider
    GET  /mode?set=ok|timeout|badkey|down|garbage|drop|ratelimit
    GET  /count                    {"calls": n, "mode": ..., "last": "..."}
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["OPENAI_API_KEY"] = "standin"   # only so the app sees "a key is set"; never sent anywhere but localhost
for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "SUPABASE_URL", "SUPABASE_ANON_KEY", "YOUTUBE_CLIENT_ID"):
    os.environ[k] = ""

import uvicorn  # noqa: E402

from web.backend import llm, oai  # noqa: E402

PORT = int(os.environ.get("MOCK_AI_PORT", 8791))
STATE = {"mode": "ok", "calls": 0, "last": ""}
OP_FIELDS = llm.SCHEMA["properties"]["ops"]["items"]["required"]
KEEP = {"speed": 0, "volume": -1, "sound": "keep", "effect": "keep", "strength": 0, "colour": "keep", "brightness": 0,
        "contrast": 0, "saturation": 0, "reverse": "keep", "remove": False, "caption": ""}


def op(**kw) -> dict:
    o = {k: kw.get(k) for k in OP_FIELDS}
    o["option"] = kw.get("option", "unused")
    o["amount"] = kw.get("amount", "unused")
    return o


def scripted(text: str) -> dict:
    """A few phrases -> valid ops, read off the edit as the app holds it."""
    from web.backend import app as A
    msg = text.rsplit("USER:", 1)[-1].strip().lower()
    items = A._session()["timeline"]["items"]
    shots = [i for i in items if i.get("kind") == "shot"]
    ovs = A._session()["overlays"]["items"]
    ops, stretch, reply = [], dict(KEEP), ""
    ranged = "these seconds" in text.lower() or re.search(r"STRETCH|stretch of", text) is not None
    m = re.search(r"(?:remove|delete|drop|cut) shot (\d+)", msg)
    if m and 0 < int(m.group(1)) <= len(shots):
        s = shots[int(m.group(1)) - 1]
        ops.append(op(op="drop_shot", shot=s["key"]))
        reply = f"Took shot {m.group(1)} out."
    elif "remove this clip" in msg or "remove this shot" in msg:
        pm = re.search(r"PAUSED AT (\d+):(\d+(?:\.\d+)?)", text)
        t = int(pm.group(1)) * 60 + float(pm.group(2)) if pm else 0.0
        s = next((x for x in shots if x["seq_start"] <= t < x["seq_end"]), shots[0])
        ops.append(op(op="drop_shot", shot=s["key"]))
        reply = f"Took shot {s['n']} out."
    elif "remove the title" in msg or "delete the title" in msg:
        t = next((o for o in ovs if o["kind"] == "title"), None)
        if t:
            ops.append(op(op="drop_overlay", overlay=t["id"]))
            reply = "Took the title off."
        else:
            reply = "There is no title on this video."
    elif (m := re.search(r"(?:title|call it) [\"“](.+?)[\"”]", text.rsplit("USER:", 1)[-1])):
        t = next((o for o in ovs if o["kind"] == "title"), None)
        if t:
            ops.append(op(op="edit_overlay", overlay=t["id"], text=m.group(1)))
            reply = f"The title now reads “{m.group(1)}”."
    elif re.search(r"\b(hype|cozy|clean|quiet|cinematic|film|playful) look\b", msg):
        look = re.search(r"\b(hype|cozy|clean|quiet|cinematic|film|playful) look\b", msg).group(1)
        ops.append(op(op="set_look", look=look))
        reply = f"Switched to the {look} look."
    elif ranged and re.search(r"\b(remove|cut (it|this|that) out|delete)\b", msg):
        stretch["remove"] = True
        reply = "Cut those seconds out."
    elif ranged and "mute" in msg:
        stretch["sound"] = "mute"
        reply = "Muted those seconds."
    elif ranged and ("faster" in msg or "speed" in msg):
        stretch["speed"] = 2.0
        reply = "Those seconds now run at 2×."
    else:
        reply = "I can't do that from here. I can remove or reorder shots, change titles and captions, the look, and how cuts sound."
    return {"reply": reply, "question": None, "choices": [], "direction": None, "ops": ops, "stretch": stretch}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a) -> None:  # quiet
        pass

    def _json(self, code: int, obj: dict) -> None:
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self) -> None:
        u = urlparse(self.path)
        if u.path == "/mode":
            q = parse_qs(u.query)
            if "set" in q:
                STATE["mode"] = q["set"][0]
            return self._json(200, STATE)
        if u.path == "/count":
            return self._json(200, STATE)
        self._json(404, {})

    def do_POST(self) -> None:
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0)) or 0) or b"{}")
        STATE["calls"] += 1
        mode = STATE["mode"]
        content = body["messages"][-1]["content"]
        text = content if isinstance(content, str) else next((c["text"] for c in content if c.get("type") == "text"), "")
        STATE["last"] = text.rsplit("USER:", 1)[-1].strip()[:200]
        name = (body.get("response_format") or {}).get("json_schema", {}).get("name", "")
        if mode == "timeout":
            time.sleep(oai.TIMEOUT_S + 3)
            return
        if mode == "badkey":
            return self._json(401, {"error": {"message": "Incorrect API key provided"}})
        if mode == "ratelimit":
            return self._json(429, {"error": {"message": "You exceeded your current quota"}})
        if mode == "down":
            return self._json(503, {"error": {"message": "The server is overloaded"}})
        if mode == "drop":
            self.connection.close()
            return
        if mode == "garbage":
            b = b"<html>proxy error</html>"
            self.send_response(200)
            self.send_header("content-length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        try:
            out = scripted(text) if "ops" in json.dumps(body.get("response_format", {}))[:4000] else {}
        except Exception as e:  # noqa: BLE001
            return self._json(500, {"error": {"message": f"mock script failed ({name}): {e!r}"}})
        self._json(200, {"model": "mock (no model)", "usage": {"prompt_tokens": 6000, "completion_tokens": 900},
                         "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(out)}}]})


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    oai.URL = f"http://127.0.0.1:{PORT}/v1/chat/completions"
    oai.TIMEOUT_S = int(os.environ.get("MOCK_AI_TIMEOUT", 5))
    oai.switch(True)
    from web.backend import app as backend
    uvicorn.run(backend.app, host="127.0.0.1", port=int(os.environ.get("VIBECUT_PORT", 8765)), log_level="warning")
