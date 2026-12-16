"""The export, the old way and the new way, in turn, on one edit.

    python design/eval/perf_export.py --footage <folder> [--limit 20] [--rounds 2]

One process, one made video, then it is exported several times: with
`VIBECUT_PERF=0` (shots one after another, every filmed frame scaled and
graded before half are dropped: the export as it was) and with it on (a few
shots at once, the unused frames dropped first), alternating, so both meet
the same machine. Wall seconds and the exact CPU seconds of the ffmpegs
(this process's finished children) are kept for each. The two files are
then compared: same size, same number of frames, and how far apart the
pictures are (the hardware encoder is not bit-exact between two runs, so
a pair of old-way exports is the yardstick).

Nothing calls a model. Writes design/eval/perf/<label>.json.
"""
from __future__ import annotations

import argparse, json, os, resource, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
OUT = HERE / "design" / "eval" / "perf"


def child_cpu() -> float:
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def frames_of(path: str) -> tuple[int, list[float]]:
    """(frames, mean brightness of each at 64x36): enough to see two files show the same pictures."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", "scale=64:36", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, dtype=np.uint8)
    n = len(a) // (64 * 36)
    return n, a[: n * 64 * 36].reshape(n, 36, 64).astype(np.float32)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--footage", default=os.environ.get("VIBECUT_BENCH_FOOTAGE"))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--label", default="export-ab")
    a = ap.parse_args()
    cache = Path(tempfile.mkdtemp(prefix="vibecut-exportab-"))
    built = Path("~/.cache/vibecut/bin").expanduser()
    if built.is_dir():
        shutil.copytree(built, cache / "bin")
    os.environ.update(VIBECUT_CACHE=str(cache), VIBECUT_EXPORTS=str(cache / "out"), VIBECUT_BED="0", VIBECUT_PERF="1")
    for k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        os.environ.pop(k, None)
    sys.path.insert(0, str(HERE))
    import numpy as np
    from web.backend import app as B, export, indexer

    paths = sorted(str(p) for p in Path(a.footage).iterdir() if p.suffix.lower() in (".mov", ".mp4") and not p.name.startswith("."))[:a.limit]
    B.api_project_create(B.ProjectReq(name="export ab"))
    j = B.api_import(B.ImportReq(paths=paths))
    while indexer.JOBS[j["id"]].stage not in ("done", "error"):
        time.sleep(0.2)
    m = B.api_make(B.BriefAutoReq(format="tall", look="cozy", music=False))
    while B.api_make_status(m["id"])["stage"] not in ("done", "error"):
        time.sleep(0.1)
    tl = B._session()["timeline"]
    res: dict = {"clips": len(paths), "shots": len(tl["items"]), "seconds": tl["total"], "workers": export.shot_workers(),
                 "load": [round(x, 1) for x in os.getloadavg()], "runs": []}

    def one(v: str) -> dict:
        os.environ["VIBECUT_PERF"] = v
        c0, w0 = child_cpu(), time.perf_counter()
        job = B.api_export(B.ExportReq(music=False))
        B.api_export_start(job["id"], B.ExportStartReq(schedule=[]))
        while True:
            st = export.JOBS[job["id"]]
            if st.stage in ("done", "error", "cancelled"):
                break
            time.sleep(0.25)
        return {"way": "new" if v == "1" else "old", "wall_s": round(time.perf_counter() - w0, 1),
                "ffmpeg_cpu_s": round(child_cpu() - c0, 1), "stage": st.stage, "error": st.error, "path": st.path,
                "load": round(os.getloadavg()[0], 1)}

    for _ in range(a.rounds):
        for v in ("0", "1"):
            r = one(v)
            print(r)
            res["runs"].append(r)

    def med(way: str, k: str) -> float:
        xs = sorted(r[k] for r in res["runs"] if r["way"] == way)
        return xs[len(xs) // 2] if len(xs) % 2 else round((xs[len(xs) // 2 - 1] + xs[len(xs) // 2]) / 2, 1)
    res["old"] = {"wall_s": med("old", "wall_s"), "ffmpeg_cpu_s": med("old", "ffmpeg_cpu_s")}
    res["new"] = {"wall_s": med("new", "wall_s"), "ffmpeg_cpu_s": med("new", "ffmpeg_cpu_s")}

    # the same pictures: old against new, with old against old as what two runs of one way differ by
    olds = [r["path"] for r in res["runs"] if r["way"] == "old" and r["path"]]
    news = [r["path"] for r in res["runs"] if r["way"] == "new" and r["path"]]
    if olds and news:
        n0, f0 = frames_of(olds[0])
        n1, f1 = frames_of(news[0])
        res["frames"] = {"old": n0, "new": n1}
        if n0 == n1:
            d = np.abs(f0 - f1).mean(axis=(1, 2))
            res["old_vs_new"] = {"mean": round(float(d.mean()), 3), "worst_frame": round(float(d.max()), 3)}
        if len(olds) > 1:
            n2, f2 = frames_of(olds[1])
            if n2 == n0:
                d = np.abs(f0 - f2).mean(axis=(1, 2))
                res["old_vs_old"] = {"mean": round(float(d.mean()), 3), "worst_frame": round(float(d.max()), 3)}
    for r in res["runs"]:
        r.pop("path", None)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{a.label}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != "runs"}, indent=1))
    shutil.rmtree(cache, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
