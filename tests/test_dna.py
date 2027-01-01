"""Your style (web/backend/dna.py): what VibeCut knows about a creator, as
traits to say yes or no to.

Each claim against a control:

- **Gathered, not copied.** A fixture in each store (two learnt reels, a
  library vibe, a recipe, the remembered picks, habits, a confirmed rule,
  the caption voice, song picks) gives traits from each, in the brief's
  group order, each naming where it came from.
- **Seen once is not applied.** Before a yes, a reel's pace shapes nothing;
  after it, the fingerprint carries that reel's shot length. A yes "for this
  video" holds on that video only and doesn't make the trait the creator's.
- **A no sticks.** A refused trait leaves the list, isn't applied, and is
  still refused when the reel is read again; a refused habit stops nudging
  the picks even after habits are derived again; a refused pick isn't
  offered as "as last time".
- **Mixing.** The pace from reel A and the words, music and transitions from
  reel B give a fingerprint with A's shot length, B's caption band and B's
  tempo, and one apply_style op with B's transitions; the other way round
  gives the other values.
- **Strength.** A habit turned up nudges harder, turned down softer; the
  song taste refused adds nothing to a song's score.
- **Named styles.** Saved, listed, renamed, deleted; a snapshot, so it still
  means the same after its reel is forgotten. Through the API a Make with
  one carries its dress in the Make turn, and one Undo takes all of it back.
- **Restraint.** A style of no words and plain cuts gives a video with
  nothing added (no words, effects, pushes, transitions, transition sounds),
  where the same Make without it adds several.
- **Taking it back.** Reset clears the answers and keeps what was learnt;
  Delete everything removes what was learnt, keeps what was saved by hand,
  and earlier videos stop being evidence for habits.

    python tests/test_dna.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-dna-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []
RID_A, RID_B = "a" * 12, "b" * 12


def check(name: str, cond, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def reel(rid: str, title: str, shot_s: float, band: str, bpm: float, soft: bool, warm: float) -> None:
    """A learnt reel on disk as reference.py leaves it, built from the real
    measuring functions where there are any."""
    import numpy as np
    from cutgrammar import grade
    from cutgrammar import style as st
    from web.backend import reference

    dur = 30.0
    bounds = [round(shot_s * k, 3) for k in range(1, int(dur / shot_s))]
    trans = [{"t": t, "kind": "dissolve" if soft else "cut", "dur": 0.5 if soft else 0.0} for t in bounds]
    px = np.clip(np.random.default_rng(len(title)).normal(120, 45, (4000, 3)) + np.array([warm, 0, -warm]), 0, 255)
    look = grade.stats(px)
    style = {"version": st.VERSION, "duration": dur, "fps": 30.0, "width": 1080, "height": 1920, "have": ["still", "motion", "audio"],
             "pace": st.pace(dur, bounds), "transitions": {**st.transition_style(trans), "list": trans},
             "beat": None, "look": {**look, "words": grade.words(look)},
             "music": {"bpm": bpm, "energy": [0.5] * st.MUSIC_POINTS, "arc": "steady", "bright": 1800.0,
                       "words": ["steady energy", f"a steady beat around {bpm:.0f} BPM"]},
             "frame": {"vertical": True, "aspect": 0.5625, "bars": [0, 0], "letterbox": None, "words": ["vertical (9:16)"]},
             "opening": {"first_cut_s": shot_s, "motion_ratio": 1.0, "words": [f"first cut at {shot_s:.1f} s", "opens at its own pace"]},
             "ending": {"last_s": 2 * shot_s, "fade_out": False, "motion_ratio": 1.0,
                        "words": [f"last shot held {2 * shot_s:.1f} s", "ends on a cut"]},
             "words": {"share": 0.6, "first_s": 0.4, "band": band, "hold_s": 1.6, "cards": 9, "upper": False, "size": 0.05,
                       "words_per_card": 3.0, "samples": [f"{title} line"], "words": [f"words 60% of the time, at the {band}"]}}
    d = reference.ref_dir(rid)
    d.mkdir(parents=True, exist_ok=True)
    (d / "meta.json").write_text(json.dumps({"rid": rid, "title": title, "duration": dur, "learnt_at": time.time(), "url": None}))
    (d / "style.json").write_text(json.dumps(style))


def board_of(lens: list[float], words: bool = True) -> dict:
    from web.backend import board as bd
    shots = [{"id": f"c{i}:0", "start": 0.0, "end": d} for i, d in enumerate(lens)]
    b = {"beats": [{"id": "b1", "title": "", "shots": shots}], "overlays": []}
    if words:
        for i in range(0, len(lens), 2):
            b, _ = bd.apply(b, {"op": "add_overlay", "kind": "caption", "text": f"so good {i}",
                                "anchor": {"to": "shot", "id": f"c{i}:0"}, "at": 0.1, "dur": 1.2},
                            None, None, new_id=lambda i=i: f"o{i}")
    return b


def prefs_with_rule():
    from web.backend import indexer
    from web.backend.preferences import SCHEMA, Preferences
    p = indexer.CACHE / "preferences.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"schema": SCHEMA, "rules": [
        {"id": "r1", "klass": "long_term", "rule": "End on a wide shot", "scope": "there is one", "counter": "",
         "reason": "", "active": True, "evidence": [], "history": [], "created": time.time()}]}))
    return Preferences(p)


def videos(since: float = 0.0) -> list[dict]:
    """Two videos on which whiteboard shots were removed and food shots held."""
    ev = {"kind": "signals", "at": since or time.time(),
          "items": [{"what": "removed", "labels": ["whiteboard"]}, {"what": "held", "labels": ["food"]}]}
    return [{"name": "Sep 22", "events": [ev]}, {"name": "Sep 23", "events": [dict(ev)]}]


def unit() -> None:
    from web.backend import captionmem, defaults, dna, habits, make, recipes, reference, remix, songs, vibes

    print("gathered from every store")
    reel(RID_A, "Quick reel", 1.0, "top", 128.0, soft=False, warm=18.0)
    reel(RID_B, "Slow reel", 4.0, "bottom", 84.0, soft=True, warm=-18.0)
    styles = [reference.load(RID_A)["style"], reference.load(RID_B)["style"]]
    vibes.save({"id": "day-vlogs-20261130", "niche": "day vlogs", "name": "Day Vlogs", "n": 3, "sources": [],
                "fingerprint": remix.fingerprint(styles + styles[:1]), "learnt_at": time.time(), "version": 2, "words": ["x"]})
    rec, _ = recipes.save("Day vlog", recipes.measure(board_of([2.0] * 12), None, "tall"), {"name": "Sep 22"})
    defaults.note(look="film", music="on", caption_template="bold", sfx="on")
    habits.derive(videos())
    prefs = prefs_with_rule()
    for line in ("coffee first", "walk to class", "lunch with mia"):
        captionmem.record("Good Morning.", line, captionmem.context(["cup"], None, None))
    pick = SimpleNamespace(id="s1", title="Slow Morning", bpm=92.0, meta={"tags": ["lofi", "chill"]})
    for _ in range(2):
        songs.remember(pick, [pick, SimpleNamespace(id="s2", title="Other", bpm=140.0, meta={})])

    ts = dna.traits(None, prefs)
    by = {t["id"]: t for t in ts}
    kinds = {t["source"]["kind"] for t in ts}
    check("a trait from each store", kinds == {"reference", "vibe", "recipe", "default", "habit", "rule", "caption", "music"},
          str(sorted(kinds)))
    order = [t["group"] for t in ts]
    check("in the brief's order: colour, rhythm, words, motion, sound, story",
          order == sorted(order, key=dna.GROUPS.index) and set(order) == set(dna.GROUPS), str(sorted(set(order), key=dna.GROUPS.index)))
    check("each says where it came from, in words",
          by[f"ref:{RID_A}:pace"]["source"]["line"] == "Seen once, in the reel “Quick reel”"
          and "“Sep 22” and “Sep 23”" in by["habit:avoid:whiteboard"]["source"]["line"]
          and by[f"recipe:{rec['id']}:pace"]["source"]["line"] == "From your recipe “Day vlog”, saved from “Sep 22”"
          and by["caption:case"]["source"]["line"].startswith("From 3 captions"), by["habit:avoid:whiteboard"]["source"]["line"])
    check("how well each is known: one reel = seen once, a set of reels or one pick = not sure yet, saved or repeated = yours",
          by[f"ref:{RID_A}:look"]["status"] == dna.SEEN_ONCE and by["lib:day-vlogs-20261130:pace"]["status"] == dna.TENTATIVE
          and by["default:look:film"]["status"] == dna.TENTATIVE and by[f"recipe:{rec['id']}:pace"]["status"] == dna.YOURS
          and by["habit:prefer:food"]["status"] == dna.YOURS and by["music:taste"]["status"] == dna.YOURS)
    check("a reel's colour comes with a swatch of its shadows, midtones and highlights",
          len(by[f"ref:{RID_A}:look"]["swatch"] or []) == 3 and by[f"ref:{RID_A}:look"]["swatch"] != by[f"ref:{RID_B}:look"]["swatch"],
          str(by[f"ref:{RID_A}:look"]["swatch"]))
    check("no trait names a font from a reel", not any("font" in t["text"].lower() or "typeface" in json.dumps(t["value"])
                                                       for t in ts if t["source"]["kind"] == "reference"))

    print("seen once is not applied until it is approved")
    check("nothing chosen: there is no style to apply (VibeCut as usual)", dna.style_of(dna.CURRENT, None, prefs) is None)
    base = make.fingerprint("tall", "balanced", 60.0)
    dna.decide(f"ref:{RID_A}:pace", "approved", "video", "p" * 12, prefs)
    here = dna.style_of(dna.CURRENT, "p" * 12, prefs)
    check("a yes for this video: applied on that video", here is not None and abs(here["shape"]["median_s"] - 1.0) < 0.05,
          str(here and here["shape"].get("median_s")))
    check("…not on another one", dna.style_of(dna.CURRENT, "q" * 12, prefs) is None)
    check("…and it is still only seen once",
          next(t for t in dna.traits("p" * 12, prefs) if t["id"] == f"ref:{RID_A}:pace")["status"] == dna.SEEN_ONCE)
    dna.decide(f"ref:{RID_A}:pace", "approved", "always", None, prefs)
    st = dna.style_of(dna.CURRENT, None, prefs)
    fp = {**base, **dna.shape_for(st)}
    check("a yes for good: the fingerprint takes that reel's shot length, and the trait is the creator's",
          abs(fp["median_s"] - 1.0) < 0.05 and abs(base["median_s"] - 1.0) > 0.3 and fp["refs_used"]
          and next(t for t in dna.traits(None, prefs) if t["id"] == f"ref:{RID_A}:pace")["status"] == dna.YOURS,
          f"{base['median_s']} -> {fp['median_s']}")
    check("what wasn't approved is left to the frame", fp["bpm"] == base["bpm"] and not fp.get("text"), str(fp["bpm"]))

    print("a no sticks")
    dna.decide(f"ref:{RID_B}:look", "rejected", "always", None, prefs)
    page = dna.public(None, prefs)
    shown = {t["id"] for g in page["groups"] for t in g["traits"]}
    check("refused: off the list, on record under what was refused",
          f"ref:{RID_B}:look" not in shown and any(x["id"] == f"ref:{RID_B}:look" for x in page["refused"]))
    reel(RID_B, "Slow reel", 4.0, "bottom", 84.0, soft=True, warm=-18.0)      # the same reel, learnt again
    check("…and not offered again when the reel is read again",
          f"ref:{RID_B}:look" not in {t["id"] for g in dna.public(None, prefs)["groups"] for t in g["traits"]})
    dna.decide(f"ref:{RID_B}:look", "approved", "always", None, prefs)
    check("control: a yes on the same trait puts that reel's colour in the style",
          dna.style_of(dna.CURRENT, None, prefs)["ref_look"]["rid"] == RID_B)
    dna.decide(f"ref:{RID_B}:look", "rejected", "always", None, prefs)
    check("…and the no takes it out again", dna.style_of(dna.CURRENT, None, prefs)["ref_look"] is None)

    check("a habit nudges the picks", habits.bias() == {"whiteboard": -habits.LABEL_W, "food": habits.LABEL_W}, str(habits.bias()))
    dna.decide("habit:avoid:whiteboard", "rejected", "always", None, prefs)
    habits.derive(videos())                                                    # the next Make derives them again
    check("refused: it stops, and stays stopped when habits are derived again", habits.bias() == {"food": habits.LABEL_W},
          str(habits.bias()))
    dna.decide("default:look:film", "rejected", "always", None, prefs)
    check("a refused pick is cleared", "look" not in defaults.get())
    defaults.note(look="film")                                                 # Make writes the look down on every video
    check("…and isn't offered as “as last time” even once Make has written it down again",
          "look" not in dna.allowed(defaults.get()) and dna.allowed(defaults.get())["music"] == "on"
          and "default:look:film" not in {t["id"] for g in dna.public(None, prefs)["groups"] for t in g["traits"]})
    dna.decide("rule:r1", "rejected", "always", None, prefs)
    check("a refused rule is retired where it lives", not prefs.active())
    dna.decide("caption:case", "rejected", "always", None, prefs)
    check("a refused caption habit is switched off where it lives", captionmem.rules()["case"]["on"] is False)
    try:
        dna.decide("ref:nope:look", "approved", "always", None, prefs)
        check("an answer to something VibeCut doesn't know is refused", False)
    except KeyError:
        check("an answer to something VibeCut doesn't know is refused", True)

    print("mixing: each group from the reel chosen for it")
    for tid in (f"ref:{RID_B}:words", f"ref:{RID_B}:music", f"ref:{RID_B}:transitions"):
        dna.decide(tid, "approved", "always", None, prefs)
    st = dna.style_of(dna.CURRENT, None, prefs)
    fp = {**base, **dna.shape_for(st)}
    a, b = remix.fingerprint([styles[0]]), remix.fingerprint([styles[1]])
    check("rhythm from A, words and sound from B",
          fp["median_s"] == a["median_s"] and fp["text"]["band"] == "bottom" and fp["bpm"] == b["bpm"] and a["bpm"] != b["bpm"],
          f"{fp['median_s']} s a shot, words at the {fp['text']['band']}, {fp['bpm']} BPM")
    check("the style says which reel supplies which group",
          st["sources"] == {"rhythm": ["Quick reel"], "words": ["Slow reel"], "sound": ["Slow reel"], "motion": ["Slow reel"]},
          json.dumps(st["sources"]))
    own, worn, notes = dna.dress(st, [], lambda ops: board_of([1.0] * 4))
    borrowed = [o for o in worn if o["op"] == "apply_style"]
    check("one apply_style op carries B's transitions", len(borrowed) == 1 and borrowed[0]["traits"] == ["transitions"]
          and borrowed[0]["style"]["transitions"]["between"] == "dissolve", json.dumps(borrowed)[:200])
    for tid in (f"ref:{RID_B}:pace", f"ref:{RID_A}:words", f"ref:{RID_A}:music", f"ref:{RID_A}:transitions"):
        dna.decide(tid, "approved", "always", None, prefs)                     # the other way round: the latest yes wins
    st2 = dna.style_of(dna.CURRENT, None, prefs)
    fp2 = {**base, **dna.shape_for(st2)}
    check("the other way round gives the other values",
          fp2["median_s"] == b["median_s"] and fp2["text"]["band"] == "top" and fp2["bpm"] == a["bpm"],
          f"{fp2['median_s']} s a shot, words at the {fp2['text']['band']}, {fp2['bpm']} BPM")
    _, worn2, _ = dna.dress(st2, [], lambda ops: board_of([1.0] * 4))
    check("…and A's hard cuts with them", [o["style"]["transitions"]["between"] for o in worn2 if o["op"] == "apply_style"] == ["cut"])
    outranked = next(t for t in dna.traits(None, prefs) if t["id"] == f"ref:{RID_A}:pace")
    check("the reel that lost a group is shown as approved but not used, with what is used instead",
          outranked["approved"] and not outranked["in_use"] and outranked["instead"] == "Slow reel")

    print("a little less, a little more")
    dna.set_strength("habit:prefer:food", 1.5, prefs)
    up = habits.bias()["food"]
    dna.set_strength("habit:prefer:food", 0.5, prefs)
    down = habits.bias()["food"]
    check("a habit turned up nudges harder, turned down softer",
          abs(up - 1.5 * habits.LABEL_W) < 1e-9 and abs(down - 0.5 * habits.LABEL_W) < 1e-9, f"{up} / {down}")
    try:
        dna.set_strength(f"ref:{RID_A}:pace", 1.5, prefs)
        check("what has no such knob can't be turned", False)
    except dna.DNAError:
        check("what has no such knob can't be turned", True)
    like = SimpleNamespace(id="s9", title="Soft", bpm=92.0, meta={"tags": ["lofi"]})
    with_taste = songs.lean_for(None)(like)
    dna.decide("music:taste", "rejected", "always", None, prefs)
    check("the song taste adds to a song like the ones picked; refused, it adds nothing",
          with_taste > 0 and songs.lean_for(None)(like) == 0, f"{with_taste:.3f} -> {songs.lean_for(None)(like):.3f}")
    dna.decide("music:taste", None, "always", None, prefs)

    print("named styles")
    try:
        dna.save_style("  ", prefs)
        check("a style needs a name", False)
    except dna.DNAError:
        check("a style needs a name", True)
    saved, replaced = dna.save_style("Everyday vlog", prefs)
    again, replaced2 = dna.save_style("everyday  VLOG", prefs)
    check("saved under a name; the same name again replaces it",
          not replaced and replaced2 and saved["id"] == again["id"] and len(dna.styles()) == 1)
    sid = dna.PREFIX + saved["id"]
    ids = {t["id"] for t in again["traits"]}
    check("it holds what is in use and the creator's own, not what was refused or only picked once",
          f"ref:{RID_B}:pace" in ids and "habit:prefer:food" in ids and f"ref:{RID_B}:look" not in ids
          and "default:music:on" not in ids and "habit:avoid:whiteboard" not in ids, str(sorted(ids)))
    named = dna.style_of(sid)
    check("it round-trips: the same fingerprint as the answers it was saved from",
          dna.shape_for(named) == json.loads(json.dumps({**dna.shape_for(st2), "like": "your style “everyday VLOG”"})),
          json.dumps(dna.shape_for(named))[:160])
    reference.forget(RID_B)
    check("it is a snapshot: its reel forgotten, it still means the same",
          dna.style_of(sid)["shape"]["median_s"] == b["median_s"] and dna.style_of(dna.CURRENT, None, prefs)["shape"].get("median_s") != b["median_s"])
    offered = dna.choices(None, prefs)
    check("offered in the two picks, with what it is made of in words",
          [c["kind"] for c in offered] == ["current", "named"] and offered[1]["id"] == sid and "from “" in offered[1]["line"],
          offered[1]["line"])
    check("rename", dna.rename_style(sid, "Travel diary")["name"] == "Travel diary" and dna.get_style(sid)["name"] == "Travel diary")
    check("delete", dna.delete_style(sid) and dna.get_style(sid) is None and not dna.delete_style(sid) and dna.style_of(sid) is None)

    print("restraint: few words, no effects")
    quiet = [{"id": "x:words", "group": "words", "kind": "words", "acts": "chosen", "strength": None,
              "source": {"name": "Quiet reel"}, "value": {"fp": {"text": {"share": 0.0, "band": None, "hold_s": None, "upper": False,
                                                                           "samples": [], "first_s": None}}}},
             {"id": "x:plain", "group": "motion", "kind": "plain", "acts": "chosen", "strength": None,
              "source": {"name": "Quiet reel"}, "value": {"plain": True}}]
    q = dna.compose(quiet, dna.CURRENT, "your style")
    check("read out of the traits: no words, plain cuts", q["limits"] == {"words": "none", "plain": True}
          and q["shape"]["plain"] and q["sfx"] is False)
    loud = [{"op": "choose_option"}, {"op": "set_music", "track": "t", "sfx": [{"at": 1.0}]},
            {"op": "set_shot", "shot": "a", "punch": 0.08}, {"op": "set_shot", "shot": "b", "fill": True, "punch": 0.05},
            {"op": "set_shot", "shot": "c", "speed": 2.0}, {"op": "set_transition", "shot": "c", "kind": "flash"},
            {"op": "overlay_style", "template": "bold"}, {"op": "add_overlay", "kind": "title", "text": "A day"},
            {"op": "add_overlay", "kind": "part", "text": "lunch"}]
    kept = dna.restrain(loud, q["limits"])
    check("the turn loses what would add some, and only that",
          kept == [{"op": "choose_option"}, {"op": "set_music", "track": "t", "sfx": []}, {"op": "set_shot", "shot": "b", "fill": True}],
          json.dumps(kept))
    few = dna.restrain(loud, {"words": "few", "plain": False})
    check("few words: the title and no line per stop",
          [o.get("kind") for o in few if o["op"] == "add_overlay"] == ["title"] and len(few) == len(loud) - 1)
    check("control: a style with no such traits takes nothing out", dna.restrain(loud, {"words": None, "plain": False}) == loud)
    busy = dna.compose([{**quiet[1], "kind": "transitions", "value": {"every": {"kind": "dissolve", "dur": 0.4}}}], dna.CURRENT, "x")
    check("control: a style with a fade between shots is not plain", busy["limits"]["plain"] is False)

    print("taking it back")
    n = dna.reset(prefs)
    check("reset: every answer gone, the switches on again, nothing learnt deleted",
          n > 0 and dna.style_of(dna.CURRENT, None, prefs) is None and captionmem.rules()["case"]["on"]
          and "whiteboard" in habits.bias() and reference.load(RID_A) and recipes.list_all(), str(n))
    dna.save_style("Kept by hand", prefs)
    was = dna.forget_all(prefs)
    check("delete everything: the reels, vibes, habits, caption voice, song taste and picks are gone",
          was["reels"] == 1 and was["vibes"] == 1 and not reference.library() and not vibes.list_all() and not habits.load()
          and not captionmem.events() and not songs.load()["picks"] and not defaults.get(), json.dumps(was))
    check("…what was saved by hand stays", len(recipes.list_all()) == 1 and len(dna.styles()) == 1)
    check("…and what earlier videos said is no longer evidence for a habit", habits.derive(videos(time.time() - 60)) == [])
    time.sleep(0.01)
    check("control: the same thing on two videos after that is a habit again",
          {h["id"] for h in habits.derive(videos(time.time() + 1))} == {"avoid:whiteboard", "prefer:food"})
    habits._write({"habits": [], "phrases": []})

    print("the mirror")
    style_row = {"id": "from-cloud-1", "name": "From my other Mac", "traits": [], "saved_at": time.time() + 100, "version": 1}
    got = dna.absorb([{"kind": "dna", "key": "decisions", "at": time.time() + 100,
                       "value": {"decisions": {"music:taste": {"verdict": "rejected", "scope": "always", "at": 1.0}}}},
                      {"kind": "dna", "key": "style:from-cloud-1", "at": time.time() + 100, "value": style_row},
                      {"kind": "dna", "key": "decisions", "at": 5.0, "value": {"decisions": {}}}])
    check("newer answers and styles from the mirror are taken, an older copy is not",
          got == 2 and dna.refused("music:taste") and dna.get_style("from-cloud-1")["name"] == "From my other Mac", str(got))
    dna.reset(prefs)
    for r in dna.styles():
        dna.delete_style(r["id"])
    for r in recipes.list_all():
        recipes.delete(r["id"])


def through_api() -> None:
    import subprocess
    from cutgrammar import music as mu
    from tests.test_bed import BPM, _track
    from tests.test_projects import TMP as PTMP, wait
    from fastapi.testclient import TestClient
    from web.backend import app as backend, bed, dna, recipes

    print("through the API")
    SRCS = ["testsrc2=size=640x360:rate=30", "mandelbrot=size=640x360:rate=30", "life=size=640x360:rate=30:mold=10:ratio=0.1:seed=7",
            "smptebars=size=640x360:rate=30", "rgbtestsrc=size=640x360:rate=30", "gradients=size=640x360:rate=30:speed=0.05",
            "cellauto=size=640x360:rate=30:rule=110", "testsrc=size=640x360:rate=30"]

    def clip(path, d, src, when):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-f", "lavfi", "-i", f"anoisesrc=d={d}:c=pink:r=16000:a=0.02:seed=7",
                        "-t", str(d), "-metadata", f"creation_time={when}", "-c:v", "libx264", "-preset", "ultrafast", "-g", "15",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)
        return str(path)
    clips = [clip(PTMP / f"dna-{i}.mp4", 7 + i % 3, SRCS[i], f"2026-09-20T{8 + (16 * i) // 60:02d}:{(16 * i) % 60:02d}:00") for i in range(8)]
    d = Path(tempfile.mkdtemp(prefix="vibecut-dna-music-"))
    _track(str(d / "beat.wav"), 240.0, BPM, loud_from=24.0)
    pool = mu.LocalFolderSource(str(d)).list()
    real = bed.candidates
    bed.candidates = lambda pace, own, progress=None: (pool, "a test track")

    def make(c, **req):
        job = c.post("/api/make", json=req).json()
        for _ in range(600):
            if job["stage"] in ("done", "error"):
                break
            time.sleep(0.25)
            job = c.get(f"/api/make/{job['id']}").json()
        return job

    def shots(s):
        return [x for x in s["timeline"]["items"] if x["kind"] == "shot"]

    def board():
        return backend.SESSION.board or {}

    def made_turn(s):
        return next(t for t in reversed(s["turns"]) if t["text"] == "Made your video" and not t["undone"])

    def yes(c, tid, **more):
        return c.post("/api/dna/trait", json={"id": tid, "verdict": "approved", **more})

    try:
        with TestClient(backend.app) as c:
            r = c.post("/api/dna/trait", json={"id": "ref:nope:look", "verdict": "approved"})
            check("an unknown trait is a 404 that says so", r.status_code == 404 and "any more" in r.json()["detail"], r.text[:120])
            c.post("/api/projects", json={"name": "Style source"})
            wait(c, c.post("/api/import", json={"paths": clips[:6]}).json())
            for n, rec in enumerate(backend.CLIPS.values()):
                for sh in rec.get("shots", []):
                    sh["utility"] = False
                    # something the picture shows, so there is something true to write
                    sh["labels"] = [[("coffee", "book", "train", "park", "pizza", "museum", "beach", "dog")[n % 8], 0.9]]

            # the control: a Make as VibeCut does it by itself
            check("a first video, made the usual way", make(c, format="short", look="hype")["stage"] == "done")
            s = c.get("/api/session").json()
            usual = dna.adds(board())
            check("control: the usual Make adds words, pushes on shots, a transition and transition sounds",
                  usual["words"] > 0 and usual["moves"] > 0 and usual["transitions"] > 0 and usual["camera"],
                  json.dumps(usual))

            # a dressed edit kept as a recipe: its traits are what the style will be made of
            keys = [x["key"] for x in shots(s)]
            dressed = [{"op": "add_overlay", "kind": "caption", "text": "late breakfast", "start": 1.0}, {"op": "overlay_style", "typeface": "montserrat", "text_color": "#ffd166"},
                       {"op": "set_transition", "all": True, "kind": "dissolve", "dur": 0.4}] + \
                      [{"op": "set_shot", "shot": k, "effect": "vhs", "effect_amount": 1.0} for k in keys]
            c.post("/api/ops", json={"ops": dressed, "label": "dressed by hand"})
            loud = c.post("/api/recipes", json={"name": "Loud"}).json()["recipe"]["id"]
            # the same edit stripped bare, kept as another: no words, straight cuts, nothing on the shots
            bare = [{"op": "drop_overlay", "overlay": o["id"]} for o in board().get("overlays") or []] + \
                   [{"op": "set_transition", "all": True, "kind": "cut"}] + \
                   [{"op": "set_shot", "shot": k, "effect": None} for k in keys]
            c.post("/api/ops", json={"ops": bare, "label": "stripped bare"})
            quiet = c.post("/api/recipes", json={"name": "Quiet"}).json()["recipe"]["id"]

            page = c.get("/api/dna").json()
            texts = {t["id"]: t["text"] for g in page["groups"] for t in g["traits"]}
            check("the page lists both recipes' traits by group, in order",
                  [g["id"] for g in page["groups"]] == list(dna.GROUPS) and texts.get(f"{loud}:effect") == "VHS on every shot"
                  and texts.get(f"{quiet}:plain") == "Straight cuts, nothing added to the shots"
                  and texts.get(f"{quiet}:words", "").lower().startswith("no words"), json.dumps(texts)[:300])
            check("nothing is in a style until something is said yes to", page["styles"] == [] and c.get("/api/brief/setup").json()["styles"] == [])
            r = c.post("/api/dna/styles", json={"name": "Too early"})
            check("…the picks from last time alone are not a style to save", r.status_code == 422, r.text[:120])
            r = c.post("/api/dna/trait", json={"id": f"{loud}:effect", "verdict": "approved", "scope": "sometimes"})
            check("a scope that isn't this video or always is refused", r.status_code == 422)

            for tid in (f"{loud}:captions", f"{loud}:transitions", f"{loud}:effect"):
                r = yes(c, tid)
            c.post("/api/dna/trait", json={"id": f"{loud}:effect", "strength": 1.5})
            r = c.post("/api/dna/styles", json={"name": "Loud days"})
            loud_style = r.json().get("saved")
            check("three yeses saved under a name", r.status_code == 200 and loud_style and not r.json()["replaced"]
                  and [x["name"] for x in r.json()["styles"]][-1] == "Loud days", r.text[:160])
            # the other set: the bare recipe's words and motion; the latest yes takes the motion slot
            for tid in (f"{quiet}:words", f"{quiet}:plain"):
                yes(c, tid)
            c.post("/api/dna/trait", json={"id": f"{loud}:effect", "verdict": "clear"})
            c.post("/api/dna/trait", json={"id": f"{loud}:captions", "verdict": "clear"})
            r = c.post("/api/dna/styles", json={"name": "Quiet days"})
            quiet_style = r.json()["saved"]
            pub = next(x for x in r.json()["styles"] if x["id"] == quiet_style)
            check("a style of no words and plain cuts says so", pub["limits"] == {"words": "none", "plain": True}
                  and "no words on screen" in pub["line"] and "plain cuts, nothing added" in pub["line"], pub["line"])

            c.post("/api/projects", json={"name": "Next video"})
            wait(c, c.post("/api/import", json={"paths": clips[2:]}).json())
            for n, rec in enumerate(backend.CLIPS.values()):
                for sh in rec.get("shots", []):
                    sh["utility"] = False
                    # something the picture shows, so there is something true to write
                    sh["labels"] = [[("coffee", "book", "train", "park", "pizza", "museum", "beach", "dog")[n % 8], 0.9]]
            st = c.get("/api/brief/setup").json()
            check("both are offered in the two picks, beside what was said yes to",
                  {x["id"] for x in st["styles"]} >= {loud_style, quiet_style} and st["styles"][0]["kind"] == "current",
                  str([x["name"] for x in st["styles"]]))

            check("a Make in the named style", make(c, format="short", look="hype", dna=loud_style)["stage"] == "done")
            s = c.get("/api/session").json()
            t = made_turn(s)
            ost = board().get("overlay_style") or {}
            check("…carries its caption style, its fade between every shot and its effect, a little more of it",
                  ost.get("typeface") == "montserrat" and (board().get("picture_all") or {}).get("kind") == "dissolve"
                  and shots(s) and all(e.get("effect") == "vhs" and e.get("effect_amount") == 1.5 for e in shots(s)),
                  json.dumps({"style": ost, "all": board().get("picture_all"), "fx": [(e.get("effect"), e.get("effect_amount")) for e in shots(s)][:2]}))
            check("…in the Make turn itself, which says so", "In your style (Loud days)" in t["reply"] and not t.get("skipped")
                  and not any(x["text"] == "From your profile" for x in s["turns"]), t["reply"][-120:])
            c.post(f"/api/turns/{t['id']}/toggle")
            s = c.get("/api/session").json()
            check("one Undo takes the video and its style back",
                  not board().get("picture_all") and not any(e.get("effect") for e in shots(s)) and not (board().get("overlay_style") or {}).get("typeface"))
            check("the style picked is remembered for next time", c.get("/api/brief/setup").json()["style"] == loud_style)

            check("a Make in the quiet style, same frame, same look, same music", make(c, format="short", look="hype", dna=quiet_style)["stage"] == "done")
            c.get("/api/session")
            got = dna.adds(board())
            check("restraint: nothing was added — no words, effects, pushes, transitions, transition sounds or camera move",
                  not any(got.values()) and (board().get("music") or {}).get("track"), json.dumps(got))
            check("…while the cut, the look and the music are all there",
                  len(shots(c.get("/api/session").json())) >= 3 and board().get("look") == "hype")
            c.post(f"/api/turns/{made_turn(c.get('/api/session').json())['id']}/toggle")

            # a reel's colour said yes to for this video only, on top of the quiet answers: everything said yes to so far
            reel(RID_A, "Warm reel", 2.0, "top", 100.0, soft=False, warm=18.0)
            r = yes(c, f"ref:{RID_A}:look", scope="video")
            cur = next((x for x in c.get("/api/brief/setup").json()["styles"] if x["kind"] == "current"), None)
            check("a yes for this video joins what was said yes to", r.status_code == 200 and cur and "Colour from “Warm reel”" in cur["line"],
                  cur and cur["line"])
            check("a Make with everything said yes to", make(c, format="short", look="hype", dna="current")["stage"] == "done")
            s = c.get("/api/session").json()          # the turn lands under the lock; reading the session waits for it
            worn = board().get("style") or {}
            check("the colours from the reel, fitted to this footage, and the plain cuts from the recipe, in one borrowed style",
                  worn.get("traits") == ["transitions", "look"] and os.path.isfile((worn.get("look") or {}).get("lut", ""))
                  and worn["transitions"]["between"] == "cut" and worn.get("still") and not any(dna.adds(board()).values()),
                  json.dumps({k: worn.get(k) for k in ("name", "traits", "still")}) + " " + json.dumps(made_turn(s).get("skipped")))
            c.post(f"/api/turns/{made_turn(c.get('/api/session').json())['id']}/toggle")
            check("…and one Undo takes that back too", not board().get("style"))
            check("control: the same Make without the style", make(c, format="short", look="hype")["stage"] == "done")
            c.get("/api/session")
            plain = dna.adds(board())
            check("…adds words, moves and transitions again", plain["words"] > 0 and plain["moves"] > 0 and plain["transitions"] > 0,
                  json.dumps(plain))

            r = c.patch(f"/api/dna/styles/{quiet_style}", json={"name": "Loud days"})
            check("renaming onto another style's name is refused", r.status_code == 422, r.text[:100])
            r = c.patch(f"/api/dna/styles/{quiet_style}", json={"name": "Sunday"})
            check("rename", r.status_code == 200 and any(x["name"] == "Sunday" for x in r.json()["styles"]))
            r = c.delete(f"/api/dna/styles/{loud_style}")
            check("delete", r.status_code == 200 and not any(x["id"] == loud_style for x in r.json()["styles"])
                  and c.delete(f"/api/dna/styles/{loud_style}").status_code == 404)
            check("a deleted style is no longer the remembered pick, and a Make naming it is VibeCut as usual",
                  c.get("/api/brief/setup").json()["style"] is None and make(c, format="short", look="hype", dna=loud_style)["stage"] == "done"
                  and "In your style" not in made_turn(c.get("/api/session").json())["reply"])
            r = c.post("/api/dna/forget", json={})
            check("deleting everything needs the second yes", r.status_code == 422)
            r = c.post("/api/dna/reset")
            check("reset: the answers go, the recipes they were about stay", r.status_code == 200 and r.json()["reset"] >= 2
                  and not any(t["approved"] for g in r.json()["groups"] for t in g["traits"]) and len(recipes.list_all()) == 2)
            r = c.post("/api/dna/forget", json={"sure": True})
            check("delete everything, through the API", r.status_code == 200 and r.json()["learnt"]["picks"] == 0
                  and r.json()["learnt"]["kept"]["recipes"] == 2, json.dumps(r.json()["learnt"]))
    finally:
        bed.candidates = real
        for r in recipes.list_all():
            recipes.delete(r["id"])
        for r in dna.styles():
            dna.delete_style(r["id"])


def main() -> int:
    unit()
    through_api()
    print(f"\n{'FAILED: ' + ', '.join(failures) if failures else 'all passed'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
