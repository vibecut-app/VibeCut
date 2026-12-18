"""Outside readers for a reference, each optional and off until switched on.

Everything refintel.py reads is measured on this computer. Two things it
cannot do there: say what a picture *is* (paper, a hand, a train window),
and hear speech where Apple's recogniser isn't. This file is the only door
to a service that can, and it is shut three ways: no key in the
environment = not offered; a key but no `consent` on the request = refused;
and a creator's own footage is never sent by anything here, only a
reference (a published video she pointed at) and only the parts named in
`sends`. Prices are the providers' listed ones as read on 2026-12-17 and
are shown before a call; they are estimates, and no call has been made
with them from this code (no key on the dev machine).

Evaluation, in short (design/specs/reference-intelligence.md has it whole):
- deterministic CV / audio (deepref.py): exact frames and seconds, free,
  private, repeatable; blind to meaning.
- Apple speech on the Mac (speech.py): free, private, word times; macOS 26
  only, English best.
- AssemblyAI: word times and speakers on any machine; the sound leaves the
  computer; per-hour price.
- Gemini: the only one here that can name what is in a shot and say why a
  join works; its timestamps are approximate (it samples about a frame a
  second), so it is asked only to *describe stretches deepref already
  found*, never to find cuts.
"""
from __future__ import annotations

import base64
import json
import os
import urllib.request
from pathlib import Path

PROVIDERS = {
    "gemini": {
        "name": "Gemini", "for": "what is in each shot, and what a marked join does, in words",
        "env": "GEMINI_API_KEY", "model_env": "VIBECUT_GEMINI_MODEL", "model": "gemini-2.5-flash",
        "sends": "one still per shot of the reference (at most 60) and the measured timeline as text",
        # listed input / output prices per million tokens; a still is counted at 258 tokens
        "usd_in": 0.30, "usd_out": 2.50},
    "assemblyai": {
        "name": "AssemblyAI", "for": "what is said in the reference, word by word, on a computer without Apple's recogniser",
        "env": "ASSEMBLYAI_API_KEY", "sends": "the reference's sound track",
        "usd_hour": 0.37},
}


def status() -> list[dict]:
    """What could be switched on here, and whether it is."""
    out = []
    for pid, p in PROVIDERS.items():
        out.append({"id": pid, "name": p["name"], "for": p["for"], "sends": p["sends"],
                    "configured": bool(os.environ.get(p["env"], "").strip()), "env": p["env"],
                    "on": bool(os.environ.get(p["env"], "").strip()) and os.environ.get("VIBECUT_REF_PROVIDERS", "") != "0"})
    return out


def estimate(pid: str, tl: dict) -> dict:
    p = PROVIDERS[pid]
    if pid == "gemini":
        stills = min(60, len(tl["shots"]))
        tin = stills * 258 + 60 * len(tl["shots"]) + 1500
        tout = 80 * len(tl["shots"]) + 600
        usd = tin / 1e6 * p["usd_in"] + tout / 1e6 * p["usd_out"]
        return {"provider": pid, "usd": round(usd, 4), "stills": stills, "sends": p["sends"], "basis": "listed prices, a guess at the answer's length"}
    usd = tl["source"]["duration"] / 3600 * p["usd_hour"]
    return {"provider": pid, "usd": round(usd, 4), "seconds": tl["source"]["duration"], "sends": p["sends"], "basis": "listed price per hour of sound"}


class Refused(Exception):
    pass


def _gate(pid: str, consent: bool, agreed_usd: float | None, tl: dict) -> dict:
    if pid not in PROVIDERS:
        raise Refused("no such provider")
    p = PROVIDERS[pid]
    if not os.environ.get(p["env"], "").strip() or os.environ.get("VIBECUT_REF_PROVIDERS", "") == "0":
        raise Refused(f"{p['name']} isn't set up on this computer, so nothing was sent.")
    est = estimate(pid, tl)
    if not consent:
        raise Refused(f"Nothing was sent. {p['name']} would be given {p['sends']}; say yes to that first.")
    if agreed_usd is None or agreed_usd + 1e-9 < est["usd"]:
        raise Refused(f"Nothing was sent. This would cost about ${est['usd']:.2f}; agree to that first.")
    return est


def describe(rid: str, tl: dict, ref_dir: Path, consent: bool = False, agreed_usd: float | None = None) -> dict:
    """Gemini's words for each shot the measurements found. Its answer is
    kept apart (`semantic`), marked as a model's, and never overwrites a
    measurement. Not run against the live service from here."""
    est = _gate("gemini", consent, agreed_usd, tl)
    p = PROVIDERS["gemini"]
    shots = [s for s in tl["shots"] if s.get("still")][:60]
    parts: list[dict] = [{"text": (
        "These are stills from a published film, one per shot, in order, each named with its shot number and start second. "
        "For each shot answer with what is in the frame in at most 12 words, and for each join listed say in at most 16 words "
        "what makes the cut work (shape, movement, an object, sound), or 'plain'. Answer as JSON: "
        '{"shots":[{"i":int,"shows":str}],"joins":[{"i":int,"works_by":str}]}. Do not guess at anything not visible.\n'
        + json.dumps({"joins": [{"i": j["i"], "t": j["t"], "from_shot": j["from_shot"], "to_shot": j["to_shot"], "kind": j["kind"]} for j in tl["joins"][:120]]}))}]
    for s in shots:
        f = ref_dir / "stills" / s["still"]
        if f.is_file():
            parts.append({"text": f"shot {s['i']} at {s['t0']} s"})
            parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(f.read_bytes()).decode()}})
    model = os.environ.get(p["model_env"], "").strip() or p["model"]
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps({"contents": [{"parts": parts}], "generationConfig": {"response_mime_type": "application/json"}}).encode(),
        headers={"content-type": "application/json", "x-goog-api-key": os.environ[p["env"]].strip()})
    with urllib.request.urlopen(req, timeout=180) as r:
        body = json.loads(r.read())
    text = body["candidates"][0]["content"]["parts"][0]["text"]
    got = json.loads(text)
    known = {s["i"] for s in tl["shots"]}
    return {"by": f"{p['name']} ({model})", "estimate": est, "usage": body.get("usageMetadata"),
            "shots": [x for x in got.get("shots") or [] if x.get("i") in known and isinstance(x.get("shows"), str)],
            "joins": [x for x in got.get("joins") or [] if isinstance(x.get("i"), int) and 0 <= x["i"] < len(tl["joins"]) and isinstance(x.get("works_by"), str)]}
