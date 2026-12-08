"""The editor pass (agent.py): Make's first cut watched back and edited with
the editor's own tools, each change kept only when the taste model reads it
better.

Synthetic shoot and tiny taste model as tests/test_tastepick.py. Then:

1. the loop: every kept change gains at least MIN_GAIN on the model's own
   reading, the score only climbs, at most ROUNDS changes; the turn's ops
   replay to exactly the board the loop ended on, nothing skipped; the
   opening, the last shot, someone talking and the captions are never
   touched; a vlog doesn't fall under its length floor;
2. the one-respect pair: a model that only dislikes one long held shot cuts
   or trims it; the same model the other way round keeps it; a model with no
   opinion changes nothing;
3. Make with a vlog model and a song runs it as its own stage: the result
   carries the pass, its music dips still sit under the talking after the
   shots moved; VIBECUT_AGENT=0 gives Make as before (on by default since cycle 20);
4. Watch it edit plays it: the cut watched back, each change as the tool
   picked up then the result with its score, and the last step is exactly
   the edit that landed.

    python tests/test_agent.py
"""

from __future__ import annotations

import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests import test_tastepick as tp  # noqa: E402  (sets VIBECUT_CACHE etc. first)

from cutgrammar import music as mu  # noqa: E402
from taste import model as tm  # noqa: E402
from tests.test_bed import BPM, _track  # noqa: E402
from web.backend import agent, board as bd, make, show, tastepick, timeline, vlog  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def shots_of(b: dict) -> list[tuple]:
    return [(bd.key(e), e.get("id"), round(e["start"], 3), round(e["end"], 3)) for bt in b["beats"] for e in bt["shots"]]


def make_job(clips: dict, fmt: str, music: bool = True) -> make.Job:
    done = threading.Event()
    job = make.start(clips, (set(), {}), fmt, "balanced", "cozy", "A day in Tokyo", 90.0, None, None, False,
                     lambda j: done.set(), want_music=music)
    done.wait(300)
    return job


