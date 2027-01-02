"""The editor: the model that makes the editing decisions, on real seconds.

Why this exists (the creator, 2026-12-14: "the system prompt for the model
that really makes the cutting decisions each time footage is uploaded; it
has to be wired to real timestamps and the video and audio analysis"). The
story editor before this (story.py) showed a model one frame per moment the
rough cut had already chosen and let it pick a job and a length inside a
fixed range; the rules then cut the window. That is a highlight picker with
a model on top: it could not find the half-second glance, because it never
saw the clip, only the moment a rule liked.

Here the model is given her instructions word for word (prompts/editor.md:
a file, so she changes the editor by changing the text) and, under them, an
evidence sheet built only from what was measured on this computer:

- every usable clip, whole, not the rough cut's window (that is a hint);
- its real seconds: 0.0 is the first frame of that file;
- the picture, stretch by stretch: how much it moves, who is in frame,
  whether they look into the lens (signals + faces.json);
- the sound, stretch by stretch: a voice, laughter, singing, music playing
  in the room (sound.json, Apple's classifier, on this Mac);
- the words said, with their seconds, where a voice is heard (speech.py,
  on this Mac);
- frames from the index, each labelled with its clip and second.

It answers with shots as (clip, in, out) in those same seconds. Its timing
is the edit: nothing re-cuts a window to "the busiest second" afterwards
(sel.Pick.fixed), and the beat only moves an out point it is already within
a few frames of.

Nothing it says is trusted (her prompt: "never invent dialogue, events,
reactions or source timestamps"). `plan_from` checks every answer against
the files: a clip that wasn't given, seconds that weren't filmed, the same
seconds twice, the same picture twice, a cut in the middle of a word, a
caption quoting words nobody said, a sound carried between two different
places. Each is corrected or taken out, counted, and said in the reply.

What leaves the computer when this runs: frames of the clips, the readings
above, and the words heard in them. It runs only with the AI switch on and
this edit's price agreed (oai.enabled, /api/make/estimate). Any failure:
the rules' edit, exactly as before, and the reply says why.

`VIBECUT_EDITOR=chapters` puts the earlier chapter planner (story.py) back.
Every number below is a prior.
"""

from __future__ import annotations

import dataclasses
import math
import os
import re
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from . import intent, moods, oai, select as sel, storyboard as sb, story

PROMPT = Path(__file__).parent / "prompts" / "editor.md"

MAX_CLIPS = 60            # clips on the sheet; a bigger shoot shows its strongest, and says how many it left off
MAX_FRAMES = 150          # frames sent in all (~85 tokens each at low detail)
PER_CLIP_FRAMES = 6
FRAME_EVERY_S = 2.0       # a frame about this often, wider when the shoot is too big for MAX_FRAMES
MAX_RUNS = 14             # stretches in one clip's picture or sound line, the shortest folded away past this
MAX_SAID = 12             # lines of speech shown per clip
MAX_SEQUENCES = 12
MIN_S = 0.4               # a shot under this can't be seen (about ten frames)
OVERLAP_S = 0.2           # two windows of one clip sharing more than this are the same seconds twice
WORD_SNAP_S = 0.35        # a cut inside a word moves to that word's nearer edge, at most this far
BEAT_NUDGE_S = 0.12       # the beat may move an out point this far (three frames), never re-cut the window
HEAR_MAX = 24             # clips transcribed for one plan (the rest: cached words only)
HEAR_MIN_S = 2.0          # ...and only clips with at least this much voice
VOICE, FAINT, HEARD = 0.45, 0.15, 0.5     # sound.json: a voice, a faint one, a laugh / song / music
STILL, BUSY = sel.MOTION_STILL, sel.MOTION_SHAKY

FEELS = {"calm": "calm", "steady": "balanced", "quick": "fast"}

