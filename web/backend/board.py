"""The working storyboard, and the operations that edit it.

The rule this module exists for: a conversation *edits* a storyboard, it
never regenerates one. "The opening is too slow" changes the opening and
leaves everything else exactly where the creator put it. Regenerating loses
their edits and makes the tool feel random.

So the storyboard is a pure function of a turn log: each turn is a list of
operations, applied in order by deterministic code. Undoing any turn --
not just the last -- is replaying the log without it. An operation that no
longer makes sense after an undo (it touched a beat that turn created) is
skipped and reported, never guessed at.

Operations reference beats and shots by stable id. Anything decided at
apply time (which shelf shot replaces another, what a proposal looked like
when it was chosen) is written back into the recorded op, so replay is
exact even after the proposals or the shelf change.
"""

from __future__ import annotations

import copy
import os
import time
from dataclasses import dataclass, field

import numpy as np

from . import intent, overlays as ov
from . import perf
from . import restyle
from . import storyboard as sb

# Pace. Trimming keeps each shot centred on its best frame, so a tighter
# section loses handling and dead air before it loses the moment.
PACE = {("tighter", "a_little"): 0.75, ("tighter", "a_lot"): 0.5,
        ("looser", "a_little"): 1.33, ("looser", "a_lot"): 2.0}
MIN_SHOT_S = 1.5

# What the chat model may emit.
LLM_OPS = ("choose_option", "move_beat", "drop_beat", "drop_shot", "swap_shot",
           "add_shot", "move_shot", "retitle_beat", "set_pace", "open_with", "end_with",
           "add_overlay", "edit_overlay", "drop_overlay", "set_join", "set_look")
# Plus the precise timeline edits, which come from the keyboard, never from
# a sentence: cut at a point, trim an edge to a point, remove a range.
OPS = LLM_OPS + ("split", "trim", "drop_range", "overlay_style", "apply_style", "set_music", "set_transition")
# How the sound crosses a cut (audiomix.py): hard, carried out (L), carried in (J).
JOIN_SOUNDS = ("cut", "carry_out", "carry_in", "default")
# What set_music may record about the bed under the edit (export and preview mix it the same).
MUSIC_KEYS = ("track", "in", "gain", "original", "level", "fade_in", "fade_out", "duck", "sfx", "guide", "volume", "grid")
# grid: the track's own {bpm, phase} (track seconds), so a song shorter than the
# video is carried on by whole bars (audiomix.extend), preview and export alike
# volume: the music's own Volume slider, on top of the level it was placed at (1 = as placed, up to 2)
MUSIC_VOLUME_MAX = 2.0
# Words on screen (overlays.py): same log, same undo, but they never touch a shot.
OVERLAY_OPS = ("add_overlay", "edit_overlay", "drop_overlay", "overlay_style")
# A shot's own sound taken off onto its own strip under the picture (the
# "extract audio" every editor has): then it can be moved, made louder or
# quieter, muted or deleted on its own. From the timeline, never chat.
# A voiceover (mic.py): the creator's own voice recorded over the playing
# edit, on its own strip like the extracted ones, changed and deleted the same
# way (edit_audio / drop_audio). From the Record button, never chat.
# add_audio: a sound file of the creator's own (their voiceover) on a strip of
# its own; `role: "voice"` makes the music duck under it (audiomix).
SOUND_OPS = ("extract_audio", "edit_audio", "drop_audio", "add_voice", "add_audio", "split_audio")
OPS = OPS + SOUND_OPS
# An empty space (a voiceover line nothing matched) filled by hand from
# Media: the shot takes the gap's seconds, so the voice's timing holds.
OPS = OPS + ("fill_gap",)
# Graphic animations drawn over the footage (graphics.py): same log, same
# undo, anchored like captions. From the Graphic animations tab, never chat.
GRAPHIC_OPS = ("add_graphic", "edit_graphic", "drop_graphic")
OPS = OPS + GRAPHIC_OPS
# The storyboard as the place the creator and the app share (the Story
# Director brief, section 9): a scene can be locked, cut in two at a shot, or
# joined to the one after it. From the Scenes view, never chat.
SCENE_OPS = ("lock_scene", "split_beat", "merge_beats")
OPS = OPS + SCENE_OPS
# A scene brought across from another version of the same video (versions.py):
# the part as it stands there, its shots with their trims and settings, in
# place of this edit's part of the same id (or as a new part). From the
# versions panel, never chat.
OPS = OPS + ("put_scene",)
AUDIO_GAIN_MAX = 2.0   # 200%: louder than filmed, short of distorting most phone sound
# The everyday shot fixes every editor has, on the shot itself: speed (slow
# motion, fast forward), its own volume or mute, a quarter turn for a clip
# filmed sideways, and filling the frame (crop the edges) instead of bars.
# From the shot menu, never chat. Kept on the entry, so a cut keeps them.
OPS = OPS + ("set_shot",)
# The clip tools every editor has next to Split: Duplicate (the shot again,
# right after itself), Freeze frame (hold the frame under the playhead, like
# CapCut's Freeze), and Reverse (a set_shot field: the shot plays backwards).
OPS = OPS + ("duplicate_shot", "freeze_frame")
# A mood: the video's one look leaned a little for the whole video, a part or
# a shot (moods.py). From the Adjust tab or a note said while watching.
OPS = OPS + ("set_mood",)
# Markers on the timeline (Premiere's M, CapCut's marker): a named moment in
# the edit, for coming back to and for the playhead to stick to. Edit time,
# not tied to a shot (a sequence marker): moving shots leaves them where they
# are. From the timeline, never chat.
MARKER_OPS = ("add_marker", "edit_marker", "drop_marker")
OPS = OPS + MARKER_OPS
FREEZE_S = 3.0        # a freeze frame's length when none is asked for (CapCut's default)
FREEZE_MAX = 30.0
SPEEDS = (0.25, 4.0)           # the slowest and fastest a shot may play
SHOT_FX = ("speed", "gain", "mute", "rotate", "fill", "mirror", "fade_in", "fade_out",
           "punch", "effect", "effect_amount", "reverse", "aim", "backdrop",
           # the Adjust tab's three sliders (tone.py) and Stabilise (stable.py)
           "brightness", "contrast", "saturation", "stabilize",
           # position, size and angle of the picture in the frame (CapCut's Transform, Premiere's Motion)
           "transform")
# backdrop: "blur" = the whole picture over a blurred, enlarged copy of itself, where filling the frame
# would cut a face off (Make, aim.cuts_face); no bars, nothing cut. None = bars, as before.
# aim: where a filled shot's crop centres, [x, y] as shares of its turned picture (aim.py); None = the middle.
# Set by Make for shots filmed the other way to the frame, so the crop keeps the people (preview and export alike).
PUNCH_MAX = 0.25     # a push into (or out of) the frame over the shot, as a share of its size
# effect: one of effects.KINDS (Shake, Glitch, VHS...), picked in the Effects tab
FX_PLAIN = {"transform": None, "aim": None, "backdrop": None, "speed": 1.0, "gain": 1.0, "mute": False, "rotate": 0, "fill": False, "mirror": False,
            "fade_in": 0.0, "fade_out": 0.0, "punch": 0.0, "effect": None, "effect_amount": 1.0,
            "reverse": False, "brightness": 0.0, "contrast": 0.0, "saturation": 0.0, "stabilize": 0.0}
FADE_MAX = 5.0   # a shot's own sound fading in or out, seconds
# tone: a shot's brightness and colour cast brought toward the rest of its scene
# (match.py): {"p", "r", "b"}, set only by "Match my clips" on her yes, or taken
# off by hand. Not one of SHOT_FX: it belongs to this footage in this scene, so
# it is never copied to another shot or saved as a setting.

FRAME = 1 / 30  # sequence frame; the smallest piece a cut or trim may leave


# A storyboard entry is {"id": source shot, "start", "end"} in source seconds,
# optionally with "key" when one source shot appears more than once (after a
# cut). A gap is {"key", "id": None, "gap": True, "start": 0, "end": length}:
# same duration arithmetic, nothing to show.
def key(e: dict) -> str:
    return e.get("key") or e["id"]


TEASER_BEAT = "rt"   # a made vlog's "Coming up" part (make.teaser); its entries carry `teaser: True`


def opening_s(board: dict) -> float | None:
    """Where a made video's opening ends -- the music's drop goes there: a
    teaser part, else the first shot. None on an empty board."""
    beats = board.get("beats") or []
    if beats and beats[0].get("id") == TEASER_BEAT:
        return sum(seq_dur(e) for e in beats[0]["shots"])
    return next((seq_dur(e) for bt in beats for e in bt["shots"] if not e.get("gap")), None)


def seq_dur(e: dict) -> float:
    """How long an entry lasts in the edit: its source seconds at its speed."""
    return (e["end"] - e["start"]) / float(e.get("speed") or 1.0)


def is_freeze(e: dict) -> bool:
    """A held frame (freeze_frame): it shows `start` for end - start seconds.
    Its span is kept as long as it lasts so every sum over the edit stays
    plain arithmetic; only the player, export and mixer read it as one frame."""
    return bool(e.get("freeze"))


def is_gap(e: dict) -> bool:
    return bool(e.get("gap"))


def _gap(k: str, dur: float) -> dict:
    return {"key": k, "id": None, "gap": True, "start": 0.0, "end": round(dur, 3)}


class OpError(Exception):
    pass


class LockError(OpError):
    """The op would have changed a scene the creator locked."""

    def __init__(self, title: str, part: str | None = None, whole: str | None = None) -> None:
        super().__init__(locked_note(title, part, whole))
        self.scene, self.part = title, part


# --------------------------------------------------------------------------
# locked scenes
# --------------------------------------------------------------------------
#
# Why a lock exists in editing terms: once a scene is right, the creator
# stops looking at it. Every later edit that isn't her own hand -- a chat
# answer, the Length slider, Smoother cuts, a new song's beat, the repeat
# check, a whole new Make -- has to leave it exactly as she left it, or she
# has to re-check the whole video after every change and the tool reads as
# random. So the lock is enforced here, where every op lands, not in each
# feature: an op that would change a locked scene is refused and reported.
#
# What a lock holds is the whole scene as she approved it, in the parts a
# viewer would notice (LOCK_PARTS): its shots and cuts, her voice over it,
# its sound, its colour, its words, its graphics, its effects and
# transitions. That is the default (integration, 2026-11-30: "default to
# preserving the complete approved creative result"); until then a lock held
# only the shots and the words, and an every-shot effect, a colour match or a
# new caption style went straight through it. A lock can be made narrower on
# purpose (`lock_scene {keep: [...]}`: "only its shots and words").
#
# The look, the caption style, a borrowed style, one transition for every
# cut and the music are one per video, so no op can change them for the
# rest and leave a locked scene out. An AI's turn (a chat answer, its check
# of its own edit) may not change them while a scene holds the part they
# touch (WHOLE): it is refused and says why. The creator's own hand may --
# picking a look or a song is her saying so for the whole video -- and so
# may the turn that makes a new video, whose own dress goes on.
# `over_lock` on an op is the creator's own yes to a hand edit ("this scene
# is locked, change it anyway?"); it is recorded, so replay is exact.

LOCK_PARTS = ("cuts", "voice", "sound", "colour", "type", "art", "motion")
LOCK_NAMES = {"cuts": "its shots and cuts", "voice": "your voice over it", "sound": "its sound", "colour": "its colour",
              "type": "its words", "art": "its graphics", "motion": "its effects and transitions"}
# which part each field of a shot belongs to
LOCK_ENTRY = ("id", "start", "end", "speed", "reverse", "freeze", "gap")
ENTRY_PARTS = {"cuts": LOCK_ENTRY + ("rotate", "fill", "mirror", "aim", "backdrop", "stabilize"),
               "sound": ("gain", "mute", "fade_in", "fade_out"),
               "colour": ("brightness", "contrast", "saturation", "tone", "mood"),
               "motion": ("effect", "effect_amount", "punch")}
# whole-video ops, and the parts of a locked scene each would change
WHOLE = {"set_look": ("colour", "type", "motion"), "overlay_style": ("type",), "apply_style": ("colour", "motion"),
         "set_music": ("sound",), "set_transition": ("motion",), "set_mood": ("colour",)}
WHOLE_NAMES = {"set_look": "the look", "overlay_style": "the caption style", "apply_style": "a borrowed style",
               "set_music": "the music", "set_transition": "one transition for every cut",
               "set_mood": "the mood of the whole video"}


def locked(board: dict | None) -> list[str]:
    """Ids of the locked parts that are still on the board."""
    have = {bt["id"] for bt in (board or {}).get("beats", [])}
    return [i for i in (board or {}).get("locked") or [] if i in have]


