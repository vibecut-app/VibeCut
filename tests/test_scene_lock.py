"""A locked scene stays as the creator left it; the storyboard and the
timeline are one board.

The storyboard is where the creator and the app share the edit (the Story
Director brief, section 9): scenes with names, what each is for, and a lock
that every later edit respects. Each check here has a control: the same
edit on the same board with the scene unlocked, or on an unlocked part
beside it, does change something -- so "the locked scene survived" is the
lock's doing and not an edit that would have done nothing anyway.

On a four-part board (no files, no model):

- lock and unlock are board ops: undone and redone like any turn;
- a chat answer's ops aimed at a locked scene are skipped with the reason,
  once, and the rest of the same answer lands;
- the Length slider, Smoother cuts (order and nudge), a new song's beat and
  the repeat check each leave the locked scene's shots, order and trims
  identical while changing an unlocked part;
- a new video replacing the board is refused whole (nothing of its turn
  lands) unless it carries the locked scenes; `scenes.carry` puts them in
  as they were and moves the new cut's own times around them;
- a hand edit is named before it lands, and lands with the creator's yes;
- a scene is cut in two at a shot and joined again, shots conserved and the
  words keeping their moment;
- a line placed a hair before a cut belongs to the scene after it, so the
  lock holds the right scene's words;
- the cards say only what she said.

Through the app, on eight real clips: the cards and the timeline describe
the same board before and after a scene is moved; a locked scene survives
"Make it again" while the rest is cut anew; a chat answer and a hand edit
meet the lock as above.

    python tests/test_scene_lock.py
"""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-scenes-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
os.environ.setdefault("VIBECUT_TASTE", "0")
# the lock is walked through on a part per stop (the scene grammar): the beat sheet joins
# a thin shoot's stops into one chapter (beats.MIN_STORY), leaving nothing to lock beside it
os.environ.setdefault("VIBECUT_BEATS", "0")
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

from test_board import CLIPS, PROPOSALS, session  # noqa: E402
from test_smooth import board_of, clip as sclip  # noqa: E402

from web.backend import bed, brief, llm, scenes, smooth  # noqa: E402
from web.backend import board as bd  # noqa: E402
from web.backend import overlays as ov  # noqa: E402
from web.backend import storyboard as sb  # noqa: E402

failures: list[str] = []
mk = lambda d: PROPOSALS  # noqa: E731


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def part(board: dict, bid: str) -> dict:
    return copy.deepcopy(next(b for b in board["beats"] if b["id"] == bid))


def locked_session(bid: str = "t2"):
    s, cat = session()
    s.add({"kind": "direct", "text": "lock", "ops": [{"op": "lock_scene", "beat": bid, "on": True}]}, cat, mk)
    return s, cat


