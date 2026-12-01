"""Your style: everything VibeCut knows about how a creator's videos look,
in one list, each line theirs to say yes or no to.

The brief of 2026-11-30 (its section 5, "Personal Creative DNA";
design/specs/story-director.md, plan item 3). The knowledge was already
here, in seven stores that never met: a learnt reel's traits (reference.py,
cutgrammar/style.py), the library's vibes (vibes.py), saved recipes
(recipes.py), the picks that follow the creator (defaults.py), habits
(habits.py), confirmed rules (preferences.py), the caption voice
(captionmem.py) and the music taste (songs.py). This module *reads* them
into one list of traits and keeps only what none of them had a place for:
the creator's answer to each trait, and named sets of them. Nothing is
copied out of a store, so a trait can never disagree with the thing that
acts on it.

A trait is `{id, group, kind, text, value, source, status, ...}`:

- **group**, in the brief's order: colour, rhythm, words, motion, sound,
  story.
- **status** says how well it is known, never how good it is: `seen_once`
  (one reel showed it), `tentative` (several reels, or something picked
  once), `yours` (saved or confirmed by hand, or done on more than one
  video). A preference becomes long-term only by the creator's yes or by
  repeated behaviour, never because a reference showed it once.
- **acts**: `itself` for what is already at work through its own store (a
  habit nudges the picks, the caption voice shapes the lines) until it is
  refused; `chosen` for what a reel, a recipe or a vibe could supply, which
  does nothing until the creator says yes.

Answers per trait (`decide`, `set_strength`): yes, no, a little less or
more (only where the thing underneath has such a knob), for this video or
for good. A no on something that acts by itself goes through to its own
switch, so there is one truth. A refused trait is not applied and is not
offered again; it stays listed under what was refused, to be brought back.

**Mixing.** Each kind of trait has one supplier at a time: the colours
from this reel, the transitions from that one, the pace from a recipe.
`style_of` composes the traits in use into what Make needs: an overlay on
the fingerprint (`shape`, for make.start), and the dress as ops on the
Make turn (`dress`) -- one `apply_style` op carrying one reel's grade and
another's transitions, the caption style, a transition for every cut, an
effect. Same turn, one Undo, as a recipe is applied.

**Named styles.** The approved set saved under a name ("Everyday vlog"),
kept as a snapshot so it means the same next month; picked in the two
picks beside "Cut it like".

**Restraint.** A style that says few words and plain cuts must not have
decoration added to it by the app's own habits: `limits` reads that out of
the traits in use, Make is told (`shape["plain"]`, a wordless `text`), and
`restrain` takes out of the turn whatever would still add some. `adds`
counts what a board has had added, so the claim can be checked.

No model is asked anything here and nothing is generated. A reel's font
is never a trait: recognising a font is not a licence to draw it
(CLAUDE.md). Kept in $VIBECUT_CACHE/dna.json, mirrored as kind "dna"
(cloud.py). FEW_WORDS, NO_WORDS and STRENGTHS are priors.
"""

from __future__ import annotations

import json
import re
import threading
import time
import uuid

from . import (captionmem, cloud, defaults, effects, habits, looks, overlays, recipes, reference, remix,
               restyle, songs, tempo, timeline, transitions, vibes)
from .indexer import CACHE

FILE = CACHE / "dna.json"
GROUPS = ("colour", "rhythm", "words", "motion", "sound", "story")
GROUP_NAMES = {"colour": "Colour", "rhythm": "Rhythm", "words": "Words on screen", "motion": "Motion",
               "sound": "Sound", "story": "Story"}
SEEN_ONCE, TENTATIVE, YOURS = "seen_once", "tentative", "yours"
STATUS_NAMES = {SEEN_ONCE: "Seen once", TENTATIVE: "Not sure yet", YOURS: "Yours"}
SCOPES = ("always", "video")
STRENGTHS = (0.5, 1.0, 1.5)      # a little less / as it is / a little more [prior]
NO_WORDS = 0.05                  # words on screen under this share of the time: none (make.ops's own line)
FEW_WORDS = 0.2                  # under this: a title and nothing else [prior]
CURRENT = "current"              # the style that is everything said yes to so far, unnamed
PREFIX = "style:"
NAME_MAX = 40
VERSION = 1
# one supplier at a time for each of these: the latest yes wins
SLOT = {"look": "look", "frame": "frame", "pace": "pace", "words": "words", "caption_style": "caption_style",
        "caption_enter": "caption_enter", "transitions": "transitions", "plain": "transitions", "effect": "effect",
        "music": "music", "music_on": "music_on", "sfx": "sfx", "opening": "opening", "ending": "ending"}
# what Make puts on a shot that a plain style doesn't want
MOVES = ("punch", "speed", "effect", "effect_amount")
CUTS = {"between": "cut", "within": "cut", "dur": 0.0, "open": False, "close": False}
# picks that Make writes down again on every video: seeing one in the store
# again is not the creator choosing it again
RENOTED = ("look", "music", "sfx")
PROFILE_KEYS = ("pace", "transition", "captions", "caption_template")
_lock = threading.RLock()


class DNAError(ValueError):
    pass


# --------------------------------------------------------------------------
# what this module keeps itself: answers and named styles
# --------------------------------------------------------------------------

def _read() -> dict:
    try:
        d = json.loads(FILE.read_text())
    except (OSError, ValueError):
        d = {}
    return {"decisions": dict(d.get("decisions") or {}), "styles": list(d.get("styles") or []),
            "forgot_at": float(d.get("forgot_at") or 0.0), "at": float(d.get("at") or 0.0)}


def _write(d: dict, sync: bool = True) -> None:
    d["at"] = time.time() if sync else d.get("at", 0.0)
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    tmp.replace(FILE)
    if sync:
        cloud.push("dna", "decisions", {"decisions": d["decisions"], "forgot_at": d["forgot_at"]}, d["at"])


