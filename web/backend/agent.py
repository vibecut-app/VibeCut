"""The editor pass: VibeCut watches its own first cut back and edits it.

sarah, 2026-12-01: "we need a type of model that is smart enough to learn"
and 2026-12-03: clips dragged in, every shot popping onto the timeline, the
tools seen being used, "as if ai is using the tools like an editor instead of
just giving final product". Make builds a first cut by rules (beats.py,
select.py, the taste pick). This pass is the loop an editor runs after that:

1. watch it back: the board read as the taste model reads a real vlog
   (taste/describe.from_board), and scored (taste/model.py);
2. try changes with the editor's own tools, each a list of ordinary board
   ops -- Trim an end, Split and cut out a dull middle, Delete a shot, Move
   one along, Replace one with a better take of the same moment;
3. score every try the same way and keep the one that reads most like a
   good edit, only if it beats the cut by MIN_GAIN (tastepick's noise floor);
4. again from there, up to ROUNDS times, stopping as soon as nothing helps.

The rules stay the safety limits: the opening (teaser and hook), someone
talking, a held frame, a shot already sped up or a locked scene are never
touched; a vlog never falls under vlog.LENGTH_OK of what was promised; no
shot ends up under MIN_KEEP; a move that would take a caption or graphic off
the edit is refused. Trims are whole beats when there is a song and no change may move a later
scene change off the beat (`keeps_grid`); the music's dips and sounds are moved with the
shots they belong to (`_retime_music`).

Duplicate is not one of its tools: sarah doesn't want the same shot twice in
an edit (brief.repeat_ops).

Free: no model is called and nothing leaves the computer. The result is one
turn of its own after Make ("Editor pass"), undone on its own; each kept
move, the score before and after it and what the model says it gained are
kept for Watch it edit (show.py), which plays them on the editing page as
tools being used. On by default again since cycle 20 (see `enabled`);
`VIBECUT_AGENT=0` turns it off. Every number is a prior.
"""
from __future__ import annotations

import copy
import os
import statistics
import time

from taste import describe as ds

from . import board as bd, overlays as ov, timeline, intent

TEXT = "Editor pass"     # the turn's text
ROUNDS = 5               # at most this many changes kept [prior]
MIN_GAIN = 0.05          # as tastepick.MIN_GAIN: a hair's breadth on the model's scale is noise [prior]
BUDGET_S = 15.0          # the whole pass stops trying past this, keeping what it has [prior]
# A benchmark sets VIBECUT_AGENT_TRIES to stop after that many changes read instead
# of after BUDGET_S: on time the pass's result moved with the machine's speed (cycle
# 33: 31 tries after a sandbox restart against 57 before, the same first cut, 6.93 /
# 7.71 against 7.57 / 8.09). The app keeps the time budget (0 = time).
def tries_cap_of() -> int:
    try:
        return max(0, int(os.environ.get("VIBECUT_AGENT_TRIES", "0")))
    except ValueError:
        return 0


MAX_TRIES = 36           # changes tried a round at most, cheapest kinds first [prior]
MIN_KEEP = {"short": 0.5, "tall": 1.2, "wide": 1.2}     # no shot left shorter [prior]
LONG = 1.3               # a shot held this many times the edit's median is a trim candidate [prior]
TRIM_SHARE = 0.25        # a trim takes about this much off [prior]
MIDDLE_MIN_S = 4.0       # a shot this long may lose its middle third (a jump cut) [prior]
MAX_HOLD = {"short": 3.5}  # a short holds no moment longer (brief.SHORT_CAP_S) [prior]
EXTEND_MAX = 1.15        # a change may make the video at most this much longer than the first cut [prior]
REPLACE_MAX = 6          # Replace is tried on at most this many shots a round [prior]

