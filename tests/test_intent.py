"""The storyboard's reasons change the video (web/backend/intent.py).

The same clips and the same plan, one intention different at a time: what
moves downstream must be what that intention is for, and with the intention
taken out the old behaviour must be back. Every field in intent.CONSUMERS has
such a pair here (the last check counts them), so a field nothing reads can't
be added quietly.

No network and no model: the planner's answer is written out below, songs are
made-up readings. What a real model writes in these fields is not tested.

    python tests/test_intent.py
"""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-intent-"))
os.environ.setdefault("VIBECUT_BED", "0")
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["VIBECUT_EDITOR_HEAR"] = "0"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

from cutgrammar import music as mu  # noqa: E402
from test_editorial import rec, shoot  # noqa: E402
from web.backend import board as bd, brief, cutplan, editorial as ed, intent, make, overlays as ov, projects, quick, restyle, selfcheck, smooth, timeline  # noqa: E402,E501
from web.backend import storyboard as sb  # noqa: E402

failures: list[str] = []
tried: set[str] = set()


def check(name: str, cond: bool, got: str = "", field: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + str(got)[:300] if got and not cond else ''}")
    if field:
        tried.add(field)
    if not cond:
        failures.append(name)


CLIPS = shoot()
ITEMS, _ = ed.offered(CLIPS, None)
CAT = bd.Catalog.from_clips(list(CLIPS.values()))
TRACK = type("T", (), {"id": "trk", "title": "Song", "path": "x", "meta": {}})()
MX = {"track": TRACK, "drop": 4.0, "period": 0.5, "bpm": 120.0, "in": 0.0}


def shot(clip: int, a: float, b: float, **kw) -> dict:
    return {"clip": clip, "in": a, "out": b, "why": "", "purpose": "step", "moments": [], "shortest": 0, "longest": 0,
            "sound": "under", "join": "auto", "bare": False, "caption": "", "said": False, **kw}


def seq(name: str, *shots: dict, **kw) -> dict:
    return {"name": name, "idea": "", "link": "follows", "feeling": "", "pace": "steady", "heard": "mix", "title": "", "subtitle": "",
            "clock": False, "shots": list(shots), **kw}


SONG = {"feel": "steady", "like": "", "enters": 1, "out": [], "leaves": 0, "level": "normal"}


def plain() -> dict:
    """The plan every pair below starts from: seven shots, four scenes, 21 s, no reason given for anything."""
    return {"video_title": "", "premise": "", "manner": "story", "opening": "", "ending": "", "progression": "steady", "mood": "as_filmed",
            "cuts": "auto", "words": "some", "music": dict(SONG), "removed": "", "sequences": [
                seq("Coffee", shot(1, 3.0, 7.0), shot(2, 1.0, 4.0)),
                seq("Walk", shot(3, 2.0, 5.0), shot(3, 12.0, 14.0)),
                seq("Lunch", shot(4, 1.0, 4.0)),
                seq("Home", shot(5, 2.0, 5.0), shot(6, 1.0, 4.0))]}


def but(change) -> dict:
    a = plain()
    change(a, a["sequences"])
    return a


def made(answer: dict, mx: dict | None = MX) -> tuple[bd.Session, object]:
    """The plan through the same checks and the same Make turn the app uses."""
    plan, chapters, _, _ = ed.plan_from(answer, ITEMS, "wide", 21.0)
    fp = make.fingerprint("wide", "balanced", 21.0, None, None)
    ops = make.ops(plan, fp, mx, "wide", "cozy", "", set(), chapters=chapters, clips=CLIPS)
    s = bd.Session()
    s.add({"kind": "direct", "text": "Made your video", "ops": ops, "by": "make"}, CAT, None)
    return s, plan


def step(s: bd.Session, by: str, *ops: dict) -> bd.Turn:
    return s.add({"kind": "direct", "text": by, "ops": [real(s, o) for o in ops], "by": by}, CAT, None)


def keys(s: bd.Session) -> list[str]:
    return [bd.key(e) for b in s.board["beats"] for e in b["shots"]]


