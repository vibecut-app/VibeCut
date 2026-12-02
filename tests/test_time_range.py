"""A stretch of time: does a change said about 0:14-0:20 land on exactly those seconds?

The creator drags a stretch on the timeline and then says (AI Edit) or picks
(Speed, an effect, a caption) what should change. Three things must hold.

The mapping (timeline.under): the stretch is read as the shots under it with
the source seconds each one shows there -- inside one shot, across three,
across an empty space, with its ends exactly on cuts -- and those source
seconds are recovered after a speed change and on a shot played backwards.
Each case has a control that differs in one respect.

The change (stretch.ops, /api/chat with a stand-in model, /api/range with
none): only the stretch changes. The shots outside keep their source seconds
and their speed, one Undo puts the board back, and the same answer with no
stretch selected changes nothing. What had to reach outside (everything after
it starts later, the music didn't move, another shot was touched) is said,
read off the boards.

The version: a stretch names seconds of one state of the edit. Sent against
another state, or answered after the edit moved on, it is refused in a plain
sentence and nothing changes.

No network: the model's reply is played by a stand-in.

    python tests/test_time_range.py
"""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":
    os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-time-range-")
os.environ["VIBECUT_EXPORTS"] = os.path.join(os.environ["VIBECUT_CACHE"], "out")
os.environ.setdefault("VIBECUT_BED", "0")
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import HTTPException  # noqa: E402

from tests.test_board import CLIPS, PROPOSALS, session  # noqa: E402
from web.backend import app as A  # noqa: E402
from web.backend import board as bd  # noqa: E402
from web.backend import llm, oai, stretch  # noqa: E402
from web.backend import projects as pj  # noqa: E402
from web.backend import timeline as tl  # noqa: E402

oai.ENV_FILE = llm.ENV_FILE = Path(os.environ["VIBECUT_CACHE"]) / "no.env"

failures: list[str] = []
MK = lambda d: PROPOSALS  # noqa: E731
H0, H1, H2, M0 = "hotel0000001:0", "hotel0000001:1", "hotel0000001:2", "market000001:0"


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def pieces(u: dict) -> list[tuple]:
    return [(p["key"], p["src"], p["cut_in"], p["cut_out"]) for p in u["pieces"]]


def shown(board: dict) -> list[tuple]:
    """Every entry as a viewer meets it: shot, source seconds, speed, where it plays."""
    return [(it["shot_id"], it["src_start"], it["src_end"], it.get("speed", 1.0), it["seq_start"], it["seq_end"])
            for it in tl.layout(board)]


def refused(fn) -> HTTPException | None:
    try:
        fn()
    except HTTPException as e:
        return e
    return None


