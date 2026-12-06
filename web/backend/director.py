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

Without AI, no model asks or reads anything: the questions come from what
was measured (worth.py, sound.json, the labels) and the answers are read by
a short table of words.

**With AI, priced first** (the user, 2026-11-30: "Yes, priced first"). The
moments asked about are still chosen by measurement, and her answers are
still hers; the model does the two things a word table can't:

- it **reads an answer** for what it means for the cut ("we were there
  nine hours, I couldn't feel my legs but I was so proud" says highlight
  without the word), and may pick, from her own words and only from them,
  the few that would sit on screen;
- it may **ask one more thing** about what she just said, once per moment
  (FOLLOW_MAX), so the talk follows her and not a list;
- told the whole story at once, it finds which scene each part of it is
  about.

Her tap always outranks its reading; its reading is marked `read: "ai"`,
shown as "AI took that as …", and hers to take back; a line it picks that
isn't word for word hers is thrown away (`check_reading`). Only text goes:
her words and each scene's time, place and labels. No frame, no recording.
The talk shows what it costs before it starts (`price`: about a cent an
answer on the course model) and she agrees to a most; each call is counted
against it and when it's used up the rules read the rest, and say so. A
failed call costs what it cost and the rules' reading stands. Every number
is a prior.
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
FOLLOW_MAX = 1         # the model's follow-ups per moment: a talk follows up once, an interview keeps going [prior]
FOLLOW_CHARS = 160     # a follow-up is one short question
AI_IN, AI_OUT = 900, 900      # tokens a reading takes, with the model's own thinking [prior; the real cost is read from each reply]
AI_MAX_TOKENS = 2500          # the most one reading may write back, so one call can't run away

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

# Words about the whole video, not one moment (sarah, 2026-12-06, typed under
# a question about one night scene: "can you not just follow chronological
# order"; the talk read nothing in it and moved on). Said anywhere in the
# talk, they are heard as said. "In order" is the order it was filmed; "in
# order to" isn't about order at all; "why is it out of order" is a
# complaint, so it asks for the order too. Only saying outright that it
# doesn't need to be in order gives the order back to the cut (checked
# first: it names the same words).
_ANY_ORDER = re.compile(
    r"\b(any order|(doesn'?t|does not|don'?t|do not) (need|have) to be (in (time |filming )?order|chrono\w*)|"
    r"no need (for it )?to be (in order|chrono\w*)|"
    r"(?<!don't )(?<!dont )(?<!do not )(mix|shuffle) (it|them|things|the clips) (up|around))\b", re.I)
_IN_ORDER = re.compile(
    r"\b(chrono\w*|out of order|time ?line order|(filming|filmed|recording|recorded|time|date|real[- ]time) order|in order(?! to\b)|"
    r"(the )?order (i|we|it|they|things|everything|stuff) (filmed|shot|took|recorded|happened)|"
    r"(don'?t|do not|never) (shuffle|jumble|reorder|rearrange|mix)\w*)", re.I)
# what each whole-video word does, said back to her the moment she says it
WANT_SAYS = {("order", "time"): "Got it: your clips stay in the order you filmed them, start to finish.",
             ("order", "free"): "Got it: I'll order it the way that tells the day best again, the strongest moment first."}


def new_state() -> dict:
    # ai: None = this talk is read by the rules; else {"ok": the most she agreed to, "spent", "calls"}
    # wants: what she said about the whole video, by what it is about ({"order": {value, text, fact, at, cut}})
    return {"v": VERSION, "mode": None, "story": None, "facts": [], "skipped": [], "audio": {}, "done": False, "ai": None,
            "wants": {}}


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


# Any scene can be talked about, not only the few the talk would ask after
# (the studio, 2026-11-30: "avoid forcing the user through a predetermined
# list of questions"). A scene she picks herself gets a plain question; its
# answers are read and used exactly as the others are.
ANY = "any:"
ANY_QUESTION = "What was this part of the day?"
ANY_WHY = "you picked it"


