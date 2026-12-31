"""What a clip sounds like decides where it may be cut.

The rough cut and the picker both read the picture: sharp, steady, moving.
On made-up days whose best moment is a shaky clip of friends laughing, the
clip was chosen every time and the laugh was cut out of it every time
(bench/hard.py, 2026-12-31): the window sat on the prettiest seconds, or the
busiest one. And a window placed by movement ends inside a sentence as often
as chance would. Two rules, both only where the Mac's sound classifier has
heard the clip (sound.json); without it a street reads as talk.

  open_up  the rough cut's window grows to hold a laugh it left out, with
           what led to it
  settle   a shot's window slides, same length, to hold the laugh whole and
           to start and end between sentences, as near the picture's own
           choice as that allows

Switches: VIBECUT_LAUGH=0, VIBECUT_SENTENCES=0.
"""

from __future__ import annotations

import math
import os

import numpy as np

LAUGH_ON = 0.5       # worth.HEARD
VOICE_ON = 0.45      # signals.VOICE_HI
LEAD_S = 1.0         # what led to the laugh [prior]
TAIL_S = 0.5         # and the smile after it [prior]
MOST_S = 8.0         # a rough-cut window never grows past this for a laugh [prior]
BREATH_S = 0.35      # voiced stretches closer than this are one sentence [prior]
CLIP_S = 0.15        # this far inside a sentence costs a syllable at most [prior]
REACH_S = 1.5        # how far a window may slide to spare a sentence [prior]
STEP_S = 0.1


def laugh_on() -> bool:
    return os.environ.get("VIBECUT_LAUGH", "1") != "0"


def sentences_on() -> bool:
    return os.environ.get("VIBECUT_SENTENCES", "1") != "0"


def laughs(rec: dict | None, lo: float = 0.0, hi: float = float("inf")) -> list[tuple[float, float]]:
    """Stretches of heard laughter inside lo..hi, in clip seconds."""
    x = ((rec or {}).get("sound") or {}).get("laughter") or []
    out: list[tuple[float, float]] = []
    a = None
    for i in range(len(x) + 1):
        on = i < len(x) and x[i] >= LAUGH_ON
        if on and a is None:
            a = i
        elif not on and a is not None:
            s, e = max(lo, float(a)), min(hi, float(i), float((rec or {}).get("duration") or i))
            if e - s > 0.3:
                out.append((s, e))
            a = None
    return out


def sentences(rec: dict | None) -> list[tuple[float, float]]:
    """Stretches someone speaks: the level's voiced stretches joined over a
    breath, where the classifier hears a voice."""
    voice = ((rec or {}).get("sound") or {}).get("voice")
    if not voice:
        return []
    runs: list[list[float]] = []
    for a, b in ((rec or {}).get("signals") or {}).get("voiced") or []:
        if runs and a - runs[-1][1] <= BREATH_S:
            runs[-1][1] = float(b)
        else:
            runs.append([float(a), float(b)])
    return [(a, b) for a, b in runs if b - a >= 0.4
            and float(np.mean(voice[int(a):max(int(a) + 1, math.ceil(b))] or [0.0])) >= VOICE_ON]


def open_up(rec: dict, start: float, end: float, lo: float, hi: float) -> tuple[float, float]:
    """The rough cut's window start..end of the shot lo..hi, holding the
    shot's longest laugh. Past MOST_S it moves to the laugh instead."""
    if sentences_on():
        for s, e in sentences(rec):
            if s + CLIP_S < start < e and start - s <= REACH_S:
                start = round(max(lo, s - 0.05), 2)
            if s < end < e - CLIP_S and e - end <= REACH_S:
                end = round(min(hi, e + 0.05), 2)
    ls = laughs(rec, lo, hi) if laugh_on() else []
    if not ls:
        return start, end
    a, b = max(ls, key=lambda x: x[1] - x[0])
    a, b = max(lo, a - LEAD_S), min(hi, b + TAIL_S)
    if start <= a and end >= b:
        return start, end
    s, e = min(start, a), max(end, b)
    if e - s > max(MOST_S, end - start):
        want = max(end - start, b - a)
        s = float(np.clip((a + b) / 2 - want / 2, lo, max(lo, hi - want)))
        e = min(hi, s + want)
    return round(s, 2), round(e, 2)


def settle(rec: dict, a: float, want: float, lo: float, hi: float) -> float:
    """Where a `want`-second window inside lo..hi starts, given the picture
    would start it at `a`."""
    if hi - lo <= want + STEP_S:
        return a
    ls = laughs(rec, lo, hi) if laugh_on() else []
    said = sentences(rec) if sentences_on() else []
    if not ls and not said:
        return a
    top = hi - want
    grid = np.unique(np.append(np.round(np.arange(lo, top + 1e-6, STEP_S), 3), round(float(np.clip(a, lo, top)), 3)))
    far = np.abs(grid - a)
    cost = 0.05 * far                                            # of equals, the nearest
    if ls:
        la, lb = max(ls, key=lambda x: x[1] - x[0])
        most = min(lb - la, want)
        got = np.clip(np.minimum(grid + want, lb) - np.maximum(grid, la), 0, None)
        cost = cost + 4.0 * (1.0 - got / most)                   # the laugh outranks a clean sentence
    else:
        cost = np.where(far > REACH_S, np.inf, cost)
    for s, e in said:
        for edge in (grid, grid + want):
            deep = np.minimum(edge - s, e - edge)                # how far inside the sentence the cut falls
            cost = cost + np.where(deep > CLIP_S, 0.5 + 0.5 * np.clip(deep, 0, 1), 0.0)
    return round(float(grid[int(np.argmin(cost))]), 3)
