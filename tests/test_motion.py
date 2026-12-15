"""Motion designs: editorial graphics over her own frames, as edits like any other.

- Every design builds a composition from its parameters, and only clean
  parameters reach it: a colour, a choice, words cut to length, a point on
  the picture, her own clips' frames. A composition is data (no code).
- On the board a design is a graphic: added, changed by its parameters or
  swapped for another design (her words kept), switched off and back on,
  removed, undone -- the other graphics untouched, the turn saying what
  changed.
- The director chooses few moments, and each choice moves when its reason
  does: a caption over the opening pushes the intro off it; a part filmed
  hours later gets a chapter mark, the same part filmed straight after
  doesn't; a quiet ending gets no sign-off; a short video gets nothing; a
  part with more clips than the cut kept gets a scrapbook page of them.
- Her saved intro comes back on another video with her words and that
  video's date; saved again under its name it's a new version, and an old
  version can come back.
- Plain words become the same ops as a click; what the rules can't read is
  None (and, with AI agreed, a stand-in model's patch is checked value by
  value); the AI director may only keep moments it was given and words it
  was given.
- HyperFrames: the page compiled for it loads nothing from the network and
  runs no script; with a stand-in binary, a render's frames are cached; with
  none, it says it isn't installed.
- Through the API: a design at the playhead, the director's turn, a
  sentence, all undoable.

    python tests/test_motion.py
"""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
import stat
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":
    os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-motion-")
os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-motion-"))
os.environ["VIBECUT_EXPORTS"] = os.path.join(os.environ["VIBECUT_CACHE"], "out")
os.environ.setdefault("VIBECUT_BED", "0")
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ["SUPABASE_URL"] = ""
os.environ.pop("VIBECUT_PUBLIC", None)
os.environ.pop("VIBECUT_HYPERFRAMES", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_board import _clip  # noqa: E402
from web.backend import board as bd  # noqa: E402
from web.backend import graphics as gx  # noqa: E402
from web.backend import hyperframes as hf  # noqa: E402
from web.backend import motion  # noqa: E402
from web.backend import overlays as ov  # noqa: E402

failures: list[str] = []
SAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "web", "frontend", "src", "motionSamples.test-data.json")


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def raises(f) -> bool:
    try:
        f()
    except (motion.MotionError, gx.GraphicError, bd.OpError):
        return True
    return False


# A day: Morning (four clips at 8, 10 s each), Market (two clips, at `market_h`),
# Temple (one clip at 13, 20 s), Dinner (one clip at 19, 20 s): 100 s.
def day(market_h: int = 8, temple_h: int = 13, dinner_h: int = 19, temple_title: str = "Temple"):
    clips = [_clip(f"morn{i}0000001", 8, ["coffee", "street"], 1, 10.0, q=0.5 + i / 10) for i in range(4)]
    clips += [_clip(f"mark{i}0000001", market_h, ["food", "market"], 1, 10.0) for i in range(2)]
    clips += [_clip("temp00000001", temple_h, ["temple"], 1, 20.0), _clip("dinn00000001", dinner_h, ["food"], 1, 20.0)]
    option = {"key": "time", "name": "As it happened", "summary": "", "beats": [
        {"title": "Morning", "detail": "", "shots": [{"id": f"morn{i}0000001:0", "start": 0.0, "end": 10.0} for i in range(4)]},
        {"title": "Market", "detail": "", "shots": [{"id": f"mark{i}0000001:0", "start": 0.0, "end": 10.0} for i in range(2)]},
        {"title": temple_title, "detail": "", "shots": [{"id": "temp00000001:0", "start": 0.0, "end": 20.0}]},
        {"title": "Dinner", "detail": "", "shots": [{"id": "dinn00000001:0", "start": 0.0, "end": 20.0}]},
    ]}
    props = {"options": [option]}
    s = bd.Session()
    cat = bd.Catalog.from_clips(clips)
    s.add({"kind": "chat", "text": "a day", "ops": [], "direction": {"text": "a day"}}, cat, lambda d: props)
    s.add({"kind": "direct", "text": "apply", "ops": [{"op": "choose_option", "option": "time"}]}, cat, lambda d: props)
    return s, cat, props


def apply(b: dict, cat, props, ops: list[dict]) -> dict:
    n = iter(range(1, 1000))
    for op in ops:
        b, _ = bd.apply(b, copy.deepcopy(op), cat, props, lambda: f"o{next(n)}")
    return b


def main() -> int:
    if "--write" in sys.argv:
        with open(SAMPLES, "w") as f:
            json.dump(motion.catalogue(), f, indent=1)
        print(f"wrote {SAMPLES}")
    designs_and_params()
    on_the_board()
    the_director()
    a_quick_cut()
    saved_designs()
    plain_words()
    with_ai()
    hyperframes()
    through_api()
    print(f"\n{'all passed' if not failures else f'{len(failures)} failed: ' + ', '.join(failures)}")
    return 1 if failures else 0