def on_board() -> None:
    print("lock and unlock are turns")
    s, cat = session()
    t = s.add({"kind": "direct", "text": "lock", "ops": [{"op": "lock_scene", "beat": "t2", "on": True}]}, cat, mk)
    check("locking is board state", bd.locked(s.board) == ["t2"] and not t.skipped, json.dumps(s.board.get("locked")))
    check("and reads as what it is", [l["text"] for l in t.lines] == ["Locked “Market”: later edits leave it as it is"], str(t.lines))
    s.toggle(t.id, cat, mk)
    check("undo unlocks", bd.locked(s.board) == [])
    s.toggle(t.id, cat, mk)
    check("redo locks again", bd.locked(s.board) == ["t2"])
    again = s.add({"kind": "direct", "text": "lock", "ops": [{"op": "lock_scene", "beat": "t2", "on": True}]}, cat, mk)
    check("locking a locked scene is refused, not doubled", bool(again.skipped) and bd.locked(s.board) == ["t2"], str(again.skipped))
    u = s.add({"kind": "direct", "text": "unlock", "ops": [{"op": "lock_scene", "beat": "t2", "on": False}]}, cat, mk)
    check("unlocking is a turn too", bd.locked(s.board) == [] and u.lines[0]["text"] == "Unlocked “Market”")
    s.toggle(u.id, cat, mk)
    check("and undoing it locks the scene again", bd.locked(s.board) == ["t2"])

    print("a chat answer aimed at a locked scene")
    s, cat = locked_session()
    held, free = part(s.board, "t2"), part(s.board, "t3")
    # what the model would emit for "tighten the market and the temple, lose the first market shot,
    # put the market last, call it Stalls, and write 'so much food' over it"
    answer = [{"op": "set_pace", "beat": "t2", "direction": "tighter", "amount": "a_lot"},
              {"op": "set_pace", "beat": "t3", "direction": "tighter", "amount": "a_lot"},
              {"op": "drop_shot", "shot": "market000001:0"},
              {"op": "move_beat", "beat": "t2", "to_index": 3},
              {"op": "retitle_beat", "beat": "t2", "title": "Stalls"},
              {"op": "add_overlay", "kind": "caption", "text": "so much food", "beat": "t2"},
              {"op": "drop_beat", "beat": "t2"}]
    t = s.add({"kind": "chat", "text": "tighten…", "ops": llm.expand(answer, s.board, cat, PROPOSALS)}, cat, mk)
    check("the locked scene is exactly as it was: shots, order, trims, name, place, words",
          part(s.board, "t2") == held and [b["id"] for b in s.board["beats"]] == ["t1", "t2", "t3", "t4"]
          and not s.board.get("overlays"), json.dumps([b["id"] for b in s.board["beats"]]))
    check("the turn says so, once, with the reason", len(t.skipped) == 1 and "that scene is locked" in t.skipped[0] and "Market" in t.skipped[0],
          str(t.skipped))
    check("the unlocked scene in the same answer was changed (control)",
          part(s.board, "t3") != free and sum(e["end"] - e["start"] for e in part(s.board, "t3")["shots"]) < 36 - 1)
    s2, cat2 = session()
    t2 = s2.add({"kind": "chat", "text": "tighten…", "ops": llm.expand(answer, s2.board, cat2, PROPOSALS)}, cat2, mk)
    check("unlocked, the same answer changes the scene (control)", not t2.skipped and all(b["id"] != "t2" for b in s2.board["beats"]))
    state = llm.render_state(cat, s) if hasattr(llm, "render_state") else ""
    check("the model is told which scene is locked", "LOCKED" in state and state.count("LOCKED by the creator") == 1)

    print("the Length slider")
    pool, _ = sb.usable(sb.shots_from_clips(CLIPS))
    s, cat = locked_session()
    held = part(s.board, "t2")
    ops, said = brief.length_ops(s.board, cat, pool, 84.0, False)
    t = s.add({"kind": "direct", "text": "shorter", "ops": ops}, cat, mk)
    total = sum(bd.seq_dur(e) for b in s.board["beats"] for e in b["shots"])
    check("shorter: the locked scene keeps every shot, the length comes from the rest",
          part(s.board, "t2") == held and not t.skipped and total < 156 - 30, f"{total:.0f}s; {said}")
    check("and the sentence says the locked scene was left", "locked" in said.lower(), said)
    s2, cat2 = session()
    ops2, _ = brief.length_ops(s2.board, cat2, pool, 84.0, False)
    s2.add({"kind": "direct", "text": "shorter", "ops": ops2}, cat2, mk)
    check("unlocked, the same slider takes shots out of that scene (control)", len(part(s2.board, "t2")["shots"]) < 4)
    # longer: the spare market shot was filmed between the market's; it goes back there unless the scene is locked
    s, cat = locked_session()
    ops, said = brief.length_ops(s.board, cat, pool, 168.0, False)
    s.add({"kind": "direct", "text": "longer", "ops": ops}, cat, mk)
    check("longer: nothing is put into the locked scene", part(s.board, "t2") == held, said)
    s2, cat2 = session()
    ops2, _ = brief.length_ops(s2.board, cat2, pool, 168.0, False)
    s2.add({"kind": "direct", "text": "longer", "ops": ops2}, cat2, mk)
    check("unlocked, the same slider puts a shot into it (control)", len(part(s2.board, "t2")["shots"]) == 5,
          str(len(part(s2.board, "t2")["shots"])))

    print("Smoother cuts")
    names = ["brightA00001", "darkB0000001", "brightC00001", "darkD0000001", "brightE00001", "darkF0000001", "brightG00001", "darkH0000001"]
    clips = {n: sclip(n, 5 * i, 150 if n.startswith("bright") else 30) for i, n in enumerate(names)}
    b = board_of([names[:4], names[4:]])
    cat = bd.Catalog.from_clips(list(clips.values()))
    s = bd.Session()
    s.add({"kind": "direct", "text": "use", "ops": [{"op": "choose_option", "option": "t", "snapshot": b}]}, cat, mk)
    both = smooth.order_ops(s.board, clips)[1]["parts"]
    s.add({"kind": "direct", "text": "lock", "ops": [{"op": "lock_scene", "beat": "t1", "on": True}]}, cat, mk)
    held = part(s.board, "t1")
    ops, stats = smooth.order_ops(s.board, clips)
    t = s.add({"kind": "direct", "text": "Smoother cuts", "ops": ops}, cat, mk)
    check("the locked scene keeps its order; the other is reordered",
          part(s.board, "t1") == held and stats["parts"] == 1 and both == 2 and not t.skipped
          and [e["id"] for e in part(s.board, "t2")["shots"]] != [f"{n}:0" for n in names[4:]], f"{both} -> {stats['parts']}")
    still_then_busy = [1.0] * 10
    still_then_busy[3] = still_then_busy[5] = 30.0
    nclips = {"moverA000001": sclip("moverA000001", 0, 100, motion=still_then_busy),
              "moverB000001": sclip("moverB000001", 5, 100, motion=still_then_busy)}
    nb = board_of([["moverA000001"], ["moverB000001"]])
    ncat = bd.Catalog.from_clips(list(nclips.values()))
    s = bd.Session()
    s.add({"kind": "direct", "text": "use", "ops": [{"op": "choose_option", "option": "t", "snapshot": nb}]}, ncat, mk)
    s.add({"kind": "direct", "text": "lock", "ops": [{"op": "lock_scene", "beat": "t1", "on": True}]}, ncat, mk)
    ops, st = smooth.nudge_ops(s.board, nclips, ncat)
    s.add({"kind": "direct", "text": "nudge", "ops": ops}, ncat, mk)
    a, z = s.board["beats"][0]["shots"][0], s.board["beats"][1]["shots"][0]
    check("the locked scene keeps its trim; the same shot beside it slides onto the movement",
          (a["start"], a["end"]) == (2.0, 5.0) and (z["start"], z["end"]) == (3.0, 6.0) and st["shots"] == 1,
          f"{a['start']}–{a['end']} / {z['start']}–{z['end']}")
    # the backstop: the same ops written without knowing about the lock are refused at the board
    raw = [{"op": "trim", "shot": "moverA000001:0", "edge": "out", "to": 6.0}, {"op": "trim", "shot": "moverA000001:0", "edge": "in", "to": 3.0}]
    t = s.add({"kind": "direct", "text": "nudge anyway", "ops": raw}, ncat, mk)
    check("and a trim that didn't plan around the lock is refused where it lands",
          (s.board["beats"][0]["shots"][0]["start"], s.board["beats"][0]["shots"][0]["end"]) == (2.0, 5.0) and len(t.skipped) == 1, str(t.skipped))

    print("a new song's beat")
    from cutgrammar import music as mu
    track = mu.Track(path="/nonexistent/song.mp3", duration=300.0, bpm=97.0, energy=np.zeros(1200), title="Song",
                     meta={"tempo": {"phase": 0.0}})
    mx = {"track": track, "in": 0.0, "bpm": 97.0, "period": 60.0 / 97.0}
    s, cat = locked_session()
    held, free = part(s.board, "t2"), part(s.board, "t3")
    ops, rep = bed.ops(copy.deepcopy(s.board), cat, mx, set())
    t = s.add({"kind": "direct", "text": "Song: Song", "ops": ops}, cat, mk)
    check("the cuts move onto the new beat everywhere but the locked scene",
          part(s.board, "t2") == held and part(s.board, "t3") != free and not t.skipped and (s.board.get("music") or {}).get("track") == track.id,
          json.dumps(rep))
    s2, cat2 = session()
    ops2, _ = bed.ops(copy.deepcopy(s2.board), cat2, mx, set())
    s2.add({"kind": "direct", "text": "Song: Song", "ops": ops2}, cat2, mk)
    check("unlocked, the same song re-cuts that scene (control)", part(s2.board, "t2") != held)

    print("the repeat check")
    def with_repeat():
        s, cat = session()
        # the same stretch of one clip twice: once in the opening, once in the temple scene
        s.add({"kind": "direct", "text": "dup", "ops": [{"op": "duplicate_shot", "shot": "hotel0000001:0"},
                                                        {"op": "move_shot", "shot": "hotel0000001:0.2", "beat": "t3", "to_index": 1}]}, cat, mk)
        return s, cat
    s, cat = with_repeat()
    ops, _ = brief.repeat_ops(s.board, cat)
    check("unlocked, the later of the two goes (control)", [o["shot"] for o in ops] == ["hotel0000001:0.2"], str(ops))
    s, cat = with_repeat()
    s.add({"kind": "direct", "text": "lock", "ops": [{"op": "lock_scene", "beat": "t3", "on": True}]}, cat, mk)
    held = part(s.board, "t3")
    ops, _ = brief.repeat_ops(s.board, cat)
    t = s.add({"kind": "direct", "text": "repeats", "ops": ops}, cat, mk)
    check("locked, the scene keeps its shot and the one outside it goes instead",
          part(s.board, "t3") == held and [o["shot"] for o in ops] == ["hotel0000001:0"] and not t.skipped
          and len(part(s.board, "t1")["shots"]) == 2, str(ops))

    print("a whole new video")
    s, cat = locked_session()
    s.add({"kind": "direct", "text": "words", "ops": [{"op": "add_overlay", "kind": "caption", "text": "so much food", "beat": "t2", "at": 1.0, "dur": 3.0,
                                                       "over_lock": True}]}, cat, mk)
    before = copy.deepcopy(s.board)
    held = part(s.board, "t2")
    # a Make that knows nothing of the lock: its board, then its music and a line placed by time
    new_board = {"option": "made", "name": "Your video", "structure": "", "beats": [
        {"id": "r0", "title": "Hook", "detail": "", "shots": [{"id": "dinner000001:1", "start": 12.0, "end": 16.0}]},
        {"id": "t2", "title": "Morning", "detail": "", "shots": [{"id": "hotel0000001:0", "start": 0.0, "end": 6.0},
                                                                 {"id": "market000001:1", "start": 12.0, "end": 15.0}]},
        {"id": "r2", "title": "Evening", "detail": "", "shots": [{"id": "dinner000001:0", "start": 0.0, "end": 5.0}]}]}
    make_ops = [{"op": "choose_option", "option": "made", "snapshot": new_board},
                {"op": "set_music", "track": "song", "in": 0.0, "gain": 0.5, "original": 1.0, "duck": [[2.0, 12.0, 0.3]],
                 "sfx": [{"path": "/x.wav", "at": 10.0, "gain": 0.5, "sound": "whoosh"}]},
                {"op": "add_overlay", "kind": "part", "text": "night time", "start": 10.0, "dur": 2.0},
                {"op": "set_shot", "shot": "market000001:1", "punch": 0.1}]
    t = s.add({"kind": "direct", "text": "Made your video", "ops": copy.deepcopy(make_ops)}, cat, mk)
    check("a new video that drops the locked scene is refused whole: the board is as it was, music and words included",
          s.board == before and len(t.skipped) == 1 and "locked" in t.skipped[0], str(t.skipped))
    s.toggle(t.id, cat, mk)
    carried, names = scenes.carry(s.board, copy.deepcopy(make_ops), cat)
    t = s.add({"kind": "direct", "text": "Made your video", "ops": carried}, cat, mk)
    ids = [b["id"] for b in s.board["beats"]]
    check("carried: the new video lands with the locked scene in it, exactly as it was, still locked",
          not t.skipped and names == ["Market"] and part(s.board, "t2") == held and bd.locked(s.board) == ["t2"]
          and s.board["option"] == "made", json.dumps(ids))
    check("it sits where it falls in the day: after the morning, before the evening", ids == ["r0", "t2.2", "t2", "r2"], json.dumps(ids))
    new_morning = part(s.board, "t2.2")
    check("the new cut's part that shared its id was renamed, and no shot plays twice",
          new_morning["title"] == "Morning" and [e["id"] for e in new_morning["shots"]] == ["hotel0000001:0"]
          and sum(e["id"] == "market000001:1" for b in s.board["beats"] for e in b["shots"]) == 1)
    words = {o["text"]: o for o in ov.resolve(s.board)}
    # new cut alone: hook 0–4, morning 4–10, evening 10–15; the locked scene (48 s) goes in at 10
    check("her words on the locked scene came with it, at the same moment of the scene",
          abs(words["so much food"]["start"] - 11.0) < 0.01, str(words["so much food"]["start"]))
    check("the new cut's own line moved later by the locked scene, onto the scene it was written for",
          abs(words["night time"]["start"] - 58.0) < 0.01 and words["night time"]["anchor"]["id"] == "dinner000001:0",
          json.dumps([words["night time"]["start"], words["night time"]["anchor"]]))
    m = s.board["music"]
    check("where the music dips and the transition sound follow: the dip splits around the locked scene",
          [[round(x, 2) for x in d] for d in m["duck"]] == [[2.0, 10.0, 0.3], [58.0, 60.0, 0.3]] and abs(m["sfx"][0]["at"] - 58.0) < 0.01,
          json.dumps([m["duck"], m["sfx"]]))
    # a take she recorded over the locked scene, and a new video that opens on a teaser and then its hook
    s4, cat4 = locked_session()
    old = copy.deepcopy(s4.board)
    old["sound"] = {"off": [], "strips": [], "voice": [{"id": "v1", "file": "0123456789abcdef", "at": 40.0, "dur": 3.0, "gain": 1.0, "mute": False},
                                                       {"id": "v0", "file": "fedcba9876543210", "at": 5.0, "dur": 3.0, "gain": 1.0, "mute": False}]}
    teased = copy.deepcopy(make_ops[:1])
    teased[0]["snapshot"]["beats"].insert(0, {"id": "rt", "title": "Coming up", "detail": "", "shots": [
        {"key": "dinner000001:2~t0", "id": "dinner000001:2", "start": 24.0, "end": 25.0, "teaser": True}]})
    got, _ = scenes.carry(old, teased, cat4)
    snap = got[0]["snapshot"]
    check("what opens the new video (a teaser, then the hook) stays in front of the locked scene",
          [b["id"] for b in snap["beats"]] == ["rt", "r0", "t2.2", "t2", "r2"], json.dumps([b["id"] for b in snap["beats"]]))
    # teaser 1 + hook 4 + morning 6 = 11: the locked scene starts there; her take was 4 s into it (it started at 36)
    check("a take recorded over the locked scene stays over it; one recorded elsewhere went with the old video",
          [(v["id"], v["at"]) for v in snap["sound"]["voice"]] == [("v1", 15.0)], json.dumps(snap.get("sound")))
    s3, cat3 = session()
    same, none = scenes.carry(s3.board, copy.deepcopy(make_ops), cat3)
    check("with nothing locked the Make is untouched (control)", same == make_ops and none == [])
    try:
        scenes.carry(s.board, [{"op": "set_music", "track": "x"}], cat)
        said = ""
    except scenes.CantKeep as e:
        said = str(e)
    check("a way of making that can't carry a locked scene says so", "locked scene" in said, said)

    print("a hand edit asks first")
    s, cat = locked_session()
    hand = [{"op": "trim", "shot": "market000001:1", "edge": "out", "to": 20.0}, {"op": "trim", "shot": "temple000001:0", "edge": "out", "to": 8.0}]
    check("the locked scene it would change is named; nothing has landed",
          scenes.in_the_way(s.board, copy.deepcopy(hand), cat, PROPOSALS) == ["Market"]
          and part(s.board, "t2")["shots"][1]["end"] == 24.0)
    check("an edit that stays outside it asks nothing", scenes.in_the_way(s.board, [hand[1]], cat, PROPOSALS) == [])
    check("a shot's volume inside it asks too: the lock holds the scene as she approved it, sound and colour included",
          scenes.in_the_way(s.board, [{"op": "set_shot", "shot": "market000001:1", "gain": 0.5}], cat, PROPOSALS) == ["Market"])
    narrow = bd.applied(s.board, [{"op": "lock_scene", "beat": "t2", "on": True, "keep": ["cuts", "type"]}], cat, PROPOSALS)
    check("control, a lock she narrowed to its shots and words: the volume asks nothing, a trim still does",
          scenes.in_the_way(narrow, [{"op": "set_shot", "shot": "market000001:1", "gain": 0.5}], cat, PROPOSALS) == []
          and scenes.in_the_way(narrow, [copy.deepcopy(hand[0])], cat, PROPOSALS) == ["Market"])
    t = s.add({"kind": "direct", "text": "trim", "ops": [{**o, "over_lock": True} for o in hand]}, cat, mk)
    check("with her yes it lands, and the scene stays locked as she now has it",
          not t.skipped and part(s.board, "t2")["shots"][1]["end"] == 20.0 and bd.locked(s.board) == ["t2"])
    t = s.add({"kind": "chat", "text": "undo that trim", "ops": [{"op": "trim", "shot": "market000001:1", "edge": "out", "to": 24.0}]}, cat, mk)
    check("and the next machine edit meets the lock again", bool(t.skipped) and part(s.board, "t2")["shots"][1]["end"] == 20.0)

    print("a scene cut in two, and two joined")
    s, cat = session()
    s.add({"kind": "direct", "text": "words", "ops": [{"op": "add_overlay", "kind": "caption", "text": "temple time", "beat": "t3", "at": 2.0, "dur": 3.0}]}, cat, mk)
    flat = [bd.key(e) for b in s.board["beats"] for e in b["shots"]]
    at0 = next(o for o in ov.resolve(s.board) if o["text"] == "temple time")["start"]
    t = s.add({"kind": "direct", "text": "split", "ops": [{"op": "split_beat", "shot": "market000001:2"}]}, cat, mk)
    ids = [b["id"] for b in s.board["beats"]]
    new = ids[2]
    check("split at a shot: that shot starts a scene of its own, right after; every shot still plays in the same order",
          len(ids) == 5 and [bd.key(e) for e in part(s.board, new)["shots"]] == ["market000001:2", "market000001:3"]
          and [bd.key(e) for e in part(s.board, "t2")["shots"]] == ["market000001:0", "market000001:1"]
          and [bd.key(e) for b in s.board["beats"] for e in b["shots"]] == flat, json.dumps(ids))
    check("and it reads as a split", t.lines[0]["text"].startswith("Split “Market” in two"), t.lines[0]["text"])
    bad = s.add({"kind": "direct", "text": "split", "ops": [{"op": "split_beat", "shot": "temple000001:0"}]}, cat, mk)
    check("a scene can't be split at its first shot", bool(bad.skipped) and len(s.board["beats"]) == 5, str(bad.skipped))
    j = s.add({"kind": "direct", "text": "join", "ops": [{"op": "merge_beats", "beat": new}]}, cat, mk)
    merged = part(s.board, new)
    check("joined with the scene after it: one scene, the shots in playing order, nothing lost",
          len(s.board["beats"]) == 4 and [bd.key(e) for e in merged["shots"]][:2] == ["market000001:2", "market000001:3"]
          and len(merged["shots"]) == 5 and [bd.key(e) for b in s.board["beats"] for e in b["shots"]] == flat
          and j.lines[0]["text"] == "Joined “Market, part 2” and “Temple” into one scene", j.lines[0]["text"])
    at1 = next(o for o in ov.resolve(s.board) if o["text"] == "temple time")["start"]
    check("the words that hung off the joined scene keep their moment", abs(at1 - at0) < 0.01, f"{at0} -> {at1}")
    s.toggle(j.id, cat, mk)
    s.toggle(t.id, cat, mk)
    check("both undo", [b["id"] for b in s.board["beats"]] == ["t1", "t2", "t3", "t4"]
          and abs(next(o for o in ov.resolve(s.board) if o["text"] == "temple time")["start"] - at0) < 0.01)
    last = s.add({"kind": "direct", "text": "join", "ops": [{"op": "merge_beats", "beat": "t4"}]}, cat, mk)
    check("the last scene has none after it to join", bool(last.skipped))
    s, cat = locked_session()
    t = s.add({"kind": "chat", "text": "split", "ops": [{"op": "split_beat", "shot": "market000001:2"}]}, cat, mk)
    check("a locked scene isn't split or joined by a machine", bool(t.skipped) and len(s.board["beats"]) == 4)
    t = s.add({"kind": "direct", "text": "split", "ops": [{"op": "split_beat", "shot": "market000001:2", "over_lock": True}]}, cat, mk)
    check("split by her own hand, both halves stay locked", not t.skipped and len(bd.locked(s.board)) == 2, json.dumps(bd.locked(s.board)))

    print("a line written for a scene hangs off that scene")
    # Make's lines arrive as times rounded to 0.01 s: "where the temple scene starts" can be a hair before the cut
    s, cat = session()
    s.add({"kind": "direct", "text": "words", "ops": [
        {"op": "add_overlay", "kind": "part", "text": "temple time", "start": 84.0 - 0.004, "dur": 2.0},
        {"op": "add_overlay", "kind": "part", "text": "mid market", "start": 60.0, "dur": 2.0}]}, cat, mk)
    by = {o["text"]: o for o in s.board["overlays"]}
    check("placed a hair before the cut, it starts with the scene after it",
          by["temple time"]["anchor"] == {"to": "shot", "id": "temple000001:0"} and by["temple time"]["at"] == 0.0, json.dumps(by["temple time"]["anchor"]))
    check("placed in the middle of a shot, it stays where it was put (control)",
          by["mid market"]["anchor"] == {"to": "shot", "id": "market000001:2"} and by["mid market"]["at"] == 0.0, json.dumps(by["mid market"]))
    s.add({"kind": "direct", "text": "lock", "ops": [{"op": "lock_scene", "beat": "t3", "on": True}]}, cat, mk)
    t = s.add({"kind": "chat", "text": "no words", "ops": [{"op": "drop_overlay", "overlay": by["temple time"]["id"]},
                                                         {"op": "drop_overlay", "overlay": by["mid market"]["id"]}]}, cat, mk)
    left = [o["text"] for o in s.board.get("overlays") or []]
    check("so locking that scene holds its own line, and the unlocked scene's line can go", left == ["temple time"] and len(t.skipped) == 1, json.dumps(left))

    print("the cards say only what she said")
    s, cat = locked_session()
    s.add({"kind": "direct", "text": "words", "ops": [{"op": "add_overlay", "kind": "caption", "text": "noodles first", "beat": "t4", "at": 0.5, "dur": 3.0}]}, cat, mk)
    scs = [{"id": "scA", "title": "Coffee run", "named": True, "clips": ["hotel0000001"], "time": "8:00 am", "place": None},
           {"id": "scB", "title": "Street food", "named": True, "clips": ["market000001", "spare0000001"], "time": "10:00 am", "place": None},
           {"id": "scC", "title": "Afternoon", "named": False, "clips": ["temple000001"], "time": "1:00 pm", "place": None},
           {"id": "scD", "title": "Dinner out", "named": True, "clips": ["dinner000001"], "time": "7:00 pm", "place": None}]
    facts = [{"id": "f1", "kind": "highlight", "scene": "scB", "clips": None, "src": ["market000001", 0, 6], "text": "we waited an hour for these",
              "chip": None, "means": {"highlight": True}, "read": "rules", "said": "typed"},
             {"id": "f2", "kind": "ending", "scene": "scD", "clips": None, "src": ["dinner000001", 0, 6], "text": "", "chip": "quiet",
              "means": {"ending": "quiet"}, "read": "chip", "said": "chip"},
             {"id": "f3", "kind": "about", "scene": "scA", "clips": None, "src": ["hotel0000001", 0, 6], "text": "", "chip": "part",
              "means": {}, "read": None, "said": "chip"}]
    board = copy.deepcopy(s.board)
    board["sound"] = {"off": [], "strips": [{"id": "v1", "path": "/x.wav", "role": "voice", "start": 0.0, "end": 5.0, "at": 40.0, "gain": 1.0, "mute": False}]}
    cs = scenes.cards(board, cat, scs, facts, renamed={"t4"})
    by = {c["id"]: c for c in cs}
    check("a card goes by the board's own name, and offers the Director's where its clips are that scene's",
          by["t2"]["title"] == "Market" and by["t2"]["suggest"] == "Street food")
    check("a part she named herself is offered no other name; nor one the Director could only name by the hour",
          by["t4"]["suggest"] is None and by["t3"]["suggest"] is None and by["t4"]["title"] == "Dinner")
    snap = copy.deepcopy(board)
    snap["beats"][0]["title"] = "Hook"
    n = scenes.name_parts(snap, scs)
    check("a new Make's parts are given the Director's names; an opener and an hour-only scene keep their own",
          [b["title"] for b in snap["beats"]] == ["Hook", "Street food", "Temple", "Dinner out"] and n == 2,
          json.dumps([b["title"] for b in snap["beats"]]))
    named = scenes.cards(snap, cat, scs, facts)
    check("then the card, the timeline and History all use that one name (nothing more to offer)",
          named[1]["title"] == "Street food" and named[1]["suggest"] is None)
    check("what it's for is her words, with the answer's tag", by["t2"]["purpose"]["text"] == "we waited an hour for these"
          and by["t2"]["purpose"]["tag"] == "The highlight", json.dumps(by["t2"]["purpose"]))
    check("a tap with no words is its button", by["t4"]["purpose"] == {"text": "", "tag": "A quiet ending", "fact": "f2", "said": "chip", "read": "chip"},
          json.dumps(by["t4"]["purpose"]))
    check("an answer that changed nothing is still hers", by["t1"]["purpose"]["tag"] == "Just part of the day", json.dumps(by["t1"]["purpose"]))
    check("where she said nothing, no purpose is made up (control)", by["t3"]["purpose"] is None)
    check("seconds, shots and the lock are the board's", by["t2"]["seconds"] == 48.0 and len(by["t2"]["shots"]) == 4 and by["t2"]["locked"]
          and not by["t1"]["locked"] and (by["t2"]["start"], by["t2"]["end"]) == (36.0, 84.0))
    check("the line on screen during a scene is on its card, and only there", by["t4"]["lines"] == ["noodles first"] and by["t2"]["lines"] == [])
    check("her voice over a scene shows on that scene only", by["t2"]["voice"] and not by["t1"]["voice"] and not by["t3"]["voice"])
    board["sound"] = {"off": [], "strips": [], "voice": [{"id": "v2", "file": "0123456789abcdef", "at": 100.0, "dur": 4.0, "gain": 1.0, "mute": False}]}
    by = {c["id"]: c for c in scenes.cards(board, cat, scs, facts)}
    check("so does a take recorded over the video", by["t3"]["voice"] and not by["t2"]["voice"] and not by["t4"]["voice"])


