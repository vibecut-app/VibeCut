"""OpenAI, for the one call that plans a video's story (story.py).

Why OpenAI here and Claude elsewhere: sarah's course (COMS E6998, Fall 2026)
gave her team an OpenAI key with a $25 budget for the whole term, and she
asked for the editing to run on it (2026-10-18). So the call is small: one
request per video, index frames at OpenAI's "low" detail, a cheap model, and
the price of every call is worked out from its usage and kept with the
project.

The key lives only in web/.env on the creator's Mac (OPENAI_API_KEY; the
course forbids committing it or putting it in frontend code). Having a key
is not the same as agreeing to spend it: the AI switch in the app (sarah,
2026-10-18: "an ai button that turns on and off ... calculates how much is
spent for that edit before i proceed") is off until she turns it on, kept
in $VIBECUT_CACHE/ai.json, and even then each edit shows its estimate first
and only the Make that carries that estimate calls the model.

Plain urllib, no SDK: pip installs are blocked on her Mac.
"""

from __future__ import annotations

import base64
import http.client
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from . import budget, hosted, indexer

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
URL = "https://api.openai.com/v1/chat/completions"
MODEL = "gpt-6.1-sol"
# USD per 1M tokens (input, cached input, output), from OpenAI's price list
# as of 2026-10-15 [check before trusting a bill]. Unknown models are priced
# at the dearest row, so an estimate never comes out low.
PRICES = {"gpt-6.1-sol": (2.00, 0.10, 10.00), "gpt-6-luna": (0.10, 0.01, 0.50)}
DEAREST = (2.00, 0.10, 10.00)
TIMEOUT_S = 180


class OAIError(Exception):
    def __init__(self, msg: str, usage: dict | None = None) -> None:
        super().__init__(msg)
        self.usage = usage    # what a failed answer still cost, when it got that far


def _env(name: str) -> str | None:
    if os.environ.get(name):
        return os.environ[name]
    if not hosted.env_files_ok():
        return None     # a hosted copy takes keys from the environment (the host's secrets) only
    try:
        lines = ENV_FILE.read_text().splitlines()
    except OSError:
        return None
    for line in lines:
        k, _, v = line.strip().partition("=")
        if k.strip() == name and v:
            return v.strip().strip("'\"")
    return None


def has_key() -> bool:
    """A key AI may be paid from. On a hosted copy that also needs the owner's
    yes for the deployment (budget.ai_allowed): a key alone is not one."""
    return bool(_env("OPENAI_API_KEY")) and budget.ai_allowed()


def _switch() -> Path:
    return indexer.CACHE / "ai.json"


def switched_on() -> bool:
    try:
        return bool(json.loads(_switch().read_text()).get("on"))
    except (OSError, ValueError, AttributeError):
        # never set: off on the creator's Mac (her money, her switch). On a hosted copy
        # where the owner turned AI on for testers it starts on; each edit still shows
        # its price first and the caps in budget.py hold whatever is pressed.
        return hosted.on() and budget.ai_allowed()


def switch(on: bool) -> None:
    _switch().parent.mkdir(parents=True, exist_ok=True)
    _switch().write_text(json.dumps({"on": bool(on)}))


def enabled() -> bool:
    """A key, and the AI switch on. Each edit still shows its cost first."""
    return has_key() and switched_on()


def url() -> str:
    """Where the request goes: OpenAI, unless OPENAI_BASE_URL names another
    server speaking the same API (a test's stand-in, or a proxy). Whatever
    answers, every reply's usage says which host it was (`endpoint`) and
    whether that was OpenAI itself (`live`), so a stand-in can never pass
    for the real model in a project's record."""
    base = (os.environ.get("OPENAI_BASE_URL") or "").rstrip("/")
    return f"{base}/chat/completions" if base else URL


def endpoint() -> str:
    from urllib.parse import urlsplit
    return urlsplit(url()).hostname or ""


def model() -> str:
    return _env("OPENAI_MODEL") or MODEL


def cost(usage: dict, name: str | None = None) -> float:
    """Dollars for one call's `usage` (chat completions shape)."""
    p_in, p_cached, p_out = PRICES.get(name or model(), DEAREST)
    prompt = int(usage.get("prompt_tokens") or 0)
    cached = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
    out = int(usage.get("completion_tokens") or 0)
    return ((prompt - cached) * p_in + cached * p_cached + out * p_out) / 1e6


