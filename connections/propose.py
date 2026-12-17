"""The close look at one pair: what could join these two shots, and where.

For a pair that made the shortlist both shots are read at film rate and every
place the first could be left is tried against every place the second could
be entered. Out of that come several *ideas*, not one score, because one
pair can be joined more than one way and the sequence planner chooses:

    shape      the lines of one frame continue in the next (a graphic match)
    stripes    evenly spaced lines in both, at the same angle
    figure     one thing on an even ground, in the same spot in both
    frame      a rectangle inside both frames in the same place
    person     someone the same size in the same part of the frame
    action     someone moving there in both: a movement carried across
    pan        the picture travels the same way at the cut
    push       both push in (or pull back) at the cut
    through    lines run to a point in the first; the cut goes down them
    alive      a photograph, then the scene it was taken of, moving
    colour     the same few colours carry across
    contrast   the same composition, the opposite feeling
    cut        nothing: a plain cut, scored for how rough it is

Each idea says the two seconds it is about (in each clip's own file), what
was measured, what would have to be done to make it land, whether the export
can do that, how sure it is, and what to fall back to.

**How sure.** A measurement only counts against what it reads between pairs
of this same shoot picked at random (`null`). A whole shoot filmed on one
street has the same lines everywhere; there, lines matching means nothing,
and the same number has to clear a higher bar. An idea is proposed only when
its measurement is above nearly all of those random pairs *and* above a
plain floor.

**What is never done.** No idea is proposed from labels or from similarity of
subject alone: every one names a frame of each shot and a measurement of
those two frames. Depth and limb positions are not read (shot.py), so no
idea claims them.

Every number is a prior.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import flow, shape
from .search import people_match, person, same_view, _iou
from .shot import MIN_KEEP, Rep, gap_m

TOP = 8                  # frame pairs laid on each other, per pair of shots
ABOVE = 0.95             # a measurement has to beat this share of the shoot's random pairs [prior]
EXPORT_FRAME = 1 / 30.0
FAST = 0.8               # a pan this fast (shares of the frame a second) hides a cut completely [prior]
FAST_PUSH = 0.5          # ...and a push growing this much a second [prior]
PUNCH_MAX = 0.25         # board.PUNCH_MAX: how far the export can push into a shot
DISSOLVE_S = 0.5         # transitions.DUR_DEFAULT
# a plain floor per measurement, whatever the shoot's random pairs say [priors]
FLOOR = {"shape": 0.42, "stripes": 0.35, "figure": 0.4, "frame": 0.35, "person": 0.45, "action": 0.4,
         "pan": 0.3, "push": 0.3, "through": 0.35, "alive": 0.5, "colour": 0.8, "contrast": 0.5}
# what a landed connection of each kind is worth next to the others: a graphic
# match is the rarest thing an editor finds, shared colour the commonest [priors]
WORTH = {"shape": 1.0, "stripes": 0.95, "figure": 0.95, "frame": 0.9, "alive": 1.0, "through": 0.85, "action": 0.85,
         "pan": 0.8, "push": 0.75, "person": 0.7, "contrast": 0.6, "colour": 0.4, "callback": 0.7, "cut": 0.0}
NAME = {"shape": "Graphic match", "stripes": "Lines into lines", "figure": "Figure match", "frame": "Frame within a frame",
        "person": "Person in the same place", "action": "A movement carried across", "pan": "Cut on a pan",
        "push": "Cut on a push", "through": "Travel into the next place", "alive": "The photograph comes alive",
        "colour": "Colour bridge", "contrast": "Contrast cut", "callback": "Callback", "cut": "Plain cut"}


@dataclass
class Connection:
    a: str                             # the shot left
    b: str                             # the shot entered
    kind: str
    idea: str                          # the creative idea, one sentence
    why: str                           # what it does for the story
    t_out: float                       # seconds in a's file: the last moment of it shown
    t_in: float                        # seconds in b's file: the first moment of it shown
    evidence: list = field(default_factory=list)       # [{what, value, against, says}]
    transform: dict = field(default_factory=dict)      # what has to be done to make it land
    join: dict = field(default_factory=lambda: {"kind": "cut"})
    feasibility: dict = field(default_factory=lambda: {"level": "can", "says": "a cut on these two frames"})
    confidence: float = 0.0
    strength: float = 0.0              # 0..1, the measurement after what the export can really do
    fallback: str = "a plain cut at the same two frames"
    needs: list = field(default_factory=list)          # what the renderer has to be able to do
    marks: dict = field(default_factory=dict)          # what to draw on the two frames in the report
    apart: bool = False                # a callback: the two are not neighbours, they answer each other across the video
    rare: float = 1.0                  # 1 = few pairs of this shoot have this kind of connection; set by graph.build (COMMON)

    @property
    def value(self) -> float:
        """What the planner weighs: how good, how sure, whether it can be drawn, and how rare it is on this shoot."""
        can = {"can": 1.0, "near": 0.6, "cannot": 0.0}[self.feasibility["level"]]
        return round(WORTH.get(self.kind, 0.5) * self.strength * (0.5 + 0.5 * self.confidence) * can * self.rare, 4)

    def public(self) -> dict:
        return {"from": self.a, "to": self.b, "kind": self.kind, "name": NAME.get(self.kind, self.kind), "idea": self.idea,
                "narrative": self.why, "source_s": round(self.t_out, 3), "destination_s": round(self.t_in, 3),
                "evidence": self.evidence, "transformation": self.transform, "join": self.join,
                "feasibility": self.feasibility, "confidence": round(self.confidence, 3), "strength": round(self.strength, 3),
                "value": self.value, "rare": round(self.rare, 3), "fallback": self.fallback, "renderer": self.needs, "apart": self.apart}


# --------------------------------------------------------------------------
# what a pair measures
# --------------------------------------------------------------------------

def _outs(a: Rep) -> np.ndarray:
    """Positions in a's candidate list where it may be left (on screen at least MIN_KEEP first)."""
    r = a.reel
    return np.flatnonzero(r.t[r.cand] >= a.start + MIN_KEEP - 1e-3)


