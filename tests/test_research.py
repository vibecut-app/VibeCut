"""The optional research provider (web/backend/research.py) and the director
that may use it (cutplan.py). Interface: design/specs/research-provider.md.

Each case differs from its control in one respect:

- no provider: no guidance, the trace says why, and what the director is
  sent is byte for byte what it was sent before (control);
- a provider answering the documented shape: its six sections reach the
  director's package as recommendations, in the provider's order, cut to
  MAX_ITEMS a section and MAX_CHARS in all;
- a provider that raises, one that never answers, one answering another
  version, one answering rubbish: each ends as no guidance with its reason,
  and the director's package is the control's again;
- the request carries no clip name, place or word of the creator's;
- a saved response (VIBECUT_RESEARCH_FILE) is read as a provider;
  VIBECUT_RESEARCH=0 switches all of it off.

    python tests/test_research.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time

os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-research-")
os.environ["VIBECUT_BED"] = "0"
for k in ("VIBECUT_RESEARCH", "VIBECUT_RESEARCH_FILE"):
    os.environ.pop(k, None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fake_shoot as fs  # noqa: E402
from web.backend import cutplan as cp, research as rs  # noqa: E402

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("  ok   " if ok else "  FAIL ") + name + (f"   [{detail}]" if detail and not ok else ""))
    if not ok:
        failures.append(name)


CLIPS = {c["id"]: c for c in [
    fs.clip("coffee", 8.0, hour=9, voice=[0.9] * 8, words=fs.sentence("this is the best coffee in town", 1.0)),
    fs.clip("walk", 10.0, hour=10, motion=[40.0] * 10),
    fs.clip("desk", 6.0, hour=14),
]}
CLIPS["walk"]["shots"][0]["labels"] = [["street", 0.8], ["tree", 0.1]]

GOOD = {
    "version": 1,
    "library": {"id": "lib-test", "updated": "2026-12-14", "references": 40, "creators": 22},
    "narrative_strategies": [{"id": "ns1", "name": "Open on the payoff", "guidance": "Show a glimpse of the day's best moment first.",
                              "when": "one moment clearly outranks the rest", "evidence": {"references": 12, "creators": 9}, "confidence": 0.8}],
    "editing_patterns": [{"name": f"pattern {k}", "guidance": f"do thing {k}", "when": "someone talks to the lens"} for k in range(7)],
    "pacing": [{"guidance": "Hold talk for its sentence; b-roll about two seconds.", "numbers": {"broll_s": 2.2}}],
    "audio": ["Let the music step out under a spoken line."],
    "typography": [{"guidance": "Few words, small and low."}],
    "anti_patterns": [{"name": "Wall of music", "guidance": "One music level under everything.", "instead": "duck it under talk"},
                      {"name": "no guidance here"}],
}

print("the request")
q = rs.query(CLIPS, "tall", 45.0, "calm", "A day in my life at Columbia", "cozy")
blob = json.dumps(q)
check("it says what is being planned", q["version"] == 1 and q["video"]["format"] == "tall" and q["video"]["target_s"] == 45.0
      and q["footage"]["clips"] == 3 and q["footage"]["seconds_filmed"] == 24.0, blob[:200])
check("talking is a share, counted from the clip that has a voice", abs(q["footage"]["talking_share"] - 8 / 24) < 0.02, str(q["footage"]))
check("labels only above the line the director uses", q["footage"]["labels"] == ["street"], str(q["footage"]["labels"]))
check("nothing of the creator's is in it", not any(w in blob for w in ("coffee.MOV", "walk.MOV", "best coffee", "Columbia", "/nowhere")), blob)
check("it asks for the six sections", q["want"] == [k for k, _ in rs.SECTIONS] and len(q["want"]) == 6)

print("no provider (control)")
rs.use(None)
none, facts = rs.consult(q)
check("no guidance, and the reason is said", none is None and facts["used"] is False and facts.get("why"), str(facts))
check("no guidance is no text", rs.text(None) == "")
base = cp.package(CLIPS, None, "tall", 45.0, "A day", images=False, listen=False)
same = cp.package(CLIPS, None, "tall", 45.0, "A day", images=False, listen=False, research=rs.text(none))
check("the director's package is what it was", base == same)
cost_without = cp.estimate(CLIPS)

print("a provider answering the documented shape")
asked = {}


def good(request: dict) -> dict:
    asked["q"] = request
    request["video"]["format"] = "scribbled"       # a provider can't change the caller's request
    return GOOD


rs.use(good)
got, facts = rs.consult(q)
check("the provider got the request", asked["q"]["footage"]["clips"] == 3 and q["video"]["format"] == "tall")
check("guidance came back and the trace says from where", got is not None and facts["used"] is True
      and facts["library"]["references"] == 40 and facts["items"]["editing_patterns"] == rs.MAX_ITEMS, str(facts))
check("a section is cut to its limit, the provider's order kept",
      [x["name"] for x in got["editing_patterns"]] == [f"pattern {k}" for k in range(rs.MAX_ITEMS)])
check("a bare string is taken as guidance; an item without any is dropped",
      got["audio"][0]["guidance"].startswith("Let the music") and len(got["anti_patterns"]) == 1)
txt = rs.text(got)
check("every section reaches the director", all(t in txt for _, t in rs.SECTIONS), txt[:120])
check("worded as recommendation, outranked by the footage and the rules",
      "recommendations" in txt and "outrank" in txt and "never copy" in txt.lower())
check("with its situation, its evidence and what to do instead",
      "when: one moment clearly outranks the rest" in txt and "seen in 12 videos by 9 creators" in txt and "Instead: duck it under talk" in txt)
check("inside its size", len(txt) <= rs.MAX_CHARS + 400, str(len(txt)))
big = rs.normalise({**GOOD, "editing_patterns": [{"guidance": "x" * 300, "when": "y" * 190} for _ in range(4)],
                    "pacing": [{"guidance": "p" * 300}] * 4, "audio": [{"guidance": "a" * 300}] * 4,
                    "typography": [{"guidance": "t" * 300}] * 4, "anti_patterns": [{"guidance": "n" * 300}] * 4})
check("a large library is cut, not passed on whole", len(rs.text(big)) <= rs.MAX_CHARS + 400, str(len(rs.text(big))))
with_it = cp.package(CLIPS, None, "tall", 45.0, "A day", images=False, listen=False, research=txt)
check("it rides on the director's package, after the footage's own head", with_it["head"].startswith(base["head"])
      and "Open on the payoff" in with_it["head"] and with_it["clips"] == base["clips"])
check("the estimate counts it", cp.estimate(CLIPS) > cost_without)

sent = {}
PLAN = {"understanding": "u", "concepts": [{"name": "a", "idea": "i", "opening": "o", "ending": "e"}], "chosen": "a", "why_chosen": "w",
        "title": "", "title_at_shot": 0, "music": {"feel": "calm", "starts_at_shot": 1, "out_for_shots": [], "drop_at_shot": 0},
        "scenes": [{"name": "s", "purpose": "p", "shots": [{"clip": "walk.MOV", "in": 1.0, "out": 4.0, "purpose": "p", "sound": "under",
                                                            "join": "cut", "text": "", "free": True}]}]}


def post(url, body, headers):
    sent["body"] = body
    return {"choices": [{"message": {"content": json.dumps(PLAN)}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 9000, "completion_tokens": 2000}, "model": "stand-in"}


os.environ["OPENAI_API_KEY"] = "test-not-a-key"
try:
    answer, _usage = cp.ask(CLIPS, None, "tall", 45.0, "A day", post=post, research=txt)
    said = " ".join(p["text"] for p in sent["body"]["messages"][1]["content"] if p["type"] == "text")
    check("the model is sent the recommendations with the footage", "Open on the payoff" in said and "walk.MOV" in said)
    cp.ask(CLIPS, None, "tall", 45.0, "A day", post=post)
    said = " ".join(p["text"] for p in sent["body"]["messages"][1]["content"] if p["type"] == "text")
    check("and without a provider, none (control)", "Open on the payoff" not in said and "walk.MOV" in said)
finally:
    os.environ.pop("OPENAI_API_KEY", None)
checked, notes = cp.check(answer, CLIPS, listen=False)
check("the plan is held to the footage either way", len(cp.shots_of(checked)) == 1)

print("providers that don't deliver")


def raises(_q):
    raise RuntimeError("library not built")


def hangs(_q):
    time.sleep(5)
    return GOOD


for name, fn, word, kw in [("one that raises", raises, "failed", {}), ("one that never answers", hangs, "within", {"timeout": 0.2}),
                           ("another version", lambda _q: {**GOOD, "version": 2}, "nothing usable", {}),
                           ("not an object", lambda _q: ["a", "b"], "nothing usable", {}),
                           ("empty sections", lambda _q: {"version": 1, "pacing": []}, "nothing usable", {}),
                           ("nonsense inside", lambda _q: {"version": 1, "pacing": [3, None, {"guidance": {"a": 1}}]}, "nothing usable", {})]:
    rs.use(fn)
    t0 = time.time()
    g, f = rs.consult(q, **kw)
    check(f"{name}: no guidance, reason said, Make not kept waiting", g is None and word in f["why"] and time.time() - t0 < 2.0, str(f))
    check(f"{name}: the director's package is the control's",
          cp.package(CLIPS, None, "tall", 45.0, "A day", images=False, listen=False, research=rs.text(g)) == base)

print("a saved response, and the switch")
rs.use(None)
path = os.path.join(os.environ["VIBECUT_CACHE"], "research.json")
with open(path, "w") as fh:
    json.dump(GOOD, fh)
os.environ["VIBECUT_RESEARCH_FILE"] = path
g, f = rs.consult(q)
check("a response saved ahead of time is read as a provider", g is not None and "saved response" in f["source"], str(f))
os.environ["VIBECUT_RESEARCH_FILE"] = path + ".missing"
g, f = rs.consult(q)
check("a file that isn't there is no guidance", g is None and "failed" in f["why"], str(f))
os.environ["VIBECUT_RESEARCH_FILE"] = path
os.environ["VIBECUT_RESEARCH"] = "0"
g, f = rs.consult(q)
check("switched off, nothing is asked", g is None and "switched off" in f["why"] and not rs.available(), str(f))
os.environ.pop("VIBECUT_RESEARCH", None)
os.environ.pop("VIBECUT_RESEARCH_FILE", None)

print()
print("ALL PASS" if not failures else f"{len(failures)} FAILED: " + "; ".join(failures))
sys.exit(1 if failures else 0)