def locked_keys(board: dict | None) -> set[str]:
    """Entry keys inside locked parts: what a feature should plan around."""
    lk = set(locked(board))
    return {key(e) for bt in (board or {}).get("beats", []) if bt["id"] in lk for e in bt["shots"]}


def lock_parts(board: dict | None, bid: str) -> tuple[str, ...]:
    """What the lock on one part holds: everything, unless she narrowed it."""
    got = ((board or {}).get("lock_parts") or {}).get(bid)
    return tuple(p for p in LOCK_PARTS if p in got) if got else LOCK_PARTS


def _lock_sig(board: dict, bid: str) -> dict | None:
    """What the lock holds for one part, by part: the name and shots in
    order with their trims and timing; each shot's sound, colour and effect;
    the words and graphics that hang off it; how its cuts are joined; the
    sound taken off its shots and her voice over it, by where they sit in
    the scene (not in the video: a scene that moves keeps what is over it)."""
    bt = next((x for x in board.get("beats", []) if x["id"] == bid), None)
    if bt is None:
        return None
    keys = {key(e) for e in bt["shots"]}
    t0 = next((t for b_, i, t in _flat(board) if b_ is bt), 0.0)
    t1 = t0 + sum(seq_dur(e) for e in bt["shots"])

    def mine(o: dict) -> bool:
        a = o.get("anchor") or {}
        return (a.get("to") == "beat" and a.get("id") == bid) or (a.get("to") == "shot" and a.get("id") in keys)

    def over(x: dict) -> bool:
        return t0 - 1e-3 <= float(x.get("at") or 0.0) < t1 - 1e-3

    def held(d: dict, drop: tuple = ()) -> list:
        return sorted((k, repr(v)) for k, v in d.items() if k not in drop and v is not None)

    snd = board.get("sound") or {}
    sig: dict = {p: [(key(e),) + tuple(repr(e.get(f)) for f in fs) for e in bt["shots"]] for p, fs in ENTRY_PARTS.items()}
    sig["cuts"] = [bt.get("title"), sig["cuts"]]
    # the part's own lean of the look (moods.py) is its colour too; the whole video's lean is one
    # per video, so it is held the way the look is (WHOLE), not here
    sig["colour"] = [repr(bt.get("mood")), sig["colour"]]
    words = [held(o, ("id", "unsure")) for o in board.get("overlays") or [] if mine(o)]
    sig["type"] = sorted(words)
    sig["art"] = sorted(held(g, ("id",)) for g in board.get("graphics") or [] if mine(g))
    sig["motion"] = [sig["motion"], sorted((k, repr(v)) for k, v in (board.get("picture_joins") or {}).items() if k in keys)]
    place = lambda x: [("at", round(float(x["at"]) - t0, 2))] + held(x, ("id", "at"))   # noqa: E731
    sig["sound"] = [sig["sound"], sorted((k, repr(v)) for k, v in (board.get("joins") or {}).items() if k in keys),
                    sorted(k for k in snd.get("off") or [] if k in keys),
                    sorted(place(x) for x in snd.get("strips") or [] if x.get("role") != "voice" and (x.get("from") in keys or over(x)))]
    sig["voice"] = sorted(place(x) for x in (snd.get("voice") or []) + [y for y in snd.get("strips") or [] if y.get("role") == "voice"]
                          if over(x))
    return sig


def lock_hurt(before: dict | None, after: dict | None) -> tuple[str, str | None] | None:
    """(the title of a locked scene `after` no longer holds as `before` had
    it, which part of it changed) -- changed, gone, unlocked, or out of order
    among the locked -- else None."""
    ids = locked(before)
    if not ids:
        return None
    title = {bt["id"]: bt.get("title") or "that scene" for bt in before["beats"]}
    still = set((after or {}).get("locked") or [])
    for i in ids:
        if after is None or i not in still:
            return title[i], None
        a, z = _lock_sig(before, i), _lock_sig(after, i)
        if z is None:
            return title[i], None
        for p in lock_parts(before, i):
            if a[p] != z[p]:
                return title[i], p
    order = [bt["id"] for bt in after["beats"] if bt["id"] in ids]
    was = [bt["id"] for bt in before["beats"] if bt["id"] in ids]
    if order != was:
        return title[next(i for i, j in zip(was, order) if i != j)], None
    return None


def lock_broken(before: dict | None, after: dict | None) -> str | None:
    """The title of a locked scene `after` no longer holds as `before` had it, else None."""
    hurt = lock_hurt(before, after)
    return hurt[0] if hurt else None


def locked_note(title: str, part: str | None = None, whole: str | None = None) -> str:
    if whole:
        # a whole-video change can't leave one scene out
        return (f"that scene is locked (“{title}” stays as you left it, and {whole} is one for the whole video: "
                "unlock it under Scenes, or lock only its shots and words)")
    return f"that scene is locked (“{title}” stays as you left it{': ' + LOCK_NAMES[part] if part in LOCK_NAMES else ''})"


# --------------------------------------------------------------------------
# catalogue: every shot on the shelf, with what the ops need to know
# --------------------------------------------------------------------------

@dataclass
class Catalog:
    shots: dict[str, sb.Shot]
    best_t: dict[str, float]

    @classmethod
    def from_clips(cls, clips: list[dict]) -> "Catalog":
        shots = {s.id: s for s in sb.shots_from_clips(clips)}
        best = {f"{c['id']}:{s['index']}": s["best_t"] for c in clips for s in c["shots"]}
        return cls(shots, best)

    def get(self, sid: str) -> sb.Shot:
        if sid not in self.shots:
            raise OpError(f"no shot {sid} on the shelf")
        return self.shots[sid]


def board_from_option(option: dict) -> dict:
    prefix = option["key"][0]
    return {
        "option": option["key"],
        "name": option["name"],
        "structure": option["summary"],
        "beats": [{
            "id": f"{prefix}{i + 1}",
            "title": b["title"],
            "detail": b["detail"],
            **({"line": b["line"]} if b.get("line") else {}),
            # a voiceover line nothing shows stays a gap of its length
            "shots": [_gap(s["key"], s["end"] - s["start"]) if s.get("gap")
                      else {"id": s["id"], "start": s["start"], "end": s["end"]} for s in b["shots"]],
        } for i, b in enumerate(option["beats"])],
    }


# --------------------------------------------------------------------------
# lookups
# --------------------------------------------------------------------------

def _beat(board: dict, bid: str | None) -> dict:
    for b in board["beats"]:
        if b["id"] == bid:
            return b
    raise OpError(f"no beat {bid}")


def _where(board: dict, sid: str | None) -> tuple[dict, int]:
    for b in board["beats"]:
        for i, s in enumerate(b["shots"]):
            if key(s) == sid:
                return b, i
    raise OpError(f"shot {sid} is not in the storyboard")


def _on_board(board: dict) -> set[str]:
    return {s["id"] for b in board["beats"] for s in b["shots"] if s["id"]}


def _keys(board: dict) -> set[str]:
    return {key(s) for b in board["beats"] for s in b["shots"]}


def _fresh_key(board: dict, base: str) -> str:
    keys, k, n = _keys(board), base, 2
    while k in keys:
        k, n = f"{base}.{n}", n + 1
    return k


def _flat(board: dict) -> list[tuple[dict, int, float]]:
    """(beat, index, sequence start) for every entry, in playing order."""
    out, t = [], 0.0
    for b in board["beats"]:
        for i, s in enumerate(b["shots"]):
            out.append((b, i, t))
            t += seq_dur(s)
    return out


def seq_start(board: dict, k: str) -> float | None:
    for b, i, t in _flat(board):
        if key(b["shots"][i]) == k:
            return t
    return None


def _split(board: dict, k: str, at: float) -> str | None:
    """Cut entry `k` at source time `at`. Returns the second piece's key,
    or None when `at` is already an edge (nothing to cut)."""
    beat, i = _where(board, k)
    e = beat["shots"][i]
    if abs(at - e["start"]) < FRAME / 2 or abs(at - e["end"]) < FRAME / 2:
        return None
    if is_gap(e):
        raise OpError("a gap can't be cut — delete it instead")
    if not (e["start"] < at < e["end"]):
        raise OpError(f"{at:.2f}s is outside that shot ({e['start']:.2f}–{e['end']:.2f}s)")
    second = {"key": _fresh_key(board, f"{e['id']}~{int(round(at * 1000))}"), "id": e["id"],
              "start": round(at, 3), "end": e["end"],
              **{f: e[f] for f in SHOT_FX + ("tone", "mood") if f in e and f != "fade_in"}}     # its match and its own lean come along
    if is_freeze(e):
        # both halves hold the same frame; `at` only says how long each lasts
        second.update(freeze=True, start=e["start"], end=round(e["start"] + e["end"] - at, 3))
    elif e.get("reverse"):
        # played backwards, the later source plays first: the first piece
        # keeps [at, end], the second is [start, at]
        second.update(start=e["start"], end=round(at, 3))
        e["start"] = round(at, 3)
        e.pop("fade_out", None)
        beat["shots"].insert(i + 1, second)
        intent.on_split(e, second)
        _sound_follows(board, k, second["key"])
        return second["key"]
    e.pop("fade_out", None)   # the fade in stays at the start, the fade out goes with the end
    e["end"] = round(at, 3)
    beat["shots"].insert(i + 1, second)
    intent.on_split(e, second)      # each half keeps the moments that play in it
    _sound_follows(board, k, second["key"])
    return second["key"]


def _sound_follows(board: dict, k: str, new: str) -> None:
    off = (board.get("sound") or {}).get("off")
    if off is not None and k in off:
        off.append(new)   # its sound is on a strip: a copy or a cut doesn't bring it back


def play_offset(e: dict, at: float) -> float:
    """Seconds into the entry (at its speed) where source time `at` plays."""
    sp = float(e.get("speed") or 1.0)
    return ((e["end"] - at) if e.get("reverse") else (at - e["start"])) / sp


def _insert_at(beat: dict, entry: dict, op: dict) -> None:
    """Insert before `op.before` (a shot id) if given, after `op.after`, else
    at `op.to_index`, else at the end."""
    if op.get("after"):
        for i, s in enumerate(beat["shots"]):
            if key(s) == op["after"]:
                beat["shots"].insert(i + 1, entry)
                return
        raise OpError(f"shot {op['after']} is not in beat {beat['id']}")
    if op.get("before"):
        for i, s in enumerate(beat["shots"]):
            if key(s) == op["before"]:
                beat["shots"].insert(i, entry)
                return
        raise OpError(f"shot {op['before']} is not in beat {beat['id']}")
    k = op.get("to_index")
    k = len(beat["shots"]) if k is None else max(0, min(int(k), len(beat["shots"])))
    beat["shots"].insert(k, entry)


def _span(cat: Catalog, sid: str, dur: float) -> tuple[float, float]:
    """A window of `dur` seconds inside the shot, centred on its best frame."""
    s = cat.get(sid)
    dur = max(min(dur, s.end - s.start), min(MIN_SHOT_S, s.end - s.start))
    c = cat.best_t.get(sid, (s.start + s.end) / 2)
    a = min(max(s.start, c - dur / 2), s.end - dur)
    return round(a, 3), round(a + dur, 3)


