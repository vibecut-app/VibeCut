"""Directed cuts against the old Make, on the real shoot (2026-12-14).

Runs Make on the cached 42-clip day (index cache; nothing paid, AI off) the
old way and once per creative direction (direct.py), and measures each made
edit from its own plan and ops:

  shots, seconds, shot-length median / p10 / p90 / cv (unevenness),
  clips used and clips giving 2+ moments, source coverage,
  shots whose own sound leads ("heard"), talk seconds kept and whole
  sentences cut into, music stretches (level changes), sound across cuts,
  seconds shown twice, how far the day's order was left, invalid ops
  (replayed on a board: what the board refused), generation time.

    .venv/bin/python design/eval/creative_eval.py [--frames tall,short] [--out file.json] [--render dir]

`--render dir` also exports each edit to a file and screens it
(screening.py). Automated measures only; no human judgment is recorded here.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("VIBECUT_CACHE", os.path.expanduser("~/.cache/vibecut"))
os.environ.setdefault("VIBECUT_MOMENTS", "0")
os.environ.setdefault("VIBECUT_REMIX_JUDGE", "0")

import numpy as np  # noqa: E402

from cutgrammar import music as mu, openverse  # noqa: E402
from web.backend import board as bd, cut, direct, indexer, make, reading, tastepick, tempo, timeline  # noqa: E402

CACHE = Path(os.environ["VIBECUT_CACHE"])
SECONDS = {"wide": 90.0, "tall": 90.0, "short": 45.0}


def shoot(match: str = "sarah") -> tuple[dict, object]:
    seen, recs = set(), []
    for c in sorted(os.listdir(CACHE / "clips")):
        r = indexer.load_indexed(c)
        if r and match in r["path"] and r["path"] not in seen and os.access(r["path"], os.R_OK):
            seen.add(r["path"])
            recs.append(r)
    recs.sort(key=lambda r: r["capture_time"] or "")
    clips = {r["id"]: r for r in recs}
    return clips, cut.compute(clips, ask=False)


def pool() -> list[mu.Track]:
    src = mu.LocalFolderSource(str(openverse.cache_dir() / "tracks"))
    out = []
    for f in src.files():
        try:
            out.append(openverse.dress(src.one(f)))
        except Exception:  # noqa: BLE001
            pass
    return out


def run(clips, plan, fmt, pace, tracks, direction=None) -> tuple[dict, float]:
    done = threading.Event()
    t0 = time.time()
    job = make.start(clips, cut.for_story(plan), fmt, pace, "cozy", "A day", SECONDS[fmt], tracks, None, None,
                     lambda j: done.set(), direction=direction)
    done.wait(900)
    if job.error:
        raise RuntimeError(job.error)
    return job.result, time.time() - t0


def measure(res: dict, clips: dict, cat) -> dict:
    board, skipped = None, []
    for n_, o in enumerate(res["ops"]):
        try:
            board, _ = bd.apply(board, o, cat, None, new_id=lambda n_=n_: f"t{n_}")
        except Exception as e:  # noqa: BLE001 -- what the board refused is the measure
            skipped.append(f"{o.get('op')}: {e}")
    items = [it for it in timeline.layout(board) if it.get("kind") == "shot"]
    d = np.array([it["seq_end"] - it["seq_start"] for it in items]) if items else np.zeros(1)
    per: dict[str, list] = {}
    for it in items:
        if not it.get("freeze"):
            per.setdefault(it["clip_id"], []).append((it["src_start"], it["src_end"]))
    twice = 0.0
    for spans in per.values():
        spans.sort()
        for (a, b), (c, e) in zip(spans, spans[1:]):
            twice += max(0.0, b - c)
    # talk kept, and sentences cut into
    talk_s, cut_into, whole = 0.0, 0, 0
    for it in items:
        rec = clips[it["clip_id"]]
        for e in reading.events(rec, listen=False):
            if e["kind"] != "says":
                continue
            ov = min(it["src_end"], e["t1"]) - max(it["src_start"], e["t0"])
            if ov <= 0.2:
                continue
            talk_s += ov
            if e["text"]:
                if ov >= (e["t1"] - e["t0"]) - 0.3:
                    whole += 1
                else:
                    cut_into += 1
    order = [clips[it["clip_id"]].get("capture_time") or "" for it in items]
    back = sum(1 for a, b in zip(order, order[1:]) if b < a)
    mus = next((o for o in res["ops"] if o.get("op") == "set_music"), None)
    heard = [it for it in items if not it.get("mute") and not it.get("freeze")]
    filmed = sum(float(c.get("duration") or 0) for c in clips.values())
    lens = sorted(d.tolist())
    quick_runs = run_ = 0
    for x in d:
        run_ = run_ + 1 if x < 1.0 else 0
        quick_runs += run_ == 3
    return {"shots": len(items), "seconds": round(float(d.sum()), 1),
            "shot_s": {"median": round(float(np.median(d)), 2), "p10": round(float(np.percentile(d, 10)), 2),
                       "p90": round(float(np.percentile(d, 90)), 2), "cv": round(float(d.std() / (d.mean() or 1)), 2),
                       "min": round(lens[0], 2), "max": round(lens[-1], 2)},
            "bursts_of_quick_shots": quick_runs,
            "clips_used": len(per), "clips_giving_2plus": sum(1 for v in per.values() if len(v) > 1),
            "source_coverage": round(float(sum(b - a for v in per.values() for a, b in v)) / filmed, 3),
            "talk_seconds_kept": round(talk_s, 1), "sentences_whole": whole, "sentences_cut_into": cut_into,
            "music": (mus or {}).get("track") is not None, "music_gain": (mus or {}).get("gain"),
            "music_level_changes": len((mus or {}).get("duck") or []),
            "music_silent_s": round(sum(b - a for a, b, g in ((mus or {}).get("duck") or []) if g == 0), 1),
            "sound_across_cuts": sum(1 for o in res["ops"] if o.get("op") == "set_join" and (o.get("sound") or o.get("kind")) not in ("cut", None)),
            "captions": sum(1 for o in res["ops"] if o.get("op") == "add_overlay"),
            "punch_ins": sum(1 for o in res["ops"] if o.get("op") == "set_shot" and o.get("punch")),
            "held_frames": sum(1 for o in res["ops"] if o.get("op") == "freeze_frame"),
            "fades": sum(1 for o in res["ops"] if o.get("op") == "set_transition"),
            "seconds_shown_twice": round(twice, 2), "cuts_back_in_time": back,
            "invalid_ops": skipped, "director": (res.get("directed") or {}).get("chosen"),
            "reply": res.get("reply")}, board


def render(board, clips, mx, fmt, folder: Path, name: str) -> dict:
    """The edit exported as the app would (no captions: the browser draws those), then screened."""
    from web.backend import audiomix, export, looks, screening
    folder.mkdir(parents=True, exist_ok=True)
    track = mx["track"] if mx else None
    tl = timeline.build(board, clips, track)
    t0 = time.time()
    job = export.create(looks.camera(tl["items"], board), dict(clips), name, track.path if track else None, None,
                        mix=board.get("music"), joins=board.get("joins"), want=fmt, sound=audiomix.strips_of(board))
    export.start(job, [])
    while job.stage not in ("done", "error"):
        time.sleep(0.5)
    if job.stage != "done":
        return {"failed": job.error}
    out = folder / f"{name}.mp4"
    os.replace(job.path, out)
    rep = screening.screen(str(out), board, clips)
    for i, jpg in enumerate(screening.sheets(str(out), marks=rep["cuts"], cols=14)):
        (folder / f"{name}-sheet{i}.jpg").write_bytes(jpg)
    kinds: dict[str, int] = {}
    for n in rep["notes"]:
        kinds[n["kind"]] = kinds.get(n["kind"], 0) + 1
    return {"file": str(out), "render_s": round(time.time() - t0, 1), "file_seconds": rep["seconds"], "stats": rep["stats"],
            "notes_by_kind": kinds, "notes": [{k: n[k] for k in ("at", "kind", "text")} for n in rep["notes"]],
            "not_checked": rep["not_checked"], "export_notes": list(getattr(job, "notes", []) or [])}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="tall,short")
    ap.add_argument("--styles", default="old,auto," + ",".join(direct.STYLES))
    ap.add_argument("--out")
    ap.add_argument("--render")
    ap.add_argument("--render-only", default="", help="styles to render (default: all that ran)")
    a = ap.parse_args()
    clips, plan = shoot()
    feel = tempo.read(list(clips.values()), cut.for_story(plan))
    tracks = pool()
    cat = bd.Catalog.from_clips(list(clips.values()))
    rep = {"clips": len(clips), "filmed_s": round(sum(c["duration"] for c in clips.values()), 1), "pace": feel["pace"],
           "tracks": len(tracks), "runs": {}}
    print(f"{len(clips)} clips, {rep['filmed_s']} s, pace {feel['pace']}, {len(tracks)} tracks", file=sys.stderr)
    for fmt in a.frames.split(","):
        for style in a.styles.split(","):
            name = f"{fmt}/{style}"
            try:
                res, secs = run(clips, plan, fmt, feel["pace"], tracks, None if style == "old" else style)
                m, board = measure(res, clips, cat)
                m["generation_s"] = round(secs, 1)
                m["ai_cost"] = (res.get("ai") or {}).get("cost", 0.0) if res.get("ai") else 0.0
                if res.get("explain"):
                    m["explain"] = res["explain"]
                if a.render and (not a.render_only or style in a.render_only.split(",")):
                    m["render"] = render(board, clips, res.get("music"), fmt, Path(a.render), name.replace("/", "-"))
            except Exception as e:  # noqa: BLE001 -- a failed run is a result
                m = {"failed": f"{type(e).__name__}: {e}"}
            rep["runs"][name] = m
            print(name, json.dumps({k: v for k, v in m.items() if k not in ("explain", "reply")}), file=sys.stderr)
    if a.out:
        Path(a.out).write_text(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
