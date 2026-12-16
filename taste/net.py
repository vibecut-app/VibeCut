"""The taste network: a small neural judge, trained by gradient descent,
tested round by round.

sarah, 2026-12-03: "there's no neural network ... no improving metrics and
no way to fine tune that". The taste model (model.py) is one layer of
weights over 54 hand-made readings of a vlog. This is a network of our own,
from zero (no pretrained base, numpy only), that reads every vlog shot by
shot as well as those readings:

    each shot: ~40 numbers (its length against the video's usual shot, the
               join after it, movement, a face and whether it looks into the
               lens, people, voice / music / laughter, words on screen, what
               it shows, where in the video it sits) and how each changes
               into the next shot
    layer 1:   `shot_units` units, the same weights for every shot
    pooled:    their average and their strongest reading over the video
    layer 2:   `video_units` units over that and the 54 readings
    score:     one number, plus a straight path from the 54 readings, so
               the network holds today's model inside it

With the pretrained eye (taste/eye.py: SigLIP 2's numbers for each shot,
read on sarah's Mac while the vlog is downloaded), each shot also carries
its picture, cut down to `eye_dims` numbers (the main directions of the
training shots' pictures, PCA); a video without them reads as "no
picture", never as a black one.

It learns from pairs, "this one is better than that one", from every
signal there is (each task's weight is a setting):

    broken    a pro's real edit over a copy the computer damaged (model.py)
    likes     two vlogs of one creator: the one with more likes per view
    ordinary  a creator's vlog over their own weakest (verdict "ordinary")
    small     a pro's vlog over a small account's (verdict "small")
    admin     her review: a video she marked good over one she didn't
              (review/marks.csv, review.py)
    picks     her card picks after Make ($VIBECUT_CACHE/taste/personal.json)
    made      a pro's edit over one VibeCut made (descriptions with
              source "vibecut")
    teacher   the vlog GPT called better edited, asked both ways and sure
              both times (teacher_pairs.py; the opening stretches it saw)

A round is tested on creators the network never saw (folds by creator):
every pair whose videos all belong to the left-out creators is a test pair.
Today's taste model is fitted on exactly the same folds, so the scorecard
compares like with like, and on damage kinds it was never shown
(`unseen_damage`). Each round is written to taste/rounds/<group>-NNN.json
and the next one says what changed. The knobs are in taste/net-settings.json.

Only numbers and labels go in; never a frame, a word or a sound. Same data,
settings and seeds -> the same network.

    python -m taste.net train [--group long|short|all] [--quick]
    python -m taste.net score <desc.json> [--group long|short]
    python -m taste.net rounds [--group long|short]
    python -m taste.net compare [teacher] [--group long|short] [--quick]
"""

from __future__ import annotations

import argparse
import copy
import csv
import json
import math
import os
import time
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from . import eye as eyes
from . import model as tm

HERE = Path(__file__).parent
SETTINGS = HERE / "net-settings.json"
ROUNDS = HERE / "rounds"
MARKS = HERE / "review" / "marks.csv"    # her Good / Not good (taste/review.py)
FILE_KIND = "vibecut-taste-net"
ROUND_KIND = "vibecut-taste-round"
VERSION = 1

DEFAULTS = {
    "shot_units": 16, "video_units": 16, "learning_rate": 0.01, "epochs": 40, "batch_pairs": 64,
    "l2": 0.001, "dropout": 0.1, "seeds": 3, "folds": 5, "max_shots": 200, "unseen_damage": True,
    "eye_dims": 32, "typical": False,
    "weight": {"broken": 1.0, "likes": 1.0, "ordinary": 1.0, "small": 0.5, "admin": 3.0, "picks": 2.0,
               "made": 1.0, "teacher": 1.0},
    "likes_min_ratio": 1.15,
}
TASKS = ("broken", "likes", "ordinary", "small", "admin", "picks", "made", "teacher")
TASK_SAYS = {
    "broken": "a pro's real cut over a copy the computer broke",
    "unseen_damage": "the same, for a kind of breakage it was never shown",
    "likes": "a creator's better-liked vlog over their less-liked one (likes per view)",
    "ordinary": "a creator's vlog over their own weakest one",
    "small": "a pro's vlog over a small account's",
    "admin": "the videos you marked good over the ones you didn't",
    "picks": "the version you picked on the cards after Make",
    "made": "a pro's cut over one VibeCut made",
    "teacher": "the vlog GPT called better edited (asked both ways, sure both times)",
}
YOU = "__you__"            # her picks: their own "creator", so they can be held out like one
VIBECUT = "__vibecut__"    # VibeCut's own edits
SMALL_PER = 5              # each small account's vlog is paired with this many pros [prior]
ADMIN_MAX = 400            # her marks: at most this many good-vs-not pairs per group
DAMAGE_GROUPS = 4          # unseen damage: the breakers in this many groups, each left out in turn
# Breakers that are each other's opposite (words moved to the top / off the
# top, music off / added, a held opening cut short / held longer...) are left
# out together. Split across groups, the test showed a model trained on one
# direction the other one: it learnt "the other way is better", as it should,
# and scored under chance on the held-out half (round one: 48% / 40%). That
# measured the opposite's leak, not whether taste carries to a new kind of
# damage (cycle 6, 2026-12-07).
DAMAGE_FAMILIES = (
    ("shuffle_all", "swap_neighbours"), ("even_rhythm", "permute_durations", "quantise_to_beat"),
    ("add_flashes", "add_dissolves", "strip_effects"), ("cold_open", "long_open"),
    ("fade_in_out", "no_fades"), ("words_top", "words_off_top"), ("words_caps", "words_lower"),
    ("words_everywhere", "words_none"), ("long_talk",), ("repeat_shot",),
    ("stretch_ending", "cold_ending"), ("music_off", "add_music"),
)


def damage_groups(names: list[str], n: int = DAMAGE_GROUPS) -> list[set[str]]:
    """The breakers in n groups to leave out in turn, opposites together;
    a breaker no family names is a family of its own."""
    fams = [set(f) & set(names) for f in DAMAGE_FAMILIES]
    named = set().union(*fams) if fams else set()
    fams = [f for f in fams if f] + [{x} for x in sorted(set(names) - named)]
    return [set().union(*fams[g::n]) for g in range(n) if fams[g::n]]
CLIP = 5.0                 # a standardised shot reading past this many spreads is off the scale
MIN_TEST = 5               # fewer test pairs than this: the task isn't scored this round

