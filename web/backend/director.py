"""The Director: a talk about the footage before anything is cut.

Why this exists (the user's brief of 2026-11-30, "AI Story Director"): the
picture can say what was filmed, never what it meant. Until now Make read
the shoot and guessed -- the strongest-looking moment opened the video, the
biggest pile of clips got the most time -- and the creator's own account of
the day had nowhere to go except a chat box after the cut existed. An
editor sits down with the person first: "was this the highlight?", "what
happened here?", "how do you want it to end?". This is that sitting down.

What it does, and what it deliberately does not:

- **Scenes** are the stops of the day (`brief.spots`: the place moves on, or
  twenty minutes pass), each with the clips it holds, its best moment and
  what the on-device labels see in it. The same grouping the vlog grammar
  cuts by, so a thing said about a scene lands on the scene the cut has.
- **A few questions, not a questionnaire** (`asks`, at most ASK_MAX): the
  strongest moment ("the highlight, or just part of the day?"), a laugh
  ("what happened here?"), something filmed only once, and the last thing
  filmed ("a quiet ending, or something to say?"). Each is shown with the
  seconds of footage it is about, and says why it is being asked. Every one
  can be skipped.
- **What she says is kept as hers** (`facts`): her words, typed or spoken,
  tied to the scene, its clips and the seconds she was shown. A tap on a
  suggested answer is a fact too. What the rules *read into* free words
  ("she called it the highlight") is marked `read: "rules"`, shown to her,
  and hers to clear: a guess is never stored as something she said.
- **It changes the cut** (`effects`): a highlight opens the video and gets
  more of it; a scene she says to leave out is left out; a short line she
  gave goes on screen at that scene, as typed; a quiet ending holds its last
  shot with no words; what her story names gets a small push. With the AI
  switch on, the story planner is handed all of it as her words.
- **Her voice stays hers.** A spoken answer is kept in the project's own
  folder and goes nowhere. It reaches the video only after she says so,
  per answer (`audio.use`), and then as a sound strip she can undo.

No model asks the questions or reads the answers: they come from what was
measured (worth.py, sound.json, the labels) and a short table of words. A
model that holds a free conversation is the next step, not this one. Every
number is a prior.
"""

from __future__ import annotations

import re
import time
import uuid

from . import brief, daylog, pitch, places, story
from . import storyboard as sb
from . import worth as wr

VERSION = 1
ASK_MAX = 4            # questions in one sitting: a talk, not a form [prior]
PREVIEW_S = 6.0        # seconds of footage shown with a question [prior]
HIGHLIGHT_W = 0.3      # added to a highlight shot's score: past any craft gap between two usable shots [prior]
HIGHLIGHT_LIFT = 1.0   # a highlight scene's share of the picks, on top of its footage's [prior]
MENTION_W = 0.1        # a push per label her story names; half a habit's (habits.LABEL_W) [prior]
QUIET_END_S = 6.0      # a quiet ending holds about this long (make.end_beats caps it at 4 beats) [prior]
MODES = ("tell", "talk", "surprise")

# Suggested answers. `means` is what the tap changes; an empty one is an
# answer that changes nothing ("just part of the day") and is still hers.
CHIPS = {
    "highlight": [("highlight", "The highlight", {"highlight": True}),
                  ("part", "Just part of the day", {}),
                  ("out", "Leave it out", {"leave_out": True})],
    "laugh": [("keep", "Keep this in", {"highlight": True}),
              ("nothing", "It was nothing", {}),
              ("out", "Leave it out", {"leave_out": True})],
    "unclear": [("special", "Something special", {"highlight": True}),
                ("regular", "Just a regular one", {}),
                ("out", "Leave it out", {"leave_out": True})],
    "about": [("highlight", "The main thing I did", {"highlight": True}),
              ("part", "Just part of the day", {}),
              ("out", "Leave it out", {"leave_out": True})],
    "ending": [("quiet", "A quiet ending", {"ending": "quiet"}),
               ("say", "I'll say something", {"ending": "say"}),
               ("else", "End somewhere else", {})],
}
QUESTIONS = {
    "highlight": "Was this the highlight, or just part of the day?",
    "laugh": "What happened here? It sounds like a fun moment.",
    "unclear": "This only shows up once. What was going on?",
    "about": "You filmed a lot here. What was this part of the day?",
    "ending": "This is the last thing you filmed. A quiet ending, or is there something you want to say about the day?",
}
WHY = {
    "highlight": "the strongest moment I found",
    "laugh": "laughter in the sound",
    "unclear": "nothing else in the day looks like it",
    "about": "the most footage of the day",
    "ending": "the last clips of the day",
}
# When she doesn't know what to say (the brief, 7.3): prompts, never answers.
HINTS = {
    "highlight": ["What were you looking forward to?", "How long were you there?"],
    "laugh": ["Who's in it?", "What was so funny?"],
    "unclear": ["Did anything unexpected happen?", "Why did you film it?"],
    "about": ["What were you doing?", "How did it go?"],
    "ending": ["How was the day, looking back?", "Was it different from what you expected?"],
}

