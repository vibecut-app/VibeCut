"""Match my clips: each shot's brightness and colour cast brought toward
the rest of its own scene. Only when asked, shown before and after first.

Why this exists (the user's brief of 2026-11-30, section 22.2, and her
"Yes, opt-in"): a look laid over a whole video (looks.py) can't hide that
one shot in the café was filmed a stop darker than the two beside it, or
that the phone chose a bluer white for one of them. That jump at the cut is
an amateur tell, and one filter for every clip makes it no smaller. A
colourist evens the shots out first and grades after.

This is the evening-out, and it is deliberately modest:

- **A shot is compared with its own scene**, the part of the board it sits
  in, never with a standard. The morning's shots should look like one
  morning; they should not look like the evening. Between scenes nothing is
  touched: a warm restaurant after a cool street is the day, not a fault
  (the brief's "consistency, not uniformity").
- **Two things are measured**, from the index's sample frames inside the
  seconds the shot uses (never the original file): how bright the middle of
  the picture is, and the colour of what is nearly grey in it. Colour is
  read only from near-grey pixels, because a shot of grass is green without
  being wrong; a shot with too little grey in it has its colour left alone
  and says so.
- **The correction is small and partial**: a share of the way to the
  scene's middle (STRENGTH), never more than about half a stop or a tenth
  in a channel, and nothing at all inside a tolerance. One transfer per
  shot, `out = gain_c * in ** p`, the same formula in the player (an SVG
  filter) and in the export (ffmpeg's lutrgb), applied before the look.
- **It is a proposal.** `propose` changes nothing; the Adjust tab shows
  each shot before and after with the numbers; her yes lands it as one
  turn of `set_shot tone` ops, undone as one. A shot's tone is hers to
  take off.

CLAUDE.md's rule is not to build the fixer before the thresholds are
calibrated. This is the one form of acting on a measurement that the rule
already allows elsewhere (Smoother cuts): asked for, previewed, one undo,
never by default. Every number here is a prior, and each use is kept as a
`match` event with its numbers so they can be set from what she keeps.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from . import indexer

STRENGTH = 0.7             # how far toward its scene's middle a shot is moved [prior]
EXPO_TOL = 0.035           # brightness within this (0..1) of the scene is the same light [prior]
CAST_TOL = 0.025           # a red/green or blue/green ratio within this is the same white [prior]
P_RANGE = (0.72, 1.4)      # the exposure exponent: about half a stop either way [prior]
GAIN_RANGE = (0.88, 1.14)  # a channel's gain [prior]
MID = (0.03, 0.97)         # a picture whose middle value is outside this is all shadow or all highlight: not read;
                           # and pixels outside it say nothing about colour
GREY = 0.18                # a pixel whose channels sit within this share of its brightest is "nearly grey" [prior];
                           # so a cast heavier than this isn't read at all: that much is a look someone chose, and is left
MIN_GREY = 0.04            # this share of the picture must be nearly grey for its colour to be read [prior]
SAMPLES = 3                # sample frames read per shot
NEUTRAL = {"p": 1.0, "r": 1.0, "b": 1.0}
W, H = 48, 27

_PIXELS: dict[tuple, np.ndarray | None] = {}     # a sample frame's pixels, read once


# --------------------------------------------------------------------------
# the transfer: one formula for the player, the export and the prediction
# --------------------------------------------------------------------------

def clean(tone) -> dict | None:
    """A tone as the board keeps it, clamped; None when it changes nothing."""
    if not isinstance(tone, dict):
        return None
    try:
        p = min(max(float(tone.get("p", 1.0)), P_RANGE[0]), P_RANGE[1])
        r = min(max(float(tone.get("r", 1.0)), GAIN_RANGE[0]), GAIN_RANGE[1])
        b = min(max(float(tone.get("b", 1.0)), GAIN_RANGE[0]), GAIN_RANGE[1])
    except (TypeError, ValueError):
        return None
    out = {"p": round(p, 3), "r": round(r, 3), "b": round(b, 3)}
    return None if all(abs(out[k] - 1.0) < 0.004 for k in out) else out


def apply(px: np.ndarray, tone: dict | None) -> np.ndarray:
    """`px` (…, 3) in 0..1 through the tone: out_c = gain_c * in ** p."""
    if not tone:
        return px
    out = np.power(np.clip(px, 0.0, 1.0), tone["p"]) * np.array([tone["r"], 1.0, tone["b"]], dtype=np.float32)
    return np.clip(out, 0.0, 1.0)


def ffmpeg(tone: dict | None) -> str:
    """The same transfer as an ffmpeg filter (with its trailing comma), or ""."""
    tone = clean(tone)
    if not tone:
        return ""
    def ch(g: float) -> str:
        return f"'clip(255*{g:.4f}*pow(val/255\\,{tone['p']:.4f})\\,0\\,255)'"
    return f"format=gbrp,lutrgb=r={ch(tone['r'])}:g={ch(1.0)}:b={ch(tone['b'])},format=yuv420p,"


# --------------------------------------------------------------------------
# measuring
# --------------------------------------------------------------------------

def stats(px: np.ndarray) -> dict | None:
    """Brightness and near-grey colour of pixels (N, 3) in 0..1. None when
    the picture is all shadow or all highlight.

    Brightness is the middle value of the whole picture, every pixel
    counted. Not a mean of "the mid-tones": which pixels are mid-tones
    changes as a shot gets brighter, so that reading moved the wrong way on
    a picture with a lot of black in it (found by tests/test_match.py: a
    darkened clip read brighter). The middle value of all pixels moves
    exactly as the transfer moves one pixel, so what is proposed is what
    the file shows."""
    px = px.reshape(-1, 3).astype(np.float32)
    if not len(px):
        return None
    luma = px @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    m = float(np.median(luma))
    if not MID[0] < m < MID[1]:
        return None
    mid = (luma > MID[0]) & (luma < MID[1])
    hi, lo = px.max(1), px.min(1)
    grey = mid & ((hi - lo) <= GREY * np.maximum(hi, 1e-3))
    share = float(grey.mean())
    out = {"m": round(m, 4), "grey": round(share, 3), "rg": None, "bg": None}
    if share >= MIN_GREY:
        g = px[grey].mean(0)
        out["rg"], out["bg"] = round(float(g[0] / max(g[1], 1e-3)), 4), round(float(g[2] / max(g[1], 1e-3)), 4)
    return out


def _read(path: Path) -> np.ndarray | None:
    from .reference import _read_jpeg
    a = _read_jpeg(path, W, H)
    return None if a is None else a.astype(np.float32) / 255.0


def pixels_of(clips: dict[str, dict], it: dict, read=_read) -> np.ndarray | None:
    """Up to SAMPLES of the index's sample frames inside the seconds the
    shot uses, as one (N, 3) array. `read(path)` stands in for tests."""
    rec = clips.get(it["clip_id"] or "") or {}
    smp = rec.get("samples") or {}
    times, files = smp.get("times") or [], smp.get("files") or []
    inside = [i for i, t in enumerate(times) if it["src_start"] - 0.25 <= t <= it["src_end"] + 0.25]
    if not inside and times:
        mid = (it["src_start"] + it["src_end"]) / 2
        inside = [int(np.argmin([abs(t - mid) for t in times]))]
    if not inside:
        return None
    pick = sorted({inside[int(round(k))] for k in np.linspace(0, len(inside) - 1, min(SAMPLES, len(inside)))})
    got = []
    for i in pick:
        key = (rec.get("id"), i)
        if key not in _PIXELS:
            _PIXELS[key] = read(indexer.clip_dir(rec["id"]) / files[i])
        if _PIXELS[key] is not None:
            got.append(_PIXELS[key].reshape(-1, 3))
    return np.concatenate(got) if got else None


# --------------------------------------------------------------------------
# the proposal
# --------------------------------------------------------------------------

def tone_for(st: dict, target: dict, strength: float) -> dict | None:
    """The tone that moves a shot's reading `st` a share of the way to its
    scene's `target`, or None when it is already inside the tolerances."""
    p = r = b = 1.0
    if abs(target["m"] - st["m"]) >= EXPO_TOL:
        want = st["m"] + strength * (target["m"] - st["m"])
        p = math.log(max(want, 1e-3)) / math.log(max(min(st["m"], 0.999), 1e-3))
    for k in ("rg", "bg"):
        if st.get(k) is not None and target.get(k) is not None and abs(target[k] - st[k]) >= CAST_TOL:
            g = (st[k] + strength * (target[k] - st[k])) / st[k]
            if k == "rg":
                r = g
            else:
                b = g
    return clean({"p": p, "r": r, "b": b})


