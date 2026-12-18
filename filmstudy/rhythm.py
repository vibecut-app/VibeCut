"""The pace of the cutting, and whether it is the sound's pace.

Shot lengths as a distribution (a film cut at "1.2 s a shot" on average
may be made of 4-frame bursts and 5-second holds, which is the opposite
of even), how the pace moves through the film, and the two questions a
music-led edit raises:

  Do the cuts land on hits?  Tested against chance by sliding the whole
  cut list along the sound many times: an edit that ignores the sound
  lands on about as many hits wherever it is put. This needs no tempo.

  Do the cuts sit at a fixed place in the beat?  For each cut, where it
  falls between the two beats around it; if cuts are placed by the beat
  those positions bunch up (on the beat, or always a little before it).
  The bunching is the Rayleigh statistic, and its angle says where.

A share "on the beat" within some tolerance says little by itself: at
176 BPM a third of all moments are within 60 ms of a beat.
"""

from __future__ import annotations

import numpy as np

from . import sound as snd_mod

NEAR_S = 0.05
SHUFFLES = 2000
BURST_S = 0.5          # shots at or under this, four or more in a row, are a burst [prior]
BURST_RUN = 4
HOLD_TIMES = 3.0       # a shot this many times the local usual is a held breath [prior]
LOCAL = 9              # shots in the "local usual"


def lengths(shots: list) -> dict:
    d = np.array([s.duration for s in shots])
    f = np.array([s.frames for s in shots])
    if len(d) == 0:
        return {}
    hist_edges = [0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 1e9]
    hist = [int(((d >= a) & (d < b)).sum()) for a, b in zip(hist_edges[:-1], hist_edges[1:])]
    return {"shots": int(len(d)), "mean_s": round(float(d.mean()), 3), "median_s": round(float(np.median(d)), 3),
            "p10_s": round(float(np.percentile(d, 10)), 3), "p90_s": round(float(np.percentile(d, 90)), 3),
            "shortest_frames": int(f.min()), "longest_s": round(float(d.max()), 2),
            "unevenness": round(float(d.std() / (d.mean() + 1e-9)), 3),
            "histogram": {"edges_s": hist_edges[:-1], "counts": hist}}


