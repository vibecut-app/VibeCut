"""The storyboard laid out in sequence time, plus the places a cut belongs.

Snap targets are what make the timeline precise without dragging: the
playhead is pulled to moments that already mean something -- a shot
boundary, where motion starts, where the talking stops, a beat of the
music -- instead of to whatever pixel the mouse landed on.

The list is sorted by time and the UI looks it up by binary search. Each
target has a type (which sets how strongly it pulls) and a label, because
snapping the user can't see reads as a bug.
"""

from __future__ import annotations

from typing import Callable

import numpy as np

from cutgrammar import music

from . import board as bd
from . import overlays as ov

FPS = 30
FRAME = 1 / FPS
# Tie-break when two targets sit within a frame of each other.
PRIORITY = {"marker": 5, "shot": 4, "silence": 3, "beat": 2, "motion": 1, "word": 3}


def layout(board: dict | None) -> list[dict]:
    from . import moods
    leans = moods.of(board)      # the look leaned for the video, the part and the shot, added up
    items, t, n = [], 0.0, 0
    for b in (board or {}).get("beats", []):
        for e in b["shots"]:
            d = bd.seq_dur(e)
            gap = bd.is_gap(e)
            if not gap:
                n += 1
            items.append({
                "key": bd.key(e), "kind": "gap" if gap else "shot",
                "shot_id": e.get("id"), "clip_id": None if gap else e["id"].split(":")[0],
                "src_start": e["start"], "src_end": e["end"],
                "seq_start": round(t, 4), "seq_end": round(t + d, 4),
                "beat_id": b["id"], "beat_title": b["title"], "n": None if gap else n,
                # the shot fixes (board.set_shot), only where set
                **{f: e[f] for f in bd.SHOT_FX if f in e},
                **({"tone": e["tone"]} if e.get("tone") else {}),     # matched to its scene (match.py)
                **({"mood": moods.numbers(leans[bd.key(e)])} if bd.key(e) in leans else {}),   # the picture's lean, as numbers
                **({"freeze": True} if bd.is_freeze(e) else {}),
            })
            t += d
    return items


# --------------------------------------------------------------------------
# target sources -- each returns [{t, type, label}] in sequence time
# --------------------------------------------------------------------------

def shot_targets(items: list[dict], **_) -> list[dict]:
    out = []
    for it in items:
        label = "gap start" if it["kind"] == "gap" else f"shot {it['n']} start"
        out.append({"t": it["seq_start"], "type": "shot", "label": label})
    if items:
        out.append({"t": items[-1]["seq_end"], "type": "shot", "label": "end of edit"})
    return out


MARK_LABEL = {"motion_on": ("motion", "motion onset"), "motion_off": ("motion", "motion stops"),
              "quiet": ("silence", "silence starts"), "sound": ("silence", "sound returns")}


def mark_targets(items: list[dict], clips: dict[str, dict], **_) -> list[dict]:
    """Silence edges and motion onsets from the index, mapped into the edit."""
    out = []
    for it in items:
        if it["kind"] != "shot" or it["clip_id"] not in clips:
            continue
        for m in clips[it["clip_id"]].get("marks", []):
            if it["src_start"] + FRAME < m["t"] < it["src_end"] - FRAME:
                typ, what = MARK_LABEL[m["kind"]]
                approx = f" (±{m['approx']:.1f}s)" if m.get("approx", 0) >= 0.1 else ""
                out.append({"t": round(it["seq_start"] + m["t"] - it["src_start"], 4), "type": typ,
                            "label": f"{what} · shot {it['n']}{approx}"})
    return out


def grid_of(track: music.Track | None, music_in: float = 0.0) -> dict | None:
    """The track's beat grid in *edit* time: a track that starts `music_in`
    seconds in has its beats that much earlier than its own phase says. Was
    wrong for every Remix (they all start at the drop) until 2026-10-10."""
    if track is None or not track.bpm or (track.meta.get("tempo") or {}).get("phase") is None:
        return None
    period = 60.0 / track.bpm
    phase = (float(track.meta["tempo"]["phase"]) - float(music_in or 0.0)) % period
    return {"bpm": track.bpm, "phase": round(phase, 4)}


def beat_targets(items: list[dict], track: music.Track | None = None, music_in: float = 0.0, **_) -> list[dict]:
    """The music's beat grid, if a track is in use and its tempo is reliable."""
    g = grid_of(track, music_in)
    if g is None or not items:
        return []
    out = []
    period = 60.0 / g["bpm"]
    beats = [round(float(t), 3) for t in np.arange(g["phase"], items[-1]["seq_end"], period)]
    for k, t in enumerate(beats):
        label = f"bar {k // 4 + 1} downbeat" if k % 4 == 0 else f"beat {k % 4 + 1} of 4 · bar {k // 4 + 1}"
        out.append({"t": t, "type": "beat", "label": label})
    return out


# Word boundaries belong here once there's a transcript (a source returning
# {"type": "word", "label": "after “amazing”"}). Transcription isn't built,
# so there is deliberately no word source -- not an empty stub pretending.
SOURCES: list[Callable[..., list[dict]]] = [shot_targets, mark_targets, beat_targets]