def ask_for(scs: list[dict], scene_id: str) -> dict | None:
    """The question about one scene: the one the talk would ask about it,
    else the plain one."""
    q = next((a for a in asks(scs) if a["scene"] == scene_id), None)
    if q is not None:
        return q
    sc = next((s for s in scs if s["id"] == scene_id), None)
    if sc is None:
        return None
    return {"id": ANY + sc["id"], "kind": "about", "scene": sc["id"], "title": sc["title"], "time": sc["time"],
            "place": sc["place"], "question": ANY_QUESTION, "why": ANY_WHY, "hints": HINTS["about"],
            "chips": [{"id": c, "label": label} for c, label, _ in CHIPS["about"]], **sc["best"]}


def ask_by_id(scs: list[dict], ask_id: str) -> dict | None:
    if ask_id.startswith(ANY):
        q = ask_for(scs, ask_id[len(ANY):])
        return q if q is not None and q["id"] == ask_id else None
    return next((a for a in asks(scs) if a["id"] == ask_id), None)


def mark(state: dict, ask: dict, means: dict | None = None, line: str | None = None) -> dict:
    """Her own hand on a scene of the proposal, with no question answered:
    what it is for (`means`: the highlight, left out, a quiet ending, or {}
    = just part of the day) and the line that goes on screen there. Kept as
    the answer to that scene's question, marked as hers (`read: you`), so a
    later reading by the rules or AI leaves it be."""
    f = next((x for x in state["facts"] if x.get("ask") == ask["id"]), None)
    if f is None:
        f = {"id": uuid.uuid4().hex[:8], "ask": ask["id"], "kind": ask["kind"], "scene": ask["scene"],
             "clips": [ask["clip"]] if ask["kind"] == "laugh" else None, "shot": ask["shot"],
             "src": [ask["clip"], ask["t0"], ask["t1"]], "text": "", "chip": None, "said": "typed",
             "means": {}, "read": None, "by": "you", "at": time.time(), "line": "", "follow": None, "more": [], "audio": None}
        state["facts"].append(f)
        state["skipped"] = [a for a in state["skipped"] if a != ask["id"]]
    if means is not None:
        f["means"] = {k: v for k, v in means.items() if k in ("highlight", "leave_out", "ending") and v}
        f["read"] = "you"
    if line is not None:
        f["text"] = " ".join(line.split())[:600]
        f["said"] = "typed"
    if not f["text"] and not f["means"] and not f.get("audio") and not f.get("more"):
        drop(state, [f["id"]])           # nothing said and nothing meant: no answer at all
    return f


PURPOSE = {"highlight": "The highlight: it opens the video and gets more of it", "leave_out": "Left out of this video",
           "quiet": "The ending: the last shot holds, with no words over it", "say": "The ending: you’ll say something here"}


def moments(state: dict, scs: list[dict]) -> list[dict]:
    """Every scene as something to look at and talk about, in the day's
    order, with what it is for in the video: confirmed by her (`by: you`) or
    only suggested from what was measured (`by: vibecut`), never mixed up.
    `share`: about how much of the video it gets (the picker's square-root
    quota, a highlight doubled, a left-out scene none)."""
    asked = {a["scene"] for a in asks(scs)}
    by_ask = {f["ask"]: f for f in state["facts"] if f.get("ask")}
    out, weight = [], []
    for i, sc in enumerate(scs):
        q = ask_for(scs, sc["id"])
        f = by_ask.get(q["id"])
        m = (f or {}).get("means") or {}
        said = said_of(f) if f else ""
        emphasis = "leave_out" if m.get("leave_out") else "highlight" if m.get("highlight") else m.get("ending") or None
        if emphasis:
            # read from free words by the rules or AI: shown as a reading until she confirms or corrects it
            purpose, by = PURPOSE[emphasis], "you" if (f.get("read") in ("chip", "you")) else "read"
        else:
            why = sc["why"]
            purpose = ("Where the day starts" if i == 0 and len(scs) > 1 else "Where it ends" if i == len(scs) - 1 and len(scs) > 1
                       else "A fun moment: I heard laughing" if sc["laugh"] else "Something the day shows only once" if "something the day shows only once" in why
                       else "A new place" if any("new place" in w for w in why) else "Part of the day")
            by = "you" if f and f.get("chip") else "vibecut"
        line = "" if m.get("leave_out") or not said or (f or {}).get("kind") == "story" else (story.line_of(said) or story.line_of(f.get("line") or ""))
        w = 0.0 if m.get("leave_out") else (sc["seconds"] ** 0.5) * (1.0 + (HIGHLIGHT_LIFT if m.get("highlight") else 0.0))
        weight.append(w)
        out.append({**q, "n": sc["n"], "seconds": sc["seconds"], "labels": sc["labels"], "clips": len(sc["clips"]),
                    "recommended": sc["id"] in asked,
                    "state": "answered" if f else "skipped" if q["id"] in state["skipped"] else "open",
                    "fact": f["id"] if f else None,
                    "follow": (f.get("follow") or {}).get("q") if f and (f.get("follow") or {}).get("open") else None,
                    "emphasis": emphasis, "purpose": purpose, "by": by, "said": said, "line": line or "",
                    "voice": bool(f and (f.get("audio") or {}).get("use"))})
    total = sum(weight) or 1.0
    for o, w in zip(out, weight):
        o["share"] = round(w / total, 4)
    return out


