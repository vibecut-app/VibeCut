"""Versions of a video: the same clips, cut more than one way.

A creator who likes the video but wonders about it shorter, in the other
frame, or without the music shouldn't have to risk the one she has to find
out. A version is a second project record that shares its parent's clips
and starts from a copy of its turn log, its brief and its talk with the
Director. From there the two are separate edits: a change to one is a turn
in that one's log and nothing else. The first video of a line is the
"Original"; branching reads it and never writes to it.

What a version shares, copies or starts without, and why:

- **Clips: shared.** The record holds clip ids and the paths of the files
  as filmed; no footage, index or thumbnail is copied or written.
- **The turn log, the brief, the rough cut's choices, this video's own
  rules, the Director's talk: copied.** They are the edit. Copied, so each
  version can go its own way from the same point.
- **Her recordings in the video's own folder** (`projects.folder`: a
  recorded voiceover's takes, spoken answers to the Director): **linked,
  not copied.** The version's folder gets its own names for the same files
  (hard links, so not a byte is duplicated; a plain copy where the disk
  can't link) and the copied log and talk point at those names. Sharing
  the parent's paths would have been simpler and wrong: "forget what I
  said" in one version deletes the recording, and the other version's
  video would go silent where it was used.
- **Exports: not carried.** An export is a file made from one edit. Each
  version lists only what was exported from it, and every export record
  names the version it came from (`app.api_export_status`), so what was
  posted can be tied back to the edit that made it.
- **Events, the review queue: not carried.** They are what happened to
  that video (what AI cost, what was shared, notes waiting); a copy would
  count them twice. The version's first event says where it came from.

Comparing two versions reads their two boards and says what differs in
plain words: length, opening shot, scenes, look, music, captions, frame.
No scores: which is better is hers to say. `moment` finds the same point
of the story in the other version (the same seconds of the same shot,
else the same clip, else the same scene, else the same share of the way
through), so a switch mid-playback lands where she was.

Out of scope, on purpose: re-edits per platform beyond what Make already
does per frame, and the AI proposing versions by itself.
"""

from __future__ import annotations

import copy
import os
import shutil
import time
import uuid
from pathlib import Path

from . import board as bd
from . import projects as pj

ORIGINAL = "Original"
NAME_MAX = 40
SAME_S = 0.5            # two lengths, or two openings of one clip, closer than this are the same [prior]


class VersionError(Exception):
    pass


class NeedsConfirm(VersionError):
    """Deleting the Original: only after a clear yes."""


def family_of(p: pj.Project) -> str:
    return p.family or p.id


def name_of(p: pj.Project) -> str:
    return (p.version or "").strip() or ORIGINAL


def is_original(p: pj.Project) -> bool:
    return family_of(p) == p.id


_SEEN: dict[str, tuple[int, pj.Project]] = {}


def everyone() -> list[pj.Project]:
    """Every saved project, read again only when its file has changed: the
    session names the open video's versions on every request, and a record
    carries its whole log. The records are shared between calls, so a
    caller that changes one saves it (which is what makes it read again)."""
    out: list[pj.Project] = []
    try:
        files = list(os.scandir(pj.DIR))
    except OSError:
        return out
    for f in files:
        if not f.name.endswith(".json"):
            continue
        stamp = f.stat().st_mtime_ns
        hit = _SEEN.get(f.name)
        if hit is None or hit[0] != stamp:
            try:
                hit = (stamp, pj.load(f.name[:-5]))
            except pj.ProjectError:
                continue
            _SEEN[f.name] = hit
        out.append(hit[1])
    for gone in set(_SEEN) - {f.name for f in files}:
        del _SEEN[gone]
    return out


def members(fid: str, live: pj.Project | None = None, everyone_: list[pj.Project] | None = None) -> list[pj.Project]:
    """Every version of one video: the Original first, then as they were
    made. `live` is the open project's record, which is newer than disk."""
    out = [p for p in (everyone_ if everyone_ is not None else everyone()) if family_of(p) == fid
           and (live is None or p.id != live.id)]
    if live is not None and family_of(live) == fid:
        out.append(live)
    return sorted(out, key=lambda p: (not is_original(p), p.created))


