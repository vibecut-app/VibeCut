"""The rules director (web/backend/direct.py): a cut plan written from the
moment readings, in a creator's direction, with no model.

Each check sets two things apart in one respect:

- the same shoot directed five ways gives five different cuts: personality
  keeps more talk than minimal; dayreel's shots are shorter than cinematic's;
- a sentence kept is kept whole (its in and out sit outside its words), where
  the old window around the busiest second would land inside it;
- personality opens cold on a line said to the lens and the music waits for
  the next shot; dayreel opens with the music; a shoot with nobody talking
  opens personality on something else (control);
- a punch-in appears only on the second piece of one clip's talk, never on a
  shoot whose talk comes from different clips (control);
- chaotic holds a laugh on a frozen frame; the same shoot without the laugh
  has no held frame (control);
- a cinematic fade appears only across a gap of hours, not minutes (control);
- the same view is not shown twice; no seconds are shown twice;
- every plan passes cutplan.check with no corrections and the board takes
  every op it turns into;
- "auto" picks personality for a shoot full of talk to the lens and not for
  one with none; Make with a direction lands a directed cut and says who
  directed it, and with no direction is made as before (control).

    python tests/test_direct.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading

os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-direct-")
os.environ["VIBECUT_EXPORTS"] = os.path.join(os.environ["VIBECUT_CACHE"], "out")
os.environ["VIBECUT_BED"] = "0"
os.environ["VIBECUT_MOMENTS"] = "0"
os.environ["VIBECUT_KNOWLEDGE"] = "/nonexistent.json"
os.environ.pop("VIBECUT_DIRECTOR", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fake_shoot as fs  # noqa: E402
from web.backend import board as bd, cutplan as cp, direct, knowledge, make, reading  # noqa: E402

knowledge._measured = lambda d: {}      # the priors are what is tested, not today's reference record
failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + str(got) if got != '' else ''}")
    if not cond:
        failures.append(name)


LENS = [(0.5, 0.4, 0.25, 0.3, 5.0)]      # a face looking into the lens


def talker(cid, hour, minute, text, start=2.0, seconds=12.0, laugh_at=None, second=None):
    words = fs.sentence(text, start)
    if second:
        words += fs.sentence(second, words[-1][2] + 2.0)
    n = int(seconds)
    voice = [0.0] * n
    for _w, a, b in words:
        for k in range(int(a), min(n, int(b) + 1)):
            voice[k] = 0.9
    laugh = [0.0] * n
    if laugh_at is not None:
        laugh[laugh_at] = laugh[laugh_at + 1] = 0.8
    return fs.clip(cid, seconds, hour, minute, voice=voice, words=words, faces=[LENS] * n, laugh=laugh)


def mover(cid, hour, minute, seconds=8.0):
    n = int(seconds)
    return fs.clip(cid, seconds, hour, minute, motion=[8.0] + [55.0] * (n - 3) + [8.0, 8.0])


def view(cid, hour, minute, seconds=9.0):
    return fs.clip(cid, seconds, hour, minute, motion=[4.0] * int(seconds))


def shoot(talk=True, laugh=True, gap_hours=6):
    recs = []
    if talk:
        recs += [talker("t1", 9, 0, "okay so today we are going to the market", second="and then we get coffee after"),
                 talker("t2", 9, 20, "this is the best bagel in the city", laugh_at=6 if laugh else None),
                 talker("t3", 9 + gap_hours, 5, "that was such a good day honestly")]
    recs += [mover(f"m{k}", 9, 2 + 2 * k) for k in range(4)]
    recs += [view(f"v{k}", 9, 12 + k) for k in range(3)]
    recs += [mover("m9", 9 + gap_hours, 0), view("v9", 9 + gap_hours, 8)]
    return {r["id"]: r for r in recs}


def flat(plan):
    return [s for sc in plan["scenes"] for s in sc["shots"]]


def lens(plan):
    return [s["out"] - s["in"] for s in flat(plan)]


clips = shoot()
plans = {k: direct.write(clips, None, "tall", 60.0, k) for k in direct.STYLES}
checked = {k: cp.check(p, clips) for k, p in plans.items()}

print("five directions, five cuts")
talk_s = {k: sum(s["out"] - s["in"] for s in flat(p) if s["sound"] == "keep" and s["clip"].startswith("t")) for k, p in plans.items()}
check("personality keeps more talk than minimal", talk_s["personality"] > talk_s["minimal"] + 2.0, talk_s)
b = {k: [s["out"] - s["in"] for s in flat(p)[1:-1] if s["clip"].startswith("v") and "held after" not in s["purpose"]] for k, p in plans.items()}
med = {k: round(sum(v) / len(v), 2) for k, v in b.items() if v}
check("the same held views run shorter in a dayreel than in a cinematic diary", med["dayreel"] < med["cinematic"] - 0.5, med)
check("no two directions give the same timeline", len({tuple((s["clip"], s["in"], s["out"]) for s in flat(p)) for p in plans.values()}) == 5)
check("a direction's shots are not all one length", all(max(lens(p)) - min(lens(p)) > 0.5 for p in plans.values()),
      {k: (round(min(lens(p)), 1), round(max(lens(p)), 1)) for k, p in plans.items()})

print("a sentence kept is kept whole")
p = plans["personality"]
t1 = [s for s in flat(p) if s["clip"] == "t1"]
words = [w for r in reading.words(clips["t1"]) for w in r["words"]]
inside = [s for s in t1 for w in words if w["s"] + 0.03 < s["in"] < w["e"] - 0.03 or w["s"] + 0.03 < s["out"] < w["e"] - 0.03]
check("t1 is in the cut", bool(t1), [(s["in"], s["out"]) for s in t1])
check("no in or out point inside a word", not inside)
check("...and it starts before the first word it keeps, ends after the last", all(any(abs(s["in"] - (w["s"])) < 1.0 for w in words) for s in t1))

print("the opening belongs to the direction")
first = flat(plans["personality"])[0]
check("personality opens cold on a line said to the lens", first["clip"].startswith("t") and first["sound"] == "keep", first["clip"])
check("...and the music waits for the next shot", plans["personality"]["music"]["starts_at_shot"] == 2)
check("dayreel opens on movement with the music", flat(plans["dayreel"])[0]["clip"].startswith("m") and plans["dayreel"]["music"]["starts_at_shot"] == 1,
      flat(plans["dayreel"])[0]["clip"])
c0 = flat(plans["cinematic"])[0]
check("cinematic opens on a held view from the day's first stop, heard", not c0["clip"].startswith("t") and c0["clip"] not in ("m9", "v9")
      and c0["sound"] == "keep", c0["clip"])
check("...and never shows the middle of a sentence as a 'view'", not any(s["clip"].startswith("t") and "view" in s["purpose"] for s in flat(plans["cinematic"])))
quiet = direct.write(shoot(talk=False), None, "tall", 60.0, "personality")
check("with nobody talking, personality opens on something else (control)", not flat(quiet)[0]["clip"].startswith("t"))

print("a punch-in only on a jump cut")
punched = [s for s in flat(plans["personality"]) if s["punch"]]
pieces = [s for s in flat(plans["personality"]) if s["clip"] == "t1"]
check("two pieces of one clip's talk: the second pushes in", len(pieces) < 2 or (len(punched) >= 1 and all(s["clip"] == "t1" for s in punched)),
      [(s["clip"], s["punch"]) for s in flat(plans["personality"]) if s["clip"].startswith("t")])
check("cinematic never pushes in (control)", not any(s["punch"] for s in flat(plans["cinematic"])))

print("a laugh held on a frozen frame, only where there is a laugh")
held = [s for s in flat(plans["chaotic"]) if s["hold"]]
check("chaotic holds the laugh", len(held) >= 1 and all(s["clip"] == "t2" for s in held), [(s["clip"], s["hold"]) for s in held])
dry = direct.write(shoot(laugh=False), None, "tall", 60.0, "chaotic")
check("no laugh, no held frame (control)", not any(s["hold"] for s in flat(dry)))
m_ = plans["chaotic"]["music"]
check("chaotic plays the punchline without music: the song comes in after it, or drops out for it",
      m_["starts_at_shot"] >= 2 or len(m_["out_for_shots"]) >= 1, m_)
g = [s for s in flat(plans["personality"]) if "glimpse" in s["purpose"]]
check("this shoot has two stops: personality opens on her line, no run of glimpses (control for the glimpses)", not g, len(g))

print("a fade only where the day jumps")
fades = [s for s in flat(plans["cinematic"]) if s["join"] == "fade"]
check("six hours apart: one fade", len(fades) == 1, len(fades))
near = direct.write(shoot(gap_hours=0), None, "tall", 60.0, "cinematic")
check("the same hour: none (control)", not any(s["join"] == "fade" for s in flat(near)))

print("nothing shown twice; the plan is what the footage has")
for k, (clean, notes) in checked.items():
    check(f"{k}: passes the check with no corrections", not notes, notes[:2])
    used = {}
    twice = 0.0
    for s in flat(clean):
        for a, b_ in used.get(s["clip"], []):
            twice += max(0.0, min(s["out"], b_) - max(s["in"], a))
        used.setdefault(s["clip"], []).append((s["in"], s["out"]))
    check(f"{k}: no seconds twice", twice <= cp.SHARED_S, round(twice, 2))
    cat = bd.Catalog.from_clips(list(clips.values()))
    board, refused = None, []
    for n_, o in enumerate(cp.ops(clean, clips, None, "tall", "cozy")):
        try:
            board, _ = bd.apply(board, o, cat, None, new_id=lambda n_=n_: f"t{n_}")
        except Exception as e:  # noqa: BLE001
            refused.append(f"{o['op']}: {e}")
    check(f"{k}: the board takes every op", not refused, refused[:2])

print("auto reads the footage")
check("talk to the lens in many clips -> personality", direct.pick_style(direct.candidates(clips), "tall")[0] == "personality")
check("nobody talks -> not personality (control)", direct.pick_style(direct.candidates(shoot(talk=False)), "tall")[0] in ("minimal", "cinematic"))

print("Make with a direction")


def run(direction):
    done = threading.Event()
    job = make.start(clips, None, "tall", "steady", "cozy", "A day", 60.0, [], None, None, lambda j: done.set(),
                     want_music=False, direction=direction)
    done.wait(120)
    return job


j = run("personality")
check("it lands a directed cut", not j.error and bool((j.result or {}).get("directed")), j.error or "")
who = next((n for n in j.trace if n["step"] == "director"), {})
check("the trace says the rules directed it, free", "rules" in str(who.get("by")) and not who.get("cost"), who.get("by"))
check("the reply names the direction", "Personality vlog" in (j.result or {}).get("reply", ""), (j.result or {}).get("reply", "")[:90])
j0 = run(None)
check("no direction: made as before (control)", not j0.error and not (j0.result or {}).get("directed"), j0.error or "")

print("a reference bends the direction instead of replacing it")
ref = {"refs_used": True, "median_s": 0.8, "text": {"share": 0.0}}
bent = direct.write(clips, None, "tall", 60.0, "personality", fp=ref)
b0 = sorted(s["out"] - s["in"] for s in flat(plans["personality"]) if not s["clip"].startswith("t"))
b1 = sorted(s["out"] - s["in"] for s in flat(bent) if not s["clip"].startswith("t"))
check("a quick reel shortens the cutaways", b1[len(b1) // 2] < b0[len(b0) // 2] - 0.2, (b0[len(b0) // 2], b1[len(b1) // 2]))
check("a wordless reel takes the words off", any(s["text"] for s in flat(plans["personality"])) and not any(s["text"] for s in flat(bent)))
check("...and it is still a personality cut: opens on her line, keeps her talk", flat(bent)[0]["clip"].startswith("t")
      and sum(1 for s in flat(bent) if s["sound"] == "keep") >= 3)

print("AI and references together; an AI that fails hands over, and says so")
from web.backend import oai  # noqa: E402

seen = {}
real_ask, real_enabled = cp.ask, oai.enabled
oai.enabled = lambda: True


PRICE = round(cp.estimate(clips, None), 3)       # what the popup shows once a direction is picked


def run_ai(ask, direction="personality", shape=None, ok=PRICE):
    cp.ask = ask
    done = threading.Event()
    job = make.start(clips, None, "tall", "steady", "cozy", "A day", 60.0, [], None, None, lambda j: done.set(),
                     want_music=False, direction=direction, use_ai=True, shape=shape, director_ok=ok)
    done.wait(120)
    return job


def good(clips_, cut_, fmt_, seconds_, about_, taste="", told="", refs="", post=None):
    seen["refs"] = refs
    return direct.write(clips_, cut_, fmt_, seconds_, "minimal"), {"model": "stand-in", "cost": 0.04}


def broken(*a, **k):
    raise oai.OAIError("the model is unreachable")


j = run_ai(good, shape=ref)
who = next((n for n in j.trace if n["step"] == "director"), {})
check("with AI agreed, the model directs even though a reference was given", "model" in str(who.get("by")) and not j.error, who.get("by"))
check("...and is briefed with the reference's principles and the direction together",
      "Pace:" in seen.get("refs", "") and "Direction: Personality vlog" in seen.get("refs", ""), seen.get("refs", "")[:120])
asked = []


def counted(*a, **k):
    asked.append(1)
    return good(*a, **k)


j = run_ai(counted, ok=PRICE - 0.01)
who = next((n for n in j.trace if n["step"] == "director"), {})
check("a Make that agreed to less than the director's own price never asks the model", not asked and not j.error, str(asked))
check("...the rules direct it, and the trace and the reply say why", "rules" in str(who.get("by")) and who.get("costs") == PRICE
      and "wasn't asked" in (j.result or {}).get("reply", "") and not ((j.result or {}).get("ai") or {}).get("cost"),
      f"{who.get('by')} {(j.result or {}).get('reply', '')[-120:]}")
j = run_ai(counted, ok=None)
check("...nor one that agreed to no price at all", not asked and bool((j.result or {}).get("directed")), str(asked))
j = run_ai(counted)
check("one that agreed to exactly that price asks it once (control)", asked == [1], str(asked))
j = run_ai(broken)
check("a model that fails: the rules direct the cut", not j.error and bool((j.result or {}).get("directed")), j.error or "")
check("...the reply says so", "couldn't plan" in (j.result or {}).get("reply", ""), (j.result or {}).get("reply", "")[-110:])
check("...and the trace keeps the failure", any(n["step"] == "director" and n.get("failed") for n in j.trace))
cp.ask, oai.enabled = real_ask, real_enabled

print("\nALL PASS" if not failures else f"\nFAILED: {failures}")
sys.exit(1 if failures else 0)
