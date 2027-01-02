"""Why the edit is the way it is, kept on the storyboard itself.

Why this exists (sarah, 2027-01-02, Phase 2A). The storyboard held what
plays and nothing about why: an editor's reasons, where it opens and ends,
the feel it wanted from the music were written in a report nobody read, and
every later step re-decided them (a 4.0 s shot held on purpose became 4.9 and
then 2.4 s). This is not a planner. Three things already plan an edit --
the AI editor (editorial.py), a cut plan (cutplan.py, a model's or
direct.py's) and the rules (beats.py / vlog.py) -- and each now writes what
it meant in the one vocabulary below, on the board everything else reads:

    board["intent"]   the video: premise, manner, opening, ending, progression,
                      visual, music, words, and who decided (`by`)
    beat["intent"]    a scene: purpose, its link to the scene before, feeling,
                      pace, what is heard
    entry["intent"]   a shot: why it is here, its purpose, the moments in it
                      that must play, how short or long it may become, its
                      own sound, whether words may sit on it

A field is absent when nobody decided it: nothing here is filled in to look
complete, and a feeling the planner didn't see in the footage is not made
up. A board without any of it behaves exactly as it did.

**Every field has something that reads it** (`CONSUMERS`, and
tests/test_intent.py changes one at a time and looks at what moves).

**Who may change what** (`hurt`), from the strongest down:

    1. what can't be done (seconds that weren't filmed, the same seconds
       twice, a locked scene): board.py and the planners' checks, whoever asks
    2. what she did by hand: marked on the shot or the words she touched
    3. what she asked for in general: her profile ("pref"), a tool she
       pressed ("tool": Length, Too slow, a new song)
    4. what the plan meant: protected moments, the opening and the ending,
       then guidance (lengths, pace, words)
    5. what an automatic step would like ("machine": the beat, Smoother
       cuts, the self-check, the editor pass): only where none of the above
       says otherwise

A turn says who it is with `Turn.by`. Turns from before this have none: they
are neither held nor marked, so an old project replays to the same board.

**Every change after the plan is on record** (`changes`, `ledger`): which
step, which shot, from what to what, why, and what it wanted to do and was
not allowed to.

Every number is a prior.
"""

from __future__ import annotations

import copy
import re

MANNERS = ("story", "observational", "atmospheric", "funny", "personal", "uneventful")
QUIET = ("observational", "atmospheric", "uneventful")     # where little happening is the point
PROGRESSIONS = ("steady", "builds", "settles", "rises_and_falls")
FEELS = ("calm", "steady", "quick", "none")
LEVELS = ("low", "normal", "high")
WORDS = ("none", "few", "some")
LINKS = ("follows", "continues", "contrast", "callback")
PACES = ("quick", "steady", "linger")
HEARD = ("voice", "place", "music", "quiet")
PURPOSES = ("step", "opening", "moment", "reaction", "breath", "detail", "callback", "cover", "ending")
SOUNDS = ("keep", "under", "mute")

# What reads each field. A field with no line here doesn't belong in the schema.
CONSUMERS = {
    "video.premise": "the self-check is told what the video is about before it looks at the cut",
    "video.manner": "a quiet manner stops the self-check shortening or dropping shots for 'dragging'",
    "video.opening": "holds the first shot against every automatic step; told to the self-check",
    "video.ending": "holds the last shot against every automatic step; told to the self-check",
    "video.progression": "the energy the song is asked to have from start to end",
    "video.visual.mood": "a lean of the one look (moods.py) on the Make turn",
    "video.visual.cuts": "'plain' keeps automatic fades and transitions off the cuts",
    "video.music.feel": "the song's tempo and kind; 'none' makes the video without one",
    "video.music.like": "words the song's tags are matched against",
    "video.music.enters": "the shot the song comes in on; silence before it, its drop placed there",
    "video.music.out": "shots that play with no music",
    "video.music.leaves": "the shot the song has faded out by; silence after it",
    "video.music.level": "how loud the song sits",
    "video.words": "how many captions and titles may go on",
    "scene.purpose": "the scene's card, and the self-check",
    "scene.link": "how sound and picture cross into the scene; a callback may show a view again",
    "scene.feeling": "the self-check only, as something the footage was seen to have",
    "scene.pace": "'quick' may not be lengthened and 'linger' not shortened by an automatic step",
    "scene.sound": "the music's level and the shots' own sound over the scene",
    "shot.why": "the record of the edit, and the self-check",
    "shot.purpose": "a reaction, a breath and a moment are held; cover goes first when it must be shorter",
    "shot.moments": "seconds that must stay in the edit, uncut",
    "shot.flex": "the lengths an automatic step may give the shot (the beat, Smoother cuts)",
    "shot.sound": "the music steps down under 'keep'; no automatic step mutes it or turns it down",
    "shot.words": "'none' keeps automatic captions off the shot",
}

EPS = 0.04               # seconds: a frame and a bit, under what counts as a change
CALLBACK_SHARED_S = 0.2  # a callback shows a view again, never the same seconds
FEW_EVERY_S = 15.0       # "few" words: one line about this often... [prior]
FEW_MIN = 2              # ...and at least this many allowed
SONG_W = 0.16            # a song whose tags are of the feel asked for (over songs.VLOG_W, so it can win) [prior]
LIKE_W = 0.1             # ...and of the words the plan used [prior]
LEVEL_GAIN = {"low": 0.6, "normal": 1.0, "high": 1.4}
SCENE_MUSIC = {"voice": 0.08, "place": 0.35, "quiet": 0.0}     # the music's share of its level over such a scene [prior]
SCENE_PLACE = 0.35       # the place's own sound where a scene is the music's [prior]
ENTER_LEAD_S = 0.3       # the song is coming up this long before the cut it enters on, so the cut isn't a hole [prior]
LEAVE_S = 1.6            # the song fades over this long where it leaves
FEEL_TAGS = {
    "calm": ("calm", "ambient", "piano", "acoustic", "soft", "relax", "mellow", "dreamy", "slow", "peaceful", "lofi"),
    "steady": ("lofi", "chill", "indie", "folk", "jazz", "bossa", "groove", "vlog", "guitar"),
    "quick": ("upbeat", "happy", "funk", "pop", "groove", "disco", "dance", "energetic", "summer", "swing", "beats"),
}
FEEL_PACE = {"calm": "calm", "steady": "balanced", "quick": "fast"}