def targets(items: list[dict], clips: dict[str, dict], track: music.Track | None, music_in: float = 0.0) -> list[dict]:
    raw = [x for src in SOURCES for x in src(items, clips=clips, track=track, music_in=music_in)]
    raw.sort(key=lambda x: (x["t"], -PRIORITY[x["type"]]))
    out: list[dict] = []
    for x in raw:  # within a frame of each other: keep the stronger one
        if out and x["t"] - out[-1]["t"] < FRAME / 2:
            if PRIORITY[x["type"]] > PRIORITY[out[-1]["type"]]:
                out[-1] = x
            continue
        out.append(x)
    return out


def build(board: dict | None, clips: dict[str, dict], track: music.Track | None) -> dict:
    items = layout(board)
    # How far each shot's ends can be dragged: the whole shot as filmed, not
    # just the rough trim's window (sarah skipped the trim's own page, so
    # "keep the whole clip" is dragging an end all the way out in Frames).
    for it in items:
        if it["kind"] != "shot":
            continue
        cid, idx = it["shot_id"].rsplit(":", 1)
        sh = next((x for x in (clips.get(cid) or {}).get("shots", []) if str(x["index"]) == idx), None)
        it["src_min"], it["src_max"] = (sh["start"], sh["end"]) if sh else (it["src_start"], it["src_end"])
        if it.get("freeze"):   # a held frame's ends only set how long it holds
            it["src_min"], it["src_max"] = it["src_start"] - bd.FREEZE_MAX, it["src_start"] + bd.FREEZE_MAX
    total = items[-1]["seq_end"] if items else 0.0
    music_in = float(((board or {}).get("music") or {}).get("in") or 0.0)
    markers = [m for m in (board or {}).get("markers", []) if m["at"] <= total + 1e-6]
    tg = targets(items, clips, track, music_in)
    # the creator's own markers are snap targets too, stronger than a cut
    if markers:
        mt = [{"t": m["at"], "type": "marker", "label": m["name"] or "Marker"} for m in markers]
        tg = sorted([x for x in tg if all(abs(x["t"] - m["t"]) >= FRAME / 2 for m in mt)] + mt, key=lambda x: x["t"])
    return {"fps": FPS, "total": round(total, 4), "items": items, "markers": markers,
            "targets": tg, "grid": grid_of(track, music_in),
            "audio": audio_lane(board, items)}


def audio_lane(board: dict | None, items: list[dict]) -> dict:
    """Sound taken off shots (board.extract_audio) and the creator's own
    files (board.add_audio: a voiceover), as the timeline draws them: a strip
    under the picture at its place, and which shots now play silent; and the
    creator's recorded voice (board.add_voice), one strip per take."""
    snd = (board or {}).get("sound") or {}
    num = {it["key"]: it["n"] for it in items}
    strips = [{"id": x["id"], "at": x["at"], "dur": round((x["end"] - x["start"]) / (x.get("speed") or 1.0), 4), "gain": x["gain"],
               "mute": x["mute"], "clip_id": x["shot"].split(":")[0] if x.get("shot") else None, "shot": x.get("shot"),
               "src_start": x["start"], "n": num.get(x.get("from")),
               # the creator's own file (a voiceover): its name, and that the music ducks under it
               "name": x.get("name"), "role": x.get("role"),
               "fade_in": x.get("fade_in", 0.0), "fade_out": x.get("fade_out", 0.0)}
              for x in snd.get("strips") or []]
    # the creator's recorded voice (mic.py), numbered in the order recorded
    voice = [{"id": x["id"], "at": x["at"], "dur": x["dur"], "gain": x["gain"], "mute": x["mute"], "n": i + 1,
              "voice": True, "fade_in": x.get("fade_in", 0.0), "fade_out": x.get("fade_out", 0.0)}
             for i, x in enumerate(snd.get("voice") or [])]
    # how far each end may be dragged out again (edit seconds): to the sound it was taken from
    for row, x in zip(strips + voice, (snd.get("strips") or []) + (snd.get("voice") or [])):
        lo, hi = bd._strip_src(x)
        bl, bh = bd._strip_bounds(x)
        sp = float(x.get("speed") or 1.0)
        row["room_in"], row["room_out"] = round(max(0.0, lo - bl) / sp, 3), round(max(0.0, bh - hi) / sp, 3)
    return {"strips": strips, "voice": voice, "off": [k for k in snd.get("off") or [] if k in num]}


# --------------------------------------------------------------------------
# a stretch of the edit: what lies under [a, b]
# --------------------------------------------------------------------------

# An end this close to a cut is on the cut (board._split's own rule), so a
# stretch dragged to a shot's edge doesn't leave a sliver a frame long.
EDGE = FRAME / 2


class RangeError(ValueError):
    """The stretch asked for can't be one (said in the creator's words)."""


