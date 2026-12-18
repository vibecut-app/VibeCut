"""Reference intelligence, end to end, on footage this computer may use.

    VIBECUT_CACHE=<scratch> VIBECUT_EXPORTS=<out> python design/eval/refintel_proof.py \
        --ref <reference film> --footage <folder> [--footage <folder>] --out <folder> \
        --save 3.5:4.5:"why I like it" [--save a:b:why[:kind]] ...

Reads the reference closely, writes its timeline and contact sheets, saves a
technique from each stretch named, looks for each in the footage (ranked
pairs, with pictures), then renders the same Remix twice from the same
reference, footage and song: once as Remix is today (the fingerprint
alone), once with the saved techniques put into its plan. Nothing is
downloaded: the song is one of VibeCut's own composed ones.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True)
    ap.add_argument("--footage", action="append", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--save", action="append", default=[])
    ap.add_argument("--length", type=float, default=13.0)
    ap.add_argument("--pace", default="fast")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--frame", choices=["wide", "tall"], help="use only clips filmed this way, and render in this frame")
    a = ap.parse_args()
    from cutgrammar import songpack
    from web.backend import reference, refintel, remix
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    job = reference.start(a.ref)
    while job.stage not in ("done", "error"):
        time.sleep(0.5)
    if job.stage == "error":
        raise SystemExit(f"the reference couldn't be read: {job.error}")
    rid = job.rid
    j = refintel.analyse(rid, again=True)
    while j.stage not in ("done", "error"):
        time.sleep(0.5)
    if j.stage == "error":
        raise SystemExit(j.error)
    tl = refintel.timeline(rid)
    d = reference.ref_dir(rid)
    (out / "reference").mkdir(exist_ok=True)
    (out / "reference" / "timeline.json").write_text(json.dumps(tl, indent=1))
    for name in tl["sheets"]:
        shutil.copy(d / "sheets" / name, out / "reference" / name)
    print(f"reference: {len(tl['shots'])} shots, {len(tl['joins'])} joins, {len(tl['annotations'])} readings")

    clips: dict = {}
    for f in a.footage:
        clips.update(remix.load_shoot(f))
    clips = {k: c for k, c in clips.items() if not c.get("photo") and str(c.get("path", "")).lower().endswith((".mp4", ".mov"))}
    if a.frame:
        clips = {k: c for k, c in clips.items() if (c["width"] >= c["height"]) == (a.frame == "wide")}
    print(f"footage: {len(clips)} clips")
    for old in refintel.saved(rid):
        refintel.forget(old["id"])
    techs, report = [], []
    for spec in a.save:
        t0, t1, why, *kind = spec.split(":")
        tech = refintel.save(rid, float(t0), float(t1), why, kind[0] if kind else None)
        techs.append(tech)
        k = tech["annotations"] and next((x for x in tl["annotations"] if x["id"] == tech["annotations"][0]), None)
        for jn in [x for x in tl["joins"] if tech["range"]["t0"] <= x["t"] <= tech["range"]["t1"]][:1]:
            p = refintel.join_sheet(rid, jn["i"])
            if p:
                shutil.copy(p, out / "reference" / f"{tech['id']}-join.jpg")
        res = refintel.find(tech, clips)
        (out / "matches").mkdir(exist_ok=True)
        for c in res["candidates"] + res["stand_ins"]:
            for side in ("source", "destination"):
                s = c[side].get("still")
                if s and refintel.still_path(s):
                    shutil.copy(refintel.still_path(s), out / "matches" / s)
        report.append({"technique": tech, "matches": res})
        print(f"saved: {tech['name']} ({tech['kind']}, {tech['range']['t0']}-{tech['range']['t1']} s): {len(res['candidates'])} matches"
              + (f"; fallback: {res['fallback']}" if res["fallback"] else ""))
        for c in res["candidates"][:3]:
            print(f"   #{c['rank']} {c['score']:.2f} {c['source']['name']} @{c['source']['t']:.2f} -> {c['destination']['name']} @{c['destination']['t']:.2f}  {c['feasibility']}")
    (out / "techniques.json").write_text(json.dumps(report, indent=1))
    if a.no_render:
        return
    pool = songpack.PackSource(a.pace).list()
    runs = {}
    for name, tt in (("remix-as-it-is", None), ("remix-with-techniques", techs), ("proof-techniques-only", techs)):
        lines: list[str] = []
        got = remix.make([a.ref], name=name, length=a.length, title="", look=False, sfx=False, clips=clips, judge=False,
                         techniques=tt, music=pool, frame=a.frame, techniques_only=name.startswith("proof"), say=lambda s: (lines.append(s), print("  ", s)))
        dst = out / f"{name}.mp4"
        shutil.copy(got["path"], dst)
        runs[name] = {"file": str(dst), "said": lines, "techniques": got.get("techniques"),
                      "shots": [{"clip": p.shot.clip_name, "start": p.start, "end": p.end, "why": p.why, "fixed": bool(getattr(p, "fixed", False))} for p in got["plan"].picks],
                      "music": got["music"] and {"title": got["music"]["track"].title, "bpm": got["music"]["bpm"], "in": got["music"]["in"]}}
    (out / "renders.json").write_text(json.dumps(runs, indent=1))


if __name__ == "__main__":
    main()