# --------------------------------------------------------------------------
# the vocabulary, cleaned
# --------------------------------------------------------------------------

def _say(x, n: int = 200) -> str:
    return " ".join(str(x or "").split())[:n]


def _one(x, allowed: tuple, plain: str | None = None):
    return x if x in allowed and x != plain else None


def _num(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v and abs(v) != float("inf") else None


def _tidy(d: dict) -> dict:
    return {k: v for k, v in d.items() if v not in (None, "", [], {})}


def video(by: str, **x) -> dict:
    """The video's intent, only what was decided. `music`: feel, like, enters,
    out, leaves, level, its shots named by board key."""
    m = x.get("music") or {}
    vis = x.get("visual") or {}
    from . import moods
    music = _tidy({"feel": _one(m.get("feel"), FEELS), "like": _say(m.get("like"), 80),
                   "enters": m.get("enters"), "leaves": m.get("leaves"),
                   "out": list(dict.fromkeys(k for k in m.get("out") or [] if k)),
                   "level": _one(m.get("level"), LEVELS, "normal")})
    return _tidy({"by": by, "premise": _say(x.get("premise"), 300), "manner": _one(x.get("manner"), MANNERS),
                  "opening": _say(x.get("opening")), "ending": _say(x.get("ending")),
                  "progression": _one(x.get("progression"), PROGRESSIONS),
                  "visual": _tidy({"mood": vis.get("mood") if vis.get("mood") in moods.MOODS else None,
                                   "cuts": _one(vis.get("cuts"), ("plain",)), "note": _say(vis.get("note"), 120)}),
                  "music": music, "words": _one(x.get("words"), WORDS)})


def scene(**x) -> dict:
    return _tidy({"purpose": _say(x.get("purpose")), "link": _one(x.get("link"), LINKS, "follows"),
                  "feeling": _say(x.get("feeling"), 60), "pace": _one(x.get("pace"), PACES, "steady"),
                  "sound": _one(x.get("sound"), HEARD)})


def shot(a: float, b: float, **x) -> dict:
    """A shot's intent over its window [a, b] of its clip. A moment is held to
    the window (what the plan doesn't show can't be protected); a reaction
    or a moment with no seconds named is the whole window; a breath may not
    get shorter than it was planned."""
    purpose = _one(x.get("purpose"), PURPOSES, "step")
    moments = []
    for m in x.get("moments") or []:
        if not isinstance(m, dict):
            continue
        lo, hi = _num(m.get("from")), _num(m.get("to"))
        if lo is None or hi is None:
            continue
        lo, hi = max(a, min(lo, hi)), min(b, max(lo, hi))
        if hi - lo >= 0.1:
            moments.append({"from": round(lo, 3), "to": round(hi, 3), "what": _say(m.get("what"), 80)})
    if not moments and purpose in ("reaction", "moment"):
        moments = [{"from": round(a, 3), "to": round(b, 3), "what": _say(x.get("why"), 80)}]
    d = b - a
    lo, hi = _num(x.get("shortest")) or 0.0, _num(x.get("longest")) or 0.0
    if purpose == "breath":
        lo = max(lo, d)
    flex = _tidy({"min": round(min(lo, d), 3) if lo > 0 else None, "max": round(max(hi, d), 3) if hi > 0 else None})
    return _tidy({"why": _say(x.get("why"), 120), "purpose": purpose, "moments": moments, "flex": flex,
                  "sound": _one(x.get("sound"), SOUNDS), "words": "none" if x.get("words") == "none" else None,
                  "by": x.get("by")})


# --------------------------------------------------------------------------
# reading it off a board
# --------------------------------------------------------------------------

def _bd():
    from . import board
    return board


def of(board: dict | None) -> dict:
    return (board or {}).get("intent") or {}


def _rows(board: dict | None) -> list[tuple[dict, dict]]:
    return [(bt, e) for bt in (board or {}).get("beats", []) for e in bt["shots"] if not e.get("gap")]


def any_on(board: dict | None) -> bool:
    return bool(of(board) or any(e.get("intent") or e.get("hand") or bt.get("intent") for bt, e in _rows(board))
                or (board or {}).get("hand_out") or any(o.get("hand") for o in (board or {}).get("overlays") or []))


def held(board: dict | None, by: str = "machine") -> set[str]:
    """Keys of the shots a step should plan around rather than try: the ones
    whose seconds it may not change. What `hurt` would refuse, known ahead."""
    key = _bd().key
    out = set()
    for bt, e in _rows(board):
        it = e.get("intent") or {}
        if "cut" in (e.get("hand") or []) or it.get("moments"):
            out.add(key(e))
        elif by == "machine" and (it.get("flex") or (bt.get("intent") or {}).get("pace") in ("quick", "linger")):
            out.add(key(e))
    return out


def _ends(board: dict) -> tuple[str | None, str | None]:
    key = _bd().key
    ks = [key(e) for _, e in _rows(board)]
    return (ks[0], ks[-1]) if ks else (None, None)


def fixed_places(board: dict | None) -> set[str]:
    """Keys that may not move or go: the opening and the ending, where the plan
    said what they are for, and shots she placed by hand."""
    key = _bd().key
    v = of(board)
    out = {key(e) for _, e in _rows(board) if "place" in (e.get("hand") or [])}
    a, z = _ends(board) if board else (None, None)
    return out | ({a} if v.get("opening") and a else set()) | ({z} if v.get("ending") and z else set())


def callbacks(board: dict | None) -> set[str]:
    """Keys of shots meant to show a view again: a repeat check leaves them."""
    key = _bd().key
    return {key(e) for bt, e in _rows(board)
            if (e.get("intent") or {}).get("purpose") == "callback" or (bt.get("intent") or {}).get("link") == "callback"}


# --------------------------------------------------------------------------
# who may change what
# --------------------------------------------------------------------------

RANK = {"machine": 0, "pref": 1, "tool": 2}        # anything else (her hand, what she asked the chat for, an old turn) isn't held


def rank(by: str | None) -> int | None:
    return RANK.get((by or "").split(":")[0])


def _covered(a: float, b: float, windows: list[tuple[float, float]]) -> bool:
    t = a
    for lo, hi in sorted(windows):
        if lo <= t + EPS and hi > t:
            t = hi
    return t >= b - EPS


def _name(e: dict, cat) -> str:
    s = cat.shots.get(e["id"]) if cat is not None else None
    return getattr(s, "clip_name", None) or "that shot"


def hurt(before: dict | None, after: dict | None, by: str, cat=None) -> str | None:
    """Why this change may not be made by this step, in plain words, or None.
    Compares the two boards, so it holds whatever op was used."""
    r = rank(by)
    if r is None or before is None or after is None or not any_on(before):
        return None
    bd = _bd()
    v = of(before)
    new = {bd.key(e): (bt, e) for bt, e in _rows(after)}
    number = {bd.key(e): i for i, (_, e) in enumerate(_rows(before), 1)}        # as the timeline numbers them
    windows: dict[str, list[tuple[float, float]]] = {}
    for _, e in _rows(after):
        if not e.get("teaser") and not e.get("freeze"):
            windows.setdefault(e["id"], []).append((e["start"], e["end"]))
    for bt, e in _rows(before):
        k, it, hand = bd.key(e), e.get("intent") or {}, e.get("hand") or []
        if not (it or hand or bt.get("intent")):
            continue
        who, got = f"shot {number[k]}", new.get(k)
        e2 = got[1] if got else None
        cut = e2 is None or abs(e2["start"] - e["start"]) > EPS or abs(e2["end"] - e["end"]) > EPS
        sped = e2 is not None and float(e2.get("speed") or 1.0) != float(e.get("speed") or 1.0)
        if hand and e2 is None:
            return f"{who} stays: you worked on that shot by hand"
        if "cut" in hand and (cut or sped):
            return f"{who} keeps its length: you cut it by hand"
        if "sound" in hand and any(e2.get(f) != e.get(f) for f in ("gain", "mute")):
            return f"{who} keeps its sound: you set it by hand"
        if it.get("moments") and (cut or sped):
            # a whole shot may go when a tool she pressed needs the room; it is never cut into
            if not (e2 is None and r >= RANK["tool"] and not windows.get(e["id"])):
                lost = [m for m in it["moments"] if not _covered(m["from"], m["to"], windows.get(e["id"], []))]
                if lost or sped:
                    what = (lost or it["moments"])[0].get("what")
                    return f"{who} keeps its moment" + (f" ({what})" if what else "")
        if r >= RANK["tool"] or e2 is None or not cut and not sped and not _sound_moved(e, e2):
            continue
        d, d2 = bd.seq_dur(e), bd.seq_dur(e2)
        fx = it.get("flex") or {}
        if r == 0:
            if fx.get("min") and d2 < fx["min"] - EPS and d2 < d - EPS:
                return f"{who} is meant to last at least {fx['min']:.1f} s"
            if fx.get("max") and d2 > fx["max"] + EPS and d2 > d + EPS:
                return f"{who} is meant to last at most {fx['max']:.1f} s"
            pace = (bt.get("intent") or {}).get("pace")
            if pace == "linger" and d2 < d - 0.15:
                return f"“{bt.get('title') or 'that scene'}” is meant to linger"
            if pace == "quick" and d2 > d + 0.15:
                return f"“{bt.get('title') or 'that scene'}” is meant to be quick"
        if it.get("sound") == "keep" and (e2.get("mute") or float(e2.get("gain") or 1.0) < 0.8 * float(e.get("gain") or 1.0)):
            return f"{who} is there for its sound"
        if it.get("sound") == "mute" and e.get("mute") and not e2.get("mute"):
            return f"{who} is meant to be silent"
    if r < RANK["tool"]:
        (a0, z0), (a1, z1) = _ends(before), _ends(after)
        if v.get("opening") and a0 and a0 != a1:
            return f"the opening stays ({v['opening']})"
        if v.get("ending") and z0 and z0 != z1:
            return f"the ending stays ({v['ending']})"
        why = _cuts_hurt(before, after, r)
        if why:
            return why
    placed = [bd.key(e) for _, e in _rows(before) if "place" in (e.get("hand") or [])]
    if placed:
        # a shot she put somewhere keeps its neighbours on neither side for certain, but never changes places with another she placed
        # or leaves the part she put it in
        home = {bd.key(e): bt["id"] for bt, e in _rows(before)}
        for k in placed:
            if k in new and new[k][0]["id"] != home[k]:
                return f"shot {number[k]} stays where you put it"
        if [k for k in new if k in placed] != placed:
            return "the order you set by hand stays"
    gone = set(before.get("hand_out") or [])
    if gone:
        was = {e["id"] for _, e in _rows(before)}
        for _, e in _rows(after):
            if e["id"] in gone and e["id"] not in was:
                return f"a shot of {_name(e, cat)} stays out: you took it out by hand"
    return _words_hurt(before, after, r)


def _sound_moved(e: dict, e2: dict) -> bool:
    return any(e.get(f) != e2.get(f) for f in ("gain", "mute"))


def _named_joins(board: dict) -> dict[str, str]:
    """Cuts the plan spoke about: shot key before the cut -> what it asked for."""
    bd = _bd()
    out = {}
    beats = [bt for bt in board.get("beats", []) if any(not e.get("gap") for e in bt["shots"])]
    for a, b in zip(beats, beats[1:]):
        link = (b.get("intent") or {}).get("link")
        if link in ("continues", "contrast"):
            out[bd.key([e for e in a["shots"] if not e.get("gap")][-1])] = link
    return out


def _cuts_hurt(before: dict, after: dict, r: int) -> str | None:
    """A blend put by an automatic step on a cut the plan wanted plain."""
    pa, pz = before.get("picture_joins") or {}, after.get("picture_joins") or {}
    al, zl = before.get("picture_all"), after.get("picture_all")
    fresh = {k for k, j in pz.items() if j != pa.get(k) and (j or {}).get("kind") not in (None, "cut")}
    whole = zl != al and (zl or {}).get("kind") not in (None, "cut")
    named = _named_joins(before)
    hit = (fresh & set(named)) or ({k for k in named if (pz.get(k) or {}).get("kind") != "cut"} if whole else set())
    if hit:
        k = sorted(hit)[0]
        return ("that cut is meant to be hard: the next scene is a contrast" if named[k] == "contrast"
                else "that cut is meant to run straight on into the next scene")
    if r == 0 and (fresh or whole) and (of(before).get("visual") or {}).get("cuts") == "plain":
        return "the cuts are meant to be plain"
    return None


def _words_hurt(before: dict, after: dict, r: int) -> str | None:
    from . import overlays as ov
    a, z = before.get("overlays") or [], after.get("overlays") or []
    now = {o["id"]: o for o in z}
    alive = {_bd().key(e) for _, e in _rows(after)} | {bt["id"] for bt in after.get("beats", [])}
    for o in a:
        n = now.get(o["id"])
        # words go with the shot they hang off; words she wrote are not changed or taken off any other way
        if o.get("hand") and (o.get("anchor", {}).get("id") in alive or o.get("anchor", {}).get("to") == "edit"):
            if n is None or n.get("text") != o.get("text") or n.get("sub") != o.get("sub"):
                return f"“{o.get('text') or 'that line'}” stays: you wrote it"
    if r > 0:
        return None
    had = {o["id"] for o in a}
    new = [o for o in z if o["id"] not in had]
    if not new:
        return None
    if of(before).get("words") == "none":
        return "this video is meant to have no words on it"
    quiet = {_bd().key(e) for _, e in _rows(after) if (e.get("intent") or {}).get("words") == "none"}
    if quiet:
        _, spans, _ = ov._spans(after)
        for o in ov.resolve(after):
            if o["id"] not in had:
                for k in quiet & set(spans):
                    if min(o["end"], spans[k][1]) - max(o["start"], spans[k][0]) > 0.25:
                        return "that shot is meant to play without words"
    return None


def screen(board: dict | None, ops: list[dict], by: str, cat, proposals, apply) -> dict[int, str]:
    """The ops of one automatic turn that may not land, {index: why}. The two
    trims that slide one shot's window are judged together, so a refused
    slide never leaves half of itself behind."""
    if rank(by) is None or not any_on(board):
        return {}
    bd = _bd()
    out: dict[int, str] = {}
    k = 0
    while k < len(ops):
        op = ops[k]
        if op.get("op") == "choose_option":
            return out          # a new video: what the last one meant no longer applies
        n = k + 1
        while op.get("op") == "trim" and n < len(ops) and ops[n].get("op") == "trim" and ops[n].get("shot") == op.get("shot"):
            n += 1
        trial, landed = board, False
        for j in range(k, n):
            try:
                trial, _ = apply(trial, copy.deepcopy(ops[j]), cat, proposals, new_id=lambda j=j: f"screen{j}")
                landed = True
            except bd.OpError:
                continue        # said when the turn is played
        why = hurt(board, trial, by, cat) if landed else None
        if why:
            out.update({j: why for j in range(k, n)})
        else:
            board = trial
        k = n
    return out


# --------------------------------------------------------------------------
# her hand
# --------------------------------------------------------------------------

def mark(before: dict | None, after: dict | None) -> None:
    """After a change she made herself: note it on what she touched (in place
    on `after`), so no later step undoes it. `cut`: its seconds or speed;
    `place`: moved or put in by her; `sound`: its level. `hand_out`: shots
    she took out, so nothing brings them back by itself."""
    if before is None or after is None:
        return
    bd = _bd()
    old = {bd.key(e): (bt["id"], e) for bt, e in _rows(before)}
    new = {bd.key(e): (bt["id"], e) for bt, e in _rows(after)}
    both = [k for k in old if k in new]
    now = [k for k in new if k in old]
    moved = {k for k in both if old[k][0] != new[k][0]}
    if [k for k in both] != now:
        moved |= bd._stay_put_moved([k for k in both], now)

    def note(e: dict, what: str) -> None:
        e["hand"] = sorted(set(e.get("hand") or []) | {what})
    for k, (_, e) in new.items():
        if k not in old:
            note(e, "place")
            continue
        o = old[k][1]
        if abs(o["start"] - e["start"]) > 1e-3 or abs(o["end"] - e["end"]) > 1e-3 or o.get("speed") != e.get("speed"):
            note(e, "cut")
            _trim_moments(e)
        if k in moved:
            note(e, "place")
        if _sound_moved(o, e):
            note(e, "sound")
    gone = {o["id"] for _, o in old.values()} - {e["id"] for _, e in new.values()}
    out = [i for i in dict.fromkeys(list(before.get("hand_out") or []) + sorted(gone))
           if i not in {e["id"] for _, e in new.values()}]
    after.pop("hand_out", None)
    if out:
        after["hand_out"] = out
    was = {o["id"]: o for o in before.get("overlays") or []}
    for o in after.get("overlays") or []:
        if {k: x for k, x in o.items() if k != "hand"} != {k: x for k, x in (was.get(o["id"]) or {}).items() if k != "hand"}:
            o["hand"] = True


def _trim_moments(e: dict) -> None:
    """Her cut outranks the plan: a moment she cut into is what she left of it."""
    it = e.get("intent")
    if not it:
        return
    it.pop("flex", None)
    kept = [{**m, "from": max(m["from"], e["start"]), "to": min(m["to"], e["end"])} for m in it.get("moments") or []]
    kept = [m for m in kept if m["to"] - m["from"] >= 0.1]
    if kept:
        it["moments"] = kept
    else:
        it.pop("moments", None)


def on_split(first: dict, second: dict) -> None:
    """A shot cut in two: each half keeps the moments that play in it, and
    neither keeps a length meant for the whole."""
    for f in ("intent", "hand"):
        if first.get(f):
            second[f] = copy.deepcopy(first[f])
    for e in (first, second):
        if e.get("intent"):
            _trim_moments(e)


# --------------------------------------------------------------------------
# what the plan asked of the song
# --------------------------------------------------------------------------

def song(fp: dict, v: dict) -> dict:
    """The fingerprint the song is scored against, with the plan's own feel
    and progression in it."""
    import numpy as np

    from . import bed
    m = v.get("music") or {}
    out = dict(fp)
    if m.get("feel") in FEEL_PACE:
        out["bpm"] = bed.PACE_BPM[FEEL_PACE[m["feel"]]]
    p = v.get("progression")
    n = bed.ENERGY_POINTS
    if p == "builds":
        out["energy"] = [round(float(x), 3) for x in np.linspace(0.2, 1.0, n)]
    elif p == "settles":
        out["energy"] = [round(float(x), 3) for x in np.linspace(1.0, 0.25, n)]
    elif p == "rises_and_falls":
        out["energy"] = [round(float(x), 3) for x in 0.25 + 0.75 * np.sin(np.linspace(0, np.pi, n))]
    return out


def song_lean(v: dict):
    """lean(track): more for a song tagged with the feel and the words the plan used."""
    from . import songs
    m = v.get("music") or {}
    feel = FEEL_TAGS.get(m.get("feel") or "", ())
    like = [w for w in re.findall(r"[a-z][a-z-]{2,}", (m.get("like") or "").lower()) if w not in _PLAIN]

    def lean(t) -> float:
        text = songs._words(t)
        x = SONG_W if any(w in text for w in feel) else 0.0
        if like:
            x += LIKE_W * min(1.0, 2 * sum(w in text for w in like) / len(like))
        return x
    return lean


_PLAIN = {"the", "and", "with", "for", "but", "not", "too", "very", "something", "music", "song", "feel", "under", "like", "little"}


def opening_at(doc: dict | None):
    """plan -> the second the song's drop belongs at, when the plan says which
    shot it comes in on; None when it doesn't."""
    k = ((doc or {}).get("video") or {}).get("music", {}).get("enters")
    if not k:
        return None

    def at(plan) -> float | None:
        t = 0.0
        for p in plan.picks:
            if p.shot.id == k:
                return t
            t += p.duration
        return None
    return at


def silences(board: dict | None) -> list[list[float]]:
    """Where the music is down or out because the plan says so, in edit
    seconds *as the edit stands now*: the plan names shots, so a pause stays
    on its shot when something before it gets shorter."""
    v = of(board)
    m = v.get("music") or {}
    if not board:
        return []
    bd = _bd()
    rows, t, spans, scenes = [], 0.0, {}, []
    for bt in board.get("beats", []):
        t0 = t
        for j, e in enumerate(bt["shots"]):
            d = bd.seq_dur(e)
            spans[bd.key(e)] = (t, t + d)
            if e.get("freeze") and j and bt["shots"][j - 1].get("id") == e["id"]:
                k = bd.key(bt["shots"][j - 1])
                spans[k] = (spans[k][0], t + d)       # its last frame held is still that shot
            t += d
        g = SCENE_MUSIC.get((bt.get("intent") or {}).get("sound"))
        if g is not None and t > t0:
            scenes.append([t0, t, g])
    if not m and not scenes:
        return []
    if m.get("enters") in spans and spans[m["enters"]][0] > 0.05:
        rows.append([0.0, max(0.0, spans[m["enters"]][0] - ENTER_LEAD_S), 0.0])
    for k in m.get("out") or []:
        if k in spans:
            rows.append([*spans[k], 0.0])
    if m.get("leaves") in spans and spans[m["leaves"]][1] < t - 0.05:
        end = spans[m["leaves"]][1]
        # a fade, in steps the mixer's own ramps join up
        rows += [[max(0.0, end - LEAVE_S * s), end, g] for s, g in ((1.0, 0.6), (0.6, 0.3), (0.3, 0.12))]
        rows.append([end, t, 0.0])
    return [[round(a, 3), round(b, 3), g] for a, b, g in rows + scenes if b - a > 0.02]


def mix(board: dict | None) -> dict | None:
    """The board's music as the mixer should play it: its own dips and the
    plan's silences. What preview and export both read."""
    m = (board or {}).get("music")
    if not m:
        return m
    more = silences(board)
    return {**m, "duck": [list(d) for d in m.get("duck") or []] + more} if more else m


# --------------------------------------------------------------------------
# fewer words
# --------------------------------------------------------------------------

# Lines any video could have: they say a mood nobody said, or nothing. The quiet
# default is no line at all (sarah 2027-01-01: "only what the footage shows or she
# said"). Her own lines and words that were spoken are never tested against this.
STOCK = tuple(re.compile(p) for p in (
    r"\b(slow|lazy|cozy|cosy|soft|perfect) (mornings?|days?|sundays?|afternoons?|evenings?|nights?)\b",
    r"\b(taking|take) (it|things) (slow|easy)\b", r"\blittle (break|things?|moments?|escape|reset)\b",
    r"\bneeded (this|that)\b", r"\b(good|best) (vibes?|times?|days?|company)\b", r"\bvibes?\b",
    r"\b(a |the )?(little|bit) (bit )?of (everything|this)\b", r"\b(living|loving|enjoying) (my|the|this|life|every)\b",
    r"\bmain character\b", r"\bromantici[sz]", r"\bself[- ]care\b", r"\bsoaking (it|up|in)\b", r"\bmaking memories\b",
    r"\b(day|weekend|week) in (my|the) life\b", r"\bget(ting)? away\b", r"\boff duty\b", r"\bjust (because|us|me)\b",
    r"\bsee(ing)? where (i|we|it|the)\b", r"\b(the )?journey\b", r"\badventures?\b", r"\bexplor(e|ing) (the|a|new)\b",
    r"\bwalk with me\b", r"\bcome with (me|us)\b", r"\b(feeling|felt) \w+\b", r"\bgrateful\b", r"\bblessed\b", r"\bmagic(al)?\b",
    r"\b(until|til|till) next time\b", r"\bthat'?s (a|it|all)\b", r"\bending (with|on)\b",
))
_SMALL = {"the", "a", "an", "my", "to", "in", "at", "on", "of", "for", "and", "one", "more", "with", "ok", "first", "last", "then",
          "back", "out", "up", "it", "this", "that", "some", "now", "here", "before", "after", "day", "i", "we", "me"}


def stock(text: str) -> bool:
    t = " ".join(re.sub(r"[^\w' -]", " ", (text or "").lower()).split())
    return any(p.search(t) for p in STOCK)


def _content(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[^\W\d_]{3,}", (text or "").lower()):
        if w not in _SMALL:
            out.add(re.sub(r"(ing|ed|es|s)$", "", w) or w)
    return out


def _informs(text: str) -> bool:
    """A time, a date, or a name: something the picture doesn't say."""
    return bool(re.search(r"\d", text or "") or re.search(r"(?<!^)(?<![.!?] )\b[A-Z][a-z]+", text or ""))


def fewer(ops: list[dict], level: str | None, seconds: float, hers: set[str] = frozenset(),
          spoken: set[str] = frozenset()) -> tuple[list[dict], list[dict]]:
    """The Make turn's words held to what the plan (or the quiet default, "few")
    allows. -> (ops, what was left off and why). Never touches a line she wrote.
    A scene's title goes on only when it earns its place like any other line,
    and a line under a title only when it tells a time, a place, or her words."""
    level = level or "few"
    own = {" ".join(h.lower().split()) for h in hers if h}
    words = [o for o in ops if o.get("op") == "add_overlay" and o.get("kind") in ("heading", "caption", "part")]
    off: list[dict] = []
    keep: list[tuple[int, int, dict]] = []
    said: set[str] = set()

    def mine(x: str) -> bool:
        return " ".join((x or "").lower().split()) in own or (x or "") in spoken
    for n, o in enumerate(words):
        text, sub = o.get("text") or "", o.get("sub") or ""
        if level == "none" and not mine(text) and not mine(sub):
            off.append({"text": text, "why": "the plan asked for no words"})
            continue
        if o["kind"] == "heading" and sub and not (mine(sub) or _informs(sub) and not stock(sub)):
            off.append({"text": sub, "why": "a line under a title that adds no time, place or words of yours"})
            o = {**o, "sub": ""}
            sub = ""
        if not (mine(text) or mine(sub)):
            if stock(text) and not (o["kind"] == "part" and sub):
                off.append({"text": text, "why": "a stock line any video could have"})
                continue
            c = _content(text)
            if c and c & said:
                off.append({"text": text, "why": "says again what a line before it said"})
                continue
        said |= _content(text)
        score = 3 if mine(text) or mine(sub) else 2 if _informs(text) or _informs(sub) else 1
        keep.append((score, n, o))
    most = len(keep) if level == "some" else max(FEW_MIN, round(seconds / FEW_EVERY_S))
    hers_n = sum(1 for s, _, _ in keep if s == 3)
    chosen = [x for x in keep if x[0] == 3]
    rest = [x for x in keep if x[0] < 3]
    while rest and len(chosen) < max(most, hers_n):
        # the one that tells the most, then the one furthest from the lines already on
        best = max(rest, key=lambda x: (x[0], min((abs(x[1] - c[1]) for c in chosen), default=99), -x[1]))
        rest.remove(best)
        chosen.append(best)
    off += [{"text": o.get("text") or o.get("sub"), "why": f"few words: {most} lines are enough for {seconds:.0f} s"} for _, _, o in rest]
    stay = {n: o for _, n, o in chosen}
    out, n = [], 0
    for o in ops:
        if o.get("op") == "add_overlay" and o.get("kind") in ("heading", "caption", "part"):
            if n in stay:
                out.append(stay[n])
            n += 1
        else:
            out.append(o)
    return out, off


# --------------------------------------------------------------------------
# onto the Make turn
# --------------------------------------------------------------------------

def finish(ops: list[dict], doc: dict | None, seconds: float, hers: set[str] = frozenset(),
           spoken: set[str] = frozenset(), keep_words: bool = False) -> list[dict]:
    """A Make turn with its plan's intent written on the board it makes, and
    carried out: the sound and picture across the scene changes it spoke
    about, its lean of the look, the song's level, how many words. `doc` =
    {"video", "scenes": {beat id: …}, "shots": {shot key: …}}. What it
    left off is on the first op's `changes`. `keep_words`: a reel she chose or a style of
    hers sets the words."""
    doc = doc or {}
    v = doc.get("video") or {}
    out = [dict(o) for o in ops]
    log: list[dict] = []
    first = next((o for o in out if o.get("op") == "choose_option" and isinstance(o.get("snapshot"), dict)), None)
    if first is None:
        return out
    bd = _bd()
    snap = first["snapshot"] = copy.deepcopy(first["snapshot"])
    if v:
        snap["intent"] = copy.deepcopy(v)
    for bt in snap["beats"]:
        it = (doc.get("scenes") or {}).get(bt["id"])
        if it:
            bt["intent"] = copy.deepcopy(it)
        for e in bt["shots"]:
            it = (doc.get("shots") or {}).get(bd.key(e))
            if it and not e.get("teaser"):
                e["intent"] = copy.deepcopy(it)
                _trim_moments_only(e)
    named = _named_joins(snap)
    plain = (v.get("visual") or {}).get("cuts") == "plain"
    kept = []
    for o in out:
        if (o.get("op") == "set_transition" and o.get("kind") not in (None, "cut")
                and (plain or o.get("shot") in named)):
            log.append({"what": "fade left off", "shot": o.get("shot"),
                        "why": "the plan's cuts are plain" if plain else "the plan runs these scenes together" if named[o["shot"]] == "continues"
                        else "the plan sets these scenes against each other"})
            continue
        kept.append(o)
    out = kept
    for k, link in named.items():
        out.append({"op": "set_join", "shot": k, "sound": "cut" if link == "contrast" else "carry_out"})
    lv = LEVEL_GAIN.get((v.get("music") or {}).get("level") or "normal", 1.0)
    has_song = False
    for o in out:
        if o.get("op") == "set_music" and o.get("track"):
            has_song = True
            if lv != 1.0:
                o["gain"] = round(float(o.get("gain", 1.0)) * lv, 3)
    if has_song:
        # a scene that is the music's: its own sound sits low, a shot kept for its sound aside
        for bt in snap["beats"]:
            if (bt.get("intent") or {}).get("sound") == "music":
                ks = {bd.key(e) for e in bt["shots"] if not e.get("gap") and (e.get("intent") or {}).get("sound") != "keep"}
                low = {o["shot"]: o["gain"] for o in out if o.get("op") == "set_shot" and "gain" in o and o.get("shot") in ks}
                out += [{"op": "set_shot", "shot": k, "gain": SCENE_PLACE} for k in sorted(ks) if low.get(k, 1.0) > SCENE_PLACE]
    mood = (v.get("visual") or {}).get("mood")
    if mood:
        out.append({"op": "set_mood", "all": True, "mood": mood})
    if not keep_words:
        out, off = fewer(out, v.get("words"), seconds, hers, spoken)
        log += [{"what": "words left off", "text": x["text"], "why": x["why"]} for x in off]
        mute = {k for k, it in (doc.get("shots") or {}).items() if it.get("words") == "none"}
        first_of = {bt["id"]: bd.key(bt["shots"][0]) for bt in snap["beats"] if bt["shots"]}
        for o in [o for o in out if o.get("op") == "add_overlay"
                  and ((o.get("anchor") or {}).get("id") in mute or first_of.get(o.get("beat")) in mute)]:
            out.remove(o)
            log.append({"what": "words left off", "text": o.get("text"), "why": "the plan keeps words off that shot"})
    first["changes"] = log
    return out


def _trim_moments_only(e: dict) -> None:
    flex = (e.get("intent") or {}).get("flex")
    _trim_moments(e)
    if flex:
        e["intent"]["flex"] = flex


def from_rules(plan, told: dict | None = None) -> dict:
    """What the rules know of their own reasons (Pick.why, Pick.job), as
    guidance and never as protection: they measured, nobody meant it. What
    she said in the talk is hers, and is held: her highlight's seconds, and
    the ending she asked for."""
    told = told or {}
    hers = set(told.get("boost") or {})
    shots = {}
    jobs = {"setup": None, "step": None, "detail": "detail", "talk": None, "payoff": None, "signoff": "ending", "hook": "opening"}
    for p in plan.picks:
        lit = p.shot.id in hers
        it = shot(p.start, p.end, why=p.why, purpose="moment" if lit else jobs.get(p.job or ""), by="you" if lit else None)
        if it:
            shots.setdefault(p.shot.id, it)
    v = video("rules", ending="you asked for a quiet ending" if told.get("quiet_end") else "")
    return {"video": v, "scenes": {}, "shots": shots}


def from_cutplan(plan: dict, keys: list[tuple[str, str]]) -> dict:
    """A cut plan (cutplan.py) in the same words. Its concept is the premise,
    the shots it keeps for their sound are its moments, and a shot it did
    not mark free keeps its length."""
    from . import cutplan
    c = next((c for c in plan.get("concepts") or [] if c.get("name") == plan.get("chosen")), None) or {}
    flat = cutplan.shots_of(plan)
    at = {s["n"]: k for s, (_, k) in zip(flat, keys)}
    shots, scenes = {}, {}
    for s, (_, k) in zip(flat, keys):
        d = s["out"] - s["in"]
        give = cutplan.BEAT_NUDGE_S if s.get("free") else 0.0
        shots[k] = shot(s["in"], s["out"], why=s.get("purpose"), purpose="reaction" if s["sound"] == "keep" else None,
                        sound=s["sound"], shortest=d - give, longest=d + give)
    for n, sc in enumerate(plan["scenes"], 1):
        scenes[f"r{n}"] = scene(purpose=sc.get("purpose"), **{f: sc.get(f) for f in ("link", "feeling", "pace")}, sound=sc.get("heard"))
    m = plan["music"]
    music = {"feel": m.get("feel") if m.get("feel") in FEELS else None, "like": None if m.get("feel") == "none" else m.get("feel"), "enters": at.get(m["starts_at_shot"]) if m["starts_at_shot"] > 1 else None,
             "out": [at[n] for n in m["out_for_shots"] if n in at]}
    return {"video": video("rules" if plan.get("direction") else "model", premise=c.get("idea"), opening=c.get("opening"), ending=c.get("ending"),
                           music=music, **{f: plan.get(f) for f in ("manner", "progression", "words")}),
            "scenes": {k: s for k, s in scenes.items() if s}, "shots": {k: s for k, s in shots.items() if s}}


# --------------------------------------------------------------------------
# the record
# --------------------------------------------------------------------------

STAGES = {
    "machine:agent": "Editor pass", "machine:check": "Self-check", "machine:smooth": "Smoother cuts", "machine:repeats": "Repeat check",
    "machine:bed": "Music under the edit", "machine:screen": "Check of the exported file", "machine:vibe": "The vibe you picked",
    "pref:profile": "Your profile", "tool": "A tool you pressed", "hand": "You", "asked": "You, in words",
}


def changes(before: dict | None, after: dict | None, cat=None) -> list[dict]:
    """What one step did to the shots and the words, shot by shot."""
    if before is None or after is None:
        return []
    bd = _bd()
    old = {bd.key(e): (bt["id"], e) for bt, e in _rows(before)}
    new = {bd.key(e): (bt["id"], e) for bt, e in _rows(after)}
    out = []

    def row(k: str, e: dict, what: str, **x) -> None:
        out.append({"what": what, "shot": k, "clip": _name(e, cat), **x})
    span = lambda e: [round(e["start"], 2), round(e["end"], 2)]  # noqa: E731
    for k, (b0, e) in old.items():
        if k not in new:
            row(k, e, "taken out", was=span(e))
            continue
        b1, e2 = new[k]
        if abs(e["start"] - e2["start"]) > 0.005 or abs(e["end"] - e2["end"]) > 0.005:
            row(k, e2, "seconds changed", was=span(e), now=span(e2))
        if b0 != b1:
            row(k, e2, "moved to another scene", was=b0, now=b1)
        for f in ("speed", "gain", "mute"):
            if e.get(f) != e2.get(f):
                row(k, e2, f"{f} changed", was=e.get(f), now=e2.get(f))
    for k, (_, e) in new.items():
        if k not in old:
            row(k, e, "put in", now=span(e))
    both, now = [k for k in old if k in new], [k for k in new if k in old]
    if both != now:
        for k in sorted(bd._stay_put_moved(both, now), key=now.index):
            if old[k][0] == new[k][0]:
                row(k, new[k][1], "moved")
    ow = {o["id"]: o for o in before.get("overlays") or []}
    nw = {o["id"]: o for o in after.get("overlays") or []}
    out += [{"what": "words taken off", "text": o.get("text")} for i, o in ow.items() if i not in nw]
    out += [{"what": "words put on", "text": o.get("text")} for i, o in nw.items() if i not in ow]
    out += [{"what": "words changed", "was": ow[i].get("text"), "now": o.get("text")} for i, o in nw.items()
            if i in ow and ow[i].get("text") != o.get("text")]
    a, z = (before.get("music") or {}).get("track"), (after.get("music") or {}).get("track")
    if a != z:
        out.append({"what": "song changed", "was": a, "now": z})
    return out


def ledger(session) -> list[dict]:
    """Every step since the plan: {stage, by, why, changes, refused}."""
    out = []
    for t in session.turns:
        if t.undone or not (t.ops or t.refused):
            continue
        plan = next((o for o in t.ops if o.get("op") == "choose_option"), None)
        row = {"turn": t.id, "stage": STAGES.get(t.by) or t.text or "Edit", "by": (t.by or "").split(":")[0] or None,
               "why": t.reply or t.text, "refused": list(t.refused)}
        if plan is not None:
            out.append({**row, "stage": "The plan", "changes": []})
            if plan.get("changes"):
                out.append({**row, "stage": "Putting the plan on the timeline", "why": "checks, the song's beat, and how many words",
                            "changes": plan["changes"], "refused": []})
            continue
        out.append({**row, "changes": list(t.changes)})
    return out


def brief(board: dict | None, numbers: dict[str, int] | None = None) -> str:
    """The plan in words, for whoever looks at the cut next (selfcheck.py).
    `numbers`: shot key -> its number on the timeline."""
    v = of(board)
    if not any_on(board):
        return ""
    bd = _bd()
    n = numbers or {bd.key(e): i for i, (_, e) in enumerate(_rows(board), 1)}
    m = v.get("music") or {}
    lines = ["WHAT THIS CUT IS MEANT TO BE. The editor who planned it decided this on purpose. Judge the cut against it: "
             "a pause, a held shot or a view shown again that is named here is a decision, not a mistake."]
    for label, x in (("About", v.get("premise")), ("Manner", v.get("manner")), ("Opens", v.get("opening")), ("Ends", v.get("ending")),
                     ("Goes", (v.get("progression") or "").replace("_", " "))):
        if x:
            lines.append(f"{label}: {x}.")
    if v.get("manner") in QUIET:
        lines.append("Little happening is the point here; do not shorten or drop a shot only because nothing much changes in it.")
    if m:
        at = lambda k: f"shot {n[k]}" if k in n else "a shot no longer here"  # noqa: E731
        bits = [x for x in (m.get("feel"), m.get("like"), f"comes in on {at(m['enters'])}" if m.get("enters") else "",
                            "silent over " + ", ".join(at(k) for k in m["out"]) if m.get("out") else "",
                            f"gone after {at(m['leaves'])}" if m.get("leaves") else "") if x]
        lines.append("Music: " + "; ".join(bits) + ".")
    for bt in (board or {}).get("beats", []):
        s = bt.get("intent") or {}
        rows = [(n.get(bd.key(e)), e.get("intent") or {}, e.get("hand")) for e in bt["shots"] if not e.get("gap")]
        if s:
            bits = [s.get("purpose"), f"{s['link']} the scene before" if s.get("link") == "continues" else
                    f"a {s['link']} to an earlier scene" if s.get("link") else "", f"feels {s['feeling']}" if s.get("feeling") else "",
                    f"pace: {s['pace']}" if s.get("pace") else "", f"heard: {s['sound']}" if s.get("sound") else ""]
            lines.append(f"Scene “{bt.get('title')}”: " + "; ".join(x for x in bits if x) + ".")
        for k, it, hand in rows:
            bits = [it.get("why"), it.get("purpose") or "", "the creator set this shot by hand: leave it" if hand else "",
                    "must stay whole: " + "; ".join(f"{m_['from']:.1f}-{m_['to']:.1f} s {m_.get('what', '')}".strip() for m_ in it["moments"])
                    if it.get("moments") else ""]
            bits = [x for x in bits if x]
            if bits and k:
                lines.append(f"- shot {k}: " + "; ".join(bits))
    return "\n".join(lines)


def public(board: dict | None) -> dict | None:
    """The storyboard with its reasons, for the page and for anyone asking."""
    if not any_on(board):
        return None
    bd = _bd()
    return {"video": of(board), "scenes": [
        {"beat": bt["id"], "title": bt.get("title"), **(bt.get("intent") or {}),
         "shots": [{"shot": bd.key(e), "start": e["start"], "end": e["end"], **(e.get("intent") or {}),
                    **({"hand": e["hand"]} if e.get("hand") else {})} for e in bt["shots"] if not e.get("gap")]}
        for bt in board.get("beats", [])]}