def forgot_at() -> float:
    """When "Delete everything" was last pressed: what a video said before
    then is not evidence any more (habits.derive)."""
    return _read()["forgot_at"]


def strength_of(tid: str) -> float:
    """How strongly a trait acts: 1 unless the creator turned it up or down."""
    try:
        return float((_read()["decisions"].get(tid) or {}).get("strength") or 1.0)
    except (TypeError, ValueError):
        return 1.0


def refused(tid: str) -> bool:
    d = _read()["decisions"].get(tid) or {}
    return d.get("verdict") == "rejected" and d.get("scope", "always") == "always"


def allowed(picks: dict) -> dict:
    """The remembered picks (defaults.get) without the ones refused here: a
    refused pick is not offered as "as last time" again."""
    return {k: v for k, v in picks.items() if not refused(f"default:{k}:{v}")}


# --------------------------------------------------------------------------
# reading the stores into traits
# --------------------------------------------------------------------------

def _trait(tid: str, group: str, kind: str, text: str, value: dict, source: dict, status: str, acts: str,
           strengths: tuple | None = None, swatch: list[str] | None = None, frame: str | None = None,
           on: bool = True, fixed: bool = False) -> dict:
    text = text[:1].upper() + text[1:]
    return {"id": tid, "group": group, "kind": kind, "text": text, "value": value, "source": source,
            "status": status, "acts": acts, "strengths": list(strengths) if strengths else None,
            "swatch": swatch, "frame": frame, "on": on, "fixed": fixed}


def _hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(int(max(0, min(255, round(float(c))))) for c in rgb)


def _swatch(lk: dict) -> list[str] | None:
    """A reel's shadows, midtones and highlights as three colours: the tone
    at the 10th, 50th and 90th percentile with that band's own tint."""
    tone = lk.get("tone") or []
    if len(tone) < 15:
        return None
    return [_hex([tone[i] + o for o in (lk.get(band) or (0, 0, 0))])
            for i, band in ((4, "shadow"), (9, "mid"), (14, "high"))]


def _look_trait(tid: str, look_id: str, source: dict, status: str, acts: str) -> dict | None:
    lk = looks.get(look_id)
    if not lk:
        return None
    return _trait(tid, "colour", "look", f"the {lk['name']} look", {"look": look_id}, source, status, acts,
                  swatch=list((lk.get("type") or {}).get("palette") or [])[:3] or None)


def _fp_traits(key: str, fp: dict, have: dict, source: dict, status: str) -> list[dict]:
    """The traits a fingerprint carries (remix.fingerprint), each with the
    slice of it Make would take. `have`: which were really measured, with
    their words, since a fingerprint fills what it wasn't given."""
    out = []
    if have.get("pace"):
        out.append(_trait(f"{key}:pace", "rhythm", "pace", have["pace"],
                          {"fp": {k: fp[k] for k in ("median_s", "curve", "spread")}}, source, status, "chosen"))
    if have.get("words") and fp.get("text"):
        out.append(_trait(f"{key}:words", "words", "words", have["words"], {"fp": {"text": fp["text"]}},
                          source, status, "chosen"))
    if have.get("music"):
        out.append(_trait(f"{key}:music", "sound", "music", have["music"],
                          {"fp": {k: fp.get(k) for k in ("bpm", "arc", "energy", "bright")}}, source, status, "chosen"))
    if have.get("opening"):
        out.append(_trait(f"{key}:opening", "story", "opening", have["opening"], {"fp": {"hook_s": fp["hook_s"]}},
                          source, status, "chosen"))
    if have.get("ending") and fp.get("last_s"):
        out.append(_trait(f"{key}:ending", "story", "ending", have["ending"], {"fp": {"last_s": fp["last_s"]}},
                          source, status, "chosen"))
    return out


def _said(part: dict | None, n: int = 3) -> str:
    return ", ".join(((part or {}).get("words") or [])[:n])


def _measured(part: dict | None) -> bool:
    return bool(part) and not part.get("pending")


def _from_reference(r: dict) -> list[dict]:
    s, key = r["style"], "ref:" + r["rid"]
    name = (r.get("title") or "a reel")[:60]
    src = {"kind": "reference", "key": key, "name": name, "line": f"Seen once, in the reel “{name}”"}
    out: list[dict] = []
    lk = s.get("look")
    if lk and lk.get("words"):
        out.append(_trait(f"{key}:look", "colour", "look", ", ".join(lk["words"][:4]), {"ref": r["rid"]}, src,
                          SEEN_ONCE, "chosen", strengths=(0.5, 1.0), swatch=_swatch(lk)))
    fr = s.get("frame") or {}
    if fr.get("letterbox"):
        out.append(_trait(f"{key}:frame", "colour", "frame", f"cinematic bars ({fr['letterbox']:.2f}:1), on a wide video",
                          {"letterbox": fr["letterbox"]}, src, SEEN_ONCE, "chosen"))
    w = s.get("words")
    have = {"pace": _said(s.get("pace")), "music": _said(s.get("music")) if _measured(s.get("music")) else "",
            "words": _said(w) if _measured(w) and (w or {}).get("share") is not None else "",
            "opening": _said(s.get("opening"), 2), "ending": _said(s.get("ending"))}
    out += _fp_traits(key, remix.fingerprint([s]), have, src, SEEN_ONCE)
    tr = s.get("transitions")
    if tr and tr.get("words"):
        out.append(_trait(f"{key}:transitions", "motion", "transitions", ", ".join(tr["words"][:3]),
                          {"policy": restyle.transition_policy(tr)}, src, SEEN_ONCE, "chosen"))
    return out