def main_of(ms: list[pj.Project]) -> pj.Project | None:
    """The one Home shows for the family: the one she named, else the
    Original, else the oldest left."""
    marked = [p for p in ms if p.main]
    return marked[-1] if marked else (ms[0] if ms else None)


def mark_main(rows: list[dict]) -> list[dict]:
    """Home's rows (Project.summary): exactly one `main` per family."""
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r["family"], []).append(r)
    for rs in by.values():
        rs.sort(key=lambda r: (not r["original"], r["created"]))
        marked = [r for r in rs if r["main"]]
        pick = marked[-1] if marked else rs[0]
        for r in rs:
            r["main"] = r is pick
            r["versions"] = len(rs)
    return rows


def rename_family(fid: str, name: str, live: pj.Project | None = None) -> None:
    """The video's own name is one for all its versions."""
    for p in members(fid, live=live):
        if p.name != name or p.auto_name:
            p.name, p.auto_name = name, False
            if p is not live:
                pj.save(p, touch=False)


def clean_name(name: str, ms: list[pj.Project], but: str | None = None) -> str:
    name = " ".join((name or "").split())[:NAME_MAX]
    if not name:
        raise VersionError("Give this version a name.")
    if any(name_of(p).casefold() == name.casefold() for p in ms if p.id != but):
        raise VersionError(f"There's already a version called “{name}”.")
    return name


def suggest_name(ms: list[pj.Project]) -> str:
    taken = {name_of(p).casefold() for p in ms}
    n = len(ms) + 1
    while f"version {n}" in taken:
        n += 1
    return f"Version {n}"


# ---- branching -------------------------------------------------------------

def _own_folder(pid: str) -> Path:
    # not projects.folder(): that makes the folder, and reading mustn't write
    return pj.DIR / pid


def _link_folder(src: Path, dst: Path) -> int:
    """The parent's own files under the version's own names: hard links
    (no bytes copied), a copy where the disk can't link."""
    n = 0
    if not src.is_dir():
        return n
    for root, _, files in os.walk(src):
        out = dst / Path(root).relative_to(src)
        out.mkdir(parents=True, exist_ok=True)
        for f in files:
            a, b = Path(root) / f, out / f
            if b.exists():
                continue
            try:
                os.link(a, b)
            except OSError:
                shutil.copy2(a, b)
            n += 1
    return n


def _repoint(x, old: str, new: str):
    """Every path under the parent's own folder, as the version's."""
    if isinstance(x, str):
        return new + x[len(old):] if x.startswith(old) else x
    if isinstance(x, list):
        return [_repoint(v, old, new) for v in x]
    if isinstance(x, dict):
        return {k: _repoint(v, old, new) for k, v in x.items()}
    return x


def branch(parent: pj.Project, name: str, before: int | None = None) -> pj.Project:
    """A new version of `parent`, saved. `before` = a turn id: the edit as
    it was before that step (the log up to it), else the edit as it is.
    `parent` must be as it stands (the caller saves the open project
    first); it is read and never written."""
    ms = members(family_of(parent), live=parent)
    name = clean_name(name, ms)
    turns = copy.deepcopy(parent.turns)
    if before is not None:
        ids = [t["id"] for t in turns]
        if before not in ids:
            raise VersionError("That step isn't in this video's history any more.")
        turns = turns[:ids.index(before)]
    kept = {str(t["id"]) for t in turns}
    prefs = copy.deepcopy(parent.prefs or {"project": [], "decisions": {}})
    prefs["decisions"] = {k: v for k, v in (prefs.get("decisions") or {}).items() if str(k) in kept}
    snap = copy.deepcopy(parent.snapshot or {})
    if before is not None:
        # an earlier edit has another first shot and length: left out so it is read again from the log
        snap = {k: v for k, v in snap.items() if k in ("duration", "cover")}
    now = time.time()
    new = pj.Project(
        id=uuid.uuid4().hex[:12], name=parent.name, auto_name=parent.auto_name, created=now,
        clips=dict(parent.clips), turns=turns,
        # ids go on from the parent's, so a step taken here never reuses the id of one left behind
        next_turn=parent.next_turn,
        workflow=copy.deepcopy(parent.workflow), cut_overrides=dict(parent.cut_overrides),
        cut_targets=dict(parent.cut_targets), cut_windows=copy.deepcopy(parent.cut_windows),
        brief=copy.deepcopy(parent.brief), import_errors=copy.deepcopy(parent.import_errors),
        prefs=prefs, snapshot=snap, director=copy.deepcopy(parent.director),
        family=family_of(parent), version=name,
        parent={"id": parent.id, "name": name_of(parent), "before": before, "at": now},
        events=[{"kind": "version", "at": now, "from": parent.id, "from_name": name_of(parent), "before": before}])
    src, dst = _own_folder(parent.id), _own_folder(new.id)
    if _link_folder(src, dst):
        old, mine = str(src) + os.sep, str(dst) + os.sep
        new.turns = _repoint(new.turns, old, mine)
        new.director = _repoint(new.director, old, mine)
    pj.save(new)
    return new