TOOLS = ("trim", "split", "delete", "move", "replace")
SAYS = {"trim_out": "Trimming the end of shot {n}", "trim_in": "Trimming the start of shot {n}",
        "middle": "Cutting the slow middle out of shot {n}", "extend": "Letting shot {n} run longer", "delete": "Deleting shot {n}",
        "move": "Moving shot {n} one later", "replace": "Replacing shot {n} with a better take"}
TOOL_OF = {"trim_out": "trim", "trim_in": "trim", "extend": "trim", "middle": "split", "delete": "delete", "move": "move",
           "replace": "replace"}


def enabled() -> bool:
    # off from cycle 17 to 19: the pass's changes read better on the plan while the
    # rendered file scored lower. Cycles 18-19 read the plan as the file's reader
    # does, cycle 20 made that read quick enough (style._SEEN); on the London
    # benchmark, at 15 s, the file then scored higher on both judges (scene grammar
    # 9.58 -> 10.60, beat sheet 4.90 -> 6.36). VIBECUT_AGENT=0 turns it off.
    return os.environ.get("VIBECUT_AGENT", "1") != "0"


def _talking(e: dict, clips: dict) -> bool:
    c = clips.get((e.get("id") or "").split(":")[0]) or {}
    if not (c.get("sound") or {}).get("voice"):
        # no voice reading (the sound classifier is the Mac's): the voiced intervals are
        # then the level alone, which reads a street or a song as words, and every shot
        # was protected as talk (cycle 17: 24 of 24 on the London benchmark, so the pass
        # tried nothing). Make's own talking (tempo.talking) needs the same reading.
        return False
    for a, b in (c.get("signals") or {}).get("voiced") or []:
        if a < e["end"] and b > e["start"]:
            return True
    return False


def _words(board: dict) -> int:
    return len(board.get("overlays") or []) + len(board.get("graphics") or [])


def _round_to(x: float, step: float | None) -> float:
    if not step:
        return x
    return max(step, round(x / step) * step)


def _stand_in(board: dict, cat, sid: str, avoid: set[str]) -> str | None:
    """A take that could stand in for shot `sid`, as board._better_than
    finds one (looks like it, better made), never from a clip the rough cut
    or the creator left out of this video."""
    try:
        cur = cat.get(sid)
    except Exception:  # noqa: BLE001
        return None
    used = bd._on_board(board)
    best, best_v = None, -1e9
    for c in cat.shots.values():
        if c.id in used or c.utility or c.id.split(":")[0] in avoid or c.score <= cur.score:
            continue
        sim = float(cur.vec @ c.vec) if cur.vec.shape == c.vec.shape else 0.0
        v = 0.6 * sim + 0.4 * (c.score - cur.score)
        if v > best_v:
            best, best_v = c.id, v
    return best


