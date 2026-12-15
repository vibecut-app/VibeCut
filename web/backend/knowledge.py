"""Reference knowledge for the director: an optional, injectable provider.

The Creative Research Engine (branch feature/creative-research-engine)
supplies reusable editing patterns derived from reference videos. The
director (direct.py for the rules, cutplan.ask for a model) *may* consume
them as contextual recommendations. Nothing here is required: with no
provider, a provider that raises, or an answer that doesn't fit the shape
below, `guidance()` returns {} and the director uses its own priors.

The interface is one JSON object per query (documented in
design/specs/creative-knowledge-interface.md; VERSION 1):

  query (what the director asks with)
    {"direction": "personality|cinematic|dayreel|chaotic|minimal",
     "format": "short|tall|wide", "seconds": 60.0,
     "footage": {"clips": 42, "stops": 6, "talk_clips": 9, "laughs": 2}}

  answer (every key optional; unknown keys are ignored)
    {"version": 1, "source": "where this came from, for the trace",
     "narrative_strategies": [{"id": "...", "text": "...", "when": "..."}],
     "patterns":             [{"id": "...", "text": "...", "when": "..."}],
     "anti_patterns":        [{"id": "...", "text": "..."}],
     "pacing":     {"broll_s": [lo, hi], "talk_max_s": 9, "talk_share": 0.6, "opening_s": 2.5},
     "audio":      {"music_gain": 0.4, "music_from": "start|after_open",
                    "music_out_on_talk": false, "ambience": true},
     "typography": {"words": "none|said|scene", "words_per_scene": 2}}

Three ways to provide it, first that answers wins:
  1. `set_provider(fn)`: any callable `fn(query) -> dict | None` (in process);
  2. a JSON file named by `VIBECUT_KNOWLEDGE`, or `knowledge.json` in
     design/research/references/ : either one answer, or
     {"version": 1, "directions": {"<direction>" | "*": answer}};
  3. the Creative Research Engine's library, when its package
     (`creative_research`) is in the tree and has a library: its picks for
     this footage, as text;
  4. what the founder's reference videos measured
     (design/research/references/*-creator-references.json `by_kind`),
     as pacing only.

Numbers are clamped to what the renderer and the footage rules allow before
the director sees them; text is passed to a model as recommendations and is
never executed. `tests/test_knowledge.py`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

VERSION = 1
REFS = Path(__file__).resolve().parents[2] / "design" / "research" / "references"
KIND = {"personality_vlog": "personality", "cinematic_diary": "cinematic", "day_reel": "dayreel",
        "chaotic_genz": "chaotic", "minimal_lifestyle": "minimal"}
TEXT_KEYS = ("narrative_strategies", "patterns", "anti_patterns")
MAX_ITEMS, MAX_CHARS = 8, 240
MEASURED_MIN = 2             # the built-in record speaks for a kind only from this many whole videos

_provider = None


def set_provider(fn) -> None:
    """Register `fn(query) -> dict | None`; None takes it off."""
    global _provider
    _provider = fn


def _num(v, lo: float, hi: float):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return round(max(lo, min(hi, x)), 3) if x == x else None


def clean(ans) -> dict:
    """An answer held to the interface: known keys, bounded numbers, short
    text. {} for anything that isn't an answer."""
    if not isinstance(ans, dict):
        return {}
    out: dict = {}
    if ans.get("source"):
        out["source"] = str(ans["source"])[:120]
    for k in TEXT_KEYS:
        rows = []
        for r in (ans.get(k) or [])[:MAX_ITEMS] if isinstance(ans.get(k), list) else []:
            if isinstance(r, str):
                r = {"text": r}
            if isinstance(r, dict) and str(r.get("text") or "").strip():
                rows.append({"id": str(r.get("id") or "")[:40], "text": " ".join(str(r["text"]).split())[:MAX_CHARS],
                             "when": " ".join(str(r.get("when") or "").split())[:MAX_CHARS]})
        if rows:
            out[k] = rows
    p = ans.get("pacing") if isinstance(ans.get("pacing"), dict) else {}
    pacing = {}
    b = p.get("broll_s")
    if isinstance(b, (list, tuple)) and len(b) == 2:
        lo, hi = _num(b[0], 0.4, 10.0), _num(b[1], 0.5, 12.0)
        if lo is not None and hi is not None and lo < hi:
            pacing["broll_s"] = (lo, hi)
    for k, (lo, hi) in {"talk_max_s": (2.0, 30.0), "talk_share": (0.0, 0.9), "opening_s": (0.8, 8.0)}.items():
        v = _num(p.get(k), lo, hi)
        if v is not None:
            pacing[k] = v
    if pacing:
        out["pacing"] = pacing
    a = ans.get("audio") if isinstance(ans.get("audio"), dict) else {}
    audio = {}
    g = _num(a.get("music_gain"), 0.1, 0.8)
    if g is not None:
        audio["music_gain"] = g
    if a.get("music_from") in ("start", "after_open"):
        audio["music_from"] = a["music_from"]
    for k in ("music_out_on_talk", "ambience"):
        if isinstance(a.get(k), bool):
            audio[k] = a[k]
    if audio:
        out["audio"] = audio
    t = ans.get("typography") if isinstance(ans.get("typography"), dict) else {}
    typo = {}
    if t.get("words") in ("none", "said", "scene"):
        typo["words"] = t["words"]
    n = _num(t.get("words_per_scene"), 0, 4)
    if n is not None:
        typo["words_per_scene"] = int(n)
    if typo:
        out["typography"] = typo
    return out


