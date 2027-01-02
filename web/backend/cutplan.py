"""The edit decision list: what a director decides, and how it is carried out.

Why this exists (the brief of 2026-12-14). The audit of Make found that
nothing in it ever decided an edit. The rules pick one window per clip
around its busiest second and lay them in the day's order; the AI story
editor (story.py) sees one still per clip and may only say which clips, in
what order, with a job and a length -- never which seconds, never what the
sound does -- and then the beat fitter, the taste pick and the smoother
move its windows. References and a chosen vibe switched it off altogether.

Here the edit is one inspectable document, the *cut plan*:

    concepts   two or three genuinely different ideas of what this video is
    chosen     which one, and why
    scenes     named, each with what it is for
      shots    a clip, exact source in and out seconds, why it is there,
               what its own sound does (keep / under / mute), how it joins
               the next shot (cut / its sound runs on / the next sound
               leads / fade), words on screen if any
    music      where it comes in, where it steps out, which shot the song's
               drop lands on

Whoever directs writes it: a model (`ask`, only with the AI switch on and
the price agreed), or anyone who posts one to Make (`POST /api/make
{cut: …}`), from the same package (`package`): every clip as timestamped
frames and timestamped events (reading.py), plus what any reference reels
teach as principles with their evidence (`principles`).

The code below then only *checks and executes*:

- `check` holds the plan to the footage: a clip that exists, seconds that
  were filmed, no seconds shown twice, no cut inside a word (moved to the
  word's edge, at most WORD_NUDGE_S), a shortest shot. Every correction is
  a note; nothing is reordered, regrouped or re-timed.
- `settle` lets a cut drift at most BEAT_NUDGE_S onto the song's beat, and
  only at the end of a shot the director marked free to move (b-roll with
  no sound that matters). Talk, laughs and anything "keep" are never moved.
- `ops` writes the Make turn: the board with those exact windows, each
  shot's own level, the music stepping out under kept sound and silent
  where the plan says, the joins, the words.

So a deterministic stage never overrides a creative decision; it reports
when it had to touch one. `tests/test_cutplan.py`. Every number is a prior.
"""

from __future__ import annotations

import copy
import os
import re

import numpy as np

from . import board as bd, intent, oai, reading, select as sel, storyboard as sb

MIN_SHOT_S = 0.5          # under this a shot is a flash, not a decision
WORD_NUDGE_S = 0.45       # how far a cut may move to get out of a word
BEAT_NUDGE_S = 0.2        # how far a free cut may drift onto the beat
SHARED_S = 0.3            # two shots may share this much of a clip (a match cut), no more
MAX_SHOTS = 80
MAX_TEXT = 42
HOLD_MAX = 2.0            # a frozen last frame: a beat for a punchline, never a slide

# what a shot's own sound does, and what the music does under it
KEEP_MUSIC = 0.08         # under sound that leads (talk, a laugh): the music all but leaves
UNDER_GAIN = 0.35         # a shot's own sound as a bed under the music, at most
UNDER_DB = -30.0          # ...and no louder than this under it (a loud room is turned down further)
HEARD_DB = -22.0          # sound that leads is lifted toward this (its loud moments), as an editor levels dialogue
MUSIC_GAIN = 0.45         # the music where it leads
EASE_S = 0.35
SOUNDS = ("keep", "under", "mute")
JOINS = ("cut", "sound_runs_on", "sound_leads", "fade")
FADE_S = 0.8