# Tokens a picture is billed as, for the hold before a call. [OpenAI's published
# figures for low detail; a high-detail contact sheet priced at its dearest]
IMAGE_TOKENS = {"low": 100, "high": 1500}


def most(body: dict) -> float:
    """The most one request could cost: its whole prompt at the uncached
    price and every token it is allowed to write. Never an estimate that
    comes out low: text is counted at 3 characters a token."""
    p_in, _cached, p_out = PRICES.get(body.get("model") or "", DEAREST)
    chars = pics = 0
    for m in body.get("messages") or []:
        c = m.get("content")
        if isinstance(c, str):
            chars += len(c)
            continue
        for part in c or []:
            if part.get("type") == "image_url":
                pics += IMAGE_TOKENS.get((part.get("image_url") or {}).get("detail") or "high", IMAGE_TOKENS["high"])
            else:
                chars += len(str(part.get("text") or ""))
    chars += len(json.dumps(body.get("response_format") or {}))
    return ((chars / 3.0 + pics) * p_in + float(body.get("max_completion_tokens") or 0) * p_out) / 1e6


def image(jpeg: bytes, detail: str = "low") -> dict:
    return image_b64(base64.b64encode(jpeg).decode(), detail)


def image_b64(b64: str, detail: str = "low") -> dict:
    """"low" for one frame of a moment; "high" for a contact sheet, whose
    small stills must stay readable (selfcheck.py)."""
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64, "detail": detail}}


def ask_json(system: str, content: list[dict], schema: dict, name: str, max_tokens: int = 12000,
             post=None, history: list[dict] | None = None) -> tuple[dict, dict]:
    """One request whose answer must match `schema`. -> (answer, usage with
    `cost` and `model` added). `history`: earlier {role, content} messages,
    oldest first, between the system prompt and this one. `post(url, body,
    headers) -> dict` stands in for the network in tests."""
    key = _env("OPENAI_API_KEY") if budget.ai_allowed() else None
    if not key:
        raise OAIError("AI isn't set up for the hosted beta" if hosted.on() else "no OpenAI key in web/.env")
    body = {"model": model(), "max_completion_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}, *(history or []),
                         {"role": "user", "content": content}],
            "response_format": {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}}}
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    # a hosted copy sets the most this call could cost aside first, against the person's
    # allowance and everyone's (budget.py); with no room the model is never asked
    try:
        held = budget.hold(most(body))
    except budget.OverBudget as e:
        raise OAIError(str(e)) from e
    spent = 0.0
    try:
        resp = (post or _post)(url(), body, headers)
        usage = dict(resp.get("usage") or {})
        usage["model"] = resp.get("model") or body["model"]
        usage["cost"] = round(cost(usage, body["model"]), 4)
        spent = usage["cost"]
    finally:
        budget.settle(held, spent)
    # which answer this was, for the record of whether a real model was asked: a stand-in
    # (`post`) is marked so, and can never be mistaken for one in a project's events
    usage["endpoint"] = "stand-in" if post is not None else endpoint()
    usage["live"] = post is None and usage["endpoint"] == "api.openai.com"
    choice = (resp.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    if msg.get("refusal"):
        raise OAIError("the model declined: " + str(msg["refusal"])[:120], usage)
    if choice.get("finish_reason") == "length":
        raise OAIError("the model's answer was cut off", usage)
    try:
        return json.loads(msg.get("content") or ""), usage
    except json.JSONDecodeError as e:
        raise OAIError("the model's answer wasn't valid JSON", usage) from e


def _post(url: str, body: dict, headers: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            why = json.loads(e.read()).get("error", {}).get("message", "")
        except Exception:  # noqa: BLE001
            why = ""
        if e.code == 401:
            raise OAIError("OpenAI rejected the key" + ("" if hosted.on() else " in web/.env")) from e
        if e.code == 429:
            raise OAIError("OpenAI says the key is out of budget or rate-limited" + (f": {why[:120]}" if why else "")) from e
        raise OAIError(f"OpenAI error {e.code}" + (f": {why[:160]}" if why else "")) from e
    except (urllib.error.URLError, TimeoutError, http.client.HTTPException, OSError) as e:
        # urllib wraps only the request's own errors; a connection dropped
        # mid-answer (RemoteDisconnected, IncompleteRead, a reset) comes as is
        raise OAIError("couldn't reach OpenAI, or the answer was cut off on the way") from e
    except ValueError as e:     # a proxy's HTML page, not OpenAI's JSON
        raise OAIError("OpenAI's answer wasn't readable") from e
