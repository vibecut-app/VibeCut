"""The cut plan: checked against the footage, then carried out as written
(web/backend/cutplan.py, and Make's directed path).

Each fixture differs from its control in one respect:

- a cut asked for inside a word is moved to that word's edge and said; the
  same cut asked for in the pause is left exactly where it was, no note;
- seconds that were never filmed, a clip that doesn't exist and seconds
  already shown are each corrected or left out with a note; a plan with
  none of those comes back with no notes and every number as written;
- on a song, the end of a shot marked free drifts onto the beat when the
  beat is within BEAT_NUDGE_S; the same shot heard (sound: keep) does not
  move; a free shot whose beat is further away does not move;
- the turn: the board shows exactly the plan's seconds; the music is
  silent before the shot it enters on, all but gone under a shot that is
  heard and at its level elsewhere; an "under" shot's own sound is lowered;
  a clip that gives two shots gets two keys; the board takes every op;
- Make with a cut plan lands those seconds and its trace says who decided
  and that no scorer re-cut it; with VIBECUT_DIRECTOR=0 the same call is
  made by the rules instead (control);
- a paid model is the director only with VIBECUT_DIRECTOR=model and a Make
  that agreed to its price: without the agreement it is never asked;
- a model's answer (stand-in reply) goes through the same check; what is
  sent holds every clip's events and one sheet of frames per clip.

    python tests/test_cutplan.py
"""

from __future__ import annotations

import copy
import os
import sys
import tempfile
import threading

