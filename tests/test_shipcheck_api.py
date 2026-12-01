"""The check of the exported file, through the app.

The rules have their own pairs (tests/test_shipcheck.py). This is the path
a creator takes: a real project, the real default story, an export started
the way the browser starts one (frames, a schedule, what was drawn where),
then the check.

- An export the app made itself comes back clean, and says what it checked.
- The check is on the project's record as a `ship_check` event, once.
- When the saved file is damaged afterwards (the edit untouched), the check
  finds it, calls it the file's fault and offers to export again; the export
  made again is said to be right, and the edit has not changed.
- A caption the browser said it drew but never sent a frame for is missing.

    python tests/test_shipcheck_api.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-shipapi-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def said(rep: dict) -> str:
    return "; ".join(f"{n['at']} {n['check']} ({n['title']})" for n in rep["notes"]) or "nothing"


def main() -> int:
    from fastapi.testclient import TestClient
    from tests.test_projects import TMP as PTMP, clip, wait
    from tests.test_shipcheck import png
    from web.backend import app as backend

    a = clip(PTMP / "sc-a.mp4", 6, "0xff8a1e", "0x2a3440", "'325+40*sin(t)'", "2026-09-20T08:10:00")
    b = clip(PTMP / "sc-b.mp4", 7, "0x1ec8ff", "0x203028", "'120+30*t'", "2026-09-20T11:05:00")
    box = [0.2, 0.6, 0.5, 0.08]
    with TestClient(backend.app) as c:
        c.post("/api/projects", json={"name": "Ship"})
        wait(c, c.post("/api/import", json={"paths": [a, b]}).json())
        c.post("/api/brief/auto", json={"format": "wide", "look": "clean"})
        c.post("/api/cut/approve", json={})
        s = c.get("/api/session").json()
        s = c.post("/api/chat", json={"message": s["brief"]["message"], "style": s["brief"]["style"]}).json()
        s = c.post("/api/ops", json={"ops": [{"op": "choose_option", "option": s["proposals"]["options"][0]["key"]}], "label": "pick"}).json()
        turns = len(s["turns"])

        def export(drawn, schedule, after=None, frame=True):
            job = c.post("/api/export", json={"music": False}).json()
            if frame:
                p = Path(os.environ["VIBECUT_CACHE"]) / "cap.png"
                png(p, job["size"]["w"], job["size"]["h"], tuple(box))
                c.post(f"/api/export/{job['id']}/frames/0", content=p.read_bytes())
            job = c.post(f"/api/export/{job['id']}/start", json={
                "schedule": schedule, "drawn": drawn, "left": {"words": 0, "art": 0, "music": False},
                "safe": {"l": 0.07, "r": 0.07, "t": 0.08, "b": 0.09}}).json()
            for _ in range(800):
                if job["stage"] in ("done", "error"):
                    break
                time.sleep(0.25)
                job = c.get(f"/api/export/{job['id']}").json()
            return job

        def checked(jid, after=None):
            st = c.post(f"/api/export/{jid}/check", json={"after": after}).json()
            for _ in range(400):
                if st["stage"] != "checking":
                    break
                time.sleep(0.25)
                st = c.get(f"/api/export/{jid}/check").json()
            return st

        cap = {"id": "o1", "what": "words", "kind": "caption", "text": "good morning", "start": 0.5, "end": 2.5, "box": box}
        job = export([cap], [{"frame": 0, "start": 0.5, "end": 2.5}])
        check("exported", job["stage"] == "done", job.get("error") or "")
        jid = job["id"]
        check("not asked for yet: no check to read", c.get(f"/api/export/{jid}/check").status_code == 404)
        st = checked(jid)
        rep = st["report"] or {}
        check("the app's own export of the default story comes back clean", st["stage"] == "done" and not rep.get("notes"),
              st.get("error") or said(rep))
        keys = {x["key"] for x in rep.get("checked", [])}
        check("...having checked the picture, the sound and the caption in the file",
              {"frame_size", "length", "black", "clipping", "silence", "missing_words", "words_frame"} <= keys, ", ".join(sorted(keys)))
        print("    " + rep.get("headline", ""))
        for u in rep.get("unchecked", []):
            print("    not checked: " + u["label"])
        events = [e for e in backend.PROJECT["p"].events if e.get("kind") == "ship_check"]
        check("the check is on the project's record, against its export", len(events) == 1 and events[0]["job"] == jid
              and events[0]["export"] == 0 and events[0]["verdict"] == "ok" and events[0]["planned"], str(events)[:200])
        checked(jid)
        c.get(f"/api/export/{jid}/check")
        check("...once, however often it is read", len([e for e in backend.PROJECT["p"].events if e.get("kind") == "ship_check"]) == 1)

        # the saved file goes wrong after the fact; the edit is as it was
        j2 = export([cap], [{"frame": 0, "start": 0.5, "end": 2.5}])
        good = j2["path"]
        tmp = good + ".tmp.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", good, "-vf", "drawbox=c=black:t=fill:enable='between(n,100,117)'",
                        "-fps_mode", "passthrough", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
                        "-c:a", "copy", tmp], check=True)
        os.replace(tmp, good)
        st = checked(j2["id"])
        rep = st["report"] or {}
        n = [x for x in rep.get("notes", []) if x["check"] == "black"]
        check("a file that went black for 18 frames is found, as the file's fault", len(n) == 1 and abs(n[0]["t"] - 100 / 30) < 0.04
              and abs(n[0]["value"] - 0.6) < 0.04 and n[0]["whose"] == "file" and len(rep["notes"]) == 1, said(rep))
        check("...and exporting again is offered, with why", rep.get("repair", {}).get("can") and "nothing in your edit changes" in rep["repair"]["why"],
              str(rep.get("repair")))
        j3 = export([cap], [{"frame": 0, "start": 0.5, "end": 2.5}])
        st = checked(j3["id"], after=j2["id"])
        rep = st["report"] or {}
        check("the export made again is clean, and says the first one's fault is gone", not rep.get("notes") and rep.get("again", {}).get("fixed"),
              said(rep) + " | " + str(rep.get("again")))
        ev = [e for e in backend.PROJECT["p"].events if e.get("kind") == "ship_check"]
        check("both checks are on the record: the fault with its number, then the fix",
              len(ev) == 3 and ev[1]["repair"] and ev[1]["notes"][0]["check"] == "black" and ev[2]["again"] is True, str(ev[1:])[:260])
        check("the edit itself was never touched", len(c.get("/api/session").json()["turns"]) == turns)

        # the browser said it drew a caption, and no frame for it ever arrived
        j4 = export([{**cap, "id": "o2", "text": "lunch", "start": 3.0, "end": 4.0}], [], frame=False)
        rep = checked(j4["id"])["report"] or {}
        n = [x for x in rep.get("notes", []) if x["check"] == "missing_words"]
        check("a caption with no frame behind it is found missing, by its words", len(n) == 1 and "lunch" in n[0]["title"]
              and abs(n[0]["t"] - 3.0) < 0.01, said(rep))

    print(f"\n{'ALL PASS' if not failures else str(len(failures)) + ' FAILED: ' + ', '.join(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
