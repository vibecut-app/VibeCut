"""Which song fits which footage, learnt from pros' own vlogs.

Why this exists (2026-12-02, sarah: "do we have a model to smartly choose
music", then "build everything"): Make's song pick is rules
(remix.rank_from: tempo near what the pace asks, the energy's shape, the
catalogue's mood words, a filled sound) plus a small lean from the look and
the creator's own swaps (songs.lean_for). Nothing in it has seen which
kind of music editors actually put under which kind of footage.

The method is the one taste/cuts.py uses for cut points: every pro vlog is
a decision. Its footage (how long the shots are held, how much moves, how
much is talk, faces, laughter, outdoors) chose its music (tempo, where the
sound's weight sits, how filled it is, how much it swells); the music of
the *other* creators' vlogs are the songs it could have had instead. A
conditional logit over footage x music pairs is trained to rank the real
song first, and tested leave-one-creator-out against the rule (tempo
closeness to what the footage's pace asks, as rank_from scores it) and
chance. Only when it beats the rule on creators it never saw, with the
bootstrap's low end above zero, over enough creators, is it `trusted`; then
Make adds its opinion to each candidate's score (`lean`, at most
`MODEL_W`), it never replaces the rules (a track still needs a steady beat
and the length).

What a pro's music is: the seconds Apple's sound classifier hears music
and no voice in (the Mac's vibesound, as describe.py reads a video), read
with VibeCut's own track reader (cutgrammar.music: tempo on the longest
such run, brightness, how filled, the energy's spread). It is read from
the finished mix, so room tone and footage sound are in it: a first
measure, not the stem. Footage side: the same numbers a pro vlog's
description has (taste/descriptions) and that Make can read off its plan
(`footage_of`), so what is learnt from a pro can be asked of a shoot.

A second, personal layer learns from the creator's own swaps in the Music
panel: each swap is one step of the same logit with the songs offered as
the candidates (`learn_pick`), kept in $VIBECUT_CACHE/music-fit.json, and
acts only after `MIN_PICKS` swaps, at most `MINE_W`.

Records (taste/music/<id>.json, written by `taste.collect --only music`
on sarah's Mac from the vlogs already measured): numbers only. No sound
is kept.

    python -m taste.musicfit train    # leave-one-creator-out against the rule

Every constant here is a prior.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import threading
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
OUT = HERE / "music"
WIDE = HERE / "music-wide"   # vlogs found by search for the chooser alone: music + footage numbers in one record
DESC = HERE / "descriptions"
MODEL = HERE / "model" / "music.json"
REPORT = HERE / "model" / "music-report.md"
VERSION = 1

MUSIC_ON = 0.5        # a second has music at this confidence (describe.MUSIC_ON)
VOICE_OFF = 0.2       # ... and no voice above this
MIN_MUSIC_S = 20      # under this many music-only seconds the vlog says nothing about its song
MIN_RUN_S = 12        # the tempo is read on the longest unbroken run, at least this long
CANDS = 30            # other creators' songs each vlog is ranked against
L2 = 2.0
BOOT = 2000
MIN_CREATORS = 8
MIN_VLOGS = 40
MODEL_W = 0.15        # the most the trusted model adds to a song's score (rank_from scores are 0..1)
MINE_W = 0.08         # the most the creator's own layer adds
MIN_PICKS = 3
PICK_STEP = 0.5       # learning rate of one swap

FOOT = ("shot_s", "motion", "voice", "face", "laugh", "outdoor", "short")
MUS = ("bpm", "bright", "filled", "swell")
NW = len(MUS) * (2 + len(FOOT))   # weights: music, music², footage x music
PACE_MID = {"fast": 125.0, "balanced": 103.0, "calm": 80.0}   # sqrt of bed.PACE_BPM's ends


def _r(x, nd: int = 3):
    return None if x is None else round(float(x), nd)


# --------------------------------------------------------------------------
# readings
# --------------------------------------------------------------------------

def music_numbers(audio: np.ndarray, sr: int = 16000) -> dict:
    """A stretch of music -> the numbers both sides share. Tempo needs a
    steady pulse (None otherwise, as for any track)."""
    from cutgrammar import media, music as mu
    a = np.asarray(audio, dtype=np.float32)
    m = media.Media(path="", fps=0.0, duration=len(a) / sr, width=0, height=0, creation_time=None,
                    location=None, frames=np.zeros((0, media.FRAME_H, media.FRAME_W, 3), dtype=np.uint8),
                    audio=a, meta={})
    bpm, _ = mu.estimate_bpm(m)
    e = mu.energy_curve(m)
    return {"bpm": _r(bpm, 1), "bright": _r(mu.brightness(m), 1), "filled": _r(mu.filled(a)),
            "swell": _r(float(np.std(e)) if e.size else None)}


def track_numbers(t) -> dict:
    """A candidate track (music.Track) as the same numbers."""
    from web.backend import remix
    e = np.asarray(getattr(t, "energy", None) if getattr(t, "energy", None) is not None else [], dtype=np.float32)
    try:
        filled = remix.continuity(t.path)
    except Exception:  # noqa: BLE001 -- an unreadable file has no reading
        filled = None
    return {"bpm": _r(t.bpm, 1) if t.bpm else None, "bright": _r((t.meta or {}).get("bright"), 1),
            "filled": _r(filled), "swell": _r(float(np.std(e))) if e.size else None}


def runs(mask: list[bool]) -> list[tuple[int, int]]:
    out, a = [], None
    for i, on in enumerate(list(mask) + [False]):
        if on and a is None:
            a = i
        elif not on and a is not None:
            out.append((a, i))
            a = None
    return out


def read_video(path: str, *, id: str, group: str, creator: str, limit_s: float | None = None,
               log=print, per: dict | None = None, audio: np.ndarray | None = None) -> dict:
    """One finished vlog -> its music record. `per` / `audio` stand in for
    the Mac's classifier and the decode in tests."""
    from cutgrammar import media
    if audio is None:
        m = media.load_audio(path)
        audio = m.audio[: int(limit_s * media.AUDIO_SR)] if limit_s else m.audio
    sr = 16000
    n = max(1, math.ceil(len(audio) / sr))
    if per is None:
        from web.backend import sound
        from . import describe
        sbin = sound.ensure_built()
        per = describe._read_sound(sound, sbin, path, limit_s, n) if sbin is not None else None
    rec = {"v": VERSION, "id": id, "group": group, "creator": creator, "seconds": n,
           "have": ["sound"] if per else [], "on": None, "music_s": 0}
    if not per or not per.get("music"):
        log(f"{id}: no sound classifier here: its music isn't read")
        return rec
    mus, voice = per["music"], per.get("voice") or [0.0] * n
    only = [(mus[k] or 0) >= MUSIC_ON and (voice[k] or 0) <= VOICE_OFF for k in range(min(n, len(mus)))]
    rec["on"] = _r(np.mean([(x or 0) >= MUSIC_ON for x in mus]))
    rec["music_s"] = int(sum(only))
    if rec["music_s"] < MIN_MUSIC_S:
        log(f"{id}: {rec['music_s']} s of music on its own: too little to read its song")
        return rec
    pieces = [audio[a * sr:b * sr] for a, b in runs(only)]
    whole = music_numbers(np.concatenate(pieces), sr)
    longest = max(runs(only), key=lambda r: r[1] - r[0])
    if longest[1] - longest[0] >= MIN_RUN_S:
        whole["bpm"] = music_numbers(audio[longest[0] * sr:longest[1] * sr], sr)["bpm"]
    else:
        whole["bpm"] = None
    rec["music"] = whole
    log(f"{id}: {rec['music_s']} s of music read: " + ", ".join(f"{k} {v}" for k, v in whole.items()))
    return rec


