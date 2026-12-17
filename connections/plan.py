"""A whole sequence from the graph.

The best single connection is not the best video. Ten match cuts in a row
read as a trick; a match cut that needs shot 7 to end before the moment that
made shot 7 worth showing costs more than it gives. So the sequence is
searched as a whole (a beam over orders), each step weighing:

    worth        is the shot itself worth showing (worth.py)
    continuity   how the join into it lands: a found connection's value, or
                 for a plain cut, minus how rough the cut is
    surprise     a connection between two *unrelated* pictures counts for
                 more than one between two views of the same thing
    emotion      does the shot's energy fit where the video is in its arc
                 (the music's own energy where a song is given)
    variety      a new place, a different kind of shot from the last one
    music        cuts that can move land on the beat; the strongest
                 connection is wanted near the song's drop
    the story    what the chosen way of telling asks (below)

Six ways of telling (`MODES`):

    chronological    the order it was filmed, choosing what to keep
    thematic         like with like: every theme told once, whole
    parallel         two threads of the shoot, cut back and forth
    callbacks        mostly in order, with later shots answering earlier ones
    contrasts        each shot against the feeling of the one before
    transformation   one quality changing steadily from first shot to last
                     (dark to light, still to moving...), whichever this
                     shoot has the widest range of

**A plain cut is always one of the choices** at every join and is taken
whenever no found connection beats it by `MARGIN`. A connection used again
soon after itself is worth less each time (`REPEAT`), and connections that
are drawn (dissolves, pushes) are held to a share of the joins (`DRAWN_SHARE`),
so the effects stay rare enough to mean something.

A connection's two seconds are never moved: the shot before it ends exactly
there and the shot after starts exactly there. Only a free end (one that
meets a plain cut) may move, onto the beat.

Every weight is a prior.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .graph import Graph
from .propose import Connection
from .search import same_view
from .shot import MIN_KEEP, Rep

MODES = ("chronological", "thematic", "parallel", "callbacks", "contrasts", "transformation")
W = {"worth": 1.0, "continuity": 1.6, "surprise": 0.8, "emotion": 0.6, "variety": 0.5, "music": 0.4, "story": 1.0}
MARGIN = 0.08            # a connection has to beat the plain cut by this to be used [prior]
ROUGH_W = 0.25           # what a rough plain cut costs, per unit of the cut checker's cost
REPEAT = (0.35, 0.6, 0.8)    # worth of a connection of the kind used 1, 2, 3 joins ago...
REPEAT_COST = (0.3, 0.15, 0.05)   # ...and what the repetition itself costs: the second match cut in a row is a tic
DRAWN_SHARE = 0.34       # at most this share of joins may be drawn transitions (not cuts)
DRAWN_COST = 0.4         # what one more than that costs, and (most of it) two drawn transitions in a row
HOLD_FREE = 3.0          # a shot with a free end runs about this long, seconds [prior]
MAX_HOLD = 9.0
BEAM = 32
FANOUT = 14
AXES = {"bright": "dark to light", "energy": "still to lively", "warm": "cool to warm", "close": "far away to close up"}


@dataclass
class Step:
    rep: Rep
    t_in: float
    t_out: float
    join: Connection | None = None        # how this shot is left (None on the last)
    note: str = ""

    @property
    def dur(self) -> float:
        return self.t_out - self.t_in


@dataclass
class Plan:
    mode: str
    steps: list[Step]
    score: float = 0.0
    parts: dict = field(default_factory=dict)       # the score by what earned it
    notes: list = field(default_factory=list)

    @property
    def seconds(self) -> float:
        return sum(s.dur for s in self.steps)

    def joins(self) -> list[Connection]:
        return [s.join for s in self.steps if s.join is not None]

    def kinds(self) -> dict:
        out: dict[str, int] = {}
        for c in self.joins():
            out[c.kind] = out.get(c.kind, 0) + 1
        return out

    def public(self) -> dict:
        return {"mode": self.mode, "seconds": round(self.seconds, 2), "score": round(self.score, 3),
                "parts": {k: round(v, 3) for k, v in self.parts.items()}, "joins": self.kinds(), "notes": self.notes,
                "shots": [{"shot": s.rep.id, "clip": s.rep.name, "in": round(s.t_in, 3), "out": round(s.t_out, 3), "role": s.rep.role,
                           "join": s.join.public() if s.join else None, "note": s.note} for s in self.steps]}


# --------------------------------------------------------------------------
# what a way of telling needs to know about the shoot
# --------------------------------------------------------------------------

def _axis_value(r: Rep, axis: str) -> float:
    if axis == "bright":
        return float(r.colours.get("bright", 0.5))
    if axis == "warm":
        return float(r.colours.get("warm", 0.0))
    if axis == "close":
        return float(r.subjects.get("largest_face", 0.0))
    return float(r.emotion.get("energy", 0.5))


def axis_of(reps: list[Rep]) -> tuple[str, np.ndarray]:
    """The quality this shoot has the widest range of, and every shot's place on it (0..1)."""
    best, vals = "energy", np.zeros(len(reps))
    width = -1.0
    for ax in AXES:
        v = np.array([_axis_value(r, ax) for r in reps], np.float32)
        lo, hi = np.quantile(v, 0.1), np.quantile(v, 0.9)
        scale = {"bright": 0.6, "warm": 0.3, "close": 0.4, "energy": 0.8}[ax]
        if (hi - lo) / scale > width:
            width, best = float((hi - lo) / scale), ax
            vals = (v - lo) / max(1e-6, hi - lo)          # not held to 0..1: the two brightest shots still have an order
    return best, vals