def rename(p: pj.Project, name: str, ms: list[pj.Project]) -> str:
    p.version = clean_name(name, ms, but=p.id)
    return p.version


def may_delete(p: pj.Project, ms: list[pj.Project], confirm: bool = False) -> None:
    if len(ms) <= 1:
        raise VersionError("This is the only version of this video. To remove the video itself, delete it from Home.")
    if is_original(p) and not confirm:
        raise NeedsConfirm("This is the Original, the video the others were made from. Delete it anyway?")


# ---- comparing two versions ------------------------------------------------

def _rows(board: dict | None) -> list[dict]:
    """Every entry in playing order with where it sits in the edit."""
    out, t = [], 0.0
    for b in (board or {}).get("beats", []):
        for e in b["shots"]:
            d = bd.seq_dur(e)
            out.append({"beat": b["id"], "title": b.get("title", ""), "e": e, "t0": t, "dur": d,
                        "gap": bd.is_gap(e), "clip": None if bd.is_gap(e) else str(e["id"]).split(":")[0]})
            t += d
    return out


def _total(rows: list[dict]) -> float:
    return rows[-1]["t0"] + rows[-1]["dur"] if rows else 0.0


def _mmss(s: float) -> str:
    s = int(s)      # whole seconds passed, as the player and the cards write a length
    return f"{s // 60}:{s % 60:02d}"


def _secs(s: float) -> str:
    s = round(s)
    return f"{s} s" if s < 60 else (f"{s // 60} min" + (f" {s % 60} s" if s % 60 else ""))


def facts(board: dict | None, brief: dict | None = None) -> dict:
    """What a board is, in the terms two versions are compared in."""
    rows = _rows(board)
    scenes = [b for b in (board or {}).get("beats", []) if b["id"] != bd.TEASER_BEAT]
    first = next((r for r in rows if not r["gap"]), None)
    ovs = (board or {}).get("overlays") or []
    music = (board or {}).get("music") or {}
    # to a tenth, as the cards at Home and the version rows read it (projects.snapshot_of)
    return {"seconds": round(_total(rows), 1), "scenes": len(scenes), "shots": sum(1 for r in rows if not r["gap"]),
            "teaser": any(b["id"] == bd.TEASER_BEAT for b in (board or {}).get("beats", [])),
            "opening": None if first is None else {"shot": first["e"]["id"], "clip": first["clip"],
                                                   "start": round(float(first["e"]["start"]), 2)},
            "look": (board or {}).get("look"),
            "music": music.get("track"),
            "captions": "off" if not ovs else "subtitles" if any(o.get("heard") for o in ovs) else "on",
            "frame": ((brief or {}).get("style") or {}).get("format")}


FRAME_WORDS = {"short": "a vertical short", "tall": "vertical", "wide": "wide"}