LABEL_GROUPS = tuple(tm.LABEL_GROUPS)
SHOT_NAMES = (["len_rel", "len_log"] + [f"join_{k}" for k in tm.JOIN_KINDS] + ["join_dur", "last"]
              + ["motion", "motion_in", "motion_out", "motion_rank", "face", "facing", "people",
                 "voice", "music", "laugh", "aesthetic", "same", "speed",
                 "words_cover", "words_top", "words_upper", "words_size", "at"]
              + [f"label_{g}" for g in LABEL_GROUPS])
S = len(SHOT_NAMES)


def settings(path: Path | None = None) -> dict:
    """The knobs, the defaults under whatever the file sets."""
    out = copy.deepcopy(DEFAULTS)
    try:
        got = json.loads(Path(path or SETTINGS).read_text())
    except (OSError, ValueError):
        got = {}
    for k, v in got.items():
        if k == "weight" and isinstance(v, dict):
            out["weight"].update({t: float(x) for t, x in v.items() if t in TASKS})
        elif k in DEFAULTS:
            out[k] = v
    return out


# --------------------------------------------------------------------------
# reading a vlog shot by shot
# --------------------------------------------------------------------------

def _cover(t0: float, t1: float, events: list[dict]) -> tuple[float, float, float, float]:
    """Of the shot t0..t1: the share any words cover, the share words at the
    top cover, the capitals' share and the size of the words over it."""
    span = max(t1 - t0, 1e-6)
    on, top, upper, size, w = [], [], 0.0, 0.0, 0.0
    for e in events:
        a, b = max(t0, tm._v(e.get("t"))), min(t1, tm._v(e.get("t")) + tm._v(e.get("d")))
        if not (b > a):
            continue
        on.append((a, b))
        if e.get("band") == "top":
            top.append((a, b))
        o = b - a
        if tm._num(e.get("upper")):
            upper += o * float(e["upper"])
        if tm._num(e.get("size")):
            size += o * float(e["size"])
        w += o

    def share(iv):
        iv = sorted(iv)
        tot, end = 0.0, t0
        for a, b in iv:
            a = max(a, end)
            if b > a:
                tot += b - a
                end = b
        return tot / span

    return share(on), share(top), (upper / w if w else 0.0), (size / w if w else 0.0)


def shot_matrix(desc: dict) -> np.ndarray:
    """Each shot as SHOT_NAMES, NaN where the description has no reading."""
    shots = desc.get("shots") or []
    n = len(shots)
    out = np.full((n, S), np.nan)
    if not n:
        return out
    have = set(desc.get("have") or [])
    d = tm._lengths(desc)
    med = float(np.median(d))
    edges = tm._edges(desc)
    total = max(edges[-1], 1e-6)
    kinds = tm.join_kinds(desc)
    joins = desc.get("joins") or []
    ranks = tm.motion_ranks(desc)
    words = desc.get("words") if "words" in have and isinstance(desc.get("words"), list) else None
    col = {k: i for i, k in enumerate(SHOT_NAMES)}
    for k, s in enumerate(shots):
        r = out[k]
        r[col["len_rel"]] = math.log(d[k] / med)
        r[col["len_log"]] = math.log(d[k])
        for j in tm.JOIN_KINDS:
            r[col[f"join_{j}"]] = 0.0
        r[col["join_dur"]] = 0.0
        if k < len(kinds):
            r[col[f"join_{kinds[k]}"]] = 1.0
            r[col["join_dur"]] = tm._v(joins[k].get("dur")) if k < len(joins) else 0.0
        r[col["last"]] = 1.0 if k == n - 1 and not desc.get("cutoff") else 0.0
        if "motion" in have:
            for x in ("motion", "motion_in", "motion_out"):
                r[col[x]] = tm._v(s.get(x))
            r[col["motion_rank"]] = np.nan if ranks[k] is None else ranks[k]
        if "faces" in have:
            r[col["face"]] = tm._v(s.get("face"))
            r[col["facing"]] = tm._v(s.get("facing"))
            p = tm._v(s.get("people"))
            r[col["people"]] = min(p, 3.0) / 3.0 if math.isfinite(p) else np.nan
        if "sound" in have:
            r[col["voice"]] = tm._v(s.get("voice"))
            r[col["laugh"]] = tm._v(s.get("laugh"))
        if "sound" in have or "music" in have:
            r[col["music"]] = tm._v(s.get("music"))
        r[col["aesthetic"]] = tm._v(s.get("aesthetic"))
        r[col["same"]] = 1.0 if s.get("same") else 0.0
        sp = tm._v(s.get("speed"))
        r[col["speed"]] = math.log(sp) if sp > 0 else 0.0
        if words is not None:
            a, b = edges[k], edges[k + 1]
            for x, v in zip(("words_cover", "words_top", "words_upper", "words_size"), _cover(a, b, words)):
                r[col[x]] = v
        r[col["at"]] = edges[k] / total
        labels = s.get("labels")
        if "labels" in have and isinstance(labels, list):
            got = set(labels)
            for g in LABEL_GROUPS:
                r[col[f"label_{g}"]] = float(bool(got & set(tm.LABEL_GROUPS[g])))
    out[~np.isfinite(out) & ~np.isnan(out)] = np.nan
    return out


# --------------------------------------------------------------------------
# the network
# --------------------------------------------------------------------------

def init(f_in: int, v_in: int, h1: int, h2: int, rng) -> dict:
    return {"W1": rng.normal(0, 1 / math.sqrt(f_in), (f_in, h1)), "b1": np.zeros(h1),
            "W2": rng.normal(0, 1 / math.sqrt(2 * h1 + v_in), (2 * h1 + v_in, h2)), "b2": np.zeros(h2),
            "w3": rng.normal(0, 0.1 / math.sqrt(h2), h2), "c3": np.zeros(1), "wl": np.zeros(v_in)}


def forward(p: dict, P: np.ndarray, M: np.ndarray, V: np.ndarray, drop: np.ndarray | None = None):
    """Scores of a batch: P (B, L, F) shots, M (B, L) which are real, V (B, v)
    the readings. `drop` (B, 2h1 + v): dropout's keep mask, already scaled."""
    A1 = P @ p["W1"] + p["b1"]
    H = np.tanh(A1)
    m = M[..., None]
    n = np.maximum(M.sum(1, keepdims=True), 1.0)
    mean = (H * m).sum(1) / n
    Hx = np.where(m, H, -np.inf)
    arg = Hx.argmax(1)
    mx = np.take_along_axis(H, arg[:, None, :], 1)[:, 0, :]
    mx = np.where(M.any(1, keepdims=True), mx, 0.0)
    z = np.concatenate([mean, mx, V], 1)
    zd = z * drop if drop is not None else z
    G = np.tanh(zd @ p["W2"] + p["b2"])
    s = G @ p["w3"] + p["c3"][0] + V @ p["wl"]
    return s, (P, M, V, H, n, arg, zd, drop, G)