def _from_file(direction: str) -> dict:
    for f in (os.environ.get("VIBECUT_KNOWLEDGE"), str(REFS / "knowledge.json")):
        if not f:
            continue
        try:
            doc = json.loads(Path(f).read_text())
        except (OSError, ValueError):
            continue
        if isinstance(doc, dict) and isinstance(doc.get("directions"), dict):
            both = {**(doc["directions"].get("*") or {}), **(doc["directions"].get(direction) or {})}
            if both:
                return {"source": doc.get("source") or os.path.basename(f), **both}
        elif isinstance(doc, dict):
            return doc
    return {}


def _measured(direction: str) -> dict:
    """Pacing from the founder's reference videos: only for a kind with at
    least MEASURED_MIN videos that were read whole (an opening is not a
    video: the 2026-12-14 record read four long vlogs on their first minute
    only, and their teaser's half-second shots are not how they are cut)."""
    try:
        f = sorted(REFS.glob("*-creator-references.json"))[-1]
        doc = json.loads(f.read_text())
    except (IndexError, OSError, ValueError):
        return {}
    for k, v in (doc.get("by_kind") or {}).items():
        if KIND.get(k) != direction or not isinstance(v, dict):
            continue
        if int(v.get("n_whole") or 0) < MEASURED_MIN or int(v.get("n_whole") or 0) != int(v.get("n") or 0):
            return {}
        rows = [x.get("shots") or {} for x in doc.get("videos") or [] if x.get("id") in (v.get("ids") or [])]
        lo = sorted(float(r["p25_s"]) for r in rows if isinstance(r.get("p25_s"), (int, float)))
        hi = sorted(float(r["p75_s"]) for r in rows if isinstance(r.get("p75_s"), (int, float)))
        if lo and hi:
            return {"source": f"{f.name} ({len(rows)} videos of this kind, read whole)",
                    "pacing": {"broll_s": [max(0.5, lo[len(lo) // 2]), max(0.8, hi[len(hi) // 2])]}}
    return {}


STORY_KINDS = ("scene_strategy", "narrative_strategy")
INTENT = {"personality": "personality vlog, realistic, like me", "cinematic": "cinematic diary, calm, emotional",
          "dayreel": "day in my life reel, fun, fast", "chaotic": "chaotic funny vlog, fast, energetic",
          "minimal": "minimal lifestyle, calm, aesthetic"}


def _from_research(query: dict) -> dict:
    """The Creative Research Engine's library, when its package is in the
    tree (branch feature/creative-research-engine): its picks for this
    footage as text recommendations. Its patterns carry no numbers this
    interface takes, so pacing still comes from elsewhere. Reads the
    library on disk only: no network, nothing spent."""
    try:
        from creative_research import retrieve_editing_patterns
    except Exception:  # noqa: BLE001 -- not merged yet, or broken: the director works without it
        return {}
    foot = query.get("footage") or {}
    tags = [t for t, on in (("talk_to_camera", foot.get("talk_clips")), ("laughter", foot.get("laughs"))) if on]
    fmt = str(query.get("format") or "")
    got = retrieve_editing_patterns(INTENT.get(str(query.get("direction")), "vlog"), {"tags": tags + list(foot.get("tags") or [])},
                                    "short" if fmt == "short" else "youtube", query.get("seconds"), top_k=5)
    if not got.get("library_version"):
        return {}

    def row(c):
        can = (c.get("vibecut") or {}).get("capability") if isinstance(c.get("vibecut"), dict) else None
        if can in ("cannot", "unknown"):
            return None          # never recommend what the renderer can't do
        return {"id": c.get("id"), "text": f"{c.get('name')}: {c.get('goal')}", "when": c.get("trigger")}
    rows = [(c.get("kind"), row(c)) for c in got.get("patterns") or []]
    return {"version": VERSION, "source": f"creative_research library {got['library_version']}",
            "narrative_strategies": [r for k, r in rows if r and k in STORY_KINDS],
            "patterns": [r for k, r in rows if r and k not in STORY_KINDS],
            "anti_patterns": [{"id": c.get("id"), "text": f"{c.get('name')}: {c.get('goal')}"} for c in got.get("anti_patterns") or []]}


def _with_pacing(g: dict, direction: str) -> dict:
    """The library's words with the measured pacing beside them."""
    if g and not g.get("pacing"):
        m = _measured(direction)
        if m.get("pacing"):
            g = {**g, "pacing": m["pacing"]}
    return g


def guidance(query: dict) -> dict:
    """What is known for this edit, cleaned; {} when nothing is. Never raises."""
    direction = str((query or {}).get("direction") or "")
    for get in ((lambda: _provider(query) if _provider else None), lambda: _from_file(direction), lambda: _with_pacing(_from_research(query or {}), direction),
                lambda: _measured(direction)):
        try:
            got = clean(get())
        except Exception:  # noqa: BLE001 -- a provider that fails is a provider that isn't there
            got = {}
        if got:
            return got
    return {}


def as_text(g: dict) -> str:
    """The recommendations as words for a model that directs. "" when there are none."""
    parts = []
    for k, head in (("narrative_strategies", "Narrative strategies that fit"), ("patterns", "Editing patterns, each only where its condition holds"),
                    ("anti_patterns", "Avoid")):
        rows = g.get(k) or []
        if rows:
            parts.append(head + ":\n" + "\n".join(f"- {r['text']}" + (f" (when: {r['when']})" if r.get("when") else "") for r in rows))
    if not parts:
        return ""
    return "From the reference research (recommendations for this footage, not rules; never copy a reference's timeline):\n" + "\n".join(parts)
