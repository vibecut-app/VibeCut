"""python -m connections --footage <folder> [--out out/connections]

Reads the clips of a folder that VibeCut has already indexed, finds how they
can be joined, plans sequences from that, and writes one page to look at
(report.html, with the same facts as connections.json beside it).

    --footage DIR     the folder the clips are in (as indexed)
    --out DIR         where the page goes (default out/connections: git ignores out/)
    --count N         shots in each planned sequence (default 12)
    --seconds S       or: about this long instead
    --modes a,b       which ways of telling to plan (default: all six)
    --budget N        pairs looked at closely (default 320)
    --music FILE      a song: its beat and energy guide the plan
    --render MODE     also export that sequence as a video, through the app's own export
    --top N           connections shown on the page (default 30)

Nothing leaves this computer and no model is asked anything.
"""

from __future__ import annotations

import argparse
import sys
import time


def _music(path: str | None) -> dict | None:
    if not path:
        return None
    from cutgrammar import music
    tr = music.analyse(path)
    out: dict = {"energy": [float(v) for v in tr.energy], "title": tr.title}
    if tr.bpm:
        out["beat_s"] = 60.0 / tr.bpm
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m connections", description="Find how the shots of a shoot can be joined.")
    ap.add_argument("--footage", required=True)
    ap.add_argument("--out", default="out/connections")
    ap.add_argument("--count", type=int, default=12)
    ap.add_argument("--seconds", type=float)
    ap.add_argument("--modes", default="")
    ap.add_argument("--budget", type=int, default=320)
    ap.add_argument("--music")
    ap.add_argument("--render", default="")
    ap.add_argument("--top", type=int, default=30)
    a = ap.parse_args(argv)

    from web.backend import indexer
    from . import graph, plan, render, report, shot

    def say(text: str) -> None:
        print(f"[{time.time() - t0:6.1f} s] {text}", flush=True)
    t0 = time.time()
    reps, clips, _ = shot.load(folder=a.footage)
    if len(reps) < 2:
        print(f"No indexed clips found under {a.footage}. Open the folder in VibeCut once so it is read, then run this again.")
        return 1
    say(f"{len(reps)} shots from {len(clips)} clips described from the index")
    g = graph.build(reps, budget=a.budget, cache_of=indexer.clip_dir, say=say)
    modes = [m for m in a.modes.split(",") if m] or list(plan.MODES)
    music = _music(a.music)
    plans = {m: plan.sequence(g, m, a.count, a.seconds, music) for m in modes}
    plain = {m: plan.sequence(g, m, a.count, a.seconds, music, connect=False) for m in modes}
    for m, p in plans.items():
        say(f"{m}: {len(p.steps)} shots, {p.seconds:.0f} s, joins {p.kinds()} (score {p.score:.2f}; plain cuts only {plain[m].score:.2f})")
    rendered = {}
    if a.render:
        if a.render not in plans:
            print(f"--render wants one of {', '.join(plans)}")
            return 1
        say(f"exporting the {a.render} sequence")
        job = render.export(plans[a.render], clips, name=f"connected-{a.render}")
        rendered[a.render] = f"{job.path} ({job.stage})" + (f" — {'; '.join(job.notes)}" if getattr(job, "notes", None) else "") + (
            f" — refused: {'; '.join(job.refused)}" if job.refused else "")
        say(rendered[a.render])
    f = report.write(g, plans, a.out, title=f"Connections in {a.footage.rstrip('/').split('/')[-1]}", top=a.top, plain=plain, rendered=rendered)
    say(f"the page: {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
