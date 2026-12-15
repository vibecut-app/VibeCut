"""What good editors do, offered to the director: an optional knowledge provider.

The creative director (cutplan.py) plans an edit from the footage alone.
A separate engine (branch feature/creative-research-engine, package
`creative_research`) studies reference videos and keeps a library of
general editing patterns. This module is the only place the two meet, and
they meet through plain JSON (design/specs/research-provider.md):

    query(…)      what kind of video is being planned -> the request
    consult(q)    ask the provider -> (guidance | None, a note for the trace)
    text(g)       the guidance as a paragraph for the director's package

A provider is any callable `request dict -> response dict`. It is found in
this order: one set by `use(fn)`; a JSON file named by
`$VIBECUT_RESEARCH_FILE` (a response written ahead of time: lets the two
sides be tried together before either is finished). Neither -> no
guidance, and the director plans as before.

The engine itself is on main now (`creative_research`), but its
`retrieve_editing_patterns(user_intent, footage_analysis, …)` does not
take this module's request dict or answer in its shape: handed over as
it is, every call failed and the estimate still charged for it. So it is
not picked up by itself here. The rules' director reaches it through
knowledge.py, which speaks its arguments; giving the model's package the
same guidance means writing that adapter for this shape (not done).

What holds whatever the provider does:

- it is never required: missing, slow (over TIMEOUT_S), raising, or
  answering something that isn't the documented shape all end as "no
  guidance" with the reason in Make's trace, never as a failed Make;
- nothing of the creator's goes to it: the request carries the frame, the
  length, the pace and a few counts and shares of the shoot -- no clip
  names, no places, no words said, no frames;
- what comes back is *recommendation*: it rides on the director's package
  under a heading that says the footage, the creator's own words and the
  rules of the cut outrank it. It is cut to MAX_ITEMS a section and
  MAX_CHARS in all, so a large library can't crowd the footage out of the
  prompt or move its price much;
- `VIBECUT_RESEARCH=0` switches it off.

Nothing here calls a model or the network. `tests/test_research.py`.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from . import brief, reading

VERSION = 1
TIMEOUT_S = 3.0           # a library lookup; longer than this and the director goes on without it [prior]
MAX_ITEMS = 4             # per section, the provider's own order kept (it ranks)
MAX_CHARS = 2600          # of the whole paragraph (~650 tokens) [prior]
MAX_LINE = 320
TOKENS = MAX_CHARS // 4   # what cutplan.estimate adds when a provider is there

# the sections of a response, in the order the director reads them: (key, heading)
SECTIONS = (
    ("narrative_strategies", "Ways to tell it"),
    ("editing_patterns", "Editing patterns, each for its situation"),
    ("pacing", "Pacing"),
    ("audio", "Sound and music"),
    ("typography", "Words on screen"),
    ("anti_patterns", "What to avoid"),
)

_SET: list = [None]       # a provider set by use()


def enabled() -> bool:
    return os.environ.get("VIBECUT_RESEARCH", "1") != "0"


def use(fn) -> None:
    """Inject a provider (`request dict -> response dict`), or None to go
    back to looking for one. Tests and the engine's own glue call this."""
    _SET[0] = fn


def _from_file(path: str):
    def read(_request: dict) -> dict:
        return json.loads(Path(path).expanduser().read_text())
    return read


def provider():
    """(callable | None, where it came from)."""
    if not enabled():
        return None, "switched off (VIBECUT_RESEARCH=0)"
    if _SET[0] is not None:
        return _SET[0], "an injected provider"
    path = os.environ.get("VIBECUT_RESEARCH_FILE")
    if path:
        return _from_file(path), "a saved response (VIBECUT_RESEARCH_FILE)"
    # not `creative_research.retrieve_editing_patterns` as it is: it takes other arguments (see the top)
    return None, "no research provider is set"


def available() -> bool:
    return provider()[0] is not None


# --------------------------------------------------------------------------
# the request
# --------------------------------------------------------------------------

def query(clips: dict[str, dict], fmt: str = "tall", seconds: float = 60.0, pace: str = "balanced",
          about: str = "", look: str | None = None, has_reference: bool = False, rejected: set | None = None) -> dict:
    """The request (spec section 2): what is being planned, in general terms
    only. Nothing here identifies the creator or the day."""
    recs = [c for c in clips.values() if c.get("id") not in (rejected or set())]
    filmed = sum(float(c.get("duration") or 0.0) for c in recs)
    talk = 0.0
    for c in recs:
        try:
            if reading.hears_voice(c):
                talk += float(c.get("duration") or 0.0)
        except Exception:  # noqa: BLE001 -- a clip whose sound wasn't read counts as not talking
            pass
    seen: dict[str, float] = {}
    people = 0
    for c in recs:
        shots = c.get("shots") or []
        people += 1 if any((s.get("faces") or 0) for s in shots) else 0
        for s in shots:
            for row in s.get("labels") or []:
                try:
                    name, v = row[0], float(row[1])
                except (TypeError, ValueError, IndexError):
                    continue
                if v >= 0.25:
                    seen[str(name)] = seen.get(str(name), 0.0) + v
    try:
        kind = str(brief.kind_of(about)[0])
    except Exception:  # noqa: BLE001
        kind = "other"
    n = len(recs)
    return {
        "version": VERSION,
        "video": {"format": fmt if fmt in ("short", "tall", "wide") else "tall", "target_s": round(float(seconds), 1),
                  "pace": pace, "kind": kind, "look": look, "has_reference": bool(has_reference)},
        "footage": {"clips": n, "seconds_filmed": round(filmed, 1),
                    "talking_share": round(talk / filmed, 2) if filmed else 0.0,
                    "people_share": round(people / n, 2) if n else 0.0,
                    "labels": [k for k, _ in sorted(seen.items(), key=lambda kv: -kv[1])[:8]]},
        "want": [k for k, _ in SECTIONS],
        "max_items": MAX_ITEMS,
    }