# What free words are read as. Small on purpose: only what a person would
# say outright. Anything read this way is shown to her and hers to clear.
_OUT = re.compile(r"\b(skip|leave (it|this|that) out|don'?t (include|use|show|need)|cut (it|this|that)|"
                  r"take (it|this|that) out|not important|boring|delete (it|this|that))\b", re.I)
_HIGH = re.compile(r"\b(highlight|best part|best bit|favou?rite|main (event|thing|part)|whole point|"
                   r"most important|so proud|loved (it|this|that)|the reason)\b", re.I)
_QUIET = re.compile(r"\b(quiet|no words|nothing to say|let (it|the (visuals?|picture)) speak|silent(ly)?)\b", re.I)


def new_state() -> dict:
    return {"v": VERSION, "mode": None, "story": None, "facts": [], "skipped": [], "audio": {}, "done": False}


def state_of(project) -> dict:
    """The project's talk, made whole (an older record has none)."""
    d = getattr(project, "director", None) or {}
    out = new_state()
    out.update({k: d[k] for k in out if k in d})
    return out


# --------------------------------------------------------------------------
# scenes: the stops of the day, as the talk and the cut both see them
# --------------------------------------------------------------------------

def shots_of(clips: dict[str, dict], cut=None) -> list:
    shots, _ = sb.usable(sb.shots_from_clips(list(clips.values()), cut))
    return sb.chrono(shots)


def _clock(when) -> str:
    if when is None:
        return ""
    h = when.hour % 12 or 12
    return f"{h}:{when.minute:02d} {'am' if when.hour < 12 else 'pm'}"


def scenes(clips: dict[str, dict], cut=None, found: dict | None = None, shots: list | None = None) -> list[dict]:
    """One per stop, in filming order: what it holds, its best moment, what
    is seen and heard in it. `found`: places.lookup's answers, for a name."""
    shots = shots_of(clips, cut) if shots is None else shots
    stop = brief.spots(shots)
    groups: dict[int, list] = {}
    for s in shots:
        groups.setdefault(stop[s.id], []).append(s)
    out: list[dict] = []
    for n, k in enumerate(sorted(groups)):
        g = groups[k]
        best = max(g, key=wr.of)
        labels: dict[str, float] = {}
        for s in g:
            for l, v in s.labels.items():
                labels[l] = max(labels.get(l, 0.0), float(v))
        place = None
        for s in g:
            if s.gps and found:
                place = places.short_name(found.get(places.key(s.gps)))
                if place:
                    break
        phrase = next((p for s in sorted(g, key=lambda x: -wr.of(x)) for p in daylog.phrases(s.labels)), "")
        when = g[0].when
        title = (phrase[:1].upper() + phrase[1:]) if phrase else (place or (sb.part_of_day(when) if when else f"Part {n + 1}"))
        why = list(dict.fromkeys(w for s in g for w in (s.worth_why or [])))
        laugh = next((s for s in sorted(g, key=lambda x: -wr.of(x)) if "laughter" in (s.worth_why or [])), None)
        clip_ids = list(dict.fromkeys(s.clip_id for s in g))
        out.append({
            "id": f"sc{clip_ids[0][:10]}", "n": n, "title": title, "place": place, "time": _clock(when),
            "named": bool(phrase or place),      # the title says what or where, not only when
            "clips": clip_ids, "shots": [s.id for s in g],
            "labels": [l for l, _ in sorted(labels.items(), key=lambda kv: -kv[1])[:6]],
            "seconds": round(sum(s.duration for s in g), 1),
            "worth": round(float(wr.of(best)), 4), "why": why,
            "best": _moment(best), "laugh": _moment(laugh) if laugh else None,
            "faces": any(s.face_area >= wr.FACE_AREA for s in g),
        })
    return out