def _from_vibe(v: dict) -> list[dict]:
    fp, key = v.get("fingerprint") or {}, "lib:" + v["id"]
    if not fp.get("median_s"):
        return []
    n = int(v.get("n") or 0)
    src = {"kind": "vibe", "key": key, "name": v.get("name") or v["id"],
           "line": f"What {n} reels have in common (“{v.get('name') or v['id']}”)"}
    t = fp.get("text") or {}
    have = {"pace": f"about {fp['median_s']:.1f} s a shot",
            "music": (f"music around {fp['bpm'][0]:.0f}–{fp['bpm'][1]:.0f} BPM "
                      + ("with a steady feel" if fp.get("arc") == "steady" else f"that {fp.get('arc') or 'builds'}")) if fp.get("bpm") else "",
            "words": (f"words on screen {round(float(t.get('share') or 0) * 100)}% of the time"
                      + (f", {recipes._where(t['band'])}" if t.get("band") else "")) if t else "",
            "opening": f"first shot held {fp['hook_s']:.1f} s" if fp.get("hook_s") else "",
            "ending": f"last shot held {fp['last_s']:.1f} s" if fp.get("last_s") else ""}
    return _fp_traits(key, fp, have, src, TENTATIVE)


def _from_recipe(rec: dict) -> list[dict]:
    s, d, key = rec.get("style") or {}, rec.get("dress") or {}, recipes.PREFIX + rec["id"]
    video = (rec.get("source") or {}).get("name")
    src = {"kind": "recipe", "key": key, "name": rec["name"],
           "line": f"From your recipe “{rec['name']}”" + (f", saved from “{video}”" if video else "")}
    pid = (rec.get("source") or {}).get("project")
    frame = f"/api/projects/{pid}/poster" if pid and re.fullmatch(r"[0-9a-f]{12}", str(pid)) else None
    out: list[dict] = []
    if d.get("look"):
        t = _look_trait(f"{key}:look", d["look"], src, YOURS, "chosen")
        if t:
            out.append(t)
    w = s.get("words") or {}
    have = {"pace": _said(s.get("pace")), "music": _said(s.get("music")) if d.get("music") and s.get("music") else "",
            "words": _said(w) if w.get("share") is not None else "",
            "ending": f"last shot held {s['ending']['last_s']:.1f} s" if (s.get("ending") or {}).get("last_s") else ""}
    if have["music"] == "" and d.get("music") and (s.get("music") or {}).get("bpm"):
        have["music"] = f"music around {s['music']['bpm']:.0f} BPM"
    out += _fp_traits(key, recipes.fingerprint(rec), have, src, YOURS)
    cap = d.get("captions") or {}
    if cap and w.get("share"):
        said = overlays.TEMPLATES.get(cap.get("template"), "Soft") + " captions"
        if overlays.TYPEFACES.get(cap.get("typeface")):
            said += f" in {overlays.TYPEFACES[cap['typeface']]}"
        out.append(_trait(f"{key}:captions", "words", "caption_style", said, {"style": cap}, src, YOURS, "chosen"))
    tr, fx = d.get("transition") or {}, d.get("effect") or {}
    if tr.get("kind") in transitions.KINDS and tr["kind"] != "cut":
        out.append(_trait(f"{key}:transitions", "motion", "transitions",
                          f"{transitions.KINDS[tr['kind']]['name'].lower()} between every shot",
                          {"every": {"kind": tr["kind"], "dur": tr.get("dur")}}, src, YOURS, "chosen"))
    if fx.get("effect") in effects.KINDS:
        out.append(_trait(f"{key}:effect", "motion", "effect", f"{effects.KINDS[fx['effect']]} on every shot",
                          {"effect": fx["effect"], "amount": float(fx.get("effect_amount", 1.0))}, src, YOURS,
                          "chosen", strengths=STRENGTHS))
    if not (tr.get("kind") in transitions.KINDS and tr["kind"] != "cut") and fx.get("effect") not in effects.KINDS:
        out.append(_trait(f"{key}:plain", "motion", "plain", "straight cuts, nothing added to the shots",
                          {"plain": True}, src, YOURS, "chosen"))
    if not d.get("music"):
        out.append(_trait(f"{key}:music_on", "sound", "music_on", "no music", {"on": False}, src, YOURS, "chosen"))
    for t in out:
        t["frame"] = frame
    return out


def _from_defaults() -> list[dict]:
    mine = defaults.get()
    made = defaults.asked() == "made"
    out: list[dict] = []

    def src(k: str) -> tuple[dict, str]:
        if made and k in PROFILE_KEYS:
            return {"kind": "default", "key": f"default:{k}", "name": "your profile",
                    "line": "From your profile: you said your videos start this way"}, YOURS
        return {"kind": "default", "key": f"default:{k}", "name": "last time",
                "line": "You picked it last time"}, TENTATIVE

    def add(k: str, group: str, kind: str, text: str, value: dict, swatch=None) -> None:
        s, status = src(k)
        out.append(_trait(f"default:{k}:{mine[k]}", group, kind, text, {**value, "key": k}, s, status, "itself",
                          swatch=swatch))

    if mine.get("look"):
        lk = looks.get(mine["look"])
        if lk:
            add("look", "colour", "look", f"the {lk['name']} look", {"look": mine["look"]},
                list((lk.get("type") or {}).get("palette") or [])[:3] or None)
    if mine.get("pace") in tempo.NAMES:
        add("pace", "rhythm", "tempo", tempo.NAMES[mine["pace"]], {"pace": mine["pace"]})
    if mine.get("captions") == "off":
        add("captions", "words", "words", "no captions",
            {"fp": {"text": {"share": 0.0, "band": None, "hold_s": None, "upper": False, "samples": [], "first_s": None}}})
    elif mine.get("captions") == "subtitles":
        add("captions", "words", "caption_mode", "subtitles of what's said", {"mode": "subtitles"})
    if mine.get("caption_template") in overlays.TEMPLATES:
        add("caption_template", "words", "caption_style", f"{overlays.TEMPLATES[mine['caption_template']]} captions",
            {"style": {"template": mine["caption_template"]}})
    if mine.get("caption_enter") in overlays.ENTERS:
        add("caption_enter", "words", "caption_enter", f"captions arrive with “{overlays.ENTERS[mine['caption_enter']]}”",
            {"style": {"enter": mine["caption_enter"]}})
    if mine.get("transition") in transitions.KINDS:
        k = mine["transition"]
        add("transition", "motion", "transitions",
            "straight cuts" if k == "cut" else f"{transitions.KINDS[k]['name'].lower()} at every cut",
            {"every": {"kind": k, "dur": None}})
    if mine.get("music") in ("on", "off"):
        add("music", "sound", "music_on", "music under your videos" if mine["music"] == "on" else "no music",
            {"on": mine["music"] == "on"})
    if mine.get("sfx") in ("on", "off"):
        add("sfx", "sound", "sfx", "sounds on the transitions" if mine["sfx"] == "on" else "no sounds on the transitions",
            {"on": mine["sfx"] == "on"})
    return out


