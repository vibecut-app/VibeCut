"""The performance benchmark: the same footage through the real app, timed.

    python design/eval/perf_bench.py --footage <folder> --label before
    python design/eval/perf_bench.py --footage <folder> --label after

What it does, on one fixed list of clips (sorted by name; the manifest with
each file's size and a hash of its first megabyte is written with the
result, so two runs can be shown to have read the same input):

  stages   in this process, clip by clip, each step of the index timed alone
           (probe, picture decode, sound decode, shots, best frame, tone map,
           JPEGs, signals, ink), then Vision, faces, the sound classifier and
           speech on a few clips.
  app      a real server on a scratch cache and a free port, driven over
           HTTP as the browser drives it: upload, import (cold), the session,
           Make, one small edit and its undo, the preview's sound, an export;
           then the same shoot again (warm), and the same files uploaded
           again under new paths (what a returning beta user does).

Wall time and CPU time (the server and its children, from `ps`) are both
kept: wall time moves with whatever else the machine is doing, CPU time
much less. Nothing here calls a paid model: the keys are taken out of the
environment and the AI switch is never turned on; what AI would cost is
read from the app's own estimates.

Writes design/eval/perf/<label>.json and prints a table. `--compare a b`
prints two results side by side. Numbers are what was measured on that
run; nothing is extrapolated.
"""

from __future__ import annotations

import argparse
import atexit
import hashlib
import json
import os
import platform
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
OUT = HERE / "design" / "eval" / "perf"
# The code being timed. `--tree <checkout>` times another checkout (a clean one of main, for
# the "before") with this same script, so both runs are driven and measured the same way.
ROOT = HERE
EXT = {".mp4", ".mov"}


# ---------------------------------------------------------------- input

def manifest(folder: str, limit: int | None) -> list[dict]:
    files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in EXT and not p.name.startswith("."))
    if limit:
        files = files[:limit]
    out = []
    for p in files:
        with open(p, "rb") as fh:
            head = hashlib.sha256(fh.read(1 << 20)).hexdigest()[:16]
        out.append({"name": p.name, "path": str(p), "bytes": p.stat().st_size, "head": head})
    return out


def input_id(man: list[dict]) -> str:
    return hashlib.sha256(json.dumps([(m["name"], m["bytes"], m["head"]) for m in man]).encode()).hexdigest()[:12]


# ---------------------------------------------------------------- timing

class Clock:
    def __init__(self) -> None:
        self.t: dict[str, float] = {}
        self.n: dict[str, int] = {}

    def add(self, name: str, s: float) -> None:
        self.t[name] = self.t.get(name, 0.0) + s
        self.n[name] = self.n.get(name, 0) + 1

    def wrap(self, mod, attr: str, name: str | None = None) -> None:
        fn = getattr(mod, attr)
        label = name or attr

        def timed(*a, **k):
            t0 = time.perf_counter()
            try:
                return fn(*a, **k)
            finally:
                self.add(label, time.perf_counter() - t0)
        setattr(mod, attr, timed)

    def public(self) -> dict:
        return {k: {"s": round(v, 3), "calls": self.n[k]} for k, v in sorted(self.t.items(), key=lambda kv: -kv[1])}