def chip_means(kind: str, chip: str | None) -> dict | None:
    return next((dict(m) for c, _, m in CHIPS.get(kind, []) if c == chip), None)


def read_wants(text: str) -> dict:
    """What free words say about the whole video, or {}: {"order": "time"}
    for "keep it in the order I filmed it", {"order": "free"} for "it doesn't
    have to be in order"."""
    text = text or ""
    if _ANY_ORDER.search(text):
        return {"order": "free"}
    if _IN_ORDER.search(text):
        return {"order": "time"}
    return {}


def want(state: dict, wants: dict, text: str, fact: str | None) -> list[str]:
    """Keep what she said about the whole video, with her words and the
    answer they came in (`fact`: its id, "story", or None). A fact that was
    only this instruction is marked, so it isn't also read as something
    about its scene (a caption, a story line). -> what to say back."""
    out = []
    for what, value in wants.items():
        state.setdefault("wants", {})[what] = {"value": value, "text": " ".join((text or "").split())[:300],
                                               "fact": fact, "at": time.time(), "cut": ""}
        out.append(WANT_SAYS.get((what, value), "Got it."))
    return out


def unwant(state: dict, what: str) -> bool:
    """'Not what I meant': the instruction goes, and the answer it came in is
    an ordinary answer again."""
    w = (state.get("wants") or {}).pop(what, None)
    if not w:
        return False
    for f in state.get("facts", []):
        if f["id"] == w.get("fact"):
            f.pop("want", None)
    return True


