"""Product analytics: one adapter, PostHog-compatible, off without a key.

Every event the app reports goes through `capture` here and nowhere else.
The browser never talks to an analytics service: it posts an event's name
and a few properties to /api/analytics, which lands in this same function.
So there is one place that decides what may leave, and no script in the
page that could record a screen or a click by itself: session replay and
automatic capture don't exist here, and nothing turns them on.

**What may leave** is decided by a table, not by the caller. `EVENTS` names
every event and the properties it may carry; a property not listed is
dropped, and a listed one must be a bool, a number, or a short word from
that property's own list (or, where the list is `ID`, a short code that
isn't free text). There is no property that can hold a file name, a path,
what was said or typed, a caption, a transcript or a picture: text that
isn't in a list never fits. A feedback note stays on the project's own
record (launchlog.py); only "a note was written" is reported.

**Who** is an anonymous id made on this machine (settings.json), not a
name or an email. PostHog is told not to build a person profile and not to
look the sender up by address; the sender is this server, never a browser.

Config, from the environment or web/.env (gitignored), never the repo:
    POSTHOG_KEY   the project's key; without it `capture` does nothing
    POSTHOG_HOST  default https://us.i.posthog.com
    VIBECUT_ANALYTICS=0   off, key or not
Sending is a daemon thread over urllib (no SDK); a failure is dropped and
never reaches a request.

    python -m web.backend.analytics      # what would be sent, and to whom
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
import urllib.request
import uuid
from pathlib import Path

from . import indexer

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
HOST = "https://us.i.posthog.com"
TIMEOUT_S = 4.0
ID = "id"       # a short code (letters, digits, - _ : .), never a sentence

FRAMES = ("short", "tall", "wide")
MAKING = ("day", "travel", "cinematic", "talking", "reel", "surprise", "skipped")
QUICK = ("too_slow", "too_chaotic", "slideshow", "personality", "talking", "less_text", "music", "direction")
ANSWERS = ("yes", "changes", "no")

# event -> the properties it may carry, each with what it may hold
EVENTS: dict[str, dict] = {
    # activation
    "home_viewed": {"films": int, "sample_ready": bool, "signed_in": bool},
    "start_chosen": {"way": ("clips", "sample", "folder", "drop")},
    "sample_opened": {"set": ID, "fresh": bool},
    "clips_added": {"clips": int, "photos": int, "seconds": float, "unreadable": int, "sample": bool},
    "question_answered": {"choice": MAKING},
    # generation
    "make_started": {"format": FRAMES, "trend": ID, "look": ID, "music": bool, "making": MAKING, "again": bool, "sample": bool, "ai": bool},
    "make_finished": {"format": FRAMES, "seconds": float, "elapsed": float, "shots": int, "scenes": int, "music": bool,
                      "captions": int, "making": MAKING, "sample": bool, "ai": bool},
    "make_failed": {"stage": ID, "elapsed": float, "sample": bool},
    # editing
    "quick_action": {"action": QUICK, "changed": bool, "by": ("rules", "ai", "none"), "sample": bool},
    "edit_made": {"kind": ID, "ops": int, "sample": bool},
    "chat_answered": {"by": ("openai", "claude", "none"), "ops": int, "ok": bool, "sample": bool},
    "undo": {"redo": bool, "what": ID, "sample": bool},
    # feedback
    "post_verdict": {"answer": ANSWERS, "where": ("preview", "export"), "note": bool, "sample": bool},
    "feedback_asked": {"where": ("preview", "export")},
    # failure
    "import_failed": {"files": int, "sample": bool},
    "action_failed": {"what": ID, "status": int},
    # export
    "export_opened": {"sample": bool},
    "export_started": {"frame": FRAMES, "music": bool, "captions": bool, "other_frame": bool, "sample": bool},
    "export_finished": {"frame": FRAMES, "seconds": float, "elapsed": float, "megabytes": float, "music": bool, "sample": bool},
    "export_failed": {"stage": ID, "sample": bool},
    "export_shared": {"how": ID, "sample": bool},
}
# what the browser may report by itself; the rest is reported where it happens, on the server
FROM_BROWSER = ("home_viewed", "start_chosen", "feedback_asked", "export_opened", "action_failed")

_CODE = re.compile(r"[A-Za-z0-9_.:\-]{1,40}")
_lock = threading.Lock()
SENT: list[dict] = []       # the last few, as sent or as they would be: for tests and the CLI, never read by the app
KEEP = 200


def _load_env() -> None:
    if os.environ.get("POSTHOG_KEY") or not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            if k.strip() in ("POSTHOG_KEY", "POSTHOG_HOST", "VIBECUT_ANALYTICS"):
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))


_load_env()


def _key() -> str:
    return os.environ.get("POSTHOG_KEY", "").strip()


def enabled() -> bool:
    return bool(_key()) and os.environ.get("VIBECUT_ANALYTICS", "1") != "0"


def host() -> str:
    return (os.environ.get("POSTHOG_HOST", "").strip() or HOST).rstrip("/")


def who() -> str:
    """An anonymous id for this copy of VibeCut, made here, kept in the cache's settings."""
    p = indexer.CACHE / "settings.json"
    with _lock:
        try:
            data = json.loads(p.read_text())
        except (OSError, ValueError):
            data = {}
        if not data.get("analytics_id"):
            data["analytics_id"] = uuid.uuid4().hex
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
                tmp = p.with_suffix(".tmp")
                tmp.write_text(json.dumps(data))
                os.replace(tmp, p)
            except OSError:
                pass
        return data["analytics_id"]