# What the sheet is and what an answer means. Her text (PROMPT) is the
# taste; this is only the paperwork, so it says nothing about what to like.
CONTRACT = """WHAT YOU ARE GIVEN

Everything below was measured from the creator's own files on their computer. Nothing in it is a guess made for you, and nothing is left out to flatter the footage.

- Clips are numbered C1, C2 and so on, in the order they were filmed. Each has the time it was filmed, which stop of the day it belongs to, how long it is, and what image recognition found in it.
- Every time is in seconds from the start of that clip's own file. 0.0 is its first frame. A clip that is 12.4 s long has nothing after 12.4.
- "picture" says, stretch by stretch, how much the picture moves (still, moving or busy, with the reading in brackets), whether anyone is in frame, how many people, and whether they look into the lens.
- "sound" says, stretch by stretch, what was heard: a voice, laughter, singing, music playing in the room. "room sound" means none of those.
- "said" lines are the words heard in the clip with the seconds they start and end. They come from speech recognition and can be wrong. Where a clip has a voice but no "said" line, the words were not read: do not assume what was said.
- Frames are stills from the clip, each labelled with its clip and second. Between two frames you have only the readings.
- "rough cut keeps" is what an automatic trim would use. It is a hint, never a limit: the moment you want may be outside it.
- "looks like C4" means the two clips show nearly the same picture. The creator's rule is that the same picture is never shown twice, so of clips that look alike only one can be in the cut: choose it.

Readings are one a second and frames are about that far apart. You may cut to a tenth of a second, but be honest with yourself about what you can actually see and hear at that point.

WHAT YOU RETURN

The cut, as sequences in the order they play, each a list of shots in the order they play. The first shot of the first sequence opens the video and the last shot of the last sequence ends it.

For each shot:
- clip: its number. in, out: where the shot starts and ends, in that clip's own seconds. The length is yours, shot by shot.
- why: the reason this cut exists, in a few words, naming what you saw or heard and when ("laugh at 6-7 s", "she looks up at 3 s", "the door, before she says who it is").
- sound: "up" when the shot's own sound should be heard clearly (someone speaking, a laugh, a sound worth keeping; the music steps down under it), "under" when it sits under the music, "mute" when it should not be heard.
- join: how this shot's sound meets the shot before it. "auto" leaves it to the app. "hard" cuts sound with picture. "lead" starts this shot's sound under the end of the picture before it. "trail" lets the sound of the shot before run on under this picture. "lead" and "trail" are only for two shots filmed at the same stop.
- purpose: what the shot is for. "step" is ordinary coverage and the usual answer. "moment": the thing the sequence is about happens here. "reaction": someone's face or voice answering something. "breath": a deliberate pause. "detail". "callback": shows something from earlier again on purpose. "cover": only there to join two things, the first to go if the video must be shorter.
- moments: the seconds inside this shot that must be seen or heard for it to work, each with what happens (from, to, what), in the clip's own seconds. Only what you saw or heard; usually an empty list. They are protected: nothing later may trim into them.
- shortest, longest: if the length matters, the shortest and longest this shot may become, in seconds. 0 and 0 when a little either way does no harm.
- bare: true when no words may sit on this shot, whatever else the video has.
- caption: words on screen over this shot, or an empty string. Most shots have none. said: true only when the caption is words spoken in this shot, exactly as its "said" line has them; false for a plain line about what they are doing. Never invent an experience, a feeling or a place the footage and the creator have not given you; leave it empty when words add nothing.

You may take more than one moment from a clip, as separate shots. Never use the same seconds twice.

For each sequence:
- name: a working name of 1 to 3 words for the editor's timeline. It is not shown to the viewer.
- idea: what the sequence develops, in a line.
- title, subtitle: a small lowercase title on screen (1 to 3 plain words) with a line under it, or empty strings for none. Most sequences need none; never a generic one ("the journey begins", "exploring the city"). clock: true puts the real filming time in front of the subtitle.

- link: how it relates to the sequence before. "follows" is the usual answer. "continues": one runs into the other with no break. "contrast": the change should be felt, so picture and sound cut hard. "callback": it returns to something shown earlier.
- feeling: a feeling the footage plainly shows, in a word or two ("giggly", "half asleep"). Empty when you would be guessing. An ordinary sequence has none.
- pace: "steady", "quick" (should not be drawn out) or "linger" (should not be hurried).
- heard: what leads the sound here. "mix" is the usual answer. "voice": what is said. "place": the sound of the place itself, the music well under it. "music": the song, with the place low. "quiet": no music at all.

For the video:
- video_title (2 to 5 words).
- premise: what this video is about, in a line, from the footage alone.
- manner: "story", "observational", "atmospheric", "funny", "personal" or "uneventful". A quiet day is allowed to be quiet: say so, and nothing later will hurry it.
- opening and ending: why it starts and stops where it does, a line each. Saying why protects that shot.
- progression: how its energy goes: "steady", "builds", "settles" or "rises_and_falls".
- mood: a lean of the whole picture, "as_filmed" unless the footage asks for one: "soft", "golden", "crisp", "moody".
- cuts: "plain" for hard cuts only, or "auto".
- words: how much is written on screen: "none", "few" (the usual answer) or "some".
- removed: what your final review took out, a line; empty if nothing.
- music: feel is "calm", "steady", "quick", or "none" for a video that plays on its own sound. like: two to six plain words for the song you hear under it. The rest name shots, counting every shot you return from 1 in playing order: enters is the shot the song comes in on (1 = from the start; a later one leaves the opening to the day's own sound), out lists shots that play with no music at all, leaves is the shot after which it is gone (0 = it plays to the end), level is "low", "normal" or "high". Silence and the sound of the place are choices too.

The whole video should land near the target length and must not pass the limit.

WHAT IS CHECKED AFTER YOU

Every clip number, every in and out and every quoted word is checked against the files. A shot naming a clip you were not given, seconds that were not filmed, seconds already used, or a picture already in the cut (unless the shot is a "callback") is taken out; a caption quoting words that were not said is taken off; and the creator is told each time.

"""

_SHOT = {"type": "object", "additionalProperties": False,
         "required": ["clip", "in", "out", "why", "purpose", "moments", "shortest", "longest", "sound", "join", "bare", "caption", "said"],
         "properties": {"clip": {"type": "integer"}, "in": {"type": "number"}, "out": {"type": "number"},
                        "why": {"type": "string"},
                        "sound": {"type": "string", "enum": ["up", "under", "mute"]},
                        "join": {"type": "string", "enum": ["auto", "hard", "lead", "trail"]},
                        "purpose": {"type": "string", "enum": [p for p in intent.PURPOSES if p not in ("opening", "ending")]},
                        "moments": {"type": "array", "items": {
                            "type": "object", "additionalProperties": False, "required": ["from", "to", "what"],
                            "properties": {"from": {"type": "number"}, "to": {"type": "number"}, "what": {"type": "string"}}}},
                        "shortest": {"type": "number"}, "longest": {"type": "number"}, "bare": {"type": "boolean"},
                        "caption": {"type": "string"}, "said": {"type": "boolean"}}}
