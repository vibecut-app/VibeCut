"""The storyboard as the place the creator and the app share.

Why this exists (the Story Director brief, section 9; plan P0 item 4): the
edit screen shows shots and seconds, which is how an editor's hands see a
video. A creator thinks in scenes -- "the pottery class", "the walk home" --
and in what each one is for. Until now the app's own account of the scenes
(the Director's names, what she said about each) lived in a talk before the
cut, and the board's parts were titled by whatever made them ("Hook",
"r3"). This module reads the board as scenes a person would name:

- **names**: a part made by Make is given the Director's scene title where
  every clip of it is from one scene of the day (`name_parts`, on the Make
  turn's own board), so the scene has one name everywhere: on its card,
  over the timeline, in History, and in what the chat model reads. A part
  that got its name another way keeps it (her own retitle always does);
  where the Director has a name for it, the card offers it as one click.
- **cards**: one per part of the board as it is. Its name, its seconds,
  its shots, the words on screen during it, whether her own voice plays
  over it, and what it is for. The purpose is only ever hers: her words
  from the talk, or the answer she tapped ("The highlight", "A quiet
  ending"). Where she said nothing, the card says nothing. Nothing here is
  stored: the cards are read from the board on every request, so a change
  on the timeline is a change on the cards.
- **the lock** is board state (`board.lock_scene`) and is enforced in
  `board.apply`, where every op lands. What this module adds is the one
  edit that replaces the whole board: a new Make. `carry` puts the locked
  parts into the new video exactly as they were -- shots, trims, name,
  words, her voice over them -- and moves the new cut's own times (lines,
  where the music dips, transition sounds) around them. If it can't, it
  raises and nothing changes.

Every number is a prior.
"""

from __future__ import annotations

import copy
import math

from . import board as bd
from . import overlays as ov

LINES_MAX = 3            # lines of on-screen words a card shows [prior]
OPENERS = ("Hook", "Opening", "Coming up")   # parts that are a role in the video, not a stop of the day
MIN_REMAKE_S = 8.0       # the least a new Make is asked to cut around locked scenes [prior]


class CantKeep(Exception):
    """A new video could not be built around the locked scenes."""


# --------------------------------------------------------------------------
# cards
# --------------------------------------------------------------------------

def _clips_of(beat: dict) -> list[str]:
    return list(dict.fromkeys(e["id"].split(":")[0] for e in beat["shots"] if e.get("id")))


def _tags(fact: dict, chips: dict) -> str | None:
    """The answer she tapped or the reading she left standing, as its button reads."""
    m = fact.get("means") or {}
    label = next((lab for c, lab, _ in chips.get(fact.get("kind"), []) if c == fact.get("chip")), None)
    if label and m:
        return label
    if m.get("highlight"):
        return "The highlight"
    if m.get("ending") == "quiet":
        return "A quiet ending"
    if m.get("ending") == "say":
        return "Something to say at the end"
    return label


def purpose(clips: list[str], facts: list[dict], scs: list[dict]) -> dict | None:
    """What a part is for, from what she said about its footage: her words
    first, else the answer she tapped. None when she said nothing about it
    (a purpose is never made up), or only that it should be left out."""
    from . import director
    mine = [f for f in facts if set(director.clips_of(f, scs)) & set(clips) and not (f.get("means") or {}).get("leave_out")]
    if not mine:
        return None
    said = next((f for f in mine if (f.get("text") or "").strip()), None)
    tag = next((t for t in (_tags(f, director.CHIPS) for f in mine) if t), None)
    if said is None and tag is None:
        return None
    f = said or mine[0]
    return {"text": (said.get("text") or "").strip() if said else "", "tag": tag, "fact": f["id"],
            "said": f.get("said"), "read": f.get("read")}


def scene_of(beat: dict, scs: list[dict]) -> dict | None:
    """The scene of the day a part is cut from: every clip of it is that scene's."""
    clips = _clips_of(beat)
    return next((s for s in scs if clips and set(clips) <= set(s["clips"])), None)


def name_parts(snapshot: dict, scs: list[dict]) -> int:
    """Give a new board's parts the names the Director gave their scenes
    ("Pottery class", not "Afternoon"), in place. An opener is a role, not a
    stop of the day, and keeps its own; so does a part cut from more than
    one scene, or from a scene the Director could only name by the hour.
    -> how many were named."""
    n = 0
    for bt in snapshot.get("beats", []):
        sc = scene_of(bt, scs)
        if sc and sc.get("named") and bt.get("title") not in OPENERS and bt.get("title") != sc["title"]:
            bt["title"] = sc["title"]
            n += 1
    return n