def designs_and_params() -> None:
    print("designs build from clean parameters only")
    cat_ = motion.catalogue()
    check("eleven designs across the five uses", len(cat_) == 11 and {d["cap"] for d in cat_} == set(motion.CAPABILITIES),
          str(len(cat_)))
    for d in cat_:
        comp = d["sample"]
        ok = comp and comp["layers"] and all(l["t"] in ("text", "line", "stroke", "dot", "rect", "photo") for l in comp["layers"])
        moves = {l["in"]["move"] for l in comp["layers"] if l.get("in")}
        faces = {l["face"] for l in comp["layers"] if l["t"] == "text"}
        if not (ok and moves <= {"fade", "rise", "wipe", "type", "stamp", "draw", "drop", "none"} and faces <= set(motion.FACES)):
            check(f"{d['id']}: known layers, moves and faces only", False, str(moves | faces))
    check("every sample uses only known layers, moves and bundled faces", True)
    with open(SAMPLES) as f:
        check("the browser's test samples are the backend's designs (run with --write after a change)",
              json.load(f) == json.loads(json.dumps(cat_)))
    check("no design glows or uses a gradient", "glow" not in json.dumps(cat_).lower() and "gradient" not in json.dumps(cat_).lower())
    for name, f in [("a colour that isn't one", lambda: motion.clean_param("issue", "ink", "reddish")),
                    ("a typeface not offered for it", lambda: motion.clean_param("chapter", "face", "hand")),
                    ("a parameter it doesn't have", lambda: motion.clean_param("doodle", "title", "hi")),
                    ("a photo that isn't one of her clips", lambda: motion.clean_param("scrapbook", "stills", [{"clip": "../etc", "t": 1}])),
                    ("a scrapbook with one photo", lambda: motion.clean_params("scrapbook", {"stills": [{"clip": "abcd1234", "t": 1}]})),
                    ("an unknown design", lambda: motion.clean_params("confetti", {}))]:
        check(f"refused: {name}", raises(f))
    check("words cut to their length", len(motion.clean_param("issue", "title", "x" * 300)) == motion.TEXT_MAX)
    check("a named ink is its hex", motion.clean_param("issue", "ink", "rust") == motion.INKS["rust"])
    check("a point is kept on the picture", motion.clean_param("arrow", "point", {"x": 2, "y": -1}) == {"x": 0.95, "y": 0.05})
    a = motion.build("intro", motion.clean_params("intro", {"name": "a slow week"}), "s")
    slow = motion.build("intro", motion.clean_params("intro", {"name": "a slow week", "pace": "slow"}), "s")
    end = lambda c: max(l["in"]["at"] + l["in"]["dur"] for l in c["layers"])   # noqa: E731
    check("a slower pace settles later, by its factor", abs(end(slow) / end(a) - motion.PACES["slow"]) < 0.02,
          f"{end(a):.2f} -> {end(slow):.2f}")
    check("the same parameters build the same composition", motion.comp_hash(a) == motion.comp_hash(
        motion.build("intro", motion.clean_params("intro", {"name": "a slow week"}), "s")))