def clean(event: str, props: dict | None) -> dict | None:
    """The properties of `event` that may leave, or None when the event isn't one of ours."""
    allowed = EVENTS.get(event)
    if allowed is None:
        return None
    out: dict = {}
    for k, v in (props or {}).items():
        kind = allowed.get(k)
        if kind is None or v is None:
            continue
        if kind is bool:
            if isinstance(v, bool):
                out[k] = v
        elif kind in (int, float):
            if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e9:
                out[k] = int(v) if kind is int else round(float(v), 2)
        elif kind == ID:
            if isinstance(v, str) and _CODE.fullmatch(v):
                out[k] = v
        elif isinstance(v, str) and v in kind:
            out[k] = v
    return out


def payload(event: str, props: dict, at: float | None = None) -> dict:
    return {
        "api_key": _key(), "event": event, "distinct_id": who(),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at or time.time())),
        "properties": {**props, "$lib": "vibecut-server", "$process_person_profile": False, "$geoip_disable": True},
    }


def _send(body: dict) -> None:
    try:
        req = urllib.request.Request(host() + "/capture/", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(req, timeout=TIMEOUT_S).close()
    except Exception as e:  # noqa: BLE001 -- analytics never fails anything
        print(f"[analytics] not sent: {type(e).__name__}", file=sys.stderr, flush=True)


def capture(event: str, props: dict | None = None, wait: bool = False) -> bool:
    """Report one event. Returns whether it was sent (False with no key, or
    for an event that isn't in the table). Never raises."""
    try:
        got = clean(event, props)
        if got is None or not enabled():
            return False
        body = payload(event, got)
        with _lock:
            SENT.append({"event": event, "properties": got})
            del SENT[:-KEEP]
        if wait:
            _send(body)
        else:
            threading.Thread(target=_send, args=(body,), daemon=True).start()
        return True
    except Exception:  # noqa: BLE001
        return False


def public() -> dict:
    """What the app may say about it: on or off, and that nothing records the screen."""
    return {"on": enabled(), "session_replay": False, "autocapture": False}


def main() -> int:
    print(f"analytics: {'on' if enabled() else 'off (no POSTHOG_KEY, or VIBECUT_ANALYTICS=0)'} · host {host()}")
    print("session replay: never · automatic capture: never")
    for name, props in EVENTS.items():
        print(f"  {name}: " + ", ".join(f"{k} ({v.__name__ if isinstance(v, type) else 'code' if v == ID else '|'.join(v)})"
                                        for k, v in props.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
