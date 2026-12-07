"""Cuts already inside a clip.

Some clips arrive edited: a screen recording of a reel, a montage saved from
another app, a Live Photo exported from a slideshow. The index reads about
one frame a second (media.load_index), so it sees one shot where the file
holds several, and a window laid across them brings the old cuts along: a
0.2-0.5 s flash of another picture in the middle of what should be one held
shot. The montage's own cuts in the middle of a window are its rhythm and
stay (cycle 11: keeping every window inside one piece scored lower on both
judges, a 0.8 s piece in place of the montage's run); the tell is a sliver
of a piece at either end of the window, so the ends move onto the clip's
own cuts.

The hard-cut detector (cutgrammar.shots.detect over media.load) runs once
per clip at full frame rate and 48x27, cached as inner_cuts.json beside the
index, with the frame-rate motion of the same read (`reading`), which
describe.from_board reads a plan with. Only hard cuts: the critic's reader also calls dissolves and jump
cuts, but a phone's exposure settling or a slow zoom reads as those too
(tests/test_inner_cuts.py), and they would chop real footage.

Off by default (VIBECUT_INNER=1 turns it on): see enabled().
"""

from __future__ import annotations

import json
import os

from . import indexer

VERSION = 3       # 3: the frame-rate motion rides with the cuts (cycle 18)
EDGE_S = 0.08     # a piece starts this far after a cut: the cut frame itself can blend [prior]


def enabled() -> bool:
    # off by default: on the London benchmark both judges scored the montage's
    # run with its slivers higher (cycle 11, 2.85 vs 1.83); on to try it
    return os.environ.get("VIBECUT_INNER", "0") == "1"


def reading(clip: dict) -> dict | None:
    """The clip read once at its full frame rate (media.load, 48x27): the
    cuts inside it and how much the picture changes into each frame
    (features.motion). {"fps", "cuts", "motion"}; None when it can't be read.
    Cached per clip beside the index.

    The motion is what the taste model's reader of a finished file sees
    (describe.from_video); the index's one-a-second reading of the same
    clip ranked 31 London shots in no relation to it (cycle 18), so a plan
    read from the index was scored on motion nobody would see."""
    cid, path = clip.get("id"), clip.get("path")
    if not cid or not path or not os.path.exists(path):
        return None
    f = indexer.clip_dir(cid) / "inner_cuts.json"
    try:
        j = json.loads(f.read_text())
        if j.get("v") == VERSION:
            return {"fps": float(j["fps"]), "cuts": [float(t) for t in j["cuts"]], "motion": j["motion"]}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        from cutgrammar import features, media, shots
        m = media.load(path)
        out = {"fps": float(m.fps or 30.0),
               "cuts": [round(float(s.start_t), 3) for s in shots.detect(m)[1:]],
               "motion": [round(float(x), 2) for x in features.motion(m)]}
    except Exception:
        return None
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"v": VERSION, **out}))
    except OSError:
        pass
    return out


def cuts(clip: dict) -> list[float]:
    """Seconds (clip time) of every cut inside the clip; [] when it holds one
    shot or can't be read."""
    r = reading(clip)
    return r["cuts"] if r else []


def fine_enabled() -> bool:
    # the plan read with each clip's frame-rate motion and its own cuts (cycle 18);
    # VIBECUT_FINE=0 = the index's one-a-second reading, as before
    return os.environ.get("VIBECUT_FINE", "1") != "0"


_HELD: dict = {}   # clip id -> reading, for the plan reader (in memory; the disk cache is per clip)


def warm(clips: dict, ids=None) -> int:
    """Read the clips a plan uses (`ids`, else all of `clips`) for
    describe.from_board, which only looks them up (`held`) and never decodes.
    Returns how many have a reading."""
    n = 0
    for cid in (ids if ids is not None else list(clips)):
        if cid not in _HELD and clips.get(cid):
            r = reading(clips[cid])
            if r is not None:
                _HELD[cid] = r
        n += cid in _HELD
    return n


def warm_all(clips: dict, workers: int = 4) -> int:
    """`warm` over every clip a Make may use, a few at a time (each read is
    its own ffmpeg). Read once per clip; later Makes find it on disk."""
    from concurrent.futures import ThreadPoolExecutor
    todo = [cid for cid in clips if cid not in _HELD and clips.get(cid)]
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for cid, r in zip(todo, ex.map(lambda c: reading(clips[c]), todo)):
            if r is not None:
                _HELD[cid] = r
    return sum(cid in _HELD for cid in clips)


def held(cid: str) -> dict | None:
    """A reading `warm` already took, else None (nothing is read here)."""
    return _HELD.get(cid) if fine_enabled() else None


def pieces(clip: dict, lo: float, hi: float) -> list[tuple[float, float]]:
    """[lo, hi] split at the clip's own cuts, each piece kept clear of them."""
    ts = [t for t in cuts(clip) if lo < t < hi]
    if not ts:
        return [(lo, hi)]
    edges = [lo, *ts, hi]
    out = []
    for k, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        a2 = a + (EDGE_S if k > 0 else 0.0)
        b2 = b - (EDGE_S if k < len(edges) - 2 else 0.0)
        if b2 > a2:
            out.append((a2, b2))
    return out or [(lo, hi)]


SLIVER_S = 0.5    # less of a piece than this at a window's end reads as a flash, not a shot [prior]


def no_slivers(clip: dict, lo: float, hi: float, a: float, b: float) -> tuple[float, float]:
    """Move a window's ends off slivers: a start with less than SLIVER_S of
    its piece left moves on to the next piece, an end with less than
    SLIVER_S of its piece moves back to the cut before. A window that
    would vanish keeps its longest piece instead."""
    ts = [t for t in cuts(clip) if lo < t < hi]
    if not ts:
        return a, b
    edges = [lo, *ts, hi]
    a2, b2 = a, b
    nxt = next((t for t in edges if t > a + 1e-3), hi)
    if nxt < b and nxt - a < SLIVER_S:
        a2 = nxt + (EDGE_S if nxt < hi else 0.0)
    prv = max((t for t in edges if t < b - 1e-3), default=lo)
    if prv > a2 and b - prv < SLIVER_S:
        b2 = prv - (EDGE_S if prv > lo else 0.0)
    if b2 - a2 < SLIVER_S:
        inside = [(x, y) for x, y in pieces(clip, lo, hi) if y > a and x < b]
        x, y = max(inside or pieces(clip, lo, hi), key=lambda p: min(p[1], b) - max(p[0], a))
        a2, b2 = max(x, min(a, y)), min(y, max(b, x))
        if b2 - a2 < 1e-3:
            a2, b2 = x, y
    return round(a2, 3), round(b2, 3)
