"""A creative direction through the app: it is in the popup's list, Make with
it lands a directed cut as one undoable turn with its trace, the pick is
remembered, the screening's revision refuses without an export, and Make
with no direction is the old Make (control).

    python tests/test_direct_api.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ["VIBECUT_BED"] = "0"
os.environ["VIBECUT_KNOWLEDGE"] = "/nonexistent.json"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name, cond, got=""):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + str(got) if got != '' else ''}")
    if not cond:
        failures.append(name)


def main() -> int:
    from fastapi.testclient import TestClient
    from tests.test_projects import TMP as PTMP, wait
    from web.backend import app as backend

    SRCS = ["testsrc2=size=640x360:rate=30", "mandelbrot=size=640x360:rate=30", "life=size=640x360:rate=30:mold=10:ratio=0.1",
            "smptebars=size=640x360:rate=30", "rgbtestsrc=size=640x360:rate=30", "gradients=size=640x360:rate=30:speed=0.05",
            "cellauto=size=640x360:rate=30:rule=110", "testsrc=size=640x360:rate=30"]

    def clip2(path, d, src, when):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-f", "lavfi", "-i", f"anoisesrc=d={d}:c=pink:r=16000:a=0.02",
                        "-t", str(d), "-metadata", f"creation_time={when}", "-c:v", "libx264", "-preset", "ultrafast", "-g", "15",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)
        return str(path)
    clips = [clip2(PTMP / f"dr-{i}.mp4", 7 + i % 3, SRCS[i], f"2026-09-20T{8 + (16 * i) // 60:02d}:{(16 * i) % 60:02d}:00") for i in range(8)]

    def make(c, body):
        job = c.post("/api/make", json=body).json()
        for _ in range(600):
            if job.get("stage") in ("done", "error"):
                break
            time.sleep(0.25)
            job = c.get(f"/api/make/{job['id']}").json()
        return job

    with TestClient(backend.app) as c:
        c.post("/api/projects", json={"name": "Directed"})
        wait(c, c.post("/api/import", json={"paths": clips}).json())
        for rec in backend.CLIPS.values():
            for sh in rec.get("shots", []):
                sh["utility"] = False
        setup = c.get("/api/brief/setup").json()
        ids = [t["id"] for t in setup.get("trends", [])]
        check("the popup's list has the directions beside the trendy vibes",
              "dir:auto" in ids and "dir:cinematic" in ids and "montage" in ids, ids)

        job = make(c, {"format": "tall", "look": "cozy", "music": False, "trend": "dir:cinematic"})
        check("Make with a direction finishes", job.get("stage") == "done", job.get("error") or job)
        turns = [t for t in backend.SESSION.turns if not t.undone]
        check("the cut is on the edit as the Make turn", backend.SESSION.board is not None and any(t.text == backend.MAKE_TEXT for t in turns))
        check("the board says it was directed", "Directed" in (backend.SESSION.board or {}).get("structure", ""), (backend.SESSION.board or {}).get("structure", "")[:60])
        check("no later turn re-cut it (no Smoother cuts, no From your profile)",
              not any(t.text in ("Smoother cuts", "From your profile") for t in turns), [t.text for t in turns])
        tr = c.get("/api/make/trace")
        who = next((n for n in tr.json().get("trace", []) if n["step"] == "director"), {}) if tr.status_code == 200 else {}
        check("the trace says who directed it, and that it was free", "rules" in str(who.get("by")) and not who.get("cost"), who.get("by"))
        check("the direction is remembered for next time", c.get("/api/brief/setup").json().get("trend") == "dir:cinematic")
        shots = sum(len(b["shots"]) for b in backend.SESSION.board["beats"])
        r = c.post("/api/screen/revise")
        check("the revision refuses without an export, and changes nothing", r.status_code == 409
              and sum(len(b["shots"]) for b in backend.SESSION.board["beats"]) == shots, r.status_code)
        mk = next(t for t in backend.SESSION.turns if t.text == backend.MAKE_TEXT and not t.undone)
        u = c.post(f"/api/turns/{mk.id}/toggle", json={})
        b = u.json().get("board") if u.status_code == 200 else {}
        check("one Undo takes the directed cut off", u.status_code == 200 and (b is None or "Directed" not in b.get("structure", "")), u.status_code)

        job = make(c, {"format": "tall", "look": "cozy", "music": False, "trend": "classic"})
        check("Classic is still the old Make (control)", job.get("stage") == "done"
              and "Directed" not in (backend.SESSION.board or {}).get("structure", ""), job.get("error") or "")

        # a direction planned by AI is another call than the editor's, with its own price: the estimate
        # gives it, and Make asks that model only when the price agreed was that one (stand-in model, no network)
        from web.backend import cutplan, direct, oai
        asked: list = []
        real_ask = cutplan.ask

        def stand_in(clips_, cut_, fmt_, seconds_, about_, **_k):
            asked.append(1)
            return direct.write(clips_, cut_, fmt_, seconds_, "minimal"), {"model": "stand-in", "cost": 0.04}
        cutplan.ask = stand_in
        os.environ["OPENAI_API_KEY"] = "test-not-a-key"
        try:
            c.post("/api/ai", json={"on": True})
            est = c.get("/api/make/estimate").json()
            check("the estimate gives a direction's own price and frames beside the usual one",
                  est.get("directed", 0) > 0 and est.get("directed_frames", 0) > 0 and "dollars" in est,
                  {k: est.get(k) for k in ("dollars", "directed", "directed_frames")})
            body = {"format": "tall", "look": "cozy", "music": False, "trend": "dir:cinematic"}
            job = make(c, {**body, "ai_ok": round(est["directed"] - 0.01, 3)})
            tr = c.get("/api/make/trace").json()
            who = next((n for n in tr.get("trace", []) if n["step"] == "director"), {})
            check("a Make that agreed to less never asks the model; the rules direct it and the trace says so",
                  job.get("stage") == "done" and not asked and "rules" in str(who.get("by")) and who.get("costs") == est["directed"],
                  f"{asked} {who.get('by')} {job.get('error') or ''}")
            job = make(c, {**body, "ai_ok": est["directed"]})
            tr = c.get("/api/make/trace").json()
            who = next((n for n in tr.get("trace", []) if n["step"] == "director"), {})
            check("one that agreed to the direction's price asks it once (control)",
                  job.get("stage") == "done" and asked == [1] and "model" in str(who.get("by")), f"{asked} {who.get('by')} {job.get('error') or ''}")
        finally:
            cutplan.ask = real_ask
            os.environ["OPENAI_API_KEY"] = ""
            oai.switch(False)

    print("\nALL PASS" if not failures else f"\nFAILED: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