_MUSIC = {"type": "object", "additionalProperties": False,
          "required": ["feel", "like", "enters", "out", "leaves", "level"],
          "properties": {"feel": {"type": "string", "enum": list(intent.FEELS)}, "like": {"type": "string"},
                         "enters": {"type": "integer"}, "out": {"type": "array", "items": {"type": "integer"}},
                         "leaves": {"type": "integer"}, "level": {"type": "string", "enum": list(intent.LEVELS)}}}
SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["video_title", "premise", "manner", "opening", "ending", "progression", "mood", "cuts", "words", "music", "removed", "sequences"],
    "properties": {
        "video_title": {"type": "string"},
        "premise": {"type": "string"}, "manner": {"type": "string", "enum": list(intent.MANNERS)},
        "progression": {"type": "string", "enum": list(intent.PROGRESSIONS)},
        "mood": {"type": "string", "enum": ["as_filmed", *moods.MOODS]},
        "cuts": {"type": "string", "enum": ["auto", "plain"]}, "words": {"type": "string", "enum": list(intent.WORDS)},
        "music": _MUSIC,
        "opening": {"type": "string"}, "ending": {"type": "string"}, "removed": {"type": "string"},
        "sequences": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["name", "idea", "link", "feeling", "pace", "heard", "title", "subtitle", "clock", "shots"],
            "properties": {"name": {"type": "string"}, "idea": {"type": "string"},
                           "link": {"type": "string", "enum": list(intent.LINKS)}, "feeling": {"type": "string"},
                           "pace": {"type": "string", "enum": list(intent.PACES)},
                           "heard": {"type": "string", "enum": ["mix", *intent.HEARD]},
                           "title": {"type": "string"}, "subtitle": {"type": "string"},
                           "clock": {"type": "boolean"},
                           "shots": {"type": "array", "items": _SHOT}}}},
    },
}

# Stands in for speech.transcribe in tests: (clip record, locale) -> lines.
TRANSCRIBE = None


def on() -> bool:
    """This editor plans the AI's edits, unless the earlier chapter planner is asked for."""
    return os.environ.get("VIBECUT_EDITOR", "editor") != "chapters"


def system(taste: str = "") -> str:
    """Her instructions as she wrote them, then the paperwork, then how the
    words on screen sound (story.VOICE: sarah's rule for every line), then
    the creator in their own words."""
    return (PROMPT.read_text().strip() + "\n\n" + CONTRACT + story.VOICE
            + (f"\n\n{taste}" if taste else ""))


# --------------------------------------------------------------------------
# what the model is given
# --------------------------------------------------------------------------

@dataclass
class Offered:
    n: int
    rec: dict
    shots: list[sb.Shot]                      # as filmed, whole: the rough cut's window is only a hint
    stop: int = 0
    kept: list[tuple[float, float]] = field(default_factory=list)
    like: list[int] = field(default_factory=list)    # the other clips that show nearly the same picture
    said: list[dict] | None = None            # speech.transcribe's lines; None = the words were not read
    frames: list[tuple[float, bytes]] = field(default_factory=list)
    want_frames: int = 1

    @property
    def duration(self) -> float:
        return float(self.rec.get("duration") or max(s.end for s in self.shots))



def offered(clips: dict[str, dict], cut) -> tuple[list[Offered], int]:
    """Every clip the creator hasn't left out, whole, in filming order.
    -> (clips, how many more were filmed but don't fit on the sheet).
    Screenshots and documents stay out; a dark or soft clip stays in and is
    marked (her prompt: "a slightly imperfect shot of someone trying not to
    laugh may be more valuable than a perfectly exposed landscape")."""
    from . import brief
    rejected, windows = cut if cut else (set(), {})
    shots = [s for s in sb.shots_from_clips(list(clips.values()), (set(rejected), {})) if s.end - s.start >= sel.MIN_SHOT_S]
    # ...unless that is all there is (sb.usable's rule: never hand back nothing)
    shots = [s for s in shots if not s.utility] or shots
    stops = brief.spots(shots) if shots else {}
    by_clip: dict[str, list[sb.Shot]] = {}
    for s in shots:
        by_clip.setdefault(s.clip_id, []).append(s)
    groups = list(by_clip.items())
    hidden = 0
    if len(groups) > MAX_CLIPS:
        best = sorted(groups, key=lambda g: -max((s.worth if s.worth is not None else s.quality) for s in g[1]))[:MAX_CLIPS]
        keep = {cid for cid, _ in best}
        hidden = len(groups) - len(keep)
        groups = [g for g in groups if g[0] in keep]
    out: list[Offered] = []
    for cid, ss in groups:
        ss = sorted(ss, key=lambda s: s.start)
        o = Offered(n=len(out) + 1, rec=clips.get(cid) or {"id": cid}, shots=ss, stop=stops.get(ss[0].id, 0))
        for s in ss:
            w = windows.get(s.id)
            if w and (w[0] > s.start + 0.05 or w[1] < s.end - 0.05):
                o.kept.append((float(w[0]), float(w[1])))
        for p in out:
            if sel.same_view(p.shots[0], ss[0]):      # said on both, so whichever it reads first it knows
                o.like.append(p.n)
                p.like.append(o.n)
        out.append(o)
    spread_frames(out)
    return out, hidden