def save(rec: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, separators=(",", ":")))


def load_records(folder: Path | None = None) -> list[dict]:
    folder = folder or OUT
    out = []
    for f in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            r = json.loads(f.read_text())
        except ValueError:
            continue
        if r.get("v") == VERSION and r.get("music"):
            out.append(r)
    return out


# --------------------------------------------------------------------------
# the footage side
# --------------------------------------------------------------------------

def _mean(xs) -> float | None:
    xs = [float(x) for x in xs if x is not None]
    return float(np.mean(xs)) if xs else None


def footage_from_desc(desc: dict) -> dict:
    """A pro vlog's description (taste/descriptions) -> its footage numbers."""
    sh = desc.get("shots") or []
    return footage_from_shots([{"d": s.get("d"), "motion": s.get("motion"), "voice": s.get("voice"),
                                "face": s.get("face"), "laugh": s.get("laugh"), "labels": s.get("labels")}
                               for s in sh], short=desc.get("group") == "short")


def footage_from_shots(shots: list[dict], short: bool) -> dict:
    ds = [s["d"] for s in shots if s.get("d")]
    w = [float(s.get("d") or 0) for s in shots]

    def wmean(key):
        pairs = [(float(s[key]), wi) for s, wi in zip(shots, w) if s.get(key) is not None and wi > 0]
        return sum(x * wi for x, wi in pairs) / sum(wi for _, wi in pairs) if pairs else None

    out = [s for s in shots if s.get("labels")]
    return {"shot_s": _r(np.median(ds)) if ds else None, "motion": _r(wmean("motion")),
            "voice": _r(wmean("voice")), "face": _r(wmean("face")), "laugh": _r(wmean("laugh")),
            "outdoor": _r(np.mean(["outdoor" in s["labels"] for s in out])) if out else None,
            "short": 1.0 if short else 0.0}