def _from_habits() -> list[dict]:
    out = []
    for h in habits.load():
        src = {"kind": "habit", "key": "habit:" + h["id"], "name": "what you did",
               "line": "From what you did on " + _and([f"“{x}”" for x in h.get("evidence") or []]),
               "evidence": list(h.get("evidence") or [])}
        if h.get("label"):
            out.append(_trait("habit:" + h["id"], "story", "label", h["text"],
                              {"habit": h["id"], "label": h["label"], "weight": h.get("weight")}, src, YOURS, "itself",
                              strengths=STRENGTHS, on=not h.get("off")))
        elif h["id"] == "music_off":
            out.append(_trait("habit:" + h["id"], "sound", "music_on", h["text"], {"habit": h["id"], "on": False},
                              src, YOURS, "itself", on=not h.get("off")))
    return out


def _from_captions() -> list[dict]:
    out = []
    for rid, r in captionmem.rules().items():
        n = int(r.get("n") or 0)
        src = {"kind": "caption", "key": "caption:" + rid, "name": "your captions",
               "line": f"From {n} caption{'' if n == 1 else 's'} you typed or changed"}
        out.append(_trait("caption:" + rid, "words", "voice", r["says"], {"rule": rid, "value": r.get("value")}, src,
                          YOURS, "itself", on=bool(r.get("on")) or bool(r.get("describes")), fixed=bool(r.get("describes"))))
    return out


def _from_songs() -> list[dict]:
    picks = songs.load()["picks"]
    if not picks:
        return []
    bpms = sorted(float(p["bpm"]) for p in picks if p.get("bpm"))
    liked: dict[str, int] = {}
    for p in picks:
        for w in p.get("tags") or []:
            liked[w] = liked.get(w, 0) + 1
    top = [w for w, _ in sorted(liked.items(), key=lambda kv: -kv[1])[:3]]
    said = (f"songs around {bpms[len(bpms) // 2]:.0f} BPM" if bpms else "the songs you pick")
    if top:
        said += ", often " + ", ".join(top)
    n = len(picks)
    src = {"kind": "music", "key": "music:taste", "name": "your song picks",
           "line": f"From {n} song{'' if n == 1 else 's'} you picked over the ones offered",
           "evidence": [p.get("title") for p in picks[-5:] if p.get("title")]}
    return [_trait("music:taste", "sound", "taste", said, {"picks": n}, src, YOURS if n >= 2 else TENTATIVE, "itself",
                   strengths=STRENGTHS)]


def _from_rules(prefs) -> list[dict]:
    out = []
    for r in (prefs.active() if prefs is not None else []):
        if r.get("klass") != "long_term" or not r.get("rule"):
            continue
        src = {"kind": "rule", "key": f"rule:{r['id']}", "name": "a rule you confirmed",
               "line": "A rule you confirmed" + (f", when {r['scope']}" if r.get("scope") else "")}
        out.append(_trait(f"rule:{r['id']}", "story", "rule", r["rule"], {"rule": r["id"]}, src, YOURS, "itself"))
    return out


def _and(xs: list[str]) -> str:
    return ", ".join(xs[:-1]) + (" and " if len(xs) > 1 else "") + xs[-1] if xs else "your videos"


def gather(prefs=None) -> list[dict]:
    """Every trait the stores hold, undecorated: nothing here has been asked
    of the creator yet."""
    out: list[dict] = []
    for rec in recipes.list_all():
        out += _from_recipe(rec)
    for r in reference.library():
        full = reference.load(r["rid"])
        if full:
            out += _from_reference(full)
    for v in vibes.list_all():
        out += _from_vibe(v)
    out += _from_defaults() + _from_habits() + _from_captions() + _from_songs() + _from_rules(prefs)
    return out


