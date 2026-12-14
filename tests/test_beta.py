"""The beta's first run: the one question, quick edits, "would you post
this?", the analytics adapter and the sample project.

Through the API on synthetic clips (no network, no model, nothing spent):

- **What are we making?** Each answer is only picks that already exist: a
  Reel is a Short, a day in my life is never squeezed into one, an unknown
  answer is refused, and skipping picks nothing.
- **Quick edits.** Each of the eight lands as at most one turn; when it
  changed the video, undoing that one turn gives back the same board to the
  frame; when a rule has nothing to change no turn is added and the reply
  says so. "Too slow" makes the video shorter, "Too chaotic" longer, "Less
  text" takes captions off, "Try another direction" is another story.
- **Would you post this?** Three answers after watching, kept on the
  project; anything else is refused; the old yes / no still works on an
  export; launchlog counts each.
- **Analytics.** Against a stand-in PostHog: the events arrive, none of
  them carries a file name, a path or a typed word; a property that isn't in
  the table is dropped; the page may only report its own few events; with
  no key nothing is sent at all.
- **The sample project.** A set with no licence written is refused; a set of
  team-made clips is prepared once by the real pipeline; opening it gives a
  project with a made, editable video; a quick edit and its Undo work on it;
  it exports to a file that downloads; an untouched copy is handed back, an
  edited one is replaced by a fresh one; a file that changed since it was
  recorded is refused.

    python tests/test_beta.py
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-beta-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ["VIBECUT_BED"] = "0"
os.environ["VIBECUT_SAMPLE_DIR"] = os.path.join(os.environ["VIBECUT_CACHE"], "sample-sets")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

GOT: list[dict] = []
failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


class FakePostHog(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        GOT.append({"path": self.path, **json.loads(self.rfile.read(n) or b"{}")})
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(b'{"status": 1}')


def events(name: str) -> list[dict]:
    return [g for g in GOT if g.get("event") == name]


def arrived(name: str, s: float = 5.0) -> bool:
    t0 = time.time()
    while time.time() - t0 < s:
        if events(name):
            return True
        time.sleep(0.05)
    return False


def made(c, **picks) -> dict:
    job = c.post("/api/make", json=picks).json()
    for _ in range(4500):
        if job["stage"] in ("done", "error"):
            break
        time.sleep(0.2)
        job = c.get(f"/api/make/{job['id']}").json()
    return job


def shape(s: dict) -> str:
    """The edit, to the frame: every shot's clip and seconds, the captions, the story it is."""
    b = s["board"] or {}
    return json.dumps([b.get("option"), [(i["shot_id"], round(i["src_start"], 3), round(i["src_end"], 3), round(i["seq_end"], 3)) for i in s["timeline"]["items"]],
                       sorted(o["id"] for o in s["overlays"]["items"])])


