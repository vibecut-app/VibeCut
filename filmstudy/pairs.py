"""Every cut, looked at from both sides.

A cut joins the last frames of one shot to the first frames of the next.
Whether it reads as a jolt, a continuation or a rhyme depends on what
carries across it, so each cut is measured on the things that can carry:

  movement   the camera's direction and speed going out against coming in
  zoom       a push-in going out that is still a push-in coming in
  shape      the two frames as maps of light and dark (a graphic match)
  lines      where the slanted lines of each frame meet
  eye        where attention sat before the cut and where it is asked to
             go after it (Apple's saliency, when available)
  light      the brightness and colour step
  blur       whether the outgoing frames are smeared by speed (a whip)
  sound      how far the cut sits from the nearest hit and the nearest
             beat, and whether the level steps with it

Each measurement is kept as a number. The names (techniques.py) are laid
over the numbers afterwards and can be argued with separately.
"""

from __future__ import annotations

import numpy as np

from cutgrammar import flow as cg_flow

from . import lines, sound as snd_mod

EDGE = 6            # frames either side read as "at the cut"
MOVING = 0.06       # frame widths per second: slower than this has no direction to carry [prior]


def _vec(cam: dict) -> np.ndarray:
    return np.array([cam["pan"], cam["tilt"]])


def side(fl: cg_flow.Flow, a: int, b: int, fps: float) -> dict:
    return cg_flow.camera(fl, a, b, fps)


def clean(A, B) -> tuple[int, int]:
    """The last frame of A and the first of B that show the shots themselves:
    where the join is made through a cover, the frames either side of it."""
    return (max(A.start, B.start - 1 - getattr(A, "cover_out", 0)),
            min(B.end - 1, B.start + getattr(B, "cover_in", 0)))


def measure(k: int, shots: list, film, fl: cg_flow.Flow, reading, textures: list[dict],
            eyes: dict | None = None, snd: snd_mod.Sound | None = None) -> dict:
    """The cut into shots[k] (k >= 1)."""
    A, B = shots[k - 1], shots[k]
    cut = B.start
    fps = film.fps
    # the frames either side, never reaching across another cut; the step into
    # the first frame of a shot is the cut itself, so sides start one later
    lf, ff = clean(A, B)
    out_a, out_b = max(A.start + 1, lf + 1 - EDGE), lf + 1
    in_a, in_b = ff + 1, min(B.end, ff + 1 + EDGE)
    if out_b <= out_a:
        out_a, out_b = max(A.start + 1, cut - EDGE), cut
    if in_b <= in_a:
        in_a, in_b = cut + 1, min(B.end, cut + 1 + EDGE)
    cam_out = side(fl, out_a, out_b, fps)
    cam_in = side(fl, in_a, in_b, fps)
    last, first = film.grey[lf], film.grey[ff]

    d: dict = {"shot": k, "frame": cut, "t": round(cut / fps, 3),
               "out": cam_out, "in": cam_in}

    # movement carried
    vo, vi = _vec(cam_out), _vec(cam_in)
    so, si = float(np.hypot(*vo)), float(np.hypot(*vi))
    stepped = textures[k - 1]["kind"] in ("stepped", "stop motion") or textures[k]["kind"] in ("stepped", "stop motion")
    if so >= MOVING and si >= MOVING:
        cos = float(vo @ vi / (so * si))
        d["direction"] = {"cos": round(cos, 3), "speed_ratio": round(si / so, 2)}
    else:
        d["direction"] = None
    d["speed"] = {"out": round(so, 3), "in": round(si, 3)}
    d["zoom"] = {"out": cam_out["zoom"], "in": cam_in["zoom"]}
    d["flow_conf"] = round(min(cam_out["conf"], cam_in["conf"]), 3)
    d["stepped_side"] = stepped

    # shape
    d["shape"] = lines.layout_match(last, first)
    d["symmetry"] = {"out": lines.symmetry(last), "in": lines.symmetry(first)}
    vo_, vi_ = lines.vanishing(last), lines.vanishing(first)
    d["vanishing"] = {"out": vo_, "in": vi_,
                      "apart": round(float(np.hypot(vo_["x"] - vi_["x"], vo_["y"] - vi_["y"])), 3)
                      if vo_ and vi_ else None}
    wo, wi = lines.weight(last), lines.weight(first)
    d["weight"] = {"out": wo, "in": wi, "apart": round(float(np.hypot(wo["x"] - wi["x"], wo["y"] - wi["y"])), 3)}

    # eye
    if eyes is not None:
        eo, ei = eyes.get(lf), eyes.get(ff)
        d["eye"] = ({"out": {"x": eo["x"], "y": eo["y"]}, "in": {"x": ei["x"], "y": ei["y"]},
                     "apart": round(float(np.hypot(eo["x"] - ei["x"], eo["y"] - ei["y"])), 3)}
                    if eo and ei else None)

    # light
    d["light"] = {"out": round(float(reading.bright[lf]), 1), "in": round(float(reading.bright[ff]), 1),
                  "colour": round(float(reading.colour[cut]), 3)}
    if ff - lf > 1:
        d["cover"] = {"frames": ff - lf - 1, "from": lf + 1, "to": ff}

    # blur: sharpness of the last frames against the shot's own usual
    def rel_sharp(a: int, b: int, whole: slice) -> float | None:
        base = float(np.median(reading.sharp[whole])) if whole.stop - whole.start > 2 else 0.0
        return round(float(np.median(reading.sharp[a:b])) / base, 2) if base > 1e-6 and b > a else None
    d["sharp"] = {"out": rel_sharp(max(A.start, cut - 3), cut, slice(A.start, A.end)),
                  "in": rel_sharp(cut, min(B.end, cut + 3), slice(B.start, B.end))}

    # sound
    if snd is not None:
        t = cut / fps
        on_t = np.array([o["t"] for o in snd.onsets]) if snd.onsets else np.zeros(0)
        off, i = snd_mod.nearest(on_t, t)
        row = {"onset": round(off, 3) if off is not None else None,
               "onset_strength": snd.onsets[i]["strength"] if i is not None else None,
               "onset_band": snd.onsets[i]["band"] if i is not None else None}
        boff, bi = snd_mod.nearest(snd.beats, t)
        if boff is not None:
            row["beat"] = round(boff, 3)
            row["beat_support"] = round(float(snd.beat_support[bi]), 2)
            # phase within the beat: 0 on the beat, 0.5 halfway to the next
            j = int(np.searchsorted(snd.beats, t) - 1)
            if 0 <= j < len(snd.beats) - 1:
                row["phase"] = round(float((t - snd.beats[j]) / (snd.beats[j + 1] - snd.beats[j])), 3)
        hop = snd.hop_s
        h = int(t / hop)
        w = int(0.3 / hop)
        if h - w >= 0 and h + w < len(snd.level):
            row["level_step"] = round(float(np.median(snd.level[h:h + w]) - np.median(snd.level[h - w:h])), 1)
        d["sound"] = row
    return d
