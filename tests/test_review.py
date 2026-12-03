"""The review pass: notes taken while the video plays, and what becomes of them.

- A note is about what was on screen when she began to speak; her words
  can point it elsewhere ("that last shot", "the intro", "the ending",
  "this part", "the whole thing"); one begun just after a cut is marked
  unsure. Each against a control that differs in one respect.
- A note holds on to its shot, not to a second: after an earlier note has
  taken a shot out, a later note still changes ITS shot, where the same
  second now shows a different one. A shot that was cut in two is still
  found; a shot that is gone says so.
- Without AI: the two plain changes are made (take this shot out, take
  the words off here), each its own undoable turn; everything else stays
  a note and says why.
- With AI (a stand-in answers): nothing is sent without the price she
  agreed; each note goes as one message about its own moment; the cost is
  kept; the agreed amount is the most.
- A spoken note is heard and written down, and its recording is gone.

    python tests/test_review.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-review-test-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
os.environ.setdefault("VIBECUT_TASTE", "0")
os.environ["OPENAI_API_KEY"] = ""
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def items_of(spec: list[tuple[str, str, float]]) -> list[dict]:
    """[(key, beat, seconds)] -> timeline items, as timeline.layout gives them."""
    out, t = [], 0.0
    for n, (key, beat, d) in enumerate(spec, 1):
        out.append({"key": key, "kind": "shot", "shot_id": key.split("~")[0], "clip_id": key.split(":")[0], "src_start": 1.0, "src_end": 1.0 + d,
                    "seq_start": round(t, 3), "seq_end": round(t + d, 3), "beat_id": beat, "beat_title": beat.title(), "n": n})
        t += d
    return out


def main() -> int:
    from web.backend import review

    its = items_of([("a:0", "morning", 3.0), ("b:0", "morning", 3.0), ("c:0", "practice", 4.0), ("d:0", "practice", 4.0), ("e:0", "night", 3.0)])

    print("what a note is about")
    t, why, unsure = review.resolve("this is too dark", 7.5, its)
    check("by default: the shot on screen when she began", t["kind"] == "shot" and t["key"] == "c:0" and unsure is None and "on screen" in why, t["label"])
    t, why, _ = review.resolve("that last shot was too dark", 7.5, its)
    check("'that last shot' is the one before (same second, different words)", t["key"] == "b:0" and "before" in why)
    t, _, _ = review.resolve("the intro feels too long", 7.5, its)
    check("'the intro' is the opening, wherever the playhead is", t["key"] == "a:0" and "opening" in t["label"].lower())
    t, _, _ = review.resolve("make the ending softer", 1.0, its)
    check("'the ending' is the last shot", t["key"] == "e:0")
    t, _, _ = review.resolve("this part is a bit boring", 7.5, its)
    check("'this part' is the scene", t["kind"] == "scene" and t["beat"] == "practice")
    t, _, _ = review.resolve("make the whole thing warmer", 7.5, its)
    check("'the whole thing' is the video", t["kind"] == "video")
    _, _, u1 = review.resolve("too dark", 6.3, its)
    _, _, u2 = review.resolve("too dark", 8.0, its)
    check("begun just after a cut: maybe the shot before; two seconds in: not", u1 == "previous" and u2 is None)
    _, _, u0 = review.resolve("too dark", 0.2, its)
    check("the first shot has no shot before it to be unsure about", u0 is None)

    print("a note holds on to its shot, not to a second")
    target, _, _ = review.resolve("too dark", 11.0, its)                # shot d, at 10..14
    after = items_of([("b:0", "morning", 3.0), ("c:0", "practice", 4.0), ("d:0", "practice", 4.0), ("e:0", "night", 3.0)])   # a was taken out
    w = review.locate(target, after)
    check("an earlier shot was removed: it is found where it is now", w and w["key"] == "d:0" and w["a"] == 7.0, json.dumps(w and {"a": w["a"], "key": w["key"]}))
    check("…and the second it was noted at now shows a different shot", review._at(after, 11.0)["key"] == "e:0")
    cut = items_of([("a:0", "morning", 3.0), ("b:0", "morning", 3.0), ("c:0", "practice", 4.0), ("d:0~1500", "practice", 2.5), ("e:0", "night", 3.0)])
    cut[3]["src_start"], cut[3]["src_end"] = 2.5, 5.0                        # d was cut and its first half removed
    w = review.locate(target, cut)
    check("its shot was cut in two: the piece of the same footage is found", w and w["key"] == "d:0~1500")
    gone = items_of([("a:0", "morning", 3.0), ("b:0", "morning", 3.0), ("c:0", "practice", 4.0), ("e:0", "night", 3.0)])
    check("its shot is gone: said, not guessed", review.locate(target, gone) is None)
    scene, _, _ = review.resolve("this part drags", 7.5, its)
    w = review.locate(scene, after)
    check("a scene is its part, however long it is now", w and (w["a"], w["b"]) == (3.0, 11.0))

    print("what is plain enough for a rule")
    note = {"text": "remove this shot", "t0": 7.5, "target": review.resolve("remove this shot", 7.5, its)[0]}
    where = review.locate(note["target"], its)
    check("'remove this shot' takes that shot out", review.plain(note, where, []) == ([{"op": "drop_shot", "shot": "c:0"}], "Took shot 3 out."))
    for words in ("cut the music here", "remove the transition", "this shot is boring", "make it shorter"):
        n2 = {"text": words, "t0": 7.5, "target": note["target"]}
        check(f"'{words}' is not read as taking the shot out", review.plain(n2, where, []) is None and review.needs(n2) == "ai")
    ovs = [{"id": "o1", "kind": "caption", "text": "coffee run", "start": 6.5, "shown_end": 8.5},
           {"id": "o2", "kind": "caption", "text": "class time", "start": 9.0, "shown_end": 9.8},
           {"id": "o3", "kind": "heading", "text": "PRACTICE", "start": 6.0, "shown_end": 8.0}]
    n3 = {"text": "take the words off here", "t0": 7.5, "target": note["target"]}
    got = review.plain(n3, where, ovs)
    check("'take the words off' takes off the line that was up then, not a title, not a later line",
          got and got[0] == [{"op": "drop_overlay", "overlay": "o1"}], json.dumps(got))
    check("no words there: nothing to do, and it says so", review.plain(n3, where, [])[0] == [])

    print("leaning the picture is plain too")
    board = {"mood": {"warm": 1}, "beats": [{"id": "practice", "title": "Practice", "mood": {"light": -1},
                                             "shots": [{"id": "c:0", "start": 1, "end": 5, "mood": {"punch": 2}}, {"id": "d:0", "start": 1, "end": 5}]}]}
    def lean(words: str, t0: float = 7.5):
        tgt = review.resolve(words, t0, its)[0]
        n = {"text": words, "t0": t0, "target": tgt}
        return review.plain(n, review.locate(tgt, its), [], board), review.needs(n)
    got, by = lean("make this part warmer")
    check("'make this part warmer' leans its part one step, free", by == "rules" and got[0] == [{"op": "set_mood", "beat": "practice", "warm": 1, "light": -1, "punch": 0}], json.dumps(got))
    got, _ = lean("that last shot felt too dark")
    check("'that last shot felt too dark' brightens that shot, not the one on screen", got[0] == [{"op": "set_mood", "shot": "b:0", "warm": 0, "light": 1, "punch": 0}], json.dumps(got))
    got, _ = lean("the whole thing should be cooler and softer")
    check("two directions in one note, on top of what the video has", got[0] == [{"op": "set_mood", "all": True, "warm": 0, "light": 0, "punch": -1}], json.dumps(got))
    got, _ = lean("make this punchier")
    check("already as far as it goes: nothing to do, and it says so", got[0] == [] and "already" in got[1], got[1])
    for words in ("make the music softer", "the caption should be darker", "make the cuts punchier"):
        tgt = review.resolve(words, 7.5, its)[0]
        n = {"text": words, "t0": 7.5, "target": tgt}
        check(f"'{words}' is not about the picture", review.leans(words) == {} and review.plain(n, review.locate(tgt, its), [], board) is None)

    api()
    print()
    print("all passed" if not failures else f"{len(failures)} failed: {failures}")
    return 1 if failures else 0


def api() -> None:
    from fastapi.testclient import TestClient
    from tests.test_director import SRCS, TMP, WHEN, clip
    from tests.test_projects import wait
    from web.backend import app as backend, bed, llm, oai, speech
    from web.backend import projects as pj

    paths = [clip(TMP / f"rv-{i}.mp4", 7 + i % 3, SRCS[i], WHEN[i]) for i in range(8)]
    real_cand, real_ask = bed.candidates, llm.ask
    bed.candidates = lambda pace, own, progress=None: ([], "nothing")

    def shots(c) -> list[dict]:
        return [it for it in c.get("/api/session").json()["timeline"]["items"] if it["kind"] == "shot"]

    def settle(c) -> dict:
        for _ in range(200):
            d = c.get("/api/review").json()
            if (d["review"] or {}).get("job", None) is None or d["review"]["job"]["state"] != "running":
                return d
            time.sleep(0.1)
        return d

    try:
        with TestClient(backend.app) as c:
            pid = c.post("/api/projects", json={"name": "A day"}).json()["project"]["id"]
            check("no video yet: nothing to review", c.post("/api/review/start").status_code == 409)
            wait(c, c.post("/api/import", json={"paths": paths}).json())
            for rec in backend.CLIPS.values():
                for sh in rec.get("shots", []):
                    sh["utility"] = False
            backend._refresh_catalog()
            job = c.post("/api/make", json={"format": "short", "look": "cozy", "music": False}).json()
            for _ in range(900):
                if job.get("stage") in ("done", "error"):
                    break
                time.sleep(0.25)
                job = c.get(f"/api/make/{job['id']}").json()
            s0 = shots(c)
            check("a made video to watch", job.get("stage") == "done" and len(s0) >= 5, str(job.get("error")))

            print("taking notes")
            d = c.post("/api/review/start").json()
            check("a pass begins against this version of the edit", d["review"]["notes"] == [] and d["review"]["rev"] == c.get("/api/session").json()["version"]["rev"])
            a, b, x, y = s0[1], s0[3], s0[2], s0[4]
            mid = lambda it: round((it["seq_start"] + it["seq_end"]) / 2, 2)   # noqa: E731
            c.post("/api/review/note", json={"text": "remove this shot", "t0": mid(a)})
            c.post("/api/review/note", json={"text": "that last shot, take it out", "t0": mid(y)})      # = b, said one shot later
            c.post("/api/review/note", json={"text": "hold this one a bit longer", "t0": mid(x)})
            d = c.post("/api/review/note", json={"text": "and hold it longer", "t0": mid(a) + 0.01}).json()   # a second note on the shot the first removes
            ns = d["review"]["notes"]
            check("four notes, in the video's order, each saying what it is about and why",
                  [n["text"][:6] for n in ns] == ["remove", "and ho", "hold t", "that l"] and all(n["label"] and n["why"] for n in ns)
                  and ns[3]["label"].startswith(f"Shot {b['n']}"), json.dumps([(n["label"], n["why"]) for n in ns]))
            check("free or AI is said for each, and the price: two are free, two need AI, and AI is off",
                  [n["by"] for n in ns] == ["rules", "ai", "ai", "rules"] and d["price"] == {"provider": None, "ai": 2, "free": 2, "usd": [0.0, 0.0], "per": [0.0, 0.0]},
                  json.dumps(d["price"]))
            check("a note with no words is refused", c.post("/api/review/note", json={"text": "  ", "t0": 1.0}).status_code == 422)
            warm = ns[2]
            d = c.post(f"/api/review/notes/{warm['id']}", json={"scope": "previous"}).json()
            moved = next(n for n in d["review"]["notes"] if n["id"] == warm["id"])
            check("she can point a note at the shot before", moved["label"].startswith(f"Shot {a['n']}") and "pointed" in moved["why"], moved["label"])
            d = c.post(f"/api/review/notes/{warm['id']}", json={"scope": "next", "text": "hold this one a lot longer"}).json()
            moved = next(n for n in d["review"]["notes"] if n["id"] == warm["id"])
            check("and back, and change its words", moved["label"].startswith(f"Shot {x['n']}") and moved["text"].endswith("a lot longer"))
            check("the session knows notes are waiting", c.get("/api/session").json()["review"] == {"open": True, "queued": 4})

            print("applying with no AI")
            n_turns = len(c.get("/api/session").json()["turns"])
            c.post("/api/review/apply", json={})
            d = settle(c)
            by = {n["text"][:6]: n for n in d["review"]["notes"]}
            s1 = shots(c)
            keys1 = [it["key"] for it in s1]
            check("both plain notes were done: each took out ITS shot",
                  by["remove"]["state"] == "applied" and by["that l"]["state"] == "applied" and a["key"] not in keys1 and b["key"] not in keys1
                  and len(s1) == len(s0) - 2, json.dumps([(n["text"][:10], n["state"], n["reason"]) for n in d["review"]["notes"]]))
            was_at = next(it for it in s0 if it["seq_start"] <= mid(b) < it["seq_end"])["key"]
            now_at = next((it for it in s1 if it["seq_start"] <= mid(b) - (a["seq_end"] - a["seq_start"]) < it["seq_end"]), {"key": None})["key"]
            check("…found by what it is: after the first removal its old second showed another shot", was_at == b["key"] and y["key"] in keys1 and x["key"] in keys1, f"{was_at} / {now_at}")
            check("a note whose shot an earlier note took out is skipped, and says so",
                  by["and ho"]["state"] == "skipped" and "isn't in the video" in by["and ho"]["reason"])
            check("the note that needs reading stays a note, and says why", by["hold t"]["state"] == "kept" and "needs AI" in by["hold t"]["reason"])
            turns = c.get("/api/session").json()["turns"]
            mine = [t for t in turns if t["text"].startswith(backend.REVIEW_TEXT)]
            check("each change is its own step", len(turns) == n_turns + 2 and len(mine) == 2)
            c.post(f"/api/turns/{mine[0]['id']}/toggle", json={})
            keys = [it["key"] for it in shots(c)]
            check("undoing one brings that shot back and leaves the other out", a["key"] in keys and b["key"] not in keys)
            c.post(f"/api/turns/{mine[0]['id']}/toggle", json={})
            c.post("/api/review/done")
            ev = backend.PROJECT["p"].events[-1]
            check("the pass is recorded: how many notes, done, kept, skipped, pointed elsewhere",
                  ev["kind"] == "review" and (ev["notes"], ev["applied"], ev["kept"], ev["skipped"], ev["retargeted"]) == (4, 2, 1, 1, 1), json.dumps(ev))
            check("and closed", c.get("/api/session").json()["review"] == {"open": False, "queued": 0})

            print("a scene she locked stays as she left it")
            cur = shots(c)
            held = cur[-1]
            r = c.post("/api/ops", json={"ops": [{"op": "lock_scene", "beat": held["beat_id"], "on": True}], "label": "lock"})
            check("the last scene is locked", r.status_code == 200 and held["beat_id"] in (r.json()["board"].get("locked") or []), r.text[:120])
            c.post("/api/review/start")
            c.post("/api/review/note", json={"text": "remove this shot", "t0": mid(held)})
            d = c.post("/api/review/note", json={"text": "make this part warmer", "t0": mid(held)}).json()
            c.post("/api/review/apply", json={})
            d = settle(c)
            by_text = {n["text"]: n for n in d["review"]["notes"]}
            its_now = c.get("/api/session").json()["timeline"]["items"]
            check("a note that would cut into it is refused by the board, and says the scene is locked",
                  by_text["remove this shot"]["state"] == "skipped" and "locked" in by_text["remove this shot"]["reason"]
                  and held["key"] in [it["key"] for it in its_now], by_text["remove this shot"]["reason"])
            # a lock holds the whole scene as she approved it, its colour too (integration, 2026-11-30)...
            check("a note that would lean its colour is refused the same way, and the picture is as it was",
                  by_text["make this part warmer"]["state"] == "skipped" and "locked" in by_text["make this part warmer"]["reason"]
                  and not next(it for it in its_now if it["key"] == held["key"]).get("mood"), by_text["make this part warmer"].get("reason"))
            c.post("/api/review/done")
            # ...unless she narrowed the lock to its shots and words: then the same note lands (the control)
            r = c.post("/api/ops", json={"ops": [{"op": "lock_scene", "beat": held["beat_id"], "on": True, "keep": ["cuts", "type"]}], "label": "lock"})
            check("the lock is narrowed to its shots and words", r.status_code == 200, r.text[:120])
            c.post("/api/review/start")
            c.post("/api/review/note", json={"text": "make this part warmer", "t0": mid(held)})
            c.post("/api/review/apply", json={})
            d = settle(c)
            by_text = {n["text"]: n for n in d["review"]["notes"]}
            its_now = c.get("/api/session").json()["timeline"]["items"]
            check("on a scene locked for its shots and words only, the lean lands",
                  by_text["make this part warmer"]["state"] == "applied" and next(it for it in its_now if it["key"] == held["key"]).get("mood", {}).get("r", 1) > 1,
                  json.dumps(by_text["make this part warmer"])[:200])
            c.post("/api/review/done")
            c.post("/api/ops", json={"ops": [{"op": "lock_scene", "beat": held["beat_id"], "on": False}], "label": "unlock"})
            c.post("/api/ops", json={"ops": [{"op": "set_mood", "beat": held["beat_id"]}], "label": "as the look has it"})

            print("a lean said while watching")
            c.post("/api/review/start")
            cur = shots(c)
            c.post("/api/review/note", json={"text": "this part should be warmer", "t0": mid(cur[0])})
            d = c.post("/api/review/note", json={"text": "the whole thing a bit brighter", "t0": mid(cur[0])}).json()
            check("both are free", [n["by"] for n in d["review"]["notes"]] == ["rules", "rules"] and d["price"]["ai"] == 0)
            c.post("/api/review/apply", json={})
            d = settle(c)
            its_now = c.get("/api/session").json()["timeline"]["items"]
            first_beat = cur[0]["beat_id"]
            warm = [it.get("mood") for it in its_now if it["kind"] == "shot" and it["beat_id"] == first_beat]
            other = [it.get("mood") for it in its_now if it["kind"] == "shot" and it["beat_id"] != first_beat]
            check("that part is warmer and brighter; the other parts only brighter",
                  all(n["state"] == "applied" for n in d["review"]["notes"]) and all(m and m["r"] > 1 and m["p"] < 1 for m in warm)
                  and all(m and m["r"] == 1 and m["p"] < 1 for m in other), json.dumps([warm[:1], other[:1]]))
            c.post("/api/review/done")

            print("applying with AI (a stand-in answers)")
            os.environ["OPENAI_API_KEY"] = "sk-test"
            oai.switch(True)
            asked: list[dict] = []

            def ask(prepared, image, who):
                asked.append({"text": prepared["text"], "who": who})
                return {"reply": "Held it longer.", "ops": [{"op": "set_look", "look": "film"}], "usage": {"cost": 0.012, "model": "stand-in"}}
            llm.ask = ask
            c.post("/api/review/start")
            cur = shots(c)
            tgt = cur[2]
            c.post("/api/review/note", json={"text": "hold this one a bit longer", "t0": mid(tgt)})
            d = c.post("/api/review/note", json={"text": "the whole thing needs more energy", "t0": mid(tgt)}).json()
            price = d["price"]
            check("the price of the queue is shown first: two messages, low to high", price["provider"] == "openai" and price["ai"] == 2
                  and 0 < price["usd"][0] < price["usd"][1] and abs(price["usd"][1] - 2 * price["per"][1]) < 1e-3, json.dumps(price))
            c.post("/api/review/apply", json={})
            d = settle(c)
            check("AI on but not agreed: nothing is sent, the notes stay notes",
                  not asked and all(n["state"] == "kept" and "wasn't asked" in n["reason"] for n in d["review"]["notes"]))
            c.post("/api/review/done")
            c.post("/api/review/start")
            c.post("/api/review/note", json={"text": "hold this one a bit longer", "t0": mid(tgt)})
            c.post("/api/review/note", json={"text": "the whole thing needs more energy", "t0": mid(tgt)})
            spent0 = c.get("/api/session").json()["ai_spent"]
            c.post("/api/review/apply", json={"ai_ok": price["usd"][1]})
            d = settle(c)
            check("agreed: each note goes as one message, in the video's order", len(asked) == 2 and all(n["state"] == "applied" for n in d["review"]["notes"]),
                  json.dumps([(n["state"], n["reason"]) for n in d["review"]["notes"]]))
            check("about its own moment: the shot note carries that shot, the whole-video note says so",
                  f"about shot {tgt['n']}" in asked[0]["text"] and "hold this one a bit longer" in asked[0]["text"]
                  and "about the whole video" in asked[1]["text"], asked[0]["text"][-260:])
            s = c.get("/api/session").json()
            check("the answers landed as steps of their own, their cost kept with the video",
                  [t["text"] for t in s["turns"]][-2:] == [backend.REVIEW_TEXT + "hold this one a bit longer", backend.REVIEW_TEXT + "the whole thing needs more energy"]
                  and abs(s["ai_spent"] - spent0 - 0.024) < 1e-6 and d["review"]["job"]["spent"] == 0.024, str(s["ai_spent"]))
            c.post("/api/review/done")
            c.post("/api/review/start")
            c.post("/api/review/note", json={"text": "hold this one a bit longer", "t0": mid(tgt)})
            now = c.post("/api/review/note", json={"text": "and slow it down a bit", "t0": mid(tgt)}).json()["price"]
            n_asked = len(asked)
            c.post("/api/review/apply", json={"ai_ok": now["per"][1]})          # room for one message, at the price shown now
            d = settle(c)
            states = [n["state"] for n in d["review"]["notes"]]
            check("what she agreed is the most: one is sent, the other stays a note and says why",
                  len(asked) == n_asked + 1 and sorted(states) == ["applied", "kept"]
                  and any("used up" in n["reason"] for n in d["review"]["notes"]), json.dumps(states))
            llm.ask = lambda prepared, image, who: (_ for _ in ()).throw(llm.LLMError("couldn't reach it", {"cost": 0.004, "model": "stand-in"}))
            c.post("/api/review/done")
            c.post("/api/review/start")
            c.post("/api/review/note", json={"text": "hold this one a bit longer", "t0": mid(tgt)})
            before = c.get("/api/session").json()
            c.post("/api/review/apply", json={"ai_ok": 1.0})
            d = settle(c)
            after = c.get("/api/session").json()
            check("a failed answer changes nothing, says so, and what it cost is kept",
                  d["review"]["notes"][0]["state"] == "failed" and len(after["turns"]) == len(before["turns"])
                  and abs(after["ai_spent"] - before["ai_spent"] - 0.004) < 1e-6, d["review"]["notes"][0]["reason"])
            c.post("/api/review/done")
            oai.switch(False)
            os.environ["OPENAI_API_KEY"] = ""

            print("a spoken note")
            try:
                speech.ensure_built()
                can_hear = True
            except speech.SpeechError as e:
                print(f"  SKIP  spoken notes ({e})")
                can_hear = False
            if can_hear:
                aiff, m4a = TMP / "note.aiff", TMP / "note.m4a"
                subprocess.run(["say", "-o", str(aiff), "Remove this shot please."], check=True)
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(aiff), "-c:a", "aac", "-b:a", "96k", str(m4a)], check=True)
                cur = shots(c)
                tgt = cur[1]
                clips_dir = Path(os.environ["VIBECUT_CACHE"]) / "clips"
                before_dirs = {p.name for p in clips_dir.iterdir()}
                tmp_before = {p.name for p in Path(tempfile.gettempdir()).glob("vibecut-review-*") if p.is_dir() and "test" not in p.name}
                r = c.post("/api/review/voice", content=m4a.read_bytes(),
                           headers={"x-type": "audio/mp4", "x-locale": "en-US", "x-t0": str(mid(tgt)), "x-t1": str(mid(tgt) + 1.4)})
                d = r.json()
                n = (d.get("review") or {"notes": [{}]})["notes"][-1] if r.status_code == 200 else {}
                check("heard on this Mac and written down as a note about the shot that was on screen when she began",
                      r.status_code == 200 and "remove" in n.get("text", "").lower() and n["said"] == "spoken" and n["label"].startswith(f"Shot {tgt['n']}"),
                      r.text[:160])
                tmp_after = {p.name for p in Path(tempfile.gettempdir()).glob("vibecut-review-*") if p.is_dir() and "test" not in p.name}
                check("the recording is gone: not in a temp folder, not in the recogniser's cache, not with the project",
                      tmp_after == tmp_before and {p.name for p in clips_dir.iterdir()} == before_dirs
                      and not any(pj.folder(pid).rglob("*.wav")) and not any(pj.folder(pid).rglob("*.m4a")))
                c.post("/api/review/apply", json={})
                d = settle(c)
                check("and it does what a typed one does", d["review"]["notes"][-1]["state"] == "applied" and tgt["key"] not in [it["key"] for it in shots(c)])
                r = c.post("/api/review/voice", content=b"\x00" * 64, headers={"x-type": "audio/mp4", "x-t0": "1"})
                check("something that isn't a voice is refused", r.status_code == 400, r.text[:100])
    finally:
        bed.candidates, llm.ask = real_cand, real_ask
        oai.switch(False)
        os.environ["OPENAI_API_KEY"] = ""


if __name__ == "__main__":
    sys.exit(main())
