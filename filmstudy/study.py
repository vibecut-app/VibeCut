"""A film studied end to end: one read, every measurement, the files a person uses.

    python -m filmstudy run <slug> [--file path] [--limit seconds]

writes, into the private study folder (never the repository):

    <root>/<slug>/study/analysis.json   everything, with per-frame curves
    <root>/<slug>/study/sheets/*.jpg    contact sheets around every cut
    <root>/<slug>/study/viewer.html     the interactive viewer (viewer.py)

and, into the repository, numbers and words only:

    design/research/reference-films/<slug>/reference.json
    design/research/reference-films/<slug>/breakdown.md

A study says what it was able to read. A film that is only partly on the
machine is studied as far as it goes, and `film.read` / `film.missing`
say exactly how far; a reader that could not run (no Mac, no sound track)
is listed under `not_read`, never silently left out.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np

from cutgrammar import flow as cg_flow
from cutgrammar import shots as cg_shots
from cutgrammar import style as cg_style

from . import cuts as cuts_mod
from . import hear, lines, motifs, pairs, read, rhythm, sheets, techniques
from . import sound as snd_mod
from .films import FILMS

VERSION = 1
REPO = Path(__file__).resolve().parent.parent
EYE_W = 384            # pictures handed to the saliency reader
SHEET_W = 224
SHEET_SIDE = 4         # frames shown either side of a cut

EVIDENCE = {
    "motion": "measured on every frame at the film's own frame rate (256 pixels across)",
    "still": "measured on single frames",
    "audio": "measured on the sound track (never listened to)",
    "apple vision": "Apple's on-device attention model: a model's opinion, not a measurement",
    "apple sound": "Apple's on-device sound classifier: a model's opinion, not a measurement",
    "viewed": "a person or the analyst looked at the film's own frames on a contact sheet",
}


def root() -> Path:
    return Path(os.environ.get("VIBECUT_REFERENCE_DIR") or REPO / "out" / "reference-films")


def _f(x, nd=3):
    return None if x is None else round(float(x), nd)


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    return o


def speed_change(fl: cg_flow.Flow, shot, tex: dict, fps: float) -> dict | None:
    if tex["kind"] != "live" or shot.frames < 18:
        return None
    a, b = shot.start + 1, shot.end
    if float(np.median(fl.conf[a:b])) < 0.5:
        return None
    s = np.hypot(fl.tx[a:b], fl.ty[a:b]) / fl.width * fps + np.abs(fl.zoom[a:b]) * fps
    third = len(s) // 3
    early, late = float(np.median(s[:third])), float(np.median(s[-third:]))
    lo, hi = min(early, late), max(early, late)
    if hi < 0.15:
        return None
    ratio = hi / max(lo, 0.03)
    if ratio < techniques.LIMITS["ramp_ratio"]:
        return None
    return {"ratio": round(ratio, 1), "faster": "late" if late > early else "early",
            "early": round(early, 3), "late": round(late, 3)}


STOP_MOTION_FILM = 0.6   # share of the running time in stop motion above which the film is not read as shots [prior]

def run(slug: str, path: str, limit_s: float | None = None, notes: list[dict] | None = None,
        verbose: bool = True) -> dict:
    t0 = time.time()
    say = print if verbose else (lambda *a, **k: None)
    film = read.load(path, verbose=verbose, limit_s=limit_s)
    fps = film.fps
    say(f"  {film.n} frames, {film.n / fps:.1f} s; flow...")
    fl = cg_flow.measure(film.grey)
    reading = cuts_mod.read(film.frames, film.grey, fl)
    shots, strobes = cuts_mod.detect(reading, film.grey, fps)
    tex = [cuts_mod.texture(reading, s) for s in shots]
    say(f"  {len(shots)} shots; sound...")

    not_read: list[dict] = []
    snd = snd_mod.measure(film.audio, read.SR) if film.audio.size else None
    if snd is None:
        not_read.append({"what": "sound", "why": "the file has no sound track"})
    heard = hear.sounds(path) if snd is not None else None
    if snd is not None and heard is None:
        not_read.append({"what": "what is heard (names)", "why": "Apple's sound classifier is not available here"})

    # soft joins, by cutgrammar's own reader, on the same frames at its size
    cg_list = [cg_shots.Shot(s.index, s.start, s.end, s.start_t, s.end_t) for s in shots]
    soft = [x for x in cg_style.transitions(film.media, cg_list) if x["kind"] != "cut"]

    # pictures for the saliency reader: both sides of every cut and each shot's middle
    want = set()
    for s in shots:
        want.add((s.start + s.end) // 2)
        if s.index:
            want.update(pairs.clean(shots[s.index - 1], s))
    say(f"  {len(want)} frames for the eye...")
    pics = sheets.grab(path, sorted(want), film.rate, EYE_W)
    eyes = hear.eyes(pics)
    if eyes is None:
        not_read.append({"what": "where the eye goes", "why": "Apple's saliency reader is not available here"})
    del pics

    strong_at = None
    if snd is not None and snd.onsets:
        strong_at = float(np.percentile([o["strength"] for o in snd.onsets], 67))

    # ---- shots
    shot_rows = []
    loc = rhythm.local(shots)
    for s, tx in zip(shots, tex):
        mid = (s.start + s.end) // 2
        whole = cg_flow.camera(fl, s.start + 1, s.end, fps)
        row = {
            "index": s.index, "start": s.start, "end": s.end, "frames": s.frames,
            "t": round(s.start_t, 3), "end_t": round(s.end_t, 3), "seconds": round(s.duration, 3),
            "time": tx, "camera": whole,
            "camera_head": cg_flow.camera(fl, s.start + 1, min(s.end, s.start + 1 + pairs.EDGE), fps),
            "camera_tail": cg_flow.camera(fl, max(s.start + 1, s.end - pairs.EDGE), s.end, fps),
            "local_motion": _f(np.median(fl.local[s.start + 1:s.end].max(axis=(1, 2))) / fl.width * fps) if s.frames > 1 else 0.0,
            "composition": lines.describe(film.grey[mid]),
            "eye": ({k: eyes[mid][k] for k in ("x", "y", "spread")} if eyes and mid in eyes else None),
            "pace": loc[s.index],
            "speed_change": speed_change(fl, s, tx, fps),
            "brightness": _f(reading.bright[s.start:s.end].mean(), 1),
            "accent": motifs.accent(film.frames[mid]),
        }
        if snd is not None:
            row["heard"] = hear.named(heard, s.start_t, max(s.end_t, s.start_t + 0.5))
            row["music"] = hear.music_share(heard, s.start_t, max(s.end_t, s.start_t + 0.5))
            a, b = int(s.start_t / snd.hop_s), max(int(s.end_t / snd.hop_s), int(s.start_t / snd.hop_s) + 1)
            row["level_db"] = _f(np.median(snd.level[a:b]), 1) if a < len(snd.level) else None
        shot_rows.append(row)

    # ---- cuts
    cut_rows = []
    for k in range(1, len(shots)):
        c = pairs.measure(k, shots, film, fl, reading, tex, eyes, snd)
        if c.get("sound") and strong_at is not None and c["sound"].get("onset_strength") is not None:
            c["sound"]["strong"] = bool(c["sound"]["onset_strength"] >= strong_at)
        c["found_by"] = shots[k].cut_in
        found = techniques.name_cut(c, tex[k - 1], tex[k])
        near = [x for x in soft if abs(x["t"] - c["t"]) <= 0.2]
        if near:
            found.append({"id": "soft_join", "confidence": "medium", "numbers": {"kind": near[0]["kind"], "dur": near[0].get("dur")}})
        c["techniques"] = found
        c["why"] = techniques.why(found)
        cut_rows.append(c)

    # ---- how often would unrelated shots pass the same tests? Every still-frame
    # technique is asked of pairs that were never joined (the end of one shot
    # against the start of a shot that does not follow it). A technique found
    # no more often at the real cuts than there is this film's habit of
    # framing, not a choice made at the cut.
    # (the frames of a cover, where a join is made through one, are neither shot)
    end_f = {s.index: max(s.start, s.end - 1 - s.cover_out) for s in shots}
    start_f = {s.index: min(s.end - 1, s.start + s.cover_in) for s in shots}
    ends = {i: film.grey[f] for i, f in end_f.items()}
    starts = {i: film.grey[f] for i, f in start_f.items()}
    vps = {(k, i): lines.vanishing(g) for k, d in (("e", ends), ("s", starts)) for i, g in d.items()}
    syms = {(k, i): lines.symmetry(g) for k, d in (("e", ends), ("s", starts)) for i, g in d.items()}
    hists = {(k, i): cg_shots.histograms(film.frames[f:f + 1])[0]
             for s in shots for k, f, i in (("e", end_f[s.index], s.index), ("s", start_f[s.index], s.index))}
    rng = np.random.default_rng(0)
    pool = [(i, j) for i in range(len(shots)) for j in range(len(shots)) if j not in (i, i + 1)]
    picks = [pool[k] for k in rng.choice(len(pool), min(800, len(pool)), replace=False)] if pool else []
    base: dict[str, int] = {}
    for i, j in picks:
        vo, vi = vps[("e", i)], vps[("s", j)]
        eo = eyes.get(end_f[i]) if eyes else None
        ei = eyes.get(start_f[j]) if eyes else None
        pair = {"shape": lines.layout_match(ends[i], starts[j]),
                "colour": float(1.0 - np.minimum(hists[("e", i)], hists[("s", j)]).sum()),
                "eye": float(np.hypot(eo["x"] - ei["x"], eo["y"] - ei["y"])) if eo and ei else None,
                "vp": float(np.hypot(vo["x"] - vi["x"], vo["y"] - vi["y"])) if vo and vi else None,
                "sym": (syms[("e", i)], syms[("s", j)]),
                "move": ((shot_rows[i]["camera_tail"]["pan"], shot_rows[i]["camera_tail"]["tilt"]),
                         (shot_rows[j]["camera_head"]["pan"], shot_rows[j]["camera_head"]["tilt"])),
                "zoom": (shot_rows[i]["camera_tail"]["zoom"], shot_rows[j]["camera_head"]["zoom"]),
                "step": float(reading.bright[start_f[j]] - reading.bright[end_f[i]])}
        for name in techniques.passes(pair):
            base[name] = base.get(name, 0) + 1
    chance = {k: round(v / max(len(picks), 1), 3) for k, v in base.items()}

    # ---- techniques that belong to a shot or a run of shots
    shot_tech = []
    for s, tx, row in zip(shots, tex, shot_rows):
        kind = {"stepped": "stepped_time", "stop motion": "stop_motion", "still": "freeze", "flash": "flash"}.get(tx["kind"])
        if kind:
            shot_tech.append({"id": kind, "shot": s.index, "t": row["t"], "confidence": "medium" if kind != "flash" else "high",
                              "numbers": {"held": tx["held"], "cadence": tx["cadence"], "same": tx["same"], "frames": s.frames}})
        if row["speed_change"]:
            shot_tech.append({"id": "speed_change", "shot": s.index, "t": row["t"], "confidence": "low",
                              "numbers": row["speed_change"]})
    runs = rhythm.passages(shots)
    for p in runs:
        shot_tech.append({"id": p["kind"], "shot": p["first_shot"], "last_shot": p["last_shot"], "t": p["t"],
                          "confidence": "high", "numbers": {k: v for k, v in p.items() if k not in ("kind", "t")}})
    for st in strobes:
        shot_tech.append({"id": "photo_burst" if st.get("kind") == "stills" else "strobe", "frame": st["start"],
                          "t": st["t"], "confidence": "medium", "numbers": st})
    # chains of pushes
    Z = techniques.LIMITS["zoom_rate"]
    i = 0
    while i < len(shot_rows):
        z = shot_rows[i]["camera"]["zoom"]
        if abs(z) >= Z and shot_rows[i]["camera"]["conf"] >= 0.4:
            j = i
            while (j + 1 < len(shot_rows) and shot_rows[j + 1]["camera"]["zoom"] * z > 0
                   and abs(shot_rows[j + 1]["camera"]["zoom"]) >= Z and shot_rows[j + 1]["camera"]["conf"] >= 0.4):
                j += 1
            if j - i + 1 >= 3:
                shot_tech.append({"id": "push_chain", "shot": i, "last_shot": j, "t": shot_rows[i]["t"],
                                  "confidence": "medium",
                                  "numbers": {"shots": j - i + 1, "direction": "in" if z > 0 else "out",
                                              "rates": [shot_rows[m]["camera"]["zoom"] for m in range(i, j + 1)]}})
            i = j + 1
        else:
            i += 1

    # ---- counts
    count: dict[str, dict] = {}
    for c in cut_rows:
        for f in c["techniques"]:
            d = count.setdefault(f["id"], {"n": 0, "high": 0, "medium": 0, "low": 0})
            d["n"] += 1; d[f["confidence"]] += 1
    for f in shot_tech:
        d = count.setdefault(f["id"], {"n": 0, "high": 0, "medium": 0, "low": 0})
        d["n"] += 1; d[f["confidence"]] += 1

    # each count against its chance rate: a one-sided binomial test
    from math import comb
    ncuts = len(cut_rows)
    ws_hits = None
    for name in ("same_subject", "graphic_match", "eye_held", "lines_held", "symmetry_held", "smash_light",
                 "movement_carried", "movement_reversed", "push_carried"):
        if name not in count:
            continue
        p0 = max(chance.get(name, 0.0), 1.0 / max(len(picks), 1))
        k = count[name]["n"]
        tail = sum(comb(ncuts, x) * p0 ** x * (1 - p0) ** (ncuts - x) for x in range(k, ncuts + 1))
        count[name].update({"share": round(k / max(ncuts, 1), 3), "chance": round(p0, 3), "p": round(tail, 4),
                            "above_chance": bool(tail < 0.05)})
    ws = rhythm.with_sound(shots, snd, film.n / fps)
    if "cut_on_hit" in count and ws and ws.get("strong_hits"):
        h = ws["strong_hits"]
        count["cut_on_hit"].update({"share": h["share"], "chance": h["chance"], "p": h["p"],
                                    "above_chance": bool(h["p"] < 0.05)})
    # what is no more common at the cuts than between unrelated shots is the
    # film's habit, and is said as that at every cut it was found at
    for c in cut_rows:
        for f in c["techniques"]:
            if count.get(f["id"], {}).get("above_chance") is False:
                f["habit"] = True
        c["why"] = techniques.why(c["techniques"])
    # how the film frames its shots: where the eye is asked to go, shot after shot
    framing = None
    pts = np.array([[r["eye"]["x"], r["eye"]["y"]] for r in shot_rows if r["eye"]])
    if len(pts) >= 5:
        mid = np.median(pts, axis=0)
        dist = np.hypot(*(pts - mid).T)
        framing = {"eye_x": round(float(mid[0]), 3), "eye_y": round(float(mid[1]), 3),
                   "typical_distance": round(float(np.median(dist)), 3),
                   "within_tenth": round(float((dist <= 0.1).mean()), 3), "shots": int(len(pts))}
    mids = [(s.start + s.end) // 2 for s in shots]
    thread = motifs.threads([r["accent"] for r in shot_rows])
    back = motifs.returns([film.grey[m] for m in mids], [cg_shots.histograms(film.frames[m:m + 1])[0] for m in mids])
    for t in thread["threads"]:
        shot_tech.append({"id": "colour_thread", "shot": t["first_shot"], "last_shot": t["last_shot"],
                          "t": shot_rows[t["first_shot"]]["t"], "confidence": "medium" if thread["p"] < 0.05 else "low",
                          "numbers": t})
    for f in shot_tech:
        if f["id"] == "colour_thread":
            d = count.setdefault("colour_thread", {"n": 0, "high": 0, "medium": 0, "low": 0})
            d["n"] += 1; d[f["confidence"]] += 1
    kinds = [t["kind"] for t in tex]
    seconds_by_kind: dict[str, float] = {}
    for s, t in zip(shots, tex):
        seconds_by_kind[t["kind"]] = round(seconds_by_kind.get(t["kind"], 0.0) + s.duration, 2)

    info = FILMS.get(slug, {})
    whole = float(read.cg_media.probe(path)["format"].get("duration") or 0)
    study = {
        "version": VERSION,
        "film": {
            "slug": slug, "title": info.get("title"), "maker": info.get("maker"), "links": info.get("links", []),
            "fps": round(fps, 4), "rate": film.rate, "size": [film.width, film.height],
            "analysis_size": film.meta["analysis"], "bars": list(film.bars),
            "read": {"from_s": 0.0, "to_s": round(film.n / fps, 3), "frames": film.n,
                     "picture": True, "sound": snd is not None},
            "file_seconds": round(whole, 3),
        },
        "evidence": EVIDENCE,
        "not_read": not_read,
        # a film that is stop motion nearly throughout is not made of shots: what
        # is listed as a cut there is mostly a larger step of the animation, and
        # neighbouring photographs match by construction, so the counts against
        # chance say nothing about choices made at a join
        "made_of": ("stop motion" if sum(v for k, v in seconds_by_kind.items() if k == "stop motion")
                    >= STOP_MOTION_FILM * max(sum(seconds_by_kind.values()), 1e-6) else "shots"),
        "shots": shot_rows,
        "cuts": cut_rows,
        "found": shot_tech,
        "soft_joins": soft,
        "strobes": strobes,
        "counts": count,
        "time_kinds": {"sequence": kinds, "seconds": seconds_by_kind,
                       "switches": int(sum(1 for c in cut_rows if any(f["id"] == "texture_switch" for f in c["techniques"]))),
                       "clustering": rhythm.clustering(kinds)},
        "chance": {"pairs": len(picks), "rates": chance,
                   "how": "the same tests asked of the end of one shot against the start of a shot that does not follow it"},
        "rhythm": {"lengths": rhythm.lengths(shots), "equal_runs": rhythm.equal_runs(shots),
                   "passages": runs, "with_sound": ws},
        "framing": framing,
        "motifs": {"colour": thread, "returns": back},
        "taxonomy": techniques.TAXONOMY,
        "limits": techniques.LIMITS,
        "notes": notes or [],
    }
    if snd is not None:
        study["sound"] = {
            "bpm": round(float(snd.bpm), 2) if snd.bpm else None, "beats": [round(float(b), 3) for b in snd.beats],
            "beat_support": [round(float(b), 2) for b in snd.beat_support],
            "onsets": snd.onsets, "silences": snd.silences, "steps": snd.steps, "changes": snd.changes,
            "pulse": snd.pulse, "loud_db": round(snd.loud_db, 1),
            "heard": [{"t": round(w["t"], 2), "top": w["top"][:4]} for w in (heard or [])],
        }
    # per-frame curves, for the viewer only
    lev = None
    if snd is not None:
        hop = snd.hop_s
        idx = np.clip((np.arange(film.n) / fps / hop).astype(int), 0, len(snd.level) - 1)
        lev = [round(float(v), 1) for v in snd.level[idx]]
        k = max(int(1 / fps / hop), 1)
        fx = np.array([snd.flux[i:i + k].max() if i < len(snd.flux) else 0.0 for i in idx])
        fx = fx / (np.percentile(fx, 99) + 1e-9)
    curves = {
        "same": [round(float(v), 2) for v in reading.same],
        "colour": [round(float(v), 2) for v in reading.colour],
        "speed": [round(float(v), 3) for v in np.hypot(fl.tx, fl.ty) / fl.width * fps],
        "pan": [round(float(v), 3) for v in -fl.tx / fl.width * fps],
        "zoom": [round(float(v), 3) for v in fl.zoom * fps],
        "conf": [round(float(v), 2) for v in fl.conf],
        "bright": [round(float(v), 1) for v in reading.bright],
        "level": lev,
        "hits": [round(float(v), 2) for v in np.clip(fx, 0, 1)] if snd is not None else None,
    }
    study["seconds_taken"] = round(time.time() - t0, 1)
    study = _jsonable(study)
    study["_curves"] = _jsonable(curves)
    return study


def cut_sheets(study: dict, path: str, out_dir: Path, only: list[int] | None = None, per_sheet: int = 8,
               name: str = "cut") -> list[str]:
    """Contact sheets of the frames either side of cuts. One row a cut."""
    out_dir.mkdir(parents=True, exist_ok=True)
    fps = study["film"]["fps"]; rate = study["film"]["rate"]
    n = study["film"]["read"]["frames"]
    rows = []
    need: set[int] = set()
    for c in study["cuts"]:
        if only is not None and c["shot"] not in only:
            continue
        f = c["frame"]
        fr = [x for x in range(f - SHEET_SIDE, f + SHEET_SIDE) if 0 <= x < n]
        need.update(fr)
        tags = " ".join(t["id"] for t in c["techniques"]) or "plain"
        rows.append({"label": f"cut {c['shot']}  {c['t']:.2f}s  {tags}"[:110], "frames": fr, "mark": f})
    pics = sheets.grab(path, sorted(need), rate, SHEET_W)
    files = []
    for k in range(0, len(rows), per_sheet):
        img = sheets.sheet(rows[k:k + per_sheet], pics, fps)
        p = out_dir / f"{name}_{k // per_sheet:02d}.jpg"
        sheets.save(img, str(p))
        files.append(p.name)
    return files


def significant(study: dict) -> list[int]:
    """Cuts worth a closer look: several things carry at once, or one does strongly."""
    strong = {"graphic_match", "push_carried", "lines_held", "movement_carried", "whip", "movement_reversed"}
    out = []
    for c in study["cuts"]:
        ids = [t for t in c["techniques"]]
        if len(ids) >= 3 or any(t["id"] in strong and t["confidence"] in ("high", "medium") for t in ids):
            out.append(c["shot"])
    return out


def reference(study: dict) -> dict:
    """The study without its per-frame curves: what goes in the repository."""
    out = {k: v for k, v in study.items() if not k.startswith("_")}
    if "sound" in out:
        s = dict(out["sound"])
        s["onsets"] = len(s["onsets"])           # the count; the list stays private with the curves
        s.pop("heard", None)
        out["sound"] = s
    return out


def write(study: dict, path: str, slug: str, with_sheets: bool = True) -> dict:
    priv = root() / slug / "study"
    priv.mkdir(parents=True, exist_ok=True)
    files = {}
    if with_sheets:
        files["cuts"] = cut_sheets(study, path, priv / "sheets")
        sig = significant(study)
        files["significant"] = cut_sheets(study, path, priv / "sheets", only=sig, name="significant") if sig else []
    study["sheets"] = files
    (priv / "analysis.json").write_text(json.dumps(study))
    from . import viewer
    viewer.write(study, path, priv)
    pub = REPO / "design" / "research" / "reference-films" / slug
    pub.mkdir(parents=True, exist_ok=True)
    (pub / "reference.json").write_text(json.dumps(reference(study), separators=(",", ":")))
    from . import report
    (pub / "breakdown.md").write_text(report.breakdown(study))
    return {"private": str(priv), "public": str(pub)}
