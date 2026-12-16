"""'In the order I filmed it', said in the Story talk, is heard and done.

sarah, 2026-12-06, typed under the talk's question about one night scene:
"can you not just follow chronological order". The app answered with its
next question; nothing in the cut changed. Checked, each against a control
that differs in one respect:

- the reader: her sentence, a complaint ("why is it out of order") and
  "don't mix it up" ask for the order; "in order to" doesn't; saying it
  doesn't need to be in order gives the order back;
- through the app, on a vlog Make (a teaser, a hook lifted out of its stop):
  the same Make without the words is out of filming order; with them, the
  answer comes back at once with a sentence saying what it does, the cut
  there is is put in filming order as one turn Undo takes back, and the
  next Make is in filming order from its first shot to its last;
- the words are only about the whole video: they don't become a caption or
  get read as about the night scene, and with AI agreed for the talk they
  are not sent to it (an ordinary answer is: the control);
- 'not what I meant' takes the order back, and the next Make is cut as
  before;
- an answer the rules can't act on says so under it, instead of the
  next question alone.

    python tests/test_told_order.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-order-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
os.environ.setdefault("VIBECUT_TASTE", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_director import SRCS, clip  # noqa: E402  (the same seeded synthetic day)

TMP = Path(os.environ["VIBECUT_CACHE"]) / "fixtures"
TMP.mkdir(parents=True, exist_ok=True)
# one stop every hour or so, so a vlog Make has a teaser of later stops and a hook lifted out of one
WHEN = ["09:00", "10:30", "12:00", "13:30", "15:00", "16:30", "18:00", "21:29"]
failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def reader() -> None:
    from web.backend import director
    print("the reader")
    her = "can you not just follow chronological order"
    check("her own sentence asks for the order it was filmed", director.read_wants(her) == {"order": "time"})
    check("and it is read as nothing about its scene (no highlight, nothing left out)", director.read_means(her, "unclear") == {})
    for t in ("keep it in the order i filmed it", "why is it out of order", "dont mix it up", "chronologically please",
              "just keep everything in order"):
        check(f"'{t}' asks for it too", director.read_wants(t) == {"order": "time"}, json.dumps(director.read_wants(t)))
    for t in ("we went there in order to eat", "the best part of the night", "we filmed this at night"):
        check(f"'{t}' asks for nothing", director.read_wants(t) == {}, json.dumps(director.read_wants(t)))
    for t in ("it doesn't have to be in order", "any order is fine", "mix it up"):
        check(f"'{t}' gives the order back", director.read_wants(t) == {"order": "free"})


def api() -> None:
    from fastapi.testclient import TestClient
    from tests.test_projects import wait
    from web.backend import app as backend, bed, chrono, director, oai

    paths = [clip(TMP / f"or-{i}.mp4", 7 + i % 3, SRCS[i], WHEN[i]) for i in range(8)]
    real = bed.candidates
    bed.candidates = lambda pace, own, progress=None: ([], "nothing")

    def make(c):
        job = c.post("/api/make", json={"format": "tall", "look": "cozy", "music": False}).json()
        for _ in range(900):
            if job.get("stage") in ("done", "error"):
                break
            time.sleep(0.25)
            job = c.get(f"/api/make/{job['id']}").json()
        return job

    def times() -> list:
        """When each moment on the board was filmed, in the order the board plays them (teaser glimpses too)."""
        cat = backend.CATALOG["cat"]
        out = []
        for bt in backend.SESSION.board["beats"]:
            for e in bt["shots"]:
                s = cat.shots.get(e["id"])
                if s is not None and s.when is not None:
                    out.append(s.when + timedelta(seconds=float(e.get("start", s.start)) - float(s.start)))
        return out

    def ordered() -> bool:
        ts = times()
        return len(ts) > 2 and all(a <= b for a, b in zip(ts, ts[1:]))

    try:
        with TestClient(backend.app) as c:
            c.post("/api/projects", json={"name": "A day in order"})
            wait(c, c.post("/api/import", json={"paths": paths}).json())
            for rec in backend.CLIPS.values():
                for sh in rec.get("shots", []):
                    sh["utility"] = False
            backend._refresh_catalog()

            print("a vlog Make with nothing said (the control)")
            job = make(c)
            check("made", job.get("stage") == "done", str(job.get("error")))
            board0 = json.dumps(backend.SESSION.board["beats"])
            check("it is not in filming order (a teaser, a hook lifted out of its stop)", not ordered(),
                  " · ".join(f"{t:%H:%M}" for t in times()))

            d = c.get("/api/director").json()
            night = d["asks"][-1]
            print("she types it under the question about the night")
            r = c.post("/api/director/answer", json={"ask": night["id"], "text": "can you not just follow chronological order"})
            d = r.json()
            w = next((x for x in d["wants"] if x["what"] == "order"), None)
            f = next((x for x in d["facts"] if x["ask"] == night["id"]), None)
            check("answered at once, with a sentence saying what it does",
                  r.status_code == 200 and w is not None and w["value"] == "time" and w["says"].startswith("Got it: your clips stay in the order you filmed them"),
                  json.dumps(w))
            check("and what it did to the cut she has", w is not None and "I put the cut you have in the order you filmed it" in w["says"]
                  and "Undo puts it back" in w["says"], (w or {}).get("says", ""))
            check("the cut she has is now in filming order", ordered(), " · ".join(f"{t:%H:%M}" for t in times()))
            turn = next((t for t in reversed(backend.SESSION.turns) if t.text == backend.ORDER_TEXT), None)
            check("as one turn of its own", turn is not None and not turn.undone and all(o["op"] in ("move_shot", "move_beat", "drop_beat") for o in turn.ops))
            check("her words stay with the question, marked as about the whole video, not read as about the night",
                  f is not None and f["want"] == "order" and f["means"] == {} and w["fact"] == f["id"])
            check("they don't become a caption", not any("chronological" in x for x in d["will"] if x.startswith("“")), json.dumps(d["will"]))
            check("what Make will do says it first", d["will"] and d["will"][0].startswith("In the order you filmed it"), json.dumps(d["will"][:1]))
            s = c.post(f"/api/turns/{turn.id}/toggle", json={}).json()
            check("Undo puts the cut back as it was", json.dumps(backend.SESSION.board["beats"]) == board0 and not ordered())
            c.post(f"/api/turns/{turn.id}/toggle", json={})
            check("and Redo brings the order back", ordered())

            print("the next Make follows it")
            job = make(c)
            check("made", job.get("stage") == "done", str(job.get("error")))
            check("in filming order from the first shot to the last", ordered(), " · ".join(f"{t:%H:%M}" for t in times()))
            check("no preview of later moments", not any(bt["id"] == "rt" for bt in backend.SESSION.board["beats"]))
            made = next(t for t in reversed(backend.SESSION.turns) if t.text == backend.MAKE_TEXT)
            check("the reply says so", "In the order you filmed it" in made.reply, made.reply[-200:])
            ev = next(e for e in reversed(backend.PROJECT["p"].events) if e.get("kind") == "make")
            check("and the make is recorded with it", ev["director"].get("order") == "time", json.dumps(ev["director"]))
            ovs = c.get("/api/session").json()["overlays"]["items"]
            check("her instruction is not on screen", not any("chronological" in (o.get("text") or "") for o in ovs))

            print("'not what I meant'")
            d = c.post("/api/director/unwant", json={"what": "order"}).json()
            f = next(x for x in d["facts"] if x["ask"] == night["id"])
            check("the order goes, and her words are an ordinary answer again", d["wants"] == [] and not f["want"])
            check("which, too long for a caption and saying nothing the rules act on, says so under it",
                  (f["does"] or "").startswith("I kept that with") and "doesn't change the cut" in f["does"], f["does"] or "")
            job = make(c)
            check("and the next Make is cut as before, out of filming order", job.get("stage") == "done" and not ordered(),
                  " · ".join(f"{t:%H:%M}" for t in times()))

            print("said about the whole video")
            d = c.post("/api/director/answer", json={"ask": None, "text": "keep it in the order i filmed it"}).json()
            w = next((x for x in d["wants"] if x["what"] == "order"), None)
            check("from the whole-video box too, said back under it", w is not None and w["fact"] == "story" and w["value"] == "time"
                  and d["story"] and ordered(), json.dumps(w))
            d = c.post("/api/director/answer", json={"ask": None, "text": "it doesn't have to be in order"}).json()
            w = next((x for x in d["wants"] if x["what"] == "order"), None)
            check("and giving the order back is said back too", w is not None and w["value"] == "free" and w["says"].startswith("Got it: I'll order it"))
            c.post("/api/director/unwant", json={"what": "order"})

            print("a short answer says where it goes")
            other = d["asks"][0]
            d = c.post("/api/director/answer", json={"ask": other["id"], "text": "coffee first"}).json()
            f = next(x for x in d["facts"] if x["ask"] == other["id"])
            check("“coffee first” goes on screen, and it says so under it", (f["does"] or "").startswith("“coffee first” goes on screen over"), f["does"] or "")

            print("with AI agreed for the talk, an instruction isn't sent to it")
            sent: list[str] = []
            real_on, real_read = oai.enabled, director.read_answer
            oai.enabled = lambda: True

            def stand_in(scs, q, f, st, may_follow):
                sent.append(f["text"])
                return {"means": {}, "read": None, "line": "", "follow": ""}, {"cost": 0.001, "model": "stand-in"}
            director.read_answer = stand_in
            try:
                c.post("/api/director/mode", json={"mode": "talk", "ai_ok": 0.2})
                mid = d["asks"][1]
                c.post("/api/director/answer", json={"ask": mid["id"], "text": "please keep everything in order"})
                check("the instruction was heard by the rules alone, nothing spent", sent == [], json.dumps(sent))
                c.post("/api/director/answer", json={"ask": mid["id"], "text": "we walked to the park after lunch and it rained"})
                check("an ordinary answer is still read by it (the control)", sent == ["we walked to the park after lunch and it rained"], json.dumps(sent))
            finally:
                oai.enabled, director.read_answer = real_on, real_read

            print("the module alone")
            ops_, said = chrono.ops(backend.SESSION.board, backend.CATALOG["cat"])
            check("on a cut already in order it changes nothing and says so", (not ops_ and "already" in said) or not ordered(), said)
    finally:
        bed.candidates = real


def main() -> int:
    reader()
    api()
    print(f"\n{len(failures)} failed" + (": " + ", ".join(failures) if failures else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