def differences(a: dict, b: dict, an: str, bn: str, clip_name=None, look_name=None, song_name=None) -> list[dict]:
    """What differs between two versions, from `facts` of each, as plain
    lines. Only what is different is said; two identical edits give an
    empty list. The three callables turn ids into the names she knows
    (a clip's file name, a look's name, a song's title)."""
    clip_name = clip_name or (lambda c: c)
    look_name = look_name or (lambda l: l)
    song_name = song_name or (lambda s: s)
    out: list[dict] = []

    def say(what: str, text: str) -> None:
        out.append({"what": what, "text": text, "a": a.get(what), "b": b.get(what)})

    d = b["seconds"] - a["seconds"]
    if abs(d) >= SAME_S:
        say("seconds", f"{bn} is {_secs(abs(d))} {'longer' if d > 0 else 'shorter'}: {_mmss(b['seconds'])} against {_mmss(a['seconds'])}.")
    oa, ob = a.get("opening"), b.get("opening")
    if oa and ob and (oa["shot"] != ob["shot"] or abs(oa["start"] - ob["start"]) >= SAME_S):
        if oa["clip"] == ob["clip"]:
            say("opening", f"They open on the same clip ({clip_name(oa['clip'])}) at different moments.")
        else:
            say("opening", f"They open on different shots: {clip_name(oa['clip'])} in {an}, {clip_name(ob['clip'])} in {bn}.")
    if a["teaser"] != b["teaser"]:
        say("teaser", f"Only {an if a['teaser'] else bn} opens with a few glimpses of what's coming.")
    if a["scenes"] != b["scenes"]:
        def n(k: int) -> str:
            return f"{k} scene{'s' * (k != 1)}"
        say("scenes", f"{an} has {n(a['scenes'])}, {bn} has {n(b['scenes'])}.")
    if a["look"] != b["look"]:
        def lk(l) -> str:
            return look_name(l) if l else "no look"
        say("look", f"The look: {lk(a['look'])} in {an}, {lk(b['look'])} in {bn}.")
    if a["music"] != b["music"]:
        if a["music"] and b["music"]:
            say("music", f"A different song: “{song_name(a['music'])}” in {an}, “{song_name(b['music'])}” in {bn}.")
        else:
            say("music", f"Only {an if a['music'] else bn} has music.")
    if a["captions"] != b["captions"]:
        words = {"off": "has no captions", "on": "has captions", "subtitles": "has subtitles of what's said"}
        say("captions", f"{an} {words[a['captions']]}, {bn} {words[b['captions']]}.")
    if a.get("frame") and b.get("frame") and a["frame"] != b["frame"]:
        say("frame", f"The frame: {an} is {FRAME_WORDS.get(a['frame'], a['frame'])}, {bn} is {FRAME_WORDS.get(b['frame'], b['frame'])}.")
    return out


def _source_at(r: dict, t: float) -> float:
    """The second of the clip showing at edit time `t` inside row `r`."""
    e = r["e"]
    if bd.is_freeze(e):
        return float(e["start"])
    off = max(0.0, min(r["dur"], t - r["t0"])) * float(e.get("speed") or 1.0)
    return float(e["end"]) - off if e.get("reverse") else float(e["start"]) + off


def _edit_at(r: dict, src: float) -> float:
    """Where source second `src` plays inside row `r` (held to its ends)."""
    e = r["e"]
    if bd.is_freeze(e):
        return r["t0"]
    src = max(float(e["start"]), min(float(e["end"]), src))
    off = (float(e["end"]) - src if e.get("reverse") else src - float(e["start"])) / float(e.get("speed") or 1.0)
    return r["t0"] + max(0.0, min(r["dur"], off))


HOW = {"moment": "the same moment", "shot": "the same shot", "clip": "the same clip", "scene": "the same scene",
       "share": "the same way through"}