SYSTEM = """You are the editor of a personal vlog. One person filmed their day (or trip) on a phone and wants it cut the way a talented lifestyle creator would cut it: with a point of view, not as a slideshow of the best-looking seconds of each clip in the order they were filmed.

You get every clip: when it was filmed, how long it is, a strip of its frames with the second each was taken at, and a list of what happens in it with seconds (what is said, laughs, when the picture moves and settles, when someone looks into the lens, sharp sounds, pauses). All seconds are source seconds inside that clip.

Work in this order.

1. Understand the footage. What actually happened? Who is this person and what is their manner (dry, silly, calm, busy)? Which moments could only have come from this day: something said, a laugh, a look, a small accident, a detail? Which clips are ordinary coverage?

2. Concepts. Write two or three genuinely different ideas for this video: different in what it is about, how it opens and how it ends, not the same cut with a new title. Do not force drama or a lesson onto observational footage; a quiet day told with attention is a fine video. Choose the strongest and say why.

3. The cut. Build the timeline from that idea:
- Open on a reason to keep watching that belongs to the idea: a line, a look, a motion already under way. Not a title over a pretty shot.
- Choose exact in and out seconds for every shot. Start an action as it begins and leave as it lands; keep a sentence whole, with the breath before it; keep the beat after a laugh. Never cut inside a word.
- One clip may give several shots, or none. Most clips should give none or a fragment. Leave out what repeats.
- Vary the rhythm on purpose: a run of quick shots, then one held. A shot is long because something happens in it, short because one look is enough. Never give every shot the same length.
- Group shots into scenes that each do something for the idea, and say what. The order may leave the day's order when the idea is better for it.
- End on something that closes the idea: a line, a look back, the quietest picture. Not whatever was filmed last.
- Every shot has a purpose you can state in a few words. If you cannot, cut it.

4. Sound. Decide for each shot what its own sound does:
- keep: this shot is heard (someone talks or laughs, a sound that matters). The music steps out under it.
- under: its ambience stays low under the music.
- mute: silent picture under the music.
And how it joins the next shot: cut; sound_runs_on (its sound continues under the next picture: an L cut); sound_leads (the next shot's sound starts under this picture: a J cut); fade (only for a real jump in time).
Say where the music comes in (it need not be the first shot: a cold open on the day's own sound is often stronger), which shots it leaves entirely, and which shot the song's drop should land on. Music at one level under everything is the sound of a slideshow.

5. Words on screen. Few, small, lowercase, in the creator's plain voice. A title only if it says something the creator told you or the footage plainly shows, over the shot you name (title_at_shot, counting shots from 1 through the whole video: never the opening shot; 0 = no preference); never a generic travel title. A line on a shot only where a plain "what I'm doing" or their own words add what the picture does not say. 2 to 6 words, never a description of the picture, and never an experience, feeling or opinion they did not give you. Leave the text empty when words add nothing.

6. Motion, rarely. `punch`: a push into the frame over the shot, 0 (none) to 0.25; use it only where it means something (the second piece of a jump cut, a reaction). `hold`: seconds the shot's last frame is frozen after it, 0 (none) to 2; only for a punchline or a look. Most shots: 0 and 0. Never at regular intervals.

7. What you meant, so that no later step undoes it. manner: how this video is ("uneventful" and "observational" are fine answers). progression: how its energy goes, which the song is chosen by. words: none, few or some. For each scene: link to the one before (follows; continues: runs straight on; contrast: cut hard; callback: returns to something shown earlier), pace (steady, quick, linger), heard (mix, voice, place, music, quiet = no music), and feeling only where the footage plainly shows one, else empty. music.feel: a few plain words for the song, or exactly "none" for a video that plays on its own sound.

Rules that are not yours to break: only seconds that exist in the clips; no seconds shown twice; nothing generated."""

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["understanding", "concepts", "chosen", "why_chosen", "manner", "progression", "words", "title", "title_at_shot", "scenes", "music"],
    "properties": {
        "understanding": {"type": "string"},
        "concepts": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["name", "idea", "opening", "ending"],
            "properties": {"name": {"type": "string"}, "idea": {"type": "string"},
                           "opening": {"type": "string"}, "ending": {"type": "string"}}}},
        "chosen": {"type": "string"},
        "why_chosen": {"type": "string"},
        "manner": {"type": "string", "enum": list(intent.MANNERS)},
        "progression": {"type": "string", "enum": list(intent.PROGRESSIONS)},
        "words": {"type": "string", "enum": list(intent.WORDS)},
        "title": {"type": "string"},
        "title_at_shot": {"type": "integer"},
        "scenes": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["name", "purpose", "link", "feeling", "pace", "heard", "shots"],
            "properties": {
                "name": {"type": "string"}, "purpose": {"type": "string"},
                "link": {"type": "string", "enum": list(intent.LINKS)}, "feeling": {"type": "string"},
                "pace": {"type": "string", "enum": list(intent.PACES)}, "heard": {"type": "string", "enum": ["mix", *intent.HEARD]},
                "shots": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False,
                    "required": ["clip", "in", "out", "purpose", "sound", "join", "text", "free", "punch", "hold"],
                    "properties": {"clip": {"type": "string"}, "in": {"type": "number"}, "out": {"type": "number"},
                                   "purpose": {"type": "string"}, "sound": {"type": "string", "enum": list(SOUNDS)},
                                   "join": {"type": "string", "enum": list(JOINS)}, "text": {"type": "string"},
                                   "free": {"type": "boolean"},
                                   "punch": {"type": "number"}, "hold": {"type": "number"}}}}}}},
        "music": {"type": "object", "additionalProperties": False,
                  "required": ["feel", "starts_at_shot", "out_for_shots", "drop_at_shot"],
                  "properties": {"feel": {"type": "string"}, "starts_at_shot": {"type": "integer"},
                                 "out_for_shots": {"type": "array", "items": {"type": "integer"}},
                                 "drop_at_shot": {"type": "integer"}}},
    },
}


class PlanError(Exception):
    pass


def enabled() -> bool:
    """`VIBECUT_DIRECTOR=0` keeps the edit the way it was made before."""
    return os.environ.get("VIBECUT_DIRECTOR", "1") != "0"


# --------------------------------------------------------------------------
# what the director sees
# --------------------------------------------------------------------------

def _clock(rec: dict) -> str:
    when = sb.parse_when(rec.get("capture_time"))
    if not when:
        return "time unknown"
    h = when.hour % 12 or 12
    return f"{when.strftime('%a')} {h}:{when.minute:02d} {'am' if when.hour < 12 else 'pm'}"