def traits(project: str | None = None, prefs=None) -> list[dict]:
    """The traits with the creator's answers on them, for `project` (a yes or
    a no "for this video" counts only there). Group order, in use first."""
    ts = gather(prefs)
    with _lock:
        data = _read()
        dec, changed = data["decisions"], False
        for t in ts:
            d = dec.get(t["id"]) or {}
            if (t["source"]["kind"] == "default" and d.get("verdict") == "rejected"
                    and t["value"].get("key") not in RENOTED):
                # refused, cleared, and now back in the store: picked again by hand, which is a yes
                dec.pop(t["id"], None)
                d, changed = {}, True
            here = d.get("scope", "always") == "always" or (project is not None and d.get("project") == project)
            t["scope"] = d.get("scope") if d.get("verdict") else None
            t["approved"] = d.get("verdict") == "approved" and here
            t["refused"] = (d.get("verdict") == "rejected" and here) or not t["on"]
            t["gone"] = t["refused"] and (not t["on"] or d.get("scope", "always") == "always")
            t["decided_at"] = float(d.get("at") or 0.0)
            t["strength"] = float(d.get("strength") or 1.0) if t["strengths"] else None
            if t["approved"] and d.get("scope", "always") == "always":
                t["status"] = YOURS              # the creator's yes is what makes it theirs
        if changed:
            _write(data)
    best: dict[str, dict] = {}
    for t in ts:
        s = SLOT.get(t["kind"])
        if t["acts"] == "chosen" and t["approved"] and not t["refused"] and s:
            if s not in best or t["decided_at"] > best[s]["decided_at"]:
                best[s] = t
    for t in ts:
        s = SLOT.get(t["kind"])
        if t["acts"] == "chosen":
            t["in_use"] = t["approved"] and not t["refused"] and (best.get(s) is t if s else True)
        else:
            t["in_use"] = not t["refused"] and s not in best
        other = best.get(s) if s else None
        t["instead"] = other["source"]["name"] if other is not None and other is not t and not t["in_use"] \
            and not t["refused"] and (t["approved"] or t["acts"] == "itself") else None
    order = {g: i for i, g in enumerate(GROUPS)}
    return sorted(ts, key=lambda t: (order[t["group"]], not t["in_use"], t["status"] != YOURS, t["id"]))


# --------------------------------------------------------------------------
# the creator's answers
# --------------------------------------------------------------------------

def _through(t: dict, verdict: str | None, prefs) -> None:
    """A yes or no on something that acts by itself goes to its own switch."""
    k = t["source"]["kind"]
    if k == "habit":
        habits.switch(t["value"]["habit"], verdict == "rejected")
    elif k == "caption" and not t["fixed"]:
        captionmem.switch(t["value"]["rule"], verdict != "rejected")
    elif k == "default" and verdict == "rejected":
        defaults.note(**{t["value"]["key"]: None})
    elif k == "rule" and verdict == "rejected" and prefs is not None:
        prefs.revoke(t["value"]["rule"], "user")


def decide(tid: str, verdict: str | None, scope: str = "always", project: str | None = None, prefs=None) -> None:
    """Yes ("approved"), no ("rejected") or neither (None: back to unasked),
    for good or for one video."""
    if verdict not in ("approved", "rejected", None):
        raise DNAError("an answer is yes, no, or nothing")
    if scope not in SCOPES:
        raise DNAError("for this video, or always")
    t = next((x for x in gather(prefs) if x["id"] == tid), None)
    with _lock:
        data = _read()
        if t is None and tid not in data["decisions"]:
            raise KeyError(tid)
        if t is not None and t["acts"] != "chosen":
            scope = "always"            # what acts by itself has one switch, not one per video
        if scope == "video" and not project:
            raise DNAError("Open the video this is for first.")
        d = dict(data["decisions"].get(tid) or {})
        for k in ("verdict", "scope", "project", "at", "was"):
            d.pop(k, None)
        if verdict:
            d.update(verdict=verdict, scope=scope, at=time.time())
            if scope == "video":
                d["project"] = project
            if t is not None:
                # enough to list it under what was refused once its store has let go of it
                d["was"] = {"text": t["text"], "group": t["group"], "line": t["source"]["line"]}
        if d:
            data["decisions"][tid] = d
        else:
            data["decisions"].pop(tid, None)
        _write(data)
    if t is not None and t["acts"] == "itself":
        _through(t, verdict, prefs)


def set_strength(tid: str, strength: float, prefs=None) -> None:
    t = next((x for x in gather(prefs) if x["id"] == tid), None)
    if t is None:
        raise KeyError(tid)
    if not t["strengths"] or float(strength) not in t["strengths"]:
        raise DNAError("that can't be turned up or down")
    with _lock:
        data = _read()
        d = dict(data["decisions"].get(tid) or {})
        if float(strength) == 1.0:
            d.pop("strength", None)
        else:
            d["strength"] = float(strength)
        if d:
            data["decisions"][tid] = d
        else:
            data["decisions"].pop(tid, None)
        _write(data)


def reset(prefs=None) -> int:
    """Every answer given on this page taken back: nothing approved, nothing
    refused, everything at its usual strength, the habits' and the caption
    voice's switches on again. Nothing learnt is deleted. Returns how many
    answers went. (A pick or a rule refused here was deleted where it lived;
    that is not brought back.)"""
    with _lock:
        data = _read()
        n = len(data["decisions"])
        data["decisions"] = {}
        _write(data)
    for h in habits.load():
        if h.get("off"):
            habits.switch(h["id"], False)
            n += 1
    for rid, r in captionmem.rules().items():
        if not r.get("on") and not r.get("describes"):
            captionmem.switch(rid, True)
            n += 1
    return n


def learnt(prefs=None) -> dict:
    """What "Delete everything VibeCut has learnt" would delete, counted."""
    return {"reels": len(reference.library()), "vibes": len(vibes.list_all()), "habits": len(habits.load()),
            "phrases": len(habits.phrases()), "captions": len(captionmem.events()),
            "lines": len(captionmem.lines()), "songs": len(songs.load()["picks"]), "picks": len(defaults.get()),
            "answers": len(_read()["decisions"]),
            "kept": {"recipes": len(recipes.list_all()), "styles": len(_read()["styles"]),
                     "rules": len(_from_rules(prefs))}}