def backward(p: dict, cache, ds: np.ndarray) -> dict:
    P, M, V, H, n, arg, zd, drop, G = cache
    h1 = p["W1"].shape[1]
    g = {"w3": G.T @ ds, "c3": np.array([ds.sum()]), "wl": V.T @ ds}
    dA2 = (ds[:, None] * p["w3"][None, :]) * (1 - G ** 2)
    g["W2"], g["b2"] = zd.T @ dA2, dA2.sum(0)
    dz = dA2 @ p["W2"].T
    if drop is not None:
        dz = dz * drop
    dH = dz[:, None, :h1] * (M[..., None] / n[:, :, None])
    dmax = np.zeros_like(H)
    np.put_along_axis(dmax, arg[:, None, :], (dz[:, h1:2 * h1] * M.any(1, keepdims=True))[:, None, :], 1)
    dA1 = (dH + dmax * M[..., None]) * (1 - H ** 2)
    F = P.shape[2]
    g["W1"] = P.reshape(-1, F).T @ dA1.reshape(-1, h1)
    g["b1"] = dA1.sum((0, 1))
    return g


def _pair_loss(s: np.ndarray, a: np.ndarray, b: np.ndarray, w: np.ndarray):
    """sum w log(1 + exp(-(s_a - s_b))) / sum w, and its gradient by score."""
    m = s[a] - s[b]
    tot = max(float(w.sum()), 1e-12)
    loss = float((w * np.logaddexp(0.0, -m)).sum() / tot)
    dm = -w / (1.0 + np.exp(np.clip(m, -50, 50))) / tot
    ds = np.zeros(len(s))
    np.add.at(ds, a, dm)
    np.add.at(ds, b, -dm)
    return loss, ds


def fit(P, M, V, pa, pb, pw, cfg: dict, seed: int, epochs: int | None = None, log=None) -> dict:
    """One network on the pairs (pa over pb, weight pw) by Adam."""
    rng = np.random.default_rng(seed)
    p = init(P.shape[2], V.shape[1], int(cfg["shot_units"]), int(cfg["video_units"]), rng)
    mom = {k: np.zeros_like(v) for k, v in p.items()}
    vel = {k: np.zeros_like(v) for k, v in p.items()}
    lr, l2, keep = float(cfg["learning_rate"]), float(cfg["l2"]), 1.0 - float(cfg["dropout"])
    bp = max(1, int(cfg["batch_pairs"]))
    b1, b2, eps, t = 0.9, 0.999, 1e-8, 0
    order = np.arange(len(pa))
    for ep in range(int(epochs if epochs is not None else cfg["epochs"])):
        rng.shuffle(order)
        tot = 0.0
        for k in range(0, len(order), bp):
            sel = order[k:k + bp]
            items, inv = np.unique(np.concatenate([pa[sel], pb[sel]]), return_inverse=True)
            L = int(M[items].sum(1).max()) if len(items) else 1
            Pb, Mb, Vb = P[items, :max(L, 1)], M[items, :max(L, 1)], V[items]
            drop = (rng.random((len(items), 2 * p["W1"].shape[1] + V.shape[1])) < keep) / keep if keep < 1 else None
            s, cache = forward(p, Pb, Mb, Vb, drop)
            loss, ds = _pair_loss(s, inv[:len(sel)], inv[len(sel):], pw[sel])
            tot += loss * len(sel)
            g = backward(p, cache, ds)
            t += 1
            for name in p:
                gr = g[name] + (l2 * p[name] if name in ("W1", "W2", "w3", "wl") else 0.0)
                mom[name] = b1 * mom[name] + (1 - b1) * gr
                vel[name] = b2 * vel[name] + (1 - b2) * gr * gr
                p[name] = p[name] - lr * (mom[name] / (1 - b1 ** t)) / (np.sqrt(vel[name] / (1 - b2 ** t)) + eps)
        if log and (ep == 0 or (ep + 1) % 10 == 0):
            log(f"    epoch {ep + 1}: loss {tot / max(len(order), 1):.4f}")
    return p


def scores(params: list[dict], P, M, V, chunk: int = 256) -> np.ndarray:
    """The ensemble's mean score of every item."""
    out = np.zeros(len(V))
    for p in params:
        for k in range(0, len(V), chunk):
            sl = slice(k, k + chunk)
            L = max(int(M[sl].sum(1).max()) if M[sl].size else 1, 1)
            s, _ = forward(p, P[sl, :L], M[sl, :L], V[sl])
            out[sl] += s
    return out / max(len(params), 1)


# --------------------------------------------------------------------------
# the data: items (videos and damaged copies) and pairs between them
# --------------------------------------------------------------------------

class Data:
    """Everything one group learns from: items, who made each, and the pairs."""

    def __init__(self, group: str):
        self.group = group
        self.items: list[dict] = []      # descriptions, real and damaged
        self.who: list[str] = []         # each item's creator key (folds)
        self.real: list[bool] = []       # a pro's real edit (the breakers' source, the readings' yardstick)
        self.pairs: dict[str, list[tuple[int, int, float, str]]] = {t: [] for t in TASKS}
        self.eyes: dict[str, np.ndarray] = {}   # a video's shot vectors (taste/eye.py), by id

    def eye_of(self, desc: dict) -> np.ndarray | None:
        """(shots, D) picture vectors for an item, its shots looked up by where
        each came from in the real edit (`_src`), or None."""
        return eye_rows(desc, self.eyes.get(str(desc.get("id"))))

    def add(self, desc: dict, who: str, real: bool = False) -> int:
        self.items.append(desc)
        self.who.append(who)
        self.real.append(real)
        return len(self.items) - 1

    def pair(self, task: str, better: int, worse: int, w: float = 1.0, tag: str = "") -> None:
        self.pairs[task].append((better, worse, w, tag))

    def counts(self) -> dict:
        return {t: len(v) for t, v in self.pairs.items() if v}


def _key(name: str) -> str:
    return str(name or "").strip().casefold()


def _ratio(row: dict) -> float | None:
    try:
        v, l = float(row.get("views") or 0), float(row.get("likes") or 0)
    except ValueError:
        return None
    return l / v if v > 0 and l > 0 else None


def read_marks(path: Path | None = None) -> dict[str, str]:
    """Her latest mark per video id: "good" or "not"."""
    out: dict[str, str] = {}
    try:
        with Path(path or MARKS).open(newline="") as f:
            for r in csv.DictReader(f):
                m = (r.get("mark") or "").strip().lower()
                if r.get("id") and m in ("good", "not", "skip"):
                    out[r["id"]] = m          # the latest wins, a skip included
    except OSError:
        pass
    return {k: m for k, m in out.items() if m != "skip"}