def _shot_fx(b: dict, op: dict) -> None:
    """Speed, volume, mute, turn and fill on one shot. A value back at its
    default is removed, so an untouched shot stays a plain entry."""
    beat, i = _where(b, op.get("shot"))
    e = beat["shots"][i]
    if is_gap(e):
        raise OpError("an empty space has nothing to change")
    if not any(f in op for f in SHOT_FX + ("tone",)):
        raise OpError("nothing to change")
    if "tone" in op:
        from . import match
        tone = match.clean(op["tone"])
        if tone:
            e["tone"] = tone
        else:
            e.pop("tone", None)       # None, or a tone that changes nothing: the shot as filmed
    if "speed" in op:
        e["speed"] = round(max(SPEEDS[0], min(SPEEDS[1], float(op["speed"]))), 3)
    if "gain" in op:
        e["gain"] = round(max(0.0, min(AUDIO_GAIN_MAX, float(op["gain"]))), 3)
    if "mute" in op:
        e["mute"] = bool(op["mute"])
    if "rotate" in op:
        r = int(op["rotate"])
        if r % 90:
            raise OpError("a shot turns in quarter turns (0, 90, 180, 270)")
        e["rotate"] = r % 360
    if "fill" in op:
        e["fill"] = bool(op["fill"])
    if "mirror" in op:
        e["mirror"] = bool(op["mirror"])
    if "backdrop" in op:
        if op["backdrop"] not in (None, "blur"):
            raise OpError("a shot's backdrop is blur, or none")
        e["backdrop"] = op["backdrop"]
    if "aim" in op:
        a = op["aim"]
        if a is not None and not (isinstance(a, (list, tuple)) and len(a) == 2):
            raise OpError("aim is a point [x, y] in the picture, or nothing")
        e["aim"] = None if a is None else [round(min(1.0, max(0.0, float(v))), 4) for v in a]
    elif ("rotate" in op or "mirror" in op) and e.get("aim"):
        e["aim"] = None   # the point was found on the picture as it was turned; turned again, it's wrong
    if "transform" in op:
        e["transform"] = _transform(op["transform"])
    for f in ("fade_in", "fade_out"):
        if f in op:
            e[f] = round(max(0.0, min(FADE_MAX, float(op[f]))), 2)
    if "punch" in op:
        # the camera's push over the shot: + in, - out (export's zoompan; the player's scale)
        e["punch"] = round(max(-PUNCH_MAX, min(PUNCH_MAX, float(op["punch"]))), 3)
    if "effect" in op:
        from . import effects
        if op["effect"] is not None and op["effect"] not in effects.KINDS:
            raise OpError(f"no effect called {op['effect']!r}")
        e["effect"] = op["effect"]
        if not op["effect"]:
            e.pop("effect_amount", None)
    if "effect_amount" in op:
        from . import effects
        e["effect_amount"] = effects.clamp_amount(op["effect_amount"])
    if "reverse" in op:
        if is_freeze(e) and op["reverse"]:
            raise OpError("a held frame looks the same backwards")
        e["reverse"] = bool(op["reverse"])
    for f in ("brightness", "contrast", "saturation"):
        if f in op:
            from . import tone
            e[f] = tone.clamp(op[f])
    if "stabilize" in op:
        from . import stable
        if is_freeze(e) and op["stabilize"]:
            raise OpError("a held frame doesn't move, so there's nothing to steady")
        e["stabilize"] = stable.clamp(op["stabilize"])
    for f, plain in FX_PLAIN.items():
        if f in e and e[f] == plain:
            del e[f]


# Where a shot's picture sits in the frame (CapCut's Transform, Premiere's
# Motion): x / y move its centre by shares of the frame's width / height,
# scale sizes it against how it fits, angle turns it freely (degrees).
TRANSFORM = {"x": (-1.0, 1.0, 0.0), "y": (-1.0, 1.0, 0.0), "scale": (0.1, 4.0, 1.0), "angle": (-180.0, 180.0, 0.0)}


def _transform(t) -> dict | None:
    if t is None:
        return None
    if not isinstance(t, dict) or set(t) - set(TRANSFORM):
        raise OpError("a shot's position is x, y, scale and angle")
    out = {}
    for k, (lo, hi, plain) in TRANSFORM.items():
        v = round(min(hi, max(lo, float(t.get(k, plain)))), 4)
        if abs(v - plain) > 1e-4:
            out[k] = v
    return out or None


def _marker_op(b: dict, op: dict, new_id) -> None:
    """add_marker {at, name?}; edit_marker {marker, at?, name?}; drop_marker
    {marker}. Kept sorted by time; the id is written back onto the op so a
    replay makes the same marker."""
    ms = b.setdefault("markers", [])
    kind = op["op"]
    if kind == "add_marker":
        at = float(op.get("at", -1))
        if at < 0:
            raise OpError("a marker needs a time in the video")
        mid = op.get("id") or f"m{new_id()}"
        op["id"] = mid
        ms.append({"id": mid, "at": round(at, 3), "name": str(op.get("name") or "")[:60]})
    else:
        m = next((x for x in ms if x["id"] == op.get("marker")), None)
        if m is None:
            raise OpError("that marker isn't on the timeline any more")
        if kind == "drop_marker":
            ms.remove(m)
        else:
            if op.get("at") is not None:
                m["at"] = round(max(0.0, float(op["at"])), 3)
            if op.get("name") is not None:
                m["name"] = str(op["name"])[:60]
    ms.sort(key=lambda x: x["at"])
    if not ms:
        del b["markers"]


def _freeze(b: dict, op: dict) -> None:
    """Hold the frame at source time `at` of a shot for `dur` seconds, cut in
    where it plays (CapCut's Freeze). The held frame keeps the shot's turn,
    mirror, fill and colour, plays no sound, and is a shot of its own after that."""
    beat, i = _where(b, op.get("shot"))
    e = beat["shots"][i]
    if is_gap(e):
        raise OpError("an empty space has no frame to hold")
    if is_freeze(e):
        raise OpError("this is already a held frame — drag its end to make it longer")
    at = float(op.get("at", e["start"]))
    if not (e["start"] - FRAME / 2 <= at <= e["end"] + FRAME / 2):
        raise OpError(f"{at:.2f}s is outside that shot ({e['start']:.2f}–{e['end']:.2f}s)")
    off = play_offset(e, at)
    at = max(e["start"], min(at, e["end"] - FRAME))   # the last frame still has to be a frame
    dur = max(FRAME, min(FREEZE_MAX, float(op.get("dur") or FREEZE_S)))
    hold = {"key": op.get("key") or _fresh_key(b, f"{e['id']}#{int(round(at * 1000))}"), "id": e["id"],
            "start": round(at, 3), "end": round(at + dur, 3), "freeze": True,
            **{f: e[f] for f in ("rotate", "fill", "mirror", "brightness", "contrast", "saturation") if f in e}}
    op["key"], op["dur"] = hold["key"], round(dur, 3)
    if off < FRAME / 2:
        pos = i                               # at the moment it starts playing: before it
    elif off > seq_dur(e) - FRAME * 1.5:
        pos = i + 1                           # at its last frame: after it
    else:
        _split(b, key(e), at)
        pos = i + 1
    beat["shots"].insert(pos, hold)


def _transform_line(t: dict | None) -> str:
    if not t:
        return "Shot back in the middle of the frame, at its own size"
    bits = []
    if "scale" in t:
        bits.append(f"{round(t['scale'] * 100)}% of its size")
    if "x" in t or "y" in t:
        bits.append("moved " + " and ".join(w for w in (
            ("right" if t.get("x", 0) > 0 else "left") if t.get("x") else "",
            ("down" if t.get("y", 0) > 0 else "up") if t.get("y") else "") if w))
    if "angle" in t:
        bits.append(f"turned {t['angle']:g}°")
    return "Shot's picture " + ", ".join(bits)


def _tone_line(f: str, y: float) -> str:
    from . import tone
    return tone.describe(f, y)


def _effect_name(k) -> str:
    from . import effects
    return effects.describe(k)


MIN_STRIP_S = 0.1   # the shortest a sound strip may be cut to (seconds)


def _strip_src(x: dict) -> tuple[float, float]:
    """The seconds of its sound a strip plays: a recorded take keeps `skip`
    (where in the file it starts) and `dur`; the others `start` and `end`."""
    if "file" in x:
        s = float(x.get("skip") or 0.0)
        return s, s + float(x["dur"])
    return float(x["start"]), float(x["end"])


def _strip_set_src(x: dict, lo: float, hi: float) -> None:
    if "file" in x:
        x.setdefault("len", round(float(x.get("skip") or 0.0) + float(x["dur"]), 3))
        if lo > 1e-4:
            x["skip"] = round(lo, 3)
        else:
            x.pop("skip", None)
        x["dur"] = round(hi - lo, 3)
    else:
        x.setdefault("min", x["start"])
        x.setdefault("max", x["end"])
        x["start"], x["end"] = round(lo, 3), round(hi, 3)


def _strip_bounds(x: dict) -> tuple[float, float]:
    """How far a trim may open a strip back out: the sound it first had."""
    if "file" in x:
        return 0.0, float(x.get("len") or (float(x.get("skip") or 0.0) + float(x["dur"])))
    return float(x.get("min", x["start"])), float(x.get("max", x["end"]))


def _strip_span(x: dict) -> tuple[float, float]:
    """Where a strip sits in the edit (seconds)."""
    lo, hi = _strip_src(x)
    return float(x["at"]), float(x["at"]) + (hi - lo) / float(x.get("speed") or 1.0)


def _sound_op(b: dict, op: dict, kind: str, new_id) -> None:
    """Extracted sound. `sound.off` lists the entries whose own sound no
    longer plays under them; `sound.strips` is what was taken off, each at a
    place in the edit (sequence seconds), like an unlinked audio clip: it
    stays where it was put when shots before it change."""
    snd = b.setdefault("sound", {"off": [], "strips": []})
    if kind == "add_voice":
        # the board keeps the recording's name only; mic.path_of finds the file
        f = str(op.get("voice") or "")
        if not (8 <= len(f) <= 32 and all(ch in "0123456789abcdef" for ch in f)):
            raise OpError("no such recording")
        dur = float(op.get("dur") or 0.0)
        if dur <= 0:
            raise OpError("the recording is empty")
        sid = op.get("id") or new_id()
        op["id"] = sid
        snd.setdefault("voice", []).append({"id": sid, "file": f, "at": round(max(0.0, float(op.get("at") or 0.0)), 3),
                                            "dur": round(dur, 3), "gain": 1.0, "mute": False})
        return
    if kind == "add_audio":
        # The creator's own recording (a voiceover) on its own strip, from
        # the file: not cut out of any shot, so nothing goes silent.
        path = str(op.get("path") or "")
        if not path or not os.path.isfile(path):
            raise OpError("the recording isn't on this Mac any more")
        from . import hosted
        if hosted.on() and not hosted.owned(path):
            # on a hosted copy a strip may only be the person's own file, whoever wrote the op
            raise OpError("that recording isn't one of your files")
        dur = float(op.get("dur") or 0.0)
        if dur <= 0:
            raise OpError("that recording has no sound in it")
        sid = op.get("id") or new_id()
        op["id"] = sid
        # the file from its start, or the window of it a take still owns
        a = round(max(0.0, float(op.get("start") or 0.0)), 3)
        z = round(float(op["end"]), 3) if op.get("end") is not None else round(a + dur, 3)
        if z - a <= 0:
            raise OpError("that recording has no sound in it")
        strip = {"id": sid, "path": path, "name": str(op.get("name") or os.path.basename(path))[:80],
                 "start": a, "end": z, "at": round(max(0.0, float(op.get("at") or 0.0)), 3),
                 "gain": round(max(0.0, min(AUDIO_GAIN_MAX, float(op.get("gain", 1.0)))), 3), "mute": False}
        if op.get("role"):
            strip["role"] = str(op["role"])
        if op.get("source") in ("upload", "take", "talk"):
            strip["source"] = op["source"]     # which way this voice came in (narration.py)
        snd["strips"].append(strip)
        return
    if kind == "extract_audio":
        k = op.get("shot")
        beat, i = _where(b, k)
        e = beat["shots"][i]
        if is_gap(e) or is_freeze(e):
            raise OpError("an empty space has no sound to take off" if is_gap(e) else "a held frame has no sound")
        if k in snd["off"]:
            raise OpError("this shot's sound is already on its own strip")
        sid = op.get("id") or new_id()
        op["id"] = sid
        snd["off"].append(k)
        # The strip sounds as the shot did: its speed, volume and fades come
        # with it (a 4x shot's sound stays as long as the shot, not 4x longer).
        strip = {"id": sid, "shot": e["id"], "start": e["start"], "end": e["end"],
                 "at": round(seq_start(b, k), 3), "gain": 0.0 if e.get("mute") else float(e.get("gain", 1.0)),
                 "mute": False, "from": k}
        for f in ("speed", "fade_in", "fade_out"):
            if e.get(f):
                strip[f] = e[f]
        snd["strips"].append(strip)
        return
    voice = snd.get("voice") or []
    strip = next((x for x in snd["strips"] + voice if x["id"] == op.get("audio")), None)
    if strip is None:
        raise OpError(f"no sound strip {op.get('audio')!r}")
    if kind == "drop_audio":
        # Like any editor: deleting the strip leaves the shot silent. Undo brings it back.
        (voice if strip in voice else snd["strips"]).remove(strip)
        return
    if kind == "split_audio":
        # Split a sound strip at a moment of the edit (CapCut / Premiere's
        # razor on an audio clip): two strips, each its own seconds of the
        # same sound, at their places; the fades stay at the outer ends.
        at = float(op.get("at", -1))
        a0, a1 = _strip_span(strip)
        if not (a0 + MIN_STRIP_S <= at <= a1 - MIN_STRIP_S):
            raise OpError("put the playhead inside the sound strip, not at its ends")
        lo, hi = _strip_src(strip)
        cut = lo + (at - a0) * float(strip.get("speed") or 1.0)
        two = dict(strip)
        two["id"] = op.get("id2") or new_id()
        op["id2"] = two["id"]
        two["at"] = round(at, 3)
        _strip_set_src(strip, lo, cut)
        _strip_set_src(two, cut, hi)
        strip.pop("fade_out", None)
        two.pop("fade_in", None)
        lane = voice if strip in voice else snd["strips"]
        lane.insert(lane.index(strip) + 1, two)
        return
    if "from_at" in op or "to_at" in op:
        # Trim a strip's start or end by dragging it, in edit seconds: never
        # past the sound it was taken from (the shot's seconds, the file).
        sp = float(strip.get("speed") or 1.0)
        a0, a1 = _strip_span(strip)
        lo, hi = _strip_src(strip)
        bl, bh = _strip_bounds(strip)
        if op.get("from_at") is not None:
            want = float(op["from_at"])
            nlo = min(max(bl, lo + (want - a0) * sp), hi - MIN_STRIP_S * sp)
            strip["at"] = round(max(0.0, a0 + (nlo - lo) / sp), 3)
            lo = nlo
        if op.get("to_at") is not None:
            want = float(op["to_at"])
            hi = max(min(bh, hi + (want - a1) * sp), lo + MIN_STRIP_S * sp)
        _strip_set_src(strip, lo, hi)
    if "gain" in op:
        strip["gain"] = round(max(0.0, min(AUDIO_GAIN_MAX, float(op["gain"]))), 3)
    if "mute" in op:
        strip["mute"] = bool(op["mute"])
    if "at" in op:
        strip["at"] = round(max(0.0, float(op["at"])), 3)
    for f in ("fade_in", "fade_out"):
        if f in op:
            v = round(max(0.0, min(FADE_MAX, float(op[f]))), 2)
            if v:
                strip[f] = v
            else:
                strip.pop(f, None)


