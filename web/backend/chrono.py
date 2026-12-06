"""In the order it was filmed: the creator's word for the whole video.

sarah, 2026-12-06, typed into the Story talk: "can you not just follow
chronological order". The talk had no way to hear that: free words were
read only for a highlight, a scene to leave out or a quiet ending, and the
app moved on to its next question. Nothing in the cut changed.

What "in order" undoes, and only that: a vlog's teaser (glimpses of later
moments before the title), the hook lifted out of its stop to open the
video, a short's strongest moment moved to the end of its stop, and the
reordering inside a stop (wide -> medium -> close, setup / steps / payoff).
What is kept: which moments are in it and for how long, the music, the
words. The first shot of the day opens the video, so the title still sits
over the opening and the music still drops after it.

Two entry points: `plan` for a Make (make.start, before the music cuts it
to the beat) and `ops` for a cut that already exists (move_shot /
move_beat / drop_beat, one undoable turn; a locked scene keeps its place
and its order).
"""

from __future__ import annotations

import copy
from datetime import datetime, timedelta

from . import board as bd
from . import select as sel

OPENERS = ("Hook", "Opening", "Coming up")   # parts that are a role in the video, not a stop of the day (scenes.OPENERS)
_NEVER = datetime.max


def _at(shot, start: float) -> tuple:
    """When this moment was filmed: the shot's time plus how far into it the
    window starts; a clip with no time goes after the ones that have one,
    in file order."""
    if shot is None:
        return (_NEVER, 0, start)
    w = shot.when
    off = max(0.0, float(start) - float(shot.start))
    return ((w + timedelta(seconds=off)) if w else _NEVER, shot.order, float(start))


def pick_at(p: sel.Pick) -> tuple:
    return _at(p.shot, p.start)


def plan(plan_: sel.Plan, chapters: list | None = None) -> bool:
    """Put a Make's plan in filming order, in place. Returns whether
    anything moved. With AI chapters the chapters move with their picks and
    no hook is made (each chapter carries its own heading)."""
    before = [id(p) for p in plan_.picks]
    moved_out = bool(plan_.teaser)
    plan_.teaser = []
    sess = plan_.sessions
    if not sess:
        sess.append([])
        plan_.titles.append("")
    for p in plan_.hook:
        sess[_home(sess, pick_at(p), p.session)].append(p)
    plan_.hook = []
    for s in sess:
        s.sort(key=pick_at)
    order = sorted(range(len(sess)), key=lambda i: pick_at(sess[i][0]) if sess[i] else (_NEVER, 1 << 30, 0.0))
    plan_.sessions = [sess[i] for i in order]
    plan_.titles = [plan_.titles[i] if i < len(plan_.titles) else "" for i in order]
    if chapters is not None and len(chapters) == len(order):
        chapters[:] = [chapters[i] for i in order]
    if chapters is None:
        first = next((s for s in plan_.sessions if s), None)
        if first:
            # the day's first shot opens the video: the title over it, the music's drop after it
            p = first.pop(0)
            p.role = "hook"
            p.why = (p.why + "; the first thing you filmed, as you asked").strip("; ")
            plan_.hook = [p]
    after = [id(p) for p in plan_.picks]
    if after != before or moved_out:
        plan_.notes.append("In the order you filmed it, as you asked.")
        return True
    return False


def _home(sess: list[list[sel.Pick]], t: tuple, fallback: int = 0) -> int:
    """The stop a lifted moment belongs back in: the one whose time span
    holds it, else the nearest by time."""
    spans = [(pick_at(s[0])[0], pick_at(s[-1])[0]) if s else None for s in sess]
    best, gap = None, None
    for i, sp in enumerate(spans):
        if sp is None or sp[0] is _NEVER or t[0] is _NEVER:
            continue
        lo, hi = min(sp), max(sp)
        d = 0.0 if lo <= t[0] <= hi else min(abs((t[0] - lo).total_seconds()), abs((t[0] - hi).total_seconds()))
        if gap is None or d < gap:
            best, gap = i, d
    if best is not None:
        return best
    return fallback if 0 <= fallback < len(sess) else 0


def is_in_order(board: dict, cat: bd.Catalog) -> bool:
    ts = [_at(cat.shots.get(e["id"]), e.get("start", 0.0)) for b in board.get("beats", []) for e in b["shots"]
          if not bd.is_gap(e) and not e.get("teaser")]
    return all(a <= b for a, b in zip(ts, ts[1:]))


def ops(board: dict, cat: bd.Catalog) -> tuple[list[dict], str]:
    """The moves that put a cut that already exists in filming order, and a
    sentence saying what they do. A locked scene, or a part with an empty
    space in it (a voiceover line), stays as she left it."""
    if not board or not board.get("beats"):
        return [], "There's no cut yet; I'll make it in that order."
    held = set(bd.locked(board))
    out: list[dict] = []
    work = copy.deepcopy(board)
    teaser = next((b for b in work["beats"] if b["id"] == bd.TEASER_BEAT and b["id"] not in held), None)
    if teaser is not None:
        out.append({"op": "drop_beat", "beat": teaser["id"]})
        work["beats"].remove(teaser)

    def t_of(e: dict) -> tuple:
        return _at(cat.shots.get(e["id"]), e.get("start", 0.0))

    def movable(b: dict) -> bool:
        return b["id"] not in held and not any(bd.is_gap(e) for e in b["shots"])

    stops = [b for b in work["beats"] if movable(b) and b.get("title") not in OPENERS and b["shots"]]
    for b in [b for b in work["beats"] if movable(b) and b.get("title") in OPENERS]:
        if not stops:
            break                     # nothing to put its shots back into: it is the whole cut
        for e in list(b["shots"]):
            t = t_of(e)
            spans = [(min(t_of(x) for x in s["shots"]), max(t_of(x) for x in s["shots"])) for s in stops]
            home = min(range(len(stops)), key=lambda i: 0 if spans[i][0] <= t <= spans[i][1] else
                       min(_dist(t, spans[i][0]), _dist(t, spans[i][1])))
            b["shots"].remove(e)
            stops[home]["shots"].append(e)
            out.append({"op": "move_shot", "shot": bd.key(e), "beat": stops[home]["id"]})
        work["beats"].remove(b)
    for b in work["beats"]:
        if not movable(b):
            continue
        keys = [bd.key(e) for e in b["shots"]]
        b["shots"].sort(key=t_of)
        new = [bd.key(e) for e in b["shots"]]
        if new != keys:
            out += [{"op": "move_shot", "shot": k, "beat": b["id"], "to_index": i} for i, k in enumerate(new)]
    kept_place = [b for b in work["beats"] if not movable(b)]
    if not kept_place:
        want = sorted(work["beats"], key=lambda b: min((t_of(e) for e in b["shots"]), default=(_NEVER, 1 << 30, 0.0)))
        if [b["id"] for b in want] != [b["id"] for b in work["beats"]]:
            out += [{"op": "move_beat", "beat": b["id"], "to_index": i} for i, b in enumerate(want)]
    if not out:
        return [], "The cut you have is already in the order you filmed it."
    parts = ["I put the cut you have in the order you filmed it"]
    if teaser is not None:
        parts.append("without the preview of later moments at the start")
    said = ", ".join(parts) + "."
    if kept_place:
        said += " Locked scenes and parts with your voiceover gaps kept their place."
    return out, said


def _dist(a: tuple, b: tuple) -> float:
    if a[0] is _NEVER or b[0] is _NEVER:
        return float(abs(a[1] - b[1])) * 1e6
    return abs((a[0] - b[0]).total_seconds())