def stage_profile(man: list[dict], cache: Path, speech_n: int) -> dict:
    """Each step of reading a shoot, alone, one clip at a time (no pool, so
    the steps don't fight each other for the cores)."""
    os.environ["VIBECUT_CACHE"] = str(cache)
    sys.path.insert(0, str(ROOT))
    from cutgrammar import bestframe, media, shots, signals
    from web.backend import indexer, ink, sound, speech, vision

    ck = Clock()
    ck.wrap(media, "probe")
    ck.wrap(media, "_decode_samples", "picture decode (keyframes)")
    ck.wrap(media, "_run", "sound decode (ffmpeg)")
    ck.wrap(media, "area_resize", "resize to 48x27")
    ck.wrap(media, "to_sdr", "tone map to SDR")
    ck.wrap(shots, "detect", "shot detection")
    ck.wrap(bestframe, "best_frames", "best frame")
    ck.wrap(bestframe, "write_jpegs", "write JPEGs")
    ck.wrap(signals, "from_media", "per-second signals")
    ck.wrap(ink, "write", "ink tones")
    ck.wrap(indexer, "marks", "edit marks")

    t0 = time.perf_counter()
    recs = []
    per = []
    for m in man:
        t1 = time.perf_counter()
        recs.append(indexer.index_clip(m["path"]))
        per.append(round(time.perf_counter() - t1, 3))
    index_s = time.perf_counter() - t0

    out: dict = {"index_serial_s": round(index_s, 2), "per_clip_s": per, "steps": ck.public(),
                 "samples": sum(len(r["samples"]["files"]) for r in recs),
                 "shots": sum(len(r["shots"]) for r in recs),
                 "footage_s": round(sum(r["duration"] for r in recs), 1)}

    t0 = time.perf_counter()
    imgs = [str(indexer.clip_dir(r["id"]) / s["thumb"]) for r in recs for s in r["shots"]]
    _res, backend = vision.analyse(imgs)
    out["vision"] = {"s": round(time.perf_counter() - t0, 2), "images": len(imgs), "backend": backend}

    t0 = time.perf_counter()
    paths = [str(indexer.clip_dir(r["id"]) / f) for r in recs for f in r["samples"]["files"]]
    found = vision.faces(paths)
    out["faces"] = {"s": round(time.perf_counter() - t0, 2), "images": len(paths), "read": len(found)}

    t0 = time.perf_counter()
    used = sound.add_sound(recs)
    out["sound"] = {"s": round(time.perf_counter() - t0, 2), "clips": len(recs), "backend": used}

    # speech is only run when subtitles or the talking-head cut are asked for
    talk = [r for r in recs if (r.get("sound") or {}).get("voice") and max(r["sound"]["voice"]) > 0.45][:speech_n]
    sp = {"clips": len(talk), "footage_s": round(sum(r["duration"] for r in talk), 1)}
    if talk:
        t0 = time.perf_counter()
        try:
            for r in talk:
                speech.transcribe(r, "en-US")
            sp["s"] = round(time.perf_counter() - t0, 2)
        except Exception as e:  # noqa: BLE001 -- no recogniser here is a result, not a failure
            sp["error"] = str(e)[:200]
    out["speech"] = sp
    return out


# ---------------------------------------------------------------- the app