def _fill_gap(b: dict, op: dict, cat: Catalog) -> None:
    """An empty space takes a shot from Media: the shot's window of the gap's
    length (around its best moment) replaces the gap, so the part -- and the
    voiceover line it follows -- stays exactly as long. A shot shorter than
    the gap fills what it can and the rest stays empty, honestly."""
    beat, i = _where(b, op.get("gap"))
    g = beat["shots"][i]
    if not is_gap(g):
        raise OpError("only an empty space can be filled")
    sid = op.get("shot")
    if sid not in cat.shots:
        raise OpError(f"no shot {sid!r} on the shelf")
    s = cat.shots[sid]
    want = seq_dur(g)
    dur = min(want, s.end - s.start)
    best = cat.best_t.get(sid, (s.start + s.end) / 2)
    c = min(max(best, s.start), s.end)
    a = min(max(s.start, c - dur / 2), s.end - dur)
    entry = {"id": sid, "start": round(a, 3), "end": round(a + dur, 3)}
    if sid in _on_board(b):
        entry["key"] = _fresh_key(b, sid)
    op["key"] = key(entry)
    beat["shots"][i] = entry
    left = want - dur
    if left >= FRAME:
        beat["shots"].insert(i + 1, _gap(_fresh_key(b, g["key"]), left))


def _put_scene(b: dict, op: dict, cat: Catalog, new_id) -> None:
    """One part of another version's board, as it stands there. `scene` is
    that part whole (title, line, its entries with their windows and
    settings); `replace` names the part of this edit it takes the place of,
    else it goes in at `index`. The same seconds never play twice: a shot
    this edit shows elsewhere over seconds the scene brings is taken out
    there (a "Coming up" glimpse is left, it is a preview by design). Only
    the picture and its shots' settings come across; this edit's words,
    look and music are its own."""
    sc = op.get("scene")
    if not isinstance(sc, dict) or not isinstance(sc.get("shots"), list) or not sc["shots"]:
        raise OpError("that scene has no shots to bring")
    entries = []
    for e in sc["shots"]:
        e = copy.deepcopy(e)
        if not is_gap(e):
            cat.get(e.get("id"))    # a clip this video doesn't have is an error, never a guess
            if not float(e.get("end", 0)) - float(e.get("start", 0)) >= FRAME / 2:
                raise OpError("that scene has a shot with no length")
        entries.append(e)
    old = after = None
    if op.get("replace"):
        old = _beat(b, op["replace"])
        old["shots"] = []
    else:
        # the part it goes in front of, found before anything is taken out below
        k = max(0, min(int(op.get("index", len(b["beats"]))), len(b["beats"])))
        after = b["beats"][k] if k < len(b["beats"]) else None
    brought = [e for e in entries if not is_gap(e) and not e.get("teaser")]
    for bt in b["beats"]:
        bt["shots"] = [x for x in bt["shots"] if is_gap(x) or x.get("teaser") or not any(
            x["id"] == e["id"] and min(x["end"], e["end"]) - max(x["start"], e["start"]) > FRAME / 2 for e in brought)]
    taken = _keys(b)
    for e in entries:
        k = key(e)
        if k in taken:
            n = 2
            while f"{k}.{n}" in taken:
                n += 1
            e["key"] = k = f"{k}.{n}"
        taken.add(k)
    title = (sc.get("title") or "").strip() or "Scene"
    if old is not None:
        old.pop("intent", None)      # it is the other version's scene now, and means what it meant there
        if sc.get("intent"):
            old["intent"] = copy.deepcopy(sc["intent"])
        old.update({"title": title, "detail": sc.get("detail", ""), "shots": entries})
        if sc.get("line"):
            old["line"] = sc["line"]
        else:
            old.pop("line", None)
        return
    bid = sc.get("id") if sc.get("id") and sc["id"] not in {x["id"] for x in b["beats"]} else new_id()
    part = {"id": bid, "title": title, "detail": sc.get("detail", ""), "shots": entries}
    if sc.get("line"):
        part["line"] = sc["line"]
    if sc.get("intent"):
        part["intent"] = copy.deepcopy(sc["intent"])
    b["beats"].insert(b["beats"].index(after) if after is not None else len(b["beats"]), part)


def _prune(board: dict) -> None:
    board["beats"] = [b for b in board["beats"] if b["shots"]]


# --------------------------------------------------------------------------
# apply
# --------------------------------------------------------------------------

# What moves when the picture gets longer or shorter (2026-11-30). Words and
# graphics hang off a shot or a part, so they always move with it. A sound
# strip, a recorded voice and the music sit at a place in the edit and stay
# there (sarah, 2026-10-14: "unlinked, like CapCut") -- so after a trim, a
# speed change or a cut earlier on, they are over a different picture. That
# is never left unsaid (describe: "stayed where it was"). An op that carries
# `ripple` asks for the other behaviour, CapCut's linkage: every strip and
# voice rides with the shot it started over. The music never rides: moving
# it would change what is heard under everything before the edit too.
RIPPLE_OPS = ("drop_shot", "drop_beat", "drop_range", "trim", "set_shot", "set_pace", "add_shot", "move_shot",
              "move_beat", "swap_shot", "duplicate_shot", "freeze_frame", "fill_gap", "open_with", "end_with")


def _spans(board: dict | None) -> dict[str, tuple[float, float, float]]:
    """entry key -> (edit start, edit end, speed)."""
    return {key(b["shots"][i]): (t, t + seq_dur(b["shots"][i]), float(b["shots"][i].get("speed") or 1.0))
            for b, i, t in _flat(board or {"beats": []})}


def under_at(spans: dict[str, tuple[float, float, float]], at: float) -> str | None:
    """The entry playing at edit second `at`."""
    return next((k for k, (a, z, _) in spans.items() if a - 1e-6 <= at < z - 1e-6), None)


def ride(before: dict | None, after: dict | None) -> dict | None:
    """`after` with every sound strip and recorded voice moved to where the
    shot it started over now plays: as far into that shot as it was (in the
    shot's own seconds, so a speed change keeps it over the same moment). A
    strip whose shot is gone stays where it is. Works on a copy."""
    snd = (after or {}).get("sound") or {}
    if not before or not (snd.get("strips") or snd.get("voice")):
        return after
    was, now = _spans(before), _spans(after)
    out = copy.deepcopy(after)
    for x in (out["sound"].get("strips") or []) + (out["sound"].get("voice") or []):
        k = under_at(was, float(x["at"]))
        if k is None or k not in now:
            continue
        a0, _z0, sp0 = was[k]
        a1, _z1, sp1 = now[k]
        x["at"] = round(max(0.0, a1 + (float(x["at"]) - a0) * sp0 / sp1), 3)
    return out


def left_behind(before: dict | None, after: dict | None) -> list[str]:
    """What a change to the picture left where it was: the strips and voices
    that are now over a different shot than before (by name), and the music
    when the video got longer or shorter under it. Empty when nothing did."""
    if not before or not after:
        return []
    was, now = _spans(before), _spans(after)
    snd_b, snd_a = before.get("sound") or {}, after.get("sound") or {}
    ids = {x["id"]: x for x in (snd_b.get("strips") or []) + (snd_b.get("voice") or [])}
    moved: list[str] = []
    for x in (snd_a.get("strips") or []) + (snd_a.get("voice") or []):
        old = ids.get(x["id"])
        if old is None or abs(float(old["at"]) - float(x["at"])) > 1e-3:
            continue                      # new, or moved on purpose
        k0, k1 = under_at(was, float(old["at"])), under_at(now, float(x["at"]))
        if k0 is None or k0 not in now:
            continue                      # the shot it was over is gone: nothing to stay with
        off0, off1 = (float(old["at"]) - was[k0][0]) * was[k0][2], (float(x["at"]) - now[k0][0]) * now[k0][2]
        if k0 != k1 or abs(off0 - off1) > FRAME:
            moved.append("your voice" if "file" in x or x.get("role") == "voice" else "a sound strip")
    total = lambda sp: max((z for _a, z, _s in sp.values()), default=0.0)   # noqa: E731
    out: list[str] = []
    if moved:
        n_v, n_s = moved.count("your voice"), moved.count("a sound strip")
        what = [f"your voice ({n_v} recordings)" if n_v > 1 else "your voice"] * bool(n_v) + \
               [f"{n_s} sound strips" if n_s > 1 else "a sound strip"] * bool(n_s)
        out.append(f"{ov.what_list(what)[:1].upper() + ov.what_list(what)[1:]} stayed where "
                   f"{'it was' if len(moved) == 1 else 'they were'}, so the picture under {'it' if len(moved) == 1 else 'them'} is different now")
    m0, m1 = before.get("music") or {}, after.get("music") or {}
    if m1.get("track") and m0 == m1 and abs(total(now) - total(was)) > FRAME / 2:
        out.append("The music stayed where it was, so cuts after the change may no longer land on its beat")
    return out


def whole_held(board: dict | None, op: dict) -> str | None:
    """The title of a locked scene that holds a part this whole-video op
    would change (the look, the caption style, a borrowed style, one
    transition for every cut, the music), else None."""
    kind = op.get("op")
    if kind not in WHOLE or (kind in ("set_transition", "set_mood") and not op.get("all")):
        return None
    for bt in (board or {}).get("beats", []):
        if bt["id"] in locked(board) and set(WHOLE[kind]) & set(lock_parts(board, bt["id"])):
            return bt.get("title") or "that scene"
    return None


def apply(board: dict | None, op: dict, cat: Catalog, proposals: dict | None,
          new_id: callable, whole_ok: bool = True) -> tuple[dict | None, dict]:
    """Apply one op to a copy of `board`. Returns (board, op as recorded).
    An op that would change a locked scene raises LockError and changes
    nothing, unless it carries the creator's own yes (`over_lock`).
    `whole_ok` False: the op comes from an AI's turn, so it may not change
    what is one per video (the look, the caption style, the music) while a
    locked scene holds that part. What is inside a locked scene is held
    whoever asks."""
    out, rec = _apply(board, op, cat, proposals, new_id)
    if op.get("ripple") and op.get("op") in RIPPLE_OPS and board is not None and out is not None:
        out = ride(board, out)      # sound and voice ride with the shot they started over (asked for by the op)
    if board is not None and board.get("locked") and op.get("op") != "lock_scene":
        if not op.get("over_lock"):
            if op.get("op") == "move_beat" and op.get("beat") in locked(board):
                raise LockError(_beat(board, op["beat"]).get("title") or "that scene")
            hurt = lock_hurt(board, out)
            if hurt is not None:
                raise LockError(*hurt)
            held = None if whole_ok else whole_held(board, op)
            if held is not None:
                raise LockError(held, whole=WHOLE_NAMES[op["op"]])
    if out is not None and ("locked" in out or "lock_parts" in out):
        # a lock goes with its part: cut or joined away by hand, it is gone too
        out["locked"] = locked(out)
        parts = {i: v for i, v in (out.get("lock_parts") or {}).items() if i in out["locked"]}
        out.pop("lock_parts", None)
        if parts:
            out["lock_parts"] = parts
        if not out["locked"]:
            del out["locked"]
    return out, rec