def answer(stretch_: dict | None = None, ops: list[dict] | None = None, reply: str = "Done.") -> dict:
    """A reply as the strict schema returns it; `stretch_` over the leave-it values."""
    out = {"reply": reply, "question": None, "choices": [], "direction": None, "ops": ops or []}
    if stretch_ is not None:
        out["stretch"] = {**llm.STRETCH_KEEP, **stretch_}
    return {"model": "gpt-6.1-sol", "usage": {"prompt_tokens": 6000, "completion_tokens": 900,
                                              "prompt_tokens_details": {"cached_tokens": 2000}},
            "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(out)}}]}


def op(**kw) -> dict:
    fields = llm.SCHEMA["properties"]["ops"]["items"]["required"]
    return {k: kw.get(k) for k in fields}


def mapping() -> None:
    s, cat = session()
    b = s.board      # 13 shots of 12 s: hotel 0-36, market 36-84, temple 84-120, dinner 120-156

    print("inside one shot")
    u = tl.under(b, 14.0, 20.0)
    check("one piece: the shot's key, its clip, source seconds 14-20, cut at both ends",
          pieces(u) == [(H1, [14.0, 20.0], True, True)] and u["pieces"][0]["clip_id"] == "hotel0000001", str(pieces(u)))
    check("it cuts through a shot: two cuts, the later one first, both naming the shot as it is now",
          u["cuts_through"] and u["splits"] == [{"op": "split", "shot": H1, "at": 20.0}, {"op": "split", "shot": H1, "at": 14.0}],
          json.dumps(u["splits"]))
    check("one scene", u["beats"] == [{"id": "t1", "title": "Morning"}], json.dumps(u["beats"]))
    cut = bd.applied(b, u["splits"], cat, PROPOSALS)
    mid = [x for x in shown(cut) if abs(x[4] - 14.0) < 1e-6]
    check("applied, the stretch is a shot of its own showing the same seconds at the same place",
          mid == [(H1, 14.0, 20.0, 1.0, 14.0, 20.0)] and tl.under(cut, 14.0, 20.0)["pieces"][0]["whole"], str(mid))
    u0 = tl.under(b, 12.0, 24.0)
    check("control, the whole shot: no cut needed", pieces(u0) == [(H1, [12.0, 24.0], False, False)] and not u0["cuts_through"],
          str(pieces(u0)))

    print("across three shots")
    u = tl.under(b, 20.0, 40.0)
    check("three pieces in playing order: the end of one, a whole one, the start of the next",
          pieces(u) == [(H1, [20.0, 24.0], True, False), (H2, [24.0, 36.0], False, False), (M0, [0.0, 4.0], False, True)],
          str(pieces(u)))
    check("two scenes, in order", [x["title"] for x in u["beats"]] == ["Morning", "Market"], str(u["beats"]))
    check("one cut in each end shot, none in the middle", [(x["shot"], x["at"]) for x in u["splits"]] == [(H1, 20.0), (M0, 4.0)],
          json.dumps(u["splits"]))
    check("control, one shot shorter: the third shot isn't in it", [p["key"] for p in tl.under(b, 20.0, 36.0)["pieces"]] == [H1, H2])

    print("ends exactly on a cut")
    for name, a, z in (("on the cuts", 12.0, 24.0), ("a hair inside them", 12.01, 23.99), ("a hair outside them", 11.99, 24.01)):
        u = tl.under(b, a, z)
        check(f"{name}: that shot alone, whole, nothing to cut", pieces(u) == [(H1, [12.0, 24.0], False, False)] and not u["splits"],
              str(pieces(u)))
    u = tl.under(b, 12.1, 24.0)
    check("control, 0.1 s inside the start: a cut there, none at the end",
          pieces(u) == [(H1, [12.1, 24.0], True, False)] and len(u["splits"]) == 1, str(pieces(u)))

    print("across an empty space")
    g = bd.applied(b, [{"op": "drop_shot", "shot": H1, "leave_gap": True}], cat, PROPOSALS)
    gap = next(it["key"] for it in tl.layout(g) if it["kind"] == "gap")
    u = tl.under(g, 6.0, 30.0)
    check("shot, empty space, shot: the space has no source seconds and is taken whole",
          pieces(u) == [(H0, [6.0, 12.0], True, False), (gap, None, False, False), (H2, [24.0, 30.0], False, True)], str(pieces(u)))
    u = tl.under(g, 6.0, 18.0)
    check("ending inside the space: the stretch grows to its far edge, and the space is never cut",
          u["b"] == 24.0 and [x["shot"] for x in u["splits"]] == [H0] and u["pieces"][-1]["seq"] == [12.0, 24.0],
          f"b {u['b']}, {json.dumps(u['splits'])}")
    check("control, the same seconds with the shot still there: ends where it was dragged", tl.under(b, 6.0, 18.0)["b"] == 18.0)

    print("source seconds after a speed change")
    fast = bd.applied(b, [{"op": "set_shot", "shot": H1, "speed": 2.0}], cat, PROPOSALS)
    u = tl.under(fast, 13.0, 16.0)       # the shot now plays 12-18: 1 s in is 2 s of footage in
    check("at 2x, 3 s of the edit is 6 s of footage, from 2 s into the shot", pieces(u) == [(H1, [14.0, 20.0], True, True)], str(pieces(u)))
    check("control, the same stretch at normal speed: 3 s of footage", pieces(tl.under(b, 13.0, 16.0)) == [(H1, [13.0, 16.0], True, True)])
    cut = bd.applied(fast, u["splits"], cat, PROPOSALS)
    mid = [x for x in shown(cut) if abs(x[4] - 13.0) < 1e-6]
    check("applied: that piece plays 13-16 at 2x and shows 14-20", mid == [(H1, 14.0, 20.0, 2.0, 13.0, 16.0)], str(mid))

    print("source seconds on a shot played backwards")
    back = bd.applied(b, [{"op": "set_shot", "shot": H1, "reverse": True}], cat, PROPOSALS)
    u = tl.under(back, 13.0, 16.0)       # it plays 24 -> 12: 1 s in shows second 23
    check("the stretch shows 20-23, the later second first", pieces(u) == [(H1, [20.0, 23.0], True, True)] and u["pieces"][0]["at"] == [23.0, 20.0],
          f"{pieces(u)} at {u['pieces'][0]['at']}")
    check("control, forwards: the same stretch shows 13-16", tl.under(b, 13.0, 16.0)["pieces"][0]["src"] == [13.0, 16.0])
    cut = bd.applied(back, u["splits"], cat, PROPOSALS)
    mid = [x for x in shown(cut) if abs(x[4] - 13.0) < 1e-6]
    seq = [(x[1], x[2], x[4], x[5]) for x in shown(cut) if x[0] == H1]
    check("applied: three pieces still playing 24 -> 12 in order, the middle one 20-23 at 13-16",
          mid == [(H1, 20.0, 23.0, 1.0, 13.0, 16.0)] and seq == [(23.0, 24.0, 12.0, 13.0), (20.0, 23.0, 13.0, 16.0), (12.0, 20.0, 16.0, 24.0)],
          str(seq))

    print("the other lanes")
    full = bd.applied(b, [{"op": "add_overlay", "kind": "caption", "text": "so many stalls", "shot": M0},
                          {"op": "add_overlay", "kind": "caption", "text": "dinner time", "shot": "dinner000001:0"},
                          {"op": "extract_audio", "shot": H1},
                          {"op": "set_music", "track": "x1", "in": 12.5, "gain": 0.85}], cat, PROPOSALS)
    u = tl.under(full, 20.0, 40.0)
    check("the caption on screen in it, by its words", [o["text"] for o in u["overlays"]] == ["so many stalls"], str(u["overlays"]))
    check("the sound strip sounding in it, and that the shot's own sound is off",
          len(u["strips"]) == 1 and u["strips"][0]["at"] == 12.0 and u["off"] == [H1], f"{u['strips']} off {u['off']}")
    check("the music under it, and which seconds of the song", u["music"] == {"track": "x1", "from": 32.5, "to": 52.5}, str(u["music"]))
    u = tl.under(full, 121.0, 130.0)
    check("control, a stretch of the dinner: its own caption, no strip, the song further on",
          [o["text"] for o in u["overlays"]] == ["dinner time"] and not u["strips"] and not u["off"] and u["music"]["from"] == 133.5,
          f"{[o['text'] for o in u['overlays']]} {u['strips']} {u['music']}")

    print("what can't be a stretch")
    for name, fn in (("shorter than a frame", lambda: tl.under(b, 14.0, 14.01)), ("no video", lambda: tl.under(None, 1.0, 2.0))):
        try:
            fn()
            check(f"{name}: refused", False)
        except tl.RangeError as e:
            check(f"{name}: refused, in words", bool(str(e)), str(e))


def changing() -> None:
    s, cat = session()
    A.SESSION = s
    A.CATALOG["cat"] = cat
    A.CLIPS.clear()
    A.CLIPS.update({c["id"]: c for c in CLIPS})
    A._make_proposals = MK
    A._session = lambda: {}             # the fixture clips have no files to read sound from
    saved: list[int] = []
    A._save = lambda: saved.append(1)
    A.WORKFLOW.state = "story"
    A.PROJECT["p"] = pj.Project(id="time-range", name="Range")
    sent: list[dict] = []
    replies: list = []

    def stand_in(url, body, headers):
        sent.append(body)
        r = replies.pop(0)
        return r() if callable(r) else r
    real_post = oai._post
    oai._post = stand_in
    rev = lambda: A._version()["rev"]  # noqa: E731

    try:
        os.environ["OPENAI_API_KEY"] = "sk-test"
        oai.switch(True)
        start = copy.deepcopy(s.board)
        base = shown(start)

        print("the version")
        e = refused(lambda: A.api_chat(A.ChatReq(message="slow this down", ai_ok=0.05, range=[14.0, 20.0], version="not-this-one")))
        check("a stretch from another state of the edit: refused in a plain sentence, nothing sent, nothing changed",
              e is not None and e.status_code == 409 and e.detail == stretch.STALE and not sent and s.board == start, e and e.detail)
        e = refused(lambda: A.api_chat(A.ChatReq(message="slow this down", ai_ok=0.05, range=[14.0, 20.0])))
        check("a stretch with no version at all: refused the same way", e is not None and e.status_code == 409 and not sent, e and e.detail)

        print("a chat turn that slows only the stretch")
        replies.append(answer({"speed": 0.5}, reply="Slowed it to half speed."))
        n = len(s.turns)
        r = A.api_chat(A.ChatReq(message="slow this down", ai_ok=0.05, range=[14.0, 20.0], version=rev()))
        text = sent[-1]["messages"][-1]["content"][-1]["text"]
        check("the model is told the stretch and what is under it",
              "SELECTED STRETCH: 0:14–0:20" in text and f"{H1} (shot 2)" in text and "clip seconds 14.00–20.00" in text
              and "starts and ends inside it" in text and "“Morning” (beat t1)" in text,
              text[text.find("SELECTED STRETCH"):][:330])
        schema = sent[-1]["response_format"]["json_schema"]["schema"]
        check("its answer has a place for a change on the stretch, strict like the rest",
              "stretch" in schema["required"] and schema["properties"]["stretch"]["additionalProperties"] is False)
        now = shown(s.board)
        slow = [x for x in now if x[3] != 1.0]
        check("one piece is slowed: the stretch's own seconds, now twice as long", slow == [(H1, 14.0, 20.0, 0.5, 14.0, 26.0)], str(slow))
        rest = [x[:4] for x in now if x[3] == 1.0]
        want = [x[:4] for x in base if x[0] != H1] + [(H1, 12.0, 14.0, 1.0), (H1, 20.0, 24.0, 1.0)]
        check("every other shot keeps its source seconds and its speed (the cut shot's two ends too)",
              sorted(rest) == sorted(want), f"{len(rest)} shots at normal speed")
        check("before the stretch nothing moved; after it everything is 6 s later",
              [x for x in now if x[5] <= 14.0] == [x for x in base if x[5] <= 12.0] + [(H1, 12.0, 14.0, 1.0, 12.0, 14.0)]
              and [(x[0], x[1], x[2], x[4] - 6.0) for x in now if x[4] >= 30.0] == [(x[0], x[1], x[2], x[4]) for x in base if x[4] >= 24.0],
              f"total {now[-1][5]:.0f}s (was {base[-1][5]:.0f}s)")
        t = s.turns[-1]
        check("one turn, and its reply says what reached outside: everything after starts 6.0 s later",
              len(s.turns) == n + 1 and t.kind == "chat" and "Slowed it to half speed." in t.reply
              and "Everything after 0:20 now starts 6.0 s later." in t.reply, t.reply)
        check("composed of ops the board already had: two cuts and one shot change",
              [o["op"] for o in t.ops] == ["split", "split", "set_shot"] and all(o["op"] in bd.OPS for o in t.ops), str([o["op"] for o in t.ops]))
        check("the answer says where the stretch is now, for the band", r.get("stretch") == [14.0, 26.0], str(r.get("stretch")))
        s.toggle(t.id, cat, MK)
        check("one Undo restores the board exactly", s.board == start)
        s.toggle(t.id, cat, MK)
        check("and Redo brings the slowed stretch back", [x for x in shown(s.board) if x[3] != 1.0] == slow)
        s.toggle(t.id, cat, MK)

        print("control: the same answer with no stretch selected")
        replies.append(answer({"speed": 0.5}, reply="Slowed it to half speed."))
        A.api_chat(A.ChatReq(message="slow this down", ai_ok=0.05))
        check("nothing is slowed, nothing is cut: without a stretch there are no seconds to put it on",
              s.board == start and not s.turns[-1].ops, str([o["op"] for o in s.turns[-1].ops]))
        check("and that prompt names no stretch", "SELECTED STRETCH" not in sent[-1]["messages"][-1]["content"][-1]["text"])

        print("what reached outside the stretch is said")
        replies.append(answer({"effect": "glow"}, reply="Added a glow."))
        A.api_chat(A.ChatReq(message="make this glow", ai_ok=0.05, range=[20.0, 40.0], version=rev()))
        t = s.turns[-1]
        glow = [(x["shot_id"], x["src_start"], x["src_end"]) for x in tl.layout(s.board) if x.get("effect") == "glow"]
        check("an effect across three shots: on the three pieces, nowhere else",
              glow == [(H1, 20.0, 24.0), (H2, 24.0, 36.0), (M0, 0.0, 4.0)], str(glow))
        check("it stayed inside, the same length: the reply adds nothing", t.reply == "Added a glow.", t.reply)
        s.toggle(t.id, cat, MK)
        replies.append(answer({"effect": "glow"}, ops=[op(op="drop_shot", shot="dinner000001:2")], reply="Added a glow."))
        A.api_chat(A.ChatReq(message="make this glow and lose the last shot", ai_ok=0.05, range=[20.0, 40.0], version=rev()))
        t = s.turns[-1]
        check("control, the same answer plus a shot cut elsewhere: still done, and said",
              "dinner000001:2" not in {x["shot_id"] for x in tl.layout(s.board)} and "also changed the video after the stretch" in t.reply, t.reply)
        s.toggle(t.id, cat, MK)

        s.add({"kind": "direct", "text": "music", "ops": [{"op": "set_music", "track": "x1", "in": 0.0, "gain": 0.85}]}, cat, MK)
        music_turn = s.turns[-1]
        replies.append(answer({"speed": 2.0}, reply="Sped it up."))
        A.api_chat(A.ChatReq(message="faster here", ai_ok=0.05, range=[14.0, 20.0], version=rev()))
        t = s.turns[-1]
        check("with music under the video: said that it didn't move with the picture",
              "Everything after 0:20 now starts 3.0 s earlier." in t.reply and "The music didn't move with it" in t.reply, t.reply)
        s.toggle(t.id, cat, MK)
        s.toggle(music_turn.id, cat, MK)
        check("(back to the start)", s.board == start)

        print("the edit moved on while the AI was answering")
        def meanwhile():
            s.add({"kind": "direct", "text": "You removed shot 1", "ops": [{"op": "drop_shot", "shot": H0}]}, cat, MK)
            return answer({"speed": 0.5}, reply="Slowed it.")
        replies.append(meanwhile)
        n, v = len(s.turns), rev()
        e = refused(lambda: A.api_chat(A.ChatReq(message="slow this down", ai_ok=0.05, range=[14.0, 20.0], version=v)))
        check("refused in a plain sentence: 0:14 is a different picture now",
              e is not None and e.status_code == 409 and "changed while the AI was answering" in e.detail and "Select it again" in e.detail, e and e.detail)
        check("nothing of the answer landed: only the creator's own edit is new, nothing is slowed",
              len(s.turns) == n + 1 and all(x[3] == 1.0 for x in shown(s.board)))
        check("what the answer cost is still counted", any(ev.get("kind") == "chat" for ev in A.PROJECT["p"].events[-1:]) and A._ai_spent() > 0,
              f"{A._ai_spent():.4f}")
        s.toggle(s.turns[-1].id, cat, MK)

        print("without a model: the app's own controls on the stretch")
        oai.switch(False)
        sent.clear()
        e = refused(lambda: A.api_chat(A.ChatReq(message="slow this down", range=[14.0, 20.0], version=rev())))
        check("the chat says describing a change needs AI, and what works on the stretch without it",
              e is not None and e.status_code == 409 and "needs AI" in e.detail and "0:14–0:20 is still selected" in e.detail
              and "Speed" in e.detail and not sent, e and e.detail)
        n = len(s.turns)
        r = A.api_range(A.RangeReq(range=[14.0, 20.0], version=rev(), change={"speed": 2.0}, label="You set 0:14–0:20 to 2×"))
        fast = [x for x in shown(s.board) if x[3] != 1.0]
        t = s.turns[-1]
        check("Speed: only the stretch is 2x, one turn in the creator's name, no model asked",
              fast == [(H1, 14.0, 20.0, 2.0, 14.0, 17.0)] and len(s.turns) == n + 1 and t.kind == "direct" and not sent, str(fast))
        check("it says the rest starts earlier, and where the stretch is now",
              "Everything after 0:20 now starts 3.0 s earlier." in t.reply and r["stretch"] == [14.0, 17.0], f"{t.reply} {r['stretch']}")
        e = refused(lambda: A.api_range(A.RangeReq(range=[14.0, 20.0], version="stale", change={"speed": 4.0})))
        check("a stale version is refused here too", e is not None and e.status_code == 409 and e.detail == stretch.STALE)
        s.toggle(t.id, cat, MK)
        check("Undo restores the board", s.board == start)

        A.api_range(A.RangeReq(range=[14.0, 20.0], version=rev(), change={"caption": "Still half asleep"}))
        cap = [o for o in A.overlays.resolve(s.board) if o["kind"] == "caption"]
        check("a caption: on screen for the stretch, as typed, and no shot was cut for it",
              len(cap) == 1 and cap[0]["text"] == "Still half asleep" and cap[0]["start"] == 14.0 and cap[0]["end"] == 20.0
              and shown(s.board) == base, str([(o["text"], o["start"], o["end"]) for o in cap]))
        s.toggle(s.turns[-1].id, cat, MK)

        A.api_range(A.RangeReq(range=[20.0, 40.0], version=rev(), change={"remove": True}))
        now = shown(s.board)
        check("Delete: those 20 s are gone, the shots either side keep what's left of them",
              abs(now[-1][5] - 136.0) < 1e-6 and (H1, 12.0, 20.0) in [x[:3] for x in now] and (M0, 4.0, 12.0) in [x[:3] for x in now]
              and H2 not in {x[0] for x in now}, f"total {now[-1][5]:.0f}s")
        check("composed of the op the board already had", [o["op"] for o in s.turns[-1].ops] == ["drop_range"])
        s.toggle(s.turns[-1].id, cat, MK)

        s.add({"kind": "direct", "text": "lift", "ops": [{"op": "drop_shot", "shot": H1, "leave_gap": True}]}, cat, MK)
        e = refused(lambda: A.api_range(A.RangeReq(range=[14.0, 20.0], version=rev(), change={"speed": 2.0})))
        check("a stretch of empty space: said, nothing changes", e is not None and e.status_code == 409 and "empty space" in e.detail, e and e.detail)
        s.toggle(s.turns[-1].id, cat, MK)
        s.add({"kind": "direct", "text": "freeze", "ops": [{"op": "freeze_frame", "shot": H1, "at": 18.0, "dur": 3.0}]}, cat, MK)
        held = next(it for it in tl.layout(s.board) if it.get("freeze"))
        e = refused(lambda: A.api_range(A.RangeReq(range=[held["seq_start"] + 0.5, held["seq_end"] - 0.5], version=rev(), change={"speed": 2.0})))
        check("speed on a held frame: said (it doesn't move), nothing changes", e is not None and "held frame" in e.detail, e and e.detail)
        r = A.api_range(A.RangeReq(range=[held["seq_start"] + 0.5, held["seq_end"] - 0.5], version=rev(), change={"effect": "glow"}))
        lit = [(it["seq_start"], it["seq_end"]) for it in tl.layout(s.board) if it.get("effect") == "glow"]
        check("control, an effect on the same held frame: it lands on the 2 s in the middle",
              len(lit) == 1 and abs(lit[0][0] - (held["seq_start"] + 0.5)) < 0.01 and abs(lit[0][1] - (held["seq_end"] - 0.5)) < 0.01, str(lit))

        print("a stretch inside a scene she locked")
        for t_ in list(s.turns):
            if not t_.undone and t_.id > 2:
                s.toggle(t_.id, cat, MK)
        check("(back to the start)", s.board == start)
        s.add({"kind": "direct", "text": "lock", "ops": [{"op": "lock_scene", "beat": "t1", "on": True}]}, cat, MK)
        locked = copy.deepcopy(s.board)
        n = len(s.turns)
        e = refused(lambda: A.api_range(A.RangeReq(range=[14.0, 20.0], version=rev(), change={"speed": 2.0})))
        check("Speed on it is refused before anything is cut, in a plain sentence naming the scene",
              e is not None and e.status_code == 409 and "“Morning” is locked" in e.detail and "Unlock it under Scenes" in e.detail
              and s.board == locked and len(s.turns) == n, e and e.detail)
        e = refused(lambda: A.api_range(A.RangeReq(range=[30.0, 40.0], version=rev(), change={"effect": "glow"})))
        check("a stretch that only runs into the locked scene is refused whole: no effect on the unlocked half either",
              e is not None and "“Morning” is locked" in e.detail and s.board == locked, e and e.detail)
        A.api_range(A.RangeReq(range=[40.0, 46.0], version=rev(), change={"speed": 2.0}))
        check("control, a stretch of the unlocked scene after it: it lands, and the locked scene is as it was",
              [x for x in shown(s.board) if x[3] != 1.0] == [(M0, 4.0, 10.0, 2.0, 40.0, 43.0)]
              and [b for b in s.board["beats"] if b["id"] == "t1"] == [b for b in locked["beats"] if b["id"] == "t1"])
        s.toggle(s.turns[-1].id, cat, MK)
        oai.switch(True)
        replies.append(answer({"speed": 0.5}, reply="Slowed it to half speed."))
        A.api_chat(A.ChatReq(message="slow this down", ai_ok=0.05, range=[14.0, 20.0], version=rev()))
        t = s.turns[-1]
        check("asked by chat: nothing changes, and the reply is the lock, not the model's claim",
              s.board == locked and not t.ops and "“Morning” is locked" in t.reply and "Slowed" not in t.reply, t.reply)
        oai.switch(False)
        A.api_range(A.RangeReq(range=[14.0, 20.0], version=rev(), change={"speed": 2.0}, over_lock=True))
        check("with her own yes it lands, and the scene stays locked as she now has it",
              [x for x in shown(s.board) if x[3] != 1.0] == [(H1, 14.0, 20.0, 2.0, 14.0, 17.0)] and bd.locked(s.board) == ["t1"])

        print("the model's answer, read")
        c = llm.stretch_change({**llm.STRETCH_KEEP})
        check("every field left alone: no change", c == {}, str(c))
        c = llm.stretch_change({**llm.STRETCH_KEEP, "colour": "set", "brightness": 25, "saturation": -100, "volume": 0.5, "sound": "mute",
                                "caption": "Golden Hour"})
        check("colour on the tab's scale, a number left alone stays out, the caption keeps its capitals",
              c == {"gain": 0.5, "mute": True, "brightness": 0.25, "saturation": -1.0, "caption": "Golden Hour"}, str(c))
        check("remove is alone", llm.stretch_change({**llm.STRETCH_KEEP, "remove": True, "speed": 2}) == {"remove": True})
    finally:
        oai._post = real_post
        oai.switch(False)
        os.environ["OPENAI_API_KEY"] = ""


def main() -> int:
    mapping()
    changing()
    print()
    print(f"{len(failures)} failed: {failures}" if failures else "all passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