def gather(group: str, descs: list[dict], rows: list[dict], seed: int = 0, marks: dict | None = None,
           personal: dict | None = None, eye_folder: Path | None = None, taught: list[dict] | None = None) -> Data:
    """The group's items and pairs from the descriptions, the sheets, her
    marks, her picks and the teacher's lessons."""
    cfg_w = settings()["weight"]
    D = Data(group)
    in_csv = {r["id"]: r for r in rows}
    usable, _ = tm._usable([d for d in descs if d.get("group") == group], group)
    by_id = {}
    for d in usable:
        row = in_csv.get(d["id"]) or {}
        if row.get("status") == "not a vlog":
            continue
        by_id[d["id"]] = d
    goods = [i for i, d in by_id.items() if (in_csv.get(i) or {}).get("verdict") in ("good", "sarah")
             or (i not in in_csv and d.get("creator") and d.get("source") != "vibecut")]
    idx: dict[str, int] = {}
    for i in sorted(goods):
        d = _tagged(by_id[i])
        idx[i] = D.add(d, _key((in_csv.get(i) or {}).get("creator") or d.get("creator") or i), real=True)

    # broken: each real edit over each damaged copy (model.train's pairs)
    per = Counter(D.who[k] for k in idx.values())
    for i, k in list(idx.items()):
        d = D.items[k]
        for name, br in tm.BREAKERS.items():
            b = br(d, tm._rng(seed, d["id"], name))
            if b is None:
                continue
            j = D.add(b, D.who[k])
            D.pair("broken", k, j, 1.0 / per[D.who[k]], name)
    nb = len(D.pairs["broken"])
    if nb:      # every creator counts the same; the pairs' mean weight is 1
        tot = sum(w for _, _, w, _ in D.pairs["broken"])
        D.pairs["broken"] = [(a, b, w * nb / tot, t) for a, b, w, t in D.pairs["broken"]]

    # likes: two vlogs of one creator, more likes per view above
    mr = float(settings()["likes_min_ratio"])
    mine = defaultdict(list)
    for i, k in idx.items():
        r = _ratio(in_csv.get(i) or {})
        if r is not None:
            mine[D.who[k]].append((r, k))
    for who, xs in mine.items():
        for x in range(len(xs)):
            for y in range(len(xs)):
                if xs[x][0] >= xs[y][0] * mr:
                    D.pair("likes", xs[x][1], xs[y][1], 1.0)

    # ordinary / small: real videos rated below the pros
    rng = np.random.default_rng(seed)
    for i, d in sorted(by_id.items()):
        v = (in_csv.get(i) or {}).get("verdict")
        if v not in ("ordinary", "small") or i in idx:
            continue
        who = _key((in_csv.get(i) or {}).get("creator") or d.get("creator") or i)
        k = D.add(_tagged(d), who)
        idx[i] = k
        if v == "ordinary":
            for g in [x for x in goods if D.who[idx[x]] == who]:
                D.pair("ordinary", idx[g], k, 1.0)
        else:
            pool = [idx[x] for x in goods]
            for g in rng.choice(pool, size=min(SMALL_PER, len(pool)), replace=False) if pool else []:
                D.pair("small", int(g), k, 1.0)

    # admin: her marks, good over not, within the group
    marks = read_marks() if marks is None else marks
    for i, m in marks.items():
        if i in by_id and i not in idx:
            d = by_id[i]
            idx[i] = D.add(_tagged(d), _key((in_csv.get(i) or {}).get("creator") or d.get("creator") or i))
    good_m = sorted(idx[i] for i, m in marks.items() if m == "good" and i in idx)
    not_m = sorted(idx[i] for i, m in marks.items() if m == "not" and i in idx)
    ap = [(a, b) for a in good_m for b in not_m]
    if len(ap) > ADMIN_MAX:
        ap = [ap[int(k)] for k in sorted(rng.choice(len(ap), ADMIN_MAX, replace=False))]
    for a, b in ap:
        D.pair("admin", a, b, 1.0)

    # picks: her card picks (two versions of one of her videos)
    data = tm._personal() if personal is None else personal
    for pr in data.get("pairs") or []:
        if pr.get("group") != group or pr.get("kind") != "pick" or not pr.get("better") or not pr.get("worse"):
            continue
        if not (pr["better"].get("shots") and pr["worse"].get("shots")):
            continue
        a, b = D.add(pr["better"], YOU), D.add(pr["worse"], YOU)
        D.pair("picks", a, b, float(pr.get("weight") or 1.0))

    # made: VibeCut's own edits below every pro
    made = [d for d in descs if d.get("group") == group and d.get("source") == "vibecut" and d.get("shots")]
    for d in made:
        k = D.add(d, VIBECUT)
        for g in rng.choice([idx[x] for x in goods], size=min(SMALL_PER, len(goods)), replace=False) if goods else []:
            D.pair("made", int(g), k, 1.0)
    # teacher: GPT's sure, both-ways answers on two real vlogs. It saw each
    # vlog's opening stretch, so that stretch is the item, not the whole vlog
    if taught is None:
        from . import teacher_pairs
        taught = teacher_pairs.labels()
    stretch: dict[str, int] = {}
    for lab in taught:
        if lab.get("group") != group or lab.get("better") not in by_id or lab.get("worse") not in by_id:
            continue
        for v in (lab["better"], lab["worse"]):
            if v not in stretch:
                from . import teacher
                stretch[v] = D.add(teacher.window(_tagged(by_id[v])),
                                   _key((in_csv.get(v) or {}).get("creator") or by_id[v].get("creator") or v))
        D.pair("teacher", stretch[lab["better"]], stretch[lab["worse"]], 1.0, lab.get("kind") or "")
    for t in D.pairs:
        D.pairs[t] = [(a, b, w * float(cfg_w.get(t, 1.0)), tag) for a, b, w, tag in D.pairs[t]]
    for d in D.items:
        vid = str(d.get("id"))
        if vid not in D.eyes:
            v = eyes.load(vid) if eye_folder is None else eyes.load(vid, eye_folder)
            if v is not None and len(v) == len(by_id.get(vid, d).get("shots") or []):
                D.eyes[vid] = v
    return D


def _tagged(desc: dict) -> dict:
    """A copy whose shots say where they sit in the real edit, so a damaged
    copy (shots moved, repeated, taken out) finds each shot's picture."""
    out = copy.deepcopy(desc)
    for k, s in enumerate(out.get("shots") or []):
        s.setdefault("_src", k)
    return out