def spread_frames(items: list[Offered]) -> int:
    """How many frames each clip gets: about one every FRAME_EVERY_S, at
    least one, at most PER_CLIP_FRAMES, the spacing widened until the shoot
    fits MAX_FRAMES. -> the total."""
    step = FRAME_EVERY_S

    def count(o: Offered) -> int:
        return int(min(PER_CLIP_FRAMES, max(1, math.ceil(o.duration / step))))
    while sum(count(o) for o in items) > MAX_FRAMES and step < 120:
        step *= 1.5
    for o in items:
        o.want_frames = count(o)
    return sum(o.want_frames for o in items)


def read_frames(items: list[Offered]) -> int:
    """The index's own sample frames (one a second or so, written when the
    clip was read), spread over each clip. -> how many were found."""
    from . import indexer
    n = 0
    for o in items:
        samples = o.rec.get("samples") or {}
        times, files = samples.get("times") or [], samples.get("files") or []
        if not times or not files or not o.rec.get("id"):
            continue
        k = o.want_frames
        want = [(i + 0.5) * o.duration / k for i in range(k)]
        idx = sorted({min(range(len(times)), key=lambda j: abs(times[j] - t)) for t in want})
        d = indexer.clip_dir(o.rec["id"])
        for j in idx:
            try:
                o.frames.append((float(times[j]), (d / files[j]).read_bytes()))
                n += 1
            except (OSError, IndexError):
                continue
    return n


def hear(items: list[Offered], about: str) -> int:
    """The words said in the clips where a voice is heard: from the cache,
    else heard now on this Mac (at most HEAR_MAX clips; `VIBECUT_EDITOR_HEAR=0`
    reads the cache only). Elsewhere, or when it fails, the clip's words are
    simply not read and the sheet says so. -> clips with words."""
    from . import indexer, subtitles
    loc = subtitles.locale_for(about)
    live = os.environ.get("VIBECUT_EDITOR_HEAR", "1") != "0"
    fresh = got = 0
    for o in items:
        voice = (o.rec.get("sound") or {}).get("voice") or []
        voiced = sum(1 for v in voice if v >= VOICE)
        if TRANSCRIBE is None:
            if not o.rec.get("id") or not o.rec.get("path"):
                continue
            cached = (indexer.clip_dir(o.rec["id"]) / "speech" / f"{loc}.v3.json").exists()
            if not cached and not (live and voiced >= HEAR_MIN_S and fresh < HEAR_MAX):
                continue
            fresh += 0 if cached else 1
        elif voiced < HEAR_MIN_S:
            continue
        try:
            if TRANSCRIBE is not None:
                o.said = TRANSCRIBE(o.rec, loc)
            else:
                from . import speech
                o.said = speech.transcribe(o.rec, loc)
            got += 1 if o.said else 0
        except Exception:  # noqa: BLE001 -- no recogniser here, or no sound in the file: the words stay unread
            o.said = None
    return got


def _runs(states: list) -> list[list]:
    """[[start second, end second, state]] over a per-second list."""
    out: list[list] = []
    for k, st in enumerate(states):
        if out and out[-1][2] == st:
            out[-1][1] = k + 1
        else:
            out.append([k, k + 1, st])
    while len(out) > MAX_RUNS:
        # the shortest stretch folds into the one before it (the first into the next)
        i = min(range(len(out)), key=lambda j: out[j][1] - out[j][0])
        j = i - 1 if i else 1
        out[j][0], out[j][1] = min(out[i][0], out[j][0]), max(out[i][1], out[j][1])
        del out[i]
        merged: list[list] = []
        for r in out:
            if merged and merged[-1][2] == r[2]:
                merged[-1][1] = r[1]
            else:
                merged.append(r)
        out = merged
    return out


def picture_line(rec: dict) -> str:
    """'0-4 s still (2), nobody in frame; 4-9 s moving (18), 1 person looking at the lens'."""
    motion = [float(x) for x in ((rec.get("signals") or {}).get("motion") or [])]
    if not motion:
        return ""
    faces = rec.get("faces") or []
    states = []
    for k, m in enumerate(motion):
        cls = "still" if m < STILL else "busy" if m >= BUSY else "moving"
        who = "faces not read"
        if faces:
            row = faces[k] if k < len(faces) else [0.0, 0.0, 0.0, -1.0]
            if row[0] > 0:
                people = max(1, int(round(row[2] if len(row) > 2 else 1)))
                facing = row[3] if len(row) > 3 else -1.0
                who = (f"{people} {'person' if people == 1 else 'people'}"
                       + (" looking at the lens" if facing >= 0.5 else " looking away" if facing >= 0 else ""))
            else:
                who = "nobody in frame"
        states.append((cls, who))
    bits = []
    for a, b, (cls, who) in _runs(states):
        mean = sum(motion[a:b]) / max(1, b - a)
        bits.append(f"{a}-{b} s {cls} ({mean:.0f}), {who}")
    return "; ".join(bits)