def candidates(board: dict, clips: dict, cat, fmt: str, period: float | None,
               avoid: set[str] | None = None) -> list[dict]:
    """The changes worth trying on this board: {"move": kind, "key", "ops"}.
    Ops name shots by the keys the board has now, so they replay exactly.
    `avoid`: clip ids left out of this video (never brought in by Replace)."""
    avoid = avoid or set()
    items = [it for it in timeline.layout(board) if it["kind"] == "shot"]
    if not items:
        return []
    durs = [it["seq_end"] - it["seq_start"] for it in items]
    med = statistics.median(durs)
    step = period if period else None   # whole beats: see keeps_grid
    keep = MIN_KEEP.get(fmt, 1.2)
    hook_keys = set()
    beats = board.get("beats") or []
    for bt in beats:
        if bt["id"] in (bd.TEASER_BEAT, "r0"):
            hook_keys |= {bd.key(e) for e in bt["shots"]}
    if beats and beats[0]["id"] not in (bd.TEASER_BEAT, "r0") and beats[0]["shots"]:
        hook_keys.add(bd.key(beats[0]["shots"][0]))      # whatever opens the video stays
    if beats and beats[-1]["shots"]:
        hook_keys.add(bd.key(beats[-1]["shots"][-1]))    # and whatever ends it (a quiet ending, a sign-off)
    locked = bd.locked_keys(board)
    trims, middles, deletes, moves, replaces = [], [], [], [], []
    for bt in beats:
        if bt["id"] in (bd.TEASER_BEAT, "r0") or bt["id"] in (board.get("locked") or []):
            continue
        shots = bt["shots"]
        for i, e in enumerate(shots):
            k = bd.key(e)
            if (k in hook_keys or k in locked or bd.is_gap(e) or bd.is_freeze(e) or e.get("teaser")
                    or float(e.get("speed") or 1.0) != 1.0 or e.get("reverse") or _talking(e, clips)):
                continue
            d = bd.seq_dur(e)
            if d >= LONG * med and d - keep > (step or 0.2):
                cut = _round_to(TRIM_SHARE * d, step)
                if d - cut >= keep:
                    trims.append({"move": "trim_out", "key": k, "ops": [{"op": "trim", "shot": k, "edge": "out",
                                                                          "to": round(e["end"] - cut, 3)}]})
                    trims.append({"move": "trim_in", "key": k, "ops": [{"op": "trim", "shot": k, "edge": "in",
                                                                         "to": round(e["start"] + cut, 3)}]})
            try:
                room = cat.get(e["id"]).end - e["end"] if cat is not None else 0.0
            except Exception:  # noqa: BLE001
                room = 0.0
            grow = min(room, _round_to(TRIM_SHARE * d, step))
            if grow >= (step or 0.3) - 1e-6 and d + grow <= MAX_HOLD.get(fmt, 1e9):
                # an editor lets a shot breathe as often as they cut one short: a held
                # moment after a quick run is what good vlogs do (the taste model's run_then_hold)
                trims.append({"move": "extend", "key": k, "ops": [{"op": "trim", "shot": k, "edge": "out",
                                                                    "to": round(e["end"] + grow, 3)}]})
            if d >= MIDDLE_MIN_S:
                third = _round_to(d / 3, step)
                a = round(e["start"] + third, 3)
                b = round(min(e["end"] - keep, a + third), 3)
                if b - a >= 0.5:
                    middles.append({"move": "middle", "key": k, "ops": [{"op": "split", "shot": k, "at": a},
                                                                         {"op": "split", "shot": "{second}", "at": b},
                                                                         {"op": "drop_shot", "shot": "{second}"}]})
            if len(shots) >= 3 and 0 < i < len(shots) - 1:
                deletes.append({"move": "delete", "key": k, "ops": [{"op": "drop_shot", "shot": k}]})
            # a part's first shot sets it up and its last pays it off (beats.py): only the steps between move
            if 0 < i < len(shots) - 2 and not bd.is_gap(shots[i + 1]):
                moves.append({"move": "move", "key": k, "ops": [{"op": "move_shot", "shot": k, "beat": bt["id"],
                                                                  "to_index": i + 1}]})
            if e.get("id") and ":" in e["id"] and cat is not None:
                w = _stand_in(board, cat, e["id"], avoid)
                if w is not None:
                    replaces.append((e, {"move": "replace", "key": k,
                                         "ops": [{"op": "swap_shot", "shot": k, "with_shot": w}]}))
    # the weakest-looking shots are the ones worth replacing
    def quality(e: dict) -> float:
        s = cat.shots.get(e.get("id")) if cat is not None else None
        return float(getattr(s, "score", 0.5) or 0.5)
    replaces.sort(key=lambda x: quality(x[0]))
    out = trims + middles + deletes + moves + [r for _, r in replaces[:REPLACE_MAX]]
    return out[:MAX_TRIES]