def _say(st: dict, target: dict, tone: dict, scene: str) -> str:
    bits = []
    d = target["m"] - st["m"]
    if abs(tone["p"] - 1) >= 0.004:
        stops = abs(math.log2(max(target["m"], 1e-3) / max(st["m"], 1e-3)))
        bits.append(f"{'darker' if d > 0 else 'brighter'} than the rest of {scene} by about {stops:.1f} of a stop")
    if st.get("rg") is not None and target.get("rg") is not None:
        warm = (st["rg"] - st["bg"]) - (target["rg"] - target["bg"])
        if abs(tone["r"] - 1) >= 0.004 or abs(tone["b"] - 1) >= 0.004:
            bits.append(f"{'warmer' if warm > 0 else 'cooler'} in its whites")
    return (" and ".join(bits) or "a little off the rest").capitalize() + "."


def propose(items: list[dict], clips: dict[str, dict], strength: float = 1.0, read=_read,
            pixels: dict[str, np.ndarray] | None = None) -> dict:
    """What matching would change, changing nothing. -> {shots: [one row per
    shot that would change], same (already matching), unread (no reading),
    alone (the only shot of its scene), scenes: [{title, spread before and
    after}]}. `strength` 0..1 scales STRENGTH (the tab's slider). `pixels`:
    key -> (N, 3) pixels, for tests."""
    k = STRENGTH * min(max(float(strength), 0.0), 1.0)
    shots = [it for it in items if it["kind"] == "shot" and not it.get("freeze")]
    px: dict[str, np.ndarray] = {}
    st: dict[str, dict] = {}
    unread: list[str] = []
    for it in shots:
        a = (pixels or {}).get(it["key"]) if pixels is not None else pixels_of(clips, it, read)
        # the reading is of the footage as filmed: a tone already on the shot is not counted twice
        s = stats(a) if a is not None else None
        if s is None:
            unread.append(it["key"])
        else:
            px[it["key"]], st[it["key"]] = a, s
    rows, same, alone, scenes = [], [], [], []
    by_scene: dict[str, list[dict]] = {}
    for it in shots:
        if it["key"] in st:
            by_scene.setdefault(it["beat_id"], []).append(it)
    for beat, its in by_scene.items():
        title = its[0].get("beat_title") or "this part"
        if len(its) < 2:
            alone += [it["key"] for it in its]
            continue
        target = {"m": float(np.median([st[it["key"]]["m"] for it in its]))}
        for c in ("rg", "bg"):
            vals = [st[it["key"]][c] for it in its if st[it["key"]][c] is not None]
            target[c] = float(np.median(vals)) if len(vals) >= 2 else None
        before = [st[it["key"]]["m"] for it in its]
        after = []
        for it in its:
            s = st[it["key"]]
            tone = tone_for(s, target, k) if k > 0 else None
            if tone is None:
                same.append(it["key"])
                after.append(s["m"])
                continue
            s2 = stats(apply(px[it["key"]], tone)) or s
            after.append(s2["m"])
            rows.append({"key": it["key"], "n": it["n"], "clip_id": it["clip_id"], "shot_id": it["shot_id"], "scene": title,
                         "at": it["seq_start"], "tone": tone, "why": _say(s, target, tone, f"“{title}”"),
                         "before": s, "after": s2, "target": {a: (round(v, 4) if v is not None else None) for a, v in target.items()},
                         "cast_read": s["rg"] is not None})
        scenes.append({"title": title, "shots": len(its), "spread": [round(float(max(before) - min(before)), 4),
                                                                   round(float(max(after) - min(after)), 4)]})
    return {"shots": sorted(rows, key=lambda r: r["at"]), "same": len(same), "unread": len(unread), "alone": len(alone),
            "scenes": scenes, "strength": round(k / STRENGTH, 2) if STRENGTH else 0.0}


def ops(proposal: dict) -> list[dict]:
    return [{"op": "set_shot", "shot": r["key"], "tone": r["tone"]} for r in proposal["shots"]]


def say(proposal: dict) -> str:
    n = len(proposal["shots"])
    if not n:
        return "Your clips already match inside each part, so nothing was changed."
    worst = max(proposal["scenes"], key=lambda s: s["spread"][0], default=None)
    out = f"Matched {n} shot{'s' * (n != 1)} to the rest of {'its' if n == 1 else 'their'} part"
    if worst and worst["spread"][0] > 0:
        out += (f". In “{worst['title']}” the brightest and darkest shots were {worst['spread'][0] * 100:.0f} points apart "
                f"(of 100) and are now {worst['spread'][1] * 100:.0f}")
    out += ". Nothing was changed between parts: a warm room after a cool street is the day. Undo takes it all back; a shot's own match comes off under Adjust."
    return out
