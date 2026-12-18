"""One folder of clips and one track in; a cut film, its decisions and its plan out.

    python -m recap2026 --media DIR --out DIR                        proofs, then the 32 second draft
    python -m recap2026 --media DIR --out DIR --proof                the two 8 second proofs only
    python -m recap2026 --media DIR --out DIR --cues cues.json       directed by a cue sheet
    python -m recap2026 --media DIR --out DIR --plan draft.plan.json render an edited plan as written
    python -m recap2026 --fixtures --out DIR                         labelled synthetic clips, for the logic
"""

from __future__ import annotations

import argparse
import copy
import csv
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

from . import FPS, fixtures, match as X, mix, motion, plan as PL, portal, render as R, verify

HERE = Path(__file__).resolve().parent
TRACK = HERE / "VibeCut-2026.wav"
VIDEO = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}


def gather(folder: Path) -> list[Path]:
    """Every video under the folder; folders starting with _ or . are working folders, *.mask.* are masks."""
    out = []
    for d, subs, names in os.walk(folder, followlinks=True):
        subs[:] = sorted(x for x in subs if x[0] not in "_.")
        out += [Path(d) / n for n in sorted(names) if Path(n).suffix.lower() in VIDEO and ".mask" not in n and n[0] not in "_."]
    return out


def read_all(folder: Path, cache: Path, say=print) -> dict[str, motion.Clip]:
    clips: dict[str, motion.Clip] = {}
    files = gather(folder)
    for k, p in enumerate(files):
        try:
            c = motion.read(str(p), cache)
        except Exception as e:                       # one bad file doesn't stop the film
            say(f"  left out {p.name}: {str(e)[:120]}")
            continue
        if c.name in clips:                          # two folders, one name
            c.name = f"{p.parent.name}-{c.name}"
        clips[c.name] = c
    say(f"read {len(clips)} of {len(files)} files")
    return clips


def cut_at_kick(clips: dict, frames: int, kick: int, outs=None, ins=None) -> dict:
    """The best movement match and its runner-up at the kick; else the cleanest other cut, with the reason."""
    if outs is None:
        outs, ins = X.sides(list(clips.values()))
    found = X.search(outs, ins, kick, frames - kick)
    log = {"candidates_accepted": len(found), "picks": [], "why_not_a_match": None, "next_best": found[2:10],
           "rejected_from_the_same_outgoing_frame": X.rejections(outs, ins, found)}
    if len(found) >= 2:
        log["picks"] = found[:2]
        return log
    log["picks"] = found[:1]
    for p in X.fallback(outs, ins, kick, frames - kick):
        if len(log["picks"]) < 2 and all((p["out"]["clip"], p["in"]["clip"]) != (q["out"]["clip"], q["in"]["clip"]) for q in log["picks"]):
            log["picks"].append(p)
    log["why_not_a_match"] = ("only one pair of recordings" if found else "no pair of recordings") + \
        " carries the same movement across a cut with enough footage either side; " + \
        "the other cut is " + (log["picks"][-1].get("why", "") if log["picks"] else "not possible: the folder has too little footage")
    return log


def opening(clips: dict, skip: str | None = None) -> dict:
    """The cut an automatic film opens on: a movement match whose first shot
    has a second of footage before it, so the film can loop; then a match
    without; then the cleanest other cut, the same way round."""
    use = {n: c for n, c in clips.items() if n != skip}
    outs, ins = X.sides(list(use.values()))
    got = [p for before in (PL.KICK + PL.LOOP, PL.KICK) for p in cut_at_kick(use, before + 60, before, outs, ins)["picks"][:1]]
    if not got:
        raise SystemExit("no two recordings in the folder are long enough to open the film")
    return next((p for p in got if p["accepted"]), got[0])


def proof_plan(p: dict, clips: dict, frames: int, kick: int) -> dict:
    o, i = p["out"], p["in"]
    a = {"clip": o["clip"], "anchor": o["anchor"], "step": o["step"], "src": o["frame"] - (kick - 1) * o["step"], "last": o["frame"]}
    b = {"clip": i["clip"], "anchor": i["anchor"], "step": i["step"], "src": i["frame"], "last": i["frame"] + (frames - kick - 1) * i["step"],
         "join": p}
    shots = [PL.as_shot({"id": "before", "at": 0, "frames": kick, "sound": {"level": "open"}}, a, clips[a["clip"]], 0),
             PL.as_shot({"id": "after", "at": kick, "frames": frames - kick, "cut": p.get("kind", "plain cut")}, b, clips[b["clip"]], 1)]
    return {"frames": frames, "fps": FPS, "shots": shots, "titles": []}