def _apply(board: dict, ops: list[dict], cat, start: int) -> tuple[dict, list[dict]] | None:
    """The ops on a copy, as recorded (a split's second piece filled in). None when one can't land."""
    b = board
    done: list[dict] = []
    second = None
    for j, op in enumerate(ops, start):
        op = {k: (second if v == "{second}" else v) for k, v in op.items()}
        if op.get("shot") is None:
            return None
        before = bd._keys(b) if op["op"] == "split" else None
        try:
            b, rec = bd.apply(b, copy.deepcopy(op), cat, None, new_id=lambda j=j: f"ag{j}")
        except (bd.OpError, ov.OverlayError, KeyError, ValueError):
            return None
        if before is not None:
            new = bd._keys(b) - before
            second = next(iter(new), None)
        done.append(rec)
    return b, done


def _at(board: dict, t: float) -> tuple[str | None, str | None, float] | None:
    """Edit time t held by its nearest cut: (the shot ending there, the shot
    starting there, seconds from the cut). A dip that eases in before a
    talking shot stays that far before it, whatever happens to the shot
    before."""
    lay = timeline.layout(board)
    if not lay:
        return None
    cuts = [(lay[0]["seq_start"], None, lay[0]["key"])]
    cuts += [(y["seq_start"], x["key"], y["key"]) for x, y in zip(lay, lay[1:])]
    cuts.append((lay[-1]["seq_end"], lay[-1]["key"], None))
    c = min(cuts, key=lambda c: abs(c[0] - t))
    return c[1], c[2], t - c[0]


def _to(board: dict, where: tuple[str | None, str | None, float] | None) -> float | None:
    if where is None:
        return None
    left, right, d = where
    lay = {it["key"]: it for it in timeline.layout(board)}
    if right in lay:
        return round(max(0.0, lay[right]["seq_start"] + d), 3)
    if left in lay:
        return round(max(0.0, lay[left]["seq_end"] + d), 3)
    return None


def _retime_music(before: dict, after: dict) -> dict | None:
    """The set_music op that keeps the music's dips (talk, a scene's swell)
    and its sounds on the shots they were placed for, once the shots
    around them moved. None when there's nothing to move."""
    m = after.get("music") or {}
    if not m.get("track") or not (m.get("duck") or m.get("sfx")):
        return None
    duck = []
    for a, b, g in m.get("duck") or []:
        a2, b2 = _to(after, _at(before, a)), _to(after, _at(before, b))
        if a2 is not None and b2 is not None and b2 > a2:
            duck.append([a2, b2, g])
    sfx = []
    for s in m.get("sfx") or []:
        t = _to(after, _at(before, float(s.get("at", 0.0))))
        if t is not None:
            sfx.append({**s, "at": t})
    if duck == (m.get("duck") or []) and sfx == (m.get("sfx") or []):
        return None
    return {"op": "set_music", **{k: m[k] for k in bd.MUSIC_KEYS if k in m}, "duck": duck, "sfx": sfx}


GRID_TOL = 0.02  # a scene change may drift this far off where the beat had it (s) [prior]


def _scene_starts(board: dict) -> dict[str, float]:
    """Where each part starts on the edit's clock."""
    out: dict[str, float] = {}
    for it in timeline.layout(board):
        if it.get("beat_id") is not None and it["beat_id"] not in out:
            out[it["beat_id"]] = it["seq_start"]
    return out


def keeps_grid(before: dict, after: dict, period: float | None) -> bool:
    """Make puts every scene change on the song's beat (a short counts from the
    drop, a vlog's scenes are whole phrases). A change inside one scene moves
    every later scene change by however much it adds or takes off; that is
    only allowed in whole beats, or the scene changes leave the beat (cycle 21:
    half-beat trims took a short's scene changes from 100% on the beat to 50%)."""
    if not period:
        return True
    a, b = _scene_starts(before), _scene_starts(after)
    for k, t in a.items():
        if k in b:
            off = (b[k] - t) / period
            if abs(off - round(off)) * period > GRID_TOL:
                return False
    return True