def _order(clips: dict[str, dict], rejected: set | None = None) -> list[dict]:
    recs = [c for c in clips.values() if c["id"] not in (rejected or set())]
    return sorted(recs, key=lambda c: (c.get("capture_time") or "9999", c.get("name") or ""))


def frames_for(rec: dict) -> int:
    """How many frames of a clip the director is shown: one every second or
    so for a short clip, thinning as it gets long, where the picture changes."""
    d = float(rec.get("duration") or 0.0)
    return int(max(3, min(36, round(d if d <= 10 else 10 + (d - 10) / 3.5))))


def clip_text(rec: dict, places: dict | None = None, listen: bool = True) -> str:
    labels = sorted({n for s in rec.get("shots") or [] for n, v in s.get("labels") or [] if v >= 0.25})[:6]
    head = f"{rec.get('name')} · {_clock(rec)} · {float(rec.get('duration') or 0):.1f} s"
    if labels:
        head += " · the phone sees: " + ", ".join(labels)
    body = reading.describe(rec, listen=listen)
    return head + ("\n" + body if body else "\n  (nothing measured happens: one steady picture)")


def principles(fp: dict | None, styles: list[dict] | None = None) -> str:
    """What reference reels (or a chosen vibe) teach, as editing principles
    with the measurement each rests on -- for the director to use, never a
    timeline to copy. "" when there is no reference."""
    if not fp or not fp.get("refs_used"):
        return ""
    out = []
    med = fp.get("median_s")
    if med:
        out.append(f"Pace: their shots run about {float(med):.1f} s (the middle one); "
                   + ("quick, so one look per shot and a held shot stands out" if med < 1.5 else
                      "unhurried, so a shot stays until something in it has happened"))
    if fp.get("hook_s"):
        out.append(f"Opening: the first cut comes at {float(fp['hook_s']):.1f} s, so the opening shot earns that long and no longer")
    if fp.get("last_s"):
        out.append(f"Ending: the last shot is held {float(fp['last_s']):.1f} s")
    text = fp.get("text") or {}
    if text:
        if text.get("share", 0) < 0.05:
            out.append("Words: almost none on screen; the pictures carry it")
        else:
            out.append(f"Words: on screen {100 * float(text.get('share', 0)):.0f}% of the time, {text.get('band', 'low')} in the frame, "
                       f"each up about {float(text.get('hold_s') or 0):.1f} s" + ("; in capitals" if text.get("upper") else ""))
    if fp.get("arc"):
        out.append(f"Energy: it {fp['arc']} over its length")
    if fp.get("bpm"):
        lo, hi = (fp["bpm"] if isinstance(fp["bpm"], (list, tuple)) else (fp["bpm"], fp["bpm"]))
        out.append(f"Music: {float(lo):.0f}-{float(hi):.0f} BPM")
    for st in styles or []:
        for t in (st.get("techniques") or [])[:6]:           # techniques.read's findings, with their seconds
            if isinstance(t, dict) and t.get("name"):
                out.append(f"Seen in the reference: {t['name']}" + (f" (at {t.get('at')})" if t.get("at") else "")
                           + (f": {t['for']}" if t.get("for") else ""))
    if not out:
        return ""
    return ("What the reference videos do, as principles (measured from them; use what serves this footage, "
            "do not copy their timeline):\n- " + "\n- ".join(out))


def package(clips: dict[str, dict], cut=None, fmt: str = "tall", seconds: float = 60.0, about: str = "",
            taste: str = "", told: str = "", refs: str = "", places: dict | None = None,
            listen: bool = True, images: bool = True) -> dict:
    """Everything the director gets: {head, clips: [{name, text, sheet
    (JPEG bytes or None)}]}. `cut`: the rough cut's (rejected ids, windows);
    rejected clips are left out, but every second of the rest is offered --
    the rough cut's windows are not."""
    rejected = cut[0] if cut else set()
    recs = _order(clips, rejected)
    frame = {"short": "a vertical short", "tall": "a vertical vlog", "wide": "a wide 16:9 vlog"}.get(fmt, "a vertical vlog")
    total = sum(float(r.get("duration") or 0) for r in recs)
    head = (f"{len(recs)} clips, {total:.0f} s filmed. The video: {frame}, about {seconds:.0f} s "
            f"(shorter if the footage does not earn it; never padded).\n"
            f"What the shoot looks like, guessed from it: {about or 'a day'}.")
    for extra in (taste, told, refs):
        if extra:
            head += "\n\n" + extra
    rows = []
    for r in recs:
        rows.append({"name": r.get("name"), "id": r["id"], "text": clip_text(r, places, listen),
                     "sheet": reading.filmstrip(r, frames_for(r)) if images else None})
    return {"head": head, "clips": rows}


def content(pkg: dict) -> list[dict]:
    """The package as one model message: text, then each clip's events and its frames."""
    out: list[dict] = [{"type": "text", "text": pkg["head"]}]
    for row in pkg["clips"]:
        out.append({"type": "text", "text": row["text"]})
        if row.get("sheet"):
            out.append(oai.image(row["sheet"], "high"))
    return out