# --------------------------------------------------------------------------
# the response, held to its shape
# --------------------------------------------------------------------------

def _s(x, most: int = MAX_LINE) -> str:
    return " ".join(str(x).split())[:most] if isinstance(x, (str, int, float)) and not isinstance(x, bool) else ""


def _item(raw) -> dict | None:
    """One recommendation, as documented. A bare string is taken as its
    guidance; anything without guidance is dropped."""
    if isinstance(raw, str):
        raw = {"guidance": raw}
    if not isinstance(raw, dict):
        return None
    guidance = _s(raw.get("guidance"))
    if not guidance:
        return None
    out = {"guidance": guidance}
    for k in ("id", "name", "when", "why", "instead"):
        v = _s(raw.get(k), 200)
        if v:
            out[k] = v
    ev = raw.get("evidence")
    if isinstance(ev, dict):
        kept = {k: int(ev[k]) for k in ("references", "creators") if isinstance(ev.get(k), (int, float)) and not isinstance(ev.get(k), bool)}
        if kept:
            out["evidence"] = kept
    c = raw.get("confidence")
    if isinstance(c, (int, float)) and not isinstance(c, bool):
        out["confidence"] = round(min(1.0, max(0.0, float(c))), 2)
    nums = raw.get("numbers")
    if isinstance(nums, dict):
        kept = {str(k)[:40]: v for k, v in list(nums.items())[:6]
                if isinstance(v, (int, float)) and not isinstance(v, bool)}
        if kept:
            out["numbers"] = kept
    return out


def normalise(raw) -> dict | None:
    """A provider's answer as guidance, or None when it isn't one (wrong
    type, a version this side doesn't know, or nothing usable in it)."""
    if not isinstance(raw, dict):
        return None
    try:
        if int(raw.get("version", VERSION)) != VERSION:
            return None
    except (TypeError, ValueError):
        return None
    out: dict = {"version": VERSION}
    n = 0
    for key, _ in SECTIONS:
        rows = raw.get(key)
        items = [x for x in (_item(r) for r in (rows if isinstance(rows, list) else [])) if x][:MAX_ITEMS]
        out[key] = items
        n += len(items)
    if not n:
        return None
    lib = raw.get("library")
    if isinstance(lib, dict):
        out["library"] = {k: (_s(lib.get(k), 60) if k in ("id", "updated") else lib.get(k))
                          for k in ("id", "updated", "references", "creators")
                          if (k in ("id", "updated") and _s(lib.get(k), 60))
                          or (k in ("references", "creators") and isinstance(lib.get(k), int) and not isinstance(lib.get(k), bool))}
    return out


def consult(request: dict, timeout: float = TIMEOUT_S) -> tuple[dict | None, dict]:
    """Ask the provider. Never raises and never waits past `timeout`:
    (guidance or None, facts for Make's trace)."""
    fn, source = provider()
    if fn is None:
        return None, {"used": False, "why": source}
    box: dict = {}

    def run() -> None:
        try:
            box["answer"] = fn(copy_of(request))
        except BaseException as e:  # noqa: BLE001 -- the provider's trouble is not Make's
            box["error"] = f"{type(e).__name__}: {str(e)[:160]}"

    th = threading.Thread(target=run, daemon=True, name="research-provider")
    th.start()
    th.join(timeout)
    if th.is_alive():
        return None, {"used": False, "source": source, "why": f"no answer within {timeout:g} s"}
    if "error" in box:
        return None, {"used": False, "source": source, "why": "the provider failed: " + box["error"]}
    got = normalise(box.get("answer"))
    if got is None:
        return None, {"used": False, "source": source, "why": "nothing usable came back (empty, or not the documented shape)"}
    return got, {"used": True, "source": source, "library": got.get("library"),
                 "items": {k: len(got[k]) for k, _ in SECTIONS if got[k]}}


def copy_of(x):
    return json.loads(json.dumps(x))


# --------------------------------------------------------------------------
# for the director
# --------------------------------------------------------------------------

def _line(it: dict, avoid: bool = False) -> str:
    s = (it["name"] + ": " if it.get("name") else "") + it["guidance"]
    if it.get("when"):
        s += f" (when: {it['when']})"
    if avoid and it.get("instead"):
        s += f" Instead: {it['instead']}"
    if it.get("why"):
        s += f" Why: {it['why']}"
    ev = it.get("evidence") or {}
    if ev.get("references"):
        s += f" [seen in {ev['references']} videos" + (f" by {ev['creators']} creators" if ev.get("creators") else "") + "]"
    return s


def text(guidance: dict | None) -> str:
    """The guidance as the director reads it: "" when there is none. The
    heading is what keeps it a recommendation."""
    if not guidance:
        return ""
    head = ("What editors of videos like this tend to do (from a library of studied reference videos). These are "
            "recommendations, each for the situation it names: use one only where this footage has that situation, and say "
            "so in the shot's purpose. The footage, what the creator said, and the rules above outrank all of them; never "
            "copy a reference's timeline, words or lettering.")
    out, room = [head], MAX_CHARS - len(head)
    for key, title in SECTIONS:
        rows = guidance.get(key) or []
        lines = []
        for it in rows:
            ln = "- " + _line(it, avoid=key == "anti_patterns")
            if room - len(ln) - len(title) - 4 < 0:
                break
            lines.append(ln)
            room -= len(ln) + 1
        if lines:
            out.append(title + ":\n" + "\n".join(lines))
            room -= len(title) + 3
    return "\n".join(out) if len(out) > 1 else ""