def on_the_board() -> None:
    print("on the board: a graphic like any other")
    s, cat, props = day()
    b = apply(copy.deepcopy(s.board), cat, props, [
        {"op": "add_graphic", "id": "gi", "piece": "motion", "design": "intro", "params": {"name": "my diary"}, "start": 1.5},
        {"op": "add_graphic", "id": "gs", "piece": "stickers", "start": 50.0}])
    g = next(x for x in b["graphics"] if x["id"] == "gi")
    check("stored: design, its parameters, its composition", g["design"] == "intro" and g["params"]["name"] == "my diary"
          and g["comp"]["design"] == "intro" and g["dur"] == motion.DESIGNS["intro"]["dur"], str(g["params"]))
    check("hangs off the edit where it was put", g["anchor"] == {"to": "edit"} and g["at"] == 1.5)
    b2 = apply(copy.deepcopy(b), cat, props, [{"op": "edit_graphic", "graphic": "gi", "params": {"name": "slow days", "ink": "sage"}}])
    g2 = next(x for x in b2["graphics"] if x["id"] == "gi")
    words = [l["text"] for l in g2["comp"]["layers"] if l["t"] == "text"]
    check("a parameter change rebuilds its composition", "slow days" in words and g2["params"]["ink"] == motion.INKS["sage"]
          and g2["params"]["face"] == g["params"]["face"], str(words))
    check("the other graphic is untouched", [x for x in b2["graphics"] if x["id"] == "gs"] == [x for x in b["graphics"] if x["id"] == "gs"])
    lines = [x["text"] for x in gx.describe(b, b2)]
    check("the turn says what changed", lines == ["Changed the words and colour of the diary intro"], str(lines))
    b3 = apply(copy.deepcopy(b2), cat, props, [{"op": "edit_graphic", "graphic": "gi", "design": "issue"}])
    g3 = next(x for x in b3["graphics"] if x["id"] == "gi")
    check("another design keeps her words and colour", g3["design"] == "issue" and g3["params"]["title"] == "slow days"
          and g3["params"]["ink"] == motion.INKS["sage"], str(g3["params"]))
    b4 = apply(copy.deepcopy(b3), cat, props, [{"op": "edit_graphic", "graphic": "gi", "off": True}])
    g4 = next(x for x in b4["graphics"] if x["id"] == "gi")
    check("switched off: kept whole, marked off", g4.get("off") is True and g4["comp"] == g3["comp"])
    check("...and said", [x["text"] for x in gx.describe(b3, b4)] == ["Switched the issue cover off"], str(gx.describe(b3, b4)))
    b5 = apply(copy.deepcopy(b4), cat, props, [{"op": "edit_graphic", "graphic": "gi", "off": False}])
    check("back on: as it was", next(x for x in b5["graphics"] if x["id"] == "gi") == g3)
    check("refused: params on a sticker", raises(lambda: apply(copy.deepcopy(b), cat, props,
                                                                [{"op": "edit_graphic", "graphic": "gs", "params": {"x": 1}}])))
    check("refused: a bad colour, nothing changed", raises(lambda: apply(copy.deepcopy(b), cat, props,
                                                                        [{"op": "edit_graphic", "graphic": "gi", "params": {"ink": "nope"}}])))
    b6 = apply(copy.deepcopy(b), cat, props, [{"op": "drop_graphic", "graphic": "gi"}])
    check("removed alone", [x["id"] for x in b6["graphics"]] == ["gs"])
    out = apply(copy.deepcopy(s.board), cat, props, [{"op": "add_graphic", "id": "go", "piece": "motion", "design": "outro",
                                                       "params": {"line": "see you soon"}, "start": 0.0}])
    r = ov.resolve(out, out["graphics"])[0]
    check("a sign-off ends with the video", r["anchor"] == {"to": "end"} and abs(r["shown_end"] - 100.0) < 1e-6
          and abs(r["start"] - (100.0 - motion.DESIGNS["outro"]["dur"])) < 1e-6, f"{r['start']}–{r['shown_end']}")
    # undo by replay: the turn goes, the graphic goes
    s.add({"kind": "direct", "text": "intro", "ops": [{"op": "add_graphic", "id": "gu", "piece": "motion", "design": "intro",
                                                       "params": {}, "start": 2.0}]}, cat, lambda d: props)
    s.toggle(s.turns[-1].id, cat, lambda d: props)
    check("undo takes it away", not any(g["id"] == "gu" for g in s.board.get("graphics") or []))
    pub = gx.public(b, cat)["items"]
    check("the browser gets its name and composition", any(x.get("name") == "Diary intro" and x.get("comp") for x in pub))