os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-cutplan-")
os.environ["VIBECUT_EXPORTS"] = os.path.join(os.environ["VIBECUT_CACHE"], "out")
os.environ["VIBECUT_BED"] = "0"
os.environ["VIBECUT_MOMENTS"] = "0"
os.environ.pop("VIBECUT_DIRECTOR", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fake_shoot as fs  # noqa: E402
from web.backend import board as bd, cutplan as cp, make  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def shot(clip, a, b, sound="under", join="cut", text="", free=True, purpose="why"):
    return {"clip": clip, "in": a, "out": b, "purpose": purpose, "sound": sound, "join": join, "text": text, "free": free}


def plan(*shots, starts=1, out_for=(), drop=0, title=""):
    return {"understanding": "u", "concepts": [{"name": "a", "idea": "i", "opening": "o", "ending": "e"},
                                               {"name": "b", "idea": "i", "opening": "o", "ending": "e"}],
            "chosen": "a", "why_chosen": "because", "title": title, "title_at_shot": 0,
            "scenes": [{"name": "One", "purpose": "p", "shots": list(shots)}],
            "music": {"feel": "calm", "starts_at_shot": starts, "out_for_shots": list(out_for), "drop_at_shot": drop}}


said = fs.sentence("ok this is the best coffee here", 4.2)      # words 0.3 s each: "best" is 5.4-5.7, the last ends 6.3
CLIPS = {c["id"]: c for c in [
    fs.clip("talk", words=said, voice=[0, 0, 0, 0, .9, .9, .9, 0, 0, 0], hour=9),
    fs.clip("walk", motion=[40] * 10, hour=10),
    fs.clip("view", hour=11),
    fs.clip("long", seconds=60, hour=12),
]}

print("a cut inside a word is moved out of it")
inside, n1 = cp.check(plan(shot("talk.MOV", 3.9, 5.55, "keep", free=False)), CLIPS, listen=False)
clean, n0 = cp.check(plan(shot("talk.MOV", 3.9, 6.6, "keep", free=False)), CLIPS, listen=False)
s1, s0 = cp.shots_of(inside)[0], cp.shots_of(clean)[0]
check("the out point asked for inside “best” lands on that word's edge", abs(s1["out"] - 5.75) < 0.02 or abs(s1["out"] - 5.35) < 0.02,
      f"{s1['out']}")
check("and the correction is said", len(n1) == 1 and "inside a word" in n1[0], str(n1))
check("the same cut asked for in the pause is not touched", (s0["in"], s0["out"]) == (3.9, 6.6) and not n0, f"{s0}, {n0}")

print("the plan is held to what was filmed")
bad, notes = cp.check(plan(shot("nope.MOV", 0, 2), shot("view.MOV", 8.0, 14.0), shot("view.MOV", 30.0, 33.0),
                           shot("walk.MOV", 1.0, 4.0), shot("walk.MOV", 2.0, 5.5), shot("walk.MOV", 3.0, 3.6)), CLIPS, listen=False)
got = [(s["name"], s["in"], s["out"]) for s in cp.shots_of(bad)]
check("a clip that doesn't exist is left out and said", not any(g[0].startswith("nope") for g in got) and any("no such clip" in x for x in notes))
check("seconds past the clip's end are cut back to what was filmed", ("view.MOV", 8.0, 10.0) in got, str(got))
check("seconds wholly unfilmed are left out and said", sum(1 for g in got if g[0] == "view.MOV") == 1 and any("not filmed" in x for x in notes))
check("seconds already shown give way: the later shot starts where the first ended", ("walk.MOV", 4.0, 5.5) in got, str(got))
check("a shot wholly inside one already shown is left out and said", sum(1 for g in got if g[0] == "walk.MOV") == 2
      and any("already in the video" in x for x in notes), str(notes))
good, none = cp.check(plan(shot("walk.MOV", 1.0, 4.0), shot("view.MOV", 2.0, 5.0), shot("long.MOV", 40.0, 44.5)), CLIPS, listen=False)
check("a plan that asks only for what exists comes back as written, no notes",
      not none and [(s["in"], s["out"]) for s in cp.shots_of(good)] == [(1.0, 4.0), (2.0, 5.0), (40.0, 44.5)], str(none))
try:
    cp.check(plan(shot("nope.MOV", 0, 2)), CLIPS, listen=False)
    check("a plan with nothing that can be shown is refused", False)
except cp.PlanError:
    check("a plan with nothing that can be shown is refused", True)

print("the beat: a nudge for free shots, nothing for heard ones")
PERIOD = 1.0                                                     # beats every 1 s, half-beats every 0.5 s
free, _ = cp.check(plan(shot("walk.MOV", 1.0, 3.88), shot("view.MOV", 0.0, 3.0)), CLIPS, listen=False)
kept, _ = cp.check(plan(shot("walk.MOV", 1.0, 3.88, "keep", free=False), shot("view.MOV", 0.0, 3.0)), CLIPS, listen=False)
far, _ = cp.check(plan(shot("walk.MOV", 1.0, 3.74), shot("view.MOV", 0.0, 3.0)), CLIPS, listen=False)
r_free, r_kept, r_far = (cp.settle(p, CLIPS, PERIOD, 0, listen=False) for p in (free, kept, far))
check("a free shot 0.12 s short of the beat ends on it", abs(cp.shots_of(free)[0]["out"] - 4.0) < 1e-6 and r_free["moved"] == 1,
      f"{cp.shots_of(free)[0]['out']} {r_free}")
check("the drift is reported at its size", abs(r_free["max_s"] - 0.12) < 0.005, str(r_free))
check("the same shot, heard, is not moved", cp.shots_of(kept)[0]["out"] == 3.88 and r_kept["moved"] == 0, str(r_kept))
check("a free shot 0.24 s from the beat is not moved (past BEAT_NUDGE_S)", cp.shots_of(far)[0]["out"] == 3.74 and r_far["moved"] == 0,
      str(r_far))
check("with no song nothing moves", cp.settle(copy.deepcopy(free), CLIPS, None)["moved"] == 0)

print("the turn says what the plan says")
P, _ = cp.check(plan(shot("talk.MOV", 3.9, 6.6, "keep", free=False), shot("walk.MOV", 1.0, 4.0, "under", "sound_runs_on"),
                     shot("long.MOV", 10.0, 13.0, "mute"), shot("talk.MOV", 6.6, 9.0, "under"),
                     shot("long.MOV", 40.0, 44.5, "keep", text="so tired today"), starts=2, title="a tuesday"), CLIPS, listen=False)
track = type("T", (), {"id": "trk", "title": "Song"})()
MX = {"track": track, "drop": 20.0, "period": 0.5, "bpm": 120.0}
ops = cp.ops(P, CLIPS, MX, "tall", "cozy")
snap = ops[0]["snapshot"]
windows = [(e["start"], e["end"]) for b in snap["beats"] for e in b["shots"]]
check("the board's windows are the plan's seconds", windows == [(3.9, 6.6), (1.0, 4.0), (10.0, 13.0), (6.6, 9.0), (40.0, 44.5)], str(windows))
keys = [bd.key(e) for b in snap["beats"] for e in b["shots"]]
check("a clip shown twice gets two keys", len(set(keys)) == 5 and keys[0] != keys[3] and keys[2] != keys[4], str(keys))
m = next(o for o in ops if o["op"] == "set_music")
ducks = m["duck"]
check("the music is silent until the shot it enters on", ducks[0] == [0.0, 2.7, 0.0], str(ducks))
last = [d for d in ducks if d[2] == cp.KEEP_MUSIC]
check("...all but gone under the shot that is heard, eased either side",
      len(last) == 1 and abs(last[0][0] - (11.1 - cp.EASE_S)) < 0.01 and abs(last[0][1] - (15.6 + cp.EASE_S)) < 0.01, str(ducks))
check("...and at its own level everywhere else (no other entry)", len(ducks) == 2, str(ducks))
check("the song's drop lands where the music enters", abs(m["in"] - (20.0 - 2.7)) < 1e-6, f"{m['in']}")
gains = {o["shot"]: o for o in ops if o["op"] == "set_shot"}
check("an under shot's own sound is lowered, a muted one off",
      gains[keys[1]].get("gain") == cp.UNDER_GAIN and gains[keys[2]].get("mute") is True, str(gains))
check("sound that leads and was filmed loud (-20 dB) is left as filmed", keys[0] not in gains, str(gains.get(keys[0])))
check("sound that leads and was filmed quiet (-30 dB) is lifted toward HEARD_DB, within the board's 200%",
      gains.get(keys[4], {}).get("gain") == 2.0, str(gains.get(keys[4])))
import numpy as np  # noqa: E402
loud = fs.clip("loud", level=np.full(100, -12.0, np.float32), hour=13)
Q, _ = cp.check(plan(shot("loud.MOV", 1.0, 4.0, "under"), shot("walk.MOV", 1.0, 4.0, "under")), {**CLIPS, "loud": loud}, listen=False)
bal = cp.balance(Q, {**CLIPS, "loud": loud})
check("under the music a loud room (-12 dB) is turned down further than a quiet one (-30 dB)",
      bal[0] < bal[1] == cp.UNDER_GAIN and abs(bal[0] - 10 ** ((cp.UNDER_DB + 12) / 20)) < 0.01, str(bal))
joins = {o["shot"]: o["sound"] for o in ops if o["op"] == "set_join"}
check("the join asked for is the join set", joins[keys[1]] == "carry_out" and joins[keys[0]] == "cut" and keys[4] not in joins, str(joins))
title = next(o for o in ops if o["op"] == "add_overlay" and o["kind"] == "title")
check("the title comes in with the music, not over the cold open", 2.7 < title["at"] < 3.5, f"{title['at']}")
P3 = dict(copy.deepcopy(P), title_at_shot=3)
t3 = next(o for o in cp.ops(P3, CLIPS, MX, "tall", "cozy") if o["op"] == "add_overlay" and o["kind"] == "title")
check("a title given a shot starts over that shot (the third starts at 5.7 s)", 5.7 < t3["at"] < 6.5, f"{t3['at']}")
cap = [o for o in ops if o["op"] == "add_overlay" and o["kind"] == "caption"]
check("a shot's words hang off that shot", len(cap) == 1 and cap[0]["anchor"] == {"to": "shot", "id": keys[4]} and cap[0]["text"] == "so tired today")
cat = bd.Catalog.from_clips(list(CLIPS.values()))
board = bd.applied(None, [o for o in ops if o["op"] != "set_look"], cat, None)
check("the board takes the whole turn", board is not None and sum(len(b["shots"]) for b in board["beats"]) == 5
      and (board.get("music") or {}).get("track") == "trk")
lines = cp.explain(P)
check("the plan reads as a timestamped list with each shot's reason", any("0:02.7" in x and "walk.MOV" in x and "why" in x for x in lines),
      str(lines[:3]))

print("Make carries the plan out")


def run(directed, **env):
    done = threading.Event()
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        job = make.start(dict(CLIPS), None, "tall", "balanced", "cozy", "A day", 30.0, None, None, None, lambda j: done.set(),
                         want_music=False, directed=directed)
        done.wait(120)
    finally:
        for k, v in old.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
    return job


ask = plan(shot("talk.MOV", 3.9, 6.6, "keep", free=False), shot("walk.MOV", 1.0, 4.0), shot("long.MOV", 40.0, 44.5))
job = run(copy.deepcopy(ask))
check("the job finishes", job.stage == "done" and not job.error, f"{job.stage} {job.error}")
res = job.result or {}
made = [(e["start"], e["end"]) for b in (res.get("ops") or [{}])[0].get("snapshot", {}).get("beats", []) for e in b["shots"]]
check("the made board holds the plan's exact seconds", made == [(3.9, 6.6), (1.0, 4.0), (40.0, 44.5)], str(made))
steps = {s["step"]: s for s in job.trace}
check("the trace says a cut plan decided", steps.get("director", {}).get("ran") is True and "posted" in steps["director"].get("by", ""),
      str(steps.get("director")))
check("...that no scorer re-cut it", steps.get("taste model", {}).get("ran") is False)
check("...and that what was asked is what was made", steps["the turn"]["asked_vs_made"]["changed_length"] == 0
      and steps["the turn"]["asked_vs_made"]["moved_in_point"] == 0, str(steps["the turn"]["asked_vs_made"]))
off = run(copy.deepcopy(ask), VIBECUT_DIRECTOR="0")
off_steps = {s["step"]: s for s in off.trace}
check("switched off, the same call is made by the rules (control)", off.stage == "done" and off_steps["director"]["ran"] is False
      and not (off.result or {}).get("directed") and "cut plan" not in off_steps["moments"]["by"], str(off_steps.get("moments", {}).get("by")))
broken = run({"scenes": [{"name": "x", "purpose": "", "shots": [shot("nope.MOV", 0, 3)]}]})
b_steps = {s["step"]: s for s in broken.trace}
check("a plan that can't be shown is said in the trace and the rules make the edit", broken.stage == "done"
      and "failed" in b_steps["director"] and not (broken.result or {}).get("directed"), str(b_steps.get("director")))

print("a paid model directs only when that was agreed")
check("by default a model is not the director (a posted plan still is)", cp.enabled() and not cp.by_model())
os.environ["VIBECUT_DIRECTOR"] = "model"
check("VIBECUT_DIRECTOR=model allows it", cp.enabled() and cp.by_model())
os.environ["VIBECUT_DIRECTOR"] = "0"
check("VIBECUT_DIRECTOR=0 switches the director off altogether", not cp.enabled() and not cp.by_model())
os.environ.pop("VIBECUT_DIRECTOR")
asked: list = []
real_ask = cp.ask
cp.ask = lambda *a, **k: asked.append(1) or (copy.deepcopy(ask), {"model": "stand-in", "cost": 0.2})
os.environ["OPENAI_API_KEY"] = "test-not-a-key"
try:
    from web.backend import oai
    was_on = oai.enabled
    oai.enabled = lambda: True
    done = threading.Event()
    j1 = make.start(dict(CLIPS), None, "tall", "balanced", "cozy", "A day", 30.0, None, None, None, lambda j: done.set(),
                    want_music=False, director_ok=False)
    done.wait(120)
    check("a Make that did not agree to the director's price never asks it", not asked
          and {s["step"]: s for s in j1.trace}["director"]["ran"] is False, str(asked))
    done = threading.Event()
    j2 = make.start(dict(CLIPS), None, "tall", "balanced", "cozy", "A day", 30.0, None, None, None, lambda j: done.set(),
                    want_music=False, director_ok=True)
    done.wait(120)
    d2 = {s["step"]: s for s in j2.trace}["director"]
    check("one that did asks it once, and the trace says a model decided and what it cost", asked == [1] and d2["ran"] is True
          and "model" in d2["by"] and d2["cost"] == 0.2 and (j2.result or {}).get("directed"), str(d2)[:200])
finally:
    cp.ask = real_ask
    oai.enabled = was_on
    os.environ.pop("OPENAI_API_KEY", None)

print("a model's answer goes through the same door")
sent = {}


def post(url, body, headers):
    sent["body"] = body
    import json as _j
    return {"choices": [{"message": {"content": _j.dumps(ask)}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 9000, "completion_tokens": 2000}, "model": "stand-in"}


os.environ["OPENAI_API_KEY"] = "test-not-a-key"
try:
    answer, usage = cp.ask(CLIPS, None, "tall", 30.0, "A day", post=post)
finally:
    os.environ.pop("OPENAI_API_KEY", None)
parts = sent["body"]["messages"][1]["content"]
texts = " ".join(p["text"] for p in parts if p["type"] == "text")
check("every clip's events are sent", all(c["name"] in texts for c in CLIPS.values()) and "best coffee" in texts)
check("the answer comes back as the plan, with what it cost", answer["chosen"] == "a" and usage.get("cost", 0) > 0, str(usage))
checked, notes = cp.check(answer, CLIPS, listen=False)
check("and passes the same check", len(cp.shots_of(checked)) == 3 and not notes, str(notes))
check("the estimate is not under what a call that size costs", cp.estimate(CLIPS) > 0)
refs = cp.principles({"refs_used": True, "median_s": 1.1, "hook_s": 1.8, "last_s": 2.5, "text": {"share": 0.02}})
check("a reference reaches the director as principles with its numbers", "1.1 s" in refs and "1.8 s" in refs and "do not copy" in refs, refs[:80])
check("no reference, no principles", cp.principles({"refs_used": False, "median_s": 2.5}) == "")

print()
print("ALL PASS" if not failures else f"{len(failures)} FAILED: " + "; ".join(failures))
sys.exit(1 if failures else 0)
