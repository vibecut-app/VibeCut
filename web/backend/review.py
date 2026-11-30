"""The review pass: watch the video once and say what should change.

Why this exists (the user's brief of 2026-11-30, section 31, "Live Director
Mode"; "the user should feel like they are watching and directing, not
editing"). Until now a change meant: stop the video, find the shot, click
it, open a tab or type in the chat, play again. Ten changes were ten
stops, and the video was never watched whole. An editor sitting beside
the creator would just keep it playing and write down what they say.

This is that notepad, and it is the part of the brief's Live Director that
needs no real-time model:

- **A note is taken while the video plays.** Spoken (hold to talk; heard
  on this Mac, and the recording is deleted the moment it is heard: a
  review note is never narration) or typed. The video does not stop.
- **It is about what was on screen when she started to speak**, not when
  she finished (`t0`), and her own words can move it: "that last shot" is
  the one before, "the intro" the opening, "the ending" the last shot,
  "this part" the scene, "the whole thing" the video (`resolve`). A note
  that began just after a cut may be about the shot before; it is marked
  unsure and one tap moves it.
- **A note holds on to its shot, not to a timestamp** (`target`: the board
  key, the clip and the source seconds). When earlier notes have removed
  or moved things, a later note still finds its shot (`locate`), or says
  its shot is gone. The pass remembers which version of the edit it was
  watching (`rev`).
- **The queue is hers**: every note is listed with what it is about; she
  can retype it, move it to the shot before or after, the scene or the
  whole video, or drop it. Nothing changes until she says apply.
- **Applying.** Three things are plain enough for a rule: take this shot
  out, take the words off here, and lean the picture a step (warmer,
  brighter, softer: moods.py). Anything else is a sentence for the AI
  Edit chat, sent with that moment as its subject, one undoable turn per
  note, in the video's order, with the price of the whole queue shown
  first and counted as it goes. With no AI the other notes stay as notes
  pinned to their moments: a to-do list from one viewing, which is already
  most of the work.

Not built here, and said so in the app's plan (design/specs/
story-director.md): a model that listens and answers while the video
plays (the brief names Gemini Live), spoken replies, and previews of a
change before it is applied. Those need a streaming provider, a key, and
frames and sound leaving this computer, which are the user's decisions.

Every number is a prior.
"""

from __future__ import annotations

import re
import time
import uuid

VERSION = 1
EARLY_S = 0.6      # a note begun this soon after a cut may be about the shot before [prior]
NOTE_CHARS = 400
KEEP_PASSES = 8    # finished passes kept as counts, for the launch log

# Her own words about which part she means. Small on purpose: what a
# person watching says out loud. Checked in this order.
_WHOLE = re.compile(r"\b(whole (video|vlog|thing)|entire (video|vlog)|everything|throughout|overall|all of it|the video as a whole)\b", re.I)
_OPEN = re.compile(r"\b(intro|opening|the beginning|the start|first (shot|clip|few seconds))\b", re.I)
_END = re.compile(r"\b(ending|the end\b|outro|final (shot|clip)|very last (shot|clip))", re.I)
_PREV = re.compile(r"\b((that )?(last|previous) (shot|clip|one|bit|part)|before this|the one before|just now|"
                   r"we just (saw|heard)|a (second|moment) ago|earlier)\b", re.I)
_SCENE = re.compile(r"\b(this|that) (whole )?(scene|part|section|bit)\b", re.I)

# The two changes plain enough to make without a model.
_NOT_SHOT = re.compile(r"\b(music|song|sound|audio|voice|caption|captions|text|words|title|subtitle|subtitles|"
                       r"transition|effect|filter|colou?r|sticker|graphic)\b", re.I)
_DROP = re.compile(r"^\W*(please\s+|just\s+|can you\s+|let'?s\s+)?(remove|delete|cut|drop|lose|get rid of|take out)\s+"
                   r"(this|that|it|the (last |previous )?(shot|clip|one|bit))\b", re.I)
_DROP_TAIL = re.compile(r"\b(take|cut|leave) (this|that|it|the (shot|clip)) out\b", re.I)
_WORDS = r"\b(caption|captions|text|words|subtitle|subtitles)\b"
_WORDS_OFF = re.compile(r"\b(remove|delete|drop|lose|get rid of|take (off|out|away)|no)\b.{0,24}" + _WORDS      # "remove the caption"
                        + r"|\btake\b.{0,16}" + _WORDS + r".{0,8}\b(off|out|away)\b", re.I)                     # "take the words off"