def _moment(s) -> dict:
    """The seconds of a shot a question shows."""
    return {"shot": s.id, "clip": s.clip_id, "t0": round(float(s.start), 2),
            "t1": round(float(min(s.end, s.start + PREVIEW_S)), 2),
            "thumb": s.thumb, "video": f"/api/video/{s.clip_id}"}


def opening(clips: dict[str, dict], scs: list[dict]) -> str:
    """The first thing said: what the footage looks like, then the question.
    "Looks like": the labels are a guess, and it is said as one."""
    n = len(clips)
    f = pitch.facts(list(clips.values()))
    span = pitch._span(f)
    span = span[:1].lower() + span[1:]
    seen = list(dict.fromkeys(s["title"] if s["place"] == s["title"] else s["title"].lower() for s in scs if s["named"]))[:4]
    saw = ""
    if seen:
        saw = " I can see " + (", ".join(seen[:-1]) + " and " + seen[-1] if len(seen) > 1 else seen[0]) + "."
    return (f"I looked through your {n} clip{'s' * (n != 1)}. It looks like {span}.{saw} "
            "What kind of story do you want this to tell?")


# --------------------------------------------------------------------------
# the questions
# --------------------------------------------------------------------------

def asks(scs: list[dict]) -> list[dict]:
    """At most ASK_MAX questions, each about one scene and the seconds of it
    that are shown, in the day's order with the ending last. One scene is
    asked about once."""
    if not scs:
        return []
    picked: list[tuple[str, dict, dict]] = []
    used: set[str] = set()

    def add(kind: str, sc: dict | None, moment: dict | None = None) -> None:
        if sc is None or sc["id"] in used:
            return
        used.add(sc["id"])
        picked.append((kind, sc, moment or sc["best"]))

    last = scs[-1] if len(scs) > 1 else None
    body = scs[:-1] if last else scs
    if last:
        used.add(last["id"])                 # the ending has its own question
    add("highlight", max(body, key=lambda s: (s["worth"], s["seconds"])))
    laugh = next((s for s in sorted(body, key=lambda s: -s["worth"]) if s["laugh"] and s["id"] not in used), None)
    add("laugh", laugh, laugh["laugh"] if laugh else None)
    add("unclear", next((s for s in body if "something the day shows only once" in s["why"] and s["id"] not in used), None))
    rest = [s for s in body if s["id"] not in used]
    if rest:
        add("about", max(rest, key=lambda s: s["seconds"]))
    picked = sorted(picked, key=lambda p: p[1]["n"])[:ASK_MAX - (1 if last else 0)]
    if last:
        picked.append(("ending", last, last["best"]))
    return [{"id": f"{kind}:{sc['id']}", "kind": kind, "scene": sc["id"], "title": sc["title"], "time": sc["time"],
             "place": sc["place"], "question": QUESTIONS[kind], "why": WHY[kind], "hints": HINTS[kind],
             "chips": [{"id": c, "label": label} for c, label, _ in CHIPS[kind]], **moment}
            for kind, sc, moment in picked]


def chip_means(kind: str, chip: str | None) -> dict | None:
    return next((dict(m) for c, _, m in CHIPS.get(kind, []) if c == chip), None)


def read_means(text: str, kind: str | None = None) -> dict:
    """What free words plainly say, or {}. Leaving out wins over praise ("the
    best part was leaving, skip this")."""
    if _OUT.search(text):
        return {"leave_out": True}
    if kind == "ending" and _QUIET.search(text):
        return {"ending": "quiet"}
    if _HIGH.search(text):
        return {"highlight": True}
    return {}


# --------------------------------------------------------------------------
# what she said
# --------------------------------------------------------------------------

def answer(state: dict, ask: dict, text: str = "", chip: str | None = None, audio: str | None = None) -> dict:
    """Her answer to one question, replacing an earlier answer to it. The
    words are kept as given. A tap sets what it means; with no tap the
    words are read (read_means) and marked as read, not said."""
    text = " ".join((text or "").split())[:600]
    means = chip_means(ask["kind"], chip)
    read = "chip"
    if means is None:
        means, read = read_means(text, ask["kind"]), "rules"
    if not text and chip is None:
        raise ValueError("say something, tap an answer, or skip it")
    drop(state, [f["id"] for f in state["facts"] if f.get("ask") == ask["id"]], keep_audio=audio)
    rec = state["audio"].pop(audio, None) if audio else None
    fact = {"id": uuid.uuid4().hex[:8], "ask": ask["id"], "kind": ask["kind"], "scene": ask["scene"],
            "clips": [ask["clip"]] if ask["kind"] == "laugh" else None, "shot": ask["shot"],
            "src": [ask["clip"], ask["t0"], ask["t1"]], "text": text, "chip": chip,
            "said": "spoken" if rec else ("typed" if text else "chip"),
            "means": means, "read": read if means else None, "by": "you", "at": time.time(),
            "audio": {**rec, "use": False} if rec else None}
    state["facts"].append(fact)
    state["skipped"] = [a for a in state["skipped"] if a != ask["id"]]
    return fact