def estimate(clips: dict[str, dict], cut=None, model: str | None = None) -> float:
    """Dollars for one plan, before it is asked for: a sheet of frames per
    clip at high detail (~170 tokens a frame), its events, the instructions,
    and a long answer with its thinking [prior; the real cost is read from
    the reply]."""
    p_in, _, p_out = oai.PRICES.get(model or oai.model(), oai.DEAREST)
    rejected = cut[0] if cut else set()
    recs = _order(clips, rejected)
    tokens_in = 1800 + sum(170 * frames_for(r) + 220 for r in recs)
    tokens_out = 9000
    return (tokens_in * p_in + tokens_out * p_out) / 1e6


def agreed(ok: float | None, clips: dict[str, dict], cut=None) -> bool:
    """Whether a Make agreed to what a model director costs. `ok`: the price
    the creator saw and went ahead with (None = none). The call is asked only
    when that covers `estimate` -- the number /api/make/estimate gives as
    `directed`, to the tenth of a cent it is shown at. A price agreed for
    another planner (the editor's, the chapters') is not a yes to this one."""
    return ok is not None and float(ok) + 1e-9 >= round(estimate(clips, cut), 3)


def ask(clips: dict[str, dict], cut=None, fmt: str = "tall", seconds: float = 60.0, about: str = "",
        taste: str = "", told: str = "", refs: str = "", post=None) -> tuple[dict, dict]:
    """One model call -> (the cut plan as answered, usage). Raises
    oai.OAIError. Only frames and measurements of the clips go; no sound."""
    pkg = package(clips, cut, fmt, seconds, about, taste, told, refs)
    return oai.ask_json(SYSTEM, content(pkg), SCHEMA, "cut_plan", max_tokens=20000, post=post)


# --------------------------------------------------------------------------
# the plan, held to the footage
# --------------------------------------------------------------------------

def _find(clips: dict[str, dict], ref) -> dict | None:
    ref = str(ref or "").strip()
    if ref in clips:
        return clips[ref]
    low = ref.lower()
    for c in clips.values():
        name = str(c.get("name") or "").lower()
        if name == low or name.rsplit(".", 1)[0] == low.rsplit(".", 1)[0]:
            return c
    return None


def _out_of_words(rec: dict, t: float, lo: float, hi: float, listen: bool) -> float:
    """`t` moved out of a word it falls inside: to that word's nearer edge
    (a touch past it), if that is within WORD_NUDGE_S and inside [lo, hi]."""
    for r in reading.words(rec, listen=listen):
        for w in r.get("words") or []:
            if w["s"] + 0.03 < t < w["e"] - 0.03:
                a, b = w["s"] - 0.05, w["e"] + 0.05
                best = a if (t - a) <= (b - t) else b
                other = b if best == a else a
                for cand in (best, other):
                    if abs(cand - t) <= WORD_NUDGE_S and lo <= cand <= hi:
                        return cand
                return t
    return t


def _num(v, lo: float, hi: float) -> float:
    """A number the plan gave, held to what the board can do; 0 when it gave none."""
    try:
        x = float(v)
    except (TypeError, ValueError):
        return 0.0
    return round(max(lo, min(hi, x)), 3) if x == x else 0.0


def _text(s) -> str:
    t = " ".join(str(s or "").split()).strip().strip("\"'“”‘’")
    return t[:MAX_TEXT].rstrip() if t else ""