def footage_of(plan, clips: dict, short: bool) -> dict:
    """What Make knows of its footage once the plan is picked, read as a pro
    vlog's description reads its shots (describe.from_board's own helpers)."""
    from . import describe
    shots = []
    for p in plan.picks:
        c = clips.get(p.shot.clip_id) or {}
        a, b = float(p.start), float(p.end)
        snd = c.get("sound") or {}
        face, _, _ = describe.face_reading(c.get("faces"), a, b)
        labels, _ = describe._labels_of(p.shot.id, c, None)
        shots.append({"d": b - a, "motion": describe.span_mean((c.get("signals") or {}).get("motion"), a, b),
                      "voice": describe.span_mean(snd.get("voice"), a, b), "face": face,
                      "laugh": describe.span_mean(snd.get("laughter"), a, b), "labels": labels})
    return footage_from_shots(shots, short)


# --------------------------------------------------------------------------
# the model
# --------------------------------------------------------------------------

def _fvec(f: dict) -> np.ndarray:
    x = []
    for k in FOOT:
        v = f.get(k)
        if v is None:
            x.append(np.nan)
        elif k == "shot_s":
            x.append(math.log(max(0.2, float(v))))
        elif k == "motion":
            x.append(math.log1p(max(0.0, float(v))))
        else:
            x.append(float(v))
    return np.asarray(x, dtype=float)


def _mvec(m: dict) -> np.ndarray:
    x = []
    for k in MUS:
        v = m.get(k)
        if v is None:
            x.append(np.nan)
        elif k == "bpm":
            # felt tempo: half / double time folded into 70..140
            b = float(v)
            while b > 140:
                b /= 2
            while b < 70:
                b *= 2
            x.append(math.log2(b))
        elif k == "bright":
            x.append(math.log2(max(50.0, float(v))))
        else:
            x.append(float(v))
    return np.asarray(x, dtype=float)


def _phi(fz: np.ndarray, mz: np.ndarray) -> np.ndarray:
    """Music main effects, their squares and every footage x music product.
    The squares let a match be a *peak* (this tempo for these shots, not
    "the quicker the better"): w·m² < 0 with w·f·m > 0 is a hump whose top
    moves with the footage."""
    return np.concatenate([mz, mz ** 2, np.outer(fz, mz).ravel()])


def _z(x: np.ndarray, mu: np.ndarray, sd: np.ndarray) -> np.ndarray:
    z = (x - mu) / sd
    return np.where(np.isnan(z), 0.0, z)       # an unread number counts as the usual one


