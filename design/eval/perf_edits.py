"""How long the app takes to answer while editing: the same edit, both ways.

    python design/eval/perf_edits.py --footage <folder> [--limit N] [--label edits]

One process, one made video, then the same requests timed with the memos
and the incremental session off (`VIBECUT_PERF=0`: every read rebuilds the
proposals, replays the log and works out the caption colours, as the app
did before perf.py) and on. Both are run on the same state, in turn, many
times; the middle value is kept, as CPU seconds of this process (wall time
on a busy machine says more about the machine) and as wall time beside it.

It also checks that the two ways give the same answer: the session as JSON
must be equal with the memos off and on, before and after each edit.
Nothing calls a model. Writes design/eval/perf/<label>.json.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
OUT = HERE / "design" / "eval" / "perf"


def both(fn, n: int) -> dict:
    cpu, wall = [], []
    for _ in range(n):
        c0, w0 = time.process_time(), time.perf_counter()
        fn()
        cpu.append(time.process_time() - c0)
        wall.append(time.perf_counter() - w0)
    return {"cpu_ms": round(1000 * statistics.median(cpu), 1), "wall_ms": round(1000 * statistics.median(wall), 1),
            "wall_min_ms": round(1000 * min(wall), 1)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--footage", default=os.environ.get("VIBECUT_BENCH_FOOTAGE"))
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--label", default="edits")
    ap.add_argument("--n", type=int, default=15)
    ap.add_argument("--format", default="tall")
    a = ap.parse_args()

    cache = Path(tempfile.mkdtemp(prefix="vibecut-edits-"))
    built = Path("~/.cache/vibecut/bin").expanduser()
    if built.is_dir():
        shutil.copytree(built, cache / "bin")
    os.environ.update(VIBECUT_CACHE=str(cache), VIBECUT_EXPORTS=str(cache / "out"), VIBECUT_BED="0", VIBECUT_PERF="1")
    for k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        os.environ.pop(k, None)
    sys.path.insert(0, str(HERE))
    from web.backend import app as B, indexer, perf

    paths = sorted(str(p) for p in Path(a.footage).iterdir() if p.suffix.lower() in (".mov", ".mp4") and not p.name.startswith("."))
    if a.limit:
        paths = paths[:a.limit]
    B.api_project_create(B.ProjectReq(name="edits"))
    j = B.api_import(B.ImportReq(paths=paths))
    while indexer.JOBS[j["id"]].stage not in ("done", "error"):
        time.sleep(0.2)
    m = B.api_make(B.BriefAutoReq(format=a.format, look="cozy", music=False))
    while B.api_make_status(m["id"])["stage"] not in ("done", "error"):
        time.sleep(0.1)
    s = B._session()
    items = s["timeline"]["items"]
    key = items[len(items) // 2]["key"]
    res: dict = {"clips": len(paths), "shots": len(items), "turns": len(s["turns"]),
                 "captions": len(s["overlays"]["items"]), "seconds": s["timeline"]["total"], "n": a.n}

    def plain(x):
        return json.dumps(x, sort_keys=True, default=str)

    def with_perf(v: str, fn):
        os.environ["VIBECUT_PERF"] = v
        perf.clear()
        return fn()

    # the same answers both ways (the read-only parts of a session that depend on no clock)
    def view():
        x = B._session()
        return plain({k: x[k] for k in ("board", "timeline", "overlays", "seams", "proposals", "last", "mix", "turns")})

    same = [with_perf("0", view) == with_perf("1", view)]

    def edit_and_undo():
        r = B.api_ops(B.OpsReq(ops=[{"op": "set_shot", "shot": key, "mute": True}], label="bench: mute a shot"))
        # (the turn's own number differs: the second time round it is a later turn)
        got = plain({**{k: r[k] for k in ("board", "timeline", "overlays", "seams")},
                     "last": {k: v for k, v in r["last"].items() if k != "turn"}})
        tid = r["turns"][-1]["id"]
        u = B.api_toggle(tid)
        return got, plain({k: u[k] for k in ("board", "timeline", "overlays", "seams")}), tid

    off = with_perf("0", edit_and_undo)
    on = with_perf("1", edit_and_undo)
    same += [off[0] == on[0], off[1] == on[1]]
    res["same_answers"] = all(same)

    def apply_only():
        r = B.api_ops(B.OpsReq(ops=[{"op": "set_shot", "shot": key, "mute": True}], label="bench: mute a shot"))
        apply_only.tid = r["turns"][-1]["id"]

    def undo_only():
        B.api_toggle(apply_only.tid)

    for v, name in (("0", "before"), ("1", "after")):
        os.environ["VIBECUT_PERF"] = v
        perf.clear()
        B.SESSION.replay(B.CATALOG["cat"], B._make_proposals)
        B._session()
        row = {"session_read": both(lambda: B._session(), a.n)}
        ap_, un_, re_ = [], [], []
        for _ in range(a.n):
            ap_.append(both(apply_only, 1))
            un_.append(both(undo_only, 1))
            re_.append(both(undo_only, 1))      # redo
            un_.append(both(undo_only, 1))
        for nm, rows in (("edit_apply", ap_), ("undo", un_), ("redo", re_)):
            row[nm] = {k: round(statistics.median(r[k] for r in rows), 1) for k in ("cpu_ms", "wall_ms")}
        res[name] = row
    res["memos"] = perf.stats()["memos"]

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{a.label}.json").write_text(json.dumps(res, indent=1))
    print(f"{res['clips']} clips, {res['shots']} shots, {res['captions']} captions, {res['turns']} turns; same answers both ways: {res['same_answers']}")
    print(f"  {'':<16}{'before, CPU ms':>16}{'after, CPU ms':>16}{'before, wall':>14}{'after, wall':>13}")
    for nm in ("session_read", "edit_apply", "undo", "redo"):
        b_, a_ = res["before"][nm], res["after"][nm]
        print(f"  {nm:<16}{b_['cpu_ms']:>16}{a_['cpu_ms']:>16}{b_['wall_ms']:>14}{a_['wall_ms']:>13}")
    shutil.rmtree(cache, ignore_errors=True)
    return 0 if res["same_answers"] else 1


if __name__ == "__main__":
    sys.exit(main())
