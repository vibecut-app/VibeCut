"""The AI editor: the model that makes the cutting decisions, on real seconds
(web/backend/editorial.py, prompts/editor.md).

No network: OpenAI's reply is played by a stand-in. Each check is a pair that
differs in one respect. Unit: the instructions are the creator's text word
for word; the sheet says what was measured at which second (a voice at 3-6 s
is on the sheet at 3-6 s, a silent clip says room sound), offers the whole
clip with the rough cut as a hint, and carries the words said only where
they were heard; an answer's seconds stand exactly when they are in the
file, and are held or taken out when they are not (past the end, a clip that
wasn't given, the same seconds twice), each counted; two moments from one
take both stay, the second under its own key; a cut inside a word moves to
the word's edge and one in a pause doesn't; a caption quoting words that
were said stays and one quoting words that weren't comes off; a sound is
carried between two shots of one stop and refused between two stops; the
beat moves an out point that is nearly on it and leaves the rest. Through
the API: the estimate says how many frames would be sent, Make with the
stand-in lands the editor's own seconds on the board, says what it checked,
and keeps the report with the project.

    python tests/test_editorial.py
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

if __name__ == "__main__":   # the indexer's worker processes re-run this file: they keep this cache
    os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-editorial-")
os.environ["VIBECUT_EXPORTS"] = os.path.join(os.environ["VIBECUT_CACHE"], "out")
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
os.environ.setdefault("VIBECUT_BED", "0")
os.environ["VIBECUT_REMIX_JUDGE"] = "0"
os.environ["VIBECUT_EDITOR_HEAR"] = "0"      # never start the recogniser from a test
os.environ.pop("VIBECUT_EDITOR", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def rec(i: int, dur: float, minutes: int, voice=(), laugh=(), faces=(), moving=(), hist_at: int = 0) -> dict:
    """A clip record as the index keeps it: `voice`, `laugh`, `faces`,
    `moving` are (from, to) seconds where that was measured."""
    n = int(dur)

    def per(spans, on, off=0.0):
        return [on if any(a <= k < b for a, b in spans) else off for k in range(n)]
    h = [0.0] * 64
    h[hist_at % 64] = 1.0
    return {"id": f"c{i}", "name": f"IMG_{i}.mov", "duration": dur, "path": "",
            "capture_time": (datetime(2026, 10, 14, 9) + timedelta(minutes=minutes)).isoformat(),
            "gps": None,
            "shots": [{"index": 0, "start": 0.0, "end": dur, "thumb": "shot000.jpg", "best_t": dur / 2, "quality": 0.7,
                       "parts": {"contrast": 0.3}, "hist": h, "activity": 12.0, "labels": [["food", 0.8]]}],
            "signals": {"duration": dur, "quality": [0.7] * n, "sharpness": [0.5] * n, "luma": [0.5] * n,
                        "contrast": [0.3] * n, "motion": per(moving, 20.0, 1.0), "subject": [0.2] * n,
                        "edge": [0.0] * n, "speech": per(voice, 1.0), "voiced": [list(v) for v in voice], "thumb": [0.5] * 144},
            "faces": [[1.0, 0.0, 1.0, 1.0] if any(a <= k < b for a, b in faces) else [0.0, 0.0, 0.0, -1.0] for k in range(n)],
            "sound": {"voice": per(voice, 0.9), "laughter": per(laugh, 0.8), "singing": [0.0] * n, "music": [0.0] * n}}


def shoot() -> dict[str, dict]:
    """Six clips over a day. c1 has someone talking to the lens at 3-7 s and
    laughing at 6-7 s; c2 is silent and still; c1 and c2 are one stop, c3 on
    are others (more than twenty minutes on)."""
    out = [rec(1, 12.0, 0, voice=[(3, 7)], laugh=[(6, 7)], faces=[(2, 9)], moving=[(2, 9)], hist_at=1),
           rec(2, 8.0, 2, hist_at=9), rec(3, 20.0, 60, moving=[(0, 20)], hist_at=17),
           rec(4, 6.0, 120, hist_at=25), rec(5, 9.0, 180, hist_at=33), rec(6, 7.0, 240, hist_at=41)]
    return {r["id"]: r for r in out}


def words_of(_rec: dict, _loc: str) -> list[dict]:
    """What the recogniser would hand back for c1: one line, 3.2-6.4 s."""
    ws = [("oh", 3.2, 3.5), ("my", 3.5, 3.8), ("god", 3.8, 4.3), ("this", 4.9, 5.2), ("is", 5.2, 5.4),
          ("so", 5.4, 5.8), ("good", 5.8, 6.4)]
    return [{"text": "oh my god this is so good", "start": 3.2, "end": 6.4,
             "words": [{"t": t, "s": s, "e": e, "c": 0.9} for t, s, e in ws], "segs": []}]


def shot(clip: int, a: float, b: float, **kw) -> dict:
    return {"clip": clip, "in": a, "out": b, "why": kw.get("why", "it moves"), "sound": kw.get("sound", "under"),
            "join": kw.get("join", "auto"), "caption": kw.get("caption", ""), "said": kw.get("said", False)}


def answer(*seqs: list[dict], titles: list[str] | None = None) -> dict:
    return {"video_title": "A day out", "music": "calm", "opening": "the laugh", "ending": "the street, held",
            "removed": "a second coffee shot",
            "sequences": [{"name": f"Part {i + 1}", "idea": "what happens", "title": (titles or [""] * len(seqs))[i],
                           "subtitle": "slow start" if (titles or [""] * len(seqs))[i] else "", "clock": False, "shots": s}
                          for i, s in enumerate(seqs)]}


def reply(ans: dict, prompt=30000, out=4000) -> dict:
    return {"model": "gpt-6.1-sol", "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(ans)}}],
            "usage": {"prompt_tokens": prompt, "completion_tokens": out}}


def unit() -> None:
    from web.backend import editorial as ed, ink, remix, select as sel, story

    print("the instructions")
    hers = ed.PROMPT.read_text().strip()
    sysm = ed.system("She makes quiet day vlogs.")
    check("her text comes first, word for word", sysm.startswith(hers) and hers.startswith("You are a creative director"))
    check("then what the sheet is and what is checked, then how lines sound, then the creator",
          sysm.index("WHAT YOU ARE GIVEN") > len(hers) and sysm.index("WHAT IS CHECKED AFTER YOU") < sysm.index(story.VOICE[:40])
          and sysm.rstrip().endswith("She makes quiet day vlogs."))
    check("the paperwork says nothing about what to like", "payoff" not in ed.CONTRACT and "setup" not in ed.CONTRACT)

    print("the sheet: what was measured, at the second it was measured")
    clips = shoot()
    cut = (set(), {"c1:0": (4.0, 8.0)})
    ed.TRANSCRIBE = words_of
    items, hidden = ed.offered(clips, cut)
    ed.hear(items, "a day")
    by = {o.rec["id"]: o for o in items}
    talk, quiet = ed.describe(by["c1"]), ed.describe(by["c2"])
    check("clips are numbered in filming order, each whole", [o.n for o in items] == [1, 2, 3, 4, 5, 6] and not hidden
          and by["c1"].duration == 12.0 and "12.0 s long" in talk)
    check("the rough cut's window is a hint, not what is offered", "rough cut keeps 4.0-8.0 s" in talk and "rough cut" not in quiet, talk)
    check("a voice at 3-7 s and a laugh at 6-7 s are on the sheet at those seconds",
          "3-6 s a voice" in talk and "6-7 s a voice, laughter" in talk, talk.split("sound: ")[1].split("\n")[0])
    check("the same line for a silent clip says room sound all through", "sound: 0-8 s room sound" in quiet, quiet)
    check("who is in frame, and when: one person at the lens 2-9 s, nobody before",
          "0-2 s still (1), nobody in frame" in talk and "2-9 s moving (20), 1 person looking at the lens" in talk, talk)
    check("the words said, with their seconds, only where a voice was heard",
          'said 3.2-6.4 s: "oh my god this is so good"' in talk and "said" not in quiet and by["c2"].said is None)
    check("two clips of one stop share it, an hour later is another", by["c1"].stop == by["c2"].stop != by["c3"].stop)
    parts = ed.content(items, "tall", 40.0, "a day out", ["ok one more coffee"], 0)
    check("the head gives the target and the limit, and her own lines", "about 40 s; the limit is 60 s" in parts[0]["text"]
          and "ok one more coffee" in parts[0]["text"])
    big = {f"c{i}": rec(i, 30.0, i * 30, hist_at=i) for i in range(1, 121)}
    many, left = ed.offered(big, None)
    check("a shoot too big for the sheet shows 60 clips, says how many it left off, and stays inside the frame budget",
          len(many) == ed.MAX_CLIPS and left == 60 and sum(o.want_frames for o in many) <= ed.MAX_FRAMES,
          f"{len(many)} clips, {left} left, {sum(o.want_frames for o in many)} frames")
    small_usd, big_usd = ed.estimate(items, model="gpt-6.1-sol"), ed.estimate(many, model="gpt-6.1-sol")
    check("the price is worked out from the sheet: more clips cost more, and a day's shoot is cents",
          0.02 < small_usd < big_usd < 0.6, f"${small_usd:.3f} vs ${big_usd:.3f}")

    print("the answer: seconds that are in the file stand exactly")
    plan, chapters, title, rep = ed.plan_from(answer([shot(1, 6.5, 7.6, sound="up"), shot(2, 1.0, 3.5)], [shot(3, 14.2, 15.0)]),
                                              items, "tall", 40.0)
    got = [(p.shot.id, p.start, p.end) for p in plan.picks]
    check("each shot keeps the in and out it was given", got == [("c1:0", 6.5, 7.6), ("c2:0", 1.0, 3.5), ("c3:0", 14.2, 15.0)], str(got))
    check("a moment outside the rough cut's window can be used (it kept 4-8 s of c1; c3's 14.2 s is past its middle)",
          all(p.fixed for p in plan.picks) and rep["invented"] == rep["held"] == rep["unknown"] == 0)
    check("nothing to correct: the report says every second is in the files", "Every second it named is in your files" in ed.say({**rep, "frames": 9}))

    print("the answer: seconds that aren't there")
    bad = answer([shot(1, 6.5, 7.6), shot(2, 6.0, 11.0), shot(4, 9.0, 10.0), shot(9, 1.0, 2.0), shot(5, 3.0, 2.0)],
                 [shot(3, 14.2, 15.0)])
    plan2, _, _, rep2 = ed.plan_from(bad, items, "tall", 40.0)
    got2 = {p.shot.id: (p.start, p.end) for p in plan2.picks}
    check("a shot running past the end of an 8 s clip is held to 8 s", got2.get("c2:0") == (6.0, 8.0) and rep2["held"] == 1, str(got2))
    check("seconds past the end of a 6 s clip, and an out before its in, are taken out", "c4:0" not in got2 and "c5:0" not in got2
          and rep2["invented"] == 2, str(rep2["invented"]))
    check("a clip that was never given is taken out", rep2["unknown"] == 1)
    said = ed.say({**rep2, "frames": 9})
    check("and the creator is told each kind", "2 shots named seconds that were never filmed" in said
          and "one shot ran past what was filmed" in said and "one shot named a clip it wasn't given" in said, said)

    print("one take, more than one moment")
    twice = answer([shot(3, 2.0, 3.0), shot(3, 14.2, 15.0), shot(3, 2.5, 3.5)])
    plan3, _, _, rep3 = ed.plan_from(twice, items, "tall", 40.0)
    ids = [p.shot.id for p in plan3.picks]
    check("two different moments of one clip both stay; the same seconds again are taken out", ids == ["c3:0", "c3:0~e1"]
          and rep3["repeat"] == 1, f"{ids}, repeat {rep3['repeat']}")
    from web.backend import make
    board = remix.board_of(plan3, make.fingerprint("tall", "balanced", 40.0, None, None), "v")
    sh = board["beats"][0]["shots"]
    check("on the board the second is the same shot under its own key",
          [(s["id"], s.get("key")) for s in sh] == [("c3:0", None), ("c3:0", "c3:0~e1")] and sh[1]["start"] == 14.2, json.dumps(sh))
    alike = dict(clips)
    alike["c7"] = rec(7, 8.0, 3, hist_at=9)          # the same picture as c2, a minute later
    frames = np.random.default_rng(3).integers(0, 255, (2, 1, 18, 32, 3), dtype=np.uint8)
    for cid, g in (("c2", frames[0]), ("c7", frames[0]), ("c4", frames[1])):
        ink._mem[cid] = g                            # what is where in the frame (lookalike.py)
        alike[cid] = {**alike[cid], "samples": {"times": [1.0], "files": ["0000.jpg"]}}
    its, _ = ed.offered(alike, None)
    seven = next(o for o in its if o.rec["id"] == "c7")
    _, _, _, rep_a = ed.plan_from(answer([shot(2, 1.0, 3.0), shot(seven.n, 1.0, 3.0)]), its, "tall", 40.0)
    _, _, _, rep_b = ed.plan_from(answer([shot(2, 1.0, 3.0), shot(4, 1.0, 3.0)]), its, "tall", 40.0)
    check("the sheet says which clips look alike; the same picture twice is taken out, a different one is not",
          f"looks like C{by['c2'].n}" in ed.describe(seven) and rep_a["alike"] == 1 and rep_b["alike"] == 0)

    print("words: a cut never lands inside one, a quote must have been said")
    inside = ed.plan_from(answer([shot(1, 4.0, 5.6, sound="up")]), items, "tall", 40.0)
    pause = ed.plan_from(answer([shot(1, 4.5, 6.6, sound="up")]), items, "tall", 40.0)
    p_in, p_pause = inside[0].picks[0], pause[0].picks[0]
    check("a cut inside 'god' (3.8-4.3) and inside 'so' (5.4-5.8) moves to those words' edges",
          (p_in.start, p_in.end) == (3.8, 5.8) and inside[3]["off_word"] == 1, f"{p_in.start}-{p_in.end}")
    check("a cut in the pause (4.5 s) and after the last word (6.6 s) stays where it was put",
          (p_pause.start, p_pause.end) == (4.5, 6.6) and pause[3]["off_word"] == 0, f"{p_pause.start}-{p_pause.end}")
    q = lambda cap, said_: ed.plan_from(answer([shot(2, 1.0, 3.0), shot(1, 4.9, 6.4, caption=cap, said=said_)]), items, "tall", 40.0)  # noqa: E731
    yes, no, thought = q("this is so good", True), q("i love you so much", True), q("i love you so much", False)
    cap = lambda r: [c["text"] for c in r[1][0]["captions"]]  # noqa: E731
    check("a caption quoting what was said in those seconds stays", cap(yes) == ["this is so good"] and yes[3]["unsaid"] == 0)
    check("the same caption with words nobody said comes off, and is counted", cap(no) == [] and no[3]["unsaid"] == 1)
    check("as the creator's own thought (not a quote) it stays", cap(thought) == ["i love you so much"] and thought[3]["unsaid"] == 0)
    quiet_quote = ed.plan_from(answer([shot(1, 4.9, 6.4), shot(2, 1.0, 3.0, caption="so good", said=True)]), items, "tall", 40.0)
    check("a quote on a clip whose words were never read comes off", cap(quiet_quote) == [] and quiet_quote[3]["unsaid"] == 1)

    print("sound")
    j = ed.plan_from(answer([shot(1, 5.9, 7.1, sound="up"), shot(2, 1.0, 3.0, join="lead"), shot(3, 2.0, 4.0, join="trail", sound="mute"),
                             shot(4, 1.0, 2.0, join="hard")]), items, "tall", 40.0)[3]
    check("a sound led in between two shots of one stop is carried", ("c1:0", "carry_in") in j["joins"])
    check("the same between two different stops is refused, and counted", not any(k == "c2:0" for k, _ in j["joins"]) and j["joins_refused"] == 1)
    check("a hard cut may go anywhere", ("c3:0", "cut") in j["joins"])
    ops = ed.extra_ops(j)
    check("a shot kept for its sound is heard, a muted one is silenced on the board",
          j["heard"] == ["c1:0"] and {"op": "set_shot", "shot": "c3:0", "mute": True} in ops
          and {"op": "set_join", "shot": "c1:0", "sound": "carry_in"} in ops, json.dumps(ops))

    print("titles")
    plan_t, ch_t, _, _ = ed.plan_from(answer([shot(1, 5.9, 7.1), shot(2, 1.0, 4.0, caption="ok one more coffee")],
                                             [shot(3, 2.0, 5.0, caption="finally outside"), shot(4, 1.0, 4.0)],
                                             titles=["Coffee Run", ""]), items, "tall", 40.0)
    hs = story.heading_ops(plan_t, ch_t)
    heads = [o for o in hs if o["kind"] == "heading"]
    caps = [o for o in hs if o["kind"] == "caption"]
    check("a sequence with a title gets it; one without gets none (no generic title sequence)",
          [(h["text"], h["beat"]) for h in heads] == [("Coffee Run", "r1")], json.dumps(heads))
    check("with no title up, a caption may sit on the sequence's first shot",
          {"finally outside", "ok one more coffee"} == {c["text"] for c in caps}, json.dumps(caps))
    check("the timeline's part names are the working names", plan_t.titles == ["Part 1", "Part 2"])
    try:
        ed.plan_from(answer([shot(9, 1, 2)]), items, "tall", 40.0)
        check("an answer with nothing that is in the files is refused", False)
    except story.StoryError:
        check("an answer with nothing that is in the files is refused", True)

    print("the beat")
    near, far = ed.plan_from(answer([shot(3, 2.0, 3.45), shot(5, 1.0, 2.2)]), items, "tall", 40.0)[0].picks
    free = sel.Pick(by["c4"].shots[0], "filler", 1.0, 2.2, 0.5, "")
    ed.nudge(near, 0.5)
    ed.nudge(far, 0.5)
    check("an out point 0.05 s off the half-beat lands on it; one 0.2 s off stays", (near.start, near.end) == (2.0, 3.5)
          and (far.start, far.end) == (1.0, 2.2), f"{near.end}, {far.end}")
    p_fixed = ed.plan_from(answer([shot(3, 14.2, 15.0)]), items, "tall", 40.0)[0]
    p_fixed.sessions[0].append(free)
    remix.quantise(p_fixed, clips, 0.5)
    check("the beat fit keeps the editor's in point and moves its out three frames at most; a rule's pick is re-cut (the control)",
          p_fixed.picks[0].start == 14.2 and abs(p_fixed.picks[0].end - 15.0) <= ed.BEAT_NUDGE_S
          and free.start != 1.0 and abs(free.duration / 0.25 - round(free.duration / 0.25)) < 1e-6,
          f"{p_fixed.picks[0].start}-{p_fixed.picks[0].end}; rule {free.start}-{free.end}")
    ed.TRANSCRIBE = None


def api() -> None:
    from cutgrammar import music as mu
    from fastapi.testclient import TestClient
    from tests.test_bed import BPM, _track
    from tests.test_projects import TMP as PTMP, clip, wait
    from web.backend import app as backend, bed, editorial as ed, oai, select as sel

    print("through the API, with a stand-in for OpenAI")
    # the synthetic clips are one ball on one flat colour each: to the look-alike check they are
    # the same picture (it is tested on its own above), so it is stood down for this walk
    real_same = sel.same_view
    sel.same_view = lambda a, b: False
    cols = ["0xff8a1e", "0x1ec8ff", "0xd0ff1e", "0xff1e8a", "0x1effa0", "0xffe01e", "0x8a1eff", "0xff4d1e"]
    bgs = ["0x2a3440", "0x203028", "0x302028", "0x282030", "0x203030", "0x303020", "0x202838", "0x382820"]
    xs = ["'325+40*sin(t)'", "'120+30*t'", "'200+20*sin(2*t)'", "'60+50*t'", "'400-30*t'", "'250+60*sin(t/2)'", "'90+25*t'", "'300-40*sin(t)'"]
    clips = [clip(PTMP / f"ed-{i}.mp4", 8 + i % 3, cols[i], bgs[i], xs[i], f"2026-09-20T{8 + (40 * i) // 60:02d}:{(40 * i) % 60:02d}:00") for i in range(8)]
    d = Path(tempfile.mkdtemp(prefix="vibecut-editorial-music-"))
    _track(str(d / "beat.wav"), 240.0, BPM, loud_from=24.0)
    pool = mu.LocalFolderSource(str(d)).list()
    real_cand, real_post = bed.candidates, oai._post
    bed.candidates = lambda pace, own, progress=None: (pool, "a test track")
    cuts, looks, named = [], [], {}

    def fake(url, body, headers):
        if body["response_format"]["json_schema"]["name"] == "edit_check":
            looks.append(body)
            return reply({"summary": "It holds up.", "issues": [], "fixes": []}, prompt=6000, out=2000)
        cuts.append(body)
        text = [p["text"] for p in body["messages"][1]["content"] if p["type"] == "text"]
        durs = {int(m.group(1)): float(m.group(2)) for t in text for m in [re.match(r"CLIP C(\d+) · .*? · ([\d.]+) s long", t)] if m}
        n = sorted(durs)
        # the cut: two moments from the first clip, one from each of the next four, and one invented
        # (seconds past the end of the last clip)
        seq1 = [shot(n[0], 1.3, 2.9, why="the ball turns"), shot(n[1], 2.1, 4.4), shot(n[0], 5.2, 6.0, why="again, later")]
        seq2 = [shot(n[2], 0.7, 3.1), shot(n[3], 3.3, 5.0, caption="finally outside"), shot(n[4], 1.0, 4.2),
                shot(n[-1], durs[n[-1]] + 5.0, durs[n[-1]] + 7.0)]
        named.update({"shots": seq1 + seq2[:-1], "durs": durs})
        return reply(answer(seq1, seq2, titles=["", "Out"]))
    oai._post = fake
    os.environ["OPENAI_API_KEY"] = "sk-test"

    def make(c, fmt="tall", ai_ok=None):
        job = c.post("/api/make", json={"format": fmt, "look": "cozy", "ai_ok": ai_ok}).json()
        for _ in range(600):
            if job["stage"] in ("done", "error"):
                break
            time.sleep(0.25)
            job = c.get(f"/api/make/{job['id']}").json()
        return job

    try:
        with TestClient(backend.app) as c:
            c.post("/api/projects", json={"name": "Editor"})
            wait(c, c.post("/api/import", json={"paths": clips}).json())
            for r in backend.CLIPS.values():
                for sh in r.get("shots", []):
                    sh["utility"] = False
            c.post("/api/ai", json={"on": True})
            est = c.get("/api/make/estimate").json()
            check("before anything is sent: the price, the clips and how many frames would go",
                  est["on"] and est["moments"] == 8 and est["frames"] >= 8 and 0 < est["dollars"] < 0.4 and not cuts, json.dumps(est))
            job = make(c)
            check("its price not agreed: nothing is sent", job["stage"] == "done" and not cuts and not looks, job.get("error") or "")
            c.post("/api/undo")
            job = make(c, ai_ok=est["dollars"])
            check("agreed: one cut, then one look at it", job["stage"] == "done" and len(cuts) == 1 and len(looks) == 1,
                  job.get("error") or f"{len(cuts)} cuts, {len(looks)} looks")
            body = cuts[0]
            check("the model was given her instructions, word for word, as its system prompt",
                  body["messages"][0]["content"].startswith(ed.PROMPT.read_text().strip())
                  and body["response_format"]["json_schema"]["name"] == "editor_cut")
            parts = body["messages"][1]["content"]
            labels = [p["text"] for p in parts if p["type"] == "text" and re.fullmatch(r"C\d+ @ [\d.]+ s", p["text"])]
            imgs = [p for p in parts if p["type"] == "image_url"]
            check("the sheet carries real frames of the clips, each labelled with its clip and second",
                  len(imgs) == len(labels) == est["frames"] and imgs[0]["image_url"]["detail"] == "low", f"{len(imgs)} frames, {len(labels)} labels")
            sheet = "\n".join(p["text"] for p in parts if p["type"] == "text")
            check("and each clip's picture and sound readings by the second", sheet.count("picture: 0-") == 8 and sheet.count("sound: ") == 8)
            s = c.get("/api/session").json()
            on_board = [(sh["id"], sh.get("key"), sh["start"], sh["end"]) for b in s["board"]["beats"] for sh in b["shots"]]
            want = named["shots"]
            check("the board is the editor's cut: as many shots, in its order", len(on_board) == len(want), f"{len(on_board)} vs {len(want)}")
            exact = all(abs(got[2] - w["in"]) < 1e-3 and abs(got[3] - w["out"]) <= ed.BEAT_NUDGE_S + 1e-3 for got, w in zip(on_board, want))
            check("every shot starts on the second it named and ends within three frames of where it said",
                  exact, str([(round(g[2], 2), round(g[3], 2)) for g in on_board]))
            first = on_board[0][0]
            check("the clip it used twice is on the board twice, under two keys",
                  on_board[2][0] == first and on_board[2][1] and on_board[2][1] != first and on_board[2][1].startswith(first + "~e"),
                  str(on_board[2]))
            check("the invented shot is not on the board", all(sh[3] <= max(named["durs"].values()) + 1e-3 for sh in on_board))
            said = json.dumps(s)
            check("the reply says what it read and what was checked against the files",
                  "cut it as 2 sequences (cost $" in said and "one shot named seconds that were never filmed and was left out" in said
                  and "read 8 clips second by second" in said)
            check("nothing about the beat is claimed that the cut doesn't do", "every cut sits on its beat" not in said
                  and "speeds into the drop" not in said)
            items = s["overlays"]["items"]
            check("its one title and its one caption are on screen, and no title on the sequence that asked for none",
                  [o["text"] for o in items if o["kind"] == "heading"] == ["Out"]
                  and [o["text"] for o in items if o["kind"] == "caption"] == ["finally outside"], json.dumps([(o["kind"], o["text"]) for o in items]))
            titles = [b["title"] for b in s["board"]["beats"]]
            check("the parts carry the sequences' working names, with no Hook part made up", titles == ["Part 1", "Part 2"], str(titles))
            turns = [(t["kind"], t["text"]) for t in s["turns"] if not t["undone"]]
            check("no smoothing turn moved its cuts afterwards", ("direct", "Smoother cuts") not in turns, str(turns[-4:]))
            ev = next(e for e in reversed(backend.PROJECT["p"].events) if e["kind"] == "make")
            rep = (ev.get("ai") or {}).get("editor") or {}
            check("the report is kept with the project: what was read, each shot's seconds and reason, what was corrected",
                  rep.get("clips") == 8 and rep.get("invented") == 1 and rep.get("shots") == len(want)
                  and rep["why"][0]["why"] == "the ball turns" and ev["ai"]["cost"] > 0, json.dumps(rep)[:240])
            tl = c.get("/api/timeline").json() if c.get("/api/timeline").status_code == 200 else None
            if tl is not None:
                check("the timeline lays the cut out end to end", abs(tl["duration"] - sum(g[3] - g[2] for g in on_board)) < 0.05, str(tl.get("duration")))
            c.post("/api/undo")
            oai._post = lambda url, body, headers: reply(answer([shot(99, 1.0, 2.0)]))
            job = make(c, ai_ok=est["dollars"])
            s = c.get("/api/session").json()
            check("an answer with nothing real in it falls back to the rules' edit, and says so",
                  job["stage"] == "done" and "story plan didn't work" in json.dumps(s), job.get("error") or "")
    finally:
        bed.candidates, oai._post, sel.same_view = real_cand, real_post, real_same
        os.environ["OPENAI_API_KEY"] = ""
        oai.switch(False)


def main() -> int:
    unit()
    api()
    print(f"\n{len(failures)} failed" if failures else "\nall passed")
    for f in failures:
        print("  -", f)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