# A third plain change (moods.py): the picture leaned one step. Only when the
# note is about the picture, not the music getting softer or the words darker.
_NOT_PICTURE = re.compile(r"\b(music|song|sound|audio|voice|caption|captions|text|words|title|subtitle|subtitles|transition|cut|cuts)\b", re.I)
_LEAN = [
    (re.compile(r"\b(warmer|more warm(th)?|too (cold|cool|blue))\b", re.I), "warm", 1),
    (re.compile(r"\b(cooler|less warm|too (warm|yellow|orange))\b", re.I), "warm", -1),
    (re.compile(r"\b(brighter|lighter|too dark)\b", re.I), "light", 1),
    (re.compile(r"\b(darker|too bright|blown out|overexposed)\b", re.I), "light", -1),
    (re.compile(r"\b(softer|gentler|less harsh|too (harsh|contrasty))\b", re.I), "punch", -1),
    (re.compile(r"\b(punchier|more (contrast|pop|punch)|too flat|washed out)\b", re.I), "punch", 1),
]

SCOPES = ("shot", "previous", "next", "scene", "video")


def new_state() -> dict:
    return {"v": VERSION, "pass": None, "history": []}


def state_of(project) -> dict:
    d = getattr(project, "review", None) or {}
    out = new_state()
    out.update({k: d[k] for k in out if k in d})
    return out


def start(state: dict, rev: str) -> dict:
    """A new viewing. Notes from a pass that was never applied are kept: she
    may have closed the window mid-thought."""
    cur = state.get("pass")
    if cur and any(n["state"] == "queued" for n in cur["notes"]):
        return cur
    if cur:
        _archive(state)
    state["pass"] = {"id": uuid.uuid4().hex[:8], "rev": rev, "at": time.time(), "notes": [], "job": None}
    return state["pass"]


def _archive(state: dict) -> dict | None:
    cur = state.get("pass")
    if not cur:
        return None
    ns = cur["notes"]
    row = {"id": cur["id"], "at": cur["at"], "notes": len(ns),
           **{k: sum(1 for n in ns if n["state"] == k) for k in ("applied", "skipped", "kept", "failed", "queued")},
           "spoken": sum(1 for n in ns if n["said"] == "spoken"),
           "retargeted": sum(1 for n in ns if n.get("moved")), "unsure": sum(1 for n in ns if n.get("unsure_at_first"))}
    state["history"] = (state.get("history") or [])[-(KEEP_PASSES - 1):] + [row]
    state["pass"] = None
    return row


def finish(state: dict) -> dict | None:
    """Close the viewing; what happened to its notes is kept as counts."""
    return _archive(state)


# --------------------------------------------------------------------------
# what a note is about
# --------------------------------------------------------------------------

def _shots(items: list[dict]) -> list[dict]:
    return [it for it in items if it["kind"] == "shot"]


def _at(items: list[dict], t: float) -> dict | None:
    shots = _shots(items)
    if not shots:
        return None
    for it in shots:
        if it["seq_start"] - 1e-6 <= t < it["seq_end"] - 1e-6:
            return it
    # in an empty space, or past the end: the shot nearest in time
    return min(shots, key=lambda it: min(abs(it["seq_start"] - t), abs(it["seq_end"] - t)))


def _mmss(t: float) -> str:
    t = max(0, int(t))
    return f"{t // 60}:{t % 60:02d}"


def _target(kind: str, it: dict | None, items: list[dict]) -> dict:
    """What a note holds on to: the shot's own identity (its key on the
    board, its clip and source seconds), so it is found again after the
    edit has moved under it; a scene by its part's id; the video by nothing."""
    if kind == "video" or it is None:
        return {"kind": "video", "label": "The whole video"}
    if kind == "scene":
        first = next(x for x in _shots(items) if x["beat_id"] == it["beat_id"])
        return {"kind": "scene", "beat": it["beat_id"], "key": first["key"], "shot": first["shot_id"], "clip": first["clip_id"],
                "src": [first["src_start"], first["src_end"]],
                "label": f"The part “{it['beat_title']}”" if it.get("beat_title") else "This part"}
    return {"kind": "shot", "key": it["key"], "shot": it["shot_id"], "clip": it["clip_id"], "beat": it["beat_id"],
            "src": [it["src_start"], it["src_end"]], "n": it["n"], "label": f"Shot {it['n']} · {_mmss(it['seq_start'])}"}


def resolve(text: str, t0: float, items: list[dict]) -> tuple[dict, str, str | None]:
    """-> (target, why it was read that way, "previous" when it may be about
    the shot before). `t0`: the edit second she began to speak or type."""
    shots = _shots(items)
    here = _at(items, t0)
    if here is None:
        return _target("video", None, items), "there are no shots yet", None
    i = shots.index(here)
    if _WHOLE.search(text):
        return _target("video", here, items), "you said the whole video", None
    if _OPEN.search(text):
        return _target("shot", shots[0], items) | {"label": f"The opening · {_mmss(0)}"}, "you said the opening", None
    if _END.search(text):
        return _target("shot", shots[-1], items) | {"label": f"The ending · {_mmss(shots[-1]['seq_start'])}"}, "you said the ending", None
    if _PREV.search(text):
        return _target("shot", shots[max(0, i - 1)], items), "you said the one before", None
    if _SCENE.search(text):
        return _target("scene", here, items), "you said this part", None
    unsure = "previous" if i > 0 and t0 - here["seq_start"] < EARLY_S else None
    return _target("shot", here, items), "it was on screen when you started", unsure