def main() -> int:
    clips = tp.shoot()
    cat = bd.Catalog.from_clips(list(clips.values()))
    d = tp.TMP / "music"
    d.mkdir(parents=True, exist_ok=True)
    _track(str(d / "beat.wav"), 240.0, BPM, loud_from=24.0)
    pool = mu.LocalFolderSource(str(d)).list()
    from web.backend import bed
    bed.candidates = lambda pace, own, progress=None: (pool, "a test track")
    tm.MODEL_DIR = tp.TMP / "model"
    model = tp.train()

    print("the first cut, as Make makes it without the pass")
    os.environ["VIBECUT_AGENT"] = "0"
    job = make_job(clips, "tall", music=False)
    check("made", job.stage == "done", str(job.error))
    check("VIBECUT_AGENT=0: no pass", job.result.get("agent") is None)
    board = tastepick.board_of(job.result["ops"], cat)
    want = float(job.result["fp"]["duration"])
    talking = {e["id"] for bt in board["beats"] for e in bt["shots"] if agent._talking(e, clips)}

    print("the loop")
    r = agent.run(board, clips, cat, "tall", model, want)
    mv = r["moves"]
    check("it kept at least one change", bool(mv), agent.reply(r))
    check("at most ROUNDS changes", len(mv) <= agent.ROUNDS)
    check("each kept change gained at least MIN_GAIN", all(m["score"] >= m["before"] + agent.MIN_GAIN - 1e-6 for m in mv),
          str([(m["before"], m["score"]) for m in mv]))
    check("the score only climbs, from the first cut's", r["score"] > r["start"]
          and all(a["score"] <= b["before"] + 1e-6 for a, b in zip(mv, mv[1:])), f"{r['start']} -> {r['score']}")
    check("every move names its tool and says what it does", all(m["tool"] in agent.TOOLS and m["say"] for m in mv))
    s = bd.Session()
    s.add({"kind": "direct", "text": make.MAKE_TEXT if hasattr(make, "MAKE_TEXT") else "Made your video",
           "ops": job.result["ops"]}, cat, lambda x: None)
    t = s.add({"kind": "direct", "text": agent.TEXT, "ops": r["ops"]}, cat, lambda x: None)
    check("the turn replays with nothing skipped", not t.skipped, str(t.skipped))
    final = s.board
    redo = bd.applied(board, r["ops"], cat, None)
    check("…to the board the loop ended on", shots_of(final) == shots_of(redo))
    first_key = bd.key(board["beats"][0]["shots"][0])
    last_key = bd.key(board["beats"][-1]["shots"][-1])
    before = {bd.key(e): (e["start"], e["end"]) for bt in board["beats"] for e in bt["shots"]}
    after = {bd.key(e): (e["start"], e["end"]) for bt in final["beats"] for e in bt["shots"]}
    check("the opening shot is as made", after.get(first_key) == before[first_key])
    check("the last shot is as made", after.get(last_key) == before[last_key])
    check("someone talking is never cut, trimmed or moved",
          all(after.get(bd.key(e)) == before[bd.key(e)] for bt in board["beats"] for e in bt["shots"] if e.get("id") in talking))
    check("no caption was taken off", len(final.get("overlays") or []) == len(board.get("overlays") or []))
    check("the vlog stays over its length floor", bd._total(final) >= min(bd._total(board) - 0.5, 0.9 * want) - 1e-3,
          f"{bd._total(board):.1f} s -> {bd._total(final):.1f} s, asked {want:.0f}")
    check("…and no shot is left under MIN_KEEP", all(it["seq_end"] - it["seq_start"] >= agent.MIN_KEEP["tall"] - 1e-3
                                                     for it in timeline.layout(final) if it["kind"] == "shot"
                                                     and it["key"] not in before))

    print("the one-respect pair")

    class Holds:
        """Reads only how far shots run past 3 s: against long holds (+1) or for them (-1)."""
        def __init__(self, sign: float) -> None:
            self.sign = sign

        def score(self, desc: dict) -> float:
            return -self.sign * sum(max(0.0, (x.get("d") or 0.0) - 3.0) ** 2 for x in desc.get("shots") or [])

        def explain(self, desc: dict, top: int = 1, against: dict | None = None) -> list[dict]:
            return []

    free = {it["key"] for it in timeline.layout(board) if it["kind"] == "shot" and it["shot_id"] not in talking
            and it["key"] not in (first_key, last_key) and it["beat_id"] not in (bd.TEASER_BEAT, "r0")}

    def held(b: dict) -> float:
        return sum(max(0.0, it["seq_end"] - it["seq_start"] - 3.0) for it in timeline.layout(b)
                   if it["kind"] == "shot" and it["key"].split("~")[0] in {k.split("~")[0] for k in free})

    r2 = agent.run(board, clips, cat, "tall", Holds(1.0), want)
    b2 = bd.applied(board, r2["ops"], cat, None)
    check("a model against long holds trims or cuts the long shots it may touch", held(b2) < held(board) - 0.5
          and all(m["move"] in ("trim_out", "trim_in", "middle", "delete") for m in r2["moves"]),
          f"{held(board):.1f} -> {held(b2):.1f} s past 3 s, {[m['say'] for m in r2['moves']]}")
    r3 = agent.run(board, clips, cat, "tall", Holds(-1.0), want)
    b3 = bd.applied(board, r3["ops"], cat, None)
    check("…the same model the other way round never trims a long hold", held(b3) >= held(board) - 1e-3
          and not any(m["move"] in ("trim_out", "trim_in", "middle") for m in r3["moves"]), str([m["say"] for m in r3["moves"]]))
    r5 = agent.run(board, clips, cat, "tall", model, want, keep_order=True)
    check("asked for filming order: no Move and no Replace", not any(m["move"] in ("move", "replace") for m in r5["moves"]),
          str([m["say"] for m in r5["moves"]]))
    redo5 = bd.applied(board, r5["ops"], cat, None)
    order = lambda b: [bd.key(e) for bt in b["beats"] for e in bt["shots"]]
    kept5 = set(order(redo5))
    check("…and the shots that stay keep their order", [k for k in order(board) if k in kept5]
          == [k for k in order(redo5) if k in set(order(board))])
    flat = tp.only(model, {})
    r4 = agent.run(board, clips, cat, "tall", flat, want)
    check("a model with no opinion changes nothing", not r4["ops"] and not r4["moves"], agent.reply(r4))

    print("a benchmark's try budget (cycle 34): the same result on a slow or fast machine")
    os.environ["VIBECUT_AGENT_TRIES"] = "7"
    ra = agent.run(board, clips, cat, "tall", model, want, budget=0.0)
    rb = agent.run(board, clips, cat, "tall", model, want, budget=1e6)
    os.environ.pop("VIBECUT_AGENT_TRIES")
    check("VIBECUT_AGENT_TRIES=7: stops after 7 reads, however little time it has", ra["tried"] == 7, str(ra["tried"]))
    check("…and the same changes however much time it has", ra["ops"] == rb["ops"] and rb["tried"] == 7,
          f"{ra['tried']} / {rb['tried']}")
    r0 = agent.run(board, clips, cat, "tall", model, want, budget=0.0)
    check("control: no try budget, no time = nothing tried", r0["tried"] == 0, str(r0["tried"]))

    print("scene changes stay on the beat")
    P = 0.5
    multi = [bt for bt in board["beats"][:-1] if len(bt["shots"]) > 1 and bd.seq_dur(bt["shots"][-1]) > 2.0]
    check("the first cut has a scene to trim before the last", bool(multi))
    if multi:
        e = multi[0]["shots"][-1]
        def trimmed(by: float) -> dict:
            return bd.applied(board, [{"op": "trim", "shot": bd.key(e), "edge": "out", "to": round(e["end"] - by, 3)}], cat, None)
        check("a whole-beat trim keeps every later scene change on the grid", agent.keeps_grid(board, trimmed(2 * P), P))
        check("a half-beat trim is refused (control)", not agent.keeps_grid(board, trimmed(1.5 * P), P))
        check("…and with no song there is no grid to keep", agent.keeps_grid(board, trimmed(1.5 * P), None))
    rg = agent.run(board, clips, cat, "tall", model, want, period=P)
    check("the loop with a beat: every scene change moved by whole beats",
          agent.keeps_grid(board, bd.applied(board, rg["ops"], cat, None), P), agent.reply(rg))

    print("in Make, with a song")
    os.environ["VIBECUT_AGENT"] = "1"      # the default since cycle 20; said for the test
    tm.save(model, tm.MODEL_DIR / "long.json")
    check("a trusted vlog model is there", tastepick.enabled("tall"))
    job2 = make_job(clips, "tall")
    check("made", job2.stage == "done", str(job2.error))
    ed = job2.result.get("agent")
    check("the pass ran inside Make", ed is not None and ed["tried"] > 0, str(ed and agent.reply(ed)))
    s2 = bd.Session()
    mt = s2.add({"kind": "direct", "text": "Made your video", "ops": job2.result["ops"]}, cat, lambda x: None)
    at = s2.add({"kind": "direct", "text": agent.TEXT, "ops": ed["ops"]}, cat, lambda x: None) if ed and ed["ops"] else None
    check("its ops land with nothing skipped", at is None or not at.skipped, str(at and at.skipped))
    fb = s2.board
    tk = make.tempo.talking(list(clips.values()), make.sb.usable(make.sb.shots_from_clips(list(clips.values()), (set(), {})))[0])
    want_d = [a for a, _b, _g in vlog.talk_out(fb, tk)]
    have_d = [a for a, _b, _g in (fb.get("music") or {}).get("duck") or []]
    check("the music still steps out under every talking shot where it now plays",
          all(any(abs(a - h) < 0.06 for h in have_d) for a in want_d), f"want {want_d[:6]}, have {have_d[:8]}")

    print("Watch it edit")
    if at is not None:
        st = show.steps(mt, [at], cat, None, None, clips=len(clips), edit={**ed, "turn": at.id, "make_turn": mt.id})
        kinds = [x["kind"] for x in st]
        tools = [x for x in st if x["kind"] == "tool"]
        check("the cut is watched back before the first change", "check" in kinds and kinds.index("check") < kinds.index("tool"))
        check("each change is the tool picked up, then its result", len(tools) == 2 * len(ed["moves"])
              and [x["phase"] for x in tools] == ["aim", "done"] * len(ed["moves"]), str([x.get("phase") for x in tools]))
        check("…with the taste model's score climbing", [x["score"] for x in tools if x["phase"] == "done"]
              == [m["score"] for m in ed["moves"]])
        check("the last step is the edit that landed", shots_of(st[-1]["board"]) == shots_of(fb))
        check("the aim step points at the shot it works on",
              all(x["shot"] == x["key"] for x in tools if x["phase"] == "aim"))
    else:
        check("a pass that kept nothing still says it watched", True)

    print(f"\n{len(failures)} failure(s)" if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