def _apply(board: dict | None, op: dict, cat: Catalog, proposals: dict | None,
           new_id: callable) -> tuple[dict | None, dict]:
    kind = op.get("op")
    if kind not in OPS:
        raise OpError(f"unknown operation {kind!r}")
    # null means "not given" -- except an overlay's length, where it means
    # "as long as what it hangs off" (a caption filling its spoken line) and its
    # place, where it means "back where it usually goes" (undoing a drag).
    op = {k: v for k, v in op.items() if v is not None or (k in ("dur", "place") and kind in OVERLAY_OPS + GRAPHIC_OPS)
          or (k in ("template", "enter", "text_color", "typeface", "outline", "shadow", "backdrop", "thick")
              and kind == "overlay_style")   # None = back to the look's own
          or (k in ("effect", "tone", "transform") and kind == "set_shot")}   # None = no effect / the shot as filmed / back in the middle

    if kind == "choose_option":
        snap = op.get("snapshot")
        if snap is None:
            opts = {o["key"]: o for o in (proposals or {}).get("options", [])}
            if op.get("option") not in opts:
                raise OpError(f"no proposal {op.get('option')!r} to choose")
            snap = board_from_option(opts[op["option"]])
            op["snapshot"] = snap
        return copy.deepcopy(snap), op

    if board is None:
        if kind not in ("add_shot", "open_with", "end_with"):
            raise OpError("there is no storyboard yet — choose one of the proposals first")
        # Dragging a shot onto an empty timeline starts a hand-built storyboard.
        board = {"option": "manual", "name": "Your cut", "structure": "Built by hand from the shelf.",
                 "beats": []}
    b = copy.deepcopy(board)

    if kind in OVERLAY_OPS:
        try:
            {"add_overlay": lambda: ov.add(b, op, new_id), "edit_overlay": lambda: ov.edit(b, op),
             "drop_overlay": lambda: ov.drop(b, op), "overlay_style": lambda: ov.set_style(b, op)}[kind]()
        except (ov.OverlayError, ValueError, TypeError) as e:
            raise OpError(str(e)) from e
        return b, op

    if kind in GRAPHIC_OPS:
        from . import graphics
        try:
            graphics.apply(b, op, new_id)
        except (graphics.GraphicError, ValueError, TypeError) as e:
            raise OpError(str(e)) from e
        return b, op

    if kind == "apply_style":
        # A borrowed style (restyle.py): retimes shots, and records the look
        # and transitions for export. Comes from the style card, never chat.
        try:
            restyle.apply(b, op, cat)
        except restyle.StyleError as e:
            raise OpError(str(e)) from e
        return b, op

    if kind == "set_join":
        # The join *after* this shot. Addressed by entry key, like every
        # other op, so it travels with the shot and survives replay.
        k, sound = op.get("shot"), op.get("sound", "default")
        if sound not in JOIN_SOUNDS:
            raise OpError(f"a join's sound is one of {', '.join(JOIN_SOUNDS)}, not {sound!r}")
        beat, i = _where(b, k)
        if beat is b["beats"][-1] and i == len(beat["shots"]) - 1:
            raise OpError("that's the last shot — there's no cut after it")
        joins = dict(b.get("joins") or {})
        if sound == "default":
            joins.pop(k, None)
        else:
            joins[k] = {"sound": sound}
        b["joins"] = joins
        return b, op

    if kind == "set_transition":
        # How the picture crosses a cut, picked by the creator (transitions.py):
        # the join after this shot, or every cut. From the timeline, never chat.
        from . import transitions

        def where(k):
            beat, i = _where(b, k)
            if beat is b["beats"][-1] and i == len(beat["shots"]) - 1:
                raise OpError("that's the last shot — there's no cut after it")
        try:
            transitions.apply(b, op, where)
        except transitions.TransitionError as e:
            raise OpError(str(e)) from e
        return b, op

    if kind == "set_shot":
        _shot_fx(b, op)
        return b, op

    if kind == "set_mood":
        from . import moods
        try:
            moods.set_op(b, op, _where)
        except ValueError as e:
            raise OpError(str(e)) from e
        return b, op

    if kind in MARKER_OPS:
        _marker_op(b, op, new_id)
        return b, op

    if kind == "duplicate_shot":
        # the shot again, right after itself, with everything done to it
        beat, i = _where(b, op.get("shot"))
        e = beat["shots"][i]
        if is_gap(e):
            raise OpError("an empty space has nothing to copy")
        dup = {**copy.deepcopy(e), "key": op.get("key") or _fresh_key(b, key(e))}
        op["key"] = dup["key"]
        # Paste (⌘C then ⌘V): the copy goes before / after another shot
        # instead of right after itself; nothing else on the board moves.
        if op.get("before") or op.get("after"):
            where, j = _where(b, op.get("before") or op.get("after"))
            where["shots"].insert(j if op.get("before") else j + 1, dup)
        else:
            beat["shots"].insert(i + 1, dup)
        _sound_follows(b, key(e), dup["key"])
        return b, op

    if kind == "freeze_frame":
        _freeze(b, op)
        return b, op

    if kind in SOUND_OPS:
        _sound_op(b, op, kind, new_id)
        return b, op

    if kind == "fill_gap":
        _fill_gap(b, op, cat)
        return b, op

    if kind == "set_look":
        # The vibe of the words on screen, for the whole video (looks.py).
        from . import looks
        try:
            looks.apply(b, op)
        except ValueError as e:
            raise OpError(str(e)) from e
        return b, op

    if kind == "set_music":
        # The bed under the whole edit: which track, where it starts, how
        # loud, where it ducks. From the music card or a Remix, never chat.
        b["music"] = {k: op[k] for k in MUSIC_KEYS if k in op}
        if "volume" in b["music"]:
            v = round(max(0.0, min(MUSIC_VOLUME_MAX, float(b["music"]["volume"]))), 2)
            if v == 1.0:
                del b["music"]["volume"]
            else:
                b["music"]["volume"] = v
        return b, op

    if kind == "lock_scene":
        # Lock or unlock one part. The lock is board state, so it is undone
        # like any turn and survives a restart with the log.
        # `keep`: the parts of it the lock holds (LOCK_PARTS); none given = all of
        # it, the scene exactly as she approved it.
        beat = _beat(b, op.get("beat"))
        on = bool(op.get("on", True))
        keep = op.get("keep")
        if keep is not None and (not isinstance(keep, (list, tuple)) or not keep or any(p not in LOCK_PARTS for p in keep)):
            raise OpError("a lock holds some of: " + ", ".join(LOCK_PARTS))
        keep = tuple(p for p in LOCK_PARTS if p in (keep or LOCK_PARTS))
        now = [i for i in locked(b) if i != beat["id"]]
        if on == (beat["id"] in locked(b)) and (not on or keep == lock_parts(b, beat["id"])):
            raise OpError("that scene is already locked" if on else "that scene isn't locked")
        parts = {i: v for i, v in (b.get("lock_parts") or {}).items() if i != beat["id"]}
        if on:
            now.append(beat["id"])
            if keep != LOCK_PARTS:
                parts[beat["id"]] = list(keep)
        b["locked"] = [bt["id"] for bt in b["beats"] if bt["id"] in now]
        b.pop("lock_parts", None)
        if parts:
            b["lock_parts"] = parts
        if not b["locked"]:
            del b["locked"]
        return b, op

    if kind == "split_beat":
        # One scene cut in two at a shot: that shot and everything after it
        # become a scene of their own, right after. Words that hang off the
        # scene stay with its first half; a shot's own words go with the shot.
        beat, i = _where(b, op.get("shot"))
        if i == 0:
            raise OpError("that's the scene's first shot — pick the shot the new scene should start on")
        nid = op.get("id") or new_id()
        if any(bt["id"] == nid for bt in b["beats"]):
            raise OpError(f"there is already a part {nid}")
        op["id"] = nid
        title = (op.get("title") or "").strip() or f"{beat.get('title') or 'Scene'}, part 2"
        op["title"] = title
        new = {"id": nid, "title": title, "detail": beat.get("detail", ""), "shots": beat["shots"][i:]}
        beat["shots"] = beat["shots"][:i]
        meant = {k: v for k, v in (beat.get("intent") or {}).items() if k in ("pace", "sound", "feeling")}
        if meant:
            new["intent"] = meant        # how it runs and sounds goes on; what it is for, and its link to the scene before, stay with the first half
        b["beats"].insert(b["beats"].index(beat) + 1, new)
        if beat["id"] in locked(b):
            b["locked"] = list(b["locked"]) + [nid]      # both halves of a locked scene stay locked
        ov.prune(b)
        return b, op

    if kind == "merge_beats":
        # A scene joined to the one after it: one scene, the first one's
        # name, the shots in the order they play. Words that hung off the
        # second scene keep their moment.
        beat = _beat(b, op.get("beat"))
        k = b["beats"].index(beat)
        if k + 1 >= len(b["beats"]):
            raise OpError("that's the last scene — there's none after it to join")
        nxt = b["beats"][k + 1]
        if beat.get("line") or nxt.get("line"):
            raise OpError("a scene that follows a voiceover line keeps its own length — it can't be joined")
        shift = sum(seq_dur(e) for e in beat["shots"])
        length = sum(seq_dur(e) for e in nxt["shots"])
        for o in (b.get("overlays") or []) + (b.get("graphics") or []):
            if o["anchor"].get("to") == "beat" and o["anchor"].get("id") == nxt["id"]:
                if o.get("dur") is None:
                    o["dur"] = round(max(FRAME, length - float(o.get("at") or 0.0)), 3)   # it filled its scene: it still ends there
                o["anchor"], o["at"] = {"to": "beat", "id": beat["id"]}, round(float(o.get("at") or 0.0) + shift, 3)
        beat["shots"] = beat["shots"] + nxt["shots"]
        if nxt.get("detail") and nxt["detail"] != beat.get("detail"):
            beat["detail"] = "; ".join(x for x in (beat.get("detail"), nxt["detail"]) if x)
        if beat.get("intent"):
            # two scenes meant to run or sound differently are one that no longer says
            other = nxt.get("intent") or {}
            beat["intent"] = {k: v for k, v in beat["intent"].items() if k not in ("pace", "sound") or other.get(k) == v}
        b["beats"].remove(nxt)
        if nxt["id"] in (b.get("locked") or []) and beat["id"] not in b["locked"]:
            b["locked"] = list(b["locked"]) + [beat["id"]]
        ov.prune(b)
        return b, op

    if kind == "put_scene":
        _put_scene(b, op, cat, new_id)
        _prune(b)
        ov.prune(b)   # this edit's words on shots the scene replaced go with them
        return b, op

    if kind == "move_beat":
        beat = _beat(b, op.get("beat"))
        b["beats"].remove(beat)
        k = max(0, min(int(op.get("to_index", 0)), len(b["beats"])))
        b["beats"].insert(k, beat)

    elif kind == "drop_beat":
        b["beats"].remove(_beat(b, op.get("beat")))

    elif kind == "drop_shot":
        beat, i = _where(b, op.get("shot"))
        e = beat["shots"].pop(i)
        if op.get("leave_gap") and not is_gap(e):  # lift: keep everything after in place
            beat["shots"].insert(i, _gap(f"gap~{key(e)}", e["end"] - e["start"]))
        _prune(b)

    elif kind == "split":
        if _split(b, op.get("shot"), float(op.get("at", -1))) is None:
            raise OpError("that point is already a cut")

    elif kind == "trim":
        beat, i = _where(b, op.get("shot"))
        e = beat["shots"][i]
        if is_gap(e):
            raise OpError("trim a shot, not a gap")
        src = cat.get(e["id"])
        to, edge = float(op.get("to", 0)), op.get("edge")
        if edge not in ("in", "out"):
            raise OpError("trim needs edge 'in' or 'out'")
        if is_freeze(e):
            # a held frame keeps its frame; either end only makes it longer or shorter
            grow = (e["start"] - to) if edge == "in" else (to - e["end"])
            new = max(FRAME, min(FREEZE_MAX, e["end"] - e["start"] + grow))
            removed = e["end"] - e["start"] - new
            e["end"] = round(e["start"] + new, 3)
            if op.get("leave_gap") and removed > FRAME / 2:
                beat["shots"].insert(i + (edge == "out"), _gap(f"gap~{edge}~{key(e)}", removed))
            return b, op
        if e.get("reverse"):
            # `edge` is the end that plays first / last; backwards, the
            # first to play is the source's end. `to` stays a source time.
            if edge == "in":
                to = min(src.end, max(to, e["start"] + FRAME))
                removed, e["end"] = e["end"] - to, round(to, 3)
                if op.get("leave_gap") and removed > FRAME / 2:
                    beat["shots"].insert(i, _gap(f"gap~in~{key(e)}", removed))
            else:
                to = max(src.start, min(to, e["end"] - FRAME))
                removed, e["start"] = to - e["start"], round(to, 3)
                if op.get("leave_gap") and removed > FRAME / 2:
                    beat["shots"].insert(i + 1, _gap(f"gap~out~{key(e)}", removed))
            return b, op
        if edge == "in":
            to = max(src.start, min(to, e["end"] - FRAME))
            removed, e["start"] = to - e["start"], round(to, 3)
            if op.get("leave_gap") and removed > FRAME / 2:
                beat["shots"].insert(i, _gap(f"gap~in~{key(e)}", removed))
        elif edge == "out":
            to = min(src.end, max(to, e["start"] + FRAME))
            removed, e["end"] = e["end"] - to, round(to, 3)
            if op.get("leave_gap") and removed > FRAME / 2:
                beat["shots"].insert(i + 1, _gap(f"gap~out~{key(e)}", removed))
        else:
            raise OpError("trim needs edge 'in' or 'out'")

    elif kind == "drop_range":
        # Both ends are (entry, source time), so replay can't drift.
        t0 = seq_start(b, op.get("from_shot"))
        t1 = seq_start(b, op.get("to_shot"))
        if t0 is None or t1 is None:
            raise OpError("the marked range refers to a shot that's no longer there")
        f_e = _where(b, op["from_shot"])
        t_e = _where(b, op["to_shot"])
        fe, te = f_e[0]["shots"][f_e[1]], t_e[0]["shots"][t_e[1]]
        a = t0 + play_offset(fe, float(op["from_at"]))
        z = t1 + play_offset(te, float(op["to_at"]))
        if z - a < FRAME / 2:
            raise OpError("mark an out point after the in point")
        k2 = _split(b, op["to_shot"], float(op["to_at"]))
        _split(b, op["from_shot"], float(op["from_at"]))
        doomed = []
        for bt, i, t in _flat(b):
            e = bt["shots"][i]
            if t >= a - FRAME / 2 and t + seq_dur(e) <= z + FRAME / 2:
                doomed.append((bt, key(e)))
        if not doomed:
            raise OpError("nothing inside that range")
        first_beat, first_i = _where(b, doomed[0][1])
        for bt, k in doomed:
            bt["shots"] = [x for x in bt["shots"] if key(x) != k]
        if op.get("leave_gap"):
            first_beat["shots"].insert(min(first_i, len(first_beat["shots"])),
                                       _gap(f"gap~{doomed[0][1]}", z - a))
        _prune(b)
        del k2

    elif kind == "retitle_beat":
        title = (op.get("title") or "").strip()
        if not title:
            raise OpError("a new title is needed")
        _beat(b, op.get("beat"))["title"] = title

    elif kind == "set_pace":
        beat = _beat(b, op.get("beat"))
        pace = (op.get("direction", "tighter"), op.get("amount", "a_little"))
        if pace not in PACE:
            raise OpError(f"pace must be tighter/looser, a_little/a_lot, not {pace}")
        f = PACE[pace]
        for s in beat["shots"]:
            if not is_gap(s):
                s["start"], s["end"] = _span(cat, s["id"], (s["end"] - s["start"]) * f)

    elif kind == "swap_shot":
        beat, i = _where(b, op.get("shot"))
        old = beat["shots"][i]
        if is_gap(old):
            raise OpError("that's a gap, not a shot")
        with_id = op.get("with_shot") or _better_than(b, cat, old["id"])
        if with_id in _on_board(b):
            raise OpError(f"shot {with_id} is already in the storyboard")
        a, e = _span(cat, with_id, old["end"] - old["start"])  # keep the slot's length
        beat["shots"][i] = {"id": with_id, "start": a, "end": e}
        op["with_shot"] = with_id

    elif kind in ("add_shot", "move_shot"):
        sid = op.get("shot")
        if kind == "add_shot":
            s = cat.get(sid)
            if sid in _on_board(b):
                raise OpError(f"shot {sid} is already in the storyboard")
            entry = {"id": sid, "start": s.start, "end": s.end}
            # a window of it (the rough cut's trim) when one is given
            if op.get("start") is not None and op.get("end") is not None:
                a, z = max(s.start, float(op["start"])), min(s.end, float(op["end"]))
                if z - a >= min(MIN_SHOT_S, s.end - s.start):
                    entry = {"id": sid, "start": round(a, 3), "end": round(z, 3)}
        else:
            src, i = _where(b, sid)
            entry = src["shots"].pop(i)
        if op.get("beat"):
            target = _beat(b, op["beat"])
        elif b["beats"]:
            target = b["beats"][-1]
        else:
            # The first shot of a cut put together by hand opens its first part.
            # Its id comes from the turn and the op's place in it, so a replay
            # opens the same part; it isn't written on the op, which would make
            # a replay look for a part that doesn't exist yet.
            target = {"id": new_id(), "title": "Part 1", "detail": "", "shots": []}
            b["beats"].append(target)
        _insert_at(target, entry, op)
        _prune(b)

    elif kind in ("open_with", "end_with"):
        sid = op.get("shot")
        if sid in _keys(b):
            src, i = _where(b, sid)
            entry = src["shots"].pop(i)
        else:
            s = cat.get(sid)
            entry = {"id": sid, "start": s.start, "end": s.end}
        if not b["beats"]:
            b["beats"].append({"id": new_id(), "title": "Opening", "detail": "", "shots": []})
        if kind == "open_with":
            b["beats"][0]["shots"].insert(0, entry)
        else:
            b["beats"][-1]["shots"].append(entry)
        _prune(b)

    ov.prune(b)  # overlays go with what they hang off
    return b, op