class App:
    def __init__(self, cache: Path, exports: Path) -> None:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = {k: v for k, v in os.environ.items() if k not in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY")}
        env.update(VIBECUT_CACHE=str(cache), VIBECUT_EXPORTS=str(exports), VIBECUT_PORT=str(self.port),
                   VIBECUT_BED="0", PYTHONPATH=str(ROOT))
        self.log = open(cache / "server.log", "w")
        self.p = subprocess.Popen([sys.executable, "-m", "web.backend"], cwd=ROOT, env=env,
                                  stdout=self.log, stderr=subprocess.STDOUT)
        self.base = f"http://127.0.0.1:{self.port}"
        atexit.register(self.stop)
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))     # a stopped benchmark takes its server with it
        self._cpu, self._rss, self._peak, self._stop, self._lock = {}, 0.0, 0.0, False, threading.Lock()
        threading.Thread(target=self._watch, daemon=True).start()
        t0 = time.perf_counter()
        for _ in range(600):
            try:
                self.get("/api/projects")
                break
            except (urllib.error.URLError, ConnectionError):
                if self.p.poll() is not None:
                    raise RuntimeError("the server didn't start; see " + str(cache / "server.log"))
                time.sleep(0.1)
        self.boot_s = round(time.perf_counter() - t0, 2)

    def call(self, method: str, path: str, body=None, headers: dict | None = None, raw: bool = False):
        data = None
        h = dict(headers or {})
        if body is not None and not isinstance(body, (bytes, bytearray)) and not hasattr(body, "read"):
            data = json.dumps(body).encode()
            h["content-type"] = "application/json"
        elif body is not None:
            data = body
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        with urllib.request.urlopen(req, timeout=3600) as r:
            got = r.read()
        return got if raw else (json.loads(got) if got else None)

    def get(self, path: str, raw: bool = False):
        return self.call("GET", path, raw=raw)

    def post(self, path: str, body=None, headers: dict | None = None):
        return self.call("POST", path, body if body is not None else {}, headers)

    def _sample(self) -> None:
        """Every process the server started, as `ps` sees it now. A finished
        ffmpeg is gone from `ps`, so each one's last seen CPU time is kept:
        the total is sampled (it misses each child's last fraction of a second)."""
        ps = subprocess.run(["ps", "-axo", "pid=,ppid=,rss=,cputime="], capture_output=True, text=True).stdout
        rows = {}
        for line in ps.splitlines():
            a = line.split()
            if len(a) == 4:
                rows[int(a[0])] = (int(a[1]), int(a[2]), a[3])
        mine, grew = {self.p.pid}, True
        while grew:
            grew = False
            for pid, (pp, _, _) in rows.items():
                if pp in mine and pid not in mine:
                    mine.add(pid)
                    grew = True

        def secs(s: str) -> float:
            parts = [float(x) for x in s.replace("-", ":").split(":")]
            return sum(v * 60 ** i for i, v in enumerate(reversed(parts)))
        with self._lock:
            for pid in mine:
                if pid in rows:
                    self._cpu[pid] = max(self._cpu.get(pid, 0.0), secs(rows[pid][2]))
            self._rss = sum(rows[p][1] for p in mine if p in rows) / 1024
            self._peak = max(self._peak, self._rss)

    def _watch(self) -> None:
        while self.p.poll() is None and not self._stop:
            self._sample()
            time.sleep(0.2)

    def usage(self) -> dict:
        self._sample()
        with self._lock:
            return {"cpu_s": round(sum(self._cpu.values()), 2), "rss_mb": round(self._peak, 1)}

    def stop(self) -> None:
        if self._stop:
            return
        self._stop = True
        self.p.terminate()
        try:
            self.p.wait(10)
        except subprocess.TimeoutExpired:
            self.p.kill()
        self.log.close()


def timed(fn):
    t0 = time.perf_counter()
    r = fn()
    return r, round(time.perf_counter() - t0, 3)


def median_ms(fn, n: int = 7) -> float:
    ts = []
    for _ in range(n):
        ts.append(timed(fn)[1])
    return round(1000 * statistics.median(ts), 1)


def wait_job(app: App, path: str, job: dict, peak: dict, every: float = 0.1) -> tuple[dict, list]:
    """Poll a job to its end; keep when each stage was first seen and the most memory used."""
    t0, seen, last = time.perf_counter(), [], None
    while True:
        st = job.get("stage")
        if st != last:
            seen.append([st, round(time.perf_counter() - t0, 2)])
            last = st
        if st in ("done", "error"):
            return job, seen
        time.sleep(every)
        job = app.get(f"{path}/{job['id']}")