def api() -> None:
    from fastapi.testclient import TestClient
    from test_director import SRCS, WHEN, clip
    from test_projects import wait
    from web.backend import app as backend

    tmp = Path(os.environ["VIBECUT_CACHE"]) / "fixtures"
    tmp.mkdir(parents=True, exist_ok=True)
    paths = [clip(tmp / f"sl-{i}.mp4", 7 + i % 3, SRCS[i], WHEN[i]) for i in range(8)]
    real_cands, real_offline = bed.candidates, llm.interpret_offline
    bed.candidates = lambda pace, own, progress=None: ([], "nothing")

    def make(c, **more):
        job = c.post("/api/make", json={"format": "tall", "look": "cozy", "music": False, **more}).json()
        for _ in range(900):
            if job.get("stage") in ("done", "error"):
                break
            time.sleep(0.25)
            job = c.get(f"/api/make/{job['id']}").json()
        return job

    def same_board(s: dict) -> bool:
        """The cards and the timeline describe one board: same scenes in the
        same order, each card's shots the timeline's, its seconds theirs."""
        cards, items = s["storyboard"]["cards"], s["timeline"]["items"]
        if [c["id"] for c in cards] != list(dict.fromkeys(i["beat_id"] for i in items)):
            return False
        for c in cards:
            mine = [i for i in items if i["beat_id"] == c["id"]]
            if [x["key"] for x in c["shots"]] != [i["key"] for i in mine]:
                return False
            if abs(c["start"] - mine[0]["seq_start"]) > 0.01 or abs(c["end"] - mine[-1]["seq_end"]) > 0.01:
                return False
        return True

    try:
        with TestClient(backend.app) as c:
            c.post("/api/projects", json={"name": "A day"})
            wait(c, c.post("/api/import", json={"paths": paths}).json())
            for rec in backend.CLIPS.values():
                for sh in rec.get("shots", []):
                    sh["utility"] = False
            backend._refresh_catalog()

            print("through the app: the storyboard")
            # she says one thing in the talk, about one scene
            d = c.get("/api/director").json()
            ask = d["asks"][0]
            c.post("/api/director/answer", json={"ask": ask["id"], "text": "my favourite hour of the whole day"})
            job = make(c)
            check("made", job.get("stage") == "done", str(job.get("error")))
            s = c.get("/api/session").json()
            cards = s["storyboard"]["cards"]
            check("a card per part of the board, in step with the timeline", len(cards) == len(s["board"]["beats"]) >= 3 and same_board(s),
                  json.dumps([(x["id"], x["title"], x["seconds"]) for x in cards]))
            day = {x["id"]: x for x in backend.DAY["scenes"]}
            check("parts go by the Director's names for their scenes: on the card, on the board and over the timeline",
                  all(x["title"] == day[x["scene"]]["title"] for x in cards if x["scene"] and day[x["scene"]]["named"] and x["title"] != "Hook")
                  and all(x["suggest"] is None for x in cards)
                  and {i["beat_title"] for i in s["timeline"]["items"]} == {x["title"] for x in cards},
                  json.dumps([(x["title"], x["suggest"]) for x in cards]))
            scene_clips = set(next(x for x in backend.DAY["scenes"] if x["id"] == ask["scene"])["clips"])
            said = [x for x in cards if x["purpose"]]
            check("what she said is on the cards cut from that scene, in her words, and on no other",
                  said and all(x["purpose"]["text"] == "my favourite hour of the whole day" and set(x["clips"]) & scene_clips for x in said)
                  and all(x["purpose"] is None for x in cards if not set(x["clips"]) & scene_clips),
                  json.dumps([(x["title"], x["purpose"]) for x in cards]))
            check("every card has its shots' pictures", all(sh["thumb"] for x in cards for sh in x["shots"]))

            print("through the app: a scene moved")
            order = [x["id"] for x in cards]
            mover = order[-1]
            s = c.post("/api/ops", json={"ops": [{"op": "move_beat", "beat": mover, "to_index": 1}], "label": "You moved a scene"}).json()
            now = [x["id"] for x in s["storyboard"]["cards"]]
            check("the cards and the timeline both show it at its new place",
                  now == [order[0], mover] + order[1:-1] and same_board(s) and [b["id"] for b in s["board"]["beats"]] == now, json.dumps(now))
            c.post(f"/api/turns/{s['turns'][-1]['id']}/toggle", json={})

            print("through the app: lock")
            s = c.get("/api/session").json()
            cards = s["storyboard"]["cards"]
            target = next(x for x in cards[1:] if len(x["shots"]) >= 1)
            other = next(x for x in cards[1:] if x["id"] != target["id"])
            # she trims it her way first, so the scene she locks is not what a Make would cut by itself
            e0 = next(b for b in backend.SESSION.board["beats"] if b["id"] == target["id"])["shots"][0]
            c.post("/api/ops", json={"ops": [{"op": "trim", "shot": e0.get("key") or e0["id"], "edge": "out", "to": round(e0["end"] - 0.7, 3)}],
                                     "label": "You trimmed a shot"})
            s = c.post("/api/ops", json={"ops": [{"op": "lock_scene", "beat": target["id"], "on": True}], "label": "You locked a scene"}).json()
            check("locked: the board, the card and the log say so",
                  s["board"]["locked"] == [target["id"]] and next(x for x in s["storyboard"]["cards"] if x["id"] == target["id"])["locked"]
                  and "Locked" in s["turns"][-1]["lines"][0]["text"], json.dumps(s["turns"][-1]["lines"]))
            held = copy.deepcopy(next(b for b in backend.SESSION.board["beats"] if b["id"] == target["id"]))

            def held_now() -> dict | None:
                return next((b for b in backend.SESSION.board["beats"] if b["id"] == target["id"]), None)

            print("through the app: a chat answer")
            llm.interpret_offline = lambda msg, cat, session, rules="": {
                "reply": "", "ops": [{"op": "drop_beat", "beat": target["id"]}, {"op": "retitle_beat", "beat": other["id"], "title": "Renamed by chat"}]}
            s = c.post("/api/chat", json={"message": "cut that scene and rename the other"}).json()
            turn = s["turns"][-1]
            check("aimed at the locked scene: skipped, with the reason shown on the turn",
                  held_now() == held and len(turn["skipped"]) == 1 and "that scene is locked" in turn["skipped"][0], json.dumps(turn["skipped"]))
            check("the rest of the answer landed (control)", next(b for b in s["board"]["beats"] if b["id"] == other["id"])["title"] == "Renamed by chat")
            llm.interpret_offline = real_offline

            print("through the app: a hand edit")
            k = held["shots"][0]
            n_turns = len(s["turns"])
            hand = [{"op": "trim", "shot": k.get("key") or k["id"], "edge": "out", "to": round(k["end"] - 0.5, 3)}]
            s = c.post("/api/ops", json={"ops": hand, "label": "You trimmed a shot"}).json()
            check("asks first: the scene is named, nothing landed, no turn was added",
                  s.get("locked_ask") == [held["title"]] and held_now() == held and len(s["turns"]) == n_turns, json.dumps(s.get("locked_ask")))
            s = c.post("/api/ops", json={"ops": hand, "label": "You trimmed a shot", "over_lock": True}).json()
            check("with her yes it lands as a turn, and the scene stays locked",
                  "locked_ask" not in s and held_now()["shots"][0]["end"] == hand[0]["to"] and s["board"]["locked"] == [target["id"]]
                  and not s["turns"][-1]["skipped"])
            c.post(f"/api/turns/{s['turns'][-1]['id']}/toggle", json={})
            check("and undoes like any turn", held_now() == held)

            print("through the app: the Length slider")
            total = sum(x["seconds"] for x in c.get("/api/session").json()["storyboard"]["cards"])
            s = c.post("/api/length", json={"seconds": max(6.0, total * 0.5)}).json()
            after = sum(x["seconds"] for x in s["storyboard"]["cards"])
            check("shorter by the rest of the video; the locked scene is as it was", held_now() == held and after < total - 1, f"{total:.1f} -> {after:.1f}")
            check("it was one turn, and undoes", s["turns"][-1]["text"].startswith("Make it about"))
            c.post(f"/api/turns/{s['turns'][-1]['id']}/toggle", json={})
            check("undone: the video is its length again", abs(sum(x["seconds"] for x in c.get("/api/session").json()["storyboard"]["cards"]) - total) < 0.01)

            print("through the app: make it again")
            before = copy.deepcopy(backend.SESSION.board)
            words_before = [o["text"] for o in c.get("/api/session").json()["overlays"]["items"]]
            job = make(c, look="clean")
            s = c.get("/api/session").json()
            made = next(t for t in reversed(s["turns"]) if t["text"] == backend.MAKE_TEXT)
            check("made, and nothing was skipped", job.get("stage") == "done" and not made["skipped"], str(job.get("error")) + json.dumps(made["skipped"]))
            check("the locked scene is in the new video exactly as it was, and still locked", held_now() == held and s["board"]["locked"] == [target["id"]])
            held_clips = {e["id"].split(":")[0] for e in held["shots"]}
            rest = [e["id"].split(":")[0] for b in backend.SESSION.board["beats"] if b["id"] != target["id"] for e in b["shots"]]
            check("the rest was cut again around it, from the other clips: nothing it shows plays twice",
                  rest and not (set(rest) & held_clips) and backend.SESSION.board is not before
                  and made["id"] != next(t for t in s["turns"] if t["text"] == backend.MAKE_TEXT)["id"], json.dumps(rest))
            check("the reply says what was kept", "as you locked it" in made["reply"] and held["title"] in made["reply"], made["reply"][-160:])
            check("the cards and the timeline still describe one board", same_board(s))
            del words_before
            # control: unlocked, the same Make is free to recut that scene's clips
            c.post("/api/ops", json={"ops": [{"op": "lock_scene", "beat": target["id"], "on": False}], "label": "You unlocked a scene"})
            job = make(c, look="cozy")
            s = c.get("/api/session").json()
            mine = [b for b in backend.SESSION.board["beats"] if held_clips & {e["id"].split(":")[0] for e in b["shots"]}]
            check("unlocked, a new Make no longer carries it: nothing is locked and her trim is gone from that scene (control)",
                  job.get("stage") == "done" and s["board"]["locked"] == [] and held not in mine,
                  json.dumps([[(e["id"], e["start"], e["end"]) for e in b["shots"]] for b in mine]))

            print("through the app: split and join")
            s = c.get("/api/session").json()
            big = next((x for x in s["storyboard"]["cards"] if len(x["shots"]) >= 2), None)
            if big is None:
                print("  SKIP  no scene with two shots in this cut")
            else:
                n = len(s["storyboard"]["cards"])
                s = c.post("/api/ops", json={"ops": [{"op": "split_beat", "shot": big["shots"][1]["key"]}], "label": "You split a scene"}).json()
                check("split: one more card, the timeline unchanged in what plays", len(s["storyboard"]["cards"]) == n + 1 and same_board(s))
                s = c.post("/api/ops", json={"ops": [{"op": "merge_beats", "beat": big["id"]}], "label": "You joined two scenes"}).json()
                check("joined: back to as many cards", len(s["storyboard"]["cards"]) == n and same_board(s))
    finally:
        bed.candidates, llm.interpret_offline = real_cands, real_offline