def order_of(state: dict) -> str | None:
    """"time" when she asked for the order it was filmed, else None."""
    w = (state.get("wants") or {}).get("order") or {}
    return "time" if w.get("value") == "time" else None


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
    if chip is not None and means is None:
        raise ValueError("that isn't one of the answers to this question")   # never read a tap as no tap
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
            # with AI: the words of hers it picked for the screen, its one follow-up, and what she said to it
            "line": "", "follow": None, "more": [],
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
    her line}, quiet_end, order ("time": the order it was filmed), context
    (her words, for the story planner), said [what Make will do], voices
    [fact ids she approved], does {fact id: what this answer does, said
    back under it}}."""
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
    does: dict[str, str] = {}
    order = order_of(state)

    def name(f: dict) -> str:
        sc = by_id.get(f["scene"]) or next((s for s in scs if f["src"][0] in s["clips"]), None)
        if not sc:
            return "that part"
        t = sc["title"] if sc["place"] == sc["title"] else sc["title"].lower()
        # two scenes with one name (two "evening"s): the hour tells them apart
        return f"{t} at {sc['time']}" if sc["title"] in twice and sc["time"] else t

    def label(f: dict) -> str:
        # said back under one answer: the scene as the strip shows it, "Night (9:29 pm)"
        sc = by_id.get(f["scene"]) or next((s for s in scs if f["src"][0] in s["clips"]), None)
        return "that part" if not sc else f"{sc['title']} ({sc['time']})" if sc["time"] else sc["title"]

    def when(f: dict) -> str:
        sc = by_id.get(f["scene"])
        return f"around {sc['time']}" if sc and sc["time"] else "one part"

    for f in state.get("facts", []):
        cs = [c for c in clips_of(f, scs) if c in all_clips]
        if not cs:
            continue                                  # its footage is gone from the video
        m = f.get("means") or {}
        text = said_of(f)
        if m.get("leave_out"):
            skip |= set(cs)
            said.append(f"Left out {name(f)}, as you said.")
            does[f["id"]] = f"Left out {label(f)}."
            ctx.append(f"- The part {when(f)} ({name(f)}): they want it LEFT OUT." + (f' They said: "{text}"' if text else ""))
            continue
        if m.get("highlight"):
            for s in shots:
                if s.clip_id in cs:
                    boost[s.id] = HIGHLIGHT_W
            stars.append(name(f))
            does[f["id"]] = (f"{label(f)} is the highlight: it gets more of the video"
                             + (", in its place in the day." if order else " and opens it."))
        if m.get("ending") == "quiet":
            quiet = True
            said.append("A quiet ending: the last shot holds, with no words over it.")
            does[f["id"]] = "A quiet ending: the last shot holds, with no words over it."
        used = bool((f.get("audio") or {}).get("use"))
        if used:
            voices.append(f["id"])
            said.append(f"Your own voice plays over {name(f)}.")
            does[f["id"]] = f"Your own voice plays over {label(f)}."
        elif f.get("want"):
            pass                                      # it was about the whole video (wants), said back there
        elif text and f.get("kind") != "story":
            # her answer if it is short enough to be a caption, else the words of hers picked from it
            line = story.line_of(text) or story.line_of(f.get("line") or "")
            if line:
                for c in cs:
                    lines.setdefault(c, line)
                said.append(f"“{line}” goes on screen at {name(f)}.")
                does.setdefault(f["id"], f"“{line}” goes on screen over {label(f)}.")
            elif not ai:
                said.append(f"What you said about {name(f)} is kept with it, not put on screen: it's longer than a caption.")
            if not line and not m:
                # nothing in it the rules can act on: said so, never a silent next question
                does[f["id"]] = (f"I kept that with {label(f)}, but it doesn't change the cut: it's too long to go on screen, "
                                 "and I only act on words like “the highlight”, “leave it out” or “in the order I filmed it”."
                                 + (" AI reads it if it plans the edit." if ai else ""))
        tag = " [they called it the highlight]" if m.get("highlight") else " [they want a quiet ending]" if m.get("ending") == "quiet" else ""
        if text or tag:
            ctx.append(f"- The part {when(f)} ({name(f)}):" + (f' "{text}"' if text else "") + tag)
    stars = list(dict.fromkeys(stars))
    if len(stars) == 1:
        said.insert(0, f"{stars[0][:1].upper() + stars[0][1:]} is the highlight: "
                       + ("it gets more of the video, in its place in the day." if order else "it opens the video and gets more of it."))
    elif stars:
        both = ", ".join(stars[:-1]) + " and " + stars[-1]
        said.insert(0, f"{both[:1].upper() + both[1:]} matter most: "
                       + ("each gets more of the video, in its place in the day." if order
                          else "the strongest moment among them opens the video, and each gets more of it."))
    if order:
        # first: it shapes the whole video, and what she asked for last is what she'll look for
        said.insert(0, "In the order you filmed it: nothing moved to open or end the video, no preview of later moments.")
        ctx.insert(0, "- About the whole video: keep every moment in the order it was filmed. Nothing moves to open or "
                      "end the video, and there is no preview of later moments.")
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
        said.append("If AI plans the edit, it reads everything you said, in your words.")
    return {"boost": boost, "skip": skip, "bias": bias, "lines": lines, "quiet_end": quiet, "order": order,
            "context": context, "said": said, "voices": voices, "does": does}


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
        q["follow"] = (f.get("follow") or {}).get("q") if f and (f.get("follow") or {}).get("open") else None
    titles = {s["id"]: s["title"] for s in scs}
    times = {s["id"]: s["time"] for s in scs}
    st = state.get("story")
    return {
        "opening": opening(clips, scs) if clips else "",
        "scenes": [{k: s[k] for k in ("id", "n", "title", "place", "time", "seconds", "labels")} | {"thumb": s["best"]["thumb"], "clips": len(s["clips"])}
                   for s in scs],
        "asks": qs, "moments": moments(state, scs), "mode": state["mode"], "done": state["done"],
        "story": {"text": st["text"], "said": st["said"], "voice": _voice(st.get("audio"))} if st else None,
        "facts": [{"id": f["id"], "ask": f.get("ask"), "scene": f["scene"], "title": titles.get(f["scene"], "A part of the day"), "time": times.get(f["scene"], ""),
                   "text": f["text"], "chip": f.get("chip"), "said": f["said"], "means": f.get("means") or {},
                   "read": f.get("read"), "voice": _voice(f.get("audio")), "kind": f.get("kind"),
                   "line": f.get("line") or "", "more": [{"q": x["q"], "text": x["text"]} for x in f.get("more") or []],
                   "does": eff["does"].get(f["id"]), "want": f.get("want")}
                  for f in state["facts"]],
        # what she said about the whole video, each with what it does, said back where she said it
        "wants": [{"what": k, "value": w["value"], "text": w.get("text") or "", "fact": w.get("fact"),
                   "says": " ".join(x for x in (WANT_SAYS.get((k, w["value"]), "Got it."), w.get("cut") or "") if x)}
                  for k, w in (state.get("wants") or {}).items()],
        "will": eff["said"],
        "talk_ai": talk_ai(state, len(qs)) if ai else None,
    }


def _voice(a: dict | None) -> dict | None:
    return {"seconds": a.get("seconds"), "use": bool(a.get("use")), "audio": a.get("id")} if a else None


# --------------------------------------------------------------------------
# with AI: reading what she said, and asking one more thing
# --------------------------------------------------------------------------

AI_SYSTEM = """You are a video editor sitting with a creator, going through footage of their day before you cut it into a vlog. You showed them a few seconds of one scene and asked a question. Read their answer for what it means for the cut.