def locate(target: dict, items: list[dict]) -> dict | None:
    """Where a note's target is in the edit as it stands now: {a, b (edit
    seconds), key, n, items}. None when its shot or part is gone. A shot is
    found by its key, else by the same footage (its shot id with source
    seconds that overlap: it was cut or trimmed since)."""
    shots = _shots(items)
    if target["kind"] == "video":
        if not shots:
            return None
        return {"a": 0.0, "b": shots[-1]["seq_end"], "key": None, "n": None, "items": shots}
    if target["kind"] == "scene":
        mine = [it for it in shots if it["beat_id"] == target.get("beat")]
        if not mine:
            one = locate({**target, "kind": "shot"}, items)      # the part was renamed or merged: where its first shot went
            if one is None:
                return None
            mine = [it for it in shots if it["beat_id"] == one["items"][0]["beat_id"]]
        return {"a": mine[0]["seq_start"], "b": mine[-1]["seq_end"], "key": mine[0]["key"], "n": mine[0]["n"], "items": mine}
    it = next((x for x in shots if x["key"] == target.get("key")), None)
    if it is None:
        a, b = target.get("src") or [0.0, 0.0]
        same = [x for x in shots if x["shot_id"] == target.get("shot") and min(x["src_end"], b) - max(x["src_start"], a) > 0.05]
        it = max(same, key=lambda x: min(x["src_end"], b) - max(x["src_start"], a)) if same else None
    if it is None:
        return None
    return {"a": it["seq_start"], "b": it["seq_end"], "key": it["key"], "n": it["n"], "items": [it]}


def add(state: dict, text: str, t0: float, t1: float | None, items: list[dict], said: str = "typed") -> dict:
    cur = state.get("pass")
    if cur is None:
        raise ValueError("start watching first")
    text = " ".join((text or "").split())[:NOTE_CHARS]
    if not text:
        raise ValueError("say what should change")
    target, why, unsure = resolve(text, float(t0), items)
    there = locate(target, items)
    note = {"id": uuid.uuid4().hex[:8], "text": text, "said": said, "t0": round(float(t0), 3),
            "at0": round(there["a"], 3) if there else round(float(t0), 3),     # where what it is about began, when noted

            "t1": round(float(t1 if t1 is not None else t0), 3), "target": target, "why": why,
            "unsure": unsure, "unsure_at_first": bool(unsure), "moved": False,
            "state": "queued", "turn": None, "reply": "", "reason": "", "at": time.time()}
    cur["notes"].append(note)
    return note


def retarget(note: dict, scope: str, items: list[dict]) -> None:
    """Her correction of what a note is about, relative to where it is now."""
    if scope not in SCOPES:
        raise ValueError("this shot, the one before, the one after, this part or the whole video")
    shots = _shots(items)
    where = locate(note["target"], items) if note["target"]["kind"] != "video" else None
    here = (where["items"][0] if where else None) or _at(items, note["t0"])
    if here is None and scope != "video":
        raise ValueError("there's nothing at that moment any more")
    if scope in ("previous", "next"):
        i = shots.index(here) + (-1 if scope == "previous" else 1)
        if not 0 <= i < len(shots):
            raise ValueError("there's no shot " + ("before the first one" if scope == "previous" else "after the last one"))
        here, scope = shots[i], "shot"
    note["target"] = _target(scope, here, items)
    there = locate(note["target"], items)
    note["at0"] = round(there["a"], 3) if there else note["t0"]
    note["why"], note["unsure"], note["moved"] = "you pointed it there", None, True


# --------------------------------------------------------------------------
# applying
# --------------------------------------------------------------------------

def leans(text: str) -> dict[str, int]:
    """The picture's lean a note asks for, one step a direction ("warmer",
    "too dark"), or {} when it isn't about the picture."""
    if _NOT_PICTURE.search(text):
        return {}
    out: dict[str, int] = {}
    for rx, axis, step in _LEAN:
        if rx.search(text) and axis not in out:
            out[axis] = step
    return out


