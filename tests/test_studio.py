"""The Story workspace (StoryStudio.tsx): any scene can be looked at, talked
about and marked by hand, and what the proposal shows is what Make does.

The same day of eight clips as tests/test_director.py. Each claim against a
control:

- every scene is a moment with seconds that exist in one of its clips, in
  the day's order; the few the talk asks about by itself are marked, the
  rest get a plain question of their own;
- a scene the talk would not have asked about can be answered in free
  words: what is read from them is shown as a reading (`by: read`) until she
  confirms it, then it is hers (`by: you`); untouched scenes stay suggestions
  (`by: vibecut`);
- her hand on a scene, with no question answered: the highlight gets a
  larger share of the video than it had, a left-out scene gets none and the
  others' shares still sum to one; "part of the day" takes the mark back;
- a line typed on a scene goes on screen there if it is short enough to be
  a caption, and is kept but not shown if it is not;
- only the last scene can be the ending; a scene that isn't there is a 404;
- Make follows it: the left-out scene's clips are not in the video, the
  typed line is on screen;
- the proposal's words about sound and captions come with the setup.

    python tests/test_studio.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-studio-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
os.environ.setdefault("VIBECUT_TASTE", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name: str, cond, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def main() -> int:
    from fastapi.testclient import TestClient
    from tests.test_director import SRCS, TMP, WHEN, clip
    from tests.test_projects import wait
    from web.backend import app as backend, bed

    paths = [clip(TMP / f"st-{i}.mp4", 7 + i % 3, SRCS[i], WHEN[i]) for i in range(8)]
    real = bed.candidates
    bed.candidates = lambda pace, own, progress=None: ([], "nothing")
    try:
        with TestClient(backend.app) as c:
            c.post("/api/projects", json={"name": "A day"})
            wait(c, c.post("/api/import", json={"paths": paths}).json())
            for rec in backend.CLIPS.values():
                for sh in rec.get("shots", []):
                    sh["utility"] = False
            backend._refresh_catalog()

            print("every scene is a moment")
            d = c.get("/api/director").json()
            ms = d["moments"]
            durs = {cid: float(r.get("duration") or 0) for cid, r in backend.CLIPS.items()}
            check("one per scene, in the day's order", [m["scene"] for m in ms] == [s["id"] for s in d["scenes"]] and len(ms) >= 4,
                  str(len(ms)))
            check("each shows seconds that exist in a clip of its own", all(0 <= m["t0"] < m["t1"] <= durs[m["clip"]] + 0.05 and m["video"].endswith(m["clip"]) for m in ms))
            asked = {a["scene"] for a in d["asks"]}
            free = [m for m in ms if not m["recommended"]]
            check("the talk's own questions are marked; every other scene has a plain one of its own",
                  {m["scene"] for m in ms if m["recommended"]} == asked and free and all(m["id"] == "any:" + m["scene"] and m["question"] for m in free),
                  f"{len(asked)} asked, {len(free)} free")
            check("untouched, a scene is only a suggestion and has a share of the video",
                  all(m["by"] == "vibecut" and m["emphasis"] is None and m["share"] > 0 for m in ms) and abs(sum(m["share"] for m in ms) - 1) < 0.01)
            check("the first and the last say where the day starts and ends", ms[0]["purpose"] == "Where the day starts" and ms[-1]["purpose"] == "Where it ends")

            print("talking about a scene she picked herself")
            a = free[0]
            before = a["share"]
            d = c.post("/api/director/answer", json={"ask": a["id"], "text": "honestly leave it out, it was boring"}).json()
            m = next(x for x in d["moments"] if x["scene"] == a["scene"])
            check("free words are read, and shown as a reading until she says so", m["emphasis"] == "leave_out" and m["by"] == "read" and m["state"] == "answered",
                  json.dumps({k: m[k] for k in ("emphasis", "by", "purpose")}))
            check("a left-out scene gets none of the video; the rest still add up", m["share"] == 0 and before > 0
                  and abs(sum(x["share"] for x in d["moments"]) - 1) < 0.01)
            d = c.post(f"/api/director/scenes/{a['scene']}", json={"emphasis": "leave_out"}).json()
            check("confirmed, it is hers", next(x for x in d["moments"] if x["scene"] == a["scene"])["by"] == "you")

            print("her hand on the proposal")
            b = next(x for x in d["moments"] if x["scene"] not in (a["scene"], d["moments"][-1]["scene"]))
            was = b["share"]
            d = c.post(f"/api/director/scenes/{b['scene']}", json={"emphasis": "highlight"}).json()
            hb = next(x for x in d["moments"] if x["scene"] == b["scene"])
            check("the highlight, by hand: hers, a larger share than before, and Make is told",
                  hb["emphasis"] == "highlight" and hb["by"] == "you" and hb["share"] > was * 1.3 and any("highlight" in w for w in d["will"]),
                  f"{was} -> {hb['share']}")
            d = c.post(f"/api/director/scenes/{b['scene']}", json={"emphasis": "usual"}).json()
            ub = next(x for x in d["moments"] if x["scene"] == b["scene"])
            check("“part of the day” takes it back: a suggestion again, the share as it was", ub["emphasis"] is None and ub["by"] == "vibecut" and ub["fact"] is None
                  and abs(ub["share"] - was) < 0.02, f"{ub['share']}")
            d = c.post(f"/api/director/scenes/{b['scene']}", json={"line": "lunch with mia"}).json()
            lb = next(x for x in d["moments"] if x["scene"] == b["scene"])
            check("a short line typed on a scene goes on screen there", lb["line"] == "lunch with mia" and any("“lunch with mia” goes on screen" in w for w in d["will"]),
                  str(d["will"]))
            long = "we spent the whole afternoon wandering around looking for the one cafe that everyone had told us about"
            other = next(x["scene"] for x in d["moments"] if x["scene"] not in (a["scene"], b["scene"], d["moments"][-1]["scene"]))
            d2 = c.post(f"/api/director/scenes/{other}", json={"line": long}).json()
            l0 = next(x for x in d2["moments"] if x["scene"] == other)
            check("a long one is kept with the scene, not put on screen", l0["said"] == long and l0["line"] == "")
            d2 = c.post(f"/api/director/scenes/{other}", json={"line": ""}).json()
            check("…and emptied, it is no answer at all", next(x for x in d2["moments"] if x["scene"] == other)["fact"] is None)
            r = c.post(f"/api/director/scenes/{b['scene']}", json={"emphasis": "quiet"})
            check("only the last scene can be the ending", r.status_code == 422, r.text[:80])
            r = c.post(f"/api/director/scenes/{d['moments'][-1]['scene']}", json={"emphasis": "quiet"})
            check("…and the last one can", r.status_code == 200 and r.json()["moments"][-1]["emphasis"] == "quiet")
            check("a scene that isn't there is a 404, a made-up purpose a 422",
                  c.post("/api/director/scenes/scnope", json={"emphasis": "highlight"}).status_code == 404
                  and c.post(f"/api/director/scenes/{b['scene']}", json={"emphasis": "best"}).status_code == 422)
            check("an answer to a scene that isn't there is refused too", c.post("/api/director/answer", json={"ask": "any:scnope", "text": "hi"}).status_code == 404)

            print("the proposal's words, and Make")
            st = c.get("/api/brief/setup").json()
            dr = st.get("direction") or {}
            check("the setup says the title, the music it will look for and the captions", dr.get("title") and "beats a minute" in dr.get("music", "")
                  and dr.get("moods") and "captions" in dr.get("captions", "").lower(), json.dumps(dr)[:200])
            from web.backend import cut, director
            scs = director.scenes(backend.CLIPS, cut.for_story(backend.PLAN["plan"]))
            out_clips = set(next(s for s in scs if s["id"] == a["scene"])["clips"])
            job = c.post("/api/make", json={"format": "short", "look": "cozy", "music": False}).json()
            for _ in range(900):
                if job.get("stage") in ("done", "error"):
                    break
                time.sleep(0.25)
                job = c.get(f"/api/make/{job['id']}").json()
            s = c.get("/api/session").json()
            on_board = {e["id"].split(":")[0] for bt in backend.SESSION.board["beats"] for e in bt["shots"] if e.get("id")}
            words = [o.get("text") for o in s["overlays"]["items"]]
            check("Make follows the proposal: the left-out scene is not in the video, the typed line is on screen",
                  job.get("stage") == "done" and not (on_board & out_clips) and "lunch with mia" in words, f"{job.get('error')} {words}")
    finally:
        bed.candidates = real
    print(f"\n{'FAILED: ' + ', '.join(failures) if failures else 'all passed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