def eye_rows(desc: dict, vec: np.ndarray | None) -> np.ndarray | None:
    """Each shot's picture vector, from the video's own (`vec`) through `_src`,
    or from vectors the description carries itself (`_eye`, a board's)."""
    own = desc.get("_eye")
    if own is not None:
        own = np.asarray(own, float)
        return own if len(own) == len(desc.get("shots") or []) else None
    if vec is None:
        return None
    rows = []
    for k, s in enumerate(desc.get("shots") or []):
        j = s.get("_src", k)
        if not isinstance(j, int) or not 0 <= j < len(vec):
            return None
        rows.append(vec[j])
    return np.array(rows, float) if rows else None


# --------------------------------------------------------------------------
# folds, readings, a round
# --------------------------------------------------------------------------

def folds_of(D: Data, k: int, seed: int = 0) -> dict[str, int]:
    """Each creator to a fold: the creators with most videos dealt first, so
    the folds hold about as many videos each; ties by a seeded hash."""
    c = Counter(D.who)
    order = sorted(c, key=lambda w: (-c[w], zlib.crc32(f"{seed}:{w}".encode())))
    k = max(2, min(int(k), len(order)))
    return {w: i % k for i, w in enumerate(order)}


def _grammars_for(D: Data, fold: dict[str, int]):
    """A grammar learnt from all real edits (for scoring) and one per fold
    without it, so no edit is read by a grammar that saw its creator."""
    reals = [D.items[i] for i in range(len(D.items)) if D.real[i]]
    who = {D.items[i]["id"]: fold.get(D.who[i], -1) for i in range(len(D.items)) if D.real[i]}
    full = tm.learn_grammars(reals)
    held = {f: tm.learn_grammars([d for d in reals if who[d["id"]] != f]) for f in set(fold.values())}
    held[-1] = full
    tm._centre(full, held, reals, who)
    return full, held


def _base_rows(D: Data, fold: dict[str, int], held: dict) -> np.ndarray:
    rows = [tm.features_of(d, held.get(fold.get(w, -1), held[-1])) for d, w in zip(D.items, D.who)]
    return tm._matrix(rows)


def _shots(D: Data, max_shots: int):
    mats = [shot_matrix(d)[:max_shots] for d in D.items]
    eyev = []
    for d in D.items:
        e = D.eye_of(d)
        eyev.append(None if e is None else e[:max_shots])
    return mats, eyev, max((len(m) for m in mats), default=1)


def eye_fit(rows: list[np.ndarray], k: int):
    """The main directions of the training shots' pictures: (mean, (k, D)),
    or None when there are too few pictures to find k of them."""
    rows = [r for r in rows if r is not None and len(r)]
    if k <= 0 or not rows:
        return None
    X = np.vstack(rows)
    if len(X) < 2 * k:
        return None
    mean = X.mean(0)
    _, _, vt = np.linalg.svd(X - mean, full_matrices=False)
    return mean, vt[:k]


def with_eye(m: np.ndarray, e: np.ndarray | None, pca) -> np.ndarray:
    """The shot numbers, then the picture's k directions (NaN: no picture,
    read as the middle) and whether there is one."""
    if pca is None:
        return m
    mean, comps = pca
    if e is None or len(e) != len(m):
        ev = np.full((len(m), len(comps)), np.nan)
        has = np.zeros((len(m), 1))
    else:
        ev = (np.asarray(e, float) - mean) @ comps.T
        has = np.ones((len(m), 1))
    return np.hstack([m, ev, has])


class Prepared:
    """The tensors for one split: shots standardised on the training reals,
    the readings expanded and standardised on the training items."""

    def __init__(self, D: Data, mats, eyev, Lmax: int, Xb: np.ndarray, train_items: np.ndarray,
                 eye_dims: int = 0, typical: bool = False):
        reals = np.array([i for i in train_items if D.real[i]])
        self.pca = eye_fit([eyev[i] for i in reals], int(eye_dims))
        full = [with_eye(m, e, self.pca) for m, e in zip(mats, eyev)]
        width = full[0].shape[1] if full else S
        allshots = np.vstack([full[i] for i in reals]) if len(reals) else np.zeros((0, width))
        ok = np.isfinite(allshots)
        cnt = np.maximum(ok.sum(0), 1)
        self.mu = np.where(ok, allshots, 0).sum(0) / cnt
        sd = np.sqrt((np.where(ok, allshots - self.mu, 0) ** 2).sum(0) / cnt)
        self.sd = np.where(sd < 1e-6, 1.0, sd)
        F = 2 * width
        N = len(full)
        self.P = np.zeros((N, Lmax, F), np.float32)
        self.M = np.zeros((N, Lmax), bool)
        for i, m in enumerate(full):
            self.P[i, :len(m)] = _with_next(m, self.mu, self.sd)
            self.M[i, :len(m)] = True
        self.centre, self.scale = tm._centres(Xb[reals])
        E = tm._expand(Xb, self.centre, self.scale)
        self.mean, self.std = tm._standardise(E[train_items])
        self.V = tm._zs(E, self.mean, self.std)
        self.V0 = self.V                 # today's model reads only these
        self.typ = None
        if typical:
            # how far every other reading sits from the good edits' middle,
            # either way (model.FAR does this for 15 of the 39): a kind of
            # damage never shown is still a step away from what pros do
            T, c, sc = typicality(Xb, reals)
            tm_, ts_ = tm._standardise(T[train_items])
            self.typ = (c, sc, tm_, ts_)
            self.V = np.hstack([self.V, tm._zs(T, tm_, ts_)])


TYP_NAMES = tuple(n for n in tm.NAMES if n not in tm.FAR)


def typicality(Xb: np.ndarray, reals, centre=None, scale=None):
    """(T, centre, scale): each TYP_NAMES reading's squared distance from the
    good edits' middle in their spread, as model._expand does for FAR."""
    idx = [tm.NAMES.index(n) for n in TYP_NAMES]
    sub = Xb[:, idx]
    if centre is None:
        r = sub[np.asarray(reals, int)]
        centre = tm._col_median(r)
        scale = []
        for j in range(r.shape[1]):
            col = r[:, j][np.isfinite(r[:, j])]
            scale.append(max(float(col.std()), 1e-3) if col.size > 1 else 1.0)
        scale = np.array(scale)
    return ((sub - centre) / scale) ** 2, centre, scale