def themes(reps: list[Rep], k: int | None = None) -> np.ndarray:
    """Each shot's theme: clusters of what the pictures show (Vision's
    feature print), started from the shots furthest apart so the same shoot
    always gives the same themes."""
    n = len(reps)
    if n == 0:
        return np.zeros(0, int)
    if not all(r.vec.size for r in reps) or len({r.vec.shape for r in reps}) != 1:
        return np.array([hash(r.role) % 4 for r in reps])
    V = np.stack([r.vec for r in reps]).astype(np.float32)
    k = k or max(2, min(5, n // 6))
    cen = [int(np.argmax([r.worth for r in reps]))]
    while len(cen) < k:
        d = (V @ V[cen].T).max(axis=1)
        cen.append(int(np.argmin(d)))
    C = V[cen].copy()
    lab = np.zeros(n, int)
    for _ in range(12):
        lab = (V @ C.T).argmax(axis=1)
        for j in range(k):
            if (lab == j).any():
                c = V[lab == j].mean(axis=0)
                C[j] = c / (np.linalg.norm(c) + 1e-9)
    return lab


def threads(reps: list[Rep]) -> np.ndarray:
    """Two threads for cutting back and forth: the two places with the most
    shots when the shoot has two, else the first half of the filming against
    the second. -1 = in neither."""
    stops: dict[int, int] = {}
    for r in reps:
        stops[r.stop] = stops.get(r.stop, 0) + 1
    names: dict[str, int] = {}
    for r in reps:
        if r.place:
            names[r.place] = names.get(r.place, 0) + 1
    top = sorted(names, key=lambda p: -names[p])[:2]
    if len(top) == 2 and names[top[1]] >= max(4, len(reps) // 8):
        return np.array([top.index(r.place) if r.place in top else -1 for r in reps])
    order = np.argsort([r.order for r in reps])
    out = np.zeros(len(reps), int)
    out[order[len(reps) // 2:]] = 1
    return out


def arc_at(pos: float, music: dict | None) -> float:
    """The energy wanted at `pos` (0..1 through the video): the song's own
    energy where one is given, else a build to a peak two thirds in and a
    settle."""
    e = (music or {}).get("energy")
    if e is not None and len(e) > 3:
        e = np.asarray(e, np.float32)
        return float(e[min(len(e) - 1, int(pos * (len(e) - 1)))])
    if pos < 0.68:
        return 0.35 + 0.55 * (pos / 0.68)
    return 0.9 - 0.65 * ((pos - 0.68) / 0.32)


# --------------------------------------------------------------------------
# the search
# --------------------------------------------------------------------------

@dataclass
class _State:
    seq: list
    joins: list
    t_in: float                      # the last shot's in point
    free_in: bool                    # ...may still move (it was entered on a plain cut)
    spans: list                      # (in, out) of every shot but the last
    t: float                         # seconds of video before the last shot
    score: float
    parts: dict
    left: list                       # themes left behind (thematic); run length on a thread (parallel) in [0]


def _join(g: Graph, st: _State, a: Rep, b: Rep, use: bool, kin: float, joins_planned: int) -> tuple[Connection, float, float]:
    """The join from a to b in this sequence: (chosen, its worth here, surprise).
    A found connection is taken only if it fits the shot's time on screen and beats the plain cut."""
    plain = g.cut(a.id, b.id)
    best, best_v, best_s = plain, -ROUGH_W * float(plain.evidence[0]["value"]), 0.0
    if not use:
        return best, best_v, best_s
    recent = [c.kind for c in st.joins[-3:]][::-1]
    drawn = sum(1 for c in st.joins if c.join.get("kind", "cut") != "cut")
    for c in g.between(a.id, b.id):
        held = c.t_out - (max(a.start, c.t_out - HOLD_FREE) if st.free_in else st.t_in)
        if held < MIN_KEEP - 1e-3 or held > MAX_HOLD:
            continue
        v = c.value
        for k, kind in enumerate(recent):
            if kind == c.kind:
                v = v * REPEAT[k] - REPEAT_COST[k]
                break
        if c.join.get("kind", "cut") != "cut":
            if drawn + 1 > max(1, int(np.ceil(DRAWN_SHARE * joins_planned))):
                v -= DRAWN_COST
            if st.joins and st.joins[-1].join.get("kind", "cut") != "cut":
                v -= 0.75 * DRAWN_COST
        if v > best_v + MARGIN and (best is plain or v > best_v):
            best, best_v, best_s = c, v, v * (1.0 - max(0.0, min(1.0, kin)))
    return best, best_v, best_s


def sequence(g: Graph, mode: str = "chronological", count: int = 12, seconds: float | None = None, music: dict | None = None,
             connect: bool = True, beam: int = BEAM) -> Plan:
    """The best sequence of about `count` shots (or `seconds` of video) told
    the `mode` way. `connect` False = the same search with plain cuts only:
    what the video would be without the connections, to compare against."""
    if mode not in MODES:
        raise ValueError(f"a way of telling is one of {', '.join(MODES)}, not {mode!r}")
    reps = g.reps
    n = len(reps)
    if n == 0:
        return Plan(mode, [])
    count = min(count, n)
    idx = {r.id: i for i, r in enumerate(reps)}
    order = np.array([r.order for r in reps])
    rank = np.argsort(np.argsort(order))                       # 0 = filmed first
    theme = themes(reps) if mode == "thematic" else np.zeros(n, int)
    thread = threads(reps) if mode == "parallel" else np.zeros(n, int)
    axis, axv = axis_of(reps) if mode == "transformation" else ("", np.zeros(n))
    energy = np.array([float(r.emotion.get("energy", 0.5)) for r in reps])
    answers: dict[int, list] = {}
    for c in g.callbacks:
        answers.setdefault(idx[c.b], []).append((idx[c.a], c))
    succ: dict[int, list[int]] = {}
    for (a, b) in g.edges:
        succ.setdefault(idx[a], []).append(idx[b])
    by_worth = list(np.argsort([-r.worth for r in reps]))
    by_time = list(np.argsort(order))
    want_s = seconds
    # a sliver of a shot (the index splits a clip wherever its picture jumps) can't be held a second: it is never picked
    too_short = np.array([r.end - r.start < MIN_KEEP - 1e-3 for r in reps])

    def kin(i: int, j: int) -> float:
        a, b = reps[i], reps[j]
        return float(a.vec @ b.vec) if a.vec.size and a.vec.shape == b.vec.shape else 0.0

    def allowed(st: _State, j: int, reach: bool = True) -> bool:
        if j in st.seq or too_short[j]:
            return False
        last = st.seq[-1]
        need = (count - len(st.seq) - 1) if want_s is None and reach else 0          # shots still wanted after this one
        if mode == "chronological" and (rank[j] < rank[last] or n - 1 - rank[j] < need):
            return False                                    # never back in time, and never so far ahead that the video runs out of day
        if mode == "parallel":
            if thread[j] < 0:
                return False
            same = [k for k in st.seq if thread[k] == thread[j]]
            if same and rank[j] < rank[same[-1]]:
                return False                                    # each thread in its own order
        if mode == "transformation" and (axv[j] < axv[last] - 0.04 or int((axv >= axv[j] - 0.04).sum()) - 1 < need):
            return False
        return not any(same_view(reps[j], reps[k]) for k in st.seq)

    def nexts(st: _State) -> list[int]:
        last = st.seq[-1]
        pool: list[int] = list(succ.get(last, []))
        if mode in ("chronological", "callbacks"):
            pool += [j for j in by_time if rank[j] > rank[last]][:6]
        elif mode == "thematic":
            pool += [j for j in by_worth if theme[j] == theme[last]][:5] + [j for j in by_worth if theme[j] != theme[last]][:4]
        elif mode == "parallel":
            pool += [j for j in by_time if thread[j] != thread[last] and thread[j] >= 0][:20:3] + [j for j in by_time if thread[j] == thread[last] and rank[j] > rank[last]][:3]
        elif mode == "transformation":
            pool += [j for j in np.argsort(axv) if axv[j] >= axv[last] - 0.04][:10]
        elif mode == "contrasts":
            pool += list(np.argsort(-np.abs(energy - energy[last])))[:8]
        pool += by_worth[:5]
        for reach in (True, False):          # a shoot too thin to reach the length asked still goes as far as it can
            seen, out = set(), []
            for j in pool:
                j = int(j)
                if j not in seen and allowed(st, j, reach):
                    seen.add(j)
                    out.append(j)
            if out:
                break
        return out[:FANOUT + len(succ.get(last, []))]

    def story(st: _State, i: int, j: int, c: Connection, pos: float) -> float:
        if mode == "chronological":
            # staying near in time is the point; a long jump is fine but earns nothing
            return 0.2 if rank[j] - rank[i] <= max(3, n // count) else 0.0
        if mode == "thematic":
            if theme[j] == theme[i]:
                return 0.25
            return -1.0 if theme[j] in st.left else -0.05
        if mode == "parallel":
            run = st.left[0] if st.left else 1
            if thread[j] != thread[i]:
                return 0.35 + (0.25 * c.value if c.kind != "cut" else 0.0)     # a rhyme across the threads is what cross-cutting is for
            return 0.0 if run < 2 else -0.5
        if mode == "callbacks":
            s = 0.0 if rank[j] >= rank[i] else -0.6
            for k, cb in answers.get(j, []):
                if k in st.seq and len(st.seq) - st.seq.index(k) >= 4:
                    s += 1.2 * cb.value * (0.5 + 0.5 * pos)
            return s
        if mode == "contrasts":
            return 0.5 * abs(energy[j] - energy[i]) + (0.3 if c.kind == "contrast" else 0.0)
        return 0.6 * max(0.0, float(axv[j] - axv[i]))            # transformation: every step forward along the axis

    def start_states() -> list[_State]:
        if mode in ("chronological", "callbacks"):
            first = by_time[:max(3, n // 6)]
        elif mode == "transformation":
            first = list(np.argsort(axv))[:max(3, n // 6)]
        elif mode == "parallel":
            first = [j for j in by_time if thread[j] >= 0][:4]
        else:
            first = by_worth[:8]
        est = [j for j in range(n) if reps[j].role == "establishing"][:4] if mode not in ("chronological", "callbacks", "transformation", "parallel") else []
        out = []
        picks = [int(j) for j in dict.fromkeys(list(first) + est) if not too_short[int(j)]]
        for j in picks or [int(j) for j in by_time if not too_short[int(j)]][:3]:
            r = reps[j]
            open_ = 0.3 if r.role == "establishing" else -0.2 if r.role in ("portrait", "talk") else 0.0
            parts = {"worth": W["worth"] * (r.worth - 0.4), "story": open_, "emotion": -W["emotion"] * abs(energy[j] - arc_at(0.0, music))}
            out.append(_State([j], [], r.start, True, [], 0.0, sum(parts.values()), parts, [1] if mode == "parallel" else []))
        return out

    def done(st: _State) -> bool:
        if want_s is not None:
            return st.t + HOLD_FREE >= want_s or len(st.seq) >= n
        return len(st.seq) >= count

    states, finished = start_states(), []
    for _ in range(n):
        grown = []
        for st in states:
            if done(st):
                finished.append(st)
                continue
            i = st.seq[-1]
            a = reps[i]
            cands = nexts(st)
            if not cands:
                finished.append(st)
                continue
            total = (want_s / HOLD_FREE) if want_s else count
            pos = min(1.0, len(st.seq) / max(1.0, total - 1))
            for j in cands:
                b = reps[j]
                k = kin(i, j)
                c, v, sur = _join(g, st, a, b, connect, k, int(total) - 1)
                if c.kind == "cut":
                    t_in_a = st.t_in
                    t_out_a = min(a.end, t_in_a + HOLD_FREE)
                    if t_out_a - t_in_a < MIN_KEEP - 1e-3:
                        t_in_a = max(a.start, t_out_a - HOLD_FREE)
                    t_in_b, free_b = b.start, True
                else:
                    t_out_a = c.t_out
                    t_in_a = max(a.start, t_out_a - HOLD_FREE) if st.free_in else st.t_in
                    t_in_b, free_b = c.t_in, False
                parts = dict(st.parts)

                def add(key: str, x: float) -> None:
                    parts[key] = parts.get(key, 0.0) + x
                add("worth", W["worth"] * (b.worth - 0.4))
                add("continuity", W["continuity"] * v)
                add("surprise", W["surprise"] * sur)
                add("emotion", -W["emotion"] * abs(energy[j] - arc_at(pos, music)) if mode not in ("contrasts", "transformation") else 0.0)
                var = (0.3 if b.stop not in {reps[x].stop for x in st.seq} else 0.0) + (0.15 if b.role != a.role else 0.0)
                if len(st.seq) >= 2 and reps[st.seq[-2]].role == a.role == b.role:
                    var -= 0.3
                add("variety", W["variety"] * var)
                add("story", W["story"] * story(st, i, j, c, pos))
                t_cut = st.t + (t_out_a - t_in_a)
                if music and c.kind != "cut" and music.get("drop_s") is not None:
                    add("music", W["music"] * c.value * float(np.exp(-abs(t_cut - float(music["drop_s"])) / 1.5)))
                left = st.left
                if mode == "thematic" and theme[j] != theme[i]:
                    left = st.left + [int(theme[i])]
                elif mode == "parallel":
                    left = [1 if thread[j] != thread[i] else (st.left[0] if st.left else 1) + 1]
                grown.append(_State(st.seq + [j], st.joins + [c], t_in_b, free_b, st.spans + [(t_in_a, t_out_a)], t_cut,
                                    sum(parts.values()), parts, left))
        if not grown:
            break
        grown.sort(key=lambda s: -s.score)
        # keep the beam from filling with one sequence's near-copies: one state per (last shot, shots so far)
        seen, states = set(), []
        for s in grown:
            key = (s.seq[-1], frozenset(s.seq))
            if key in seen:
                continue
            seen.add(key)
            states.append(s)
            if len(states) >= beam:
                break
    finished += [s for s in states if s not in finished]
    if not finished:
        return Plan(mode, [])

    def closed(st: _State) -> float:
        """The end of the video: a quiet last shot lands (not for contrasts), and a length reached."""
        last = reps[st.seq[-1]]
        end = 0.3 * (1.0 - energy[st.seq[-1]]) + (0.2 if last.role == "closing" else 0.0) if mode != "contrasts" else 0.0
        short = -0.6 * max(0, count - len(st.seq)) if want_s is None else -0.2 * max(0.0, (want_s - st.t - HOLD_FREE) / HOLD_FREE)
        if mode == "transformation":
            end += 0.8 * float(axv[st.seq[-1]] - axv[st.seq[0]])
        return st.score + end + short
    # a sequence that reached the length asked for, if any did: a shorter one only scores higher because it stopped
    full = [s for s in finished if done(s)] or finished
    best = max(full, key=closed)
    return _finish(g, best, mode, closed(best), music, axis)


def _finish(g: Graph, st: _State, mode: str, score: float, music: dict | None, axis: str) -> Plan:
    reps = g.reps
    last = reps[st.seq[-1]]
    spans = st.spans + [(st.t_in, min(last.end, st.t_in + HOLD_FREE + 1.0))]        # the ending is held a second longer
    steps = []
    for k, j in enumerate(st.seq):
        join = st.joins[k] if k < len(st.joins) else None
        steps.append(Step(reps[j], float(spans[k][0]), float(spans[k][1]), join))
    notes = []
    on_beat = _to_beat(steps, music)
    if on_beat is not None:
        notes.append(f"{on_beat[0]} of {on_beat[1]} cuts that could move were put on the beat; the {len(steps) - 1 - on_beat[1]} that belong to a connection stayed on their frames.")
    used = [c for c in st.joins if c.kind != "cut"]
    drawn = sum(1 for c in used if c.join.get("kind", "cut") != "cut")
    notes.insert(0, f"{len(used)} of {len(st.joins)} joins are connections: {len(used) - drawn} cut on the two matching frames, {drawn} drawn "
                    f"(a dissolve, a zoom through or a swipe). The other {len(st.joins) - len(used)} are plain cuts because nothing found there beat one.")
    if mode == "transformation":
        notes.append(f"The quality that changes is {AXES[axis]}: this shoot has a wider range of it than of the others.")
    for s in steps:
        if s.join is not None:
            s.note = (f"{s.join.kind}: {s.join.idea}" if s.join.kind != "cut" else "plain cut")
    return Plan(mode, steps, float(score), dict(st.parts), notes)


def _to_beat(steps: list[Step], music: dict | None) -> tuple[int, int] | None:
    """Move every out point that meets a plain cut onto the nearest beat it can reach."""
    beat = (music or {}).get("beat_s")
    if not beat:
        return None
    t, moved, free = 0.0, 0, 0
    for s in steps[:-1]:
        if s.join is not None and s.join.kind == "cut":
            free += 1
            end = t + s.dur
            want = round(end / beat) * beat
            new_out = s.t_out + (want - end)
            if s.rep.start + MIN_KEEP <= new_out <= s.rep.end and new_out - s.t_in >= MIN_KEEP:
                s.t_out = float(new_out)
                moved += 1
        t += s.dur
    return moved, free


def every(g: Graph, count: int = 12, seconds: float | None = None, music: dict | None = None, modes=MODES) -> dict[str, Plan]:
    return {m: sequence(g, m, count, seconds, music) for m in modes}