def cards(board: dict | None, cat, scs: list[dict] | None = None, facts: list[dict] | None = None,
          renamed: set[str] | frozenset = frozenset()) -> list[dict]:
    """One card per part of the board, in playing order. `scs`: the
    Director's scenes of the day; `facts`: what she said; `renamed`: parts
    she titled herself, for which no other name is offered."""
    if not board:
        return []
    scs, facts = scs or [], facts or []
    lk = set(bd.locked(board))
    words = ov.resolve(board)
    snd = board.get("sound") or {}
    # her voice, either way it got there: a file or a talk's answer on a strip (add_audio), or a take
    # recorded over the video (add_voice, mic.py) -- (start, end) in the edit's seconds
    spoken = [(float(s["at"]), float(s["at"]) + (float(s["end"]) - float(s["start"])) / float(s.get("speed") or 1.0))
              for s in snd.get("strips") or [] if s.get("role") == "voice" and not s.get("mute")]
    spoken += [(float(v["at"]), float(v["at"]) + float(v["dur"])) for v in snd.get("voice") or [] if not v.get("mute")]
    out: list[dict] = []
    t = 0.0
    for n, bt in enumerate(board["beats"]):
        dur = sum(bd.seq_dur(e) for e in bt["shots"])
        a, z = t, t + dur
        clips = _clips_of(bt)
        sc = scene_of(bt, scs)
        own = bt.get("title") or f"Part {n + 1}"
        # the Director's name for it, offered when the part goes by another (one click = retitle_beat)
        offer = bool(sc and sc.get("named") and bt["id"] not in renamed and own not in OPENERS and own != sc["title"])
        shots = []
        for e in bt["shots"]:
            s = cat.shots.get(e["id"]) if (cat is not None and e.get("id")) else None
            shots.append({"key": bd.key(e), "thumb": s.thumb if s else "", "seconds": round(bd.seq_dur(e), 2),
                          "gap": bd.is_gap(e)})
        # a line that starts within two frames of the scene's end is the next scene's (a made
        # video's lines were once pinned a frame early: overlays.CUT_SNAP)
        last = n == len(board["beats"]) - 1
        on_screen = [o for o in words if (o.get("text") or "").strip()
                     and a - 2 * ov.FRAME - 1e-6 <= o["start"] < (z + 1e-6 if last else z - 2 * ov.FRAME - 1e-6)]
        voice = [1 for v0, v1 in spoken if v0 < z - 1e-6 and v1 > a + 1e-6]
        out.append({
            "id": bt["id"], "n": n, "title": own, "suggest": sc["title"] if offer else None,
            "scene": sc["id"] if sc else None, "time": (sc or {}).get("time") or "", "place": (sc or {}).get("place"),
            # an opener is cut from a scene of the day: say which, so "Hook" isn't the whole story
            "from": sc["title"] if (sc and sc.get("named") and own in OPENERS) else None,
            "start": round(a, 3), "end": round(z, 3), "seconds": round(dur, 2),
            "shots": shots, "clips": clips,
            "lines": [o["text"].strip() for o in on_screen[:LINES_MAX]], "more_lines": max(0, len(on_screen) - LINES_MAX),
            "voice": bool(voice), "purpose": purpose(clips, facts, scs),
            "locked": bt["id"] in lk,
            # what the lock holds: "all" (the scene as she approved it), or the parts she narrowed it to
            "holds": (None if bt["id"] not in lk else "all" if bd.lock_parts(board, bt["id"]) == bd.LOCK_PARTS
                      else list(bd.lock_parts(board, bt["id"]))),
        })
        t = z
    return out


def in_the_way(board: dict | None, ops: list[dict], cat, proposals: dict | None) -> list[str]:
    """The locked scenes these ops would change, by name: what a hand edit
    is asked about before it lands ("this scene is locked — change it
    anyway?"). Worked out on a copy; nothing is logged."""
    hit: list[str] = []
    trial = board
    for k, op in enumerate(ops):
        try:
            trial, _ = bd.apply(trial, op, cat, proposals, new_id=lambda k=k: f"trial{k}")
        except bd.LockError as e:
            if e.scene not in hit:
                hit.append(e.scene)
        except (bd.OpError, ov.OverlayError):
            continue
    return hit


# --------------------------------------------------------------------------
# a new Make around the locked scenes
# --------------------------------------------------------------------------