def cut_at(it: dict, t: float) -> float:
    """Edit time `t` inside a laid-out entry, as the `at` a cut there takes
    (board.split / drop_range): the source second on screen at that moment --
    later source first on a shot played backwards, scaled by its speed -- and
    for a held frame, how far into its hold."""
    off = (min(max(t, it["seq_start"]), it["seq_end"]) - it["seq_start"]) * float(it.get("speed") or 1.0)
    return round(it["src_end"] - off if it.get("reverse") and not it.get("freeze") else it["src_start"] + off, 4)


def under(board: dict | None, a: float, b: float) -> dict:
    """What lies under the stretch [a, b] of the edit (seconds), so a change
    said about "these seconds" lands on exactly these seconds and not on the
    shot or the part around them. A stretch may run over several shots and
    every lane:

    - `pieces`: each shot (or empty space) it covers, in playing order, with
      its board key, clip, the seconds of the edit it holds (`seq`), the
      source seconds showing there (`src`, low to high; one frame for a held
      frame) and whether the stretch starts or ends inside it (`cut_in`,
      `cut_out`; `whole` when neither).
    - `splits`: the cuts that would make every piece a shot of its own, as
      board `split` ops ready to apply (per shot the later cut first, so both
      name the shot's key as it is now).
    - `beats`: the scenes it touches. `overlays`, `graphics`: the words and
      drawn pieces on screen during it. `strips`, `voice`: sound on its own
      strip sounding during it. `music`: the track under it and which seconds
      of the song. `off`: pieces whose own sound was taken off.
    """
    items = layout(board)
    total = items[-1]["seq_end"] if items else 0.0
    a, b = sorted((float(a), float(b)))
    a, b = max(0.0, a), min(total, b)
    if not items:
        raise RangeError("There's no video to select a stretch of yet.")
    if b - a < FRAME:
        raise RangeError("That stretch is shorter than one frame. Drag a little further.")
    pieces, splits = [], []
    for it in items:
        lo, hi = max(a, it["seq_start"]), min(b, it["seq_end"])
        if hi - lo <= EDGE:
            continue                      # it only touches this one at a cut
        gap = it["kind"] == "gap"       # an empty space can't be cut (board._split): it is taken whole
        cut_in, cut_out = not gap and lo - it["seq_start"] > EDGE, not gap and it["seq_end"] - hi > EDGE
        lo, hi = lo if cut_in else it["seq_start"], hi if cut_out else it["seq_end"]
        at = [cut_at(it, lo), cut_at(it, hi)]
        src = [it["src_start"]] * 2 if it.get("freeze") else sorted(at)
        pieces.append({
            "key": it["key"], "kind": it["kind"], "shot_id": it["shot_id"], "clip_id": it["clip_id"], "n": it["n"],
            "beat_id": it["beat_id"], "beat_title": it["beat_title"],
            "seq": [round(lo, 4), round(hi, 4)], "src": None if gap else [round(x, 3) for x in src],
            "at": at, "whole": not (cut_in or cut_out), "cut_in": cut_in, "cut_out": cut_out,
            **{f: it[f] for f in (*bd.SHOT_FX, "freeze") if f in it},
        })
        splits += [{"op": "split", "shot": it["key"], "at": round(x, 3)}
                   for x, inside in ((at[1], cut_out), (at[0], cut_in)) if inside]
    if not pieces:
        raise RangeError("Nothing in the video sits under that stretch.")
    # ...so a stretch that starts or ends in one grows to its far edge
    a, b = min(a, pieces[0]["seq"][0]), max(b, pieces[-1]["seq"][1])
    beats: list[dict] = []
    for p in pieces:
        if not beats or beats[-1]["id"] != p["beat_id"]:
            beats.append({"id": p["beat_id"], "title": p["beat_title"]})

    def over(start: float, end: float) -> bool:
        return start < b - EDGE and end > a + EDGE

    words = [{"id": o["id"], "kind": o["kind"], "text": o.get("text", ""), "sub": o.get("sub", ""),
              "start": o["start"], "end": o["shown_end"]}
             for o in ov.resolve(board) if over(o["start"], o["shown_end"])]
    drawn = [{"id": g["id"], "piece": g.get("piece"), "start": g["start"], "end": g["shown_end"]}
             for g in ov.resolve(board, (board or {}).get("graphics") or []) if over(g["start"], g["shown_end"])]
    lane = audio_lane(board, items)
    m = (board or {}).get("music") or {}
    music_in = float(m.get("in") or 0.0)
    return {
        "a": round(a, 4), "b": round(b, 4), "dur": round(b - a, 4), "total": round(total, 4),
        "pieces": pieces, "splits": splits, "cuts_through": bool(splits), "beats": beats,
        "overlays": words, "graphics": drawn,
        "strips": [x for x in lane["strips"] if over(x["at"], x["at"] + x["dur"])],
        "voice": [x for x in lane["voice"] if over(x["at"], x["at"] + x["dur"])],
        "music": ({"track": m["track"], "from": round(music_in + a, 3), "to": round(music_in + b, 3),
                   **({"guide": True} if m.get("guide") else {})} if m.get("track") else None),
        "off": [p["key"] for p in pieces if p["key"] in lane["off"]],
    }