Rules:
- Go only on what they said. Never invent a fact, a feeling or an event. If they didn't say it, it isn't so.
- highlight: true only if they make clear this scene matters most to them, or is what the day was about. Liking it a little is not that.
- leave_out: true only if they clearly don't want it in the video.
- ending: "quiet" if they want the video to end without words, "say" if they want to say something over the ending, else "none". Only when the question was about the ending.
- line: at most 6 words COPIED EXACTLY, in order, from their answer, that would sit on screen over this scene like a caption a vlogger types ("nine hours later"). No rewording, no added word. If nothing in their answer works as it stands, give "".
- follow_up: at most ONE short question (under 20 words), in plain friendly words, about something they just said that would change the cut or be worth hearing them say more about. Never ask what they already answered, never ask about a feeling they didn't mention, never ask more than one thing. If their answer is complete, or you are told not to ask, give "". Most answers need no follow-up."""

AI_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["highlight", "leave_out", "ending", "line", "follow_up"],
    "properties": {"highlight": {"type": "boolean"}, "leave_out": {"type": "boolean"},
                   "ending": {"type": "string", "enum": ["none", "quiet", "say"]},
                   "line": {"type": "string"}, "follow_up": {"type": "string"}},
}

STORY_SYSTEM = """You are a video editor. A creator has told you, in their own words, the story of the footage they filmed. Below are the scenes of the day as the footage shows them. For each part of their story that is clearly about one scene, say which scene and what it means for the cut.

Rules:
- Go only on what they said. A scene they didn't talk about is not in your answer.
- Match a scene only when the time, place or what is in it fits what they said. If you can't tell which scene they mean, leave it out of your answer.
- highlight: true only for what they make clear mattered most. leave_out: true only if they clearly don't want it shown.
- quote: the words of theirs about that scene, COPIED EXACTLY from their story (a clause or a sentence), or ""."""

STORY_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["scenes"],
    "properties": {"scenes": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["scene", "highlight", "leave_out", "quote"],
        "properties": {"scene": {"type": "integer"}, "highlight": {"type": "boolean"},
                       "leave_out": {"type": "boolean"}, "quote": {"type": "string"}}}}},
}


def said_of(f: dict) -> str:
    """Everything she said about a moment: her answer, then what she said to a follow-up."""
    return " ".join(x for x in [(f.get("text") or "").strip()] + [(m.get("text") or "").strip() for m in f.get("more") or []] if x)


def price(n_asks: int) -> dict:
    """What a talk with AI costs, before it starts: about `per` dollars an
    answer, `most` for the whole of it (every moment answered and followed
    up, and the story). The real cost is read from each reply."""
    from . import oai
    p_in, _, p_out = oai.PRICES.get(oai.model(), oai.DEAREST)
    per = (AI_IN * p_in + AI_OUT * p_out) / 1e6
    calls = n_asks * (1 + FOLLOW_MAX) + 1
    return {"per": round(per, 4), "most": round(per * calls, 3), "calls": calls, "model": oai.model()}