def kept(board: dict | None) -> dict:
    """What a new Make has to plan around: the locked parts' clips (the new
    cut leaves them alone, so no moment plays twice) and their seconds."""
    lk = set(bd.locked(board))
    beats = [bt for bt in (board or {}).get("beats", []) if bt["id"] in lk]
    return {"ids": [bt["id"] for bt in beats], "titles": [bt.get("title") or "a scene" for bt in beats],
            "clips": {c for bt in beats for c in _clips_of(bt)},
            "seconds": round(sum(bd.seq_dur(e) for bt in beats for e in bt["shots"]), 3)}


def _when(beat: dict, cat):
    ts = [cat.shots[e["id"]].when for e in beat["shots"] if e.get("id") in cat.shots and cat.shots[e["id"]].when]
    return min(ts) if ts else None


SNAP_S = 1 / 30          # a time this close before a scene change is that scene change (times are rounded to 0.01 s upstream)


def _shifted(t: float, cuts: list[tuple[float, float]]) -> float:
    """A time in the new cut alone -> the same moment once the locked
    scenes are in: later by every locked scene that sits at or before it.
    A line written for "where the next scene starts" must land on that
    scene, not on the last frame of the locked one before it, so a time a
    frame short of the join counts as the join, and the answer never
    rounds back into the locked scene."""
    shift = 0.0
    for at, d in sorted(cuts):
        if at <= t + SNAP_S:
            t, shift = max(t, at), shift + d
    # + 1 ms once shifted: the board's own sums are floats, and 2.97 + 4.0 is a hair past 6.97
    return round(math.ceil((t + shift) * 1000 - 1e-6) / 1000 + (0.001 if shift else 0.0), 3)