def the_director() -> None:
    print("the director: few moments, each for a reason")
    s, cat, props = day()
    r = motion.suggest(s.board, cat, "Kyoto")
    kinds = [p["design"] for p in r["picks"]]
    check("a few, within the budget", 1 <= len(r["picks"]) <= r["budget"] <= motion.MAX_PICKS, f"{kinds} of {r['budget']}")
    check("none in the first second", all(p["start"] >= motion.FIRST_S - 1e-6 for p in r["picks"]))
    starts = sorted((p["start"], p["start"] + p["dur"]) for p in r["picks"])
    check("apart from each other", all(b0 >= a1 + motion.GAP_S - 1e-6 for (_, a1), (b0, _) in zip(starts, starts[1:])), str(starts))
    every = motion.candidates(s.board, cat, "Kyoto")
    check("an opening and an ending are offered", {"intro", "outro"} <= {c["design"] for c in every}, str([c["design"] for c in every]))
    check("the morning with four clips gets a scrapbook page of them", any(
        c["design"] == "scrapbook" and len(c["params"]["stills"]) >= 2 and c["start"] < 40 for c in every))
    ch = [c for c in every if c["design"] == "chapter"]
    check("parts filmed hours later get chapter marks", {c["params"]["name"] for c in ch} >= {"Temple", "Dinner"},
          str([c["params"]["name"] for c in ch]))
    s2, cat2, _ = day(market_h=8, temple_h=8, dinner_h=8)
    ch2 = [c for c in motion.candidates(s2.board, cat2, "Kyoto") if c["design"] == "chapter"]
    check("the same parts filmed straight after: no chapter marks", ch2 == [], str([c["params"]["name"] for c in ch2]))
    # the biggest change of scene has no room (a caption over it): the next
    # one is the first chapter, ranked as such
    rank = {c["params"]["name"]: c["rank"] for c in ch}
    b = apply(copy.deepcopy(s.board), cat, props, [{"op": "add_overlay", "kind": "caption", "text": "dinner time",
                                                     "at": 80.0, "anchor": {"to": "edit"}, "dur": 6.0}])
    rank2 = {c["params"]["name"]: c["rank"] for c in motion.candidates(b, cat, "Kyoto") if c["design"] == "chapter"}
    check("a chapter with no room passes its rank to the next", rank.get("Dinner", 0) > rank.get("Temple", 0)
          and "Dinner" not in rank2 and rank2.get("Temple") == rank["Dinner"], f"{rank} vs {rank2}")
    # a long stop cut into two parts under one name: the second opens nothing
    # new, and the chapters are counted by name (the control is the same day
    # with the temple under its own name)
    s3, cat3, _ = day(temple_title="Market")
    ch3 = {c["params"]["name"]: c["params"]["number"] for c in motion.candidates(s3.board, cat3, "Kyoto") if c["design"] == "chapter"}
    ch1 = {c["params"]["name"]: c["params"]["number"] for c in ch}
    check("a part under the same name as the one before gets no chapter mark", "Market" not in ch3 and "Temple" in ch1,
          f"{ch3} vs {ch1}")
    check("chapters are numbered by name, not by part", ch3.get("Dinner") == "03" and ch1.get("Dinner") == "04",
          f"{ch3} vs {ch1}")
    # a caption over the opening seconds: the intro goes after it, or not at all
    b = apply(copy.deepcopy(s.board), cat, props, [{"op": "add_overlay", "kind": "caption", "text": "first coffee", "at": 0.5,
                                                     "anchor": {"to": "edit"}, "dur": 4.0}])
    intro = [c for c in motion.candidates(b, cat, "Kyoto") if c["design"] == "intro"]
    cap_end = ov.resolve(b)[0]["shown_end"]
    check("a caption on screen: the intro waits until it's gone", intro and intro[0]["start"] >= cap_end + motion.PAD_S - 1e-6,
          f"caption to {cap_end}, intro at {intro[0]['start'] if intro else None}")
    check("without the caption it starts at its usual moment",
          next(c for c in every if c["design"] == "intro")["start"] == motion.FIRST_S)
    quiet = motion.candidates(s.board, cat, "Kyoto", quiet_end=True)
    check("a quiet ending: no sign-off", not any(c["design"] == "outro" for c in quiet))
    short, cat3, props3 = day()
    sb = apply(copy.deepcopy(short.board), cat3, props3, [{"op": "drop_shot", "shot": k} for k in
                                                         ["morn10000001:0", "morn20000001:0", "morn30000001:0", "mark00000001:0",
                                                          "mark10000001:0", "temp00000001:0", "dinn00000001:0"]])
    rs = motion.suggest(sb, cat3, "Kyoto")
    check("a 10 s video: nothing, and why", rs["picks"] == [] and "too short" in rs["why"], rs["why"])
    ops = motion.ops_for(r["picks"])
    b2 = apply(copy.deepcopy(s.board), cat, props, [{**o, "id": f"gm{i}"} for i, o in enumerate(ops)])
    check("each pick is its own graphic", len(b2["graphics"]) == len(r["picks"]))
    again = motion.suggest(b2, cat, "Kyoto")
    check("asked again over its own designs: nothing new on top of them",
          all(not (p["start"] < g["shown_end"] and g["start"] < p["start"] + p["dur"])
              for p in again["picks"] for g in ov.resolve(b2, b2["graphics"])), str([p["design"] for p in again["picks"]]))


# A quick cut, as a Make cuts a Short: shots of ~1.2 s, one held 3 s, a long
# morning and an afternoon a Make split into two short parts of one name.
def quick(split_afternoon: bool = True, held_s: float = 3.0, gps: bool = False):
    morning = [_clip(f"qm{i:02d}00000001", 8, ["coffee", "street"], 1, 10.0, q=0.5 + i / 30) for i in range(8)]
    after = [_clip(f"qa{i:02d}00000001", 14, ["market", "food"], 1, 10.0) for i in range(4)]
    if gps:
        for c in after:
            c["gps"] = [35.005, 135.765]
        for c in morning:
            c["gps"] = [35.040, 135.730]
    m_shots = [{"id": f"qm{i:02d}00000001:0", "start": 0.0, "end": 1.2} for i in range(8)]
    m_shots.insert(3, {"id": "qm0700000001:0", "start": 2.0, "end": 2.0 + held_s})
    m_shots.pop()
    a_shots = [{"id": f"qa{i:02d}00000001:0", "start": 0.0, "end": 1.5} for i in range(4)]
    beats = [{"title": "Morning", "detail": "", "shots": m_shots}]
    if split_afternoon:
        beats += [{"title": "Afternoon", "detail": "", "shots": a_shots[:2]},
                  {"title": "Afternoon", "detail": "", "shots": a_shots[2:]}]
    else:
        beats += [{"title": "Afternoon", "detail": "", "shots": a_shots[:2]}]
    props = {"options": [{"key": "time", "name": "As it happened", "summary": "", "beats": beats}]}
    s = bd.Session()
    cat = bd.Catalog.from_clips(morning + after)
    s.add({"kind": "chat", "text": "a day", "ops": [], "direction": {"text": "a day"}}, cat, lambda d: props)
    s.add({"kind": "direct", "text": "apply", "ops": [{"op": "choose_option", "option": "time"}]}, cat, lambda d: props)
    return s, cat, props


