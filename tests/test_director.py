"""The Director: what she says about the footage changes the cut, and her
voice is hers until she says otherwise.

A shoot of eight clips over a day: three filmed together in the morning
(one scene), five more an hour or two apart. Checked, each against a
control that differs in one respect:

- scenes are the stops of the day, each with its clips; the questions are
  few, each about seconds that exist in a clip, the ending last;
- free words are read only where they say it outright ("the highlight" /
  "leave it out" / neither), and what was read is marked as read;
- the selector: the same shoot with and without a boost on one scene --
  the hook moves to it and it gets more of the picks;
- through the app: a scene called the highlight opens the made video, a
  scene left out is not in it, a short line she typed is on screen, and
  the same Make without the talk does none of that;
- consent: a spoken answer is heard and kept, and is NOT on the video
  until she approves it; approved, it lands as its own undoable turn;
  forgetting the answer deletes the recording;
- the talk survives closing the project; the state's version moves with
  every turn and undo.

    python tests/test_director.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-director-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
os.environ.setdefault("VIBECUT_TASTE", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TMP = Path(os.environ["VIBECUT_CACHE"]) / "fixtures"
TMP.mkdir(parents=True, exist_ok=True)
failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


# Every source that draws from chance is seeded (life, gradients, cellauto, and the noise under each
# clip): unseeded, the pictures differed run to run, so which scene measured as "the strongest moment"
# and which as "seen only once" swapped between runs, and the talk below was about different questions.
SRCS = ["testsrc2=size=640x360:rate=30", "mandelbrot=size=640x360:rate=30", "life=size=640x360:rate=30:mold=10:ratio=0.1:seed=7",
        "smptebars=size=640x360:rate=30", "rgbtestsrc=size=640x360:rate=30", "gradients=size=640x360:rate=30:speed=0.05:seed=7",
        "cellauto=size=640x360:rate=30:rule=110:seed=7", "testsrc=size=640x360:rate=30"]
# three together in the morning, then one every couple of hours
WHEN = ["10:00", "10:03", "10:06", "12:00", "14:00", "16:00", "18:00", "20:00"]


def clip(path: Path, dur: float, src: str, when: str) -> str:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-f", "lavfi", "-i", f"anoisesrc=d={dur}:c=pink:r=16000:a=0.02:seed=7",
                    "-t", str(dur), "-metadata", f"creation_time=2026-09-20T{when}:00", "-c:v", "libx264", "-preset", "ultrafast", "-g", "15",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)
    return str(path)


def main() -> int:
    from web.backend import director

    print("free words are read only where they say it outright")
    check("'the highlight' is read as the highlight", director.read_means("honestly this was the highlight of my day") == {"highlight": True})
    check("'leave it out' is read as leaving it out", director.read_means("ugh leave this out please") == {"leave_out": True})
    check("neither is read as nothing", director.read_means("we went to get coffee after class") == {})
    check("leaving out wins over praise in the same breath", director.read_means("the best part was leaving, skip this") == {"leave_out": True})
    check("'quiet' means a quiet ending only when the ending is asked about",
          director.read_means("keep it quiet", "ending") == {"ending": "quiet"} and director.read_means("keep it quiet", "highlight") == {})
    check("a tap means what its button says; an unknown one means nothing was tapped",
          director.chip_means("highlight", "out") == {"leave_out": True} and director.chip_means("highlight", "part") == {}
          and director.chip_means("highlight", "nope") is None)

    api()
    print()
    print("all passed" if not failures else f"{len(failures)} failed: {failures}")
    return 1 if failures else 0


def api() -> None:
    from fastapi.testclient import TestClient
    from tests.test_projects import wait
    from web.backend import app as backend, bed, cut, director, select as sel, speech
    from web.backend import projects as pj

    paths = [clip(TMP / f"dr-{i}.mp4", 7 + i % 3, SRCS[i], WHEN[i]) for i in range(8)]
    real = bed.candidates
    bed.candidates = lambda pace, own, progress=None: ([], "nothing")

    def make(c, **more):
        job = c.post("/api/make", json={"format": "short", "look": "cozy", "music": False, **more}).json()
        for _ in range(900):
            if job.get("stage") in ("done", "error"):
                break
            time.sleep(0.25)
            job = c.get(f"/api/make/{job['id']}").json()
        return job

    def board_clips() -> list[str]:
        return [e["id"].split(":")[0] for bt in backend.SESSION.board["beats"] for e in bt["shots"] if e.get("id")]

    def strips() -> list[dict]:
        return [x for x in (backend.SESSION.board.get("sound") or {}).get("strips") or [] if x.get("role") == "voice"]

    try:
        with TestClient(backend.app) as c:
            pid = c.post("/api/projects", json={"name": "A day"}).json()["project"]["id"]
            wait(c, c.post("/api/import", json={"paths": paths}).json())
            for rec in backend.CLIPS.values():
                for sh in rec.get("shots", []):
                    sh["utility"] = False
            backend._refresh_catalog()
            by_name = {Path(r["path"]).name: cid for cid, r in backend.CLIPS.items()}
            morning = {by_name[f"dr-{i}.mp4"] for i in range(3)}

            print("scenes and questions")
            d = c.get("/api/director").json()
            cut_now = cut.for_story(backend.PLAN["plan"])
            shots = director.shots_of(backend.CLIPS, cut_now)
            scs = director.scenes(backend.CLIPS, cut_now, None, shots)
            kept = {s.clip_id for s in shots}        # the rough cut may leave a clip out; the talk is about what's kept
            check("one scene per stop of the day, the three filmed together as one, every kept clip in exactly one",
                  len(scs) == len(kept) - 2 and set(scs[0]["clips"]) == morning and [s["n"] for s in scs] == list(range(len(scs)))
                  and sorted(c_ for s in scs for c_ in s["clips"]) == sorted(kept),
                  json.dumps([(s["title"], len(s["clips"]), s["time"]) for s in scs]))
            check("the opening says what the footage looks like, then asks", "8 clips" in d["opening"] and d["opening"].endswith("?"), d["opening"])
            asks = d["asks"]
            durs = {cid: r["duration"] for cid, r in backend.CLIPS.items()}
            check("a few questions, one per scene, the ending last",
                  1 < len(asks) <= director.ASK_MAX and len({a["scene"] for a in asks}) == len(asks)
                  and asks[-1]["kind"] == "ending" and asks[-1]["scene"] == scs[-1]["id"], json.dumps([(a["kind"], a["title"]) for a in asks]))
            check("each is about seconds that exist in a clip of that scene, and says why it's asked",
                  all(0 <= a["t0"] < a["t1"] <= durs[a["clip"]] + 0.05 and a["t1"] - a["t0"] <= director.PREVIEW_S + 0.01 and a["why"]
                      and a["clip"] in next(s for s in scs if s["id"] == a["scene"])["clips"] for a in asks))
            check("nothing is said yet, so nothing changes", d["facts"] == [] and d["will"] == [] and d["story"] is None)

            print("the selector follows what she called the highlight")
            base = sel.choose(shots, backend.CLIPS, 6)
            hook0 = base.hook[0].shot.clip_id
            # a scene that isn't where the hook came from: the picture alone wouldn't open on it
            target = next(s for s in scs if hook0 not in s["clips"])
            boost = {s.id: director.HIGHLIGHT_W for s in shots if s.clip_id in target["clips"]}
            got = sel.choose(shots, backend.CLIPS, 6, boost=boost, lift=director.HIGHLIGHT_LIFT)
            check("the hook moves to it (control: it wasn't the hook)", got.hook[0].shot.clip_id in target["clips"] and hook0 not in target["clips"])
            # screen time: the same sessions and the same number of picks, one session lifted
            groups = sel.sessions_of(shots)
            k = next(i for i, g in enumerate(groups) if any(x.clip_id in morning for x in g))
            n_small = len(groups)                     # one pick each is all the footage alone earns here
            q0 = sel.quotas(groups, n_small)
            q1 = sel.quotas(groups, n_small, [1.0 + director.HIGHLIGHT_LIFT * (i == k) for i in range(len(groups))])
            check("a highlight session is given more picks than its footage alone earned, the others none fewer",
                  q1[k] > q0[k] and all(b >= a for a, b in zip(q0, q1)), f"{q0} -> {q1}")
            lifted = sel.choose(shots, backend.CLIPS, n_small, boost={s.id: director.HIGHLIGHT_W for s in shots if s.clip_id in morning},
                                lift=director.HIGHLIGHT_LIFT)
            n0 = sum(p.shot.clip_id in morning for p in sel.choose(shots, backend.CLIPS, n_small).sessions[k])
            n1 = sum(p.shot.clip_id in morning for p in lifted.sessions[k])
            check("and the cut takes them", n1 > n0, f"{n0} -> {n1}")
            check("and every boosted pick says why", all("you said" in p.why for p in lifted.picks if p.shot.clip_id in morning), lifted.picks[0].why)

            print("a Make with no talk (the control)")
            job = make(c)
            check("made", job.get("stage") == "done", str(job.get("error")))
            plain = board_clips()
            first0 = plain[0]
            reply0 = backend.SESSION.turns[-1].reply if backend.SESSION.turns else ""
            made0 = next(t for t in reversed(backend.SESSION.turns) if t.text == backend.MAKE_TEXT)
            check("every scene is in it, and nothing is claimed from a talk",
                  all(any(cid in plain for cid in s["clips"]) for s in scs) and "From what you told me" not in made0.reply, made0.reply[-120:])
            v0 = c.get("/api/session").json()["version"]

            print("the talk")
            # the highlight: a scene the plain cut did not open on; left out: another, not the ending
            body = [a for a in asks if a["kind"] != "ending"]
            hi = next((a for a in body if first0 not in next(s for s in scs if s["id"] == a["scene"])["clips"]), body[0])
            out = next(a for a in body if a["id"] != hi["id"])
            hi_clips = set(next(s for s in scs if s["id"] == hi["scene"])["clips"])
            out_clips = set(next(s for s in scs if s["id"] == out["scene"])["clips"])
            r = c.post("/api/director/answer", json={"ask": hi["id"], "text": "nine hours of this and i loved it, the highlight for sure"})
            f_hi = next(f for f in r.json()["facts"] if f["ask"] == hi["id"])
            check("words that say it outright are read, and marked as read, not said",
                  r.status_code == 200 and f_hi["means"] == {"highlight": True} and f_hi["read"] == "rules" and f_hi["said"] == "typed", json.dumps(f_hi))
            r = c.post("/api/director/answer", json={"ask": out["id"], "chip": "out"})
            f_out = next(f for f in r.json()["facts"] if f["ask"] == out["id"])
            check("a tap is an answer with no words", f_out["means"] == {"leave_out": True} and f_out["read"] == "chip" and f_out["text"] == "")
            end = asks[-1]
            d = c.post("/api/director/answer", json={"ask": end["id"], "text": "what a day"}).json()
            d = c.post("/api/director/answer", json={"ask": None, "text": "A long day of class and then practice."}).json()
            check("the questions know they were answered", sum(a["state"] == "answered" for a in d["asks"]) == 3 and d["story"]["text"].startswith("A long day"))
            check("what it will change is said before anything is made",
                  any("highlight" in w for w in d["will"]) and any(w.startswith("Left out") for w in d["will"])
                  and any("what a day" in w for w in d["will"]), json.dumps(d["will"]))
            check("an answer needs words or a tap", c.post("/api/director/answer", json={"ask": hi["id"]}).status_code == 422)
            check("a question about footage that isn't there is refused", c.post("/api/director/answer", json={"ask": "highlight:scnope", "chip": "out"}).status_code == 404)
            # taking back what was read into her words leaves the words
            d2 = c.post(f"/api/director/facts/{f_hi['id']}", json={"means": {}}).json()
            f2 = next(f for f in d2["facts"] if f["id"] == f_hi["id"])
            check("'not what I meant' clears the reading and keeps her words", f2["means"] == {} and f2["text"] == f_hi["text"] and not any("highlight" in w for w in d2["will"]))
            c.post(f"/api/director/facts/{f_hi['id']}", json={"means": {"highlight": True}})

            print("a Make with the talk")
            job = make(c)
            check("made", job.get("stage") == "done", str(job.get("error")))
            now = board_clips()
            made = next(t for t in reversed(backend.SESSION.turns) if t.text == backend.MAKE_TEXT)
            check("the scene she called the highlight opens the video (the plain cut opened elsewhere)",
                  now[0] in hi_clips and first0 not in hi_clips, f"{now[0]} vs {first0}")
            check("the scene she left out is not in it (it was in the plain cut)",
                  not (set(now) & out_clips) and bool(set(plain) & out_clips))
            ovs = c.get("/api/session").json()["overlays"]["items"]
            check("her short line is on screen, as typed", any("what a day" in (o.get("text") or "") for o in ovs), json.dumps([o.get("text") for o in ovs]))
            check("the reply says what it did with what she said",
                  "From what you told me" in made.reply and "highlight" in made.reply and "Left out" in made.reply, made.reply[-260:])
            ev = next(e for e in reversed(backend.PROJECT["p"].events) if e.get("kind") == "make")
            check("the make is recorded with the talk behind it",
                  ev["director"]["facts"] == 3 and ev["director"]["highlight"] and ev["director"]["left_out"] == len(out_clips) and ev["director"]["lines"] == 1,
                  json.dumps(ev["director"]))
            check("the left-out clips are still in the project", out_clips <= set(backend.CLIPS))

            print("the state's version")
            s = c.get("/api/session").json()
            v1 = s["version"]
            check("a turn moves the version", v1["rev"] != v0["rev"] and v1["turn"] > v0["turn"], json.dumps([v0, v1]))
            tid = next(t["id"] for t in reversed(s["turns"]) if t["text"] == backend.MAKE_TEXT)
            s = c.post(f"/api/turns/{tid}/toggle", json={}).json()
            v2 = s["version"]
            s = c.post(f"/api/turns/{tid}/toggle", json={}).json()
            check("undo moves it, redo brings the same version back", v2["rev"] != v1["rev"] and s["version"]["rev"] == v1["rev"])
            check("and the board is the same edit again (the log replays; nothing was overwritten)", board_clips() == now)

            print("her voice is hers")
            try:
                speech.ensure_built()
                can_hear = True
            except speech.SpeechError as e:
                print(f"  SKIP  spoken answers ({e})")
                can_hear = False
            if can_hear:
                aiff, m4a = TMP / "said.aiff", TMP / "said.m4a"
                subprocess.run(["say", "-o", str(aiff), "We practiced for nine hours and I could not feel my legs."], check=True)
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(aiff), "-c:a", "aac", "-b:a", "96k", str(m4a)], check=True)
                r = c.post("/api/director/voice", content=m4a.read_bytes(), headers={"x-type": "audio/mp4", "x-locale": "en-US"})
                check("a spoken answer comes back as words to confirm", r.status_code == 200 and "hours" in r.json()["text"].lower()
                      and "legs" in r.json()["text"].lower(), r.text[:200])
                heard = r.json()
                d = c.get("/api/director").json()
                check("heard is not yet said: no answer was made of it", len(d["facts"]) == 3)
                # she taps the answer that question offers for "this mattered": its id differs by question
                # ("highlight", "special", "keep"), and a tap that isn't one of its answers is refused
                star = next(c_ for c_, _, m in director.CHIPS[hi["kind"]] if m.get("highlight"))
                wrong = next(c_ for k_, cs_ in director.CHIPS.items() for c_, _, _ in cs_ if c_ not in {x for x, _, _ in director.CHIPS[hi["kind"]]})
                r = c.post("/api/director/answer", json={"ask": hi["id"], "text": heard["text"], "chip": wrong, "audio": heard["audio"]})
                check("a tap this question doesn't offer is refused, never read as no tap; the recording is still there to confirm",
                      r.status_code == 422 and len(c.get("/api/director").json()["facts"]) == 3, f"{wrong!r} on a {hi['kind']} question: {r.status_code}")
                d = c.post("/api/director/answer", json={"ask": hi["id"], "text": heard["text"], "chip": star, "audio": heard["audio"]}).json()
                f_v = next(f for f in d["facts"] if f["ask"] == hi["id"])
                folder = pj.folder(pid) / "director"
                kept = sorted(p.name for p in folder.iterdir())
                check("confirmed: spoken, its recording kept in the project's own folder, not to be used",
                      f_v["said"] == "spoken" and f_v["voice"] and f_v["voice"]["use"] is False and any(n.endswith(".wav") for n in kept), json.dumps(kept))
                job = make(c)
                check("made without approval: no voice on the video, nothing from that folder on the board",
                      job.get("stage") == "done" and strips() == [] and str(folder) not in json.dumps(backend.SESSION.board)
                      and not any(t.text == backend.VOICES_TEXT for t in backend.SESSION.turns))
                check("a typed answer has no recording to approve",
                      c.post(f"/api/director/facts/{f_out['id']}", json={"use_voice": True}).status_code == 409)
                d = c.post(f"/api/director/facts/{f_v['id']}", json={"use_voice": True}).json()
                check("approved, and the plan says so", next(f for f in d["facts"] if f["id"] == f_v["id"])["voice"]["use"] is True
                      and any("own voice" in w for w in d["will"]), json.dumps(d["will"]))
                job = make(c)
                st = strips()
                tl = c.get("/api/session").json()["timeline"]["items"]
                start = next(it["seq_start"] for it in tl if it["kind"] == "shot" and it.get("clip_id") in hi_clips)
                vt = next((t for t in backend.SESSION.turns if t.text == backend.VOICES_TEXT and not t.undone), None)
                check("made with approval: her recording on its own strip where its scene starts, as its own turn",
                      job.get("stage") == "done" and len(st) == 1 and abs(st[0]["at"] - start) < 0.01 and vt is not None,
                      json.dumps([(x["at"], x["name"]) for x in st]))
                kept_copy = pj.folder(pid) / "narration"
                check("the video plays an approved copy in the project's narration folder: still no path on the board leads into the talk's own folder",
                      st and Path(st[0]["path"]).parent == kept_copy and Path(st[0]["path"]).is_file() and st[0].get("source") == "talk"
                      and str(folder) not in json.dumps(backend.SESSION.board), st[0]["path"] if st else "")
                caps = [o for o in c.get("/api/session").json()["overlays"]["items"] if o.get("heard")]
                check("with what she said as subtitles", any("hours" in (o.get("text") or "").lower() for o in caps), json.dumps([o.get("text") for o in caps]))
                c.post(f"/api/turns/{vt.id}/toggle", json={})
                check("undo takes her voice out and leaves the video", strips() == [] and board_clips()[0] in hi_clips)
                wavs = [p for p in folder.iterdir() if p.suffix == ".wav"]
                c.delete(f"/api/director/facts/{f_v['id']}")
                check("forgetting the answer deletes the recording, and its approved copy now that the video doesn't play it",
                      wavs and not any(p.exists() for p in wavs) and not any(kept_copy.iterdir()))

            print("it is kept with the project")
            before = c.get("/api/director").json()
            other = c.post("/api/projects", json={"name": "Another"}).json()["project"]["id"]
            check("another video has no talk", c.get("/api/session").json()["director"]["facts"] == 0 and other != pid)
            c.post(f"/api/projects/{pid}/open")
            after = c.get("/api/director").json()
            check("reopened: what she said is still there", [f["text"] for f in after["facts"]] == [f["text"] for f in before["facts"]]
                  and after["story"] == before["story"] and len(after["facts"]) >= 2)
            d = c.delete("/api/director").json()
            check("forget all of it: nothing left, nothing changes", d["facts"] == [] and d["story"] is None and d["will"] == [])
    finally:
        bed.candidates = real


if __name__ == "__main__":
    sys.exit(main())