def forget_all(prefs=None) -> dict:
    """Delete what was learnt: the reels and vibes, the habits, the caption
    voice, the song taste, the picks remembered from last time, and every
    answer given here. What the creator saved by hand stays: recipes, named
    styles, My resources, the rules they confirmed (each has its own
    delete). Returns what went."""
    was = learnt(prefs)
    for r in reference.library():
        reference.forget(r["rid"])
    for v in vibes.list_all():
        (vibes.DIR / f"{v['id']}.json").unlink(missing_ok=True)
        cloud.push("vibe", "lib:" + v["id"], {"id": v["id"], "deleted": True}, time.time())
    habits._write({"habits": [], "phrases": []})
    captionmem._file().unlink(missing_ok=True)
    songs._path().unlink(missing_ok=True)
    mine = defaults.get()
    if mine:
        defaults.note(**{k: None for k in mine})
    with _lock:
        data = _read()
        data["decisions"] = {}
        data["forgot_at"] = time.time()     # habits.derive: what earlier videos said is not evidence any more
        _write(data)
    return was


# --------------------------------------------------------------------------
# one style out of the traits in use: what Make needs
# --------------------------------------------------------------------------

def _cuts_only(v: dict) -> bool:
    p = v.get("policy")
    if p:
        return p.get("between") == "cut" and p.get("within") == "cut" and not p.get("open") and not p.get("close")
    return (v.get("every") or {}).get("kind") == "cut"


def limits(ts: list[dict]) -> dict:
    """What a style asks the app *not* to add. `words`: "none" or "few" when
    its words trait says the screen is (nearly) bare; `plain`: its motion
    traits are all plain cuts, so no transition, effect, push, speed ramp,
    flash, transition sound or camera move is added."""
    words = None
    for t in ts:
        if t["kind"] == "words":
            share = float(((t["value"].get("fp") or {}).get("text") or {}).get("share") or 0.0)
            words = "none" if share < NO_WORDS else "few" if share < FEW_WORDS else None
    motion = [t for t in ts if t["group"] == "motion"]
    plain = bool(motion) and all(t["kind"] == "plain" or (t["kind"] == "transitions" and _cuts_only(t["value"]))
                                 for t in motion)
    return {"words": words, "plain": plain}


def compose(ts: list[dict], sid: str, name: str) -> dict:
    """The traits in use -> one style: the fingerprint overlay (`shape`) and
    the dress, each piece from the source that supplies it."""
    st: dict = {"id": sid, "name": name, "shape": {}, "look": None, "ref_look": None, "policy": None, "every": None,
                "letterbox": None, "captions": {}, "effect": None, "music": None, "sfx": None, "phrasing": [],
                "sources": {}, "traits": ts}
    for t in ts:
        k, v = t["kind"], t["value"]
        s = float(t.get("strength") or 1.0)
        if t["acts"] == "chosen":
            names = st["sources"].setdefault(t["group"], [])
            if t["source"]["name"] not in names:
                names.append(t["source"]["name"])
        if k == "look":
            if v.get("ref"):
                st["ref_look"] = {"rid": v["ref"], "strength": min(1.0, s), "name": t["source"]["name"]}
            else:
                st["look"] = v.get("look")
        elif k == "frame":
            st["letterbox"] = v.get("letterbox")
        elif k in ("pace", "opening", "ending", "music", "words"):
            st["shape"].update(v.get("fp") or {})
            if k == "pace":
                # the cut itself comes from somewhere: Make cuts like it, as it does for a vibe
                st["shape"].update(refs_used=True, like=f"your style “{name}”" if sid != CURRENT else "your style")
            if k == "words":
                st["phrasing"] += list(((v.get("fp") or {}).get("text") or {}).get("samples") or [])
        elif k in ("caption_style", "caption_enter"):
            st["captions"].update(v.get("style") or {})
        elif k == "transitions":
            st["policy"], st["every"] = v.get("policy"), v.get("every")
        elif k == "effect":
            st["effect"] = {"effect": v["effect"], "effect_amount": round(max(0.25, min(2.0, float(v.get("amount", 1.0)) * s)), 2)}
        elif k == "music_on":
            st["music"] = bool(v.get("on"))
        elif k == "sfx":
            st["sfx"] = bool(v.get("on"))
    st["limits"] = limits(ts)
    if st["limits"]["plain"]:
        st["shape"]["plain"] = True
        st["sfx"] = False
    if st["limits"]["words"] == "none" and "text" in st["shape"]:
        st["shape"]["text"] = {**st["shape"]["text"], "share": 0.0}
    if st["limits"]["words"] == "few":
        st["shape"]["titles_only"] = True      # make.ops: the title, and no line per stop
    return st


def style_of(which: str | None, project: str | None = None, prefs=None) -> dict | None:
    """The style a Make was asked for: a named one (`style:<id>`), or
    "current" = everything said yes to so far. None when there is nothing
    to apply (no such style; or nothing chosen, which is VibeCut as usual)."""
    if not which:
        return None
    if which == CURRENT:
        ts = [t for t in traits(project, prefs) if t["in_use"]]
        if not any(t["acts"] == "chosen" for t in ts):
            return None
        return compose([t for t in ts if t["kind"] in SLOT], CURRENT, "your style")
    rec = get_style(which)
    if rec is None:
        return None
    return compose([t for t in rec["traits"] if t["kind"] in SLOT], PREFIX + rec["id"], rec["name"])


def shape_for(style: dict | None) -> dict | None:
    return dict(style["shape"]) if style and style["shape"] else None


def restrain(ops: list[dict], lim: dict) -> list[dict]:
    """The turn's ops without what the style asks not to have added."""
    out, titled = [], False
    for op in ops:
        k = op.get("op")
        if lim.get("plain"):
            if k == "set_transition" and op.get("kind") not in ("cut", "auto"):
                continue
            if k == "set_shot" and any(m in op for m in MOVES):
                op = {a: b for a, b in op.items() if a not in MOVES}
                if set(op) <= {"op", "shot"}:
                    continue
            if k == "set_music" and op.get("sfx"):
                op = {**op, "sfx": []}
        if lim.get("words"):
            if k == "add_overlay":
                if lim["words"] == "none" or op.get("kind") != "title" or titled:
                    continue
                titled = True
            if k == "overlay_style" and lim["words"] == "none":
                continue
        out.append(op)
    return out