def _ins(b: Rep) -> np.ndarray:
    r = b.reel
    return np.flatnonzero(r.t[r.cand] <= b.end - MIN_KEEP + 1e-3)


def _motion(r: Rep, side: str) -> np.ndarray:
    """(candidates, 6): vx, vy, zoom, resid, sure, speed just before ("out") or after ("in") each candidate frame."""
    key = f"_m_{side}"
    got = r.reel._full.get(key)
    if got is None:
        rows = [flow.around(r.reel.track, int(i), r.reel.fps, side) for i in r.reel.cand]
        got = np.array([[m["vx"], m["vy"], m["zoom"], m["resid"], m["sure"], m["speed"]] for m in rows], np.float32).reshape(-1, 6)
        r.reel._full[key] = got
    return got


def measure(a: Rep, b: Rep) -> dict:
    """Every measurement of the pair with the frames it was read on. Both
    shots must have been looked at closely (`Rep.look`)."""
    ra, rb = a.reel, b.reel
    oa, ib = _outs(a), _ins(b)
    out: dict = {}
    if not len(oa) or not len(ib):
        return out
    # ---- the lines of one frame on the other
    cheap = 0.6 * (ra.hog[oa] @ rb.hog[ib].T) + 0.4 * (ra.layout[oa] @ rb.layout[ib].T)
    order = np.argsort(cheap, axis=None)[::-1]
    best, seen = None, set()
    for k in order:
        i, j = divmod(int(k), len(ib))
        if (i // 2, j // 2) in seen:                    # not the same half second twice
            continue
        seen.add((i // 2, j // 2))
        ea, eb = ra.feats[oa[i]]["edges"], rb.feats[ib[j]]["edges"]
        got = shape.align(ea, eb)
        if best is None or got["score"] > best["v"]:
            best = {"v": got["score"], "ca": int(oa[i]), "cb": int(ib[j]), **{k_: got[k_] for k_ in ("scale", "dx", "dy", "plain")}}
        if len(seen) >= TOP:
            break
    if best is not None:
        ea, eb = ra.feats[best["ca"]]["edges"], rb.feats[best["cb"]]["edges"]
        best["pushed"] = shape.lands(ea, eb, best["scale"])     # with a push into the middle and no slide
        out["shape"] = best
    # ---- evenly spaced lines in both
    sa = np.array([[f["stripes"]["strength"], f["stripes"]["angle"], f["stripes"]["period"]] for f in (ra.feats[i] for i in oa)], np.float32)
    sb = np.array([[f["stripes"]["strength"], f["stripes"]["angle"], f["stripes"]["period"]] for f in (rb.feats[j] for j in ib)], np.float32)
    d = np.abs(sa[:, None, 1] - sb[None, :, 1]) % 180.0
    d = np.minimum(d, 180.0 - d)
    ratio = np.minimum(sa[:, None, 2], sb[None, :, 2]) / np.maximum(np.maximum(sa[:, None, 2], sb[None, :, 2]), 1e-6)
    st = np.minimum(sa[:, None, 0], sb[None, :, 0]) * np.clip(1 - d / 15.0, 0, 1) * (0.4 + 0.6 * ratio)
    # lines that hold for a whole shot match at every frame alike: of equals, the frames a dissolve has room at
    end_a = float((a.rec or {}).get("duration") or ra.t[-1] + 1 / ra.fps)
    roomy = 0.02 * ((end_a - ra.t[ra.cand[oa]] >= DISSOLVE_S / 2)[:, None] & (rb.t[rb.cand[ib]] >= DISSOLVE_S / 2)[None, :])
    k = int(np.argmax(st + roomy * (st > 0)))
    i, j = divmod(k, len(ib))
    if st[i, j] > 0:
        out["stripes"] = {"v": float(st[i, j]), "ca": int(oa[i]), "cb": int(ib[j]), "angle": [float(sa[i, 1]), float(sb[j, 1])],
                          "period": [float(sa[i, 2]), float(sb[j, 2])], "apart_deg": float(d[i, j])}
    # ---- one thing on an even ground; a frame within the frame (every other candidate: the slower readings)
    fa = [(int(c), ra.full(int(ra.cand[c]))) for c in oa[::2]]
    fb = [(int(c), rb.full(int(rb.cand[c]))) for c in ib[::2]]
    fig, frm = None, None
    for ca, x in fa:
        for cb, y in fb:
            gx, gy = x["figure"], y["figure"]
            if gx["isolated"] > 0.3 and gy["isolated"] > 0.3:
                dist = float(np.hypot(gx["x"] - gy["x"], gx["y"] - gy["y"]))
                size = min(gx["area"], gy["area"]) / max(gx["area"], gy["area"], 1e-6)
                v = min(gx["isolated"], gy["isolated"]) * max(0.0, 1 - dist / 0.2) * (0.4 + 0.6 * size ** 0.5)
                if fig is None or v > fig["v"]:
                    fig = {"v": float(v), "ca": ca, "cb": cb, "a": gx, "b": gy, "dist": dist, "size": float(size)}
            rx, ry = x["frame"], y["frame"]
            if rx["strength"] > 0.3 and ry["strength"] > 0.3:
                v = min(rx["strength"], ry["strength"]) * _iou(rx, ry)
                if frm is None or v > frm["v"]:
                    frm = {"v": float(v), "ca": ca, "cb": cb, "a": rx, "b": ry, "overlap": float(_iou(rx, ry))}
    if fig and fig["v"] > 0:
        out["figure"] = fig
    if frm and frm["v"] > 0:
        out["frame"] = frm
    # ---- lines running to a point in the first, on the side it is left from
    cv = max(((x["converge"]["strength"], ca, x["converge"]) for ca, x in fa), key=lambda v: v[0], default=None)
    if cv and cv[0] > 0:
        out["through"] = {"v": float(cv[0]), "ca": cv[1], "a": cv[2]}
    # ---- the picture travelling the same way at the cut
    ma, mb = _motion(a, "out")[oa], _motion(b, "in")[ib]
    spa, spb = ma[:, 5][:, None], mb[:, 5][None, :]
    dot = ma[:, 0][:, None] * mb[:, 0][None, :] + ma[:, 1][:, None] * mb[:, 1][None, :]
    cos = dot / np.maximum(spa * spb, 1e-6)
    sure = np.minimum(ma[:, 4][:, None], mb[:, 4][None, :])
    both = np.minimum(spa, spb)
    # a cut hides in a movement in proportion to how fast it is: a hand's drift (a tenth of the frame a
    # second) hides nothing, a sweep of most of the frame a second hides anything (FAST) [prior]
    pan = np.clip(cos, 0, 1) ** 2 * (np.minimum(spa, spb) / np.maximum(np.maximum(spa, spb), 1e-6)) * np.clip((both - flow.MOVING) / (FAST - flow.MOVING), 0, 1) * np.clip(sure / 0.15, 0, 1)
    pan = pan * (both >= 2 * flow.MOVING)
    k = int(np.argmax(pan))
    i, j = divmod(k, len(ib))
    if pan[i, j] > 0:
        out["pan"] = {"v": float(pan[i, j]), "ca": int(oa[i]), "cb": int(ib[j]), "a": ma[i].tolist(), "b": mb[j].tolist(), "cos": float(cos[i, j])}
    za, zb = ma[:, 2][:, None], mb[:, 2][None, :]
    same = (np.sign(za) == np.sign(zb)) & (np.abs(za) >= flow.PUSHING) & (np.abs(zb) >= flow.PUSHING)
    lo, hi = np.minimum(np.abs(za), np.abs(zb)), np.maximum(np.abs(za), np.abs(zb))
    push = same * (lo / np.maximum(hi, 1e-6)) * np.clip((lo - flow.PUSHING) / (FAST_PUSH - flow.PUSHING), 0, 1) * np.clip(sure / 0.1, 0, 1)
    k = int(np.argmax(push))
    i, j = divmod(k, len(ib))
    if push[i, j] > 0:
        out["push"] = {"v": float(push[i, j]), "ca": int(oa[i]), "cb": int(ib[j]), "a": ma[i].tolist(), "b": mb[j].tolist()}
    # ---- someone in the same part of the frame (the index's boxes, once a second)
    ta, tb = ra.t[ra.cand[oa]], rb.t[rb.cand[ib]]
    per = None
    for x, t0 in zip(a.people, a.st):
        if t0 < ta.min() - 0.5 or t0 > ta.max() + 0.5:
            continue
        px = person(x)
        if not px:
            continue
        for y, t1 in zip(b.people, b.st):
            if t1 < tb.min() - 0.5 or t1 > tb.max() + 0.5:
                continue
            py = person(y)
            v = people_match(px, py)
            if v > 0 and (per is None or v > per["v"]):
                per = {"v": float(v), "ca": int(oa[np.argmin(np.abs(ta - t0))]), "cb": int(ib[np.argmin(np.abs(tb - t1))]), "a": px, "b": py}
    if per:
        out["person"] = per
        # ...and both moving there: something of the subject's own, not the camera's
        ra_, rb_ = float(_motion(a, "out")[per["ca"], 3]), float(_motion(b, "in")[per["cb"], 3])
        lo_ = min(ra_, rb_)
        if lo_ > 0:
            out["action"] = {**per, "v": float(per["v"] * min(1.0, lo_ / 0.12)), "resid": [ra_, rb_]}
    # ---- the same few colours
    col = None
    for i in np.linspace(0, len(oa) - 1, min(4, len(oa))).astype(int)[-2:]:
        for j in np.linspace(0, len(ib) - 1, min(4, len(ib))).astype(int)[:2]:
            v = 1.0 - shape.palette_gap(ra.feats[oa[i]]["palette"], rb.feats[ib[j]]["palette"])
            if col is None or v > col["v"]:
                col = {"v": float(v), "ca": int(oa[i]), "cb": int(ib[j])}
    if col:
        out["colour"] = col
    return out


@dataclass
class Null:
    """What each measurement reads between pairs of this shoot picked at random."""
    vals: dict = field(default_factory=dict)
    pairs: int = 0

    def bar(self, key: str) -> float:
        """The value a measurement has to beat: above `ABOVE` of the random pairs, and never under its plain floor."""
        v = self.vals.get(key)
        got = float(np.quantile(v, ABOVE)) if v is not None and len(v) >= 20 else 0.0
        return max(got, FLOOR.get(key, 0.5))

    def place(self, key: str, x: float) -> float:
        """The share of random pairs this value is above (1 = above all of them)."""
        v = self.vals.get(key)
        if v is None or len(v) < 20:
            return 1.0 if x >= FLOOR.get(key, 0.5) else 0.0
        return float((v < x).mean())


def null(reps: list[Rep], taken: set[tuple[str, str]], n: int = 120, seed: int = 0) -> Null:
    """Measure `n` pairs picked at random among shots already looked at
    closely, leaving out the shortlisted pairs and repeats of one view."""
    have = [r for r in reps if r.reel is not None and len(r.reel.rgb) > 2]
    rng = np.random.default_rng(seed)
    vals: dict[str, list] = {}
    done, tries = 0, 0
    while done < n and tries < n * 6 and len(have) >= 4:
        tries += 1
        i, j = rng.choice(len(have), 2, replace=False)
        a, b = have[i], have[j]
        if (a.id, b.id) in taken or same_view(a, b):
            continue
        m = measure(a, b)
        for k in ("shape", "stripes", "figure", "frame", "pan", "push", "person", "action", "colour", "through"):
            vals.setdefault(k, []).append(float(m[k]["v"]) if k in m else 0.0)
        done += 1
    return Null(vals={k: np.array(v, np.float32) for k, v in vals.items()}, pairs=done)


# --------------------------------------------------------------------------
# the ideas
# --------------------------------------------------------------------------

def _t(r: Rep, c: int) -> float:
    return float(r.reel.t[r.reel.cand[c]])


def _room(a: Rep, b: Rep, t_out: float, t_in: float, dur: float) -> bool:
    """A blend needs footage past the cut on both sides: after `t_out` in the first clip, before `t_in` in the second."""
    end_a = float((a.rec or {}).get("duration") or a.reel.t[-1] + 1 / a.reel.fps)
    return end_a - t_out >= dur / 2 and t_in >= dur / 2


def _gap_words(a: Rep, b: Rep) -> str:
    bits = []
    if a.when and b.when:
        s = abs((b.when - a.when).total_seconds())
        bits.append("filmed moments apart" if s < 120 else f"filmed {int(s // 60)} minutes apart" if s < 5400 else f"filmed {s / 3600:.1f} hours apart")
    d = gap_m(a, b)
    if a.place and b.place and a.place != b.place:
        bits.append(f"{a.place} to {b.place}")
    elif d is not None and d > 300:
        bits.append(f"{d / 1000:.1f} km apart" if d >= 1000 else f"{int(round(d, -1))} m apart")
    elif d is not None and d <= 150:
        bits.append("the same place")
    return ", ".join(bits)


def _arc(a: Rep, b: Rep) -> str:
    ea, eb = a.emotion.get("energy", 0.5), b.emotion.get("energy", 0.5)
    if eb - ea >= 0.25:
        return "the pace lifts"
    if ea - eb >= 0.25:
        return "it settles"
    return ""


def motive(a: Rep, b: Rep, kind: str) -> str:
    """What the join does for the story, said only from what is known of the two shots."""
    gap, arc = _gap_words(a, b), _arc(a, b)
    lead = {
        "shape": "Two unrelated pictures read as one thought because the eye never has to move",
        "stripes": "A pattern in one place turns out to be the pattern of another",
        "figure": "The eye is already on the one thing in the frame, and it becomes another thing",
        "frame": "One opening looks out onto another",
        "person": "The viewer stays with a person while the world changes behind them",
        "action": "A movement begun in one place is finished in another",
        "pan": "The camera's own sweep carries the viewer across",
        "push": "Both shots lean in: the second arrives as the first one's destination",
        "through": "The first shot points somewhere, and the cut goes there",
        "alive": "A memory held still starts to move",
        "colour": "The colour holds while everything else changes",
        "contrast": "The same composition with the opposite feeling: the cut is the point",
        "callback": "The video answers something it showed earlier",
    }.get(kind, "A plain cut")
    role = f"a {a.role} into a {b.role}" if a.role != b.role and "moment" not in (a.role, b.role) else ""
    tail = "; ".join(x for x in (gap, role, arc) if x)
    return f"{lead}{' (' + tail + ')' if tail else ''}."


def _conf(nl: Null, key: str, v: float) -> float:
    bar = nl.bar(key)
    if v < bar:
        return 0.0
    return float(min(1.0, 0.4 + 0.6 * (v - bar) / max(1e-6, 1.0 - bar)))


def _ev(what: str, v: float, nl: Null, key: str, says: str) -> dict:
    return {"what": what, "value": round(float(v), 3), "against": f"random pairs of this shoot reach {nl.bar(key):.2f}",
            "place": round(nl.place(key, v), 3), "says": says}


def ideas(a: Rep, b: Rep, nl: Null, m: dict | None = None) -> list[Connection]:
    """Every way the pair could be joined that the frames support, best
    first. A plain cut is not in this list: it is always available (`cut`)."""
    m = measure(a, b) if m is None else m
    out: list[Connection] = []
    kin = float(a.vec @ b.vec) if a.vec.size and a.vec.shape == b.vec.shape else 0.0

    # ---- a graphic match: the lines of one on the lines of the other
    s = m.get("shape")
    if s and s["v"] >= nl.bar("shape"):
        t_out, t_in = _t(a, s["ca"]), _t(b, s["cb"])
        scale, slide = s["scale"], float(np.hypot(s["dx"], s["dy"]))
        ev = [_ev("the two frames' edge pictures, one laid on the other", s["v"], nl, "shape",
                  f"after the first is {'pushed in' if scale > 1 else 'pulled back' if scale < 1 else 'left'} {abs(scale - 1) * 100:.0f}% and slid {slide * 100:.0f}% of the frame")]
        tr: dict = {"scale": round(scale, 3), "slide": [round(s["dx"], 3), round(s["dy"], 3)]}
        needs = ["a cut on an exact frame of each clip"]
        join, level, says, got = {"kind": "cut"}, "can", "", s["v"]
        if s["plain"] >= 0.85 * s["v"]:
            got, says = s["plain"], "the frames already line up as filmed: a cut on these two frames"
            tr = {"scale": 1.0, "slide": [0.0, 0.0], "says": "nothing: they line up as filmed"}
        elif s["pushed"] >= 0.85 * s["v"] and abs(scale - 1) <= PUNCH_MAX:
            got = s["pushed"]
            if scale > 1:
                tr.update(punch={"shot": "from", "amount": round(scale - 1, 3)}, says=f"the first shot pushes in {abs(scale - 1) * 100:.0f}% over its length so its last frame lands on the second's first")
            else:
                tr.update(punch={"shot": "to", "amount": round(-(1 / scale - 1), 3)}, says=f"the second shot starts {abs(1 / scale - 1) * 100:.0f}% pushed in and settles back")
            says = "a slow push into the middle of the frame (the export's push-in), then a cut"
            needs.append("a push into the middle of a shot over its length (set_shot punch)")
        else:
            got, level = max(s["plain"], s["pushed"]), "near"
            says = (f"to land exactly the first frame would have to slide {slide * 100:.0f}% of the frame; the export only pushes into the middle, "
                    "so a short dissolve covers the step")
            tr["says"] = "a slide of the picture the export cannot animate; a short dissolve instead"
            if _room(a, b, t_out, t_in, 0.3):
                join = {"kind": "dissolve", "dur": 0.3}
                needs.append("0.15 s of footage past the cut on both sides")
            else:
                says += "; there is no footage past the cut for one, so it is a cut"
        out.append(Connection(a.id, b.id, "shape", "The lines and masses of the last frame continue in the first frame of the next shot.",
                              motive(a, b, "shape"), t_out, t_in, ev, tr, join, {"level": level, "says": says},
                              _conf(nl, "shape", s["v"]), float(max(0.0, got)), needs=needs,
                              marks={"a": {}, "b": {}, "ca": s["ca"], "cb": s["cb"]}))

    st = m.get("stripes")
    if st and st["v"] >= nl.bar("stripes"):
        t_out, t_in = _t(a, st["ca"]), _t(b, st["cb"])
        ev = [_ev("evenly spaced parallel lines in both frames", st["v"], nl, "stripes",
                  f"at {st['angle'][0]:.0f}° and {st['angle'][1]:.0f}° ({st['apart_deg']:.0f}° apart), spaced {st['period'][0] * 100:.0f}% and {st['period'][1] * 100:.0f}% of the frame")]
        blend = _room(a, b, t_out, t_in, DISSOLVE_S)
        out.append(Connection(a.id, b.id, "stripes", "A run of parallel lines in one shot becomes the parallel lines of the next.",
                              motive(a, b, "stripes"), t_out, t_in, ev,
                              {"says": "none to the pictures; a dissolve lets one set of lines turn into the other" if blend else "none; a cut"},
                              {"kind": "dissolve", "dur": DISSOLVE_S} if blend else {"kind": "cut"},
                              {"level": "can", "says": "a dissolve over footage past the cut" if blend else "a cut (no footage past the cut for a dissolve)"},
                              _conf(nl, "stripes", st["v"]), float(st["v"]), needs=["a dissolve" if blend else "a cut on an exact frame"],
                              marks={"ca": st["ca"], "cb": st["cb"], "a": {"lines": st["angle"][0]}, "b": {"lines": st["angle"][1]}}))

    for key, idea, word in (("figure", "One small thing against an even ground is replaced, in the same spot, by another.", "figure"),
                            ("frame", "A rectangle inside the frame (a window, a mirror, a door, a screen) sits where the next shot has one.", "frame")):
        g = m.get(key)
        if not g or g["v"] < nl.bar(key):
            continue
        t_out, t_in = _t(a, g["ca"]), _t(b, g["cb"])
        if key == "figure":
            says = f"centres {g['dist'] * 100:.0f}% of the frame apart, one {g['size'] * 100:.0f}% the size of the other"
            marks = {"a": {"box": _fig_box(g["a"])}, "b": {"box": _fig_box(g["b"])}}
        else:
            says = f"the two rectangles overlap {g['overlap'] * 100:.0f}%"
            marks = {"a": {"box": [g["a"][k] for k in ("x0", "y0", "x1", "y1")]}, "b": {"box": [g["b"][k] for k in ("x0", "y0", "x1", "y1")]}}
        out.append(Connection(a.id, b.id, key, idea, motive(a, b, key), t_out, t_in,
                              [_ev(f"a {word} in the same place in both frames", g["v"], nl, key, says)],
                              {"says": "none: they sit in the same place as filmed"}, {"kind": "cut"},
                              {"level": "can", "says": "a cut on these two frames"}, _conf(nl, key, g["v"]), float(g["v"]),
                              needs=["a cut on an exact frame of each clip"], marks={**marks, "ca": g["ca"], "cb": g["cb"]}))

    # ---- people: the same part of the frame; and both moving there
    p, act = m.get("person"), m.get("action")
    if act and act["v"] >= nl.bar("action") and kin < 0.8:
        t_out, t_in = _t(a, act["ca"]), _t(b, act["cb"])
        ev = [_ev("someone the same size in the same part of the frame, moving in both", act["v"], nl, "action",
                  f"movement that is not the camera's: {act['resid'][0]:.2f} and {act['resid'][1]:.2f} of the frame a second. What the movement is isn't read (no limbs)")]
        out.append(Connection(a.id, b.id, "action", "Someone is mid-movement in the same part of the frame in both shots: cut inside the movement.",
                              motive(a, b, "action"), t_out, t_in, ev, {"says": "none: cut while both are moving"}, {"kind": "cut"},
                              {"level": "can", "says": "a cut on these two frames"}, _conf(nl, "action", act["v"]), float(act["v"]),
                              needs=["a cut on an exact frame of each clip"],
                              marks={"ca": act["ca"], "cb": act["cb"], "a": {"box": _per_box(act["a"])}, "b": {"box": _per_box(act["b"])}}))
    elif p and p["v"] >= nl.bar("person") and kin < 0.8:
        t_out, t_in = _t(a, p["ca"]), _t(b, p["cb"])
        ev = [_ev(f"a {p['a'][0]} box in the same place in both", p["v"], nl, "person",
                  f"centres at ({p['a'][1]:.2f}, {p['a'][2]:.2f}) and ({p['b'][1]:.2f}, {p['b'][2]:.2f}), heights {p['a'][3]:.2f} and {p['b'][3]:.2f} of the frame (boxes are read once a second)")]
        out.append(Connection(a.id, b.id, "person", "A person sits in the same part of the frame at the same size in both shots.",
                              motive(a, b, "person"), t_out, t_in, ev, {"says": "none"}, {"kind": "cut"},
                              {"level": "can", "says": "a cut on these two frames"}, _conf(nl, "person", p["v"]), float(p["v"]),
                              needs=["a cut on an exact frame of each clip"],
                              marks={"ca": p["ca"], "cb": p["cb"], "a": {"box": _per_box(p["a"])}, "b": {"box": _per_box(p["b"])}}))

    # ---- movement of the whole picture
    pn = m.get("pan")
    if pn and pn["v"] >= nl.bar("pan"):
        t_out, t_in = _t(a, pn["ca"]), _t(b, pn["cb"])
        va, vb = pn["a"], pn["b"]
        way = ("left" if va[0] < 0 else "right") if abs(va[0]) >= abs(va[1]) else ("up" if va[1] < 0 else "down")
        ev = [_ev("the picture travelling the same way on both sides of the cut", pn["v"], nl, "pan",
                  f"{way} at {va[5]:.2f} then {vb[5]:.2f} of the frame a second, directions {np.degrees(np.arccos(np.clip(pn['cos'], -1, 1))):.0f}° apart")]
        join, says, needs = {"kind": "cut"}, "a cut inside the movement", ["a cut on an exact frame of each clip"]
        if way == "left" and min(va[5], vb[5]) >= 0.5 and _room(a, b, t_out, t_in, 0.3):
            join, says = {"kind": "swipe", "dur": 0.3}, "the export's swipe slides the same way (left) with a smear"
            needs = ["a sideways swipe with footage past the cut on both sides"]
        out.append(Connection(a.id, b.id, "pan", f"Both shots are travelling {way} at the cut: the second finishes the first's sweep.",
                              motive(a, b, "pan"), t_out, t_in, ev, {"says": "none: the movement is in the footage"}, join,
                              {"level": "can", "says": says}, _conf(nl, "pan", pn["v"]), float(pn["v"]), needs=needs,
                              marks={"ca": pn["ca"], "cb": pn["cb"], "a": {"arrow": [va[0], va[1]]}, "b": {"arrow": [vb[0], vb[1]]}}))
    ps = m.get("push")
    if ps and ps["v"] >= nl.bar("push"):
        t_out, t_in = _t(a, ps["ca"]), _t(b, ps["cb"])
        za, zb = ps["a"][2], ps["b"][2]
        word = "pushing in" if za > 0 else "pulling back"
        ev = [_ev(f"both pictures {word} at the cut", ps["v"], nl, "push", f"growing {za * 100:.0f}% then {zb * 100:.0f}% a second")]
        blend = za > 0 and _room(a, b, t_out, t_in, 0.4)
        out.append(Connection(a.id, b.id, "push", f"Both shots are {word} at the cut, so the second reads as where the first was heading.",
                              motive(a, b, "push"), t_out, t_in, ev, {"says": "none: the movement is in the footage"},
                              {"kind": "zoom", "dur": 0.4} if blend else {"kind": "cut"},
                              {"level": "can", "says": "the export's zoom-through, into the middle of the frame" if blend else "a cut inside the movement"},
                              _conf(nl, "push", ps["v"]), float(ps["v"]),
                              needs=["a zoom-through with footage past the cut on both sides" if blend else "a cut on an exact frame of each clip"],
                              marks={"ca": ps["ca"], "cb": ps["cb"], "a": {}, "b": {}}))

    # ---- down the lines into another place
    th = m.get("through")
    if th and th["v"] >= nl.bar("through") and a.stop != b.stop and kin < 0.7:
        ca = th["ca"]
        vp = th["a"]
        t_out = _t(a, ca)
        ins = _ins(b)
        cb = int(ins[0])
        t_in = _t(b, cb)
        ahead = float(_motion(a, "out")[ca, 2])
        arrive = float(_motion(b, "in")[cb, 2])
        off = float(np.hypot(vp["x"] - 0.5, vp["y"] - 0.5))
        strength = th["v"] * (0.7 + 0.15 * (ahead >= flow.PUSHING) + 0.15 * (arrive >= 0))
        ev = [_ev("lines in the first frame running to one point", th["v"], nl, "through",
                  f"they meet at ({vp['x']:.2f}, {vp['y']:.2f}) of the frame; the camera is {'already travelling in' if ahead >= flow.PUSHING else 'not moving in'} ({ahead * 100:.0f}% a second). How far away that point is isn't read (no depth)")]
        blend = _room(a, b, t_out, t_in, 0.5)
        level = "can" if off <= 0.12 else "near"
        says = ("a push into the first shot and the export's zoom-through, which goes into the middle of the frame" if off <= 0.12 else
                f"the lines meet {off * 100:.0f}% of the frame away from the middle, and the export only pushes into the middle: it will read as a push in, not as travelling down those lines")
        if not blend:
            says += "; no footage past the cut for the zoom-through, so a push and a cut"
        out.append(Connection(a.id, b.id, "through", "The first shot's lines lead to a point; the cut travels down them and arrives somewhere else.",
                              motive(a, b, "through"), t_out, t_in, ev,
                              {"punch": {"shot": "from", "amount": 0.15}, "towards": [round(vp["x"], 2), round(vp["y"], 2)],
                               "says": "the first shot pushes in 15% towards where its lines meet, then the next place opens out of it"},
                              {"kind": "zoom", "dur": 0.5} if blend else {"kind": "cut"}, {"level": level, "says": says},
                              _conf(nl, "through", th["v"]), float(min(1.0, strength)),
                              needs=["a push into a shot (set_shot punch)", "a zoom-through aimed at a point off-centre (not available: it goes to the middle)" if off > 0.12 else "a zoom-through"],
                              fallback="a plain cut as the first shot's movement ends",
                              marks={"ca": ca, "cb": cb, "a": {"point": [vp["x"], vp["y"]]}, "b": {}}))

    # ---- a photograph, then the scene itself
    if a.photo and not b.photo and s and kin >= 0.6 and s["v"] >= FLOOR["alive"]:
        t_in = _t(b, s["cb"])
        t_out = min(a.end, a.start + 2.0)
        ev = [_ev("the photograph laid on a frame of the moving scene", s["v"], nl, "shape", "the same lines in the same places"),
              {"what": "how alike Vision reads the two pictures", "value": round(kin, 3), "against": "0.85 = the same view", "place": None, "says": "the photograph is of this scene"}]
        blend = _room(a, b, t_out, t_in, DISSOLVE_S)
        out.append(Connection(a.id, b.id, "alive", "The still photograph gives way to the same scene, moving.", motive(a, b, "alive"), t_out, t_in, ev,
                              {"says": "hold the photograph two seconds, then let the moving scene through from the frame that matches it"},
                              {"kind": "dissolve", "dur": DISSOLVE_S} if blend else {"kind": "cut"},
                              {"level": "can", "says": "a dissolve from the still into the clip at its matching frame" if blend else "a cut at the matching frame"},
                              _conf(nl, "shape", s["v"]), float(s["v"]), needs=["a dissolve" if blend else "a cut on an exact frame"],
                              marks={"ca": int(np.argmin(np.abs(a.reel.t[a.reel.cand] - t_out))), "cb": s["cb"], "a": {}, "b": {}}))

    # ---- colour, and its opposite
    c = m.get("colour")
    if c and c["v"] >= nl.bar("colour") and kin < 0.6:
        t_out, t_in = _t(a, c["ca"]), _t(b, c["cb"])
        blend = _room(a, b, t_out, t_in, DISSOLVE_S)
        out.append(Connection(a.id, b.id, "colour", "The same few colours fill both frames, though they show different things.",
                              motive(a, b, "colour"), t_out, t_in,
                              [_ev("the two frames' colours and how much of each", c["v"], nl, "colour", "1 = the same colours in the same amounts")],
                              {"says": "none"}, {"kind": "dissolve", "dur": DISSOLVE_S} if blend else {"kind": "cut"},
                              {"level": "can", "says": "a dissolve" if blend else "a cut"}, _conf(nl, "colour", c["v"]), float(c["v"]),
                              needs=["a dissolve" if blend else "a cut"], marks={"ca": c["ca"], "cb": c["cb"], "a": {}, "b": {}}))
    if s and s["v"] >= nl.bar("shape"):
        de = abs(a.emotion.get("energy", 0.5) - b.emotion.get("energy", 0.5))
        db = abs(a.colours.get("bright", 0.5) - b.colours.get("bright", 0.5))
        opp = max(de / 0.6, db / 0.4)
        if opp >= 1.0:
            t_out, t_in = _t(a, s["ca"]), _t(b, s["cb"])
            ev = [_ev("the same composition", s["v"], nl, "shape", "the frames lie on each other"),
                  {"what": "how far apart the two shots are in feeling", "value": round(min(1.0, opp / 2), 3), "against": "a difference of 0.6 in energy or 0.4 in brightness",
                   "place": None, "says": f"energy {a.emotion.get('energy', 0.5):.2f} against {b.emotion.get('energy', 0.5):.2f}, brightness {a.colours.get('bright', 0.5):.2f} against {b.colours.get('bright', 0.5):.2f}"}]
            out.append(Connection(a.id, b.id, "contrast", "The composition holds and the feeling flips: quiet to loud, or light to dark.",
                                  motive(a, b, "contrast"), t_out, t_in, ev, {"says": "none: a hard cut is the effect"}, {"kind": "cut"},
                                  {"level": "can", "says": "a hard cut"}, _conf(nl, "shape", s["v"]), float(min(1.0, s["v"] * min(1.0, opp / 1.5))),
                                  needs=["a cut on an exact frame of each clip"], marks={"ca": s["ca"], "cb": s["cb"], "a": {}, "b": {}}))

    out = [c_ for c_ in out if c_.confidence > 0 and c_.t_out - a.start >= MIN_KEEP - 0.05 and b.end - c_.t_in >= MIN_KEEP - 0.05]
    return sorted(out, key=lambda c_: -c_.value)


def _fig_box(g: dict) -> list:
    return [g["x"] - g["w"] / 2, g["y"] - g["h"] / 2, g["x"] + g["w"] / 2, g["y"] + g["h"] / 2]


def _per_box(p: list) -> list:
    half = p[3] * (0.4 if p[0] == "face" else 0.2)
    return [p[1] - half, p[2] - p[3] / 2, p[1] + half, p[2] + p[3] / 2]


# --------------------------------------------------------------------------
# the plain cut, and answers across the video
# --------------------------------------------------------------------------

def rough(a: Rep, b: Rep, t_out: float | None = None, t_in: float | None = None) -> float:
    """How rough a plain cut from a to b feels, 0 (clean) upwards: the cut
    checker's own cost (cutgrammar.joins) where both clips have an index,
    else the jump in brightness and colour between the two frames."""
    t_out = a.end if t_out is None else t_out
    t_in = b.start if t_in is None else t_in
    if a.rec and b.rec and a.rec.get("signals") and b.rec.get("signals"):
        from cutgrammar import joins

        def side(r: Rep, t0: float, t1: float) -> "joins.Side":
            sig = r.rec["signals"]
            idx = int(r.id.split(":")[1]) if ":" in r.id else 0
            sh = next((s for s in r.rec.get("shots", []) if s["index"] == idx), {})
            return joins.Side(clip_id=r.clip_id, t_in=t0, t_out=t1, luma=sig.get("luma") or [], motion=sig.get("motion") or [],
                              hist=sh.get("hist"), embedding=sh.get("embedding") or None, face_area=float(sh.get("face_area") or 0.0), when=r.when)
        try:
            return float(joins.cost(joins.measure(side(a, a.start, t_out), side(b, t_in, b.end))))
        except Exception:  # noqa: BLE001 -- an index the checker can't read: the frames below
            pass
    fa = a.feats[-1]["palette"] if a.feats else None
    fb = b.feats[0]["palette"] if b.feats else None
    if not fa or not fb:
        return 0.5
    return float(min(1.0, abs(fa["bright"] - fb["bright"]) / 0.35) + 0.5 * min(1.0, shape.palette_gap(fa, fb)))


def cut(a: Rep, b: Rep, t_out: float | None = None, t_in: float | None = None) -> Connection:
    r = rough(a, b, t_out, t_in)
    return Connection(a.id, b.id, "cut", "A plain cut.", "Nothing joins the two but the order they are told in.",
                      a.end if t_out is None else t_out, b.start if t_in is None else t_in,
                      [{"what": "how rough the cut is (brightness, colour, the same view again, energy, shot size)", "value": round(r, 3),
                        "against": "0 = clean; the cut checker's own cost", "place": None, "says": "from the index, no frames decoded"}],
                      {"says": "none"}, {"kind": "cut"}, {"level": "can", "says": "a cut"}, 1.0, 0.0, fallback="none needed", needs=["a cut"])


CALLBACK_GAP_S = 3600.0   # an answer comes at least this much later in the day... [prior]
CALLBACK_KIN = (0.55, 0.85)   # ...of something related, not the same view again


def callbacks(reps: list[Rep]) -> list[Connection]:
    """Pairs that answer each other across the video: the same kind of thing
    seen again much later (or somewhere else), without being the same view.
    Not neighbours: the planner places the second well after the first."""
    out = []
    for a in reps:
        if not a.vec.size:
            continue
        for b in reps:
            if a is b or a.vec.shape != b.vec.shape or same_view(a, b):
                continue
            if not (a.when and b.when) or (b.when - a.when).total_seconds() < CALLBACK_GAP_S:
                continue
            kin = float(a.vec @ b.vec)
            if not CALLBACK_KIN[0] <= kin < CALLBACK_KIN[1]:
                continue
            shared = sorted((set(a.objects) & set(b.objects)), key=lambda k: -min(a.labels.get(k, 0), b.labels.get(k, 0)))[:3]
            if not shared:
                continue
            v = (kin - CALLBACK_KIN[0]) / (CALLBACK_KIN[1] - CALLBACK_KIN[0])
            ev = [{"what": "how alike Vision reads the two pictures", "value": round(kin, 3), "against": "0.85 and over is the same view again, which is a repeat",
                   "place": None, "says": "related, not identical"},
                  {"what": "what both show", "value": len(shared), "against": "labels read on both", "place": None, "says": ", ".join(shared)}]
            out.append(Connection(a.id, b.id, "callback", f"Later in the video, {', '.join(shared)} again: an answer to the earlier shot.",
                                  motive(a, b, "callback"), a.end, b.start, ev, {"says": "none: the two are placed apart, the later one near the end"},
                                  {"kind": "cut"}, {"level": "can", "says": "placement only"}, 0.5 + 0.5 * v, float(0.4 + 0.6 * v),
                                  fallback="leave the later shot out", needs=["nothing: an order, not an effect"], apart=True))
    out.sort(key=lambda c: -c.value)
    return out