def sound_line(rec: dict) -> str:
    """'0-3 s room sound; 3-8 s a voice; 8-9 s a voice, laughter'. Empty
    when the sound was never read (not a Mac)."""
    snd = rec.get("sound") or {}
    voice = snd.get("voice") or []
    if not voice:
        return ""
    states = []
    for k, v in enumerate(voice):
        tags = []
        if v >= VOICE:
            tags.append("a voice")
        elif v >= FAINT:
            tags.append("a faint voice")
        for key, name in (("laughter", "laughter"), ("singing", "singing"), ("music", "music playing")):
            xs = snd.get(key) or []
            if k < len(xs) and xs[k] >= HEARD:
                tags.append(name)
        states.append(", ".join(tags) or "room sound")
    return "; ".join(f"{a}-{b} s {st}" for a, b, st in _runs(states))


def _clock(rec: dict, t: float = 0.0) -> str:
    when = sb.parse_when(rec.get("capture_time"))
    if not when:
        return "time unknown"
    when = when + timedelta(seconds=t)
    h = when.hour % 12 or 12
    return f"{when.strftime('%a')} {h}:{when.minute:02d} {'am' if when.hour < 12 else 'pm'}"


def describe(o: Offered) -> str:
    """One clip's block on the sheet."""
    labels: dict[str, float] = {}
    for s in o.shots:
        for k, v in s.labels.items():
            labels[k] = max(v, labels.get(k, 0.0))
    top = ", ".join(n for n, v in sorted(labels.items(), key=lambda kv: -kv[1])[:5] if v >= 0.2) or "none"
    head = [f"CLIP C{o.n}", _clock(o.rec), f"stop {o.stop + 1}", f"{o.duration:.1f} s long", f"labels: {top}"]
    lines = [" · ".join(head)]
    if len(o.shots) > 1:
        lines.append("the file itself cuts at " + ", ".join(f"{s.start:.1f} s" for s in o.shots[1:]))
    if any(s.quality < sb.MIN_QUALITY and not sb.lit_night(s) for s in o.shots):
        lines.append("an automatic check calls this dark, flat or soft")
    if o.kept:
        lines.append("rough cut keeps " + ", ".join(f"{a:.1f}-{b:.1f} s" for a, b in o.kept))
    if o.like:
        lines.append("looks like " + ", ".join(f"C{n}" for n in sorted(o.like)))
    pic, snd = picture_line(o.rec), sound_line(o.rec)
    lines.append("picture: " + (pic or "not read"))
    lines.append("sound: " + (snd or "not read on this computer"))
    for ln in (o.said or [])[:MAX_SAID]:
        text = " ".join(str(ln.get("text") or "").split())[:140]
        if text:
            lines.append(f'said {float(ln["start"]):.1f}-{float(ln["end"]):.1f} s: "{text}"')
    return "\n".join(lines)


def limit_for(fmt: str, seconds: float) -> float:
    """The longest the cut may run: a short is a short, anything else may
    run half as long again as asked."""
    from . import brief
    return min(brief.SHORT_MAX_S, seconds * 1.5) if fmt == "short" else seconds * 1.5


def content(items: list[Offered], fmt: str, seconds: float, about: str,
            phrasing: list[str] | None = None, hidden: int = 0) -> list[dict]:
    own = [" ".join(str(x).split())[:80] for x in (phrasing or []) if str(x).strip()][:8]
    frame = "vertical short" if fmt == "short" else "vertical vlog" if fmt == "tall" else "wide 16:9 vlog"
    head = (f"Target length: about {seconds:.0f} s; the limit is {limit_for(fmt, seconds):.0f} s. Frame: {frame}.\n"
            f"What the shoot looks like (guessed from it): {about or 'a day'}.\n"
            + (f"Lines the creator wrote on their own videos (their voice; write new ones that sound like this, never these): {'; '.join(own)}.\n" if own else "")
            + f"{len(items)} clips follow, in the order they were filmed."
            + (f" {hidden} more were filmed and are not shown here." if hidden else ""))
    out: list[dict] = [{"type": "text", "text": head}]
    for o in items:
        out.append({"type": "text", "text": describe(o)})
        for t, jpeg in o.frames:
            out.append({"type": "text", "text": f"C{o.n} @ {t:.1f} s"})
            out.append(oai.image(jpeg))
    return out


def estimate(items: list[Offered], taste: str = "", model: str | None = None) -> float:
    """Dollars for one plan of this sheet, before anything is sent: the
    instructions, each clip's block as it will be written, its frames (~85
    tokens each), the words that would be heard (about four tokens a voiced
    second, not yet read), and an answer of about one shot a clip with its
    thinking [prior; the real cost is read from the reply's usage]."""
    p_in, _, p_out = oai.PRICES.get(model or oai.model(), oai.DEAREST)
    text = len(system(taste)) + sum(len(describe(o)) + 20 * o.want_frames for o in items)
    voiced = sum(sum(1 for v in ((o.rec.get("sound") or {}).get("voice") or []) if v >= VOICE)
                 for o in items if o.said is None)
    tokens_in = text / 3.5 + 85 * sum(o.want_frames for o in items) + 4 * voiced
    tokens_out = 800 + 90 * min(60, len(items)) + 5000
    return (tokens_in * p_in + tokens_out * p_out) / 1e6


