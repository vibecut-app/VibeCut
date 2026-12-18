"""Saved techniques (web/backend/refintel.py): is each one kept by itself,
found in the right clips, and put on the edit as one change Undo takes back?

A made-up reference (tests/ref_films.py: a pan carried across a cut at 2.0 s,
a sharp sound on the cut at 4.0 s) and made-up clips of "hers". Each check
has a control that differs in one respect:

- a stretch marked around the matched pan is saved as movement carried
  across the cut; the same stretch of a film whose second pan goes the other
  way (control) isn't;
- two techniques from one reference are two records: each its own seconds,
  kind, reason, needs and evidence; changing or removing one leaves the other;
- the pan technique finds her two clips that pan the same way, as they are;
  a clip panning the other way comes only mirrored and ranks under them;
  still clips (control) are never offered, and with only still clips it says
  what to film instead;
- the sound technique finds her clip with a sharp sound, at its second; with
  no such clip (control) it finds nothing and says so;
- in a Remix plan the matched pair sits side by side, cut on the matched
  frames, and the plan stays its length; with nowhere to put it (control)
  the plan is untouched;
- on an edit a pair is one turn: both shots at their windows, side by side,
  with the change it asked for; Undo puts the edit back;
- a question is answered with the seconds it rests on; a question about
  meaning (control) is refused, not guessed;
- an outside provider is refused without its key, without a yes to what is
  sent, or without the price agreed; nothing is called here.

Needs ffmpeg. About 40 s.

    python tests/test_refintel.py
"""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":
    os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-refintel-")
os.environ.setdefault("VIBECUT_BED", "0")
for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "ASSEMBLYAI_API_KEY"):
    os.environ[k] = ""
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cutgrammar import deepref, media  # noqa: E402
from tests import ref_films as F  # noqa: E402
from tests.test_board import CLIPS, PROPOSALS, session  # noqa: E402
from web.backend import board as bd  # noqa: E402
from web.backend import reference, refintel as R, refproviders as P  # noqa: E402
from web.backend import select as sel  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="vibecut-refintel-films-"))
failures: list[str] = []
FIELDS = ("rid", "range", "kind", "category", "reason", "prerequisites", "motion", "composition", "audio", "timing", "narrative",
          "implementation", "confidence", "evidence")


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def learn(rid: str, title: str, path: str) -> dict:
    """A reference as the app keeps one, read closely (no words: the Mac's readers aren't needed here)."""
    d = reference.ref_dir(rid)
    d.mkdir(parents=True, exist_ok=True)
    (d / "meta.json").write_text(json.dumps({"rid": rid, "title": title, "path": path, "url": None, "duration": 6.0}))
    (d / "style.json").write_text("{}")
    tl = deepref.read(path, media.load(path), stills=d / "stills")
    tl["rid"], tl["title"] = rid, title
    tl["sheets"] = R.contact_sheets(d, tl)
    R.tl_path(rid).write_text(json.dumps(tl))
    return tl