def grade(plan: dict, clips: dict, look: str | None, say=print) -> str | None:
    """One of the app's looks, fitted on this film's own frames (web/backend/looks.py)."""
    if not look or look == "none":
        return None
    from web.backend import looks
    px = []
    for s in plan["shots"]:
        c = clips[s["clip"]]
        f = PL.source_frames(s)
        rd = R.Reader(c, [f[len(f) // 2]])
        try:
            px.append(rd.get(f[len(f) // 2])[::48, ::48].reshape(-1, 3))
        finally:
            rd.close()
    fit = looks.fit_grade(looks.get(look), np.concatenate(px).astype(np.float32))
    if fit:
        say(f"look: {look}, fitted on {len(px)} shots")
    return fit["lut"] if fit else None


def finish(name: str, plan: dict, clips: dict, out: Path, lut: str | None, track: Path, say=print) -> dict:
    """Render, then read the finished file back and hold it against the plan."""
    bad = PL.check(plan, clips)
    if bad:
        raise SystemExit("this plan can't be rendered as written:\n  " + "\n  ".join(bad))
    tmp = out / ".work"
    tmp.mkdir(parents=True, exist_ok=True)
    wav = tmp / f"{name}.wav"
    sound = mix.build(plan, clips, track, wav)
    t = time.time()
    video = out / f"{name}.mp4"
    recs = R.render(plan, clips, video, wav, tmp, lut, say=lambda *a: None)
    (out / f"{name}.plan.json").write_text(json.dumps(plan, indent=1))
    with open(out / f"{name}.source-map.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["output_frame", "output_s", "shot", "clip", "source_frame", "source_s", "inside_clip", "inside_source_frame", "inside_source_s"])
        for r in recs:
            i = r.get("inside") or {}
            w.writerow([r["frame"], round(r["frame"] / FPS, 4), r["shot"], r["clip"], r["source_frame"], r["source_s"],
                        i.get("clip", ""), i.get("source_frame", ""), i.get("source_s", "")])
    report = verify.check(video, plan, recs, wav, sound)
    (out / f"{name}.check.json").write_text(json.dumps(report, indent=1))
    say(f"{video}  ({time.time() - t:.0f} s)  " + ("all checks pass" if report["ok"] else "PROBLEMS: " + "; ".join(report["problems"])))
    return report


def draft_slots(cues: dict | None, first: dict, clips: dict, corners: dict | None) -> list[dict]:
    """The cue sheet's slots, or the plain grid with the proof's cut at its head and the loop at its tail."""
    if cues:
        return copy.deepcopy(cues["slots"])
    o, i = first["out"], first["in"]
    tail = o["frame"] - (PL.KICK - 1) * o["step"] - PL.LOOP * o["step"]
    slots = [{"at": a, "frames": n} for a, n in PL.SLOTS]
    slots[0].update(id="open", clip=o["clip"], step=o["step"], anchors=[o["anchor"]], src=[o["frame"] - 119 * o["step"]] * 2, sound={"level": "open"})
    slots[1].update(clip=i["clip"], step=i["step"], anchors=[i["anchor"]], src=[i["frame"]] * 2)
    if tail >= clips[o["clip"]].shot_of(o["frame"])[0]:
        slots[-1].update(id="close", clip=o["clip"], step=o["step"], anchors=[o["anchor"]], loop=True, sound={"level": "open"})
    q = next(s for s in slots if s["at"] == 600)
    heard = sorted((c for c in clips.values() if c.has_audio and c.n >= 150 and (c.change[1:] < X.HELD).mean() < .1), key=lambda c: -voice(c))
    if heard:
        q.update(clip=heard[0].name, step=X.steps_for(heard[0], (1,))[0] if X.steps_for(heard[0], (1,)) else 1, join="free", cut="music stops", sound={"level": "heard"})
    if corners:
        s = next(s for s in slots if s["at"] == 180)
        lead = corners.get("lead", 30)
        src = corners.get("src", corners["frame"] - (s["frames"] - lead))
        s.update(clip=corners["clip"], step=1, anchors=[corners.get("anchor", 0.5)], src=[max(0, src)] * 2, join="free",
                 portal={"from": s["frames"] - lead, "frame": corners["frame"], "corners": corners["corners"], "radius": corners.get("radius", 0), "on": corners.get("on"),
                         **({"mask": corners["mask"]} if corners.get("mask") else {})})
    return slots


def voice(c: motion.Clip) -> float:
    """How much of a clip has laughter or a voice in it, read on this Mac; 0 where that can't be read."""
    try:
        from web.backend import sound
        w = sound._classify(sound.ensure_built(), c.path)
        return max((max(x.get("laughter", 0) * 1.5, x.get("voice", 0)) for x in w), default=0.0)
    except Exception:
        return 0.0


def fit_loop(slots: list[dict]) -> None:
    """The last shot is the footage just before the first: adjacent source frames across the loop."""
    a, z = slots[0], slots[-1]
    if not z.get("loop"):
        return
    z["step"], z["anchors"] = a["step"], a["anchors"]
    s = a["src"][0] - z["frames"] * a["step"]
    z["src"] = [s, s]


def draft(clips: dict, proof: dict, cues: dict | None, corners: dict | None, say=print) -> dict:
    slots = draft_slots(cues, proof, clips, corners)
    missing = sorted({s["clip"] for s in slots if s.get("clip") and s["clip"] not in clips})
    if missing:
        raise SystemExit("the cue sheet names clips that aren't in the folder: " + ", ".join(missing))
    pool = PL.Pool(clips)
    notes = []
    # the proof's cut opens the film when the sheet names the same two clips
    o, i = proof["out"], proof["in"]
    if slots[0].get("clip") == o["clip"] and slots[1].get("clip") == i["clip"]:
        slots[0].update(src=[o["frame"] - (slots[0]["frames"] - 1) * o["step"]] * 2, anchors=[o["anchor"]], step=o["step"])
        slots[1].update(src=[i["frame"]] * 2, anchors=[i["anchor"]], step=i["step"])
    fit_loop(slots)
    for k, s in enumerate(slots):                    # a surface that can't be followed is no portal
        h = s.get("portal")
        if h:
            c = clips[s["clip"]]
            f = PL.source_frames({**s, "src": s.get("src", [0])[0]})
            q = portal.track(c.path, h["corners"], h["frame"], f[h["from"]], f[-1], mask=h.get("mask"), on=h.get("on"))
            if not q.reliable:
                notes.append(f"no portal at {s['at'] + s['frames']}: {q.why}. A hard cut on the drop instead.")
                s.pop("portal")
                s.pop("view", None)
            else:
                nx = slots[k + 1]
                lead = s["frames"] - h["from"]
                nx["lead"] = lead            # it is already running inside the surface before its cut
                notes.append(f"portal into {nx.get('clip') or 'the next shot'} at {s['at'] + s['frames']}: {q.why}")
    picks = PL.solve(slots, pool)
    shots = [PL.as_shot(s, p, clips[p["clip"]], k) for k, (s, p) in enumerate(zip(slots, picks))]
    again = [s["id"] for s in shots if s.get("seen_before")]
    if again:
        notes.append(f"the folder ran out of unseen footage: {len(again)} shots use seconds already shown ({', '.join(again)})")
    plan = {"frames": slots[-1]["at"] + slots[-1]["frames"], "fps": FPS, "bpm": 120, "look": (cues or {}).get("look", "cinematic"),
            "shots": shots, "titles": (cues or {}).get("titles", []), "notes": notes}
    if not slots[-1].get("loop"):
        notes.append("no loop: the opening shot has no second of footage before it to end on")
    else:
        plan["loop"] = {"last_source_frame": shots[-1]["src"] + (shots[-1]["frames"] - 1) * shots[-1]["step"], "first_source_frame": shots[0]["src"]}
    return plan


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="recap2026", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--media", type=Path, help="folder of clips (read only)")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cues", type=Path, help="a cue sheet naming clips and rough windows")
    ap.add_argument("--plan", type=Path, help="render this plan as written")
    ap.add_argument("--corners", type=Path, help='a mirror or window to go through: {"clip", "frame", "corners": [[x, y] x 4], "mask"?}')
    ap.add_argument("--music", type=Path, default=TRACK)
    ap.add_argument("--look", help="cinematic, cozy, film, quiet… or none")
    ap.add_argument("--proof", action="store_true", help="the 8 second proofs only")
    ap.add_argument("--draft", action="store_true", help="the 32 second draft only (the kick's cut is still searched and logged)")
    ap.add_argument("--fixtures", action="store_true", help="build and use labelled synthetic clips")
    a = ap.parse_args(argv)
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if a.fixtures or not a.media:
        media = out / "fixtures"
        print("no footage given: using labelled synthetic clips" if not a.fixtures else "labelled synthetic clips")
        fixtures.build(media)
    else:
        media = a.media.resolve()
    clips = read_all(media, out / ".cache")
    if len(clips) < 2:
        raise SystemExit("at least two clips are needed")

    if a.plan:
        plan = json.loads(a.plan.read_text())
        name = a.plan.name.replace(".plan.json", "").replace(".json", "") + "-edited"
        rep = finish(name, plan, clips, out, grade(plan, clips, a.look or plan.get("look")), a.music)
        return 0 if rep["ok"] else 1

    cues = PL.load_cues(a.cues) if a.cues else None
    look = a.look or (cues or {}).get("look", "cinematic")
    log = cut_at_kick(clips, 240, PL.KICK)
    if not log["picks"]:
        raise SystemExit("no cut is possible at the kick: " + log["why_not_a_match"])
    ok = True
    for tag, p in zip("AB", log["picks"]):
        plan = proof_plan(p, clips, 240, PL.KICK)
        plan["look"] = look
        if a.draft:
            continue
        rep = finish(f"proof-{tag}", plan, clips, out, grade(plan, clips, look), a.music)
        R.contact_sheet(out / f"proof-{tag}.mp4", PL.KICK, out / f"proof-{tag}.cut-120.png")
        ok &= rep["ok"]
        print(f"  {tag}: {p['out']['clip']} {p['out']['seconds']} s -> {p['in']['clip']} {p['in']['seconds']} s, {p.get('kind', 'movement match')}, score {p['total']}")
    (out / "decision.json").write_text(json.dumps({
        "cut_at_output_frame": PL.KICK, "cut_at_seconds": PL.KICK / FPS,
        "A": log["picks"][0], "B": log["picks"][1] if len(log["picks"]) > 1 else None,
        "why_not_a_match": log["why_not_a_match"], "accepted_pairs": log["candidates_accepted"], "next_best": log["next_best"],
        "rejected_from_the_same_outgoing_frame": log["rejected_from_the_same_outgoing_frame"],
        "what_this_cannot_say": "Scores compare measured movement only. They do not recognise a person turning, a pose or a face; turn_phase is never read.",
        "weights": X.WEIGHTS, "limits": {"span_frames": X.SPAN, "cos_min": X.COS_MIN, "pass": X.PASS, "min_speed": X.MIN_SPEED}}, indent=1))
    if not a.proof:
        corners = json.loads(a.corners.read_text()) if a.corners else None
        first = log["picks"][0]
        if not cues:                                 # the shot wanted at the portal is kept for it
            first = opening(clips, corners["clip"] if corners else None)
        plan = draft(clips, first, cues, corners)
        plan["look"] = look
        for n in plan["notes"]:
            print("  " + n)
        rep = finish("draft", plan, clips, out, grade(plan, clips, look), a.music)
        for f in (PL.DROP,):
            R.contact_sheet(out / "draft.mp4", f, out / f"draft.cut-{f}.png")
        ok &= rep["ok"]
    credits(clips, out)
    return 0 if ok else 1


def credits(clips: dict, out: Path) -> None:
    """Who filmed what, for clips listed in samples/manifest.json, matched by name."""
    man = HERE.parent / "samples" / "manifest.json"
    used = {s["clip"] for p in out.glob("*.plan.json") for s in json.loads(p.read_text())["shots"]}
    if not man.exists():
        return
    lines = []
    for s in json.loads(man.read_text())["sets"]:
        for f in s["files"]:
            c = clips.get(Path(f["name"]).stem)
            if c and c.name in used and s["id"] in c.path:
                lines.append(f"{f['name']}: {f.get('creator') or f.get('author')}, {f['licence']}, {f['source']}")
    if lines:
        (out / "CREDITS.txt").write_text("Footage (cut, cropped, retimed and graded by VibeCut):\n\n" + "\n".join(lines) + "\n\nMusic: VibeCut-2026.wav, provided with the starter.\n")


if __name__ == "__main__":
    sys.exit(main())