def tell(state: dict, text: str, audio: str | None = None) -> dict | None:
    """The story in her own words, about the whole video."""
    text = " ".join((text or "").split())[:2000]
    old = (state.get("story") or {}).get("audio")
    rec = state["audio"].pop(audio, None) if audio else None
    if old and (not rec or old.get("path") != rec.get("path")):
        _unlink(old.get("path"), old.get("raw"))
    state["story"] = {"text": text, "said": "spoken" if rec else "typed", "at": time.time(),
                      "audio": {**rec, "use": False} if rec else None} if text else None
    return state["story"]


def drop(state: dict, ids: list[str], keep_audio: str | None = None) -> None:
    """Forget facts, and the recordings that came with them."""
    for f in [f for f in state["facts"] if f["id"] in ids]:
        a = f.get("audio")
        if a and a.get("id") != keep_audio:
            _unlink(a.get("path"), a.get("raw"))
    state["facts"] = [f for f in state["facts"] if f["id"] not in ids]


def forget(state: dict) -> dict:
    """Everything said, gone: the facts, the story, every recording."""
    drop(state, [f["id"] for f in state["facts"]])
    for a in list(state["audio"].values()) + [(state.get("story") or {}).get("audio") or {}]:
        _unlink(a.get("path"), a.get("raw"))
    return new_state()


def _unlink(*paths) -> None:
    import os
    for p in paths:
        if p:
            try:
                os.unlink(p)
            except OSError:
                pass


def clips_of(fact: dict, scs: list[dict]) -> list[str]:
    """The clips a fact is about: the one shown for a single moment (a
    laugh), else its scene's -- found again by the clip she was shown if the
    scenes have shifted since (clips added or taken out)."""
    if fact.get("clips"):
        return list(fact["clips"])
    sc = next((s for s in scs if s["id"] == fact["scene"]), None) or \
        next((s for s in scs if fact["src"][0] in s["clips"]), None)
    return list(sc["clips"]) if sc else [fact["src"][0]]


# --------------------------------------------------------------------------
# what it changes
# --------------------------------------------------------------------------