def span(s: bd.Session, k: str) -> tuple[float, float]:
    e = next(e for b in s.board["beats"] for e in b["shots"] if bd.key(e) == k)
    return round(e["start"], 2), round(e["end"], 2)


def trim(k: str, edge: str, d: float) -> dict:
    """One end of a shot moved by `d` seconds from wherever it is (real() says which second that is)."""
    return {"op": "trim", "shot": k, "edge": {"start": "in", "end": "out"}[edge], "by": d}


def real(s: bd.Session, op: dict) -> dict:
    if op["op"] != "trim":
        return copy.deepcopy(op)
    a, b = span(s, op["shot"])
    return {"op": "trim", "shot": op["shot"], "edge": op["edge"], "to": (a if op["edge"] == "in" else b) + op["by"]}


C1, C2, C3, C3B, C4, C5, C6 = "c1:0", "c2:0", "c3:0", "c3:0~e1", "c4:0", "c5:0", "c6:0"


def moments() -> None:
    print("a protected reaction")
    laugh = {"from": 5.5, "to": 6.9, "what": "she laughs"}
    a, _ = made(plain())
    b, _ = made(but(lambda p, q: q[0]["shots"][0].update(moments=[laugh])))
    for s in (a, b):
        step(s, "machine:agent", trim(C1, "end", -1.0))
    check("with nothing said, an automatic step trims the end off the shot", span(a, C1) == (3.0, 6.0), span(a, C1))
    check("with the laugh named at 5.5-6.9 s, the same trim is refused and the laugh plays whole", span(b, C1) == (3.0, 7.0), span(b, C1), "shot.moments")
    check("and the turn says what it wasn't allowed to do, and why", "she laughs" in " ".join(b.turns[-1].refused), b.turns[-1].refused)
    step(b, "machine:agent", trim(C1, "start", 1.0))
    check("seconds of the same shot outside the moment can still be trimmed", span(b, C1) == (4.0, 7.0), span(b, C1))
    c, _ = made(but(lambda p, q: q[0]["shots"][0].update(moments=[laugh])))
    step(c, "tool:quick", trim(C1, "end", -1.0))
    check("a tool she pressed works around the moment too", span(c, C1) == (3.0, 7.0), span(c, C1))
    step(c, "hand", trim(C1, "end", -1.0))
    check("her own hand cuts it", span(c, C1) == (3.0, 6.0), span(c, C1))
    d, _ = made(but(lambda p, q: q[0]["shots"][0].update(purpose="reaction", why="she laughs")))
    step(d, "machine:agent", {"op": "drop_shot", "shot": C1})
    step(a, "machine:agent", {"op": "drop_shot", "shot": C1})
    check("a shot called a reaction isn't taken out by an automatic step; the same shot called nothing is", C1 in keys(d) and C1 not in keys(a), "", "shot.purpose")
    free, kept = quick._entries(made(plain())[0].board), quick._entries(c.board)
    check("Too slow leaves the shot she cut by hand alone", C1 in {bd.key(e) for e in _flat(free)} and C1 not in {bd.key(e) for e in _flat(kept)})


def _flat(x) -> list[dict]:
    return [e for _, e in x]