def run(board: dict, clips: dict, cat, fmt: str, model, want_s: float = 0.0, period: float | None = None,
        track=None, budget: float = BUDGET_S, avoid: set[str] | None = None, keep_order: bool = False) -> dict:
    """The editor's loop on a copy of `board`. Returns {"ops" (the turn's,
    as recorded), "moves" (each kept change: move, tool, key, say, ops as
    [first, last) into "ops", score before / after, why), "start", "score",
    "tried", "rounds", "elapsed", "stopped" (why it stopped)}. Nothing on
    `board` changes. `keep_order`: she asked for the day in the order it was
    filmed (the Story talk's order "time"), so no Move and no Replace, which
    could bring in a take from another hour."""
    t0 = time.time()
    tries_cap = tries_cap_of()
    keep_min = MIN_KEEP.get(fmt, 1.2)
    total0 = bd._total(board)
    floor = 0.0 if fmt == "short" or not want_s else min(total0 - 0.5, 0.9 * want_s)
    ceiling = EXTEND_MAX * max(total0, want_s if fmt != "short" else 0.0)

    def read(b: dict) -> tuple[dict, float]:
        d = ds.from_board(b, clips, cat, fmt, track=track)
        return d, model.score(d)

    desc, score = read(board)
    start = score
    now = board
    ops: list[dict] = []
    moves: list[dict] = []
    tried = 0
    stopped = "nothing else made it read better"
    for _ in range(ROUNDS):
        best = None
        words = _words(now)
        for c in candidates(now, clips, cat, fmt, period, avoid):
            if keep_order and c["move"] in ("move", "replace"):
                continue
            if tries_cap:
                if tried >= tries_cap:
                    stopped = "out of time"
                    break
            elif time.time() - t0 > budget:
                stopped = "out of time"
                break
            got = _apply(now, c["ops"], cat, len(ops))
            if got is None:
                continue
            b, rec = got
            if intent.hurt(now, b, "machine:agent", cat):
                continue        # the plan meant it, or she did it by hand
            if _words(b) < words or bd._total(b) < floor - 1e-3 or bd._total(b) > ceiling + 1e-3:
                continue
            if not keeps_grid(now, b, period):
                continue
            if any(it["kind"] == "shot" and it["seq_end"] - it["seq_start"] < keep_min - 1e-3
                   for it in timeline.layout(b) if it["key"] in {r.get("shot") for r in rec} | {c["key"]}):
                continue
            tried += 1
            d, s = read(b)
            if best is None or s > best[3]:
                best = (c, b, rec, s, d)
        if best is None or best[3] < score + MIN_GAIN:
            break
        c, b, rec, s, d = best
        n = next((it["n"] for it in timeline.layout(now) if it["key"] == c["key"]), None)
        try:
            why = model.explain(d, top=1, against=desc)
            why = why[0]["says"] if why else ""
        except Exception:  # noqa: BLE001 -- a reason it can't put in words leaves the move
            why = ""
        moves.append({"move": c["move"], "tool": TOOL_OF[c["move"]], "key": c["key"], "n": n,
                      "say": SAYS[c["move"]].format(n=n or ""), "ops": [len(ops), len(ops) + len(rec)],
                      "before": round(score, 3), "score": round(s, 3), "why": why})
        ops += rec
        now, score, desc = b, s, d
        if stopped == "out of time":
            break
    else:
        stopped = "the most changes it makes"
    if ops:
        fix = _retime_music(board, now)
        if fix is not None:
            ops.append(fix)
    return {"ops": ops, "moves": moves, "start": round(start, 3), "score": round(score, 3), "tried": tried,
            "rounds": len(moves), "elapsed": round(time.time() - t0, 2), "stopped": stopped}


def reply(result: dict) -> str:
    """The turn's line, in plain words."""
    mv = result.get("moves") or []
    if not mv:
        return f"Watched the cut back and tried {result.get('tried', 0)} changes; none made it read better, so it stays as made."
    said = "; ".join(m["say"].lower().replace("shot ", "shot ") for m in mv)
    return (f"Watched the cut back and tried {result['tried']} changes. Kept {len(mv)}: {said}. "
            f"Each one made it read more like the good vlogs the taste model learned from.")