def effects(state: dict, scs: list[dict], shots: list, ai: bool = False) -> dict:
    """What the talk changes in the cut, and each change in plain words.
    -> {boost {shot id: w}, skip (clip ids), bias {label: w}, lines {clip id:
    her line}, quiet_end, context (her words, for the story planner), said
    [what Make will do], voices [fact ids she approved]}."""
    by_id = {s["id"]: s for s in scs}
    boost: dict[str, float] = {}
    skip: set[str] = set()
    lines: dict[str, str] = {}
    said: list[str] = []
    voices: list[str] = []
    quiet = False
    ctx: list[str] = []
    all_clips = {c for s in scs for c in s["clips"]}

    twice = {t for t in (s["title"] for s in scs) if sum(x["title"] == t for x in scs) > 1}
    stars: list[str] = []

    def name(f: dict) -> str:
        sc = by_id.get(f["scene"]) or next((s for s in scs if f["src"][0] in s["clips"]), None)
        if not sc:
            return "that part"
        t = sc["title"] if sc["place"] == sc["title"] else sc["title"].lower()
        # two scenes with one name (two "evening"s): the hour tells them apart
        return f"{t} at {sc['time']}" if sc["title"] in twice and sc["time"] else t

    def when(f: dict) -> str:
        sc = by_id.get(f["scene"])
        return f"around {sc['time']}" if sc and sc["time"] else "one part"

    for f in state.get("facts", []):
        cs = [c for c in clips_of(f, scs) if c in all_clips]
        if not cs:
            continue                                  # its footage is gone from the video
        m = f.get("means") or {}
        text = (f.get("text") or "").strip()
        if m.get("leave_out"):
            skip |= set(cs)
            said.append(f"Left out {name(f)}, as you said.")
            ctx.append(f"- The part {when(f)} ({name(f)}): they want it LEFT OUT." + (f' They said: "{text}"' if text else ""))
            continue
        if m.get("highlight"):
            for s in shots:
                if s.clip_id in cs:
                    boost[s.id] = HIGHLIGHT_W
            stars.append(name(f))
        if m.get("ending") == "quiet":
            quiet = True
            said.append("A quiet ending: the last shot holds, with no words over it.")
        used = bool((f.get("audio") or {}).get("use"))
        if used:
            voices.append(f["id"])
            said.append(f"Your own voice plays over {name(f)}.")
        elif text:
            line = story.line_of(text)
            if line:
                for c in cs:
                    lines.setdefault(c, line)
                said.append(f"“{line}” goes on screen at {name(f)}.")
            elif not ai:
                said.append(f"What you said about {name(f)} is kept with it, not put on screen: it's longer than a caption.")
        tag = " [they called it the highlight]" if m.get("highlight") else " [they want a quiet ending]" if m.get("ending") == "quiet" else ""
        if text or tag:
            ctx.append(f"- The part {when(f)} ({name(f)}):" + (f' "{text}"' if text else "") + tag)
    stars = list(dict.fromkeys(stars))
    if len(stars) == 1:
        said.insert(0, f"{stars[0][:1].upper() + stars[0][1:]} is the highlight: it opens the video and gets more of it.")
    elif stars:
        both = ", ".join(stars[:-1]) + " and " + stars[-1]
        said.insert(0, f"{both[:1].upper() + both[1:]} matter most: the strongest moment among them opens the video, and each gets more of it.")
    if skip >= all_clips and all_clips:
        skip, said = set(), [s for s in said if not s.startswith("Left out")] + ["Nothing was left out: that would have been every clip."]
    boost = {k: v for k, v in boost.items() if next((s.clip_id for s in shots if s.id == k), None) not in skip}

    bias: dict[str, float] = {}
    told = ((state.get("story") or {}).get("text") or "").strip()
    if told:
        d = sb.read_direction(told, shots)
        vocab = {l for s in shots for l in s.labels}
        for l in d.labels & vocab:
            bias[l] = MENTION_W
        if d.used:
            said.append("More of what you talked about: " + ", ".join(dict.fromkeys(d.used)) + ".")
        ctx.insert(0, f'- About the whole video: "{told}"')
    context = ""
    if ctx:
        context = ("WHAT THE CREATOR TOLD YOU ABOUT THIS FOOTAGE (their own words, confirmed by them; build the story "
                   "on it, never contradict it, never add to it):\n" + "\n".join(ctx))
    if ai and context and any((f.get("text") or "").strip() for f in state.get("facts", [])) or (ai and told):
        said.append("The story planner reads everything you said, in your words.")
    return {"boost": boost, "skip": skip, "bias": bias, "lines": lines, "quiet_end": quiet,
            "context": context, "said": said, "voices": voices}


def public(state: dict, clips: dict[str, dict], cut=None, found: dict | None = None, ai: bool = False) -> dict:
    """Everything the Director's screen shows."""
    shots = shots_of(clips, cut)
    scs = scenes(clips, cut, found, shots)
    eff = effects(state, scs, shots, ai)
    qs = asks(scs)
    by_ask = {f["ask"]: f for f in state["facts"] if f.get("ask")}
    for q in qs:
        f = by_ask.get(q["id"])
        q["state"] = "answered" if f else "skipped" if q["id"] in state["skipped"] else "open"
        q["fact"] = f["id"] if f else None
    titles = {s["id"]: s["title"] for s in scs}
    times = {s["id"]: s["time"] for s in scs}
    st = state.get("story")
    return {
        "opening": opening(clips, scs) if clips else "",
        "scenes": [{k: s[k] for k in ("id", "n", "title", "place", "time", "seconds", "labels")} | {"thumb": s["best"]["thumb"], "clips": len(s["clips"])}
                   for s in scs],
        "asks": qs, "mode": state["mode"], "done": state["done"],
        "story": {"text": st["text"], "said": st["said"], "voice": _voice(st.get("audio"))} if st else None,
        "facts": [{"id": f["id"], "ask": f.get("ask"), "scene": f["scene"], "title": titles.get(f["scene"], "A part of the day"), "time": times.get(f["scene"], ""),
                   "text": f["text"], "chip": f.get("chip"), "said": f["said"], "means": f.get("means") or {},
                   "read": f.get("read"), "voice": _voice(f.get("audio"))} for f in state["facts"]],
        "will": eff["said"],
    }


def _voice(a: dict | None) -> dict | None:
    return {"seconds": a.get("seconds"), "use": bool(a.get("use")), "audio": a.get("id")} if a else None