def applied(board: dict | None, ops: list[dict], cat: Catalog | None, proposals: dict | None,
            first_id: int = 0) -> dict | None:
    """The board those ops would make, worked out on a copy; nothing is
    logged and an op that fails is passed over, as replay would. `first_id`
    numbers what they add on from ops already applied (never a story's own
    part ids, t1, t2 …)."""
    for k, op in enumerate(ops, first_id):
        try:
            board, _ = apply(board, op, cat, proposals, new_id=lambda k=k: f"trial{k}")
        except LockError:
            if op.get("op") == "choose_option":
                break       # a new video refused for a locked scene: none of its turn lands (as replay)
        except (OpError, ov.OverlayError):
            continue
    return board


def _better_than(board: dict, cat: Catalog, sid: str) -> str:
    """The shelf shot that could stand in for `sid`: looks like it, but better made."""
    cur = cat.get(sid)
    used = _on_board(board)
    best, best_v = None, -1e9
    for c in cat.shots.values():
        if c.id in used or c.utility:
            continue
        sim = float(np.dot(cur.vec, c.vec)) if cur.vec.shape == c.vec.shape else 0.0
        gain = c.score - cur.score
        if gain <= 0:
            continue
        v = 0.6 * sim + 0.4 * gain
        if v > best_v:
            best, best_v = c.id, v
    if best is None:
        raise OpError("nothing on the shelf is better made than that shot")
    return best


# --------------------------------------------------------------------------
# diff
# --------------------------------------------------------------------------

def _stay_put(seq: list[str], order: dict[str, int]) -> set[str]:
    """Longest run of items already in relative order -- everything else 'moved'."""
    import bisect
    keys = [order[x] for x in seq]
    tails, idx, prev = [], [], [-1] * len(keys)
    for i, k in enumerate(keys):
        j = bisect.bisect_left([keys[t] for t in tails], k)
        if j == len(tails):
            tails.append(i)
        else:
            tails[j] = i
        prev[i] = tails[j - 1] if j else -1
    keep, i = set(), tails[-1] if tails else -1
    while i >= 0:
        keep.add(seq[i])
        i = prev[i]
    return keep


def _stay_put_moved(was: list[str], now: list[str]) -> set[str]:
    """Of the same keys in two orders, the ones that changed places."""
    return set(now) - _stay_put(now, {k: i for i, k in enumerate(was)})


def _total(board: dict | None) -> float:
    return sum(seq_dur(e) for bt in (board or {}).get("beats", []) for e in bt["shots"])


def diff(a: dict | None, b: dict | None) -> dict:
    """What changed from a to b, at beat and shot level."""
    A = a["beats"] if a else []
    B = b["beats"] if b else []
    ab = {x["id"]: x for x in A}
    bb = {x["id"]: x for x in B}
    out = {"beats": {"removed": [], "added": [], "moved": [], "retitled": []},
           "shots": {"removed": [], "added": [], "moved": [], "trimmed": []},
           "replaced": (a or {}).get("option") != (b or {}).get("option") or (a is None) != (b is None),
           "total": [round(_total(a), 3), round(_total(b), 3)]}

    common = [x["id"] for x in B if x["id"] in ab]
    stay = _stay_put(common, {x["id"]: i for i, x in enumerate(A)})
    for x in A:
        if x["id"] not in bb:
            out["beats"]["removed"].append({"id": x["id"], "title": x["title"], "n": len(x["shots"]),
                                            "dur": sum(seq_dur(s) for s in x["shots"])})
    for i, x in enumerate(B):
        if x["id"] not in ab:
            out["beats"]["added"].append({"id": x["id"], "title": x["title"]})
        else:
            if x["id"] not in stay:
                out["beats"]["moved"].append({"id": x["id"], "title": x["title"], "to": i})
            if ab[x["id"]]["title"] != x["title"]:
                out["beats"]["retitled"].append({"id": x["id"], "from": ab[x["id"]]["title"], "to": x["title"]})

    def flat(beats):
        return [(bt["id"], s) for bt in beats for s in bt["shots"]]
    fa, fb = flat(A), flat(B)
    sa = {key(s): (bid, s) for bid, s in fa}
    sb_ = {key(s): (bid, s) for bid, s in fb}
    removed_beats = {r["id"] for r in out["beats"]["removed"]}
    before_ids = {s["id"] for _, s in fa if s["id"]}
    for bid, s in fa:
        if key(s) not in sb_:
            out["shots"]["removed"].append({"id": key(s), "beat": bid, "with_beat": bid in removed_beats,
                                            "gap": is_gap(s), "dur": round(seq_dur(s), 2)})
    common = [key(s) for _, s in fb if key(s) in sa]
    stay = _stay_put(common, {key(s): i for i, (_, s) in enumerate(fa)})
    for bid, s in fb:
        k = key(s)
        if k not in sa:
            out["shots"]["added"].append({
                "id": k, "beat": bid, "gap": is_gap(s), "dur": round(seq_dur(s), 2),
                # a new piece of a shot that was already there = a cut
                "split": bool(s["id"]) and s["id"] in before_ids and b is not None,
                "at": seq_start(b, k)})
            continue
        obid, os_ = sa[k]
        if obid != bid or k not in stay:
            out["shots"]["moved"].append({"id": k, "beat": bid, "from_beat": obid})
        d0, d1 = os_["end"] - os_["start"], s["end"] - s["start"]
        if abs(d0 - d1) > 0.02:
            out["shots"]["trimmed"].append({"id": k, "beat": bid, "from": round(d0, 2), "to": round(d1, 2)})
    return out