def _lean_ops(note: dict, where: dict, board: dict | None, want: dict[str, int]) -> tuple[list[dict], str]:
    """One step along each asked direction, at the level the note is about:
    the whole video, its part, or its shot. On top of what is there."""
    from . import moods
    kind = note["target"]["kind"]
    b = board or {}
    beat_id = where["items"][0]["beat_id"] if where.get("items") else note["target"].get("beat")
    beat = next((bt for bt in b.get("beats", []) if bt["id"] == beat_id), None)
    if kind == "video":
        cur, at, name = b.get("mood") or {}, {"all": True}, "The whole video"
    elif kind == "scene":
        cur, at, name = (beat or {}).get("mood") or {}, {"beat": beat_id}, f"“{(beat or {}).get('title', 'This part')}”"
    else:
        e = next((e for bt in b.get("beats", []) for e in bt["shots"] if (e.get("key") or e.get("id")) == where["key"]), {})
        cur, at, name = e.get("mood") or {}, {"shot": where["key"]}, f"Shot {where['n']}"
    new = {a: max(-moods.STEPS, min(moods.STEPS, int(cur.get(a, 0)) + want.get(a, 0))) for a in moods.AXES}
    if all(new[a] == int(cur.get(a, 0)) for a in moods.AXES):
        return [], f"{name} is already as far that way as it goes."
    return [{"op": "set_mood", **at, **new}], f"{name} is now {moods.say(new)}."


def plain(note: dict, where: dict, overlays: list[dict], board: dict | None = None) -> tuple[list[dict], str] | None:
    """The changes plain enough to make without a model, as board ops and
    what was done; None when the note needs reading. `overlays`:
    overlays.resolve's rows (with start / end in edit seconds); `board`:
    the edit as it is, for a lean on top of the one already there."""
    text = note["text"]
    want = leans(text)
    if want and not _WORDS_OFF.search(text):
        return _lean_ops(note, where, board, want)
    if _WORDS_OFF.search(text):
        on = [o for o in overlays if o.get("kind") in ("caption", "part") and o["start"] < where["b"] - 1e-3 and o["shown_end"] > where["a"] + 1e-3]
        if note["target"]["kind"] == "shot" and note["target"].get("key") and not _PREV.search(text):
            # the words that were up when she spoke, not every line the shot ever carries
            t = min(max(note["t0"], where["a"]), where["b"] - 1e-3) if where["a"] <= note["t0"] < where["b"] else None
            now = [o for o in on if t is not None and o["start"] <= t < o["shown_end"]]
            on = now or on
        if not on:
            return [], "There were no words on screen there to take off."
        return ([{"op": "drop_overlay", "overlay": o["id"]} for o in on],
                f"Took {'the words' if len(on) == 1 else f'{len(on)} lines'} off: " + "; ".join(f"“{(o.get('text') or '')[:40]}”" for o in on) + ".")
    if note["target"]["kind"] == "shot" and not _NOT_SHOT.search(text) and (_DROP.search(text) or _DROP_TAIL.search(text)):
        return [{"op": "drop_shot", "shot": where["key"]}], f"Took shot {where['n']} out."
    return None


def needs(note: dict) -> str:
    """How a queued note would be applied: "rules" (free) or "ai"."""
    text = note["text"]
    if _WORDS_OFF.search(text) or leans(text):
        return "rules"
    if note["target"]["kind"] == "shot" and not _NOT_SHOT.search(text) and (_DROP.search(text) or _DROP_TAIL.search(text)):
        return "rules"
    return "ai"


def message(note: dict, where: dict) -> str:
    """The note as a sentence for the AI Edit chat. The moment itself rides
    with it (app._target); this only says how wide she meant it."""
    k = note["target"]["kind"]
    if k == "video":
        return note["text"] + "\n(Said while watching the whole video through; it is about the whole video.)"
    if k == "scene":
        return note["text"] + f"\n(Said while watching; it is about the whole part this moment is in, {_mmss(where['a'])} to {_mmss(where['b'])}.)"
    return note["text"] + f"\n(Said while watching; it is about shot {where['n']}, the moment given.)"


def public(state: dict, items: list[dict]) -> dict | None:
    cur = state.get("pass")
    if cur is None:
        return None
    notes = []
    for n in sorted(cur["notes"], key=lambda n: n["t0"]):
        where = locate(n["target"], items) if n["state"] == "queued" else None
        notes.append({"id": n["id"], "text": n["text"], "said": n["said"], "t0": n["t0"], "label": n["target"]["label"],
                      "scope": n["target"]["kind"], "why": n["why"], "unsure": n["unsure"], "state": n["state"],
                      "turn": n["turn"], "reply": n["reply"], "reason": n["reason"],
                      "at": round(where["a"], 3) if where else None,       # where it is in the edit now
                      "at0": n.get("at0", n["t0"]),                          # …and where it was when noted
                      "gone": n["state"] == "queued" and where is None,
                      "by": needs(n) if n["state"] == "queued" else None})
    return {"id": cur["id"], "rev": cur["rev"], "notes": notes, "job": cur.get("job"),
            "queued": sum(1 for n in notes if n["state"] == "queued")}