def _with_next(m: np.ndarray, mu, sd) -> np.ndarray:
    z = (m - mu) / sd
    z[~np.isfinite(z)] = 0.0
    z = np.clip(z, -CLIP, CLIP)
    nxt = np.zeros_like(z)
    if len(z) > 1:
        nxt[:-1] = z[1:] - z[:-1]
    return np.hstack([z, nxt]).astype(np.float32)


def _arrays(D: Data, tasks=TASKS):
    a, b, w, t, tag = [], [], [], [], []
    for task in tasks:
        for x, y, ww, tg in D.pairs.get(task, []):
            a.append(x)
            b.append(y)
            w.append(ww)
            t.append(task)
            tag.append(tg)
    return np.array(a, int), np.array(b, int), np.array(w, float), np.array(t), np.array(tag)


def _hit(sa: np.ndarray, sb: np.ndarray) -> np.ndarray:
    return np.where(sa > sb + tm.TIE, 1.0, np.where(sa < sb - tm.TIE, 0.0, 0.5))


def _linear(V: np.ndarray, a, b, w) -> np.ndarray:
    return tm._fit_pairs(V[a] - V[b], w, tm.L2) if len(a) else np.zeros(V.shape[1])


def run_round(D: Data, cfg: dict, seed: int = 0, quick: bool = False, log=print, test_only: tuple = (),
              final: bool = True) -> tuple[dict, dict | None]:
    """Test on creators it never saw, then fit on everything. Returns the
    scorecard and the network (params, standardisation, base model).
    `test_only`: tasks whose pairs are only tested, never learnt from (the
    round without them, for `compare`); `final` False skips the network to
    keep."""
    t0 = time.time()
    if not D.pairs["broken"]:
        raise ValueError(f"{D.group}: no real edits to learn from")
    fold = folds_of(D, cfg["folds"], seed)
    full, held = _grammars_for(D, fold)
    Xb = _base_rows(D, fold, held)
    mats, eyev, Lmax = _shots(D, int(cfg["max_shots"]))
    ed = int(cfg.get("eye_dims") or 0)
    a, b, w, task, tag = _arrays(D)
    learn = ~np.isin(task, list(test_only)) if len(task) else np.zeros(0, bool)
    fa = np.array([fold[D.who[i]] for i in a])
    fb = np.array([fold[D.who[i]] for i in b])
    item_fold = np.array([fold[x] for x in D.who])
    nseeds = 1 if quick else max(1, int(cfg["seeds"]))
    epochs = max(5, int(cfg["epochs"]) // 3) if quick else int(cfg["epochs"])
    res = {k: {"net": [], "today": [], "linear_all": []} for k in TASKS}
    res["unseen_damage"] = {"net": [], "today": [], "linear_all": []}
    folds = sorted(set(fold.values()))
    for f in folds:
        tr = (fa != f) & (fb != f) & learn
        te = (fa == f) & (fb == f)
        if not tr.any() or not te.any():
            continue
        train_items = np.where(item_fold != f)[0]
        pr = Prepared(D, mats, eyev, Lmax, Xb, train_items, ed, bool(cfg.get("typical")))
        log(f"  fold {f + 1}/{len(folds)}: {int(tr.sum())} pairs to learn from, {int(te.sum())} to test")
        nets = [fit(pr.P, pr.M, pr.V, a[tr], b[tr], w[tr], cfg, seed * 1000 + s * 97 + f, epochs)
                for s in range(nseeds)]
        s_net = scores(nets, pr.P, pr.M, pr.V)
        brk = tr & (task == "broken")
        w_today = _linear(pr.V0, a[brk], b[brk], w[brk])
        w_all = _linear(pr.V0, a[tr], b[tr], w[tr])
        for name, sc in (("net", s_net), ("today", pr.V0 @ w_today), ("linear_all", pr.V0 @ w_all)):
            h = _hit(sc[a[te]], sc[b[te]])
            for t in TASKS:
                res[t][name] += list(h[task[te] == t])
        if cfg.get("unseen_damage") and not quick:
            for g, left in enumerate(damage_groups(sorted(tm.BREAKERS))):
                held_t = np.array([x in left for x in tag]) & (task == "broken")
                tr2, te2 = tr & ~held_t, te & held_t
                if not te2.any():
                    continue
                net2 = [fit(pr.P, pr.M, pr.V, a[tr2], b[tr2], w[tr2], cfg, seed * 1000 + 500 + g * 31 + f,
                            epochs)]
                s2 = scores(net2, pr.P, pr.M, pr.V)
                brk2 = tr2 & (task == "broken")
                for name, sc in (("net", s2), ("today", pr.V0 @ _linear(pr.V0, a[brk2], b[brk2], w[brk2])),
                                 ("linear_all", pr.V0 @ _linear(pr.V0, a[tr2], b[tr2], w[tr2]))):
                    res["unseen_damage"][name] += list(_hit(sc[a[te2]], sc[b[te2]]))

    card = {}
    for t, by in res.items():
        n = len(by["net"])
        if n < MIN_TEST:
            continue
        card[t] = {k: round(float(np.mean(v)), 3) for k, v in by.items()}
        card[t]["pairs"] = n
        if t != "unseen_damage":
            card[t]["low"], card[t]["high"] = _ci(np.array(by["net"]), seed)

    if not final:
        card["_time_s"] = round(time.time() - t0, 1)
        return card, None
    # the network to keep: every pair, every item
    log(f"  fitting on everything: {len(a)} pairs")
    pr = Prepared(D, mats, eyev, Lmax, Xb, np.arange(len(D.items)), ed, bool(cfg.get("typical")))
    nets = [fit(pr.P, pr.M, pr.V, a[learn], b[learn], w[learn], cfg, seed * 1000 + s * 97 + 999, epochs)
            for s in range(nseeds)]
    reals = [D.items[i] for i in range(len(D.items)) if D.real[i]]
    who = {D.items[i]["id"]: D.who[i] for i in range(len(D.items)) if D.real[i]}
    roles, _ = tm._train_roles(reals, who)
    base = tm.Model(D.group, w=np.zeros(len(tm.NAMES) + len(tm.FAR_NAMES)), mean=pr.mean, std=pr.std,
                    centre=pr.centre, scale=pr.scale, typical=tm._col_median(Xb[[i for i in range(len(D.items))
                                                                                  if D.real[i]]]),
                    real_z=pr.V0[np.array(D.real)].mean(0), grammars=full, roles=roles,
                    trained_on=[d["id"] for d in reals], date=time.strftime("%Y-%m-%d"), seed=seed)
    kept = {"params": nets, "mu": pr.mu, "sd": pr.sd, "base": base, "max_shots": int(cfg["max_shots"]),
            "pca": pr.pca, "typ": pr.typ}
    card["_eyes"] = sum(1 for i in range(len(D.items)) if D.real[i] and eyev[i] is not None)
    card["_time_s"] = round(time.time() - t0, 1)
    return card, kept


def _ci(h: np.ndarray, seed: int, n: int = 400) -> tuple[float, float]:
    """A bootstrap of the test pairs: the range the accuracy would likely
    move in on other pairs like these (5th to 95th percentile)."""
    if len(h) < 2:
        return (round(float(h.mean()), 3),) * 2
    rng = np.random.default_rng(seed + 7)
    m = rng.choice(h, size=(n, len(h)), replace=True).mean(1)
    return round(float(np.quantile(m, 0.05)), 3), round(float(np.quantile(m, 0.95)), 3)


# --------------------------------------------------------------------------
# the kept network
# --------------------------------------------------------------------------

class Judge:
    """A trained taste network: `score` puts better edits higher, like
    model.Model.score (only differences mean anything)."""

    def __init__(self, group: str, params: list[dict], mu, sd, base: tm.Model, max_shots: int,
                 report: dict | None = None, date: str = "", pca=None, typ=None):
        self.group, self.params, self.base = group, params, base
        self.typ = None if typ is None else tuple(np.asarray(x, float) for x in typ)
        self.pca = None if pca is None else (np.asarray(pca[0], float), np.asarray(pca[1], float))
        self.mu, self.sd = np.asarray(mu, float), np.asarray(sd, float)
        self.max_shots = int(max_shots)
        self.report = report or {}
        self.date = date
        self.trained_on = base.trained_on

    def _inputs(self, descs: list[dict]):
        """A description may carry its shots' pictures as `_eye` (shots, D)."""
        mats = []
        for d in descs:
            m = shot_matrix(d)[:self.max_shots]
            e = eye_rows(d, None)
            mats.append(with_eye(m, None if e is None else e[:self.max_shots], self.pca))
        L = max((len(m) for m in mats), default=1) or 1
        P = np.zeros((len(descs), L, 2 * len(self.mu)), np.float32)
        M = np.zeros((len(descs), L), bool)
        for i, m in enumerate(mats):
            P[i, :len(m)] = _with_next(m, self.mu, self.sd)
            M[i, :len(m)] = True
        V = np.vstack([self.base._z(self.base._vector(d)) for d in descs]) if descs else np.zeros((0, 1))
        if self.typ is not None and descs:
            c, sc, tmean, tstd = self.typ
            Xb = np.vstack([self.base._vector(d)[:len(tm.NAMES)] for d in descs])
            T, _, _ = typicality(Xb, None, c, sc)
            V = np.hstack([V, tm._zs(T, tmean, tstd)])
        return P, M, V

    def score_many(self, descs: list[dict]) -> np.ndarray:
        if not descs:
            return np.zeros(0)
        return scores(self.params, *self._inputs(descs))

    def score(self, desc: dict) -> float:
        return float(self.score_many([desc])[0])

    def to_json(self) -> dict:
        return tm._clean({"kind": FILE_KIND, "version": VERSION, "group": self.group, "date": self.date,
                          "shot_names": SHOT_NAMES, "mu": self.mu.tolist(), "sd": self.sd.tolist(),
                          "max_shots": self.max_shots, "eye": eyes.MODEL if self.pca is not None else None,
                          "pca": None if self.pca is None else [self.pca[0].tolist(), self.pca[1].tolist()],
                          "params": [{k: v.tolist() for k, v in p.items()} for p in self.params],
                          "base": self.base.to_json(), "report": self.report,
                          "typ": None if self.typ is None else [x.tolist() for x in self.typ]})

    @classmethod
    def from_json(cls, d: dict) -> Judge:
        if d.get("kind") != FILE_KIND or d.get("shot_names") != SHOT_NAMES:
            raise ValueError("the network was trained on other readings; train it again")
        params = [{k: np.asarray(v, float) for k, v in p.items()} for p in d["params"]]
        return cls(d["group"], params, d["mu"], d["sd"], tm.Model.from_json(d["base"]), d["max_shots"],
                   report=d.get("report"), date=d.get("date") or "", pca=d.get("pca"), typ=d.get("typ"))


def path_of(group: str) -> Path:
    return tm.MODEL_DIR / f"{group}-net.json"


def save(j: Judge) -> Path:
    p = path_of(j.group)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(j.to_json()))
    tmp.replace(p)
    return p