def describe(d: dict, a: dict | None, b: dict | None, ops: list[dict] | None = None) -> list[dict]:
    """The diff as short lines a creator can read, grouped by beat."""
    title = {x["id"]: x["title"] for x in ((a or {}).get("beats", []) + (b or {}).get("beats", []))}
    lines = []
    # A marked range taken out is one action, however many pieces it touched.
    if ops and all(o.get("op") == "drop_range" for o in ops) and a is not None:
        for o in ops:
            t = seq_start(a, o.get("from_shot", ""))
            if t is None:
                continue
            fb, fi = _where(a, o["from_shot"])
            start = t + float(o["from_at"]) - fb["shots"][fi]["start"]
            removed = d["total"][0] - d["total"][1] if not o.get("leave_gap") else None
            where = f"{int(start // 60)}:{start % 60:05.2f}"
            text = (f"Removed {removed:.2f}s at {where}, closed up" if removed is not None
                    else f"Lifted a range at {where}, gap left")
            lines.append({"kind": "removed" if removed is not None else "gap", "beat": fb["id"], "text": text})
        if lines:
            return lines + ov.describe(a, b)
    if d["replaced"] and b:
        lines.append({"kind": "replaced", "text": f"Started from “{b['name']}”"})
        return lines
    # A scene from another version is one action, however many shots it swapped.
    if ops and b is not None and all(o.get("op") == "put_scene" for o in ops):
        for o in ops:
            sc = o.get("scene") or {}
            src = f" from {o['from']}" if o.get("from") else ""
            lines.append({"kind": "swapped" if o.get("replace") else "added", "beat": o.get("replace") or sc.get("id"),
                          "text": f"Brought “{sc.get('title') or 'a scene'}” over{src}"})
        return lines + ov.describe(a, b)
    # A copy or a held frame shares its source shot, so the diff alone reads it as a cut.
    if ops and b is not None and all(o.get("op") in ("duplicate_shot", "freeze_frame") for o in ops):
        for o in ops:
            k = o.get("key")
            t = seq_start(b, k) if k else None
            if t is None:
                continue
            bt, _ = _where(b, k)
            text = (f"Copied a shot in “{bt['title']}”" if o["op"] == "duplicate_shot"
                    else f"Held a frame for {float(o.get('dur') or FREEZE_S):g}s at {int(t // 60)}:{t % 60:05.2f}")
            lines.append({"kind": "added", "beat": bt["id"], "shot": k, "text": text})
        return lines

    # The Scenes view's own ops: a lock, a scene cut in two, two joined. The
    # shot diff alone would read a split as "new beat, moved shots".
    if ops and a is not None and b is not None and all(o.get("op") in SCENE_OPS for o in ops):
        la, lb = set(locked(a)), set(locked(b))
        for o in ops:
            bid = o.get("beat")
            if o["op"] == "lock_scene" and bid in title and (bid in la) != (bid in lb):
                lines.append({"kind": "locked", "beat": bid, "text": (
                    f"Locked “{title[bid]}”: later edits leave it as it is" if bid in lb else f"Unlocked “{title[bid]}”")})
            elif o["op"] == "lock_scene" and bid in title and bid in lb and lock_parts(a, bid) != lock_parts(b, bid):
                held = lock_parts(b, bid)
                lines.append({"kind": "locked", "beat": bid, "text": (
                    f"“{title[bid]}” is locked as a whole again" if held == LOCK_PARTS
                    else f"“{title[bid]}” now holds only " + ov.what_list([LOCK_NAMES[p] for p in held]))})
            elif o["op"] == "split_beat" and o.get("id") in title and o["id"] not in {x["id"] for x in a["beats"]}:
                at = [x["id"] for x in b["beats"]].index(o["id"])
                src = b["beats"][at - 1]["title"] if at else "a scene"
                lines.append({"kind": "added", "beat": o["id"],
                              "text": f"Split “{src}” in two: “{title[o['id']]}” starts at the shot you picked"})
            elif o["op"] == "merge_beats" and bid in title and len(b["beats"]) < len(a["beats"]):
                was = [x["id"] for x in a["beats"]]
                k = was.index(bid) if bid in was else -1
                other = a["beats"][k + 1]["title"] if 0 <= k < len(was) - 1 else "the next scene"
                lines.append({"kind": "moved", "beat": bid, "text": f"Joined “{title[bid]}” and “{other}” into one scene"})
        if lines:
            return lines

    def mmss(s: float) -> str:
        return f"{int(s // 60)}:{int(s % 60):02d}"

    def n(k: int, what: str = "shot") -> str:
        return f"{k} {what}{'s' * (k != 1)}"

    for r in d["beats"]["removed"]:
        lines.append({"kind": "removed", "text": f"Removed “{r['title']}” ({n(r['n'])}, {mmss(r['dur'])})", "beat": r["id"]})
    for m in d["beats"]["moved"]:
        lines.append({"kind": "moved", "text": f"Moved “{m['title']}” to position {m['to'] + 1}", "beat": m["id"]})
    for r in d["beats"]["retitled"]:
        lines.append({"kind": "retitled", "text": f"Renamed “{r['from']}” → “{r['to']}”", "beat": r["id"]})
    for x in d["beats"]["added"]:
        lines.append({"kind": "added", "text": f"New beat “{x['title']}”", "beat": x["id"]})

    def clock(t: float | None) -> str:
        return "" if t is None else f"{int(t // 60)}:{t % 60:05.2f}"

    cuts = [x for x in d["shots"]["added"] if x.get("split")]
    gaps_added = [x for x in d["shots"]["added"] if x.get("gap")]
    added = {x["id"]: x for x in d["shots"]["added"] if not x.get("split") and not x.get("gap")}
    cut_ids = {x["id"].split("~")[0] for x in cuts}
    loose_removed = [r for r in d["shots"]["removed"] if not r["with_beat"]]
    shots_removed = [r for r in loose_removed if not r.get("gap")]

    for c in cuts:
        lines.append({"kind": "cut", "beat": c["beat"], "shot": c["id"],
                      "text": f"Cut “{title.get(c['beat'], c['beat'])}” at {clock(c['at'])}"})

    trims: dict[str, list] = {}
    for t in d["shots"]["trimmed"]:
        # the first piece of a cut shot gets shorter by definition -- not a trim
        if t["id"].split("~")[0] in cut_ids and not shots_removed:
            continue
        trims.setdefault(t["beat"], []).append(t)
    for bid, ts in trims.items():
        a0, a1 = sum(t["from"] for t in ts), sum(t["to"] for t in ts)
        if len(ts) == 1:
            verb = "Trimmed" if a1 < a0 else "Extended"
            text = f"{verb} a shot in “{title.get(bid, bid)}”: {a0:.2f}s → {a1:.2f}s"
        else:
            verb = "Tightened" if a1 < a0 else "Loosened"
            text = f"{verb} “{title.get(bid, bid)}”: {n(len(ts))}, {mmss(a0)} → {mmss(a1)}"
        lines.append({"kind": "trimmed", "beat": bid, "text": text})

    for g in gaps_added:
        lines.append({"kind": "gap", "beat": g["beat"], "text": f"Left a {g['dur']:.2f}s gap in “{title.get(g['beat'], g['beat'])}”"})
    for r in loose_removed:
        if r.get("gap"):
            lines.append({"kind": "removed", "beat": r["beat"], "text": f"Closed a {r['dur']:.2f}s gap"})

    # A removal and an addition in the same beat in one turn reads as a swap.
    by_beat: dict[str, list] = {}
    for r in shots_removed:
        swap = next((x for x in added.values() if x["beat"] == r["beat"]), None)
        if swap:
            lines.append({"kind": "swapped", "beat": r["beat"], "shot": swap["id"],
                          "text": f"Swapped a shot in “{title.get(r['beat'], r['beat'])}” for a better one"})
            added.pop(swap["id"])
        else:
            by_beat.setdefault(r["beat"], []).append(r)
    for bid, rs in by_beat.items():
        total = sum(r["dur"] for r in rs)
        what = "a shot" if len(rs) == 1 else n(len(rs))
        lines.append({"kind": "removed", "beat": bid, "shot": rs[0]["id"] if len(rs) == 1 else None,
                      "text": f"Removed {what} ({total:.2f}s) from “{title.get(bid, bid)}”"})
    for x in added.values():
        lines.append({"kind": "added", "beat": x["beat"], "shot": x["id"],
                      "text": f"Added a shot to “{title.get(x['beat'], x['beat'])}”"})
    moved_beats = {m["id"] for m in d["beats"]["moved"]}
    shot_moves = [m for m in d["shots"]["moved"] if m["beat"] not in moved_beats or m["beat"] != m["from_beat"]]
    if shot_moves and not d["beats"]["moved"]:
        where = {title.get(m["beat"], m["beat"]) for m in shot_moves}
        lines.append({"kind": "moved", "text": f"Moved {n(len(shot_moves))} within “{'”, “'.join(sorted(where))}”"})
    lines += ov.describe(a, b)
    lines += restyle.describe(a, b)
    lines += _describe_sound(a, b)
    ma = {m["id"]: m for m in (a or {}).get("markers", [])}
    mb = {m["id"]: m for m in (b or {}).get("markers", [])}
    clk = lambda t: f"{int(t // 60)}:{t % 60:05.2f}"  # noqa: E731
    for i in mb.keys() - ma.keys():
        lines.append({"kind": "marker", "text": f"Marker at {clk(mb[i]['at'])}" + (f" “{mb[i]['name']}”" if mb[i]["name"] else "")})
    for i in ma.keys() - mb.keys():
        lines.append({"kind": "marker", "text": f"Marker at {clk(ma[i]['at'])} removed"})
    for i in ma.keys() & mb.keys():
        if ma[i] != mb[i]:
            lines.append({"kind": "marker", "text": f"Marker moved to {clk(mb[i]['at'])}" if ma[i]["at"] != mb[i]["at"]
                          else f"Marker renamed “{mb[i]['name']}”"})
    from . import looks
    lines += looks.describe(a, b)
    from . import transitions
    lines += transitions.describe(a, b)
    from . import graphics
    lines += graphics.describe(a, b)
    if lines and not any(o.get("op") == "choose_option" for o in ops or []):
        # a change to the picture that left sound where it was: said, never left to be found by ear
        lines += [{"kind": "sound", "text": t} for t in left_behind(a, b)]
    if not lines:
        lines.append({"kind": "none", "text": "No change"})
    return lines


SOUND_WORDS = {"carry_out": "the sound now flows on past", "carry_in": "the next sound now starts before",
               "cut": "the sound now cuts cleanly at"}