def check(plan: dict, clips: dict[str, dict], listen: bool = True) -> tuple[dict, list[str]]:
    """The plan held to the footage. -> (a clean copy, notes of every
    correction). The order, the grouping, the lengths and the sound are the
    director's and are not changed; a shot is corrected only where it asks
    for something the footage does not have, and dropped only when nothing
    of it can be shown. Raises PlanError when no shot survives."""
    if not isinstance(plan, dict):
        raise PlanError("the plan is not a document")
    notes: list[str] = []
    used: dict[str, list[tuple[float, float]]] = {}
    scenes, n = [], 0
    for sc in plan.get("scenes") or []:
        if not isinstance(sc, dict):
            continue
        shots = []
        for sh in sc.get("shots") or []:
            if not isinstance(sh, dict) or n >= MAX_SHOTS:
                continue
            rec = _find(clips, sh.get("clip"))
            if rec is None:
                notes.append(f"Left out a shot from “{sh.get('clip')}”: there is no such clip.")
                continue
            dur = float(rec.get("duration") or 0.0)
            try:
                a, b = float(sh.get("in")), float(sh.get("out"))
            except (TypeError, ValueError):
                notes.append(f"Left out a shot from {rec['name']}: it gave no seconds.")
                continue
            a0, b0 = a, b
            a, b = max(0.0, min(a, dur)), max(0.0, min(b, dur))
            if b - a < MIN_SHOT_S:
                if b0 - a0 >= MIN_SHOT_S or dur < MIN_SHOT_S:
                    notes.append(f"Left out {rec['name']} {a0:.1f}-{b0:.1f}s: those seconds were not filmed (the clip is {dur:.1f} s).")
                    continue
                b = min(dur, a + MIN_SHOT_S)
                a = max(0.0, b - MIN_SHOT_S)
            a2 = _out_of_words(rec, a, 0.0, b - MIN_SHOT_S, listen)
            b2 = _out_of_words(rec, b, a2 + MIN_SHOT_S, dur, listen)
            if abs(a2 - a) > 0.02 or abs(b2 - b) > 0.02:
                notes.append(f"{rec['name']}: the cut was inside a word; moved {a:.2f}-{b:.2f}s to {a2:.2f}-{b2:.2f}s.")
            a, b = a2, b2
            # seconds already shown: the later shot gives way
            for x, y in used.get(rec["id"], []):
                shared = min(b, y) - max(a, x)
                if shared > SHARED_S:
                    if a < x and b - shared - a >= MIN_SHOT_S:
                        b = x
                    elif b > y and b - y >= MIN_SHOT_S:
                        a = y
                    else:
                        a = b = -1.0
                    break
            if b - a < MIN_SHOT_S:
                notes.append(f"Left out {rec['name']} {a0:.1f}-{b0:.1f}s: those seconds are already in the video.")
                continue
            if abs(a - a0) > 0.02 or abs(b - b0) > 0.02:
                if not any(rec["name"] in x and f"{a:.2f}-{b:.2f}" in x for x in notes[-1:]):
                    notes.append(f"{rec['name']}: asked for {a0:.2f}-{b0:.2f}s, shows {a:.2f}-{b:.2f}s.")
            used.setdefault(rec["id"], []).append((a, b))
            sound = sh.get("sound") if sh.get("sound") in SOUNDS else None
            if sound is None:
                heard = any(e["kind"] in ("says", "laughs") and e["t0"] < b and e["t1"] > a
                            for e in reading.events(rec, listen=listen))
                sound = "keep" if heard else "under"
            n += 1
            shots.append({"n": n, "clip": rec["id"], "name": rec["name"], "in": round(a, 3), "out": round(b, 3),
                          "purpose": " ".join(str(sh.get("purpose") or "").split())[:160],
                          "sound": sound, "join": sh.get("join") if sh.get("join") in JOINS else "cut",
                          "text": _text(sh.get("text")),
                          # free to drift onto the beat: only a shot whose sound does not lead
                          "free": bool(sh.get("free", sound != "keep")) and sound != "keep",
                          # the few moves a plan may ask for: a push into the frame over the shot (the board's
                          # own limit) and its last frame held after it (a freeze), both 0 unless asked
                          "punch": _num(sh.get("punch"), -bd.PUNCH_MAX, bd.PUNCH_MAX),
                          "hold": _num(sh.get("hold"), 0.0, HOLD_MAX)})
        if shots:
            scenes.append({**{k: sc[k] for k, ok in (("link", intent.LINKS), ("pace", intent.PACES), ("heard", intent.HEARD)) if sc.get(k) in ok},
                           **({"feeling": " ".join(sc["feeling"].split())[:60]} if isinstance(sc.get("feeling"), str) and sc["feeling"].strip() else {}),
                           "name": " ".join(str(sc.get("name") or "").split())[:40] or f"Part {len(scenes) + 1}",
                           "purpose": " ".join(str(sc.get("purpose") or "").split())[:200], "shots": shots})
    if not scenes:
        raise PlanError("the plan kept no shot that can be shown")
    m = plan.get("music") if isinstance(plan.get("music"), dict) else {}

    def shot_no(v, default):
        try:
            k = int(v)
        except (TypeError, ValueError):
            return default
        return k if 1 <= k <= n else default

    music = {"feel": " ".join(str(m.get("feel") or "").split())[:80],
             "starts_at_shot": shot_no(m.get("starts_at_shot"), 1),
             "out_for_shots": sorted({k for k in (shot_no(v, 0) for v in (m.get("out_for_shots") or [])) if k}),
             "drop_at_shot": shot_no(m.get("drop_at_shot"), 0),
             "gain": _num(m.get("gain"), 0.1, 0.8) or MUSIC_GAIN}
    clean = {"understanding": str(plan.get("understanding") or "")[:1200],
             "concepts": [{k: str(c.get(k) or "")[:400] for k in ("name", "idea", "opening", "ending")}
                          for c in (plan.get("concepts") or []) if isinstance(c, dict)][:4],
             "chosen": str(plan.get("chosen") or "")[:80], "why_chosen": str(plan.get("why_chosen") or "")[:600],
             "title": _text(plan.get("title")), "title_at_shot": shot_no(plan.get("title_at_shot"), 0),
             "scenes": scenes, "music": music,
             **{k: plan[k] for k, ok in (("manner", intent.MANNERS), ("progression", intent.PROGRESSIONS), ("words", intent.WORDS)) if plan.get(k) in ok},
             "direction": str(plan.get("direction") or "")[:24]}
    return clean, notes


def shots_of(plan: dict) -> list[dict]:
    return [s for sc in plan["scenes"] for s in sc["shots"]]