def lengths() -> None:
    print("an intentional pause")
    a, pa = made(plain())
    b, pb = made(but(lambda p, q: q[1]["shots"][0].update(shortest=3.0, longest=3.0)))
    for s in (a, b):
        step(s, "machine:smooth", trim(C3, "end", -1.0))
    check("a shot that may not get shorter keeps its length against an automatic step", span(a, C3) == (2.0, 4.0) and span(b, C3) == (2.0, 5.0),
          f"{span(a, C3)} {span(b, C3)}", "shot.flex")
    step(b, "tool:length", trim(C3, "end", -1.0))
    check("when she asks for a shorter video it may", span(b, C3) == (2.0, 4.0), span(b, C3))
    # the beat: 0.55 s beats would pull a 3.0 s shot to 3.025 or 2.75
    grid = {"bpm": 60 / 0.55, "phase": 0.0}
    ra, _, _ = _retimed(made(plain())[0].board, grid)
    rb, _, _ = _retimed(made(but(lambda p, q: q[1]["shots"][0].update(shortest=3.0, longest=3.0)))[0].board, grid)
    check("the beat of a new song moves the free shot and not the held one", abs(ra[C3] - 3.0) > 0.01 and abs(rb[C3] - 3.0) < 1e-6, f"{ra[C3]} {rb[C3]}")
    p1 = ed.plan_from(plain(), ITEMS, "wide", 21.0)[0].picks[2]
    p2 = ed.plan_from(but(lambda p, q: q[1]["shots"][0].update(moments=[{"from": 4.0, "to": 5.0, "what": "the turn"}])), ITEMS, "wide", 21.0)[0].picks[2]
    for p in (p1, p2):
        ed.nudge(p, 0.58)           # 5 x 0.58 = 2.9 s: within reach of a 3.0 s shot
    check("the beat fit at Make cuts no frames off a moment", p1.end < 5.0 and p2.end == 5.0, f"{p1.end} {p2.end}")
    for pace, d, name in (("linger", -1.0, "shortened"), ("quick", 1.0, "lengthened")):
        a, _ = made(plain())
        b, _ = made(but(lambda p, q: q[1].update(pace=pace)))
        for s in (a, b):
            step(s, "machine:smooth", trim(C3, "end", d))
        check(f"a scene meant to be '{pace}' isn't {name} by an automatic step", span(a, C3)[1] == 5.0 + d and span(b, C3)[1] == 5.0,
              f"{span(a, C3)} {span(b, C3)}", "scene.pace")
    cover = made(but(lambda p, q: q[3]["shots"][0].update(purpose="cover")))[0]
    other = made(but(lambda p, q: q[0]["shots"][1].update(purpose="cover")))[0]
    got = []
    for s in (cover, other):
        ops = brief.length_ops(s.board, CAT, list(CAT.shots.values()), 17.5, False)[0]
        step(s, "tool:length", *ops)
        got.append([k for k in (C1, C2, C3, C3B, C4, C5, C6) if k not in keys(s)])
    check("asked for a shorter video, the shot that is only cover goes first, whichever it is", got[0][:1] == [C5] and got[1][:1] == [C2], str(got))


def _retimed(board: dict, grid) -> tuple[dict, object, object]:
    b = copy.deepcopy(board)
    restyle.retime(b, CAT, None, grid)
    return {bd.key(e): e["end"] - e["start"] for bt in b["beats"] for e in bt["shots"]}, None, None


def ends() -> None:
    print("the opening and the ending")
    for f, k in (("opening", C1), ("ending", C6)):
        a, _ = made(plain())
        b, _ = made(but(lambda p, q: p.update({f: "the cup, before we know whose it is"})))
        for s in (a, b):
            step(s, "machine:agent", {"op": "drop_shot", "shot": k})
        check(f"an {f} with a reason stays; without one an automatic step may change it", k not in keys(a) and k in keys(b), "", f"video.{f}")
        step(b, "hand", {"op": "drop_shot", "shot": k})
        check(f"she may take the {f} out herself", k not in keys(b))
        check("and then no automatic step brings it back", _brings_back(b, k))


def _brings_back(s: bd.Session, k: str) -> bool:
    step(s, "machine:agent", {"op": "add_shot", "shot": k, "beat": s.board["beats"][0]["id"], "after": None})
    return k not in keys(s)