def main() -> int:
    print("reading two references")
    tl = learn("aaaaaaaaaaa1", "Test film", F.film(TMP / "film.mp4"))
    learn("aaaaaaaaaaa2", "Control film", F.film(TMP / "control.mp4", second_px=-4.0, click_at=4.4))
    d = reference.ref_dir("aaaaaaaaaaa1")
    check("a still per shot and a contact sheet are written", len(list((d / "stills").glob("*.jpg"))) >= 4 and (d / "sheets" / tl["sheets"][0]).is_file(), str(tl["sheets"]))
    js = R.join_sheet("aaaaaaaaaaa1", 0)
    check("…and the frames either side of a join, to look at", js is not None and js.is_file())

    print("saving techniques, each by itself")
    pan = R.save("aaaaaaaaaaa1", 1.5, 2.5, "the pan never stops")
    hit = R.save("aaaaaaaaaaa1", 3.8, 4.3, "it lands on the sound")
    other = R.save("aaaaaaaaaaa2", 1.5, 2.5, "same seconds, another film")
    check("a stretch around the matched pan is movement carried across the cut", pan["kind"] == "motion_match", pan["kind"])
    check("control: the same stretch where the pans go opposite ways isn't", other["kind"] != "motion_match", other["kind"])
    check("a stretch around the sound on the cut is a cut on a sound", hit["kind"] == "sound_on_cut", hit["kind"])
    check("each record has every part the brief asks for", all(all(k in t for k in FIELDS) for t in (pan, hit)), str([k for k in FIELDS if k not in pan]))
    check("…with its own seconds and frames", pan["range"]["t0"] == 1.5 and pan["range"]["f0"] == 45 and hit["range"]["t0"] == 3.8, json.dumps([pan["range"], hit["range"]]))
    check("…its own reason, in her words", pan["reason"] == "the pan never stops" and hit["reason"] == "it lands on the sound")
    check("…what it needs from footage, and how VibeCut does it", bool(pan["prerequisites"]) and pan["implementation"]["does"] == "can" and bool(pan["implementation"]["ops"]))
    check("…and the numbers it rests on", bool(pan["evidence"]) and 0 < pan["confidence"] <= 1, str(pan["confidence"]))
    check("the pan's record says how the camera moves either side", pan["motion"]["source"]["kind"] == pan["motion"]["destination"]["kind"] == "pan right",
          json.dumps([pan["motion"]["source"].get("kind"), pan["motion"]["destination"].get("kind")]))
    check("two from one reference are two records, not one", len(R.saved("aaaaaaaaaaa1")) == 2 and pan["id"] != hit["id"] and pan["motion"] != hit["motion"])
    before = copy.deepcopy(R.get(hit["id"]))
    R.edit(pan["id"], reason="one move over two streets")
    check("changing one leaves the other as it was", R.get(hit["id"]) == before and R.get(pan["id"])["reason"] == "one move over two streets")
    R.forget(other["id"])
    check("removing one leaves the others", [t["id"] for t in R.saved()] == [pan["id"], hit["id"]])
    try:
        R.save("aaaaaaaaaaa1", 2.0, 2.05)
        short = False
    except ValueError:
        short = True
    check("a stretch too short to hold anything is refused", short)

    print("looking for them in her clips")
    hers = TMP / "hers"
    hers.mkdir()
    clips = {c["id"]: c for c in (
        F.clip(hers, "bbbbbbbbbb01", 11, px=4.0), F.clip(hers, "bbbbbbbbbb02", 12, px=4.0), F.clip(hers, "bbbbbbbbbb03", 13, px=-4.0, start=1500),
        F.clip(hers, "bbbbbbbbbb04", 14), F.clip(hers, "bbbbbbbbbb05", 15, clicks=[1.5]), F.clip(hers, "bbbbbbbbbb06", 16), F.clip(hers, "bbbbbbbbbb07", 17))}
    pan = R.get(pan["id"])
    got = R.find(pan, clips, stills=False)
    c = got["candidates"]
    same = {"bbbbbbbbbb01", "bbbbbbbbbb02"}
    check("the two clips panning the same way come first", bool(c) and {c[0]["source"]["clip"], c[0]["destination"]["clip"]} == same,
          str([(x["source"]["clip"][-2:], x["destination"]["clip"][-2:], x["score"]) for x in c]))
    check("…as they are, nothing to change", bool(c) and c[0]["transforms"] == [] and c[0]["feasibility"] == "ready", str(c[0]["transforms"]) if c else "")
    left = [x for x in c if "bbbbbbbbbb03" in (x["source"]["clip"], x["destination"]["clip"])]
    check("a clip panning the other way is offered only mirrored, and under them", bool(left) and all(any("mirror" in t["what"] for t in x["transforms"]) for x in left)
          and all(x["score"] < c[0]["score"] for x in left), str([(x["score"], [t["what"] for t in x["transforms"]]) for x in left]))
    still = {"bbbbbbbbbb04", "bbbbbbbbbb05", "bbbbbbbbbb06", "bbbbbbbbbb07"}
    check("control: a still clip is never offered for a move", not any({x["source"]["clip"], x["destination"]["clip"]} & still for x in c))
    ok = all(0 <= x["source"]["window"][0] < x["source"]["window"][1] <= 3.01 and abs(x["source"]["window"][1] - x["source"]["t"]) < 1e-6
             and abs(x["destination"]["window"][0] - x["destination"]["t"]) < 1e-6 and x["destination"]["window"][1] <= 3.01
             and x["why"] and 0 <= x["confidence"] <= 1 and x["rank"] == k + 1 for k, x in enumerate(c))
    check("every pair has its seconds, its reason, its rank and how sure", ok)
    none = R.find(pan, {k: v for k, v in clips.items() if k in still}, stills=False)
    check("control: with only still clips there is nowhere, and it says what to film", none["candidates"] == [] and bool(none["fallback"]), str(none["fallback"]))

    hit = R.get(hit["id"])
    got = R.find(hit, clips, stills=False)
    c = got["candidates"]
    check("the sound technique finds her clip with a sharp sound", bool(c) and c[0]["destination"]["clip"] == "bbbbbbbbbb05", str([(x["destination"]["clip"][-2:], x["destination"]["t"]) for x in c]))
    check("…cut a frame before its second", bool(c) and 1.38 <= c[0]["destination"]["t"] <= 1.52, str(c[0]["destination"]["t"]) if c else "")
    check("…with that sound turned up", bool(c) and any((t.get("op") or {}).get("gain") for t in c[0]["transforms"]))
    check("…and no clip without one", all(x["destination"]["clip"] == "bbbbbbbbbb05" for x in c), str([x["destination"]["clip"][-2:] for x in c]))
    none = R.find(hit, {k: v for k, v in clips.items() if k != "bbbbbbbbbb05"}, stills=False)
    check("control: with no sharp sound anywhere it finds nothing and says so", none["candidates"] == [] and bool(none["fallback"]), str(len(none["candidates"])))

    print("in a Remix plan")
    cat = bd.Catalog.from_clips(list(clips.values()))
    sh = {s.clip_id: s for s in cat.shots.values()}

    def plan_of() -> sel.Plan:
        return sel.Plan(hook=[], titles=[""], sessions=[[sel.Pick(sh[k], "filler", 0.5, 2.5, 0.3 + 0.1 * n, "plan") for n, k in
                                                         enumerate(("bbbbbbbbbb04", "bbbbbbbbbb06", "bbbbbbbbbb07"))]])
    plan = plan_of()
    was = plan.duration
    placed = R.weave(plan, clips, [pan], cat, say=lambda *_: None)
    row = plan.sessions[0]
    idx = [k for k, p in enumerate(row) if p.fixed]
    check("the pair is in the plan, side by side", len(idx) == 2 and idx[1] == idx[0] + 1 and {row[idx[0]].shot.clip_id, row[idx[1]].shot.clip_id} == same,
          str([(p.shot.clip_id[-2:], p.fixed) for p in row]))
    if len(idx) == 2:
        a, b = row[idx[0]], row[idx[1]]
        w = placed[0]["windows"]
        check("…cut on the matched frames, which the beat fit may not move", a.hold == "out" and b.hold == "in" and a.end == w[0][1] and b.start == w[1][0], f"{a.end} {b.start} {w}")
    check("the plan is as long as it was, give or take half a second", plan.duration <= was + 0.5, f"{was:.2f} -> {plan.duration:.2f}")
    check("…and says which technique went where", placed[0].get("technique") == pan["id"] and not placed[0].get("nowhere"))
    plan2 = plan_of()
    placed2 = R.weave(plan2, {k: v for k, v in clips.items() if k in still}, [pan], cat, say=lambda *_: None)
    check("control: nowhere to put it, the plan is untouched and it says so", placed2[0].get("nowhere") is True and bool(placed2[0]["fallback"])
          and [(p.shot.id, p.start, p.end) for p in plan2.picks] == [(p.shot.id, p.start, p.end) for p in plan_of().picks])
    two = R.weave(plan_of(), clips, [pan, hit], cat, say=lambda *_: None)
    used = [x for t in two if not t.get("nowhere") for x in (t["source"], t["destination"])]
    check("two techniques in one plan never share a shot", len(two) == 2 and len(used) == len(set(used)), str(used))

    print("onto an edit, as one change")
    s, bcat = session()
    mk = lambda _d: PROPOSALS  # noqa: E731
    start = copy.deepcopy(s.board)
    cand = {"source": {"clip": "market000001", "name": "market000001.MOV", "t": 5.0, "window": (3.8, 5.0)},
            "destination": {"clip": "spare0000001", "name": "spare0000001.MOV", "t": 2.0, "window": (2.0, 3.2)},
            "transforms": [{"what": "play the second shot at 1.50x", "op": {"speed": 1.5}, "on": "destination"}], "why": "test"}
    ops, _notes = R.ops_for(pan, cand, s.board, bcat)
    n = len(s.turns)
    t = s.add({"kind": "direct", "text": "Technique: test", "ops": ops}, bcat, mk)
    flat = [e for b in s.board["beats"] for e in b["shots"]]
    k = next((i for i, e in enumerate(flat) if e["id"] == "market000001:0"), None)
    check("nothing was skipped", not t.skipped, str(t.skipped))
    check("the first shot now ends on the matched frame", k is not None and flat[k]["start"] == 3.8 and flat[k]["end"] == 5.0, json.dumps(flat[k]) if k is not None else "")
    check("the second is right after it, from its matched frame", k is not None and flat[k + 1]["id"] == "spare0000001:0" and flat[k + 1]["start"] == 2.0 and flat[k + 1]["end"] == 3.2,
          json.dumps(flat[k + 1]) if k is not None else "")
    check("…with the change the pair asked for", k is not None and flat[k + 1].get("speed") == 1.5)
    check("it is one turn", len(s.turns) == n + 1)
    s.toggle(t.id, bcat, mk)
    check("Undo puts the edit back as it was", s.board == start)
    check("control: the clips it didn't name were left alone", all(e in [x for b in start["beats"] for x in b["shots"]] for e in flat if e["id"].split(":")[0] not in ("market000001", "spare0000001")))
    try:
        R.ops_for(pan, {**cand, "destination": {**cand["destination"], "clip": "gone00000001"}}, s.board, bcat)
        gone = False
    except ValueError:
        gone = True
    check("a clip that has left the footage is refused, not guessed", gone)

    print("questions about the reference")
    a = R.ask(tl, "how many cuts are there?")
    check("a count comes from the timeline", "4 shots" in a["answer"] and "3" in a["answer"] and a["from"] == "measurements", a["answer"])
    a = R.ask(tl, "where are the match cuts?")
    check("an answer names the seconds it rests on", any(abs(c["t0"] - 2.0) <= 0.6 for c in a["cites"]) and all(0 <= c["t0"] <= c["t1"] <= 6.5 for c in a["cites"]), json.dumps(a["cites"]))
    a = R.ask(tl, "why is it so sad?")
    check("control: a question about meaning is refused, with nothing cited", a["from"] == "nothing" and a["cites"] == [], a["answer"][:60])

    print("outside providers stay off until asked")
    check("neither is set up or on here", not any(p["configured"] or p["on"] for p in P.status()) and all(p["sends"] for p in P.status()))

    def refused(**kw) -> str | None:
        try:
            P._gate("gemini", tl=tl, **kw)
        except P.Refused as e:
            return str(e)
        return None
    check("no key: refused", "isn't set up" in (refused(consent=True, agreed_usd=9.0) or ""))
    os.environ["GEMINI_API_KEY"] = "test-not-a-key"
    est = P.estimate("gemini", tl)["usd"]
    check("a key but no yes to what is sent: refused", "say yes" in (refused(consent=False, agreed_usd=9.0) or ""))
    check("a yes but the price not agreed: refused", "agree" in (refused(consent=True, agreed_usd=None) or "") and (est <= 0 or "agree" in (refused(consent=True, agreed_usd=est / 2) or "")))
    check("control: key, yes and price together pass the gate", refused(consent=True, agreed_usd=est + 0.01) is None)
    os.environ["VIBECUT_REF_PROVIDERS"] = "0"
    check("switched off for the machine: refused whatever was agreed", refused(consent=True, agreed_usd=9.0) is not None)
    os.environ["GEMINI_API_KEY"] = ""
    os.environ.pop("VIBECUT_REF_PROVIDERS", None)

    print(f"\n{len(failures)} failed" if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
