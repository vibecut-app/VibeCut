"""Seven plain questions about a cut, answered from the footage, not the critic.

`bench.critic` says how much a cut looks like a pro's. `bench/critic_audit.py`
showed what that is worth: it finds a broken cut and doesn't rank two sound
ones. So this asks what an editor would check, each a share from 0 to 1 with
the counts it came from, and never adds them into one score:

  story      in the order it happened; a place left is not cut back to
  feeling    the laughs there were are in it, and aren't cut off
  variety    no picture twice; the day's stops are all visited
  pacing     no shot too short to see, none that sits with nothing happening
  sound      a sentence or a laugh that is heard is heard to its end
  selection  against an editor's own cut (or planted truth): the same clips,
             the same seconds, and what choosing at random would have got
  fixes      how many changes that editor would still have to make

`None` = the footage can't answer (nobody laughs, no editor's cut): not a pass.
Every reading comes from what the index already holds, so it costs
milliseconds and works for a plan nobody rendered. What it can't know: if the
laugh was funny, if the picture is pretty, if anyone would watch to the end.

    from bench import quality
    quality.read(quality.of_board(board), clips, truth)

A cut is a list of `Piece`; `truth` is an editor's cut, each entry
(clip ids that would do, start, end), start None when only the clip is known.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import combinations

import numpy as np

from web.backend import board as bd
from web.backend import brief
from web.backend import select as sel
from web.backend import storyboard as sb

HEARD = 0.5          # the classifier's own middle (worth.HEARD)
VOICE = 0.45         # signals.VOICE_HI
LAUGH_WHOLE = 0.7    # this much of a laugh's seconds heard = not cut off [prior]
GAP_S = 0.35         # voiced stretches closer than this are one sentence [prior]
EDGE_S = 0.15        # a cut this far inside a sentence clips a syllable at most [prior]
SEEN_S = 0.6         # shorter than this a new picture isn't taken in (selfcheck's floor)
DEAD_S = 5.0         # b-roll with nothing said, laughed at or moving, held longer than this drags [prior]
STILL = 10.0         # tempo.STILL: motion under this is a still picture
OVERLAP_S = 0.5      # an editor would retrim a shot off by more than this at an end
LAUGHS_PER = 5       # one laugh for this many shots is plenty: more is not asked for [prior]


@dataclass
class Piece:
    clip_id: str
    start: float
    end: float
    part: str = ""
    teaser: bool = False
    opener: bool = False

    @property
    def seconds(self) -> float:
        return self.end - self.start


def of_board(board: dict) -> list[Piece]:
    out = []
    for b in board.get("beats") or []:
        for e in b.get("shots") or []:
            if e.get("gap") or e.get("freeze"):
                continue
            title = b.get("title") or ""
            out.append(Piece(e["id"].split(":")[0], float(e["start"]), float(e["end"]), title,
                             bool(e.get("teaser")) or title == bd.TEASER_BEAT, title in ("Hook", "Opening")))
    return out


# --------------------------------------------------------------------------
# what happens in the footage
# --------------------------------------------------------------------------

def _runs(on: list[bool]) -> list[tuple[int, int]]:
    out, a = [], None
    for i, x in enumerate([*on, False]):
        if x and a is None:
            a = i
        elif not x and a is not None:
            out.append((a, i))
            a = None
    return out


def laughs(rec: dict) -> list[tuple[float, float]]:
    x = (rec.get("sound") or {}).get("laughter") or []
    return [(float(a), min(float(b), float(rec["duration"]))) for a, b in _runs([v >= HEARD for v in x])]


def sentences(rec: dict) -> list[tuple[float, float]]:
    """Stretches someone speaks: the level's voiced stretches, joined over a
    breath, where the classifier hears a voice. Without the classifier there
    is no telling a voice from a street, so there are none."""
    voice = (rec.get("sound") or {}).get("voice")
    if not voice:
        return []
    out: list[list[float]] = []
    for a, b in (rec.get("signals") or {}).get("voiced") or []:
        if out and a - out[-1][1] <= GAP_S:
            out[-1][1] = b
        else:
            out.append([float(a), float(b)])
    def heard(a, b):
        s = voice[int(a):max(int(a) + 1, math.ceil(b))]
        return bool(s) and float(np.mean(s)) >= VOICE
    return [(a, b) for a, b in out if b - a >= 0.4 and heard(a, b)]


def _over(a: float, b: float, c: float, d: float) -> float:
    return max(0.0, min(b, d) - max(a, c))


def _shot_at(shots: dict[str, list[sb.Shot]], p: Piece) -> sb.Shot | None:
    return max(shots.get(p.clip_id, []), key=lambda s: _over(s.start, s.end, p.start, p.end), default=None)


# --------------------------------------------------------------------------
# the seven
# --------------------------------------------------------------------------

def story(cut: list[Piece], clips: dict, shots, stop) -> dict:
    body = [p for p in cut if not p.teaser and not p.opener]
    when = {i: sb.parse_when(c.get("capture_time")) for i, c in clips.items()}
    seq = [(when[p.clip_id], p.start) for p in body if when.get(p.clip_id)]
    pairs = list(combinations(seq, 2))
    order = float(np.mean([a <= b for a, b in pairs])) if pairs else None
    ks = [stop[s.id] for p in body if (s := _shot_at(shots, p)) is not None and s.id in stop]
    runs = [k for i, k in enumerate(ks) if i == 0 or ks[i - 1] != k]
    back = len(runs) - len(set(runs))
    parts = [x for x in (order, 1.0 - back / (len(runs) - 1) if len(runs) > 1 else None) if x is not None]
    return {"value": float(np.mean(parts)) if parts else None, "in_order": order, "stops_returned_to": back,
            "stops": len(set(ks))}


def feeling(cut: list[Piece], clips: dict) -> dict:
    every = [(i, a, b) for i, c in clips.items() for a, b in laughs(c)]
    if not every:
        return {"value": None, "laughs": 0}
    shown = whole = 0
    for i, a, b in every:
        got = max((_over(a, b, p.start, p.end) for p in cut if p.clip_id == i and not p.teaser), default=0.0)
        shown += got > 0.3
        whole += got >= LAUGH_WHOLE * (b - a)
    asked = min(len(every), max(1, len(cut) // LAUGHS_PER))
    return {"value": min(1.0, whole / asked), "laughs": len(every), "shown": shown, "whole": whole, "asked": asked}


def variety(cut: list[Piece], shots, stop) -> dict:
    body = [p for p in cut if not p.teaser]
    seen = [s for p in body if (s := _shot_at(shots, p)) is not None]
    if not seen:
        return {"value": None}
    again = sum(any(s.id == t.id or sel.same_view(s, t) for t in seen[:k]) for k, s in enumerate(seen))
    every = {stop[s.id] for ss in shots.values() for s in ss if s.id in stop}
    got = {stop[s.id] for s in seen if s.id in stop}
    # two clips read by different eyes (Vision, and the plain fallback) can't be compared
    far = [[1.0 - float(s.vec @ t.vec) for j, t in enumerate(seen) if j != k and s.vec.shape == t.vec.shape]
           for k, s in enumerate(seen)]
    near = [min(x) for x in far if x]
    cover = len(got) / max(1, min(len(every), len(seen)))
    return {"value": (1.0 - again / len(seen) + cover) / 2, "again": again, "stops_shown": len(got), "stops": len(every),
            "nearest_other": round(float(np.mean(near)), 3) if near else None}


def _busy(rec: dict, a: float, b: float) -> bool:
    m = (rec.get("signals") or {}).get("motion") or []
    x = m[int(a):max(int(a) + 1, math.ceil(b))]
    return bool(x) and float(np.max(x)) >= STILL


def pacing(cut: list[Piece], clips: dict) -> dict:
    if not cut:
        return {"value": None}
    d = np.array([p.seconds for p in cut])
    blink = float((d < SEEN_S).mean())
    dead = 0.0
    for p in cut:
        c = clips[p.clip_id]
        happens = any(_over(a, b, p.start, p.end) > 0.3 for a, b in [*laughs(c), *sentences(c)])
        if p.seconds > DEAD_S and not happens and not _busy(c, p.start, p.end):
            dead += p.seconds - DEAD_S
    return {"value": 1.0 - blink - dead / float(d.sum()), "too_short": round(blink, 3), "dead_s": round(dead, 2),
            "shots": len(d), "seconds": round(float(d.sum()), 2), "median_s": round(float(np.median(d)), 2),
            "spread": round(float(np.std(np.log(np.maximum(d, 0.05)))), 3)}


def sound(cut: list[Piece], clips: dict) -> dict:
    ends = clean = 0
    broken = []
    for k, p in enumerate(cut):
        if p.teaser:
            continue
        for a, b in [*sentences(clips[p.clip_id]), *laughs(clips[p.clip_id])]:
            if _over(a, b, p.start, p.end) < EDGE_S:
                continue
            on = [q for q in (cut[k - 1:k] if k else []) + cut[k + 1:k + 2]
                  if q.clip_id == p.clip_id and (abs(q.end - p.start) < 0.05 or abs(q.start - p.end) < 0.05)]
            for at in (p.start, p.end):
                if a <= at <= b or a < p.start < b or a < p.end < b:
                    ends += 1
                    cutoff = a + EDGE_S < at < b - EDGE_S and not on
                    clean += not cutoff
                    if cutoff:
                        broken.append([p.clip_id, round(at, 2)])
                elif at == p.end:
                    ends += 1
                    clean += 1
    return {"value": clean / ends if ends else None, "edges": ends, "cut_off": broken}


def selection(cut: list[Piece], clips: dict, truth: list[tuple], whole: bool = True) -> dict:
    """`whole`: truth is the entire cut (F1); else only what couldn't be left out (recall)."""
    mine = {p.clip_id for p in cut}
    hit = [t for t in truth if mine & set(t[0])]
    ok = {i for t in truth for i in t[0]}
    prec = len(mine & ok) / len(mine) if mine else 0.0
    rec = len(hit) / len(truth) if truth else 0.0
    n, k = len(clips), len(mine)
    # drawn blind: each clip has k/n chance; a truth met by either of two has a little more
    r_rec = float(np.mean([1 - math.prod((n - k - j) / (n - j) for j in range(len(set(t[0]))) if n - j > 0) for t in truth]))
    r_prec = len(ok) / n
    f1 = lambda p, r: 2 * p * r / (p + r) if p + r else 0.0  # noqa: E731
    ious = []
    for t in truth:
        if t[1] is None:
            continue
        for p in cut:
            if p.clip_id in t[0]:
                i = _over(t[1], t[2], p.start, p.end)
                ious.append(i / (max(t[2], p.end) - min(t[1], p.start)))
    return {"value": f1(prec, rec) if whole else rec,
            "at_random": round(f1(r_prec, r_rec) if whole else r_rec, 3), "kept_too": len(hit), "of": len(truth),
            "picked": k, "same_seconds": round(float(np.mean(ious)), 3) if ious else None, "windows": len(ious)}