def sound() -> None:
    print("natural sound and silence")
    def level(s: bd.Session, t: float) -> float:
        g = 1.0
        for a, b, x in intent.mix(s.board)["duck"]:
            if a - 1e-6 <= t < b - 1e-6:
                g = min(g, x)
        return g
    a, _ = made(plain())
    t = {it["key"]: (it["seq_start"], it["seq_end"]) for it in timeline.layout(a.board) if it["kind"] == "shot"}
    mid = lambda k: sum(t[k]) / 2  # noqa: E731
    b, _ = made(but(lambda p, q: p["music"].update(enters=3)))
    check("the song comes in on the third shot: silence over the first two", level(a, mid(C2)) > 0 and level(b, mid(C2)) == 0 and level(b, mid(C3)) > 0,
          intent.mix(b.board)["duck"], "video.music.enters")
    c, _ = made(but(lambda p, q: p["music"].update(out=[5])))
    check("a shot that plays with no music", level(a, mid(C4)) > 0 and level(c, mid(C4)) == 0 and level(c, mid(C5)) > 0, "", "video.music.out")
    step(c, "hand", trim(C1, "end", -2.0))
    check("the silence stays on its shot when an earlier one gets shorter", level(c, mid(C4) - 2.0) == 0 and level(c, mid(C5) - 2.0) > 0)
    d, _ = made(but(lambda p, q: p["music"].update(leaves=5)))
    check("the song has gone by the shot it leaves on, and the rest is the day's own sound", level(a, mid(C6)) > 0 and level(d, mid(C6)) == 0 and level(d, mid(C3)) > 0,
          "", "video.music.leaves")
    lo, hi = made(but(lambda p, q: p["music"].update(level="low")))[0], made(but(lambda p, q: p["music"].update(level="high")))[0]
    g = [s.board["music"]["gain"] for s in (lo, a, hi)]
    check("low, normal and high are three levels", g[0] < g[1] < g[2], g, "video.music.level")
    for heard, want in (("quiet", lambda x, y: y == 0), ("place", lambda x, y: 0 < y < x), ("voice", lambda x, y: 0 < y < x)):
        e, _ = made(but(lambda p, q: q[1].update(heard=heard)))
        check(f"a scene heard as '{heard}' changes the song's level over it and nowhere else",
              want(level(a, mid(C3)), level(e, mid(C3))) and level(e, mid(C4)) == level(a, mid(C4)), f"{level(a, mid(C3))} {level(e, mid(C3))}", "scene.sound")
    e, _ = made(but(lambda p, q: q[1].update(heard="music")))
    gain = lambda s, k: next(x for bt in s.board["beats"] for x in bt["shots"] if bd.key(x) == k).get("gain", 1.0)  # noqa: E731
    check("a scene that is the song's puts the place's own sound low", gain(e, C3) < gain(a, C3) and gain(e, C4) == gain(a, C4))
    k1, _ = made(but(lambda p, q: q[1]["shots"][0].update(sound="up")))
    for s in (a, k1):
        step(s, "machine:check", {"op": "set_shot", "shot": C3, "mute": True})
    m = lambda s: next(x for bt in s.board["beats"] for x in bt["shots"] if bd.key(x) == C3).get("mute")  # noqa: E731
    check("no automatic step mutes a shot that is there for its sound", m(a) is True and not m(k1), "", "shot.sound")