def starts(plan: dict) -> list[float]:
    """Where each shot starts in the edit, in seconds, then the total."""
    t, out = 0.0, []
    for s in shots_of(plan):
        out.append(round(t, 3))
        t += s["out"] - s["in"] + float(s.get("hold") or 0.0)
    return out + [round(t, 3)]


# --------------------------------------------------------------------------
# onto the song: a nudge, never a grid
# --------------------------------------------------------------------------

def settle(plan: dict, clips: dict[str, dict], period: float | None, anchor_shot: int = 0,
           listen: bool = True) -> dict:
    """The end of each *free* shot may drift at most BEAT_NUDGE_S so its cut
    lands on a beat of the song (the beat grid counted from the start of
    `anchor_shot`, where the drop lands, else from the start of the edit).
    Shots whose sound leads are never touched, a cut never moves into a
    word, and a shot never gets shorter than MIN_SHOT_S or longer than its
    clip. -> {moved, of, max_s, on_beat}: what it did, for the trace."""
    rep = {"moved": 0, "of": 0, "max_s": 0.0, "on_beat": 0, "cuts": 0}
    shots = shots_of(plan)
    if not period or period <= 0 or len(shots) < 2:
        return rep
    st = starts(plan)
    origin = st[anchor_shot - 1] if 1 <= anchor_shot <= len(shots) else 0.0
    t = 0.0
    for k, s in enumerate(shots):
        end = t + (s["out"] - s["in"])
        if s.get("hold"):                 # a held frame follows it: its cut is the freeze's, and stays
            t = end + float(s["hold"])
            continue
        if k < len(shots) - 1:
            rep["cuts"] += 1
            beat = origin + round((end - origin) / (period / 2)) * (period / 2)
            d = beat - end
            if s["free"]:
                rep["of"] += 1
                rec = clips.get(s["clip"]) or {}
                new_out = s["out"] + d
                ok = (abs(d) <= BEAT_NUDGE_S and abs(d) > 0.01 and new_out - s["in"] >= MIN_SHOT_S
                      and new_out <= float(rec.get("duration") or 0.0)
                      and abs(_out_of_words(rec, new_out, s["in"], 1e9, listen) - new_out) < 0.02)
                if ok:
                    s["out"] = round(new_out, 3)
                    end = t + (s["out"] - s["in"])
                    rep["moved"] += 1
                    rep["max_s"] = round(max(rep["max_s"], abs(d)), 3)
            if abs(origin + round((end - origin) / (period / 2)) * (period / 2) - end) <= 0.04:
                rep["on_beat"] += 1
        t = end
    return rep


# --------------------------------------------------------------------------
# carried out: the board and the turn
# --------------------------------------------------------------------------

def _shot_id(rec: dict, a: float, b: float) -> str:
    """The indexed shot a window belongs to: the one holding its middle."""
    mid = (a + b) / 2
    best = None
    for s in rec.get("shots") or []:
        if s["start"] <= mid <= s["end"]:
            best = s
            break
    if best is None and rec.get("shots"):
        best = min(rec["shots"], key=lambda s: abs((s["start"] + s["end"]) / 2 - mid))
    return f"{rec['id']}:{best['index'] if best else 0}"


def keys(plan: dict, clips: dict[str, dict]) -> list[tuple[str, str]]:
    """(shot id, board key) per shot: a clip that gives several shots has
    one indexed shot shown more than once, so each showing gets its own key."""
    seen: dict[str, int] = {}
    out = []
    for s in shots_of(plan):
        sid = _shot_id(clips[s["clip"]], s["in"], s["out"])
        k = seen.get(sid, 0)
        seen[sid] = k + 1
        out.append((sid, sid if k == 0 else f"{sid}~d{k}"))
    return out


def to_plan(plan: dict, clips: dict[str, dict]) -> sel.Plan:
    """The cut plan as the pipeline's own Plan (so the crop, the stills and
    the trace read it): one session per scene, every pick at its exact
    seconds. The first scene is not lifted out as a "hook": the director
    already put what opens the video first."""
    cat = {s.id: s for s in sb.shots_from_clips(list(clips.values()))}
    ks = keys(plan, clips)
    sessions, i = [], 0
    for k, sc in enumerate(plan["scenes"]):
        picks = []
        for s in sc["shots"]:
            sid, _key = ks[i]
            i += 1
            shot = cat.get(sid)
            if shot is None:
                continue
            picks.append(sel.Pick(shot, "hero" if s["sound"] == "keep" else "filler", s["in"], s["out"],
                                  shot.worth or shot.score, s["purpose"], k, False, None,
                                  "talk" if s["sound"] == "keep" else "step"))
        sessions.append(picks)
    p = sel.Plan(hook=[], sessions=sessions, titles=[sc["name"] for sc in plan["scenes"]])
    p.intent = {"video": intent.from_cutplan(plan, ks)["video"]}      # what the song is chosen by
    p.notes.append(f"Directed: “{plan.get('chosen') or 'the cut plan'}”, {len(shots_of(plan))} shots in {len(plan['scenes'])} scenes.")
    return p