def dress(style: dict, ops: list[dict], trial, cat=None, wide: bool = False) -> tuple[list[dict], list[dict], list[str]]:
    """The style on a Make turn: its ops restrained, then what the style
    adds -- the caption style, the transition for every cut, the effect, and
    one apply_style op carrying whichever reel's grade and whichever reel's
    transitions the style names. `trial(ops)` -> the board those ops make.
    Returns (the turn's own ops, the style's ops after them, notes); a piece
    that can't be put on is said, not hidden."""
    lim, notes = style["limits"], []
    base = restrain(ops, lim)
    board = trial(base)
    out: list[dict] = []
    cap = dict(style.get("captions") or {})
    if cap and lim["words"] != "none":
        try:
            cap = overlays.clean_style(cap)
        except overlays.OverlayError:
            cap = {}
        if cap:
            out.append({"op": "overlay_style", **cap, "source": "style"})
    if not lim["plain"]:
        ev = style.get("every")
        if ev and ev.get("kind") in transitions.KINDS:
            out.append({"op": "set_transition", "all": True, "kind": ev["kind"], "dur": ev.get("dur")})
        fx = style.get("effect")
        if fx and fx.get("effect") in effects.KINDS:
            for it in timeline.layout(board):
                if it["kind"] == "shot":
                    out.append({"op": "set_shot", "shot": it["key"], **fx})
    borrowed: list[str] = []
    op: dict = {"op": "apply_style", "ref": None, "name": style["name"], "style": {}}
    if lim["plain"]:
        borrowed.append("transitions")
        op["style"]["transitions"] = dict(CUTS)
        op["still"] = True                 # and no camera move from the look (looks.camera)
    elif style.get("policy"):
        borrowed.append("transitions")
        op["style"]["transitions"] = dict(style["policy"])
    if style.get("letterbox") and wide:
        borrowed.append("frame")
        op["style"]["letterbox"] = style["letterbox"]
    rl = style.get("ref_look")
    if rl:
        try:
            if board is None or cat is None:
                raise ValueError("there is no cut to fit it to")
            fit = reference.fit_look(rl["rid"], board, cat, "subtle" if rl["strength"] <= 0.5 else "full")
            borrowed.append("look")
            op.update(ref=rl["rid"], lut=fit["lut"], strength=fit["strength"], look_words=fit["look_words"])
        except ValueError as e:
            notes.append(f"The colour from “{rl['name']}” couldn't be put on this footage ({e}).")
    if borrowed:
        op["traits"] = borrowed
        out.append(op)
    return base, out, notes


def adds(board: dict | None) -> dict:
    """What has been added on top of the cut, counted: the restraint check.
    words on screen; shots with an effect; shots that push or run off speed;
    cuts that are a transition (the look's included, as the export draws
    them); transition sounds; whether the look moves the camera; graphics."""
    b = board or {}
    items = [it for it in timeline.layout(b) if it["kind"] == "shot"]
    pol = (looks.picture(b, None) or {}).get("transitions") or {}
    at = pol.get("at") or {}
    joins = 0
    for a, z in zip(items, items[1:]):
        pick = at.get(a.get("key") or "")
        kind = pick["kind"] if pick else pol.get("between") if a.get("beat_id") != z.get("beat_id") else pol.get("within")
        joins += bool(kind and kind != "cut" and kind in transitions.KINDS)
    look = looks.get(b.get("look"))
    return {"words": len(b.get("overlays") or []),
            "effects": sum(1 for it in items if it.get("effect")),
            "moves": sum(1 for it in items if it.get("punch") or abs(float(it.get("speed") or 1.0) - 1.0) > 1e-6),
            "transitions": joins + bool(pol.get("open")) + bool(pol.get("close")),
            "sounds": len((b.get("music") or {}).get("sfx") or []),
            "camera": bool((look or {}).get("camera")) and not (b.get("style") or {}).get("still"),
            "graphics": len(b.get("graphics") or [])}


# --------------------------------------------------------------------------
# named styles
# --------------------------------------------------------------------------

def _name(name: str | None) -> str:
    n = " ".join((name or "").split())[:NAME_MAX]
    if not n:
        raise DNAError("A style needs a name.")
    return n


def styles() -> list[dict]:
    return sorted(_read()["styles"], key=lambda r: -r.get("saved_at", 0))


def get_style(sid: str | None) -> dict | None:
    if not sid:
        return None
    sid = sid[len(PREFIX):] if sid.startswith(PREFIX) else sid
    return next((r for r in _read()["styles"] if r["id"] == sid), None)


def _keep(t: dict) -> dict:
    return {k: t.get(k) for k in ("id", "group", "kind", "text", "value", "strength", "acts", "swatch", "frame")} | {
        "source": {k: t["source"].get(k) for k in ("kind", "key", "name", "line")}}


def save_style(name: str, prefs=None) -> tuple[dict, bool]:
    """The approved set under a name: what is in use and is the creator's own
    (saved, confirmed, repeated, or said yes to for good). A yes "for this
    video" and a pick made once are not long-term, so they stay out. The
    same name again replaces that style. Returns (style, replaced)."""
    name = _name(name)
    ts = [t for t in traits(None, prefs) if t["in_use"] and t["status"] == YOURS]
    if not ts:
        raise DNAError("There's nothing in your style yet. Say yes to something first.")
    with _lock:
        data = _read()
        old = next((r for r in data["styles"] if r["name"].lower() == name.lower()), None)
        now = time.time()
        rec = {"id": old["id"] if old else f"{recipes._slug(name)}-{uuid.uuid4().hex[:6]}", "name": name,
               "traits": [_keep(t) for t in ts], "made_at": old.get("made_at", now) if old else now,
               "saved_at": now, "version": VERSION}
        data["styles"] = [r for r in data["styles"] if r["id"] != rec["id"]] + [rec]
        _write(data)
    cloud.push("dna", PREFIX + rec["id"], rec, rec["saved_at"])
    return rec, old is not None


