"""Video analysis through the Gemini API: a public YouTube URL, or an authorized local file.

Written against the official video-understanding guide as read on
2026-12-14 (it had moved to the Interactions API):

  POST {endpoint}/interactions, header `x-goog-api-key`
  {"model": ..., "input": [{"type": "video", "uri": <YouTube URL>,
                            "processing": {"type": "static", "fps": f,
                                           "start_offset": "0s", "end_offset": "45s"},
                            "media_resolution": "low"},
                           {"type": "text", "text": <prompt>}]}
  -> {"output_text": ...}

  * Public videos only (not private or unlisted). The YouTube URL feature
    is in preview. Nothing is downloaded by us: the URL is the input.
  * Sampling is 1 frame a second by default and the guide says quick scene
    changes can be missed. So: every number from here is `approximate`, and
    an optional second pass reads the opening at a higher rate.
  * About 258 tokens a frame (66 at low resolution) plus 32 a second of sound.

**Not yet run against the live API** (no key on the machine it was built
on). The request shape above is from the guide; the reply's usage fields
are not documented there, so `_usage` looks for the likely names and
otherwise the cost is the estimate, marked "estimated". `tests/
test_creative_research.py` holds the request, the cap and the parsing
against a stand-in.

A local file is uploaded to the provider's File API (it leaves this
machine), so it is only sent for a reference carrying a rights statement.
"""

from __future__ import annotations

import json
import mimetypes
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import config, schema
from .budget import Ledger

NAME = "gemini"


class Unavailable(Exception):
    """This reference can't be analysed; the reason is recorded and the run goes on."""


def http_post(url: str, headers: dict, body: bytes | None, timeout: float, method: str = "POST") -> tuple[dict, dict]:
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode()
            return (json.loads(raw) if raw.strip() else {}), {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode())["error"]["message"]
        except Exception:
            msg = str(e.reason)
        raise Unavailable(f"provider refused ({e.code}): {msg[:200]}") from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise Unavailable(f"provider unreachable: {e}") from None


def estimate(cfg: dict, duration_s: float, fps: float | None = None, resolution: str | None = None,
             worst: bool = False) -> dict:
    """Dollars for one pass over `duration_s` of video, before it is sent.

    Input: frames x tokens-per-frame + sound + the brief. Output: the answer
    plus thinking [priors]. `worst` prices it on the dearest listed model
    with the answer at twice its allowance: the number the cap is held to.
    """
    g = cfg["gemini"]
    fps = fps or g["fps"]
    res = resolution or g["media_resolution"]
    per_s = fps * g["frame_tokens"].get(res, g["frame_tokens"]["default"]) + g["audio_tokens_per_s"]
    t_in = duration_s * per_s + g["prompt_tokens"]
    t_out = (g["answer_tokens"] + g["thinking_tokens"]) * (2 if worst else 1)
    p_in, p_out = g["dearest"] if worst else g["prices_usd_per_mtok"].get(g["model"], g["dearest"])
    return {"usd": round((t_in * p_in + t_out * p_out) / 1e6, 4), "tokens_in": int(t_in), "tokens_out": int(t_out),
            "model": g["model"], "fps": fps, "resolution": res}


def passes(cfg: dict, duration_s: float | None) -> list[dict]:
    """The passes one reference gets: the whole video, then (if on) its opening read densely."""
    g = cfg["gemini"]
    dur = min(duration_s or g["max_video_s"], g["max_video_s"])
    out = [{"name": "whole", "window": (0.0, dur) if duration_s and duration_s > g["max_video_s"] else None,
            "seconds": dur, "fps": g["fps"], "dense": False}]
    d = g.get("dense_opening") or {}
    if d.get("on"):
        sec = min(d["seconds"], dur)
        out.append({"name": "dense_opening", "window": (0.0, sec), "seconds": sec, "fps": d["fps"], "dense": True})
    return out


def estimate_reference(cfg: dict, duration_s: float | None, worst: bool = False) -> float:
    return round(sum(estimate(cfg, p["seconds"], p["fps"], worst=worst)["usd"] for p in passes(cfg, duration_s)), 4)


def _usage(reply: dict) -> tuple[int, int] | None:
    u = reply.get("usage") or reply.get("usage_metadata") or reply.get("usageMetadata") or {}
    def first(*names):
        return next((u[n] for n in names if isinstance(u.get(n), (int, float))), None)
    t_in = first("total_input_tokens", "input_tokens", "prompt_tokens", "promptTokenCount")
    t_out = first("total_output_tokens", "output_tokens", "candidatesTokenCount")
    if t_in is None or t_out is None:
        return None
    return int(t_in), int(t_out + (first("total_thought_tokens", "thoughtsTokenCount") or 0))


def _text(reply: dict) -> str:
    if isinstance(reply.get("output_text"), str):
        return reply["output_text"]
    for step in reply.get("steps") or reply.get("outputs") or []:
        for part in (step.get("content") or [step]) if isinstance(step, dict) else []:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                return part["text"]
    return ""


def parse_json(text: str) -> dict:
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[t.find("{"):]
    a, b = t.find("{"), t.rfind("}")
    if a < 0 or b <= a:
        raise Unavailable("the provider's answer was not JSON")
    try:
        return json.loads(t[a:b + 1])
    except ValueError:
        raise Unavailable("the provider's answer was not valid JSON") from None