def _spans(a: float, b: float, cuts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """[a, b) of the new cut alone, as it lies once the locked scenes are
    in: one stretch, or several where a locked scene falls inside it."""
    marks = [a] + sorted(at for at, _ in cuts if a + SNAP_S < at < b - SNAP_S) + [b]
    return [(_shifted(x, cuts), round(_shifted(x, cuts) + (y - x), 3)) for x, y in zip(marks, marks[1:])]


def carry(old: dict | None, ops: list[dict], cat) -> tuple[list[dict], list[str]]:
    """A Make's ops with the locked parts of `old` in the new video exactly
    as they were. -> (ops, the kept scenes' names). Raises CantKeep when the
    new video can't be built around them; the caller then changes nothing.

    The new cut was planned without the locked scenes' clips, so its own
    times are for a shorter video: words placed by time, where the music
    dips and the transition sounds all move later by the locked scenes
    before them. What is not redone: the cuts after a locked scene were
    fitted to the beat without it, so they sit on the beat only if the
    locked scene happens to be a whole number of beats long."""
    lk = bd.locked(old)
    if not lk:
        return ops, []
    if not ops or ops[0].get("op") != "choose_option" or not isinstance(ops[0].get("snapshot"), dict):
        raise CantKeep("this way of making the video can't keep a locked scene in place")
    snap = copy.deepcopy(ops[0]["snapshot"])
    keep = [copy.deepcopy(bt) for bt in old["beats"] if bt["id"] in lk]
    keys = {bd.key(e) for bt in keep for e in bt["shots"]}
    ids = {e["id"] for bt in keep for e in bt["shots"] if e.get("id")}

    # nothing the locked scenes show plays a second time in the new cut
    gone: set[str] = set()
    for bt in snap["beats"]:
        for e in list(bt["shots"]):
            if bd.key(e) in keys or e.get("id") in ids:
                gone.add(bd.key(e))
                bt["shots"].remove(e)
    snap["beats"] = [bt for bt in snap["beats"] if bt["shots"]]
    if not snap["beats"]:
        raise CantKeep("there is nothing left to cut once the locked scenes are kept — unlock one, or add clips")

    # a new part can't share a locked part's id: the lock and its words go by id
    taken = {bt["id"] for bt in keep}
    ren: dict[str, str] = {}
    for bt in snap["beats"]:
        if bt["id"] in taken:
            nid, k = f"{bt['id']}.2", 2
            while nid in taken or any(x["id"] == nid for x in snap["beats"]):
                k += 1
                nid = f"{bt['id']}.{k}"
            ren[bt["id"]] = nid
            bt["id"] = nid
        taken.add(bt["id"])

    # where each locked scene goes: her opening stays the opening, her ending
    # the ending, anything else where it falls in the day
    new = list(snap["beats"])
    keep_ids = {bt["id"] for bt in keep}
    # what opens the new video (a teaser, then the hook) stays in front of anything placed by the day's order
    openers: set[str] = set()
    for x in new[:-1]:
        if x.get("title") not in OPENERS:
            break
        openers.add(x["id"])
    first_id, last_id = old["beats"][0]["id"], old["beats"][-1]["id"]
    order = list(new)
    floor = 0
    for bt in keep:
        if bt["id"] == first_id:
            pos = 0
        elif bt["id"] == last_id:
            pos = len(order)
        else:
            w = _when(bt, cat)
            pos = len(order)
            for i in range(len(order)):
                x = order[i]
                if x["id"] in keep_ids or x["id"] in openers:
                    continue
                wx = _when(x, cat)
                if w is not None and wx is not None and wx > w:
                    pos = i
                    break
        pos = max(pos, floor)
        order.insert(pos, bt)
        floor = pos + 1

    # the new cut's own clock -> the video's, once the locked scenes are in
    cuts: list[tuple[float, float]] = []
    t_new = t_all = 0.0
    start: dict[str, float] = {}
    for bt in order:
        d = sum(bd.seq_dur(e) for e in bt["shots"])
        if bt["id"] in keep_ids:
            cuts.append((t_new, d))
            start[bt["id"]] = t_all
        else:
            t_new += d
        t_all += d

    # what rides with a locked scene: its words, its graphics, how its sound
    # crosses its cuts, the sound taken off its shots, her voice over it
    old_start: dict[str, tuple[float, float]] = {}
    t = 0.0
    for bt in old["beats"]:
        d = sum(bd.seq_dur(e) for e in bt["shots"])
        if bt["id"] in lk:
            old_start[bt["id"]] = (t, t + d)
        t += d

    def mine(o: dict) -> bool:
        a = o.get("anchor") or {}
        return (a.get("to") == "beat" and a.get("id") in lk) or (a.get("to") == "shot" and a.get("id") in keys)

    for field in ("overlays", "graphics"):
        rode = [copy.deepcopy(o) for o in old.get(field) or [] if mine(o)]
        if rode:
            snap[field] = list(snap.get(field) or []) + rode
    for field in ("joins", "picture_joins"):
        rode = {k: copy.deepcopy(v) for k, v in (old.get(field) or {}).items() if k in keys}
        if rode:
            snap[field] = {**(snap.get(field) or {}), **rode}
    snd = old.get("sound") or {}
    off = [k for k in snd.get("off") or [] if k in keys]
    strips = []
    for s in snd.get("strips") or []:
        home = next((i for i, (a, z) in old_start.items() if a - 1e-6 <= float(s["at"]) < z - 1e-6), None)
        if s.get("from") in keys or (home is not None and s.get("path")):
            s2 = copy.deepcopy(s)
            if home is not None:
                s2["at"] = round(start[home] + float(s["at"]) - old_start[home][0], 3)
            strips.append(s2)
    takes = []          # recorded over the video (add_voice): a take that starts over a locked scene stays over it
    for v in snd.get("voice") or []:
        home = next((i for i, (a, z) in old_start.items() if a - 1e-6 <= float(v["at"]) < z - 1e-6), None)
        if home is not None:
            takes.append({**copy.deepcopy(v), "at": round(start[home] + float(v["at"]) - old_start[home][0], 3)})
    if off or strips or takes:
        cur = snap.get("sound") or {"off": [], "strips": []}
        snap["sound"] = {**cur, "off": list(cur.get("off") or []) + off, "strips": list(cur.get("strips") or []) + strips}
        if takes:
            snap["sound"]["voice"] = list(cur.get("voice") or []) + takes
    snap["beats"] = order
    snap["locked"] = [bt["id"] for bt in order if bt["id"] in lk]

    out: list[dict] = [{**ops[0], "snapshot": snap}]
    for op in ops[1:]:
        op = copy.deepcopy(op)
        if op.get("shot") in gone or op.get("shot") in keys:
            continue                                   # about a shot the new cut no longer has, or one that is locked
        a = op.get("anchor")
        if isinstance(a, dict) and a.get("to") == "shot" and (a.get("id") in gone or a.get("id") in keys):
            continue
        if op.get("beat") in ren:
            op["beat"] = ren[op["beat"]]
        if isinstance(a, dict) and a.get("to") == "beat" and a.get("id") in ren:
            op["anchor"] = {**a, "id": ren[a["id"]]}
        if op.get("op") == "add_overlay" and "anchor" not in op and op.get("start") is not None:
            op["start"] = _shifted(float(op["start"]), cuts)
        if op.get("op") == "set_music":
            if op.get("duck"):
                op["duck"] = [[x, y, *d[2:]] for d in op["duck"] for x, y in _spans(float(d[0]), float(d[1]), cuts)]
            if op.get("sfx"):
                op["sfx"] = [{**fx, "at": _shifted(float(fx["at"]), cuts)} for fx in op["sfx"]]
        out.append(op)
    return out, [bt.get("title") or "a scene" for bt in keep]