def rename_style(sid: str, name: str) -> dict:
    name = _name(name)
    with _lock:
        data = _read()
        rec = next((r for r in data["styles"] if PREFIX + r["id"] == sid or r["id"] == sid), None)
        if rec is None:
            raise KeyError(sid)
        if any(r["name"].lower() == name.lower() and r["id"] != rec["id"] for r in data["styles"]):
            raise DNAError(f"You already have a style called “{name}”.")
        rec["name"], rec["saved_at"] = name, time.time()
        _write(data)
    cloud.push("dna", PREFIX + rec["id"], rec, rec["saved_at"])
    return rec


def delete_style(sid: str) -> bool:
    with _lock:
        data = _read()
        rec = next((r for r in data["styles"] if PREFIX + r["id"] == sid or r["id"] == sid), None)
        if rec is None:
            return False
        data["styles"] = [r for r in data["styles"] if r["id"] != rec["id"]]
        _write(data)
    cloud.push("dna", PREFIX + rec["id"], {"id": rec["id"], "deleted": True}, time.time())
    return True


def _line(st: dict) -> str:
    """Which source supplies which group, in words."""
    bits = [f"{GROUP_NAMES[g].lower()} from “{'” and “'.join(st['sources'][g])}”" for g in GROUPS if st["sources"].get(g)]
    lim = st["limits"]
    if lim["words"]:
        bits.append("no words on screen" if lim["words"] == "none" else "a title and no other words")
    if lim["plain"]:
        bits.append("plain cuts, nothing added")
    return (", ".join(bits) or "your own picks and habits")[:200]


def public_style(st: dict, n: int) -> dict:
    line = _line(st)
    return {"id": st["id"], "name": st["name"], "line": line[:1].upper() + line[1:], "traits": n,
            "dress": {"look": st["look"], "music": st["music"]}, "limits": st["limits"],
            "groups": {g: [t["text"] for t in st["traits"] if t["group"] == g] for g in GROUPS}}


def choices(project: str | None = None, prefs=None) -> list[dict]:
    """What the two picks offer under "In your style": everything said yes to
    so far (when something was), then the named styles."""
    out = []
    cur = style_of(CURRENT, project, prefs)
    if cur:
        out.append({**public_style(cur, len(cur["traits"])), "name": "What you've said yes to", "kind": "current"})
    for rec in styles():
        st = style_of(PREFIX + rec["id"])
        if st:
            out.append({**public_style(st, len(rec["traits"])), "kind": "named", "saved_at": rec.get("saved_at")})
    return out


def public(project: str | None = None, prefs=None) -> dict:
    """The page: the traits by group, what was refused, the named styles."""
    ts = traits(project, prefs)
    seen = {t["id"] for t in ts}
    gone = [{"id": t["id"], "group": t["group"], "text": t["text"], "line": t["source"]["line"],
             "back": not (t["source"]["kind"] == "rule")} for t in ts if t["gone"]]
    for tid, d in _read()["decisions"].items():
        if tid not in seen and d.get("verdict") == "rejected" and d.get("was"):
            # refused and no longer in its store (a pick that was cleared): still listed, so the no is on record
            gone.append({"id": tid, "group": d["was"].get("group"), "text": d["was"].get("text"),
                         "line": d["was"].get("line"), "back": True})
    live = [t for t in ts if not t["gone"]]
    using = [t for t in ts if t["in_use"]]
    return {"groups": [{"id": g, "name": GROUP_NAMES[g], "traits": [t for t in live if t["group"] == g]} for g in GROUPS],
            "refused": gone, "status_names": STATUS_NAMES, "styles": choices(project, prefs),
            "in_use": len(using), "can_save": any(t["status"] == YOURS for t in using),
            "limits": limits([t for t in using if t["kind"] in SLOT]), "learnt": learnt(prefs),
            "project": project}


# --------------------------------------------------------------------------
# the mirror
# --------------------------------------------------------------------------

def absorb(rows: list[dict]) -> int:
    """Rows of kind "dna" from the mirror: the answers when they are newer
    than the ones here, each named style when it is newer than its copy.
    Saved without pushing back. Returns how many things changed."""
    changed = 0
    with _lock:
        data = _read()
        for row in rows:
            key, v, at = str(row.get("key") or ""), row.get("value"), float(row.get("at") or 0.0)
            if not isinstance(v, dict):
                continue
            if key == "decisions" and at > data["at"] + cloud.CLOCK_SLOP:
                data["decisions"], data["at"] = dict(v.get("decisions") or {}), at
                data["forgot_at"] = max(data["forgot_at"], float(v.get("forgot_at") or 0.0))
                changed += 1
            elif key.startswith(PREFIX):
                sid = key[len(PREFIX):]
                have = next((r for r in data["styles"] if r["id"] == sid), None)
                if v.get("deleted"):
                    if have and at > float(have.get("saved_at") or 0) + cloud.CLOCK_SLOP:
                        data["styles"] = [r for r in data["styles"] if r["id"] != sid]
                        changed += 1
                elif v.get("id") == sid and (not have or float(v.get("saved_at") or 0) > float(have.get("saved_at") or 0)):
                    data["styles"] = [r for r in data["styles"] if r["id"] != sid] + [v]
                    changed += 1
        if changed:
            _write(data, sync=False)
    return changed