def a_quick_cut() -> None:
    print("a quick cut: the rules still find room")
    s, cat, _ = quick()
    ch = [c["params"]["name"] for c in motion.candidates(s.board, cat, "Kyoto") if c["design"] == "chapter"]
    s0, cat0, _ = quick(split_afternoon=False)
    ch0 = [c["params"]["name"] for c in motion.candidates(s0.board, cat0, "Kyoto") if c["design"] == "chapter"]
    check("a chapter over an afternoon cut into two short parts of one name (one short part alone: none)",
          ch == ["Afternoon"] and ch0 == [], f"{ch} vs {ch0}")
    sb = [c for c in motion.candidates(s.board, cat, "Kyoto") if c["design"] == "scrapbook"]
    s1, cat1, _ = quick(held_s=1.2)
    sb1 = [c for c in motion.candidates(s1.board, cat1, "Kyoto") if c["design"] == "scrapbook"]
    held_at = 3 * 1.2
    check("a scrapbook page starts in the one held shot, though the page is longer than it (no held shot: none)",
          len(sb) == 1 and held_at <= sb[0]["start"] < held_at + 3.0 and sb1 == [],
          f"{[(c['start'], c['dur']) for c in sb]} vs {len(sb1)}")
    # one small person in the held shot: an arrow at them; a selfie-sized
    # face in the same shot: none (faces as the indexer writes them)
    from web.backend.indexer import clip_dir
    held = "qm0700000001"
    clips = {held: {"samples": {"times": [1.0, 3.0, 5.0]}}}
    d = clip_dir(held)
    d.mkdir(parents=True, exist_ok=True)
    arrows = {}
    for size in (0.1, 0.4):
        (d / "faceboxes.json").write_text(json.dumps([[], [[0.6, 0.4, size, size]], []]))
        arrows[size] = [c for c in motion.candidates(s.board, cat, "Kyoto", clips=clips) if c["design"] == "arrow"]
    (d / "faceboxes.json").unlink()
    a = arrows[0.1]
    check("an arrow at one small person in the held shot, inside it; a selfie gets none",
          len(a) == 1 and held_at <= a[0]["start"] and a[0]["start"] + a[0]["dur"] <= held_at + 3.0 + 1e-6
          and abs(a[0]["params"]["point"]["x"] - 0.65) < 1e-6 and arrows[0.4] == [],
          f"{[(c['start'], c['dur'], c['params'].get('point')) for c in a]} vs {len(arrows[0.4])}")
    # a face at the top of the held shot: the page moves to the bottom; no
    # face: it stays where it was designed to sit; and its words sit under
    # the prints, not on one
    (d / "faceboxes.json").write_text(json.dumps([[], [[0.35, 0.62, 0.3, 0.25]], []]))
    sbf = [c for c in motion.candidates(s.board, cat, "Kyoto", clips=clips) if c["design"] == "scrapbook"]
    (d / "faceboxes.json").write_text(json.dumps([[], [[0.1, 0.62, 0.3, 0.25], [0.55, 0.2, 0.3, 0.25]], []]))
    sbx = [c for c in motion.candidates(s.board, cat, "Kyoto", clips=clips) if c["design"] == "scrapbook"]
    (d / "faceboxes.json").unlink()
    sb0 = [c for c in motion.candidates(s.board, cat, "Kyoto", clips=clips) if c["design"] == "scrapbook"]
    op = motion.ops_for(sbf)[0] if sbf else {}
    low = motion.SPOTS[-1]
    check("a scrapbook page moves off a face at the top of its shot (no face: it stays put)",
          sbf and sbf[0].get("place", {}).get("y") == low and op.get("place", {}).get("y") == low and sb0 and "place" not in sb0[0],
          f"{[c.get('place') for c in sbf]} vs {[c.get('place') for c in sb0]}")
    check("faces at the top and the bottom: no scrapbook page there at all", sbx == [], str(sbx))
    comp = motion.build("scrapbook", motion.SAMPLE["scrapbook"] | {"label": "nishiki"}, "x")
    feet = max(l["y"] + l["h"] / 2 + l["foot"] for l in comp["layers"] if l["t"] == "photo")
    label = [l for l in comp["layers"] if l["t"] == "text"][0]
    check("a scrapbook's words sit under its prints", label["y"] - label["size"] / 2 > feet, f"{label['y']} vs {feet}")
    # a place callout names where the day arrives, unless a caption already says it
    from web.backend import places as pl
    s2, cat2, props2 = quick(gps=True)
    found = {pl.key([35.005, 135.765]): {"place": "Nishiki Market"}, pl.key([35.040, 135.730]): {"area": "Kitano"}}
    pc = [c["params"]["place"] for c in motion.candidates(s2.board, cat2, "Kyoto", found) if c["design"] == "place"]
    b = apply(copy.deepcopy(s2.board), cat2, props2, [{"op": "add_overlay", "kind": "part", "text": "lunch",
                                                        "sub": "Nishiki Market", "at": 0.0, "anchor": {"to": "edit"}}])
    pc2 = [c for c in motion.candidates(b, cat2, "Kyoto", found) if c["design"] == "place"]
    check("a place callout where the day arrives somewhere named; none when a caption already names it",
          pc == ["Nishiki Market"] and pc2 == [], f"{pc} vs {len(pc2)}")