def load(group: str) -> Judge | None:
    try:
        return Judge.from_json(json.loads(path_of(group).read_text()))
    except (OSError, ValueError, KeyError):
        return None


# --------------------------------------------------------------------------
# rounds: what each training round scored, and what changed
# --------------------------------------------------------------------------

def rounds(group: str, folder: Path | None = None) -> list[dict]:
    out = []
    for p in sorted(Path(folder or ROUNDS).glob(f"{group}-[0-9][0-9][0-9].json")):
        try:
            r = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if r.get("kind") == ROUND_KIND:
            out.append(r)
    return sorted(out, key=lambda r: r.get("round", 0))


def write_round(group: str, card: dict, D: Data, cfg: dict, quick: bool, folder: Path | None = None) -> dict:
    folder = Path(folder or ROUNDS)
    past = rounds(group, folder)
    prev = past[-1] if past else None
    n = (prev["round"] + 1) if prev else 1
    reals = sum(D.real)
    rec = {"kind": ROUND_KIND, "round": n, "group": group, "date": time.strftime("%Y-%m-%d %H:%M"),
           "quick": bool(quick), "time_s": card.get("_time_s"),
           "data": {"videos": reals, "creators": len({D.who[i] for i in range(len(D.items)) if D.real[i]}),
                    "pairs": D.counts()},
           "settings": cfg, "scores": {k: v for k, v in card.items() if not k.startswith("_")}}
    if prev:
        rec["previous"] = prev["round"]
        ch = {}
        for t, now in rec["scores"].items():
            was = (prev.get("scores") or {}).get(t)
            if was and was.get("net") is not None:
                ch[t] = round(now["net"] - was["net"], 3)
        rec["change"] = ch
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{group}-{n:03d}.json").write_text(json.dumps(tm._clean(rec), indent=1))
    (folder / f"{group}-latest.md").write_text(scorecard(rec))
    return rec


def _p(x) -> str:
    return "–" if x is None else f"{100 * x:.0f}%"