def whole_scene() -> None:
    """The default lock holds the scene as approved, part by part; a
    narrower lock is her explicit choice; what is one per video can't be
    changed over a locked scene by an AI's turn."""
    fx = lambda b, k: {key: e for key, e in ((bd.key(e), e) for bt in b["beats"] for e in bt["shots"])}[k]  # noqa: E731

    print("the whole scene is held, not only its shots")
    s, cat = locked_session()
    every = [{"op": "set_shot", "shot": bd.key(e), "effect": "glow", "brightness": 0.2, "gain": 0.5}
             for bt in s.board["beats"] for e in bt["shots"]]
    t = s.add({"kind": "chat", "text": "glow on everything, brighter, quieter", "ops": copy.deepcopy(every)}, cat, mk)
    inside = [e for e in part(s.board, "t2")["shots"]]
    outside = [e for bt in s.board["beats"] if bt["id"] != "t2" for e in bt["shots"]]
    check("an effect, a colour and a volume asked for on every shot land everywhere but the locked scene",
          all("effect" not in e and "brightness" not in e and "gain" not in e for e in inside)
          and all(e.get("effect") == "glow" and e.get("brightness") == 0.2 and e.get("gain") == 0.5 for e in outside),
          f"{sum('effect' in e for e in inside)} of {len(inside)} locked shots changed")
    check("said once, naming the scene and what of it was kept", len(t.skipped) == 1 and "Market" in t.skipped[0] and "that scene is locked" in t.skipped[0],
          str(t.skipped))
    for part_, op in (("its colour", {"brightness": 0.3}), ("its sound", {"mute": True}), ("its effects and transitions", {"effect": "vhs"}),
                      ("its shots and cuts", {"mirror": True})):
        t = s.add({"kind": "chat", "text": "one", "ops": [{"op": "set_shot", "shot": "market000001:1", **op}]}, cat, mk)
        check(f"alone, {list(op)[0]} on a locked shot is refused as {part_}", len(t.skipped) == 1 and part_ in t.skipped[0], str(t.skipped))
    s2, cat2 = session()
    s2.add({"kind": "direct", "text": "lock", "ops": [{"op": "lock_scene", "beat": "t2", "on": True, "keep": ["cuts", "type"]}]}, cat2, mk)
    t2 = s2.add({"kind": "chat", "text": "glow", "ops": copy.deepcopy(every)}, cat2, mk)
    check("control, a lock she narrowed to its shots and words: the same answer lands on its shots too, and a trim is still refused",
          not t2.skipped and all(e.get("effect") == "glow" for e in part(s2.board, "t2")["shots"])
          and s2.board.get("lock_parts") == {"t2": ["cuts", "type"]}
          and s2.add({"kind": "chat", "text": "trim", "ops": [{"op": "trim", "shot": "market000001:1", "edge": "out", "to": 20.0}]}, cat2, mk).skipped,
          json.dumps(s2.board.get("lock_parts")))
    check("a lock on a part that isn't one is refused",
          bd.applied(s2.board, [{"op": "lock_scene", "beat": "t3", "on": True, "keep": ["vibes"]}], cat2, PROPOSALS).get("locked") == ["t2"])

    print("her voice, the sound on a strip, a graphic over it")
    s, cat = session()
    s.add({"kind": "direct", "text": "dress the market", "ops": [
        {"op": "add_voice", "voice": "0123456789ab", "at": 40.0, "dur": 6.0},              # the market plays 36-84
        {"op": "extract_audio", "shot": "market000001:2"},
        {"op": "add_graphic", "piece": "sparkles", "start": 50.0},
        {"op": "set_transition", "shot": "market000001:0", "kind": "dissolve"},
        {"op": "lock_scene", "beat": "t2", "on": True}]}, cat, mk)
    voice = s.board["sound"]["voice"][0]["id"]
    strip = s.board["sound"]["strips"][0]["id"]
    art = (s.board.get("graphics") or [{}])[0].get("id")
    check("(the scene has a voice, a sound strip, a graphic and a transition, and is locked)",
          bool(voice and strip and art) and bd.locked(s.board) == ["t2"] and (s.board.get("picture_joins") or {}).get("market000001:0"))
    was = copy.deepcopy(s.board)
    asks = [("your voice over it", {"op": "edit_audio", "audio": voice, "at": 100.0}),
            ("your voice over it", {"op": "drop_audio", "audio": voice}),
            ("its sound", {"op": "edit_audio", "audio": strip, "gain": 0.2}),
            ("its graphics", {"op": "drop_graphic", "graphic": art}),
            ("its effects and transitions", {"op": "set_transition", "shot": "market000001:0", "kind": "cut"})]
    for part_, op in asks:
        t = s.add({"kind": "chat", "text": "x", "ops": [copy.deepcopy(op)]}, cat, mk)
        check(f"{op['op']} on it is refused as {part_}", len(t.skipped) == 1 and part_ in t.skipped[0] and s.board == was, str(t.skipped))
    t = s.add({"kind": "direct", "text": "drop a shot before it", "ops": [{"op": "drop_shot", "shot": "hotel0000001:0"}]}, cat, mk)
    check("a cut before the scene would slide it out from under her voice (the voice stays at its place in the edit): refused, as her voice over it",
          len(t.skipped) == 1 and "your voice over it" in t.skipped[0] and s.board == was, str(t.skipped))
    t = s.add({"kind": "direct", "text": "drop it, sound moving with the picture",
               "ops": [{"op": "drop_shot", "shot": "hotel0000001:0", "ripple": True}]}, cat, mk)
    v = s.board["sound"]["voice"][0]
    check("the same cut asked to carry the sound with the picture lands: the scene is 12 s earlier and her voice is still 4 s into it",
          not t.skipped and bd.locked(s.board) == ["t2"] and v["at"] == 28.0 and s.board["sound"]["strips"][0]["at"] == 48.0,
          f"voice at {v['at']}, strip at {s.board['sound']['strips'][0]['at']}")
    s.toggle(t.id, cat, mk)
    s5, cat5 = locked_session()
    t = s5.add({"kind": "direct", "text": "drop a shot before it", "ops": [{"op": "drop_shot", "shot": "hotel0000001:0"}]}, cat5, mk)
    check("control, a locked scene with nothing over it: a cut before it lands (the lock holds what is in the scene, not where it sits)",
          not t.skipped and bd.locked(s5.board) == ["t2"])
    t = s.add({"kind": "direct", "text": "move her voice", "ops": [{"op": "edit_audio", "audio": voice, "at": 60.0, "over_lock": True}]}, cat, mk)
    check("with her own yes the voice moves, and the scene stays locked as she now has it",
          not t.skipped and s.board["sound"]["voice"][0]["at"] == 60.0 and bd.locked(s.board) == ["t2"])

    print("what an edit leaves behind is said")
    s, cat = session()
    s.add({"kind": "direct", "text": "voice and music", "ops": [{"op": "add_voice", "voice": "0123456789ab", "at": 40.0, "dur": 6.0},
                                                               {"op": "set_music", "track": "x1", "in": 0.0, "gain": 0.8}]}, cat, mk)
    t = s.add({"kind": "direct", "text": "drop a shot before it", "ops": [{"op": "drop_shot", "shot": "hotel0000001:0"}]}, cat, mk)
    said = [l["text"] for l in t.lines]
    check("a cut earlier on: the voice stayed, the music stayed, and the turn says both",
          s.board["sound"]["voice"][0]["at"] == 40.0 and any("Your voice stayed where it was" in x for x in said) and any("The music stayed where it was" in x for x in said),
          " | ".join(said))
    s.toggle(t.id, cat, mk)
    t = s.add({"kind": "direct", "text": "drop a shot after it", "ops": [{"op": "drop_shot", "shot": "dinner000001:2"}]}, cat, mk)
    said = [l["text"] for l in t.lines]
    check("control, a cut after the voice: it is over the same picture, so only the music is mentioned",
          not any("Your voice" in x for x in said) and any("The music stayed" in x for x in said), " | ".join(said))
    s.toggle(t.id, cat, mk)
    t = s.add({"kind": "direct", "text": "ripple", "ops": [{"op": "drop_shot", "shot": "hotel0000001:0", "ripple": True}]}, cat, mk)
    said = [l["text"] for l in t.lines]
    check("control, the same cut carrying the sound: the voice moved with its shot, so it isn't said to have stayed",
          s.board["sound"]["voice"][0]["at"] == 28.0 and not any("Your voice stayed" in x for x in said), " | ".join(said))
    s.toggle(t.id, cat, mk)
    t = s.add({"kind": "direct", "text": "slow the shot it is over", "ops": [{"op": "set_shot", "shot": "market000001:0", "speed": 0.5, "ripple": True}]}, cat, mk)
    check("carried through a speed change: 4 s into the shot is 8 s in at half speed, the same moment of it",
          s.board["sound"]["voice"][0]["at"] == 44.0, str(s.board["sound"]["voice"][0]["at"]))

    print("what is one for the whole video")
    for name, op in (("the look", {"op": "set_look", "look": "hype"}), ("the caption style", {"op": "overlay_style", "template": "bold"}),
                     ("one transition for every cut", {"op": "set_transition", "all": True, "kind": "dissolve"}),
                     ("the music", {"op": "set_music", "track": "x1", "in": 0.0, "gain": 0.8})):
        s, cat = locked_session()
        was = copy.deepcopy(s.board)
        t = s.add({"kind": "chat", "text": "change it all", "ops": [copy.deepcopy(op)]}, cat, mk)
        check(f"an AI's turn can't change {name} over a locked scene, and says why",
              s.board == was and len(t.skipped) == 1 and "Market" in t.skipped[0] and name in t.skipped[0] and "whole video" in t.skipped[0], str(t.skipped))
        t = s.add({"kind": "direct", "text": "her own pick", "ops": [copy.deepcopy(op)]}, cat, mk)
        check(f"control, her own hand: {name} changes for the whole video", not t.skipped and s.board != was, str(t.skipped))
        s3, cat3 = session()
        s3.add({"kind": "direct", "text": "lock", "ops": [{"op": "lock_scene", "beat": "t2", "on": True, "keep": ["cuts"]}]}, cat3, mk)
        t = s3.add({"kind": "chat", "text": "change it all", "ops": [copy.deepcopy(op)]}, cat3, mk)
        check(f"control, a lock that holds only its shots: the AI's turn changes {name}", not t.skipped, str(t.skipped))
    s, cat = locked_session()
    t = s.add({"kind": "chat", "text": "one cut", "ops": [{"op": "set_transition", "shot": "temple000001:0", "kind": "dissolve"}]}, cat, mk)
    check("a transition at one cut outside the locked scene is not a whole-video change", not t.skipped, str(t.skipped))


def main() -> int:
    on_board()
    whole_scene()
    api()
    print()
    print("all passed" if not failures else f"{len(failures)} failed: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