def _describe_sound(a: dict | None, b: dict | None) -> list[dict]:
    """Joins and music, in words. Computed from the boards, like the rest."""
    if a is None or b is None:
        return []
    lines = []
    ja, jb = a.get("joins") or {}, b.get("joins") or {}
    where = {key(s): bt for bt in b["beats"] for s in bt["shots"]}
    for k in sorted(set(ja) | set(jb)):
        if ja.get(k) == jb.get(k):
            continue
        bt = where.get(k)
        place = f"the cut after a shot in “{bt['title']}”" if bt else "a cut"
        text = (f"At {place}, {SOUND_WORDS[jb[k]['sound']]} it" if k in jb
                else f"At {place}, the sound is back to automatic")
        lines.append({"kind": "sound", "beat": bt["id"] if bt else None, "shot": k, "text": text})
    ea = {key(s): s for bt in a["beats"] for s in bt["shots"]}
    # the look leaned for the whole video, a part or a shot (moods.py)
    from . import moods
    if a.get("mood") != b.get("mood"):
        lines.append({"kind": "style", "text": f"The whole video is {moods.say(b.get('mood'))}"})
    ba = {bt["id"]: bt for bt in a["beats"]}
    for bt in b["beats"]:
        if bt["id"] in ba and ba[bt["id"]].get("mood") != bt.get("mood"):
            lines.append({"kind": "style", "beat": bt["id"], "text": f"“{bt['title']}” is {moods.say(bt.get('mood'))}"})
    for bt in b["beats"]:
        for s in bt["shots"]:
            o = ea.get(key(s))
            if o is None or is_gap(s):
                continue
            if o.get("mood") != s.get("mood"):
                lines.append({"kind": "style", "beat": bt["id"], "shot": key(s), "text": f"A shot is {moods.say(s.get('mood'))}"})
            for f, plain in FX_PLAIN.items():
                x, y = o.get(f, plain), s.get(f, plain)
                if x == y:
                    continue
                if f == "effect_amount" and not s.get("effect"):
                    continue
                text = {"speed": lambda: f"Shot plays at {y:g}×" if y != 1 else "Shot back to normal speed",
                        "gain": lambda: f"Shot volume {round(x * 100)}% → {round(y * 100)}%",
                        "mute": lambda: "Muted a shot" if y else "Unmuted a shot",
                        "rotate": lambda: f"Turned a shot to {y}°",
                        "fill": lambda: "Shot fills the frame (edges cropped)" if y else "Shot shows its whole picture",
                        "aim": lambda: "Shot's crop follows the people in it" if y else "Shot's crop back to the middle",
                        "transform": lambda: _transform_line(y),
                        "backdrop": lambda: "Shot shows its whole picture over a blur of itself" if y else "Shot's blur behind it taken away",
                        "mirror": lambda: "Mirrored a shot" if y else "Shot no longer mirrored",
                        "fade_in": lambda: f"Shot's sound fades in over {y:g}s" if y else "Shot's sound starts without a fade",
                        "fade_out": lambda: f"Shot's sound fades out over {y:g}s" if y else "Shot's sound ends without a fade",
                        "effect": lambda: f"Shot has the {_effect_name(y)} effect" if y else f"Took the {_effect_name(x)} effect off a shot",
                        "effect_amount": lambda: f"Shot's effect at {round(y * 100)}%",
                        # Make's motion on the beat; a describe without it raised on "Make my video again"
                        "punch": lambda: ("Shot pushes in" if y > 0 else "Shot pulls out") if y else "Shot holds still",
                        "reverse": lambda: "Shot plays backwards" if y else "Shot plays forwards again",
                        "brightness": lambda: _tone_line(f, y),
                        "contrast": lambda: _tone_line(f, y),
                        "saturation": lambda: _tone_line(f, y),
                        "stabilize": lambda: f"Shot held steady ({round(y * 100)}%)" if y else "Shot no longer steadied",
                        }[f]()
                lines.append({"kind": "sound" if f in ("gain", "mute", "fade_in", "fade_out") else "trimmed", "beat": bt["id"],
                              "shot": key(s), "text": text})
            if o.get("tone") != s.get("tone"):
                # matched to the rest of its scene (match.py), or back to as filmed
                t = s.get("tone")
                how = ("brightened" if t["p"] < 1 else "darkened" if t["p"] > 1 else "") if t else ""
                cast = bool(t) and (t["r"] != 1 or t["b"] != 1)
                lines.append({"kind": "style", "beat": bt["id"], "shot": key(s),
                              "text": ("Matched a shot to the rest of its part: " + " and ".join(x for x in [how, "its whites evened" if cast else ""] if x))
                              if t else "A shot is back to how it was filmed"})
    sa = {x["id"]: x for x in (a.get("sound") or {}).get("strips", [])}
    sb_ = {x["id"]: x for x in (b.get("sound") or {}).get("strips", [])}
    def _halves(new: dict, old: dict, now: dict) -> bool:
        # a strip split in two (split_audio): the new piece starts where a strip it came from now ends
        src = lambda x: (x.get("shot"), x.get("path"), x.get("file"))  # noqa: E731
        return any(src(new) == src(o) and abs(_strip_src(o)[1] - _strip_src(new)[0]) < 1e-3
                   for k, o in now.items() if k in old and k != new["id"])
    for i in sb_.keys() - sa.keys():
        if _halves(sb_[i], sa, sb_):
            lines.append({"kind": "sound", "text": "Split a sound strip in two"})
        elif sb_[i].get("path"):
            lines.append({"kind": "sound", "text": f"Your voiceover is on its own strip under the picture ({sb_[i].get('name', '')})"
                          if sb_[i].get("role") == "voice" else f"Added a sound ({sb_[i].get('name', '')}) on its own strip"})
        else:
            lines.append({"kind": "sound", "shot": sb_[i]["from"], "text": "Took a shot's sound off onto its own strip"})
    for i in sa.keys() - sb_.keys():
        lines.append({"kind": "sound", "text": "Deleted your voiceover's strip" if sa[i].get("role") == "voice"
                      else "Deleted a sound strip" + ("" if sa[i].get("path") else " (its shot stays silent)")})
    for i in sa.keys() & sb_.keys():
        x, y = sa[i], sb_[i]
        if x["mute"] != y["mute"]:
            lines.append({"kind": "sound", "text": "Muted a sound strip" if y["mute"] else "Unmuted a sound strip"})
        if x["gain"] != y["gain"]:
            lines.append({"kind": "sound", "text": f"Sound strip volume {round(x['gain'] * 100)}% → {round(y['gain'] * 100)}%"})
        for f, word in (("fade_in", "in"), ("fade_out", "out")):
            if x.get(f, 0) != y.get(f, 0):
                lines.append({"kind": "sound", "text": f"Sound strip fades {word} over {y.get(f, 0):g}s"
                              if y.get(f) else f"Sound strip no longer fades {word}"})
        if _strip_src(x) != _strip_src(y):
            d = (_strip_src(y)[1] - _strip_src(y)[0]) / float(y.get("speed") or 1.0)
            if not any(_halves(sb_[k], sa, sb_) for k in sb_.keys() - sa.keys()):
                lines.append({"kind": "sound", "text": f"Trimmed a sound strip to {d:.2f}s"})
        elif x["at"] != y["at"]:
            lines.append({"kind": "sound", "text": f"Moved a sound strip {'later' if y['at'] > x['at'] else 'earlier'} by {abs(y['at'] - x['at']):.2f}s"})
    va = {x["id"]: x for x in (a.get("sound") or {}).get("voice", [])}
    vb = {x["id"]: x for x in (b.get("sound") or {}).get("voice", [])}
    for i in vb.keys() - va.keys():
        if _halves(vb[i], va, vb):
            lines.append({"kind": "sound", "text": "Split a recording of your voice in two"})
            continue
        lines.append({"kind": "sound", "text": f"Recorded {vb[i]['dur']:.1f}s of your voice at {int(vb[i]['at'] // 60)}:{int(vb[i]['at'] % 60):02d}"})
    for i in va.keys() - vb.keys():
        lines.append({"kind": "sound", "text": "Deleted a recording of your voice"})
    for i in va.keys() & vb.keys():
        x, y = va[i], vb[i]
        if x["mute"] != y["mute"]:
            lines.append({"kind": "sound", "text": "Muted your voice" if y["mute"] else "Unmuted your voice"})
        if x["gain"] != y["gain"]:
            lines.append({"kind": "sound", "text": f"Your voice's volume {round(x['gain'] * 100)}% → {round(y['gain'] * 100)}%"})
        for f, word in (("fade_in", "in"), ("fade_out", "out")):
            if x.get(f, 0) != y.get(f, 0):
                lines.append({"kind": "sound", "text": f"Your voice fades {word} over {y.get(f, 0):g}s"
                              if y.get(f) else f"Your voice no longer fades {word}"})
        if _strip_src(x) != _strip_src(y):
            if not any(_halves(vb[k], va, vb) for k in vb.keys() - va.keys()):
                lines.append({"kind": "sound", "text": f"Trimmed your voice to {float(y['dur']):.2f}s"})
        elif x["at"] != y["at"]:
            lines.append({"kind": "sound", "text": f"Moved your voice {'later' if y['at'] > x['at'] else 'earlier'} by {abs(y['at'] - x['at']):.2f}s"})
    if (a.get("music") or None) != (b.get("music") or None):
        m, m0 = b.get("music") or {}, a.get("music") or {}
        only_volume = {k: v for k, v in m.items() if k != "volume"} == {k: v for k, v in m0.items() if k != "volume"}
        fades = ("fade_in", "fade_out")
        if m and m0 and {k: v for k, v in m.items() if k not in fades} == {k: v for k, v in m0.items() if k not in fades}:
            for f, word, d in (("fade_in", "in", 0.0), ("fade_out", "out", 2.0)):
                x, y = float(m0.get(f, d) or 0), float(m.get(f, d) or 0)
                if x != y:
                    lines.append({"kind": "sound", "text": f"Music fades {word} over {y:g}s (was {x:g}s)"
                                  if y else f"Music no longer fades {word}"})
            return lines
        lines.append({"kind": "sound", "text": f"Music volume {round(float(m0.get('volume', 1)) * 100)}% → "
                                              f"{round(float(m.get('volume', 1)) * 100)}%" if only_volume and m
                      else "Music taken off the edit" if "track" in m and not m["track"]
                      else "Music under the edit changed"})
    return lines


# --------------------------------------------------------------------------
# session: the turn log
# --------------------------------------------------------------------------

@dataclass
class Turn:
    id: int
    kind: str                       # "chat" | "direct" | "check" (the AI checking its own edit)
    text: str                       # what the user said / did
    ops: list[dict]                 # as recorded (after first application)
    reply: str = ""
    question: str | None = None
    choices: list[str] = field(default_factory=list)
    direction: dict | None = None   # {"text", "themes", "labels"} when this turn set one
    undone: bool = False
    at: float = field(default_factory=time.time)
    cost: float | None = None       # dollars, when an AI answered this turn
    sheets: list[str] = field(default_factory=list)   # contact sheets the AI looked at (selfcheck.py)
    # whose change it is (intent.py): "hand", "asked", "tool:…", "pref:…", "machine:…"; "" = a turn from
    # before this was kept, neither held to the plan nor marked as hers, so it replays as it always did
    by: str = ""
    # filled by replay
    skipped: list[str] = field(default_factory=list)
    refused: list[str] = field(default_factory=list)  # what it wanted and the plan or her hand did not allow
    changes: list[dict] = field(default_factory=list)  # shot by shot (intent.changes)
    diff: dict | None = None
    lines: list[dict] = field(default_factory=list)


# Set once by the app: () -> (a name for the footage and rough cut as they stand, what to hold
# so the name stays true). None = every change replays the whole log.
STAMP = None


class Session:
    def __init__(self) -> None:
        self.turns: list[Turn] = []
        self.board: dict | None = None
        self.proposals: dict | None = None
        self._next = 1
        # Incremental updates (perf.py). `stamp` is set by whoever owns the session: a function
        # naming everything a replay reads besides the log (the footage, the rough cut). While
        # that name is what it was at the last full replay, a new turn is played onto the board
        # as it stands and the latest turn is undone by going back to the board before it --
        # the same boards a full replay gives, without redoing every earlier turn. No stamp
        # (a scratch session, the memos off): every change replays the whole log, as before.
        self.stamp = None           # this session's own, else the module's STAMP
        self._stamp = None
        self._held: tuple = ()
        self._with: tuple = (None, None)
        self._before: dict[int, tuple] = {}

    def _now(self) -> tuple:
        fn = self.stamp or STAMP
        if fn is None or not perf.on():
            return None, ()
        return fn()

    def _play(self, t: Turn, board: dict | None, proposals: dict | None, cat: Catalog, make_proposals) -> tuple:
        """One turn onto a board: each op is applied or skipped, never guessed."""
        t.skipped, t.diff, t.lines = [], None, []
        if t.direction is not None:
            proposals = make_proposals(t.direction)
        before = board
        recorded = []
        refused = made = False
        met: set[str] = set()
        t.refused, t.changes = [], []
        # an automatic step may not undo what the plan meant or what she did by hand (intent.py)
        barred = intent.screen(board, t.ops, t.by, cat, proposals, apply)
        for k, op in enumerate(t.ops):
            if refused:
                recorded.append(op)     # the music, look and words of a video that wasn't made
                continue
            if k in barred:
                if barred[k] not in t.refused:
                    t.refused.append(barred[k])
                    t.skipped.append(barred[k])     # said with the turn, like anything else that didn't land
                recorded.append(op)
                continue
            try:
                # an AI's turn may not re-dress the whole video over a locked scene; her own hand
                # may, and so may the rest of a turn that made a new video
                board, rec = apply(board, op, cat, proposals, new_id=lambda k=k, t=t: f"n{t.id}{chr(97 + k)}",
                                   whole_ok=made or t.kind not in ("chat", "check"))
                recorded.append(rec)
                made = made or op.get("op") == "choose_option"
            except LockError as e:
                # one line per locked scene, however many ops met it ("Skipped: that scene is locked")
                if e.scene not in met:
                    met.add(e.scene)
                    t.skipped.append(str(e))
                recorded.append(op)
                # a whole new video refused for a locked scene: nothing of that turn lands
                refused = op.get("op") == "choose_option"
            except OpError as e:
                t.skipped.append(str(e))
                recorded.append(op)
        t.ops = recorded
        if t.by == "hand" and before is not None and board is not before and not made:
            intent.mark(before, board)
        if t.by and not made:
            t.changes = intent.changes(before, board, cat)
        if t.ops:
            t.diff = diff(before, board)
            t.lines = describe(t.diff, before, board, t.ops)
        return board, proposals

    def replay(self, cat: Catalog, make_proposals) -> None:
        """Rebuild the board from the log."""
        self._stamp, self._held = self._now()
        self._with = (cat, make_proposals)
        board, proposals = None, None
        self._before = {}
        for t in self.turns:
            if t.undone:
                continue  # keeps its last diff, so the UI can show what Redo would bring back
            self._before[t.id] = (board, proposals)     # never edited: apply copies a board before changing it
            board, proposals = self._play(t, board, proposals, cat, make_proposals)
        self.board, self.proposals = board, proposals

    def _same(self, cat: Catalog, make_proposals) -> bool:
        """Nothing a replay reads besides the log has changed since the last full one."""
        name, _ = self._now()
        return name is not None and name == self._stamp and self._with[0] is cat and self._with[1] is make_proposals

    def add(self, turn_kwargs: dict, cat: Catalog, make_proposals) -> Turn:
        t = Turn(id=self._next, **turn_kwargs)
        self._next += 1
        self.turns.append(t)
        if self._same(cat, make_proposals):
            self._before[t.id] = (self.board, self.proposals)
            self.board, self.proposals = self._play(t, self.board, self.proposals, cat, make_proposals)
        else:
            self.replay(cat, make_proposals)
        return t

    def toggle(self, tid: int, cat: Catalog, make_proposals) -> None:
        hit = [i for i, t in enumerate(self.turns) if t.id == tid]
        for i in hit:
            self.turns[i].undone = not self.turns[i].undone
        # the latest live turn undone, or a turn brought back with nothing live after it: the
        # boards on either side of it are already here
        if len(hit) == 1 and self._same(cat, make_proposals) and not any(not t.undone for t in self.turns[hit[0] + 1:]):
            t = self.turns[hit[0]]
            if t.undone and tid in self._before:
                self.board, self.proposals = self._before.pop(tid)
                return
            if not t.undone:
                self._before[tid] = (self.board, self.proposals)
                self.board, self.proposals = self._play(t, self.board, self.proposals, cat, make_proposals)
                return
        self.replay(cat, make_proposals)

    def last_active(self) -> Turn | None:
        return next((t for t in reversed(self.turns) if not t.undone and t.ops), None)