def talk_ai(state: dict, n_asks: int) -> dict:
    """The price, and where an agreed talk stands against it."""
    a = state.get("ai")
    return {**price(n_asks), "agreed": a is not None, "ok": (a or {}).get("ok"), "spent": round((a or {}).get("spent", 0.0), 4),
            "left": can_spend(state, n_asks)}


def agree(state: dict, ok: float | None) -> None:
    """She saw the price and said yes to at most `ok` dollars for this talk
    (None: this talk is read by the rules). A new yes is a new allowance."""
    state["ai"] = None if ok is None else {"ok": round(max(0.0, float(ok)), 4), "spent": 0.0, "calls": 0, "at": time.time()}


def can_spend(state: dict, n_asks: int = 0) -> bool:
    """One more reading fits in what she agreed to."""
    from . import oai
    a = state.get("ai")
    return bool(a) and oai.enabled() and a["spent"] + price(n_asks)["per"] <= a["ok"] + 1e-9


def spent(state: dict, usage: dict | None) -> float:
    c = float((usage or {}).get("cost") or 0.0)
    if state.get("ai") is not None:
        state["ai"]["spent"] = round(state["ai"]["spent"] + c, 4)
        state["ai"]["calls"] += 1
    return c


def _day(scs: list[dict]) -> str:
    return "\n".join(f"{s['n'] + 1}. {s['time'] or 'time unknown'} · {s['title']}"
                      + (f" · at {s['place']}" if s["place"] and s["place"] != s["title"] else "")
                      + (f" · the picture shows: {', '.join(s['labels'])}" if s["labels"] else "")
                      + f" · {s['seconds']:.0f} s filmed" for s in scs)


def _within(quote: str, text: str) -> str:
    """`quote` as it stands in `text`, or "": word for word hers, case and spacing aside."""
    q = " ".join((quote or "").split()).strip(" .,!?;:\"'“”‘’")
    if not q:
        return ""
    t = " ".join(text.split())
    i = t.casefold().find(q.casefold())
    return t[i:i + len(q)] if i >= 0 else ""


def check_reading(got: dict, text: str, kind: str, chip_means: dict | None, may_follow: bool) -> dict:
    """The model's reading, held to what it may be: her tap outranks it; a
    meaning only of the kinds there are; a line only if it is word for word
    hers and a caption a person would type; one question or none."""
    if chip_means is not None:
        means, read = dict(chip_means), "chip"
    else:
        means = {}
        if got.get("leave_out") is True:
            means["leave_out"] = True
        elif got.get("highlight") is True:
            means["highlight"] = True
        if kind == "ending" and got.get("ending") in ("quiet", "say") and not means.get("leave_out"):
            means["ending"] = got["ending"]
        read = "ai"
    line = story.line_of(_within(str(got.get("line") or ""), text))
    q = " ".join(str(got.get("follow_up") or "").split())
    if "?" in q:
        q = q[:q.index("?") + 1]
    follow = q if may_follow and q.endswith("?") and 8 <= len(q) <= FOLLOW_CHARS else ""
    return {"means": means, "read": read if means else None, "line": line, "follow": follow}