# --------------------------------------------------------------------------
# the answer, checked against the files
# --------------------------------------------------------------------------

def _num(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _letters(text: str) -> str:
    return "".join(re.findall(r"\w+", str(text or "").lower()))


def _words(o: Offered) -> list[dict]:
    return [w for ln in (o.said or []) for w in (ln.get("words") or [])]


def off_word(o: Offered, t: float, lo: float, hi: float, out: bool) -> float:
    """A cut that falls inside a word moves to that word's nearer edge when
    it is within WORD_SNAP_S (an in point before the word, an out point
    after it, when both are that close)."""
    for w in _words(o):
        s, e = float(w["s"]), float(w["e"])
        if s + 0.02 < t < e - 0.02:
            first, second = (e, s) if out else (s, e)
            for edge in (first, second):
                if abs(edge - t) <= WORD_SNAP_S and lo <= edge <= hi:
                    return round(edge, 3)
            return t
    return t


def was_said(o: Offered, text: str, a: float, b: float) -> bool:
    """The caption's words, in order, among the words heard in this clip
    between a and b (half a second's grace either side)."""
    need = _letters(text)
    have = "".join(_letters(w.get("t", "")) for w in _words(o) if float(w["e"]) >= a - 0.5 and float(w["s"]) <= b + 0.5)
    return bool(need) and need in have


def plan_from(answer: dict, items: list[Offered], fmt: str = "tall", seconds: float = 60.0):
    """Check the answer against what was filmed and make the plan.
    -> (plan, chapters, video title, report). Every shot keeps the seconds
    the model named, unless they aren't there: then it is held to what was
    filmed or taken out, and `report` counts each kind so the creator is
    told. Raises story.StoryError when nothing is left."""
    # an older answer's music was one word; now it is a plan (intent.py)
    song = answer.get("music") if isinstance(answer.get("music"), dict) else {"feel": answer.get("music")}
    feel = str(song.get("feel"))
    rep = {"clips": len(items), "shots": 0, "sequences": 0, "unknown": 0, "invented": 0, "held": 0, "repeat": 0,
           "alike": 0, "tiny": 0, "off_word": 0, "unsaid": 0, "joins_refused": 0, "heard": [], "mutes": [],
           "joins": [], "why": [], "changes": [], "music": FEELS.get(feel, None),
           "opening": " ".join(str(answer.get("opening") or "").split())[:200],
           "ending": " ".join(str(answer.get("ending") or "").split())[:200],
           "removed": " ".join(str(answer.get("removed") or "").split())[:200]}
    by_n = {o.n: o for o in items}
    taken: dict[str, list[tuple[float, float]]] = {}      # clip id -> windows already in the cut
    uses: dict[str, int] = {}                             # detected shot id -> times used
    seen: list[sb.Shot] = []
    sessions, chapters, names = [], [], []
    number, kept, scenes, spoken = 0, {}, [], []          # the answer counts its shots from 1; the ones that stayed, by that number

    def changed(what: str, o: Offered, why: str, was, now=None) -> None:
        rep["changes"].append({"what": what, "clip": o.rec.get("name") or f"C{o.n}", "was": [round(x, 2) for x in was],
                               **({"now": [round(x, 2) for x in now]} if now else {}), "why": why})
    prev: tuple[sel.Pick, Offered] | None = None
    for seq in (answer.get("sequences") or [])[:MAX_SEQUENCES]:
        if not isinstance(seq, dict):
            continue
        i = len(sessions)
        picks: list[sel.Pick] = []
        lines: list[str] = []
        for sh in seq.get("shots") or []:
            number += 1
            if not isinstance(sh, dict):
                continue
            o = by_n.get(sh.get("clip")) if isinstance(sh.get("clip"), int) else None
            if o is None:
                rep["unknown"] += 1
                continue
            a, b = _num(sh.get("in")), _num(sh.get("out"))
            if a is None or b is None or b <= a or a >= o.duration - 0.05 or b <= 0.05:
                rep["invented"] += 1           # seconds that were never filmed, or no length at all
                changed("left out", o, "those seconds were never filmed", (a or 0.0, b or 0.0))
                continue
            mid = min(max((a + b) / 2, 0.0), o.duration)
            src = min(o.shots, key=lambda s: 0.0 if s.start <= mid <= s.end else min(abs(mid - s.start), abs(mid - s.end)))
            lo, hi = src.start, min(src.end, o.duration)
            a2, b2 = max(a, lo), min(b, hi)
            asked = (a, b)
            if b2 - a2 < 0.05:
                rep["invented"] += 1
                changed("left out", o, "those seconds were never filmed", asked)
                continue
            if a2 > a + 0.05 or b2 < b - 0.05:
                rep["held"] += 1               # ran past the end of the clip (or over a cut in the file)
                changed("seconds changed", o, "it ran past what was filmed", asked, (a2, b2))
            a, b = a2, b2
            if o.said:
                wa, wb = off_word(o, a, lo, hi, out=False), off_word(o, b, lo, hi, out=True)
                if wb - wa >= MIN_S and (wa != a or wb != b):
                    rep["off_word"] += 1
                    changed("seconds changed", o, "the cut was inside a word", (a, b), (wa, wb))
                    a, b = wa, wb
            if b - a < MIN_S:
                b = min(hi, a + MIN_S)
                a = max(lo, b - MIN_S)
                if b - a < MIN_S - 1e-6:
                    rep["tiny"] += 1
                    changed("left out", o, "too short to see", asked)
                    continue
            cid = src.clip_id
            if any(min(b, y) - max(a, x) > OVERLAP_S for x, y in taken.get(cid, [])):
                rep["repeat"] += 1
                changed("left out", o, "those seconds are already in the video", asked)
                continue
            if sh.get("purpose") != "callback" and seq.get("link") != "callback" and any(sel.same_view(src, s) for s in seen):
                rep["alike"] += 1              # sarah's rule: never the same picture twice in an edit, unless it returns on purpose
                changed("left out", o, "it shows a picture already in the video", asked)
                continue
            taken.setdefault(cid, []).append((a, b))
            seen.append(src)
            k = uses.get(src.id, 0)
            uses[src.id] = k + 1
            base = sb.parse_when(o.rec.get("capture_time"))
            shot = dataclasses.replace(src, id=src.id if k == 0 else f"{src.id}~e{k}",
                                       when=(base + timedelta(seconds=a)) if base else src.when)
            why = " ".join(str(sh.get("why") or "").split())[:120]
            sound = sh.get("sound") if sh.get("sound") in ("up", "under", "mute") else "under"
            p = sel.Pick(shot, "hero" if sound == "up" else "filler", round(a, 3), round(b, 3),
                         float(src.worth if src.worth is not None else src.quality), why, i, fixed=True)
            p.intent = intent.shot(a, b, why=why, purpose=sh.get("purpose"), moments=sh.get("moments"), shortest=sh.get("shortest"),
                                   longest=sh.get("longest"), sound={"up": "keep"}.get(sound, sound),
                                   words="none" if sh.get("bare") is True else None)
            picks.append(p)
            kept[number] = shot.id
            if sound == "up":
                rep["heard"].append(shot.id)
            elif sound == "mute":
                rep["mutes"].append(shot.id)
            join = sh.get("join")
            if join in ("hard", "lead", "trail") and prev is not None:
                if join == "hard":
                    rep["joins"].append((prev[0].shot.id, "cut"))
                elif prev[1].stop == o.stop:
                    rep["joins"].append((prev[0].shot.id, "carry_in" if join == "lead" else "carry_out"))
                else:
                    rep["joins_refused"] += 1  # one place's sound under another place's picture
            line = story.line_of(sh.get("caption"))
            if line and sh.get("said") is True and not was_said(o, line, a, b):
                rep["unsaid"] += 1
                line = ""
            elif line and sh.get("said") is True:
                spoken.append(line)
            lines.append(line)
            rep["why"].append({"shot": shot.id, "clip": o.n, "in": round(a, 2), "out": round(b, 2), "why": why})
            prev = (p, o)
        if not picks:
            continue
        sessions.append(picks)
        scenes.append(intent.scene(purpose=seq.get("idea"), link=seq.get("link"), feeling=seq.get("feeling"),
                                   pace=seq.get("pace"), sound=seq.get("heard")))
        title = " ".join(str(seq.get("title") or "").split())[:40]
        sub = story.line_of(seq.get("subtitle")) if title else ""
        when = story.time_of(picks[0].shot) if title and seq.get("clock") is True else ""
        name = " ".join(str(seq.get("name") or "").split())[:40] or title or f"Part {i + 1}"
        names.append(name)
        # under a title the caption waits for it to go (story.heading_ops), or is dropped there if its shot is over by then
        captions = [{"shot": p.shot.id, "text": t} for p, t in zip(picks, lines) if t and t.lower() != sub.lower()]
        chapters.append({"title": title, "subtitle": " · ".join(x for x in (when, sub) if x), "name": name,
                         "idea": " ".join(str(seq.get("idea") or "").split())[:160],
                         "look": story.HEADING_LOOK, "captions": captions, "editor": True})
    if not sessions:
        raise story.StoryError("the plan kept no moments that are in your files")
    plan = sel.Plan(hook=[], sessions=sessions, titles=names)
    on = sorted(kept)

    def at(n, side: int):
        """The shot the answer numbered `n`, else the nearest one still in, after it (1) or before it (-1)."""
        n = n if isinstance(n, int) and n > 0 else 0
        near = [k for k in on if (k >= n if side > 0 else k <= n)]
        return kept[near[0] if side > 0 else near[-1]] if n and near else None
    enters, leaves = at(song.get("enters"), 1), at(song.get("leaves"), -1)
    plan.intent = {"scenes": scenes, "spoken": spoken, "video": intent.video(
        "model", premise=answer.get("premise"), manner=answer.get("manner"), progression=answer.get("progression"),
        # a reason given for a shot that had to be left out is not a reason for the one that took its place
        opening=rep["opening"] if on and on[0] == 1 else "", ending=rep["ending"] if on and on[-1] == number else "",
        visual={"mood": answer.get("mood"), "cuts": answer.get("cuts")}, words=answer.get("words"),
        music={"feel": feel, "like": song.get("like"), "enters": enters if enters != kept[on[0]] else None,
               "leaves": leaves if leaves != kept[on[-1]] else None, "level": song.get("level"),
               "out": [kept[n] for n in song.get("out") or [] if n in kept]})}
    rep["shots"], rep["sequences"] = len(plan.picks), len(sessions)
    rep["seconds"] = round(plan.duration, 1)
    rep["over"] = plan.duration > limit_for(fmt, seconds) + 0.5
    plan.notes.append(f"Cut as {len(sessions)} sequences, {len(plan.picks)} shots, from {len(items)} clips read second by second.")
    return plan, chapters, " ".join(str(answer.get("video_title") or "").split())[:50], rep


def nudge(p: sel.Pick, unit: float) -> None:
    """The beat fit for a shot whose window is the editor's: the out point
    moves onto the grid only when it is already within BEAT_NUDGE_S of it,
    and only inside what was filmed. Nothing else about the window changes."""
    if unit <= 0:
        return
    want = round(p.duration / unit) * unit
    it = p.intent or {}
    flex = it.get("flex") or {}
    if any(m["to"] > p.start + want + 0.005 for m in it.get("moments") or []) \
            or want < flex.get("min", 0.0) - 0.005 or want > flex.get("max", want) + 0.005:
        return          # the beat doesn't cut into a moment, nor past the lengths the plan gave it
    if want >= MIN_S and abs(want - p.duration) <= BEAT_NUDGE_S and p.start + want <= p.shot.end + 1e-3:
        p.end = round(p.start + want, 3)


def extra_ops(rep: dict) -> list[dict]:
    """What the answer asked of the sound, as board ops on the Make turn:
    a shot silenced, and how the sound crosses the cuts it named."""
    out = [{"op": "set_shot", "shot": k, "mute": True} for k in rep.get("mutes") or []]
    out += [{"op": "set_join", "shot": k, "sound": s} for k, s in rep.get("joins") or []]
    return out


def say(rep: dict) -> str:
    """What was checked, in plain words, for the Make reply."""
    def n(k: str, one: str, many: str) -> str | None:
        v = rep.get(k) or 0
        return None if not v else (one if v == 1 else many.format(n=v))
    fixes = [x for x in (
        n("unknown", "one shot named a clip it wasn't given and was left out", "{n} shots named clips it wasn't given and were left out"),
        n("invented", "one shot named seconds that were never filmed and was left out", "{n} shots named seconds that were never filmed and were left out"),
        n("held", "one shot ran past what was filmed and was held to it", "{n} shots ran past what was filmed and were held to it"),
        n("repeat", "one shot used seconds already in the video and was left out", "{n} shots used seconds already in the video and were left out"),
        n("alike", "one shot showed a picture already in the video and was left out", "{n} shots showed pictures already in the video and were left out"),
        n("tiny", "one shot was too short to see and was left out", "{n} shots were too short to see and were left out"),
        n("off_word", "one cut was moved off the middle of a word", "{n} cuts were moved off the middle of a word"),
        n("unsaid", "one caption quoted words nobody said and was taken off", "{n} captions quoted words nobody said and were taken off"),
        n("joins_refused", "one sound was not carried between two different places", "{n} sounds were not carried between two different places"),
    ) if x]
    read = (f"It read {rep['clips']} clips second by second: {rep.get('frames', 0)} frames, the picture and the sound"
            + (f", and the words said in {rep['said_clips']}" if rep.get("said_clips") else "") + ".")
    checked = ("Checked against your files: " + "; ".join(fixes) + "." if fixes
               else "Every second it named is in your files.")
    over = (f" It runs {rep['seconds']:.0f} s, longer than asked; Length shortens it." if rep.get("over") else "")
    return f"{read} {checked}{over}"


# --------------------------------------------------------------------------
# the call
# --------------------------------------------------------------------------

def plan(clips: dict[str, dict], cut, fmt: str, seconds: float, about: str, post=None,
         taste: str = "", phrasing: list[str] | None = None):
    """-> (plan, chapters, video title, usage); usage["editor"] is the
    report. Raises story.StoryError / oai.OAIError (with the usage a failed
    answer still cost)."""
    items, hidden = offered(clips, cut)
    if len(items) < 2:
        raise story.StoryError("too few clips to cut a story from")
    said_clips = hear(items, about)
    frames = read_frames(items)
    answer, usage = oai.ask_json(system(taste), content(items, fmt, seconds, about, phrasing, hidden),
                                 SCHEMA, "editor_cut", max_tokens=16000, post=post)
    try:
        p, chapters, title, rep = plan_from(answer, items, fmt, seconds)
    except story.StoryError as e:
        e.usage = usage     # a useless answer was still paid for
        raise
    rep.update(frames=frames, said_clips=said_clips, hidden=hidden)
    usage["editor"] = rep
    return p, chapters, title, usage
