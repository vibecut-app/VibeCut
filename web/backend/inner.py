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
index. Only hard cuts: the critic's reader also calls dissolves and jump
cuts, but a phone's exposure settling or a slow zoom reads as those too
(tests/test_inner_cuts.py), and they would chop real footage.

Off by default (VIBECUT_INNER=1 turns it on): see enabled().
"""

from __future__ import annotations

import json
import os

from . import indexer

VERSION = 2
EDGE_S = 0.08     # a piece starts this far after a cut: the cut frame itself can blend [prior]


def enabled() -> bool:
    # off by default: on the London benchmark both judges scored the montage's
    # run with its slivers higher (cycle 11, 2.85 vs 1.83); on to try it
    return os.environ.get("VIBECUT_INNER", "0") == "1"


def cuts(clip: dict) -> list[float]:
    """Seconds (clip time) of every cut inside the clip; [] when it holds one
    shot or can't be read. Cached per clip."""
    cid, path = clip.get("id"), clip.get("path")
    if not cid or not path or not os.path.exists(path):
        return []
    f = indexer.clip_dir(cid) / "inner_cuts.json"
    try:
        j = json.loads(f.read_text())
        if j.get("v") == VERSION:
            return [float(t) for t in j["cuts"]]
    except (OSError, ValueError, KeyError):
        pass
    try:
        from cutgrammar import media, shots
        m = media.load(path)
        out = [round(float(s.start_t), 3) for s in shots.detect(m)[1:]]
    except Exception:
        return []
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"v": VERSION, "cuts": out}))
    except OSError:
        pass
    return out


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