def _stats(rows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mu = np.nanmean(rows, axis=0)
    sd = np.nanstd(rows, axis=0)
    mu = np.where(np.isnan(mu), 0.0, mu)
    sd = np.where((np.isnan(sd)) | (sd < 1e-9), 1.0, sd)
    return mu, sd


def _newton(data: list[tuple[np.ndarray, int]], l2: float, iters: int = 40) -> np.ndarray:
    d = data[0][0].shape[1]
    w = np.zeros(d)
    for _ in range(iters):
        g, H = l2 * w, l2 * np.eye(d)
        for X, y in data:
            s = X @ w
            p = np.exp(s - s.max())
            p /= p.sum()
            xb = p @ X
            g += xb - X[y]
            H += (X.T * p) @ X - np.outer(xb, xb)
        step = np.linalg.solve(H, g)
        w -= step
        if np.abs(step).max() < 1e-7:
            break
    return w


def pairs(folder: Path | None = None, desc: Path | None = None) -> list[dict]:
    """Every vlog with both a music record and a description: {id, creator,
    group, f (footage numbers), m (music numbers)}."""
    out = []
    for r in load_records(folder):
        p = (desc or DESC) / f"{r['id']}.json"
        try:
            d = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        out.append({"id": r["id"], "creator": r.get("creator") or r["id"], "group": r.get("group"),
                    "f": footage_from_desc(d), "m": r["music"]})
    if folder is None:
        # the searched vlogs carry their own footage numbers (no description is kept for them)
        seen = {v["id"] for v in out}
        for r in load_records(WIDE):
            if r.get("f") and r["id"] not in seen:
                out.append({"id": r["id"], "creator": r.get("creator") or r["id"], "group": r.get("group"),
                            "f": r["f"], "m": r["music"]})
    return out


def _groups(train: list[dict], test: list[dict], rng: random.Random, fs, ms) -> list[tuple[np.ndarray, int, dict]]:
    """Each test vlog against up to CANDS songs of other creators' vlogs in `train`."""
    out = []
    for v in test:
        others = [o for o in train if o["creator"] != v["creator"]]
        if len(others) < 3:
            continue
        others = rng.sample(others, min(CANDS, len(others)))
        cands = [v] + others
        fz = _z(_fvec(v["f"]), *fs)
        X = np.vstack([_phi(fz, _z(_mvec(c["m"]), *ms)) for c in cands])
        out.append((X, 0, {"v": v, "cands": cands}))
    return out


def fit(vlogs: list[dict], l2: float = L2, seed: int = 0) -> dict:
    fs = _stats(np.vstack([_fvec(v["f"]) for v in vlogs]))
    ms = _stats(np.vstack([_mvec(v["m"]) for v in vlogs]))
    rng = random.Random(seed)
    data = [(X, y) for X, y, _ in _groups(vlogs, vlogs, rng, fs, ms)]
    w = _newton(data, l2) if data else np.zeros(NW)
    return {"v": VERSION, "foot": list(FOOT), "mus": list(MUS), "f_mean": fs[0].tolist(), "f_std": fs[1].tolist(),
            "m_mean": ms[0].tolist(), "m_std": ms[1].tolist(), "w": w.tolist()}


def score(model: dict, f: dict, m: dict) -> float:
    fs = (np.asarray(model["f_mean"]), np.asarray(model["f_std"]))
    ms = (np.asarray(model["m_mean"]), np.asarray(model["m_std"]))
    return float(_phi(_z(_fvec(f), *fs), _z(_mvec(m), *ms)) @ np.asarray(model["w"]))


def pace_of(f: dict) -> str:
    """The pace the rules would read off these shots (tempo.read's spirit:
    quick footage asks for a quick song)."""
    s = f.get("shot_s") or 2.5
    return "fast" if s < 1.5 else "balanced" if s < 3.5 else "calm"


def rule_score(f: dict, m: dict) -> float:
    """remix.rank_from's tempo term against the pace's middle; a song with
    no tempo read is neither near nor far."""
    if not m.get("bpm"):
        return 0.5
    return float(np.clip(1 - abs(np.log2(float(m["bpm"]) / PACE_MID[pace_of(f)])) / 0.5, 0, 1))


def _rank(scores: list[float]) -> float:
    """Share of the other candidates the true one (index 0) beats; ties half."""
    s0, rest = scores[0], scores[1:]
    return float(np.mean([1.0 if s0 > x else 0.5 if s0 == x else 0.0 for x in rest]))


def evaluate(vlogs: list[dict], seed: int = 0) -> dict:
    creators = sorted({v["creator"] for v in vlogs})
    rows = []
    for c in creators:
        train = [v for v in vlogs if v["creator"] != c]
        test = [v for v in vlogs if v["creator"] == c]
        if len(train) < 5:
            continue
        mdl = fit(train, seed=seed)
        rng = random.Random(seed + hash(c) % 1000)
        fs = (np.asarray(mdl["f_mean"]), np.asarray(mdl["f_std"]))
        ms = (np.asarray(mdl["m_mean"]), np.asarray(mdl["m_std"]))
        for X, _, info in _groups(train + test, test, rng, fs, ms):
            v, cands = info["v"], info["cands"]
            rows.append({"creator": c, "model": _rank(list(X @ np.asarray(mdl["w"]))),
                         "rule": _rank([rule_score(v["f"], x["m"]) for x in cands])})
    if not rows:
        return {"vlogs": 0, "creators": 0}
    by: dict[str, list[float]] = {}
    for r in rows:
        by.setdefault(r["creator"], []).append(r["model"] - r["rule"])
    names = sorted(by)
    rng = random.Random(seed)
    diffs = []
    for _ in range(BOOT if len(names) > 1 else 0):
        pick = [by[rng.choice(names)] for _ in names]
        diffs.append(sum(map(sum, pick)) / sum(map(len, pick)))
    return {"vlogs": len(rows), "creators": len(names),
            "model": _r(np.mean([r["model"] for r in rows]), 4), "rule": _r(np.mean([r["rule"] for r in rows]), 4),
            "chance": 0.5, "gain": _r(np.mean([r["model"] - r["rule"] for r in rows]), 4),
            "gain_low": _r(np.percentile(diffs, 2.5), 4) if diffs else None,
            "gain_high": _r(np.percentile(diffs, 97.5), 4) if diffs else None}


def wins(rep: dict) -> bool:
    return bool(rep.get("vlogs", 0) >= MIN_VLOGS and rep.get("creators", 0) >= MIN_CREATORS
                and rep.get("gain_low") is not None and rep["gain_low"] > 0 and rep.get("model", 0) > 0.5)


def describe_report(model: dict) -> str:
    rep = model["report"]
    if not rep.get("vlogs"):
        return f"# Which song fits which footage ({model.get('trained')})\n\nNothing to test yet.\n"
    pct = lambda x: "-" if x is None else f"{100 * x:.1f}%"   # noqa: E731
    return "\n".join([
        f"# Which song fits which footage ({model.get('trained')})", "",
        f"{rep['vlogs']} vlogs, {rep['creators']} creators; each vlog's own song ranked against up to {CANDS} "
        "songs from other creators' vlogs by a model that never saw its creator. Score = the share of those "
        "songs the real one beats (50% = no idea).", "",
        "| who picks | score |", "| --- | --- |",
        f"| the model | {pct(rep['model'])} |", f"| the rule (tempo for the pace) | {pct(rep['rule'])} |",
        "| chance | 50.0% |", "",
        f"Model minus rule: {pct(rep['gain'])} (95% over creators: {pct(rep.get('gain_low'))} to "
        f"{pct(rep.get('gain_high'))}).", "",
        ("**Trusted**: Make adds its opinion to each song's score (at most "
         f"{MODEL_W})." if model.get("trusted") else
         f"**Not trusted** (needs {MIN_VLOGS}+ vlogs, {MIN_CREATORS}+ creators and a gain whose low end is "
         "above zero): Make keeps the rules."), ""])


def train(folder: Path | None = None, model_path: Path | None = None, report_path: Path | None = None,
          desc: Path | None = None, log=print) -> dict | None:
    vlogs = pairs(folder, desc)      # no folder given: the taste set and the searched vlogs together
    folder, model_path, report_path = folder or OUT, model_path or MODEL, report_path or REPORT
    if not vlogs:
        log(f"no music records with descriptions in {folder}: run `python -m taste.collect --only music` on the Mac first")
        return None
    rep = evaluate(vlogs)
    model = fit(vlogs)
    model.update(trained=time.strftime("%Y-%m-%d"), report=rep, trusted=wins(rep), vlogs=len(vlogs))
    model_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.write_text(json.dumps(model, indent=1))
    text = describe_report(model)
    report_path.write_text(text)
    log(text)
    _cache.clear()
    return model


_cache: dict = {}


def load(path: Path | None = None) -> dict | None:
    path = path or MODEL
    key = str(path)
    try:
        st = path.stat().st_mtime
    except OSError:
        return None
    if key in _cache and _cache[key][0] == st:
        return _cache[key][1]
    try:
        m = json.loads(path.read_text())
    except ValueError:
        return None
    m = m if m.get("v") == VERSION else None
    _cache[key] = (st, m)
    return m


def trusted(path: Path | None = None) -> bool:
    m = load(path)
    return bool(m and m.get("trusted"))


# --------------------------------------------------------------------------
# the creator's own layer
# --------------------------------------------------------------------------

LOCK = threading.Lock()


def _mine_path() -> Path:
    root = Path(os.environ.get("VIBECUT_CACHE", str(Path.home() / ".cache" / "vibecut")))
    return root / "music-fit.json"


def mine() -> dict:
    try:
        d = json.loads(_mine_path().read_text())
        if d.get("v") == VERSION:
            return d
    except (OSError, ValueError):
        pass
    return {"v": VERSION, "w": [0.0] * NW, "picks": 0}


def _base_stats(model: dict | None):
    if model:
        return ((np.asarray(model["f_mean"]), np.asarray(model["f_std"])),
                (np.asarray(model["m_mean"]), np.asarray(model["m_std"])))
    # no pros' model yet: rough middles so the creator's layer can still learn
    return ((np.asarray([math.log(2.5), math.log1p(15), 0.2, 0.4, 0.02, 0.5, 0.5]), np.asarray([0.6, 0.8, 0.2, 0.3, 0.05, 0.4, 0.5])),
            (np.asarray([math.log2(100), math.log2(1500), 0.9, 0.25]), np.asarray([0.4, 0.7, 0.08, 0.1])))


def learn_pick(footage: dict | None, chosen, offered: list, path: Path | None = None) -> bool:
    """The creator swapped to `chosen` out of `offered` (music.Track) under
    footage like `footage`: one gradient step of the same logit."""
    if not footage or chosen is None:
        return False
    cands = [chosen] + [t for t in offered if t.id != chosen.id]
    if len(cands) < 2:
        return False
    fs, ms = _base_stats(load())
    fz = _z(_fvec(footage), *fs)
    X = np.vstack([_phi(fz, _z(_mvec(track_numbers(t)), *ms)) for t in cands])
    with LOCK:
        d = mine()
        w = np.asarray(d["w"], dtype=float)
        s = X @ w
        p = np.exp(s - s.max())
        p /= p.sum()
        w -= PICK_STEP * (p @ X - X[0])
        d.update(w=w.tolist(), picks=int(d.get("picks", 0)) + 1, at=time.time())
        f = path or _mine_path()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(d))
    return True