class Provider:
    name = NAME

    def __init__(self, cfg: dict, ledger: Ledger, api_key: str | None = None, post=http_post):
        self.cfg, self.g, self.ledger, self.post = cfg, cfg["gemini"], ledger, post
        self.key = api_key or config.key("GEMINI_API_KEY")

    def ready(self) -> str | None:
        """None when a live analysis can run, else what is missing."""
        if not self.key:
            return "no GEMINI_API_KEY in the environment"
        if self.ledger.cap <= 0:
            return "no spending cap given (run with --cap)"
        return None

    def _headers(self) -> dict:
        return {"x-goog-api-key": self.key, "Content-Type": "application/json"}

    def _upload(self, path: Path) -> str:
        """An authorized local file to the File API (resumable, one piece); waits until it can be used."""
        mime = mimetypes.guess_type(path.name)[0] or "video/mp4"
        size = path.stat().st_size
        base = self.g["endpoint"].rsplit("/", 1)[0]
        _, hdr = self.post(f"{base}/upload/{self.g['endpoint'].rsplit('/', 1)[1]}/files",
                           {"x-goog-api-key": self.key, "X-Goog-Upload-Protocol": "resumable",
                            "X-Goog-Upload-Command": "start", "X-Goog-Upload-Header-Content-Length": str(size),
                            "X-Goog-Upload-Header-Content-Type": mime, "Content-Type": "application/json"},
                           json.dumps({"file": {"display_name": "reference"}}).encode(), 60)
        url = hdr.get("x-goog-upload-url")
        if not url:
            raise Unavailable("the File API gave no upload address")
        info, _ = self.post(url, {"Content-Length": str(size), "X-Goog-Upload-Offset": "0",
                                  "X-Goog-Upload-Command": "upload, finalize"}, path.read_bytes(), self.g["timeout_s"])
        f = info.get("file") or {}
        for _ in range(60):
            if f.get("state") in (None, "ACTIVE"):
                return f["uri"]
            if f.get("state") == "FAILED":
                break
            time.sleep(5)
            f, _ = self.post(f"{self.g['endpoint']}/{f['name']}", {"x-goog-api-key": self.key}, None, 30, "GET")
        raise Unavailable("the uploaded file never became usable")

    def _one(self, uri: str, p: dict, what: str) -> tuple[dict, list[str], dict]:
        worst = estimate(self.cfg, p["seconds"], p["fps"], worst=True)["usd"]
        self.ledger.reserve(worst, what)      # raises OverCap before anything is sent
        video: dict = {"type": "video", "uri": uri}
        proc: dict = {"type": "static", "fps": p["fps"]}
        if p["window"]:
            proc.update(start_offset=f"{p['window'][0]:g}s", end_offset=f"{p['window'][1]:g}s")
        if p["fps"] != 1.0 or p["window"]:
            video["processing"] = proc
        if self.g["media_resolution"] == "low":
            video["media_resolution"] = "low"
        body = {"model": self.g["model"],
                "input": [video, {"type": "text", "text": schema.prompt(p["window"], p["fps"], p["dense"])}]}
        try:
            reply, _ = self.post(f"{self.g['endpoint']}/interactions", self._headers(), json.dumps(body).encode(),
                                 self.g["timeout_s"])
        except Unavailable:
            self.ledger.settle(0.0, what, "refused before an answer")
            raise
        est = estimate(self.cfg, p["seconds"], p["fps"])
        used = _usage(reply)
        if used:
            p_in, p_out = self.g["prices_usd_per_mtok"].get(self.g["model"], self.g["dearest"])
            usd, basis = (used[0] * p_in + used[1] * p_out) / 1e6, "reply usage"
        else:
            usd, basis = est["usd"], "estimated"
        self.ledger.settle(usd, what, basis, model=self.g["model"])
        raw = parse_json(_text(reply))
        if set(raw) <= {"limits"}:
            raise Unavailable("; ".join(str(x) for x in raw.get("limits") or ["the provider could not open the video"])[:300])
        clean, dropped = schema.check(raw)
        for f in clean["findings"]:
            f["pass"] = p["name"]
        return clean, dropped, {"pass": p["name"], "fps": p["fps"], "window": p["window"], "usd": round(usd, 4),
                                "cost_basis": basis}

    def analyse(self, ref: dict, duration_s: float | None = None) -> dict:
        """One reference, every pass. Raises Unavailable (recorded by the caller) or budget.OverCap."""
        why = self.ready()
        if why:
            raise Unavailable(why)
        if ref["kind"] == "youtube_public":
            uri = ref["url"]
        elif ref["kind"] == "local_authorized" and ref.get("rights"):
            uri = self._upload(Path(ref["path"]))
        else:
            raise Unavailable(ref.get("unavailable") or "not a source this provider may analyse")
        out = {"reference": ref["id"], "provider": NAME, "model": self.g["model"],
               "analysed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "passes": [], "dropped": [],
               "summary": {}, "findings": [], "patterns": [], "assessment": {}, "limits": [
                   "Frames were sampled, not every frame seen: counts and lengths are estimates."]}
        for p in passes(self.cfg, duration_s):
            try:
                clean, dropped, meta = self._one(uri, p, f"{ref['id']} {p['name']}")
            except Unavailable:
                if not out["passes"]:
                    raise
                out["limits"].append(f"the {p['name']} pass failed; only the earlier pass stands")
                continue
            out["passes"].append(meta)
            out["dropped"] += dropped
            out["findings"] += clean["findings"]
            out["limits"] += clean["limits"]
            if p["dense"]:
                seen = {x["pattern"] for x in out["patterns"]}
                out["patterns"] += [x for x in clean["patterns"] if x["pattern"] not in seen]
            else:
                out.update(summary=clean["summary"], patterns=clean["patterns"], assessment=clean["assessment"])
        return out