def run_app(man: list[dict], cache: Path, fmt: str, upload_n: int, do_export: bool) -> dict:
    exports = cache / "out"
    app = App(cache, exports)
    out: dict = {"boot_s": app.boot_s}
    peak: dict = {}
    try:
        paths = [m["path"] for m in man]

        # --- upload: the browser's own path for files it can't locate on disk
        up = man[:upload_n]
        t0 = time.perf_counter()
        sent = []
        for m in up:
            with open(m["path"], "rb") as fh:
                r = app.call("POST", "/api/upload", fh, {"x-relpath": m["name"], "x-batch": "bench1",
                                                         "content-length": str(m["bytes"])})
            sent.append(r["path"])
        s = time.perf_counter() - t0
        mb = sum(m["bytes"] for m in up) / 1e6
        out["upload"] = {"files": len(up), "mb": round(mb, 1), "s": round(s, 2), "mb_per_s": round(mb / s, 1) if s else None}

        # --- cold: a new video from the whole shoot
        app.post("/api/projects", {"name": "Bench cold"})
        u0 = app.usage()
        t_first = time.perf_counter()
        job, t = timed(lambda: app.post("/api/import", {"paths": paths}))
        job, seen = wait_job(app, "/api/jobs", job, peak)
        u1 = app.usage()
        out["import_cold"] = {"s": seen[-1][1], "stages": seen, "errors": len(job.get("errors") or []),
                              "cpu_s": round(u1["cpu_s"] - u0["cpu_s"], 2), "vision": job.get("vision")}
        out["session_after_import_ms"] = median_ms(lambda: app.get("/api/session"))

        est = app.get("/api/make/estimate")
        out["ai"] = {"switch_on": bool(est.get("on")), "make_estimate_usd": est.get("dollars", 0.0), "spent_usd": 0.0}

        u0 = app.usage()
        job = app.post("/api/make", {"format": fmt, "look": "cozy", "music": False})
        job, seen = wait_job(app, "/api/make", job, peak, every=0.05)
        u1 = app.usage()
        out["make"] = {"s": seen[-1][1], "stages": seen, "error": job.get("error"),
                       "cpu_s": round(u1["cpu_s"] - u0["cpu_s"], 2)}
        sess, t = timed(lambda: app.get("/api/session"))
        out["first_preview_s"] = round(time.perf_counter() - t_first, 2)   # import pressed -> an edit to play
        tl = sess.get("timeline") or {}
        items = tl.get("items") or []
        out["edit"] = {"shots": len(items), "seconds": round(float(tl.get("total") or 0.0), 2),
                       "session_bytes": len(json.dumps(sess))}
        out["session_after_make_ms"] = median_ms(lambda: app.get("/api/session"))

        # --- the preview's sound: made on first ask, then served from its file
        mix = (sess.get("mix") or {}).get("audio")
        if mix:
            _, a = timed(lambda: app.get(mix, raw=True))
            _, b = timed(lambda: app.get(mix, raw=True))
            out["mix"] = {"first_s": a, "again_s": b}

        # --- one small edit and its undo: what "near instant" has to mean
        if items:
            key = items[len(items) // 2]["key"]
            ops = {"ops": [{"op": "set_shot", "shot": key, "mute": True}], "label": "bench: mute a shot"}
            s2, t_op = timed(lambda: app.post("/api/ops", ops))
            tid = s2["turns"][-1]["id"]
            _, t_undo = timed(lambda: app.post(f"/api/turns/{tid}/toggle"))
            _, t_redo = timed(lambda: app.post(f"/api/turns/{tid}/toggle"))
            _, t_undo2 = timed(lambda: app.post(f"/api/turns/{tid}/toggle"))
            out["small_edit_ms"] = {"apply": round(1000 * t_op, 1), "undo": round(1000 * statistics.median([t_undo, t_undo2]), 1),
                                    "redo": round(1000 * t_redo, 1)}
            mix2 = (app.get("/api/session").get("mix") or {}).get("audio")
            out["small_edit_ms"]["mix_unchanged_after_undo"] = mix2 == mix

        # --- export, no captions drawn (the browser's part is not timed here)
        if do_export and items:
            u0 = app.usage()
            job = app.post("/api/export", {"music": False})
            job = app.post(f"/api/export/{job['id']}/start", {"schedule": []})
            job, seen = wait_job(app, "/api/export", job, peak, every=0.25)
            u1 = app.usage()
            total = out["edit"]["seconds"]
            out["export"] = {"s": seen[-1][1], "stages": seen, "error": job.get("error"),
                             "cpu_s": round(u1["cpu_s"] - u0["cpu_s"], 2),
                             "x_realtime": round(total / seen[-1][1], 2) if seen[-1][1] else None,
                             "size": job.get("size"), "notes": job.get("notes")}

        # --- warm: the same shoot in a second video, nothing new to read
        app.post("/api/projects", {"name": "Bench warm"})
        u0 = app.usage()
        job, _ = timed(lambda: app.post("/api/import", {"paths": paths}))
        job, seen = wait_job(app, "/api/jobs", job, peak)
        u1 = app.usage()
        out["import_warm"] = {"s": seen[-1][1], "stages": seen, "cpu_s": round(u1["cpu_s"] - u0["cpu_s"], 2)}
        job = app.post("/api/make", {"format": fmt, "look": "cozy", "music": False})
        job, seen = wait_job(app, "/api/make", job, peak, every=0.05)
        out["make_warm"] = {"s": seen[-1][1], "stages": seen, "error": job.get("error")}

        # --- the same files uploaded again: new paths, the same bytes
        again = []
        for m in up:
            with open(m["path"], "rb") as fh:
                r = app.call("POST", "/api/upload", fh, {"x-relpath": m["name"], "x-batch": "bench2",
                                                         "content-length": str(m["bytes"])})
            again.append(r["path"])
        app.post("/api/projects", {"name": "Bench re-upload"})
        u0 = app.usage()
        job, _ = timed(lambda: app.post("/api/import", {"paths": again}))
        job, seen = wait_job(app, "/api/jobs", job, peak)
        u1 = app.usage()
        out["import_reupload"] = {"files": len(again), "s": seen[-1][1], "stages": seen,
                                  "cpu_s": round(u1["cpu_s"] - u0["cpu_s"], 2)}
        out["peak_rss_mb"] = app.usage()["rss_mb"]
        out["server_cpu_s_total"] = app.usage()["cpu_s"]
    finally:
        app.stop()
    return out


# ---------------------------------------------------------------- report

ROWS = [
    ("Upload, MB/s", ("app", "upload", "mb_per_s"), "up"),
    ("Read the shoot, cold (s)", ("app", "import_cold", "s"), "down"),
    ("  CPU for it (s)", ("app", "import_cold", "cpu_s"), "down"),
    ("Make (s)", ("app", "make", "s"), "down"),
    ("Import pressed -> an edit to play (s)", ("app", "first_preview_s"), "down"),
    ("Session read after Make (ms)", ("app", "session_after_make_ms"), "down"),
    ("Small edit, apply (ms)", ("app", "small_edit_ms", "apply"), "down"),
    ("Small edit, undo (ms)", ("app", "small_edit_ms", "undo"), "down"),
    ("Preview sound, first ask (s)", ("app", "mix", "first_s"), "down"),
    ("The edit made (s of video)", ("app", "edit", "seconds"), ""),
    ("Export (s)", ("app", "export", "s"), "down"),
    ("  CPU for it (s)", ("app", "export", "cpu_s"), "down"),
    ("Same shoot again, read (s)", ("app", "import_warm", "s"), "down"),
    ("Same shoot again, Make (s)", ("app", "make_warm", "s"), "down"),
    ("Same files uploaded again, read (s)", ("app", "import_reupload", "s"), "down"),
    ("  CPU for it (s)", ("app", "import_reupload", "cpu_s"), "down"),
    ("Most memory, server + children (MB)", ("app", "peak_rss_mb"), "down"),
    ("Index, one clip at a time (s)", ("stages", "index_serial_s"), "down"),
    ("Vision on thumbnails (s)", ("stages", "vision", "s"), "down"),
    ("Faces on samples (s)", ("stages", "faces", "s"), "down"),
    ("Sound classifier (s)", ("stages", "sound", "s"), "down"),
    ("Speech, the talking clips tried (s)", ("stages", "speech", "s"), "down"),
]


def dig(d, path):
    for k in path:
        d = (d or {}).get(k) if isinstance(d, dict) else None
    return d


def table(res: dict, other: dict | None = None) -> str:
    lines = []
    for name, path, _ in ROWS:
        a = dig(res, path)
        if other is None:
            lines.append(f"  {name:<42} {a if a is not None else '-'}")
        else:
            b = dig(other, path)
            ch = f"{(b - a) / a * 100:+.0f}%" if isinstance(a, (int, float)) and isinstance(b, (int, float)) and a else ""
            lines.append(f"  {name:<42} {str(a if a is not None else '-'):>10} {str(b if b is not None else '-'):>10}  {ch}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--footage", default=os.environ.get("VIBECUT_BENCH_FOOTAGE"))
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--label", default="run")
    ap.add_argument("--format", default="tall")
    ap.add_argument("--upload", type=int, default=6, help="how many of the files go through /api/upload")
    ap.add_argument("--speech", type=int, default=3)
    ap.add_argument("--no-export", action="store_true")
    ap.add_argument("--no-stages", action="store_true")
    ap.add_argument("--compare", nargs=2)
    ap.add_argument("--tree", default=None, help="the checkout to time (default: this one)")
    ap.add_argument("--perf", default=None, choices=["0", "1"], help="VIBECUT_PERF for the run (0 = the memos off)")
    a = ap.parse_args()
    global ROOT
    if a.tree:
        ROOT = Path(a.tree).resolve()
    if a.perf is not None:
        os.environ["VIBECUT_PERF"] = a.perf

    if a.compare:
        x, y = (json.loads((OUT / f"{n}.json").read_text()) for n in a.compare)
        print(f"  {'':<42} {a.compare[0]:>10} {a.compare[1]:>10}")
        if x["input"]["id"] != y["input"]["id"]:
            print("  NOT THE SAME INPUT: these two runs can't be compared")
        print(table(x, y))
        return 0
    if not a.footage or not os.path.isdir(a.footage):
        print("give --footage <folder of clips>")
        return 2

    man = manifest(a.footage, a.limit)
    load = os.getloadavg()
    res: dict = {"label": a.label, "when": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
                 "dirty": bool(subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True, text=True).stdout.strip()),
                 "machine": {"cpu": platform.processor() or platform.machine(), "cores": os.cpu_count(),
                             "load_before": [round(x, 1) for x in load]},
                 "input": {"id": input_id(man), "clips": len(man), "mb": round(sum(m["bytes"] for m in man) / 1e6, 1),
                           "files": [[m["name"], m["bytes"], m["head"]] for m in man]},
                 "format": a.format, "tree": str(ROOT), "perf_env": os.environ.get("VIBECUT_PERF")}
    print(f"{len(man)} clips, {res['input']['mb']:.0f} MB, input {res['input']['id']}, load {load[0]:.0f}")

    # the Swift helpers are compiled once per machine, not per video: bring the built ones along
    built = Path(os.environ.get("VIBECUT_CACHE", "~/.cache/vibecut")).expanduser() / "bin"

    def scratch(tag: str) -> Path:
        d = Path(tempfile.mkdtemp(prefix=f"vibecut-bench-{tag}-"))
        if built.is_dir():
            shutil.copytree(built, d / "bin")
        return d

    if not a.no_stages:
        d = scratch("stages")
        res["stages"] = stage_profile(man, d, a.speech)
        shutil.rmtree(d, ignore_errors=True)
    d = scratch("app")
    res["app"] = run_app(man, d, a.format, a.upload, not a.no_export)
    shutil.rmtree(d, ignore_errors=True)
    res["machine"]["load_after"] = [round(x, 1) for x in os.getloadavg()]

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{a.label}.json").write_text(json.dumps(res, indent=1))
    print(table(res))
    if "stages" in res:
        print("  steps of the index, summed over the clips:")
        for k, v in res["stages"]["steps"].items():
            print(f"    {k:<32} {v['s']:>8.2f} s  ({v['calls']} calls)")
    print(f"written: {OUT / (a.label + '.json')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