def songs() -> None:
    print("the song")
    def track(name: str, bpm: float, energy, tags: list[str]) -> mu.Track:
        t = mu.Track(f"/x/{name}.mp3", 120.0, bpm, np.asarray(energy, float), name,
                     {"tags": tags, "title": name, "tempo": {"phase": 0.0}})
        return t
    n = int(120 * mu.ENERGY_HZ)
    flat, up, down = np.full(n, 0.5), np.linspace(0.1, 1.0, n), np.linspace(1.0, 0.1, n)
    from web.backend import remix

    def best(answer: dict, pool: list) -> str:
        plan = ed.plan_from(answer, ITEMS, "wide", 21.0)[0]
        fp = make.fingerprint("wide", "balanced", 21.0, None, None)
        mx, _src = make.music(CLIPS, plan, fp, "balanced", None, pool=pool, fmt="wide", talking=set())
        return mx["track"].title if mx else "none"
    real = remix.continuity, remix.find_drop
    remix.continuity = lambda _p: 1.0            # both songs play on equally well: there is no file to read it from
    remix.find_drop = lambda *_a, **_k: 8.0
    pool = [track("Still Water", 76.0, flat, ["ambient", "piano", "calm"]), track("Sunny Feet", 124.0, flat, ["funk", "upbeat", "happy"])]
    got = [best(but(lambda p, q: p["music"].update(feel=f)), pool) for f in ("calm", "quick")]
    check("calm and quick choose different songs from the same two", got == ["Still Water", "Sunny Feet"], got, "video.music.feel")
    pool = [track("One", 96.0, flat, ["folk", "guitar"]), track("Two", 96.0, flat, ["jazz", "brushes"])]
    got = [best(but(lambda p, q: p["music"].update(like=x)), pool) for x in ("warm folk guitar", "small jazz brushes")]
    check("the words it used for the song choose between two alike", got == ["One", "Two"], got, "video.music.like")
    fp = {"bpm": 96.0}
    e = [intent.song(fp, {"progression": p})["energy"] for p in ("builds", "settles", "rises_and_falls")]
    check("a video that builds asks for a song that builds, one that settles for the other", e[0][0] < e[0][-1] and e[1][0] > e[1][-1]
          and e[2][len(e[2]) // 2] > max(e[2][0], e[2][-1]) and "energy" not in intent.song(fp, {}))
    short = [mu.Track(f"/x/{nm}.mp3", 31.0, 96.0, np.linspace(x, y, int(31 * mu.ENERGY_HZ)), nm,
                      {"tags": ["folk"], "tempo": {"phase": 0.0}})
             for nm, x, y in (("Up", 0.1, 1.0), ("Down", 1.0, 0.1))]
    got = [best(but(lambda p, q: p.update(progression=x)), short) for x in ("builds", "settles")]
    check("...and gets it", got == ["Up", "Down"], got, "video.progression")
    remix.continuity, remix.find_drop = real


def joins() -> None:
    print("how scenes meet, and the look")
    fade = {"op": "set_transition", "shot": C3B, "kind": "dissolve"}
    a, _ = made(plain())
    b, _ = made(but(lambda p, q: q[2].update(link="contrast")))
    c, _ = made(but(lambda p, q: q[2].update(link="continues")))
    d, _ = made(but(lambda p, q: p.update(cuts="plain")))
    j = [(s.board.get("joins") or {}).get(C3B) for s in (b, c)]
    for s in (a, b, c, d):
        step(s, "machine:agent", fade)
    on = [((s.board.get("picture_joins") or {}).get(C3B) or {}).get("kind") == "dissolve" for s in (a, b, c, d)]
    check("an automatic fade lands between two ordinary scenes, not where they contrast or run on", on[:3] == [True, False, False], on, "scene.link")
    check("sound cuts hard into a contrast and runs on into a continuation", [(x or {}).get("sound", x) for x in j] == ["cut", "carry_out"], str(j))
    check("'plain' cuts keep every automatic fade off", on[3] is False, "", "video.visual.cuts")
    e, _ = made(but(lambda p, q: p.update(mood="golden")))
    check("a mood leans the picture, and as filmed doesn't", bool(e.board.get("mood")) and not a.board.get("mood"), str(e.board.get("mood")), "video.visual.mood")


def words() -> None:
    print("fewer words")
    def lines(p, q):
        q[0].update(title="Third Ave", subtitle="", clock=False)
        q[0]["shots"][1]["caption"] = "coffee with ana"
        q[1]["shots"][0]["caption"] = "slow mornings"
        q[2]["shots"][0]["caption"] = "noodles again"
        q[3]["shots"][0]["caption"] = "keys, bag, shoes"
    def texts(level: str, more=lambda p, q: None) -> list[str]:
        s, _ = made(but(lambda p, q: (lines(p, q), p.update(words=level), more(p, q))))
        return [o["text"] for o in ov.resolve(s.board)]
    none, few, some = texts("none"), texts("few"), texts("some")
    check("none, few and some are none, fewer and more", len(none) == 0 and 0 < len(few) < len(some), f"{none} {few} {some}", "video.words")
    check("few keeps the line that names a place", "Third Ave" in few, few)
    check("a line any video could have goes on at no level", "slow mornings" not in some, some)
    bare = texts("some", lambda p, q: q[2]["shots"][0].update(bare=True))
    check("a shot meant to play without words has none", "noodles again" in some and "noodles again" not in bare, bare, "shot.words")
    s, _ = made(but(lambda p, q: (lines(p, q), p.update(words="some"))))
    oid = next(o["id"] for o in s.board["overlays"] if o["text"] == "noodles again")
    step(s, "hand", {"op": "edit_overlay", "overlay": oid, "text": "noodles, again!!"})
    step(s, "pref:profile", {"op": "drop_overlay", "overlay": oid})
    check("a line she wrote isn't taken off by a later step", any(o["text"] == "noodles, again!!" for o in s.board["overlays"]))
    v = {"op": "add_overlay", "kind": "caption", "text": "hello", "shot": C4, "at": 0.2, "dur": 1.5}
    n1, n2 = made(but(lambda p, q: p.update(words="none")))[0], made(plain())[0]
    for x in (n1, n2):
        step(x, "machine:agent", v)
    check("an automatic step adds no words to a video meant to have none", not n1.board.get("overlays") and len(n2.board.get("overlays") or []) == 1)


def told() -> None:
    print("the self-check is told")
    def text(answer: dict) -> str:
        return intent.brief(made(answer)[0].board)
    base = text(plain())
    for field, change, want in (
            ("video.premise", lambda p, q: p.update(premise="a day that goes nowhere"), "a day that goes nowhere"),
            ("scene.purpose", lambda p, q: q[2].update(idea="eating alone, unbothered"), "eating alone, unbothered"),
            ("scene.feeling", lambda p, q: q[2].update(feeling="half asleep"), "half asleep"),
            ("shot.why", lambda p, q: q[2]["shots"][0].update(why="the steam at 2 s"), "the steam at 2 s")):
        check(f"{field} reaches it in the plan's words, and isn't there when nobody said it", want in text(but(change)) and want not in base, text(but(change))[:200], field)
    drag = {"summary": "", "issues": [], "fixes": [{"do": "drop", "shot": 3, "because": "drags"}, {"do": "drop", "shot": 4, "because": "repeat"}]}
    a, b = (selfcheck.quiet(drag, made(but(lambda p, q: p.update(manner=m)))[0].board)["fixes"] for m in ("story", "uneventful"))
    check("'this drags' is a fault in a story and not in a video meant to be uneventful", len(a) == 2 and [f["because"] for f in b] == ["repeat"], "", "video.manner")
    s, _ = made(but(lambda p, q: q[1]["shots"][0].update(purpose="breath", why="nobody says anything")))
    ops, left = selfcheck.as_meant(s.board, [real(s, trim(C3, "end", -1.0)), real(s, trim(C4, "end", -1.0))], [], CAT,
                                   [{"key": k, "n": i} for i, k in enumerate(keys(s), 1)])
    check("its fix to a deliberate pause is left out and said; its fix to another shot lands", [o["shot"] for o in ops] == [C4] and "shot 3" in " ".join(left), str(left))


def callback() -> None:
    print("a view shown again on purpose")
    clips = {**CLIPS, "c7": rec(7, 8.0, 5, hist_at=9)}
    from web.backend import select as sel
    real = sel.same_view
    sel.same_view = lambda a, b: {a.clip_id, b.clip_id} == {"c2", "c7"}
    try:
        items, _ = ed.offered(clips, None)
        n = next(o.n for o in items if o.rec["id"] == "c7")
        two = next(o.n for o in items if o.rec["id"] == "c2")
        got = []
        for purpose in ("step", "callback"):
            p = {**plain(), "sequences": [seq("A", shot(two, 1, 4)), seq("B", shot(n, 1, 4, purpose=purpose))]}
            got.append(len(ed.plan_from(p, items, "wide", 21.0)[0].picks))
        check("the same view twice is taken out, unless the plan returns to it on purpose", got == [1, 2], got)
    finally:
        sel.same_view = real


def hand() -> None:
    print("her hand comes first")
    s, _ = made(plain())
    step(s, "hand", trim(C4, "end", -0.5))
    for by in ("machine:smooth", "pref:profile", "tool:quick"):
        step(s, by, trim(C4, "end", -0.5))
    check("a shot she cut keeps her length against every automatic step, her profile and the one-tap tools", span(s, C4) == (1.0, 3.5), span(s, C4))
    check("each refusal is on record", all("by hand" in " ".join(t.refused) for t in s.turns[-3:]))
    step(s, "asked", trim(C4, "end", -0.5))
    check("what she asks for in words lands", span(s, C4) == (1.0, 3.0), span(s, C4))
    step(s, "hand", {"op": "set_shot", "shot": C2, "gain": 0.4})
    step(s, "machine:agent", {"op": "set_shot", "shot": C2, "gain": 1.0})
    check("so does a level she set", next(e for b in s.board["beats"] for e in b["shots"] if bd.key(e) == C2)["gain"] == 0.4)
    log = intent.ledger(s)
    row = next(r for r in log if r["changes"] and r["by"] == "hand")
    check("the record says who changed which shot from what to what", row["changes"][0]["was"] == [1.0, 4.0] and row["changes"][0]["now"] == [1.0, 3.5], row)
    undone = s.turns[1].id
    s.toggle(undone, CAT, None)
    check("undoing her cut lets go of it: the automatic step lands again", any(not t.refused for t in s.turns[2:4]))


def old() -> None:
    print("videos from before")
    s, _ = made(but(lambda p, q: q[0]["shots"][0].update(purpose="reaction")))
    bare = copy.deepcopy(s.board)
    bare.pop("intent", None)
    for b in bare["beats"]:
        b.pop("intent", None)
        for e in b["shots"]:
            e.pop("intent", None)
    o = bd.Session()
    first = copy.deepcopy(s.turns[0].ops)
    for x in first:
        if x.get("op") == "choose_option":
            x["snapshot"] = {k: v for k, v in bare.items() if k in ("option", "name", "structure", "beats")}
            x.pop("changes", None)
    o.add({"kind": "direct", "text": "Made your video", "ops": first}, CAT, None)
    for op in (trim(C1, "end", -1.0), {"op": "drop_shot", "shot": C6}, {"op": "set_shot", "shot": C3, "mute": True}):
        o.add({"kind": "direct", "text": "x", "ops": [real(o, op)]}, CAT, None)
    txt = json.dumps(o.board)
    check("a log without any of this replays with nothing held and nothing marked", span(o, C1) == (3.0, 6.0) and C6 not in keys(o)
          and '"hand"' not in txt and '"intent"' not in txt and not any(t.refused for t in o.turns))
    check("its music plays as it did", intent.mix(o.board) == o.board.get("music"))
    row = json.loads(json.dumps([{"kind": "direct", "text": "x", "ops": []}]))
    check("a saved turn with no author loads as one", bd.Turn(id=1, **row[0]).by == "")
    again = json.loads(json.dumps(s.board))
    check("the reasons survive being saved", again["intent"] == s.board["intent"] and again["beats"][0]["shots"][0]["intent"] == s.board["beats"][0]["shots"][0]["intent"])
    was = json.loads(json.dumps(s.board))
    s.replay(CAT, None)
    check("and a replay", json.loads(json.dumps(s.board)) == was)
    older = plain()
    for k in ("premise", "manner", "progression", "mood", "cuts", "words"):
        older.pop(k)
    older["music"] = "calm"
    for q in older["sequences"]:
        for k in ("link", "feeling", "pace", "heard"):
            q.pop(k)
        q["shots"] = [{k: v for k, v in sh.items() if k in ("clip", "in", "out", "why", "sound", "join", "caption", "said")} for sh in q["shots"]]
    o2, _ = made(older)
    check("an answer in the older form still makes the same cut", keys(o2) == keys(made(plain())[0]) and [span(o2, k) for k in keys(o2)] == [span(s, k) for k in keys(s)])


def one_vocabulary() -> None:
    print("the other planners say it in the same words")
    cp, _ = cutplan.check({
        "premise": "", "concepts": [{"name": "a", "idea": "a day that goes nowhere", "opening": "the cup", "ending": "the door"}], "chosen": "a",
        "manner": "uneventful", "progression": "settles", "words": "none",
        "music": {"feel": "calm", "starts_at_shot": 2, "out_for_shots": [3], "drop_at_shot": 0, "level": "under"},
        "scenes": [{"purpose": "coffee", "pace": "linger", "heard": "place", "shots": [
            {"clip": "IMG_1.mov", "in": 3.0, "out": 7.0, "purpose": "she laughs", "sound": "keep"},
            {"clip": "IMG_2.mov", "in": 1.0, "out": 4.0, "purpose": "the cup", "sound": "under"}]},
            {"purpose": "home", "shots": [{"clip": "IMG_5.mov", "in": 2.0, "out": 5.0, "purpose": "the door", "sound": "under"}]}]}, CLIPS, listen=False)
    ops = cutplan.ops(cp, CLIPS, MX, "wide", "cozy")
    s = bd.Session()
    s.add({"kind": "direct", "text": "Made your video", "ops": ops, "by": "make"}, CAT, None)
    v = s.board.get("intent") or {}
    check("a cut plan's idea, ending, manner and music land in the storyboard's own fields", v.get("premise") == "a day that goes nowhere"
          and v.get("ending") == "the door" and v.get("manner") == "uneventful" and v["music"].get("enters") and v["music"].get("out"), str(v))
    sc = s.board["beats"][0]["intent"]
    check("and its scene and shots", sc.get("pace") == "linger" and s.board["beats"][0]["shots"][0]["intent"].get("moments"), str(s.board["beats"][0])[:400])
    a = keys(s)[0]
    step(s, "machine:agent", trim(a, "end", -1.0))
    check("so the same protection holds: the laugh it keeps isn't trimmed", span(s, a) == (3.0, 7.0), span(s, a))
    from web.backend import select as sel
    got = {}
    for name, t in (("plain", {}), ("told", {"boost": {C1: 0.3}, "quiet_end": True})):
        plan = sel.Plan(hook=[], sessions=[[sel.Pick(CAT.get(k), "filler", x, y, 0.5, "the most movement", 0) for k, x, y in
                                            ((C1, 3.0, 6.0), (C2, 1.0, 4.0), (C4, 1.0, 4.0))]], titles=["A"])
        plan.intent = {"told": t} if t else {}
        s = bd.Session()
        s.add({"kind": "direct", "text": "m", "ops": make.ops(plan, make.fingerprint("wide", "balanced", 9.0, None, None), None, "wide", "cozy", "", set()),
               "by": "make"}, CAT, None)
        step(s, "machine:agent", trim(C1, "end", -1.0))
        got[name] = (span(s, C1), next(e for b in s.board["beats"] for e in b["shots"] if bd.key(e) == C1).get("intent"))
    check("the free rules write their reasons but hold nothing by them: they measured, nobody meant it",
          got["plain"][0] == (3.0, 5.0) and got["plain"][1]["why"] == "the most movement", str(got["plain"]))
    check("...except what she told the Director: her highlight is held", got["told"][0] == (3.0, 6.0), str(got["told"]))


def strict(node, path="") -> list[str]:
    """Where OpenAI's strict mode would refuse the schema."""
    bad = []
    if isinstance(node, dict):
        if node.get("type") == "object" and (set(node["required"]) != set(node["properties"]) or node.get("additionalProperties") is not False):
            bad.append(path)
        for k, v in node.items():
            bad += strict(v, f"{path}/{k}")
    return bad


def main() -> int:
    for f in (moments, lengths, ends, sound, songs, joins, words, told, callback, hand, one_vocabulary, old):
        f()
    print("the schema")
    check("the answer's schema is one a strict reply can be held to", not strict(ed.SCHEMA) and not strict(cutplan.SCHEMA), str(strict(ed.SCHEMA)))
    missing = set(intent.CONSUMERS) - tried
    check("every field in the storyboard's vocabulary has a pair above", not missing, str(sorted(missing)))
    print(f"\n{len(failures)} failed" if failures else "\nall passed")
    for f in failures:
        print("  -", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