def scorecard(rec: dict) -> str:
    """The round in plain words."""
    g = tm.GROUP_WORDS.get(rec["group"], rec["group"])
    d = rec["data"]
    lines = [f"# Taste network, {g}: round {rec['round']} ({rec['date']})", "",
             f"Learnt from {d['videos']} {g} by {d['creators']} creators; tested only on creators it never "
             f"saw. 50% is a coin toss.", "",
             "| Does it put… | Network | Today's model | Today's model, all signals | Pairs | Since last round |",
             "| --- | --- | --- | --- | --- | --- |"]
    ch = rec.get("change") or {}
    for t in ("broken", "unseen_damage") + TASKS[1:]:
        s = (rec.get("scores") or {}).get(t)
        if not s:
            continue
        rng = f" ({_p(s.get('low'))}–{_p(s.get('high'))})" if s.get("low") is not None else ""
        c = ch.get(t)
        lines.append(f"| {TASK_SAYS[t]} | **{_p(s['net'])}**{rng} | {_p(s.get('today'))} | "
                     f"{_p(s.get('linear_all'))} | {s['pairs']} | "
                     f"{'–' if c is None else f'{100 * c:+.0f} points'} |")
    missing = [t for t in TASKS if t not in (rec.get("scores") or {})]
    if missing:
        lines += ["", "Not scored yet (no data or too few pairs): " + "; ".join(TASK_SAYS[t] for t in missing) + "."]
    lines += ["", f"Settings: {rec['settings'].get('shot_units')} + {rec['settings'].get('video_units')} units, "
              f"{rec['settings'].get('epochs')} epochs, learning rate {rec['settings'].get('learning_rate')}, "
              f"{rec['settings'].get('seeds')} networks averaged" + (" (quick round: 1 network, fewer epochs)"
                                                                    if rec.get("quick") else "")
              + f"; took {rec.get('time_s')} s."]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# command line
# --------------------------------------------------------------------------

def _load_all():
    descs = tm._read_descriptions(tm.DESCRIPTIONS)
    rows = tm._csv_rows()
    in_csv = {r["id"]: r for r in rows}
    for d in descs:
        d["group"] = d.get("group") or (in_csv.get(d["id"]) or {}).get("group") or tm.GROUP_OF_ID.get(d["id"][:1])
    return descs, rows


def train_group(group: str, quick: bool = False, seed: int = 0, log=print, write: bool = True) -> dict | None:
    cfg = settings()
    descs, rows = _load_all()
    D = gather(group, descs, rows, seed=seed)
    if sum(D.real) < tm.MIN_VIDEOS:
        log(f"{group}: {sum(D.real)} real edits, too few (needs {tm.MIN_VIDEOS})")
        return None
    log(f"{group}: {sum(D.real)} videos, pairs " + ", ".join(f"{k} {v}" for k, v in D.counts().items()))
    card, kept = run_round(D, cfg, seed=seed, quick=quick, log=log)
    if not write:
        return card
    judge = Judge(group, kept["params"], kept["mu"], kept["sd"], kept["base"], kept["max_shots"],
                  report={k: v for k, v in card.items() if not k.startswith("_")}, date=time.strftime("%Y-%m-%d"),
                  pca=kept["pca"], typ=kept.get("typ"))
    save(judge)
    rec = write_round(group, card, D, cfg, quick)
    log(scorecard(rec))
    return rec


def compare(group: str, task: str = "teacher", quick: bool = False, seed: int = 0, log=print) -> str:
    """The same round twice, on the same folds: once only tested on `task`'s
    pairs, once learning from them too. Whether a signal helps is whether
    the other columns move on creators the network never saw. Nothing is
    saved."""
    cfg = settings()
    descs, rows = _load_all()
    D = gather(group, descs, rows, seed=seed)
    g = tm.GROUP_WORDS.get(group, group)
    if not D.pairs.get(task):
        return f"{g.capitalize()}: no {task} pairs yet."
    log(f"{group}: without {task}")
    off, _ = run_round(D, cfg, seed=seed, quick=quick, log=log, test_only=(task,), final=False)
    log(f"{group}: with {task}")
    on, _ = run_round(D, cfg, seed=seed, quick=quick, log=log, final=False)
    lines = [f"# {g.capitalize()}: learning from {TASK_SAYS[task]}", "",
             f"{len(D.pairs[task])} {task} pairs. Tested only on creators the network never saw; 50% is a coin toss.", "",
             "| Does it put… | Without | With | Change | Pairs |", "| --- | --- | --- | --- | --- |"]
    for t in ("broken", "unseen_damage") + TASKS[1:]:
        a, b = off.get(t), on.get(t)
        if not a and not b:
            continue
        ch = "–" if not (a and b) else f"{100 * (b['net'] - a['net']):+.0f} points"
        lines.append(f"| {TASK_SAYS[t]} | {_p(a and a['net'])} | **{_p(b and b['net'])}** | {ch} | {(b or a)['pairs']} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m taste.net", description="The taste network: train, score, rounds.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train", help="a training round on taste/descriptions")
    t.add_argument("--group", choices=["long", "short", "all"], default="all")
    t.add_argument("--quick", action="store_true", help="one network, fewer epochs, no unseen-damage test")
    t.add_argument("--seed", type=int, default=0)
    s = sub.add_parser("score", help="score one description")
    s.add_argument("desc")
    s.add_argument("--group", choices=list(tm.GROUPS))
    r = sub.add_parser("rounds", help="every round's scorecard, oldest first")
    r.add_argument("--group", choices=list(tm.GROUPS) + ["all"], default="all")
    c = sub.add_parser("compare", help="a round with and without one signal (default: the teacher's lessons)")
    c.add_argument("task", nargs="?", default="teacher", choices=list(TASKS[1:]))
    c.add_argument("--group", choices=["long", "short", "all"], default="all")
    c.add_argument("--quick", action="store_true")
    c.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    if a.cmd == "compare":
        for g in (tm.GROUPS if a.group == "all" else (a.group,)):
            print(compare(g, a.task, quick=a.quick, seed=a.seed))
        return 0
    if a.cmd == "score":
        desc = json.loads(Path(a.desc).read_text())
        group = a.group or desc.get("group") or tm.GROUP_OF_ID.get(str(desc.get("id") or "")[:1]) or "short"
        j = load(group)
        if j is None:
            print(f"no {group} network yet: python -m taste.net train --group {group}")
            return 1
        print(f"{j.score(desc):+.3f}  ({tm.GROUP_WORDS[group]} network of {j.date})")
        return 0
    groups = tm.GROUPS if a.group == "all" else (a.group,)
    if a.cmd == "rounds":
        for g in groups:
            for rec in rounds(g):
                print(scorecard(rec))
        return 0
    done = 0
    for g in groups:
        if train_group(g, quick=a.quick, seed=a.seed):
            done += 1
    return 0 if done else 1


if __name__ == "__main__":
    raise SystemExit(main())
