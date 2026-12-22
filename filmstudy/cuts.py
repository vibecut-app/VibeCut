"""Where one shot ends and the next begins, in a film cut to be watched.

cutgrammar's `shots.detect` was built for a phone shoot: histogram
distance, nothing shorter than 0.4 s. A film like the ones studied here
breaks both assumptions. Shots last three frames. Whole passages are
hyperlapse or stop motion, where *every* frame is a new photograph and a
frame-difference detector sees a cut on each of them. And two shots of the
same forest share a histogram.

So a cut is found by asking a different question of each frame pair: once
the camera's own move is taken out (flow.py), is this still the same
picture? `same[i]` is that answer for the step into frame i, -1..1. A
continuing shot stays high through a whip pan; a hyperlapse sits in the
middle (same place, new photograph); a cut falls to nothing -- once, with
the frames either side of it agreeing with their own neighbours.

Index convention as everywhere: values describe the change INTO frame i.
Every limit is a prior, checked by eye on contact sheets (study.py writes
them) and not yet calibrated on a labelled set.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from cutgrammar import flow as cg_flow
from cutgrammar import shots as cg_shots

CUT_SAME = 0.33        # under this the two frames are not the same picture
CUT_DROP = 0.22        # ...and this far under the steps either side: an isolated break, not a run of them
COLOUR_CUT = 0.5       # histogram distance that is a new picture whatever the layout says
COLOUR_SAME = 0.62     # ...as long as the layout doesn't hold either
LOOK = 3               # frames either side a cut is confirmed over
ACROSS_SAME = 0.5      # frames two apart across a real cut stay this unlike
HOLD_DIFF = 0.7        # mean luma change (0-255) under which a frame is the one before, repeated
STEP_SAME = 0.78       # a shot whose frames are typically less alike than this is stepped (a new photo per frame)
MIN_SIDE = 2           # a shot is at least this many frames, or it is a flash
STROBE_FRAMES = 8      # two cuts this close whose outer frames match are a flicker inside one shot
STROBE_SAME = 0.55
STILLS_GAP = 5         # cuts this close together, four or more running, are one barrage of single frames
STILLS_RUN = 4
# A hard cut between two pictures built alike (one grade, the subject in the
# middle of both, dark edges) never falls to CUT_SAME: across such cuts the
# likeness stays at 0.35 to 0.9, and frames a few apart still look "alike". What
# gives it away is that it happens once, in footage that holds on both sides.
BREAK_WIN = 6          # frames either side that must hold
BREAK_FLOOR = 0.8      # ...at least this well: stop motion steps every few frames and does not hold
BREAK_DROP = 0.1       # the break is this far under all of them
BREAK_COLOUR = 0.15    # and the colour changes, at least this much
BREAK_RATIO = 3.0      # and that many times more than anywhere in the window
PASS_SHARP = 0.6       # marks a few frames apart with frames this much softer than the footage around them
                       # are one join made through a blur, a cover or a flare, not several cuts
PASS_AROUND = 12       # frames either side the footage around is read from


@dataclass
class Reading:
    """Per-frame measures the cuts and the textures are read from."""
    same: np.ndarray       # -1..1, the step into frame i after the camera's move is removed
    colour: np.ndarray     # 0..1 histogram distance
    diff: np.ndarray       # mean absolute luma change, 0-255
    sharp: np.ndarray      # mean gradient magnitude: drops in motion blur
    bright: np.ndarray     # mean luma


@dataclass
class Shot:
    index: int
    start: int
    end: int               # exclusive
    fps: float
    cut_in: dict = field(default_factory=dict)   # how it was entered: kind, the numbers at the cut
    cover_in: int = 0      # frames at its head that are the cover of the join into it (a blur, a hand, a flare)
    cover_out: int = 0     # frames at its tail that are the cover of the join out of it

    @property
    def start_t(self) -> float:
        return self.start / self.fps

    @property
    def end_t(self) -> float:
        return self.end / self.fps

    @property
    def frames(self) -> int:
        return self.end - self.start

    @property
    def duration(self) -> float:
        return self.frames / self.fps


def _warp_same(a: np.ndarray, b: np.ndarray, tx: float, ty: float, zoom: float, roll: float) -> float:
    """Correlation of a with b after b is put back by the camera model
    (shift, zoom, roll about the centre). a, b: (H, W) float32."""
    h, w = a.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    x = xx - w / 2; y = yy - h / 2
    sx = xx + tx + zoom * x - roll * y
    sy = yy + ty + zoom * y + roll * x
    ok = (sx >= 0) & (sx < w - 1) & (sy >= 0) & (sy < h - 1)
    if ok.mean() < 0.3:
        return -2.0
    x0 = np.clip(np.floor(sx).astype(np.int32), 0, w - 2)
    y0 = np.clip(np.floor(sy).astype(np.int32), 0, h - 2)
    fx = sx - x0; fy = sy - y0
    wb = (b[y0, x0] * (1 - fx) * (1 - fy) + b[y0, x0 + 1] * fx * (1 - fy)
          + b[y0 + 1, x0] * (1 - fx) * fy + b[y0 + 1, x0 + 1] * fx * fy)
    pa = a[ok]; pb = wb[ok]
    pa = pa - pa.mean(); pb = pb - pb.mean()
    den = float(np.sqrt((pa * pa).sum() * (pb * pb).sum()))
    return float((pa * pb).sum() / den) if den > 1e-6 else 0.0


def alike(grey: np.ndarray, i: int, j: int) -> float:
    """How alike frames i and j are with their best single shift removed.
    For pairs that are not neighbours (a look across a cut)."""
    a = grey[i, ::2, ::2].astype(np.float32); b = grey[j, ::2, ::2].astype(np.float32)
    dx, dy, _ = cg_flow.shifts(a[None], b[None])
    return max(cg_flow.matched(a, b, float(dx[0]), float(dy[0])), cg_flow.matched(a, b, 0, 0))


def read(frames: np.ndarray, grey: np.ndarray, fl: cg_flow.Flow) -> Reading:
    n = len(grey)
    half = grey[:, ::2, ::2]
    same = np.ones(n, np.float32)
    for i in range(1, n):
        a = half[i - 1].astype(np.float32); b = half[i].astype(np.float32)
        plain = cg_flow.matched(a, b, fl.gdx[i] / 2, fl.gdy[i] / 2)
        if plain < 0.9:
            # zoom and roll are per-pixel rates, so only the shift halves with the picture
            model = _warp_same(a, b, fl.tx[i] / 2, fl.ty[i] / 2, float(fl.zoom[i]), float(fl.roll[i]))
            plain = max(plain, model, cg_flow.matched(a, b, 0, 0))
        same[i] = plain
    colour = np.zeros(n, np.float32)
    diff = np.zeros(n, np.float32)
    sharp = np.zeros(n, np.float32)
    bright = np.zeros(n, np.float32)
    prev_h = None
    for a in range(0, n, 512):
        h = cg_shots.histograms(frames[a:a + 512])
        if prev_h is not None:
            colour[a] = 1.0 - np.minimum(prev_h, h[0]).sum()
        colour[a + 1:a + len(h)] = cg_shots.hist_distance(h)
        prev_h = h[-1]
        g = grey[a:a + 513].astype(np.float32)
        m = min(512, len(g))
        diff[a + 1:a + len(g)] = np.abs(np.diff(g, axis=0)).mean(axis=(1, 2))
        gx = np.abs(np.diff(g[:m], axis=2)).mean(axis=(1, 2))
        gy = np.abs(np.diff(g[:m], axis=1)).mean(axis=(1, 2))
        sharp[a:a + m] = gx + gy
        bright[a:a + m] = g[:m].mean(axis=(1, 2))
    return Reading(same, colour, diff, sharp, bright)


def isolated(r: Reading) -> np.ndarray:
    """Steps that are a break all by themselves: the picture holds for
    BREAK_WIN frames either side and changes once, with a change of colour
    nothing near it has. True per frame."""
    s, c = r.same, r.colour
    n = len(s)
    out = np.zeros(n, bool)
    W = BREAK_WIN
    for i in range(W + 1, n - W - 1):
        if c[i] < BREAK_COLOUR:
            continue
        hold = min(float(s[i - W:i].min()), float(s[i + 1:i + 1 + W].min()))
        quiet = max(float(c[i - W:i].max()), float(c[i + 1:i + 1 + W].max()))
        out[i] = hold >= BREAK_FLOOR and hold - s[i] >= BREAK_DROP and c[i] >= BREAK_RATIO * quiet
    return out


def detect(r: Reading, grey: np.ndarray, fps: float) -> tuple[list[Shot], list[dict]]:
    """Shots from the reading, and the strobes found on the way.

    A candidate is a step where the picture stops being the same; it is
    kept when the frames a little further apart across it are still unlike.
    Two kept cuts a few frames apart whose outer frames are the same
    picture are not two cuts but a flicker inside one shot (a title strobing
    against lights): they are taken out and returned as a strobe."""
    n = len(r.same)
    s = r.same
    alone = isolated(r)
    cand: list[tuple[int, str]] = []
    for i in range(1, n):
        lo = s[i - 1] if i > 1 else 1.0
        hi = s[i + 1] if i + 1 < n else 1.0
        if s[i] < CUT_SAME and s[i] < min(lo, hi) - CUT_DROP:
            cand.append((i, "layout"))
        elif s[i] < CUT_SAME and r.colour[i] >= 0.2:
            cand.append((i, "layout+colour"))
        elif r.colour[i] >= COLOUR_CUT and s[i] < COLOUR_SAME:
            cand.append((i, "colour"))
        elif alone[i]:
            cand.append((i, "break"))
    cuts: list[tuple[int, dict]] = []
    for i, why in cand:
        a = max(i - LOOK, 0); b = min(i + LOOK - 1, n - 1)
        # the look across must not cross another candidate's frames
        prev_c = max([c for c, _ in cand if c < i], default=0)
        next_c = min([c for c, _ in cand if c > i], default=n)
        a = max(a, prev_c); b = min(b, next_c - 1)
        across = alike(grey, a, b) if b > a else 0.0
        # two pictures built alike stay "alike" a few frames apart; a break that
        # stands alone in footage that holds is a cut all the same
        if across >= ACROSS_SAME and (b - a) >= 2 and not alone[i]:
            continue
        cuts.append((i, {"kind": "cut", "why": why, "same": round(float(s[i]), 3),
                         "colour": round(float(r.colour[i]), 3), "across": round(float(across), 3)}))
    strobes: list[dict] = []
    keep: list[tuple[int, dict]] = []
    i = 0
    while i < len(cuts):
        c1 = cuts[i][0]
        # the furthest cut a few frames on after which the picture is the one
        # before c1 again: everything between is flicker
        back = None
        j = i + 1
        while j < len(cuts) and cuts[j][0] - c1 <= STROBE_FRAMES:
            if c1 >= 1 and alike(grey, c1 - 1, cuts[j][0]) >= STROBE_SAME:
                back = j
            j += 1
        if back is not None:
            c2 = cuts[back][0]
            strobes.append({"start": c1, "end": c2, "t": round(c1 / fps, 3), "frames": c2 - c1,
                            "flickers": back - i})
            i = back + 1
            continue
        keep.append(cuts[i])
        i += 1
    # flickers that follow one another are one strobe
    merged: list[dict] = []
    for st in strobes:
        if merged and st["start"] - merged[-1]["end"] <= STROBE_FRAMES:
            merged[-1]["end"] = st["end"]; merged[-1]["frames"] = st["end"] - merged[-1]["start"]
            merged[-1]["flickers"] += st["flickers"]
        else:
            merged.append(st)
    strobes = merged
    for st in strobes:
        st["kind"] = "strobe"
    # a barrage of single frames, each a different photograph, is one passage
    # (stepped time at its limit), not thirty shots: counting each frame as a
    # shot would make the film's pace a fiction
    # ...and marks a few frames apart with soft frames between them are one
    # join made through something: a whip, a body or a hand over the lens, a
    # flare. One cut, in the middle of the cover, and the frames of the cover
    # are kept out of what is measured either side of it.
    kept: list[tuple[int, dict]] = []
    covers: dict[int, tuple[int, int]] = {}
    i = 0
    while i < len(keep):
        j = i
        while j + 1 < len(keep) and keep[j + 1][0] - keep[j][0] <= STILLS_GAP:
            j += 1
        a, b = keep[i][0], keep[j][0]
        soft = None
        if j > i:
            around = np.concatenate([r.sharp[max(a - PASS_AROUND - 2, 0):max(a - 2, 0)],
                                     r.sharp[min(b + 2, n):min(b + 2 + PASS_AROUND, n)]])
            base = float(np.median(around)) if len(around) else 0.0
            soft = float(np.median(r.sharp[a:b])) / base if base > 1e-6 else None
        if soft is not None and soft < PASS_SHARP:
            m = (a + b) // 2
            info = dict(keep[i][1]); info.update({"kind": "pass", "marks": j - i + 1, "cover": [a, b],
                                                  "sharp": round(soft, 2)})
            kept.append((m, info))
            covers[m] = (a, b)
        elif j - i + 1 >= STILLS_RUN:
            strobes.append({"start": keep[i][0], "end": keep[j][0], "t": round(keep[i][0] / fps, 3),
                            "frames": keep[j][0] - keep[i][0], "flickers": j - i + 1, "kind": "stills"})
            kept.extend([keep[i], keep[j]])
        else:
            kept.extend(keep[i:j + 1])
        i = j + 1
    keep = kept
    # a barrage inside a strobe is the strobe
    strobes = [d for d in strobes if not (d["kind"] == "stills" and any(
        o["kind"] == "strobe" and o["start"] <= d["start"] and d["end"] <= o["end"] for o in strobes))]
    strobes.sort(key=lambda d: d["start"])
    bounds = [0] + [c for c, _ in keep] + [n]
    infos = [{}] + [d for _, d in keep]
    shots = [Shot(k, a, b, fps, info) for k, (a, b, info) in enumerate(zip(bounds[:-1], bounds[1:], infos))]
    for k in range(1, len(shots)):
        if shots[k].start in covers:
            a, b = covers[shots[k].start]
            shots[k - 1].cover_out = min(shots[k].start - a, max(shots[k - 1].frames - 1, 0))
            shots[k].cover_in = min(b - shots[k].start, max(shots[k].frames - 1, 0))
    return shots, strobes


def texture(r: Reading, shot: Shot) -> dict:
    """How time moves inside a shot: played as filmed, held, or stepped.

    held    -- share of frames that repeat the one before (a freeze, or
               stop motion shot "on twos": one photograph over two frames)
    cadence -- the usual number of frames each picture stays up, when held
    stepped -- the frames are a run of separate photographs (timelapse,
               hyperlapse, stop motion): the place continues, the movement
               between frames doesn't
    """
    a, b = shot.start + 1, shot.end
    if b - a < 1:
        return {"held": 0.0, "cadence": 1, "stepped": False, "same": None, "kind": "flash"}
    d = r.diff[a:b]; s = r.same[a:b]
    held = d < HOLD_DIFF
    share = float(held.mean())
    # cadence: lengths of runs between changes
    change = np.flatnonzero(~held)
    cadence = 1
    if len(change) >= 2 and share >= 0.25:
        cadence = int(round(float(np.median(np.diff(change)))))
    moving = s[~held]
    typical = float(np.median(moving)) if len(moving) else 1.0
    stepped = bool(len(moving) >= 3 and typical < STEP_SAME)
    if shot.frames < MIN_SIDE + 1:
        kind = "flash"
    elif share >= 0.9:
        kind = "still"
    elif cadence >= 2 and share >= 0.3:
        kind = "stop motion" if not stepped or cadence >= 2 else "stepped"
    elif stepped:
        kind = "stepped"
    else:
        kind = "live"
    return {"held": round(share, 3), "cadence": cadence, "stepped": stepped,
            "same": round(typical, 3), "kind": kind}