def local(shots: list) -> list[dict]:
    """Per shot: its length against the usual length of the shots around it."""
    d = np.array([s.duration for s in shots])
    out = []
    for i in range(len(d)):
        a, b = max(0, i - LOCAL // 2), min(len(d), i + LOCAL // 2 + 1)
        around = np.delete(d[a:b], i - a)
        usual = float(np.median(around)) if len(around) else float(d[i])
        out.append({"usual_s": round(usual, 3), "ratio": round(float(d[i] / (usual + 1e-9)), 2)})
    return out


def clustering(kinds: list[str], group=("stepped", "stop motion"), seed: int = 5) -> dict | None:
    """Do stepped shots alternate with live ones shot by shot, or come in
    passages? The number of switches against the same shots in random order."""
    flag = np.array([k in group for k in kinds])
    if flag.sum() < 3 or (~flag).sum() < 3:
        return None
    real = int((flag[1:] != flag[:-1]).sum())
    rng = np.random.default_rng(seed)
    null = np.array([(lambda f: (f[1:] != f[:-1]).sum())(rng.permutation(flag)) for _ in range(2000)])
    runs = []
    i = 0
    while i < len(flag):
        j = i
        while j + 1 < len(flag) and flag[j + 1] == flag[i]:
            j += 1
        if flag[i]:
            runs.append(j - i + 1)
        i = j + 1
    return {"switches": real, "if_shuffled": round(float(null.mean()), 1),
            "p_fewer": round(float((null <= real).mean()), 4), "p_more": round(float((null >= real).mean()), 4),
            "stepped_runs": runs}


def passages(shots: list) -> list[dict]:
    """Bursts (runs of very short shots) and holds (a shot much longer than
    its neighbours): the two ways the pace is made to mean something."""
    d = [s.duration for s in shots]
    loc = local(shots)
    out = []
    i = 0
    while i < len(d):
        if d[i] <= BURST_S:
            j = i
            while j < len(d) and d[j] <= BURST_S:
                j += 1
            if j - i >= BURST_RUN:
                out.append({"kind": "burst", "first_shot": i, "last_shot": j - 1,
                            "t": round(shots[i].start_t, 2), "end": round(shots[j - 1].end_t, 2),
                            "shots": j - i, "mean_s": round(float(np.mean(d[i:j])), 3)})
            i = j
        else:
            i += 1
    for i, row in enumerate(loc):
        if row["ratio"] >= HOLD_TIMES and d[i] >= 1.0:
            out.append({"kind": "hold", "first_shot": i, "last_shot": i, "t": round(shots[i].start_t, 2),
                        "end": round(shots[i].end_t, 2), "seconds": round(d[i], 2), "times_usual": row["ratio"]})
    return sorted(out, key=lambda p: p["t"])


def equal_runs(shots: list, tol_frames: int = 1, run: int = 3) -> list[dict]:
    """Runs of shots of the same length to the frame: cutting by count."""
    f = [s.frames for s in shots]
    out = []
    i = 0
    while i < len(f):
        j = i
        while j + 1 < len(f) and abs(f[j + 1] - f[i]) <= tol_frames:
            j += 1
        if j - i + 1 >= run and f[i] > 2:
            out.append({"first_shot": i, "last_shot": j, "frames": int(round(float(np.mean(f[i:j + 1])))),
                        "t": round(shots[i].start_t, 2)})
        i = j + 1
    return out


def _hit_share(cuts: np.ndarray, marks: np.ndarray) -> float:
    if len(cuts) == 0 or len(marks) == 0:
        return 0.0
    idx = np.searchsorted(marks, cuts)
    lo = np.abs(cuts - marks[np.clip(idx - 1, 0, len(marks) - 1)])
    hi = np.abs(cuts - marks[np.clip(idx, 0, len(marks) - 1)])
    return float((np.minimum(lo, hi) <= NEAR_S).mean())


def against_chance(cuts: np.ndarray, marks: np.ndarray, duration: float, seed: int = 0) -> dict | None:
    """Share of cuts within NEAR_S of a mark, against the same cut list slid
    to random places along the film (wrapping at the end)."""
    if len(cuts) < 5 or len(marks) < 5:
        return None
    marks = np.sort(marks)
    real = _hit_share(cuts, marks)
    rng = np.random.default_rng(seed)
    base = np.array([_hit_share(np.sort((cuts + s) % duration), marks)
                     for s in rng.uniform(0.15, duration - 0.15, SHUFFLES)])
    sd = float(base.std()) + 1e-9
    return {"share": round(real, 3), "chance": round(float(base.mean()), 3),
            "z": round((real - float(base.mean())) / sd, 2),
            "p": round(float((base >= real).mean()), 4), "cuts": int(len(cuts)), "marks": int(len(marks))}


def beat_phase(cuts: np.ndarray, beats: np.ndarray, support: np.ndarray, min_support: float = 0.5) -> dict | None:
    """Where cuts fall inside the beat, where the beat is well supported."""
    if len(beats) < 4:
        return None
    ph = []
    for t in cuts:
        j = int(np.searchsorted(beats, t) - 1)
        if 0 <= j < len(beats) - 1 and support[j] >= min_support:
            ph.append((t - beats[j]) / (beats[j + 1] - beats[j]))
    if len(ph) < 8:
        return None
    ph = np.array(ph)
    out = {"cuts": int(len(ph)), "period_s": round(float(np.median(np.diff(beats))), 4)}
    for k, name in ((1, "beat"), (2, "half_beat"), (3, "third"), (4, "quarter")):
        z = np.exp(2j * np.pi * k * ph).mean()
        r = float(np.abs(z))
        out[name] = {"bunching": round(r, 3), "p": round(float(np.exp(-len(ph) * r * r)), 5),
                     # the offset of the favoured position from the grid line, in seconds (+ = after it)
                     "offset_s": round(float(np.angle(z) / (2 * np.pi * k)) * out["period_s"], 4)}
    return out


def lag_profile(cuts: np.ndarray, env: np.ndarray, hop_s: float, span: float = 0.3, seed: int = 4) -> dict | None:
    """Is there a fixed distance between the cuts and the hits?

    An editor who cuts to music often cuts a frame or two *before* the hit
    (the eye is slower than the ear), and a file can carry a small offset
    between its picture and its sound; either hides from a test that only
    asks "within 50 ms". So the onset strength is averaged at every cut,
    then at every cut moved a little earlier or later, and the best offset
    is held against the best offset of the same cut list slid to random
    places in the film."""
    if len(cuts) < 8 or len(env) < 100:
        return None
    e = np.convolve(env, np.ones(3) / 3, mode="same")
    e = (e - e.mean()) / (e.std() + 1e-9)
    lags = np.arange(-span, span + 1e-9, hop_s)
    n = len(e)

    def profile(c: np.ndarray) -> np.ndarray:
        idx = np.round((c[None, :] + lags[:, None]) / hop_s).astype(int) % n
        return e[idx].mean(axis=1)

    real = profile(cuts)
    rng = np.random.default_rng(seed)
    dur = n * hop_s
    null = np.array([profile((cuts + s) % dur).max() for s in rng.uniform(1.0, dur - 1.0, 1000)])
    k = int(np.argmax(real))
    return {"lag_s": round(float(lags[k]), 3), "strength": round(float(real[k]), 3),
            "at_zero": round(float(real[len(lags) // 2]), 3),
            "p": round(float((null >= real[k]).mean()), 4),
            "profile": [round(float(v), 3) for v in real[::2]], "step_s": round(hop_s * 2, 3), "span_s": span}


def with_sound(shots: list, snd: snd_mod.Sound | None, duration: float) -> dict | None:
    if snd is None:
        return None
    cuts = np.array([s.start_t for s in shots[1:]])
    on = np.array([o["t"] for o in snd.onsets])
    strength = np.array([o["strength"] for o in snd.onsets])
    out: dict = {"hits": against_chance(cuts, on, duration),
                 "lag": lag_profile(cuts, snd.flux, snd.hop_s)}
    if len(on) >= 15:
        strong = on[strength >= np.percentile(strength, 67)]
        out["strong_hits"] = against_chance(cuts, strong, duration, seed=1)
        for b in ("low", "high"):
            sel = np.array([o["t"] for o in snd.onsets if o["band"] == b])
            out[f"{b}_hits"] = against_chance(cuts, sel, duration, seed=2)
    if snd.bpm:
        out["bpm"] = round(float(snd.bpm), 2)
        out["beats"] = against_chance(cuts, snd.beats[snd.beat_support >= 0.5], duration, seed=3)
        out["phase"] = beat_phase(cuts, snd.beats, snd.beat_support)
        period = float(np.median(np.diff(snd.beats))) if len(snd.beats) > 2 else None
        if period:
            d = np.array([s.duration for s in shots])
            inb = d / period
            out["shot_beats"] = {"median": round(float(np.median(inb)), 2),
                                 "whole_or_half": round(float((np.abs(inb * 2 - np.round(inb * 2)) <= 0.15).mean()), 3)}
    # does the pace follow the loudness? cuts per 4 s against level per 4 s
    win = 4.0
    edges = np.arange(0, duration + win, win)
    if len(edges) > 4:
        per = np.histogram(cuts, edges)[0].astype(float)
        hop = snd.hop_s
        lev = np.array([np.median(snd.level[int(a / hop):max(int(a / hop) + 1, int(b / hop))])
                        if int(a / hop) < len(snd.level) else np.nan for a, b in zip(edges[:-1], edges[1:])])
        ok = ~np.isnan(lev)
        if ok.sum() > 4 and per[ok].std() > 0 and lev[ok].std() > 0:
            out["pace_vs_level_r"] = round(float(np.corrcoef(per[ok], lev[ok])[0, 1]), 3)
    return out