def main() -> int:
    srv = HTTPServer(("127.0.0.1", 0), FakePostHog)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    os.environ["POSTHOG_KEY"] = "phc_test_not_a_real_key"
    os.environ["POSTHOG_HOST"] = f"http://127.0.0.1:{srv.server_port}"

    from fastapi.testclient import TestClient
    from tests.test_director import SRCS, TMP, WHEN, clip

    def wait(c, job: dict, limit_s: float = 600.0) -> dict:
        """Until the clips are read (a busy machine can take minutes over eight short clips)."""
        t0 = time.time()
        while job["stage"] not in ("done", "error"):
            if time.time() - t0 > limit_s:
                raise RuntimeError("import never finished")
            time.sleep(0.3)
            job = c.get(f"/api/jobs/{job['id']}").json()
        return job
    from web.backend import analytics, brief, launchlog, quick, sample
    from web.backend import app as backend
    from web.backend import projects as pj

    paths = [clip(TMP / f"beta-{i}.mp4", 7 + i % 3, SRCS[i], WHEN[i]) for i in range(8)]

    def footage(A=backend) -> None:
        # on a Mac, Vision reads these drawn frames as documents; they stand in for footage here
        for rec in A.CLIPS.values():
            for sh in rec.get("shots", []):
                sh["utility"] = False
        A._refresh_catalog()

    with TestClient(backend.app) as c:
        c.post("/api/projects", json={"name": ""})
        wait(c, c.post("/api/import", json={"paths": paths}).json())
        footage()

        print("what are we making?")
        check("the six answers are the ones on the page",
              [v["label"] for v in brief.MAKING.values()] == ["A day in my life", "Travel diary", "Cinematic recap", "Talking vlog",
                                                              "Instagram Reel", "Surprise me"])
        check("a day in my life is never squeezed into a Short; a Reel is one",
              brief.making_picks("day", "short")["format"] == "tall" and brief.making_picks("reel", "wide")["format"] == "short")
        check("a cinematic recap is the cinematic vibe that already exists", brief.making_picks("cinematic", "wide")["trend"] == "cinematic")
        check("a talking vlog asks for subtitles only where this computer can hear",
              brief.making_picks("talking", "tall", True).get("captions") == "transcribe"
              and "captions" not in brief.making_picks("talking", "tall", False))
        check("surprise me picks nothing", brief.making_picks("surprise", "tall") == {})
        check("an answer that isn't one of them is refused", c.post("/api/make", json={"making": "wedding film"}).status_code == 422)
        job = made(c, making="reel", music=False)
        s = c.get("/api/session").json()
        check("a Reel was made: a Short, the answer kept with the brief", job["stage"] == "done" and s["brief"]["style"]["format"] == "short"
              and s["brief"]["making"] == "reel", job.get("error") or json.dumps(s["brief"]["style"]))
        check("the make is on the record with the answer", any(e.get("kind") == "make" and e.get("making") == "reel" for e in backend.PROJECT["p"].events))
        job = made(c, making="day", music=False)
        s = c.get("/api/session").json()
        check("made again as a day in my life: a vlog in the frame these clips were filmed in, not a Short",
              job["stage"] == "done" and s["brief"]["style"]["format"] == "wide" and s["board"]["option"] == "made", json.dumps(s["brief"]["style"]))

        print("making it: what each step found, and a failure that loses nothing")
        f = job.get("found") or {}
        shots = len({i["shot_id"] for i in s["timeline"]["items"]})
        check("the job says what each finished step really found", f.get("moments", 0) >= 3 and 1 <= f.get("clips", 0) <= 8
              and f.get("captions") == len(s["overlays"]["items"]) and "song" not in f, f"{json.dumps(f)} · {shots} shots on the timeline")
        from web.backend import make as mk
        real, before = mk.fingerprint, shape(s)

        def broken(*a, **k):
            raise RuntimeError("the disk is full")
        mk.fingerprint = broken
        bad = made(c, making="travel", music=False)
        mk.fingerprint = real
        after = c.get("/api/session").json()
        check("a Make that fails says so, and at which step", bad["stage"] == "error" and bad["failed_at"] == "choosing" and "disk is full" in bad["error"],
              json.dumps({k: bad.get(k) for k in ("stage", "failed_at", "error")}))
        check("...the clips are all still there and the video that was there is untouched",
              len(c.get("/api/project").json()["clips"]) == 8 and shape(after) == before and len(after["turns"]) == len(s["turns"]))
        check("...and it is on the project's record", any(e.get("kind") == "make_failed" and e.get("stage") == "choosing" and "disk is full" in e.get("error", "") for e in backend.PROJECT["p"].events),
              str([e for e in backend.PROJECT["p"].events if e.get("kind") == "make_failed"]))
        again = made(c, making="day", music=False)
        check("trying again makes it", again["stage"] == "done" and again["failed_at"] is None)

        print("a song search that never comes back")
        import threading as th
        real_music, never, started = mk.music, th.Event(), th.Event()

        def stuck(clips, plan, *a, **k):
            started.set()
            never.wait(900)                      # a catalogue that doesn't answer
            plan.sessions.clear()                # ...and when it finally does, it must not touch the video that was made
            return None, "nothing"
        mk.music = stuck
        check("not looking for music: there is nothing to skip", c.post(f"/api/make/{again['id']}/skip-music").status_code == 409)
        job = c.post("/api/make", json={"making": "day", "music": True}).json()
        started.wait(300)
        waiting = c.get(f"/api/make/{job['id']}").json()
        check("the job says it is finding music, with what it has found so far", waiting["stage"] == "music" and waiting["found"].get("moments", 0) >= 3,
              json.dumps(waiting["found"]))
        c.post(f"/api/make/{job['id']}/skip-music")
        for _ in range(1500):
            job = c.get(f"/api/make/{job['id']}").json()
            if job["stage"] in ("done", "error"):
                break
            time.sleep(0.2)
        s = c.get("/api/session").json()
        check("make it without music: the video is made now, with no song, and says so", job["stage"] == "done" and job["found"].get("song") == ""
              and s["music"] is None and len(s["timeline"]["items"]) >= 3 and any("without waiting for a song" in (t.get("reply") or "") for t in s["turns"][-3:]),
              f"{job['stage']} · {job.get('error')} · {[(t.get('reply') or '')[-90:] for t in s['turns'][-3:]]}")
        never.set()
        time.sleep(0.5)
        check("the search that was left behind changed nothing when it ended", shape(c.get("/api/session").json()) == shape(s))
        mk.music = real_music

        print("quick edits: one turn each, one undo")
        check("the eight on the page", list(quick.ACTIONS.values()) == ["Too slow", "Too chaotic", "Feels like a slideshow", "More personality",
                                                                         "More talking", "Less text", "Change the music", "Try another direction"])
        check("an edit that isn't one of them is refused", c.post("/api/quick", json={"action": "make it pop"}).status_code == 422)
        changed_any = set()
        for action in quick.ACTIONS:
            before = c.get("/api/session").json()
            r = c.post("/api/quick", json={"action": action})
            after = r.json()
            q = after.get("quick") or {}
            n0, n1 = len(before["turns"]), len(after["turns"])
            if q.get("changed"):
                changed_any.add(action)
                last = after["turns"][-1]
                undone = c.post(f"/api/turns/{last['id']}/toggle").json()
                ok = (r.status_code == 200 and n1 == n0 + 1 and last["text"] == quick.ACTIONS[action] and shape(after) != shape(before)
                      and shape(undone) == shape(before) and "Undo" in q["said"])
                check(f"{quick.ACTIONS[action]}: one turn, the video changed, one undo gives it back exactly", ok,
                      f"{n0}->{n1} turns · {q.get('said')}")
                redone = c.post(f"/api/turns/{last['id']}/toggle").json()
                check(f"{quick.ACTIONS[action]}: redo brings it back", shape(redone) == shape(after))
                if action == "too_slow":
                    check("too slow made it shorter", after["timeline"]["total"] < before["timeline"]["total"] - 0.5,
                          f"{before['timeline']['total']:.1f} -> {after['timeline']['total']:.1f}")
                if action == "too_chaotic":
                    check("too chaotic made it longer or took shots out",
                          after["timeline"]["total"] > before["timeline"]["total"] + 0.3 or len(after["timeline"]["items"]) < len(before["timeline"]["items"]),
                          f"{before['timeline']['total']:.1f} -> {after['timeline']['total']:.1f}")
                if action == "less_text":
                    check("less text took captions off", len(after["overlays"]["items"]) < len(before["overlays"]["items"]),
                          f"{len(before['overlays']['items'])} -> {len(after['overlays']['items'])}")
                if action == "direction":
                    check("another direction is another story of the same clips, the look kept",
                          after["board"]["option"] != before["board"]["option"] and after["board"].get("look") == before["board"].get("look"),
                          f"{before['board']['option']} -> {after['board']['option']}")
                    c.post(f"/api/turns/{last['id']}/toggle")      # back on the made video for the rest
            else:
                check(f"{quick.ACTIONS[action]}: nothing to change, so no turn, and it says why", r.status_code == 200 and n1 == n0
                      and shape(after) == shape(before) and len(q.get("said") or "") > 20, str(q.get("said")))
                if action in quick.ASK:
                    check(f"{quick.ACTIONS[action]}: it hands back the words the chat could try", q.get("ask") == quick.ASK[action])
        check("the rules changed the video for the edits these clips allow", {"too_slow", "less_text", "direction"} <= changed_any, str(sorted(changed_any)))
        check("with song search switched off, change the music says so and changes nothing",
              "switched off" in (c.post("/api/quick", json={"action": "music"}).json()["quick"]["said"]))
        check("each quick edit is on the project's record", sum(e.get("kind") == "quick" for e in backend.PROJECT["p"].events) >= 8)

        print("would you actually post this?")
        s = c.get("/api/session").json()
        check("not answered yet", s["verdict"] is None)
        check("an answer that isn't one of the three is refused", c.post("/api/verdict", json={"answer": "maybe"}).status_code == 422)
        s = c.post("/api/verdict", json={"answer": "changes", "note": "the opening drags, my friend Mia is cut off"}).json()
        check("with a few changes: kept, with the cut it was about", s["verdict"]["answer"] == "changes" and s["verdict"]["note"] is True)
        ev = [e for e in backend.PROJECT["p"].events if e.get("kind") == "verdict"][-1]
        check("the words stay on the project's own record", ev["note"].startswith("the opening drags") and ev["where"] == "preview" and ev["post"] is None)
        backend._save()
        summ = launchlog.summary()
        check("the launch log counts the three answers", summ["answers"]["changes"] == 1 and summ["answers"]["yes"] == 0, json.dumps(summ["answers"]))
        check("...and lists the note", any("opening drags" in f["note"] for f in summ["feedback"]))
        made(c, making="skipped", music=False)
        check("after making it again the question is open again (the answer was about the other cut)", c.get("/api/session").json()["verdict"] is None)

        print("analytics: what leaves, and what never does")
        for name in ("clips_added", "question_answered", "make_started", "make_finished", "make_failed", "quick_action", "post_verdict", "undo"):
            check(f"{name} reached the stand-in", arrived(name))
        check("posted to PostHog's capture endpoint with the key from the environment, no person profile",
              all(g["path"] == "/capture/" and g["api_key"] == "phc_test_not_a_real_key" and g["properties"]["$process_person_profile"] is False
                  for g in GOT) and len({g["distinct_id"] for g in GOT}) == 1)
        blob = json.dumps(GOT)
        names = [Path(p).name for p in paths] + [str(TMP), "opening drags", "Mia", "beta-0"]
        check("no file name, folder or typed word is in anything that was sent", not any(n in blob for n in names),
              next((n for n in names if n in blob), ""))
        allowed = lambda g: all(isinstance(v, (bool, int, float)) or k.startswith("$") or  # noqa: E731
                                (isinstance(v, str) and len(v) <= 40 and " " not in v) for k, v in g["properties"].items())
        check("every property is a number, a yes / no or a short code", all(allowed(g) for g in GOT),
              str(next((g for g in GOT if not allowed(g)), "")))
        check("a failed make is reported by its step, never by its error text", events("make_failed")[0]["properties"].get("stage") == "choosing"
              and "disk" not in json.dumps(events("make_failed")))
        check("the verdict says a note was written, never the note", events("post_verdict")[0]["properties"]["note"] is True)
        got = analytics.clean("make_finished", {"seconds": 41.26, "format": "tall", "file": "IMG_4492.MOV", "prompt": "make it pop",
                                                "look": "/Users/someone/Movies", "making": "my sister's wedding"})
        check("a property that isn't in the table, or isn't a value from its list, is dropped", got == {"seconds": 41.26, "format": "tall"}, str(got))
        check("an event that isn't in the table is not sent", analytics.capture("transcript", {"text": "hello"}) is False)
        n = len(GOT)
        c.post("/api/analytics", json={"event": "make_finished", "props": {"seconds": 1}})
        c.post("/api/analytics", json={"event": "home_viewed", "props": {"films": 2, "name": "Sarah"}})
        check("the page may report its own events only, cleaned the same way",
              arrived("home_viewed") and len(GOT) == n + 1 and events("home_viewed")[0]["properties"].get("films") == 2
              and "name" not in events("home_viewed")[0]["properties"])
        check("nothing records the screen or clicks by itself", c.get("/api/analytics").json() == {"on": True, "session_replay": False, "autocapture": False})
        key = os.environ.pop("POSTHOG_KEY")
        n = len(GOT)
        check("with no key it is off and sends nothing", analytics.capture("home_viewed", {"films": 1}) is False and not analytics.enabled())
        c.post("/api/quick", json={"action": "less_text"})
        time.sleep(0.4)
        check("...whatever the app does meanwhile", len(GOT) == n)
        os.environ["POSTHOG_KEY"] = key

        print("the sample project")
        check("no set listed: nothing to try, and the page is told so", c.get("/api/sample").json()["ready"] is False
              and c.post("/api/sample/open").status_code == 409)
        root = Path(os.environ["VIBECUT_SAMPLE_DIR"])
        (root / "day-out").mkdir(parents=True)
        files = []
        for i, p in enumerate(paths[:6]):
            shutil.copy(p, root / "day-out" / f"clip-{i}.mp4")
            files.append({"name": f"clip-{i}.mp4", "source": "drawn by tests/test_beta.py", "licence": "Team-owned", "sha256": sample._sha(Path(p))})
        unlicensed = {"id": "found-online", "name": "Found online", "files": [{"name": "a.mp4", "source": "somewhere"}]}
        the_set = {"id": "day-out", "name": "A day out", "line": "Six clips from one day.", "files": files, "make": {"making": "day", "music": False}}
        (root / "manifest.json").write_text(json.dumps({"sets": [unlicensed, the_set]}))
        check("a set whose files have no licence written down is never used", sample.problems(unlicensed) and sample.the_set()["id"] == "day-out",
              "; ".join(sample.problems(unlicensed)))
        check("the files are here but the video isn't made yet: not offered", sample.status()["state"] == "prepare" and c.get("/api/sample").json()["ready"] is False)
        mine = dict(backend.defaults.get())
        info = sample.prepare(say=lambda *_: None, after_read=footage)
        check("prepared once by the real pipeline: clips read, a video made", info["clips"] == 6 and info["seconds"] > 5, json.dumps(info))
        check("the template is not one of the creator's films, and their own picks are as they were",
              not any(p.name == "A day out" for p in pj.list_all())
              and {k: v for k, v in backend.defaults.get().items() if k != "at"} == {k: v for k, v in mine.items() if k != "at"})
        pub = c.get("/api/sample").json()
        check("now it is offered, by name", pub["ready"] is True and pub["name"] == "A day out" and pub["clips"] == 6, json.dumps(pub))
        t0 = time.time()
        r = c.post("/api/sample/open").json()
        took = time.time() - t0
        s = r["session"]
        check("it opens at once with a made, editable video", r["fresh"] is True and s["board"] and s["board"]["option"] == "made" and s["sample"] is True
              and len(s["timeline"]["items"]) >= 3 and s["project"]["name"] == "A day out" and took < 5, f"{took:.1f} s")
        check("its clips are already read", len(c.get("/api/project").json()["clips"]) == 6)
        first = r["project"]["id"]
        check("opened again untouched, it is the same project", c.post("/api/sample/open").json()["project"]["id"] == first)
        before = c.get("/api/session").json()
        after = c.post("/api/quick", json={"action": "too_slow"}).json()
        check("a quick edit works on it", after["quick"]["changed"] and after["timeline"]["total"] < before["timeline"]["total"])
        undone = c.post(f"/api/turns/{after['turns'][-1]['id']}/toggle").json()
        check("...and so does undo", shape(undone) == shape(before))
        check("the chat is the real one: with no AI on this copy it says so instead of answering",
              c.get("/api/chat/estimate").json().get("provider") is None and c.get("/api/session").json()["capabilities"]["chat"] is None)
        job = made(c, making="travel", music=False)
        check("make it again works on it", job["stage"] == "done", str(job.get("error")))
        ex = c.post("/api/export", json={"music": False}).json()
        st = c.post(f"/api/export/{ex['id']}/start", json={"schedule": []}).json()
        for _ in range(600):
            if st["stage"] in ("done", "error", "cancelled"):
                break
            time.sleep(0.3)
            st = c.get(f"/api/export/{ex['id']}").json()
        dl = c.get(f"/api/export/{ex['id']}/file")
        check("it exports, with real progress, to a file that downloads", st["stage"] == "done" and st["progress"] == 1 and dl.status_code == 200
              and len(dl.content) > 20000 and dl.content[4:8] == b"ftyp", f"{st['stage']} · {len(dl.content)} bytes · {st.get('error')}")
        check("export started and finished were reported, as numbers", arrived("export_started") and arrived("export_finished")
              and events("export_finished")[-1]["properties"]["sample"] is True)
        s = c.post(f"/api/exports/0/verdict", json={"answer": "yes"}).json()
        check("yes, right now, on the export", s["exports"][0]["verdict"]["post"] is True and s["exports"][0]["verdict"]["answer"] == "yes")
        s = c.post(f"/api/exports/0/verdict", json={"post": False, "note": "too long"}).json()
        check("the old yes / no still lands", s["exports"][0]["verdict"]["answer"] == "no" and s["exports"][0]["verdict"]["post"] is False)
        second = c.post("/api/sample/open").json()
        check("after it was edited, trying the sample again gives a fresh one and leaves the edited one",
              second["fresh"] is True and second["project"]["id"] != first and any(p.id == first for p in pj.list_all()))
        check("the sample was reported with its set, not its files", events("sample_opened")[0]["properties"]["set"] == "day-out")
        with open(root / "day-out" / "clip-0.mp4", "ab") as fh:
            fh.write(b"changed")
        try:
            sample.prepare(say=lambda *_: None)
            refused = False
        except sample.SampleError as e:
            refused = "clip-0.mp4" in str(e)
        check("a file that isn't the one the manifest recorded is refused", refused)

    srv.shutdown()
    print(f"\n{'ALL PASS' if not failures else str(len(failures)) + ' FAILED: ' + '; '.join(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