def saved_designs() -> None:
    print("her saved designs: reused with her words, versioned")
    from web.backend import resources
    s, cat, props = day()
    b = apply(copy.deepcopy(s.board), cat, props, [{"op": "add_graphic", "id": "gi", "piece": "motion", "design": "intro",
                                                     "params": {"name": "barbie's diary", "entry": "MAY 02", "ink": "cream"}, "start": 1.5}])
    v = resources.capture("graphic", b, graphic="gi")
    check("kept: her words and dress, not this video's date", v["design"] == "intro" and v["params"]["name"] == "barbie's diary"
          and "entry" not in v["params"] and v["params"]["ink"] == motion.INKS["cream"], str(v["params"]))
    s2, cat2, _ = day(market_h=12)
    p = motion.fill("intro", s2.board, cat2, 1.5, "Project 3", None, None, v["params"])
    check("on another video: her name, that video's day", p["name"] == "barbie's diary" and p["entry"] == "MAY 02", str(p))
    first = resources.add("graphic", v, "My intro")
    v2 = copy.deepcopy(v)
    v2["params"]["ink"] = motion.INKS["white"]
    second = resources.add("graphic", v2, "My intro")
    check("saved again under its name: the same entry, a new version", second["id"] == first["id"]
          and len(second["versions"]) == 2 and second["versions"][1]["parent"] == second["versions"][0]["hash"],
          str(len(second.get("versions") or [])))
    back = resources.revert(second["id"], second["versions"][0]["hash"])
    check("an old version comes back as the newest; nothing lost", back["value"]["params"]["ink"] == motion.INKS["cream"]
          and len(back["versions"]) == 3)
    cands = motion.candidates(s2.board, cat2, "Project 3", mine={"intro": back["value"]["params"]})
    check("the director reaches for her saved intro", next(c for c in cands if c["design"] == "intro")["params"]["name"] == "barbie's diary")


def plain_words() -> None:
    print("plain words: the same ops as a click")
    g = {"id": "gi", "piece": "motion", "design": "intro", "params": motion.clean_params("intro", {}), "size": 1.0,
         "start": 1.0, "shown_end": 5.2, "dur": 4.2}
    cases = [
        ('make it say "slow days"', {"params": {"name": "slow days"}}),
        ("slower, in cream", {"params": {"ink": motion.INKS["cream"], "pace": "slow"}}),
        ("bigger", {"size": 1.25}),
        ("use the serif and make it smaller", {"params": {"face": "serif-italic"}, "size": 0.8}),
        ("hold it longer", {"dur": 5.2}),
        ("move it to the top", {"place": {"x": 0.5, "y": 0.22, "scale": 1.0}}),
        ("turn it off", {"off": True}),
    ]
    for text, want in cases:
        got = motion.say(g, text)
        op = got[0][0] if got else {}
        rest = {k: v for k, v in op.items() if k not in ("op", "graphic")}
        check(f"“{text}”", rest == want, str(rest))
    check("“remove it” removes it", motion.say(g, "remove it") == ([{"op": "drop_graphic", "graphic": "gi"}], "removed"))
    check("“make it a sign-off” swaps the design", motion.say(g, "make it a sign-off")[0][0].get("design") == "outro")
    check("something it can't read: None", motion.say(g, "make it feel more like autumn") is None)
    check("a typeface the design doesn't offer: not applied", "face" not in (motion.say(g, "in the typewriter please") or [[{}]])[0][0].get("params", {}))


def with_ai() -> None:
    print("with AI agreed: only what it was given")
    s, cat, _ = day()
    r = motion.suggest(s.board, cat, "Kyoto")
    cands = r["picks"] + r["held"]
    ask = lambda *a, **k: ({"keep": [0, 99, 0, len(cands) - 1], "words": [   # noqa: E731
        {"moment": 0, "param": "name", "text": "kyoto"},
        {"moment": 0, "param": "entry", "text": "an invented line"}]}, {"cost": 0.004, "model": "stand-in"})
    picks, usage = motion.ai_pick(cands, 2, ["Kyoto", "Morning"], ask=ask)
    check("only moments it was given, once each, within the budget", len(picks) <= 2
          and all(p["design"] in {c["design"] for c in cands} for p in picks), str([p["design"] for p in picks]))
    first = next((p for p in picks if p["design"] == cands[0]["design"] and p["start"] == cands[0]["start"]), None)
    check("a word it was given is used", first is not None and first["params"].get("name") == "Kyoto", str(first and first["params"]))
    check("a word it made up is dropped", first is not None and first["params"].get("entry") != "an invented line")
    check("its cost is read from the reply", usage["cost"] == 0.004)
    g = {"id": "gi", "piece": "motion", "design": "outro", "params": motion.clean_params("outro", {}), "size": 1.0,
         "start": 1.0, "shown_end": 4.2, "dur": 3.2}
    ask2 = lambda *a, **k: ({"understood": True, "params": [{"key": "ink", "value": "#zzzzzz"}, {"key": "face", "value": "marker"},   # noqa: E731
                                                            {"key": "secret", "value": "x"}], "size": 1.4, "dur": -1}, {"cost": 0.001})
    ops, _ = motion.ai_say(g, "feel more handmade", ask=ask2)
    check("a model's patch: bad colour and unknown key dropped, the rest kept",
          ops == [{"op": "edit_graphic", "graphic": "gi", "params": {"face": "marker"}, "size": 1.4}], str(ops))
    ops, _ = motion.ai_say(g, "x", ask=lambda *a, **k: ({"understood": False, "params": [], "size": -1, "dur": -1}, {}))
    check("not understood: no op", ops == [])


