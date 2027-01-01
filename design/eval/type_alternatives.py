"""The same clips and the same words in several caption fonts, through the real
app: one video per font and frame, exported as the creator exports it (the
browser draws the words), then the same moments taken from the player and from
the finished file, side by side, so what was seen is what came out.

    python design/eval/type_alternatives.py --clips <folder> --plan plan.json --out <folder> \
        [--faces apple-system,helvetica-neue,inter] [--frames wide,tall] [--port 8799] [--chrome <binary>]

plan.json: {"shots": [{"file", "start", "end"}], "words": [{"kind", "text", "sub"?, "shot": n, "at", "dur"}],
            "look": [seconds to compare]}
Starts its own server on its own cache (--out/cache) with the AI and the online music off,
and stops it. Needs ffmpeg, node 22+ and a built frontend. Nothing it reads is changed.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", required=True)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--faces", default="apple-system,helvetica-neue,inter")
    ap.add_argument("--frames", default="wide,tall")
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--chrome", default="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    a = ap.parse_args()
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    plan = json.loads(Path(a.plan).read_text())
    base = f"http://127.0.0.1:{a.port}"
    env = {**os.environ, "VIBECUT_PORT": str(a.port), "VIBECUT_CACHE": str(out / "cache"),
           "VIBECUT_EXPORTS": str(out / "exports"), "VIBECUT_BED": "0", "OPENAI_API_KEY": "", "ANTHROPIC_API_KEY": ""}

    def call(path: str, body: dict | None = None) -> dict:
        req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.loads(r.read())

    sys.path.insert(0, str(ROOT))
    from web.backend.indexer import clip_id
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "web.backend.app:app", "--port", str(a.port)],
                           cwd=str(ROOT), env=env, stdout=open(out / "server.log", "w"), stderr=subprocess.STDOUT)
    try:
        for _ in range(240):
            try:
                call("/api/projects")
                break
            except OSError:
                time.sleep(0.5)
        made = []
        for fmt in a.frames.split(","):
            for face in a.faces.split(","):
                pid = call("/api/projects", {"name": f"{face} {fmt}"})["project"]["id"]
                job = call("/api/import", {"paths": [str(Path(a.clips).resolve() / x["file"]) for x in plan["shots"]]})
                for _ in range(600):
                    if job.get("stage") in ("done", "error"):
                        break
                    time.sleep(0.5)
                    job = call(f"/api/jobs/{job['id']}")
                time.sleep(1)
                beats = [{"id": f"p{n}", "title": f"Part {n + 1}", "detail": "", "shots": [
                    {"id": f"{clip_id(str(Path(a.clips).resolve() / x['file']))}:0", "start": x["start"], "end": x["end"], "fill": True}]}
                    for n, x in enumerate(plan["shots"])]
                ops = [{"op": "choose_option", "option": "manual",
                        "snapshot": {"option": "manual", "name": f"{face} {fmt}", "structure": "", "beats": beats}}]
                ops += [{"op": "add_overlay", "kind": w["kind"], "text": w["text"], "sub": w.get("sub", ""),
                         "beat": f"p{w['shot']}", "at": w["at"], "dur": w["dur"]} for w in plan["words"]]
                ops.append({"op": "overlay_style", "typeface": face})
                r = call("/api/ops", {"ops": ops, "label": "the same words"})
                call("/api/format", {"format": fmt})
                made.append({"pid": pid, "face": face, "fmt": fmt})
                print(face, fmt, json.dumps(r.get("turn") or "")[:300], flush=True)
        (out / "jobs.json").write_text(json.dumps({"base": base, "made": made, "look": plan["look"], "out": str(out), "chrome": a.chrome}))
        subprocess.run(["node", str(Path(__file__).with_name("type_alternatives.cjs")), str(out / "jobs.json")], check=True)
        for m in json.loads((out / "made.json").read_text()):
            call(f"/api/projects/{m['pid']}/open", {})
            job = call(f"/api/export/{m['job']}")
            name = f"{m['face']}-{m['fmt']}"
            os.replace(job["path"], out / f"{name}.mp4")
            for t in plan["look"]:
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / f"{name}.mp4"), "-ss", f"{t}", "-frames:v", "1",
                                str(out / f"{name}-{t:g}-file.png")], check=True)
            print(name, job["stage"], job.get("notes"), flush=True)
    finally:
        srv.terminate()
        srv.wait(timeout=30)
    return 0


if __name__ == "__main__":
    sys.exit(main())