def lean(footage: dict | None, pool: list | None = None, model: dict | None = None, own: dict | None = None):
    """lean(track) -> what the trusted pros' model and the creator's own
    layer add to a song's score for this footage, or None when neither
    acts. Scores are spread over the pool (z) and squashed, so the model
    can move a song by at most MODEL_W (+ MINE_W)."""
    if not footage:
        return None
    mdl = model if model is not None else load()
    use_model = bool(mdl and mdl.get("trusted"))
    own = own if own is not None else mine()
    use_own = int(own.get("picks", 0)) >= MIN_PICKS
    if not (use_model or use_own):
        return None
    fs, ms = _base_stats(mdl)
    fz = _z(_fvec(footage), *fs)
    cache: dict[str, tuple[float, float]] = {}

    def raw(t) -> tuple[float, float]:
        if t.id not in cache:
            ph = _phi(fz, _z(_mvec(track_numbers(t)), *ms))
            cache[t.id] = (float(ph @ np.asarray(mdl["w"])) if use_model else 0.0,
                           float(ph @ np.asarray(own["w"])) if use_own else 0.0)
        return cache[t.id]

    spread = {"m": (0.0, 1.0), "o": (0.0, 1.0)}
    if pool:
        vals = [raw(t) for t in pool if getattr(t, "bpm", None)]
        if len(vals) >= 2:
            a = np.asarray(vals)
            spread = {"m": (float(a[:, 0].mean()), float(a[:, 0].std() or 1.0)),
                      "o": (float(a[:, 1].mean()), float(a[:, 1].std() or 1.0))}

    def f(t) -> float:
        m_, o_ = raw(t)
        x = 0.0
        if use_model:
            x += MODEL_W * math.tanh((m_ - spread["m"][0]) / spread["m"][1] / 2)
        if use_own:
            x += MINE_W * math.tanh((o_ - spread["o"][0]) / spread["o"][1] / 2)
        return x

    return f


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=["train", "report"])
    a = ap.parse_args(argv)
    if a.cmd == "train":
        train()
    else:
        m = load()
        print(describe_report(m) if m else "no model yet: python -m taste.musicfit train")


if __name__ == "__main__":
    main()
