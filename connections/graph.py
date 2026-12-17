"""Shots and the connections between them, as a directed graph.

A node is a shot. An edge a -> b is one way of leaving a for b: every idea
the close look found for that pair (propose.ideas), so a pair may hold
several, each with its own seconds. A plain cut is not stored: it exists
between any two shots and is made when asked for (`Graph.cut`), so the
planner always has it to compare against. Callbacks are kept apart: they
are not neighbours but answers across the video.

`build` is the whole pipeline up to the graph: describe -> shortlist -> look
closely at the shortlisted pairs only -> ideas. It reports what it did
(`Graph.stats`), so the cost and the selectivity are on record.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from . import propose, search
from .propose import Connection, Null
from .shot import Rep


@dataclass
class Graph:
    reps: list[Rep]
    edges: dict = field(default_factory=dict)          # (a id, b id) -> [Connection], best first
    callbacks: list = field(default_factory=list)      # [Connection], apart=True
    null: Null = field(default_factory=Null)
    stats: dict = field(default_factory=dict)
    _cuts: dict = field(default_factory=dict)

    def __post_init__(self):
        self.by_id = {r.id: r for r in self.reps}

    def out(self, a: str) -> list[Connection]:
        """Every found way out of shot `a`, best first."""
        got = [c for (x, _), cs in self.edges.items() if x == a for c in cs]
        return sorted(got, key=lambda c: -c.value)

    def between(self, a: str, b: str) -> list[Connection]:
        return self.edges.get((a, b), [])

    def cut(self, a: str, b: str) -> Connection:
        """The plain cut from a to b (always there)."""
        if (a, b) not in self._cuts:
            self._cuts[(a, b)] = propose.cut(self.by_id[a], self.by_id[b])
        return self._cuts[(a, b)]

    def all(self) -> list[Connection]:
        return sorted((c for cs in self.edges.values() for c in cs), key=lambda c: -c.value)

    def top(self, n: int = 30, per_pair: int = 1, per_shot: int = 3, per_kind: float = 0.34) -> list[Connection]:
        """The strongest connections for a person to look at: the best idea
        of each two shots (whichever way round is stronger), no shot more
        than `per_shot` times and no kind of idea more than `per_kind` of
        the list while others are left, so thirty rows are thirty different
        things. Nothing is hidden by this: `all()` is every one, in order."""
        ranked = self.all()
        out, pairs, used, kinds = [], {}, {}, {}
        cap = max(1, int(round(per_kind * n)))
        for strict in (True, False):
            for c in ranked:
                k = tuple(sorted((c.a, c.b)))
                if c in out or pairs.get(k, 0) >= per_pair or used.get(c.a, 0) >= per_shot or used.get(c.b, 0) >= per_shot:
                    continue
                if strict and kinds.get(c.kind, 0) >= cap:
                    continue
                pairs[k] = pairs.get(k, 0) + 1
                used[c.a] = used.get(c.a, 0) + 1
                used[c.b] = used.get(c.b, 0) + 1
                kinds[c.kind] = kinds.get(c.kind, 0) + 1
                out.append(c)
                if len(out) >= n:
                    break
            if len(out) >= n:
                break
        return sorted(out, key=lambda c: -c.value)

    def public(self) -> dict:
        kinds: dict[str, int] = {}
        for cs in self.edges.values():
            for c in cs:
                kinds[c.kind] = kinds.get(c.kind, 0) + 1
        return {"shots": [r.public() for r in self.reps],
                "connections": [c.public() for c in self.all()],
                "callbacks": [c.public() for c in self.callbacks],
                "kinds": kinds, "stats": self.stats}


COMMON = 0.1             # a kind of connection found on this share of the pairs looked at is worth half [prior]


def build(reps: list[Rep], budget: int = search.BUDGET, cache_of=None, null_pairs: int = 120, say=None) -> Graph:
    """The graph of a shoot. `cache_of(clip id)` = where a clip's reel is kept
    (indexer.clip_dir); `say(text)` hears progress."""
    say = say or (lambda _t: None)
    t0 = time.time()
    sl = search.shortlist(reps, budget=budget)
    t1 = time.time()
    say(f"{sl.scanned} pairs scored from the index, {len(sl.pairs)} go on to a close look ({len(sl.shots)} of {len(reps)} shots)")
    decoded = 0
    for n, i in enumerate(sl.shots):
        r = reps[i]
        if r.reel is None:
            r.look(cache_of(r.clip_id) if cache_of else None)
            decoded += 1
        if n % 20 == 19:
            say(f"{n + 1} of {len(sl.shots)} shots read at film rate")
    t2 = time.time()
    taken = {(reps[i].id, reps[j].id) for i, j in sl.pairs}
    nl = propose.null(reps, taken, n=null_pairs)
    t3 = time.time()
    g = Graph(reps=reps, null=nl)
    looked = 0
    for i, j in sl.pairs:
        a, b = reps[i], reps[j]
        if a.reel is None or b.reel is None or len(a.reel.rgb) < 3 or len(b.reel.rgb) < 3:
            continue
        looked += 1
        got = propose.ideas(a, b, nl)
        if got:
            g.edges[(a.id, b.id)] = got
    # What half the shoot can do is not a find. On handheld footage a quarter of the pairs "both push in";
    # three pairs have the same lines. Each kind is worth less the more of the pairs looked at have it.
    have: dict[str, int] = {}
    for cs in g.edges.values():
        for k in {c.kind for c in cs}:
            have[k] = have.get(k, 0) + 1
    share = {k: v / max(1, looked) for k, v in have.items()}
    for key, cs in g.edges.items():
        for c in cs:
            c.rare = 1.0 / (1.0 + share[c.kind] / COMMON)
            c.evidence.append({"what": "how common this kind of connection is on this shoot", "value": round(share[c.kind], 3),
                               "against": f"worth half at {COMMON:.0%} of the pairs looked at", "place": None,
                               "says": f"{have[c.kind]} of the {looked} pairs looked at have one"})
        cs.sort(key=lambda c: -c.value)
    g.callbacks = propose.callbacks(reps)
    t4 = time.time()
    n = len(reps)
    g.stats = {"shots": n, "pairs_possible": n * (n - 1), "pairs_scored": sl.scanned, "pairs_same_view": sl.blocked,
               "pairs_looked_at": looked, "share_looked_at": round(looked / max(1, n * (n - 1)), 4),
               "shots_read_at_film_rate": len(sl.shots), "reels_loaded": decoded,
               "share_of_pairs_by_kind": {k: round(v, 3) for k, v in sorted(share.items(), key=lambda kv: -kv[1])},
               "frames_at_film_rate": int(sum(len(reps[i].reel.rgb) for i in sl.shots if reps[i].reel is not None)),
               "random_pairs_measured": nl.pairs, "bars": {k: round(nl.bar(k), 3) for k in sorted(nl.vals)},
               "pairs_connected": len(g.edges), "connections": sum(len(v) for v in g.edges.values()), "callbacks": len(g.callbacks),
               "seconds": {"shortlist": round(t1 - t0, 2), "reels": round(t2 - t1, 2), "null": round(t3 - t2, 2), "ideas": round(t4 - t3, 2)}}
    say(f"{g.stats['connections']} connections between {len(g.edges)} pairs, {len(g.callbacks)} callbacks")
    return g