def _longest_rising(xs: list[int]) -> int:
    best: list[int] = []
    for x in xs:
        i = next((j for j, y in enumerate(best) if y > x), len(best))
        best[i:i + 1] = [x]
    return len(best)


def fixes(cut: list[Piece], truth: list[tuple], whole: bool = True) -> dict:
    """Deletes, adds, moves and retrims from this cut to the editor's own. With
    only the clips that couldn't be left out (`whole` False), nothing else is
    called wrong: adds, and a trim where the moment itself was cut into."""
    if not whole:
        add = trim = 0
        for t in truth:
            got = [p for p in cut if p.clip_id in t[0] and not p.teaser]
            add += not got
            trim += bool(got) and t[1] is not None and max(_over(t[1], t[2], p.start, p.end) for p in got) < LAUGH_WHOLE * (t[2] - t[1])
        return {"value": 1.0 - (add + trim) / max(1, len(truth)), "add": add, "trim": trim, "total": add + trim}
    body = [p for p in cut if not p.teaser]
    left = dict(enumerate(truth))
    order, trims, drops = [], 0, 0
    for p in body:
        k = next((k for k, t in left.items() if p.clip_id in t[0]), None)
        if k is None:
            drops += 1
            continue
        t = left.pop(k)
        order.append(k)
        if t[1] is not None:
            trims += abs(t[1] - p.start) > OVERLAP_S
            trims += abs(t[2] - p.end) > OVERLAP_S
    moves = len(order) - _longest_rising(order)
    total = drops + len(left) + moves + trims
    return {"value": max(0.0, 1.0 - total / max(1, len(body) + len(truth))), "delete": drops, "add": len(left),
            "move": moves, "trim": trims, "total": total}


def read(cut: list[Piece], clips: dict, truth: list[tuple] | None = None, whole: bool = True) -> dict:
    """The seven readings of a cut of these clips; `whole`: see `selection`."""
    all_shots = sb.shots_from_clips(list(clips.values()))
    stop = brief.spots(all_shots)
    by: dict[str, list[sb.Shot]] = {}
    for s in all_shots:
        by.setdefault(s.clip_id, []).append(s)
    return {"story": story(cut, clips, by, stop), "feeling": feeling(cut, clips), "variety": variety(cut, by, stop),
            "pacing": pacing(cut, clips), "sound": sound(cut, clips),
            "selection": selection(cut, clips, truth, whole) if truth else {"value": None},
            "fixes": fixes(cut, truth, whole) if truth else {"value": None}}


NAMES = ("story", "feeling", "variety", "pacing", "sound", "selection", "fixes")


def line(r: dict) -> str:
    return "  ".join(f"{k} {'  -' if r[k]['value'] is None else format(r[k]['value'], '.2f')}" for k in NAMES)