def hyperframes() -> None:
    print("HyperFrames: sandboxed page, optional render")
    comp = motion.build("scrapbook", motion.clean_params("scrapbook", motion.SAMPLE["scrapbook"]), "s")
    page = hf.compile_html(comp, 1080, 1920, 4.6, photos={"sample01@0": "still0.jpg"})
    check("no script, no network address, a strict policy", "<script" not in page.lower()
          and not re.search(r"(https?:)?//[a-z]", page.replace("http-equiv", "")) and "default-src 'none'" in page, "")
    check("transparent where nothing is drawn", "background:transparent" in page)
    check("declares its size, length and rate", 'data-width="1080"' in page and 'data-duration="4.600"' in page and 'data-fps="30"' in page)
    evil = motion.build("issue", motion.clean_params("issue", {
        "title": "</style><script>fetch('//x')</script>", "kicker": "<img src=x onerror=alert(1)>"}), "e")
    bad = hf.compile_html(evil, 1080, 1920, 4.2)
    check("words that look like code stay words: no script, no handler", "<script" not in bad.lower()
          and not re.search(r"<[^>]*\son[a-z]+\s*=", bad.lower()) and "&lt;/style&gt;" in bad.lower(), "")
    faces = re.findall(r"@font-face\{[^}]*\}", page)
    ranged = [f for f in faces if "unicode-range:" in f]
    latin = [f for f in faces if "cormorant-garamond-latin-500" in f]
    check("each font file carries its letters' range (latin and latin-ext apart)",
          len(ranged) == len(faces) and latin and "U+0000-00FF" in latin[0]
          and all("U+0000-00FF" not in f for f in faces if "latin-ext" in f), f"{len(ranged)}/{len(faces)}")
    check("not installed: said, never fetched", hf.binary() is None and "isn't installed" in hf.status()["why"])
    tmp = tempfile.mkdtemp(prefix="hf-standin-")
    still = os.path.join(tmp, "still.jpg")
    open(still, "wb").write(b"\xff\xd8\xff\xd9")
    fake = os.path.join(tmp, "hyperframes")
    with open(fake, "w") as f:   # a stand-in that writes two frames where it's told
        f.write(f"#!/bin/sh\necho \"$@\" > {tmp}/args; env > {tmp}/env\n"
                "while [ $# -gt 0 ]; do [ \"$1\" = --output ] && out=$2; shift; done\n"
                "mkdir -p \"$out\" && printf x > \"$out/0001.png\" && printf x > \"$out/0002.png\"\n")
    os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
    os.environ["VIBECUT_HYPERFRAMES"] = fake
    try:
        folder = hf.prepare(comp, 540, 960, 4.6, 30, lambda c, t: still)
        check("the folder holds the page, its fonts and her frames", (folder / "index.html").exists()
              and any((folder / "fonts").glob("*.woff2")) and (folder / "still0.jpg").exists())
        os.environ["SOME_API_KEY"] = "not-a-key"
        frames = hf.render(folder)
        os.environ.pop("SOME_API_KEY", None)
        check("a render's frames are listed", [p.name for p in frames] == ["0001.png", "0002.png"])
        args, env = open(os.path.join(tmp, "args")).read(), open(os.path.join(tmp, "env")).read()
        check("asked for transparent frames, nothing from outside its folder",
              "--format png-sequence" in args and "--refuse-outside-files" in args, args.strip())
        check("no keys, no usage reports, no update check in its environment",
              "_API_KEY" not in env and "HYPERFRAMES_NO_TELEMETRY=1" in env and "DO_NOT_TRACK=1" in env
              and "HYPERFRAMES_NO_UPDATE_CHECK=1" in env)
        os.environ["VIBECUT_HYPERFRAMES"] = os.path.join(tmp, "missing")
        check("cached: the same composition comes back without rendering again",
              [p.name for p in hf.render(folder)] == ["0001.png", "0002.png"])
    finally:
        os.environ.pop("VIBECUT_HYPERFRAMES", None)
    if os.environ.get("VIBECUT_HYPERFRAMES_LIVE") == "1":
        live()


def _alpha(png) -> "np.ndarray":
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(png), "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(960, 540, 4)


def live() -> None:
    """The real HyperFrames (VIBECUT_HYPERFRAMES points at it): one design, and
    the same page with its fonts taken away as the control, so the bundled
    face is seen to be the one drawn."""
    print("HyperFrames, the real one")
    real = os.path.expanduser("~/.vibecut-tools/node_modules/.bin/hyperframes")
    had = os.environ.get("VIBECUT_HYPERFRAMES")
    os.environ["VIBECUT_HYPERFRAMES"] = had or real
    try:
        _live()
    finally:   # the tests after this one expect no HyperFrames
        if had is None:
            os.environ.pop("VIBECUT_HYPERFRAMES", None)