def board_of(plan: dict, clips: dict[str, dict], name: str = "Your video") -> dict:
    ks = keys(plan, clips)
    beats, i = [], 0
    for k, sc in enumerate(plan["scenes"], 1):
        shots = []
        for s in sc["shots"]:
            sid, key = ks[i]
            i += 1
            e = {"id": sid, "start": s["in"], "end": s["out"]}
            if key != sid:
                e["key"] = key
            shots.append(e)
        beats.append({"id": f"r{k}", "title": sc["name"], "detail": sc["purpose"], "shots": shots})
    return {"option": "made", "name": name,
            "structure": "Directed: " + (plan.get("chosen") or "a cut plan") + (" — " + plan["why_chosen"][:140] if plan.get("why_chosen") else ""),
            "beats": beats}


def music_ducks(plan: dict) -> list[list[float]]:
    """Where the music is not at its own level, in edit seconds: silent
    before it comes in and through the shots it leaves; all but gone under
    sound that leads. Touching stretches at one level merge."""
    st = starts(plan)
    m = plan["music"]
    rows: list[list[float]] = []
    for s in shots_of(plan):
        a, b = st[s["n"] - 1], st[s["n"]]
        if s["n"] < m["starts_at_shot"] or s["n"] in m["out_for_shots"]:
            g = 0.0
        elif s["sound"] == "keep":
            g = KEEP_MUSIC
        else:
            continue
        if rows and abs(rows[-1][1] - a) < 1e-3 and rows[-1][2] == g:
            rows[-1][1] = b
        else:
            rows.append([a, b, g])
    out = []
    for a, b, g in rows:
        # the music leaves just before sound that leads and returns just after; silence starts and ends on the cut
        out.append([round(max(0.0, a - (EASE_S if g else 0.0)), 3), round(b + (EASE_S if g else 0.0), 3), g])
    return out


def balance(plan: dict, clips: dict[str, dict]) -> list[float | None]:
    """Each shot's own volume, from how loud its seconds were filmed (None =
    as filmed). Phone sound is uneven: a lecturer across a room is 20 dB
    under a dining hall, and both far under a mastered song. Sound that
    leads is lifted toward HEARD_DB (never turned down, at most the board's
    200%); sound that sits under the music is held to UNDER_GAIN and to
    UNDER_DB, whichever is quieter. A clip whose sound can't be read keeps
    the plain numbers."""
    out: list[float | None] = []
    for s in shots_of(plan):
        lv = reading.level(clips[s["clip"]]) if s["clip"] in clips else np.zeros(0)
        seg = lv[int(s["in"] * reading.LEVEL_HZ):int(np.ceil(s["out"] * reading.LEVEL_HZ))]
        seg = seg[seg > reading.SILENT_DB - 20] if len(seg) else seg
        if s["sound"] == "keep":
            g = 10 ** ((HEARD_DB - float(np.percentile(seg, 90))) / 20) if len(seg) else 1.0
            g = min(bd.AUDIO_GAIN_MAX, g)
            out.append(round(g, 2) if g > 1.05 else None)
        elif s["sound"] == "under":
            g = 10 ** ((UNDER_DB - float(np.median(seg))) / 20) if len(seg) else UNDER_GAIN
            out.append(round(max(0.05, min(UNDER_GAIN, g)), 2))
        else:
            out.append(None)
    return out