def moment(a: dict | None, b: dict | None, t: float) -> dict:
    """The point of board `b` that tells the same part of the story as
    second `t` of board `a`: {"t", "how"}. In order: the same seconds of
    the same shot; that shot, at its nearest end; another shot of the same
    clip, the nearest in the clip's own time; the same scene, as far
    through it; the same share of the whole video."""
    ra, rb = _rows(a), _rows(b)
    ta, tb = _total(ra), _total(rb)
    if not ra or not rb:
        return {"t": 0.0, "how": "share"}
    t = max(0.0, min(float(t), ta))
    cur = next((r for r in ra if r["t0"] <= t < r["t0"] + r["dur"]), ra[-1])

    def done(x: float, how: str) -> dict:
        return {"t": round(max(0.0, min(x, max(0.0, tb - bd.FRAME))), 3), "how": how}

    if not cur["gap"]:
        src = _source_at(cur, t)
        tease = bool(cur["e"].get("teaser"))
        # a glimpse in the opening is matched to a glimpse first, the body to the body
        same = sorted((r for r in rb if not r["gap"] and r["e"]["id"] == cur["e"]["id"]),
                      key=lambda r: bool(r["e"].get("teaser")) != tease)
        for r in same:
            if float(r["e"]["start"]) - 1e-3 <= src <= float(r["e"]["end"]) + 1e-3:
                return done(_edit_at(r, src), "moment")

        def away(r: dict) -> float:
            return max(float(r["e"]["start"]) - src, src - float(r["e"]["end"]), 0.0)
        if same:
            return done(_edit_at(min(same, key=away), src), "shot")
        clip = [r for r in rb if r["clip"] == cur["clip"]]
        # shots of one clip count their seconds on the clip's own clock, so "nearest" is meaningful
        if clip:
            return done(_edit_at(min(clip, key=away), src), "clip")
    scene = [r for r in rb if r["beat"] == cur["beat"]] or [
        r for r in rb if cur["title"] and r["title"].casefold() == cur["title"].casefold()]
    if scene:
        mine = [r for r in ra if r["beat"] == cur["beat"]]
        a0, a1 = mine[0]["t0"], mine[-1]["t0"] + mine[-1]["dur"]
        b0, b1 = scene[0]["t0"], scene[-1]["t0"] + scene[-1]["dur"]
        return done(b0 + (t - a0) / max(a1 - a0, 1e-6) * (b1 - b0), "scene")
    return done(t / max(ta, 1e-6) * tb, "share")


# ---- a scene from one version into another ---------------------------------

def scenes_of(board: dict | None, here: dict | None, cat: bd.Catalog | None = None) -> list[dict]:
    """The parts of another version's board, each with whether this edit
    can take it and what that would do here."""
    rows = _rows(board)
    mine = {b["id"]: b for b in (here or {}).get("beats", [])}
    out = []
    for b in (board or {}).get("beats", []):
        rs = [r for r in rows if r["beat"] == b["id"]]
        shots = [r for r in rs if not r["gap"]]
        missing = cat is not None and any(r["e"]["id"] not in cat.shots for r in shots)
        twin = mine.get(b["id"])
        same = twin is not None and twin.get("title") == b.get("title") and [
            {k: v for k, v in e.items()} for e in twin["shots"]] == b["shots"]
        out.append({"id": b["id"], "title": b.get("title", ""), "shots": len(shots),
                    "seconds": round(sum(r["dur"] for r in rs), 2),
                    "first": shots[0]["e"]["id"] if shots else None,
                    "replaces": twin.get("title") if twin else None, "same": bool(same),
                    "can": bool(shots) and not missing and not same,
                    "why": None if shots and not missing and not same else
                           "It's the same here already." if same else
                           "It uses a clip this version doesn't have." if missing else "It has nothing to show."})
    return out


def scene_op(other: dict | None, beat: str, here: dict | None, cat: bd.Catalog, from_name: str) -> dict:
    """The one op that brings part `beat` of `other` into `here`: in place
    of this edit's part of the same id, else where it sits in the other
    version (after the nearest earlier part the two share)."""
    beats = (other or {}).get("beats", [])
    src = next((b for b in beats if b["id"] == beat), None)
    if src is None:
        raise VersionError("That scene isn't in that version any more.")
    for e in src["shots"]:
        if not bd.is_gap(e) and e["id"] not in cat.shots:
            raise VersionError("That scene uses a clip this version doesn't have, so it can't come across.")
    mine = [b["id"] for b in (here or {}).get("beats", [])]
    op = {"op": "put_scene", "scene": copy.deepcopy(src), "from": from_name}
    if beat in mine:
        op["replace"] = beat
        return op
    before = [b["id"] for b in beats[:beats.index(src)] if b["id"] in mine]
    op["index"] = mine.index(before[-1]) + 1 if before else 0
    return op
