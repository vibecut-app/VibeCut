"""The Director with AI: priced first, held to her words, and never the last word.

A stand-in answers for OpenAI, so nothing is spent. Checked:

- the price is known before anything is sent, and without her yes nothing
  is sent: the AI switch on is not a yes;
- with her yes: an answer in words is read by the model (only text goes: no
  picture, no recording), a tap alone is never sent, and her tap outranks
  the model's reading;
- a line the model picks reaches the screen only if it is word for word
  hers; one follow-up at most, and none after it;
- what it reads is marked as AI's reading and she can take it back, after
  which nothing puts it back;
- told the whole story, it places it on scenes; an unknown scene, a made-up
  quote and a scene she answered herself are left alone;
- every call is counted against what she agreed; used up, switched off or
  failed, the rules read instead and she is told; a failed call still costs.

    python tests/test_director_ai.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-director-ai-"))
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


def reply(obj: dict, tokens: tuple[int, int] = (800, 300)) -> dict:
    return {"model": "gpt-6.1-sol", "usage": {"prompt_tokens": tokens[0], "completion_tokens": tokens[1]},
            "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(obj)}}]}


def reading(highlight=False, leave_out=False, ending="none", line="", follow_up="") -> dict:
    return {"highlight": highlight, "leave_out": leave_out, "ending": ending, "line": line, "follow_up": follow_up}


def main() -> int:
    from web.backend import director, oai

    print("the reading is held to what it may be")
    said = "we were there nine hours and i could not feel my legs after"
    r = director.check_reading(reading(highlight=True, line="Nine hours", follow_up="What were you rehearsing for? And who with?"),
                               said, "highlight", None, True)
    check("a meaning, her own words for the screen, and one question",
          r == {"means": {"highlight": True}, "read": "ai", "line": "nine hours", "follow": "What were you rehearsing for?"}, json.dumps(r))
    r = director.check_reading(reading(highlight=True, line="a magical nine hours"), said, "highlight", None, True)
    check("a line that isn't word for word hers is thrown away", r["line"] == "" and r["means"] == {"highlight": True})
    r = director.check_reading(reading(highlight=True, line="we were there nine hours and i could not feel"), said, "highlight", None, True)
    check("so is one too long to be a caption", r["line"] == "")
    r = director.check_reading(reading(highlight=True), said, "highlight", {}, True)
    check("her tap outranks it: 'just part of the day' stays that", r["means"] == {} and r["read"] is None)
    r = director.check_reading(reading(ending="quiet"), said, "highlight", None, True)
    check("an ending is only read where the ending was asked about", r["means"] == {}
          and director.check_reading(reading(ending="quiet"), said, "ending", None, True)["means"] == {"ending": "quiet"})
    r = director.check_reading(reading(follow_up="What were you rehearsing for?"), said, "highlight", None, False)
    check("no follow-up when none may be asked", r["follow"] == "")
    check("a follow-up that isn't a question isn't asked", director.check_reading(reading(follow_up="Tell me more about it."), said, "highlight", None, True)["follow"] == "")
    check("leaving out wins over highlight", director.check_reading(reading(highlight=True, leave_out=True), said, "highlight", None, True)["means"] == {"leave_out": True})

    print("the price, before anything")
    p = director.price(4)
    check("about a cent an answer on the course model, and a most for the whole talk",
          0 < p["per"] < 0.05 and abs(p["most"] - p["per"] * p["calls"]) < 0.002 and p["calls"] == 4 * (1 + director.FOLLOW_MAX) + 1, json.dumps(p))

    api(director, oai)
    print()
    print("all passed" if not failures else f"{len(failures)} failed: {failures}")
    return 1 if failures else 0


def api(director, oai) -> None:
    from fastapi.testclient import TestClient
    from tests.test_director import SRCS, TMP, WHEN, clip
    from tests.test_projects import wait
    from web.backend import app as backend, bed, cut

    paths = [clip(TMP / f"da-{i}.mp4", 7 + i % 3, SRCS[i], WHEN[i]) for i in range(8)]
    real_cand, real_post = bed.candidates, oai._post
    bed.candidates = lambda pace, own, progress=None: ([], "nothing")
    calls: list[dict] = []
    queue: list = []

    def post(url, body, headers):
        calls.append(body)
        nxt = queue.pop(0) if queue else reading()
        if isinstance(nxt, Exception):
            raise nxt
        return nxt if "choices" in nxt else reply(nxt)
    oai._post = post
    try:
        with TestClient(backend.app) as c:
            c.post("/api/projects", json={"name": "A day"})
            wait(c, c.post("/api/import", json={"paths": paths}).json())
            for rec in backend.CLIPS.values():
                for sh in rec.get("shots", []):
                    sh["utility"] = False
            backend._refresh_catalog()

            print("the switch on is not a yes")
            check("AI off: no price is offered", c.get("/api/director").json()["talk_ai"] is None)
            os.environ["OPENAI_API_KEY"] = "sk-test"
            oai.switch(True)
            d = c.get("/api/director").json()
            asks = [a for a in d["asks"] if a["kind"] != "ending"]
            end = d["asks"][-1]
            a1, a2 = asks[0], asks[1]
            check("AI on: the price is shown, nothing agreed, nothing sent",
                  d["talk_ai"] and not d["talk_ai"]["agreed"] and d["talk_ai"]["most"] > d["talk_ai"]["per"] > 0 and not calls, json.dumps(d["talk_ai"]))
            c.post("/api/director/mode", json={"mode": "talk"})          # she chose to talk, without AI
            said = "we were there nine hours and i could not feel my legs after"
            d = c.post("/api/director/answer", json={"ask": a1["id"], "text": said}).json()
            f = next(x for x in d["facts"] if x["ask"] == a1["id"])
            check("on but not agreed: her answer is read by the rules, the model is not asked",
                  not calls and f["read"] is None and f["means"] == {} and d["talk_ai"]["spent"] == 0)

            print("with her yes")
            most = d["talk_ai"]["most"]
            d = c.post("/api/director/mode", json={"mode": "talk", "ai_ok": most}).json()
            check("agreed to at most the price shown", d["talk_ai"]["agreed"] and d["talk_ai"]["ok"] == most and d["talk_ai"]["left"])
            d = c.post("/api/director/answer", json={"ask": a2["id"], "chip": "out"}).json()
            check("a tap alone is never sent", not calls and next(x for x in d["facts"] if x["ask"] == a2["id"])["means"] == {"leave_out": True})
            queue.append(reading(highlight=True, line="Nine hours", follow_up="What were you rehearsing for?"))
            d = c.post("/api/director/answer", json={"ask": a1["id"], "text": said}).json()
            f = next(x for x in d["facts"] if x["ask"] == a1["id"])
            q = next(a for a in d["asks"] if a["id"] == a1["id"])
            check("words are read by the model: what they mean, her own words for the screen, one more question",
                  len(calls) == 1 and f["means"] == {"highlight": True} and f["read"] == "ai" and f["line"] == "nine hours"
                  and q["follow"] == "What were you rehearsing for?" and f["text"] == said, json.dumps(f))
            sent = json.dumps(calls[0])
            check("only text went: her words, the scenes; no picture, no recording, a strict answer shape",
                  said in sent and "image_url" not in sent and "audio" not in sent and calls[0]["response_format"]["json_schema"]["strict"]
                  and calls[0]["response_format"]["json_schema"]["name"] == "director_reading" and calls[0]["max_completion_tokens"] == director.AI_MAX_TOKENS)
            check("the plan says so, with the words it picked", any("highlight" in w for w in d["will"]) and any("“nine hours”" in w for w in d["will"]), json.dumps(d["will"]))
            cost1 = d["talk_ai"]["spent"]
            check("its cost is counted against what she agreed and kept with the video",
                  cost1 > 0 and backend.PROJECT["p"].events[-1]["kind"] == "director" and c.get("/api/session").json()["ai_spent"] == cost1, str(cost1))

            print("one follow-up, then no more")
            queue.append(reading(highlight=True, follow_up="And how did the showcase go?"))
            d = c.post("/api/director/follow", json={"ask": a1["id"], "text": "the winter showcase next week"}).json()
            f = next(x for x in d["facts"] if x["ask"] == a1["id"])
            check("her reply joins her answer; the model reads once more and is told not to ask again",
                  len(calls) == 2 and f["more"] == [{"q": "What were you rehearsing for?", "text": "the winter showcase next week"}]
                  and "DO NOT ASK A FOLLOW-UP" in json.dumps(calls[1]) and "winter showcase" in json.dumps(calls[1]))
            check("and a second follow-up it offers anyway is not asked", next(a for a in d["asks"] if a["id"] == a1["id"])["follow"] is None)
            check("there is no question waiting to answer twice", c.post("/api/director/follow", json={"ask": a1["id"], "text": "x"}).status_code == 409)

            print("hers to take back")
            d = c.post(f"/api/director/facts/{f['id']}", json={"means": {}}).json()
            d = c.post(f"/api/director/facts/{f['id']}", json={"line": ""}).json()
            f2 = next(x for x in d["facts"] if x["id"] == f["id"])
            check("'not what I meant' and 'don't use them' clear the reading and the line, not her words",
                  f2["means"] == {} and f2["line"] == "" and f2["text"] == said and not any("highlight" in w or "nine hours" in w for w in d["will"]))
            check("a line can only ever be set to words of hers",
                  next(x for x in c.post(f"/api/director/facts/{f['id']}", json={"line": "the best day ever"}).json()["facts"] if x["id"] == f["id"])["line"] == "")

            print("her tap outranks the model")
            queue.append(reading(highlight=True, line="first coffee"))
            check("a tap that isn't one of this question's answers is refused, not read as no tap",
                  c.post("/api/director/answer", json={"ask": a1["id"], "text": "x", "chip": "no-such-answer"}).status_code == 422 and not queue[:-1])
            neutral = a1["chips"][1]["id"]            # "just part of the day" / "a regular one" / "it was nothing"
            d = c.post("/api/director/answer", json={"ask": a1["id"], "text": "first coffee of the term, nothing much", "chip": neutral}).json()
            f = next(x for x in d["facts"] if x["ask"] == a1["id"])
            check("she tapped 'just part of the day': the model saying highlight changes nothing, its line of her words is kept",
                  len(calls) == 3 and f["means"] == {} and f["line"] == "first coffee", json.dumps(f))

            print("when the model can't be used")
            queue.append(oai.OAIError("couldn't reach OpenAI, or the answer was cut off on the way"))
            d = c.post("/api/director/answer", json={"ask": end["id"], "text": "keep it quiet at the end"}).json()
            f = next(x for x in d["facts"] if x["ask"] == end["id"])
            check("unreachable: the rules' reading stands and she is told",
                  f["means"] == {"ending": "quiet"} and f["read"] == "rules" and "usual rules" in (d["note"] or ""), str(d["note"]))
            before = d["talk_ai"]["spent"]
            queue.append({"model": "gpt-6.1-sol", "usage": {"prompt_tokens": 800, "completion_tokens": 2500},
                          "choices": [{"finish_reason": "length", "message": {"content": "{"}}]})
            d = c.post("/api/director/answer", json={"ask": end["id"], "text": "i want to say thanks to everyone"}).json()
            check("a cut-off answer still costs what it cost, and is counted", d["talk_ai"]["spent"] > before and "usual rules" in (d["note"] or "")
                  and backend.PROJECT["p"].events[-1].get("error"), f"{before} -> {d['talk_ai']['spent']}")

            print("the story, placed on scenes")
            scs = director.scenes(backend.CLIPS, cut.for_story(backend.PLAN["plan"]))
            told = "Class all morning, then a quick lunch I'd rather skip, and the evening was the best part."
            direct = next(s for s in scs if s["id"] == a1["scene"])["n"] + 1         # a scene she answered herself
            free = [s["n"] + 1 for s in scs if s["id"] not in {a1["scene"], a2["scene"], end["scene"]}]
            queue.append({"scenes": [{"scene": free[0], "highlight": True, "leave_out": False, "quote": "the evening was the best part"},
                                     {"scene": free[0], "highlight": False, "leave_out": True, "quote": ""},
                                     {"scene": 99, "highlight": True, "leave_out": False, "quote": ""},
                                     {"scene": direct, "highlight": True, "leave_out": False, "quote": "Class all morning"},
                                     {"scene": free[1], "highlight": False, "leave_out": False, "quote": "a lovely slow afternoon"}]})
            n_before = len(d["facts"])
            d = c.post("/api/director/answer", json={"ask": None, "text": told}).json()
            st = [x for x in d["facts"] if x["kind"] == "story"]
            check("one answer about one scene: hers word for word, marked as AI's reading",
                  len(st) == 1 and len(d["facts"]) == n_before + 1 and st[0]["text"] == "the evening was the best part"
                  and st[0]["means"] == {"highlight": True} and st[0]["read"] == "ai" and st[0]["scene"] == scs[free[0] - 1]["id"], json.dumps(st))
            check("the same scene twice, a scene that isn't there, a made-up quote and a scene she answered herself are left alone",
                  calls[-1]["response_format"]["json_schema"]["name"] == "director_story"
                  and next(x for x in d["facts"] if x["ask"] == a1["id"])["means"] == {})
            check("a story line is not put on screen by itself", not any("best part" in w and "on screen" in w for w in d["will"]))
            queue.append({"scenes": []})
            d = c.post("/api/director/answer", json={"ask": None, "text": "Just a normal day."}).json()
            check("told again: what the earlier telling gave is replaced", not [x for x in d["facts"] if x["kind"] == "story"])

            print("what she agreed is the most")
            n = len(calls)
            d = c.post("/api/director/mode", json={"mode": "talk", "ai_ok": d["talk_ai"]["per"]}).json()     # room for one reading
            queue.append(reading(highlight=True))
            d = c.post("/api/director/answer", json={"ask": a1["id"], "text": "this is what the whole day was about"}).json()
            check("one reading fits", len(calls) == n + 1 and next(x for x in d["facts"] if x["ask"] == a1["id"])["read"] == "ai" and not d["talk_ai"]["left"])
            d = c.post("/api/director/answer", json={"ask": a1["id"], "text": "honestly it mattered more than anything else that day"}).json()
            check("the next does not: nothing is sent, the rules read it, and she is told why",
                  len(calls) == n + 1 and "used up" in (d["note"] or "") and next(x for x in d["facts"] if x["ask"] == a1["id"])["read"] != "ai", str(d["note"]))
            d = c.post("/api/director/mode", json={"mode": "talk", "ai_ok": most}).json()
            oai.switch(False)
            d = c.post("/api/director/answer", json={"ask": a1["id"], "text": "it was the main thing for me"}).json()
            check("switched off mid-talk: nothing is sent", len(calls) == n + 1 and d["talk_ai"] is None)
            total = sum(e["cost"] for e in backend.PROJECT["p"].events if e["kind"] == "director")
            check("everything it cost is on the video's record", abs(c.get("/api/session").json()["ai_spent"] - total) < 1e-6 and total > 0, f"${total:.4f}")
    finally:
        bed.candidates, oai._post = real_cand, real_post
        oai.switch(False)
        os.environ["OPENAI_API_KEY"] = ""


if __name__ == "__main__":
    sys.exit(main())