def ops(plan: dict, clips: dict[str, dict], mx: dict | None, fmt: str, look: str | None,
        fill=None, hers: set[str] | None = None) -> list[dict]:
    """The Make turn for a cut plan. `fill(plan_as_Plan)` gives the crop ops
    for shots filmed the other way up (make.fill_ops)."""
    ks = keys(plan, clips)
    out: list[dict] = [{"op": "choose_option", "option": "made", "snapshot": board_of(plan, clips)}]
    if fill:
        out.extend(fill)
    shots = shots_of(plan)
    st = starts(plan)
    said = []      # lines that are words spoken in their own shot
    for s in shots:
        if s["text"] and s["clip"] in clips:
            heard = "".join(re.findall(r"\w+", " ".join(str(e.get("text") or "") for e in reading.events(clips[s["clip"]])
                                                         if e["kind"] == "says" and e["t0"] < s["out"] and e["t1"] > s["in"]).lower()))
            if "".join(re.findall(r"\w+", s["text"].lower())) in heard:
                said.append(s["text"])
    if mx:
        m = plan["music"]
        anchor = st[m["drop_at_shot"] - 1] if m["drop_at_shot"] else st[m["starts_at_shot"] - 1]
        out.append({"op": "set_music", "track": mx["track"].id, "in": round(max(0.0, mx["drop"] - anchor), 3),
                    "gain": m.get("gain") or MUSIC_GAIN, "original": 1.0, "level": True,
                    "fade_out": min(3.0, max(1.5, 4 * mx["period"])),
                    # where it is silent is kept by shot, on the board (intent.silences), so it stays on its
                    # shots when the edit changes; here only where it steps down under sound that leads
                    "duck": [d for d in music_ducks(plan) if d[2]], "sfx": []})
    for s, (_sid, key), g in zip(shots, ks, balance(plan, clips)):
        if s["sound"] == "mute" and mx:
            out.append({"op": "set_shot", "shot": key, "mute": True})
        elif s["sound"] == "under" and mx and g is not None:
            out.append({"op": "set_shot", "shot": key, "gain": g})
        elif s["sound"] == "keep" and g is not None:
            out.append({"op": "set_shot", "shot": key, "gain": g})
    for k, (s, (_sid, key)) in enumerate(zip(shots, ks)):
        if k == len(shots) - 1:
            break
        if s["join"] == "sound_runs_on":
            out.append({"op": "set_join", "shot": key, "sound": "carry_out"})
        elif s["join"] == "sound_leads":
            out.append({"op": "set_join", "shot": key, "sound": "carry_in"})
        elif s["join"] == "fade":
            out.append({"op": "set_transition", "shot": key, "kind": "dissolve", "dur": FADE_S})
        else:
            out.append({"op": "set_join", "shot": key, "sound": "cut"})
    for s, (_sid, key) in zip(shots, ks):
        if s.get("punch"):
            out.append({"op": "set_shot", "shot": key, "punch": s["punch"]})
    for s, (_sid, key) in zip(shots, ks):
        if s.get("hold"):                 # the last frame held after the shot (board's freeze_frame; silent, its own shot)
            out.append({"op": "freeze_frame", "shot": key, "at": round(s["out"] - 0.04, 3), "dur": s["hold"]})
    if look:
        out.append({"op": "set_look", "look": look})
    if plan.get("title"):
        # never in the first second, and never over a cold open: the title comes in with the music
        # (just after the cut it enters on), else a beat into the first shot
        # ...unless the plan names the shot it belongs over
        k = plan.get("title_at_shot") or (plan["music"]["starts_at_shot"] if plan["music"]["starts_at_shot"] > 1 else 1)
        at = st[k - 1] + (0.35 if k > 1 else min(1.2, max(1.0, 0.3 * (st[1] - st[0]))))
        out.append({"op": "add_overlay", "kind": "title", "text": plan["title"], "anchor": {"to": "edit"},
                    "at": round(at, 2), "dur": round(max(1.6, min(3.0, st[k] - at - 0.15)), 2), "anim": "fade"})
    for s, (_sid, key) in zip(shots, ks):
        if s["text"]:
            length = s["out"] - s["in"]
            dur = min(length - 0.3, max(1.5, 0.9 + 0.32 * len(s["text"].split())))
            if dur >= 1.0:
                out.append({"op": "add_overlay", "kind": "caption", "text": s["text"],
                            "anchor": {"to": "shot", "id": key}, "at": 0.2, "dur": round(dur, 2)})
    return intent.finish(out, intent.from_cutplan(plan, ks), st[-1], hers=hers or set(), spoken=set(said))


def explain(plan: dict) -> list[str]:
    """The edit as a timestamped list: when each shot is on, what it is, why."""
    st = starts(plan)
    out = []
    for sc in plan["scenes"]:
        out.append(f"— {sc['name']}: {sc['purpose']}")
        for s in sc["shots"]:
            a = st[s["n"] - 1]
            out.append(f"  {int(a // 60)}:{a % 60:04.1f}  {s['name']} {s['in']:.1f}-{s['out']:.1f}s ({s['out'] - s['in']:.1f} s) "
                       f"· sound {s['sound']}" + (f" · {s['join'].replace('_', ' ')}" if s["join"] != "cut" else "")
                       + (f" · “{s['text']}”" if s["text"] else "") + f" · {s['purpose']}")
    return out


def say(plan: dict, notes: list[str]) -> str:
    """One or two sentences for the Make reply."""
    n = len(shots_of(plan))
    kept = sum(1 for s in shots_of(plan) if s["sound"] == "keep")
    out = f"Cut as “{plan['chosen']}”: {n} shots in {len(plan['scenes'])} scenes" if plan.get("chosen") else f"{n} shots in {len(plan['scenes'])} scenes"
    out += f", {kept} of them heard with the music out of the way." if kept else "."
    if notes:
        out += f" {len(notes)} thing{'s' * (len(notes) != 1)} in the plan didn't match the footage and {'were' if len(notes) != 1 else 'was'} corrected."
    return out


_SAFE = re.compile(r"[^A-Za-z0-9_.-]+")


def save_package(pkg: dict, folder) -> dict:
    """The package on disk, for a director who is not a model call: one
    text file and one sheet of frames per clip. -> {text, sheets}."""
    folder.mkdir(parents=True, exist_ok=True)
    lines, sheets = [pkg["head"], ""], []
    for row in pkg["clips"]:
        lines += [row["text"], ""]
        if row.get("sheet"):
            f = folder / (_SAFE.sub("_", str(row["name"])) + ".jpg")
            f.write_bytes(row["sheet"])
            sheets.append(str(f))
    (folder / "package.txt").write_text("\n".join(lines))
    return {"text": str(folder / "package.txt"), "sheets": sheets}


def copy_of(plan: dict) -> dict:
    return copy.deepcopy(plan)