def read_answer(scs: list[dict], ask: dict, fact: dict, state: dict, may_follow: bool, post=None) -> tuple[dict, dict]:
    """Ask the model what her answer means. -> (the checked reading, usage).
    Raises oai.OAIError; its `usage` says what a failed answer still cost."""
    from . import oai
    sc = next((s for s in scs if s["id"] == ask["scene"]), None)
    chip = next((label for c, label, _ in CHIPS.get(ask["kind"], []) if c == fact.get("chip")), None)
    earlier = [f for f in state["facts"] if f["id"] != fact["id"] and said_of(f)]
    told = ((state.get("story") or {}).get("text") or "").strip()
    parts = ["THE DAY, AS THE FOOTAGE SHOWS IT:\n" + _day(scs),
             f"THE SCENE YOU SHOWED THEM: scene {sc['n'] + 1 if sc else '?'} ({ask['title']}{', ' + ask['time'] if ask['time'] else ''}). "
             f"You showed it because: {ask['why']}.",
             f'YOU ASKED: "{ask["question"]}"']
    if chip:
        parts.append(f'THEY TAPPED: "{chip}"')
    parts.append(f'THEY SAID: "{(fact.get("text") or "").strip()}"')
    for m in fact.get("more") or []:
        parts.append(f'YOU THEN ASKED: "{m["q"]}"\nTHEY SAID: "{m["text"]}"')
    if told:
        parts.append(f'EARLIER, ABOUT THE WHOLE DAY, THEY SAID: "{told}"')
    if earlier:
        parts.append("EARLIER IN THIS TALK THEY SAID:\n" + "\n".join(f'- "{said_of(f)}"' for f in earlier[-4:]))
    parts.append("YOU MAY ASK ONE FOLLOW-UP." if may_follow else "DO NOT ASK A FOLLOW-UP: give \"\" for follow_up.")
    got, usage = oai.ask_json(AI_SYSTEM, [{"type": "text", "text": "\n\n".join(parts)}], AI_SCHEMA, "director_reading",
                              max_tokens=AI_MAX_TOKENS, post=post)
    return check_reading(got, said_of(fact), ask["kind"], chip_means(ask["kind"], fact.get("chip")), may_follow), usage


def apply_reading(fact: dict, r: dict) -> None:
    """Put a checked reading on her answer. Her words are not touched."""
    if fact.get("read") != "you":            # what she set by hand in the summary stays
        fact["means"], fact["read"] = r["means"], r["read"]
    if r["line"] and not fact.get("line"):
        fact["line"] = r["line"]
    if r["follow"] and len(fact.get("more") or []) < FOLLOW_MAX and not fact.get("follow"):
        fact["follow"] = {"q": r["follow"], "by": "ai", "open": True, "at": time.time()}


def follow_up(fact: dict, text: str) -> bool:
    """Her answer to the follow-up (empty: she passed on it). -> whether she said anything."""
    f = fact.get("follow")
    if not f or not f.get("open"):
        raise ValueError("there's no question waiting there")
    f["open"] = False
    text = " ".join((text or "").split())[:600]
    if text:
        fact.setdefault("more", []).append({"q": f["q"], "text": text, "at": time.time()})
    return bool(text)


def read_story(scs: list[dict], told: str, post=None) -> tuple[list[dict], dict]:
    """Ask the model which scene each part of her story is about. -> ([{scene
    (a scene dict), means, quote}], usage); a scene twice counts once, a
    quote that isn't word for word hers is dropped, an unknown scene ignored."""
    from . import oai
    got, usage = oai.ask_json(STORY_SYSTEM, [{"type": "text", "text": "THE SCENES:\n" + _day(scs) + f'\n\nTHEIR STORY: "{told}"'}],
                              STORY_SCHEMA, "director_story", max_tokens=AI_MAX_TOKENS, post=post)
    out, seen = [], set()
    for row in got.get("scenes") or []:
        n = row.get("scene")
        if not isinstance(n, int) or not 1 <= n <= len(scs) or n in seen:
            continue
        seen.add(n)
        means = {"leave_out": True} if row.get("leave_out") is True else {"highlight": True} if row.get("highlight") is True else {}
        quote = _within(str(row.get("quote") or ""), told)
        if means or quote:
            out.append({"scene": scs[n - 1], "means": means, "quote": quote})
    return out, usage


def story_facts(state: dict, rows: list[dict]) -> int:
    """What the model found in her story, as answers about scenes: replacing
    what an earlier telling gave, never an answer she gave about a scene
    herself. -> how many were added."""
    drop(state, [f["id"] for f in state["facts"] if f.get("kind") == "story"])
    direct = {f["scene"] for f in state["facts"]}
    n = 0
    for r in rows:
        sc = r["scene"]
        if sc["id"] in direct:
            continue
        b = sc["best"]
        state["facts"].append({"id": uuid.uuid4().hex[:8], "ask": None, "kind": "story", "scene": sc["id"], "clips": None,
                               "shot": b["shot"], "src": [b["clip"], b["t0"], b["t1"]], "text": r["quote"], "chip": None,
                               "said": (state.get("story") or {}).get("said", "typed"), "means": r["means"],
                               "read": "ai" if r["means"] else None, "by": "you", "at": time.time(),
                               "line": "", "follow": None, "more": [], "audio": None})
        n += 1
    return n