def _live() -> None:
    import numpy as np
    comp = motion.build("issue", motion.clean_params("issue", {"title": "a day at barnard", "kicker": "saturday"}), "live")
    dur, fps = 2.0, 30
    folder = hf.prepare(comp, 540, 960, dur, fps, lambda c, t: None)
    frames = hf.render(folder, fps)
    check("one transparent frame per 1/30 s", len(frames) == round(dur * fps), str(len(frames)))
    first, mid = _alpha(frames[0]), _alpha(frames[len(frames) // 2])
    check("nothing at the start, the design drawn by the middle",
          (first[..., 3] > 8).mean() < 0.001 < (mid[..., 3] > 8).mean(), f"{(mid[..., 3] > 8).mean():.4f}")
    bare = Path(tempfile.mkdtemp(prefix="hf-nofonts-"))
    shutil.copyfile(folder / "index.html", bare / "index.html")
    plain = hf.render(bare, fps)
    diff = np.abs(_alpha(plain[len(plain) // 2])[..., 3].astype(int) - mid[..., 3].astype(int)).mean()
    check("drawn in the bundled face (not the system's)", diff > 1.0, f"{diff:.2f}")


def through_api() -> None:
    print("through the API")
    from fastapi.testclient import TestClient
    from web.backend import app as A
    from web.backend import projects as pj
    s, cat, props = day()
    A.SESSION = s
    A.CATALOG["cat"] = cat
    A._make_proposals = lambda d: props
    A._session = lambda: {"turns": len(A.SESSION.turns)}
    A._save = lambda: None
    A.PROJECT["p"] = pj.Project(id="mo", name="Kyoto")
    A.CLIPS.clear()
    c = TestClient(A.app)
    r = c.get("/api/motion?t=5")
    check("the gallery: designs, faces, engine, AI off", r.status_code == 200 and len(r.json()["designs"]) == 11
          and r.json()["engine"]["ready"] is False and r.json()["ai"]["on"] is False, r.text[:120])
    n = len(A.SESSION.turns)
    r = c.post("/api/motion", json={"design": "chapter", "t": 45.0})
    gid = r.json().get("added", "")
    g = next(x for x in A.SESSION.board["graphics"] if x["id"] == gid)
    check("a design at the playhead: one turn, filled from the edit", len(A.SESSION.turns) == n + 1
          and g["params"]["name"] == "Market" and g["params"]["number"] == "02", str(g["params"]))
    r = c.post(f"/api/motion/{gid}/say", json={"text": 'make it say "the market"'})
    g = next(x for x in A.SESSION.board["graphics"] if x["id"] == gid)
    check("a sentence: one more turn", r.status_code == 200 and g["params"]["name"] == "the market" and len(A.SESSION.turns) == n + 2)
    r = c.post(f"/api/motion/{gid}/say", json={"text": "more autumnal"})
    check("a sentence the rules can't read, AI off: said, no turn", r.status_code == 422 and len(A.SESSION.turns) == n + 2, r.text[:100])
    r = c.get("/api/motion/suggest")
    check("the director's plan changes nothing", r.status_code == 200 and len(A.SESSION.turns) == n + 2 and r.json()["picks"])
    r = c.post("/api/motion/direct", json={"ai_ok": None})
    added = [x for x in A.SESSION.board["graphics"] if x["id"] != gid]
    check("its picks: one turn, each its own graphic", r.status_code == 200 and len(A.SESSION.turns) == n + 3 and len(added) >= 1)
    r = c.post("/api/motion/direct", json={"ai_ok": 0.05})
    check("asked for AI with AI off: the rules chose, and it says so", r.status_code == 200 and "AI is off" in (r.json().get("note") or ""))
    A.SESSION.toggle(A.SESSION.turns[-1].id, A.CATALOG["cat"], A._make_proposals)
    check("undo takes a turn of them away", len(A.SESSION.board.get("graphics") or []) == len(added) + 1)
    r = c.post("/api/motion", json={"design": "scrapbook", "t": 100.0})
    check("a scrapbook where the part has one clip: refused with the reason", r.status_code == 409 and "clips" in r.json()["detail"], r.text)
    r = c.post(f"/api/motion/{gid}/render", json={})
    check("a render with no HyperFrames: refused with the reason", r.status_code == 409 and "isn't installed" in r.json()["detail"])
    # a frame that times out on a busy Mac: "ask again", never a crash
    import subprocess
    from web.backend import recent
    A.CLIPS["morn00000001"] = {"id": "morn00000001"}
    real = recent.clip_still

    def slow(st):
        raise subprocess.TimeoutExpired(["ffmpeg"], 60)
    recent.clip_still = slow
    try:
        r = c.get("/api/motion/still/morn00000001/2500.jpg")
    finally:
        recent.clip_still = real
        A.CLIPS.pop("morn00000001", None)
    check("a still that times out: 503 with Retry-After, the page asks again",
          r.status_code == 503 and r.headers.get("retry-after") == "3", f"{r.status_code} {r.text}")


if __name__ == "__main__":
    sys.exit(main())
