"""Quick edits: one tap on what's wrong with the video, one turn that fixes it.

After a video is made the creator shouldn't need the timeline to say "too
slow". Each word here is a *rule* that reads the edit and returns ordinary
board ops (trim, drop / add a shot, a join's sound, a caption taken off):
the same ops a hand on the timeline or the chat would make, landed by the
caller as one turn, so one Undo takes the whole thing back. No model is
asked. Where a rule finds nothing to change it says so, and hands back a
sentence (`ask`) the chat could try instead, for the page to offer only
when someone answers the chat and the creator agrees to its price.

Two of the eight aren't here because the app already has their engine:
"Change the music" is the song swap (app._swap_ops) and "Try another
direction" another story from the same clips (app.api_quick).

Every number is a prior.
"""

from __future__ import annotations

from . import board as bd
from . import brief

ACTIONS = {
    "too_slow": "Too slow",
    "too_chaotic": "Too chaotic",
    "slideshow": "Feels like a slideshow",
    "personality": "More personality",
    "talking": "More talking",
    "less_text": "Less text",
    "music": "Change the music",
    "direction": "Try another direction",
}
# what the chat is asked when the rule had nothing to change (only ever sent with the creator's yes)
ASK = {
    "too_slow": "This feels too slow. Tighten it: shorter shots where nothing happens, keep anyone talking whole.",
    "too_chaotic": "This feels too chaotic. Calm it down: fewer, longer shots and plain cuts.",
    "slideshow": "This feels like a slideshow. Make it move: cut on movement and vary how long shots are held.",
    "personality": "Give this more personality: more of the person, their reactions and what they say.",
    "talking": "Use more of the moments where someone talks to the camera.",
    "less_text": "Use less text on screen.",
}

FASTER = 0.72        # too slow: every shot keeps this much of its length
MIN_SHOT_S = 0.8     # ...and no shot ends up shorter than this
SLOWER = 1.4         # too chaotic: every shot grows by this much, inside what the rough cut kept
SHORT_S = 1.0        # too chaotic: with nothing left to grow, the shortest shots under this go
STILL = 15.0         # a shot moving less than this reads as a still (vlog.py's own line)
STILL_KEEP = 0.7     # slideshow: a still is held this much of its length
STILL_MIN_S = 1.2
PUSH = 0.06          # slideshow: a still gets a slow push, in and out by turns
ADD_MAX = 3          # personality / talking: at most this many moments come back
BUSY_FX = ("shake", "pulse", "flash", "strobe", "glitch", "disco")
BUSY_JOINS = ("flash", "zoom", "slide_up", "blur", "light_leak")


# Shot ids and caption ids the creator changed by hand (board.hand_touched),
# set by the caller for the one quick edit it runs (under the app's lock).
# A quick edit is a whole-video rule: it plans around what her hand did, as
# it does around a locked scene, and says so (`spared`).
HAND: tuple[set[str], set[str]] = (set(), set())


def _entries(board: dict) -> list[tuple[dict, dict]]:
    held = bd.locked_keys(board)      # a locked scene stays exactly as she left it
    mine = HAND[0]
    return [(bt, e) for bt in board.get("beats", []) for e in bt["shots"]
            if not bd.is_gap(e) and not e.get("freeze") and e.get("id") and bd.key(e) not in held
            and e["id"] not in mine]


def spared(board: dict) -> str:
    """The sentence that says what a quick edit left alone because her hand had been there."""
    on = {e.get("id") for bt in board.get("beats", []) for e in bt["shots"]}
    n = len(HAND[0] & on)
    w = len(HAND[1] & {o.get("id") for o in board.get("overlays") or []})
    parts = [f"{n} shot{'s' * (n != 1)}" if n else "", f"{w} caption{'s' * (w != 1)}" if w else ""]
    parts = [p for p in parts if p]
    if not parts:
        return ""
    return f" The {' and '.join(parts)} you changed by hand stayed as you left {'it' if n + w == 1 else 'them'}."


def _len(board: dict) -> float:
    return sum(bd.seq_dur(e) for bt in board.get("beats", []) for e in bt["shots"])


def _trims(e: dict, a: float, b: float) -> list[dict]:
    """trim ops taking the entry to [a, b] in its clip, widening first so the two never cross."""
    a, b, k = round(a, 3), round(b, 3), bd.key(e)
    moves = [("in", a), ("out", b)] if a < e["end"] else [("out", b), ("in", a)]
    return [{"op": "trim", "shot": k, "edge": edge, "to": to} for edge, to in moves
            if abs(to - e["start" if edge == "in" else "end"]) > 1e-3]


def _around(cat, e: dict, want: float, lo: float, hi: float) -> tuple[float, float]:
    """A window `want` seconds long inside [lo, hi], kept around the shot's best moment."""
    want = min(want, hi - lo)
    c = cat.best_t.get(e["id"], (e["start"] + e["end"]) / 2)
    c = min(max(c, e["start"]), e["end"])
    a = min(max(lo, c - want / 2), hi - want)
    return a, a + want


def too_slow(board: dict, cat, talk: set[str]) -> tuple[list[dict], str]:
    """Every shot shorter, around its best moment; someone talking keeps their sentence."""
    ops, n = [], 0
    for _bt, e in _entries(board):
        d = e["end"] - e["start"]
        if e["id"] in talk or e["id"] not in cat.shots or d <= MIN_SHOT_S + 0.05:
            continue
        a, b = _around(cat, e, max(MIN_SHOT_S, d * FASTER), e["start"], e["end"])
        t = _trims(e, a, b)
        ops += t
        n += bool(t)
    if not ops:
        return [], "Every shot is already as short as it can be without cutting someone off mid-sentence."
    kept = sum(1 for _bt, e in _entries(board) if e["id"] in talk)
    return ops, (f"Tightened {n} shot{'s' * (n != 1)}, each around its best moment"
                 + (f"; the {kept} where someone is talking keep{'s' * (kept == 1)} the whole sentence" if kept else "") + ".")


def too_chaotic(board: dict, cat, windows: dict, talk: set[str]) -> tuple[list[dict], str]:
    """Longer holds inside what the rough cut kept, plain cuts, no effect that
    shakes or flashes; with nothing left to grow, the shortest shots go."""
    ops, grown = [], 0
    for _bt, e in _entries(board):
        src = cat.shots.get(e["id"])
        if src is None or e.get("teaser"):
            continue
        lo, hi = windows.get(e["id"], (src.start, src.end))
        lo, hi = min(lo, e["start"]), max(hi, e["end"])
        d = e["end"] - e["start"]
        if hi - lo <= d + 0.15:
            continue
        a, b = _around(cat, e, d * SLOWER, lo, hi)
        t = _trims(e, min(a, e["start"]), max(b, e["end"]))
        ops += t
        grown += bool(t)
    calmed = 0
    for _bt, e in _entries(board):
        fx = {}
        if e.get("effect") in BUSY_FX:
            fx["effect"] = None
        if e.get("punch"):
            fx["punch"] = 0
        if fx:
            ops.append({"op": "set_shot", "shot": bd.key(e), **fx})
            calmed += 1
    plain = 0
    if (board.get("picture_all") or {}).get("kind") in BUSY_JOINS and bd.HAND_ALL_JOINS not in HAND[1]:
        ops.append({"op": "set_transition", "all": True, "kind": "cut"})
        plain += 1
    else:
        for k, v in (board.get("picture_joins") or {}).items():
            if (v or {}).get("kind") in BUSY_JOINS and bd.shot_of_key(k) not in HAND[0]:
                ops.append({"op": "set_transition", "shot": k, "kind": "cut"})
                plain += 1
    dropped = 0
    if not grown:
        # nothing to hold longer: the quickest flashes go, never a part's last shot or someone talking
        short = sorted(((e["end"] - e["start"], bt, e) for bt, e in _entries(board)
                        if e["end"] - e["start"] < SHORT_S and e["id"] not in talk and len(bt["shots"]) > 1),
                       key=lambda x: x[0])
        left = {bt["id"]: len(bt["shots"]) for bt in board["beats"]}
        for _d, bt, e in short[:max(1, len(short) // 2)]:
            if left[bt["id"]] > 1:
                ops.append({"op": "drop_shot", "shot": bd.key(e)})
                left[bt["id"]] -= 1
                dropped += 1
    if not ops:
        return [], "The shots are already as long as they were filmed, and the cuts are plain."
    said = [f"held {grown} shot{'s' * (grown != 1)} longer" if grown else "",
            f"took out the {dropped} quickest shot{'s' * (dropped != 1)}" if dropped else "",
            f"took the effects and push-ins off {calmed} shot{'s' * (calmed != 1)}" if calmed else "",
            "made the cuts plain" if plain else ""]
    return ops, _sentence([s for s in said if s])


def slideshow(board: dict, cat, clips: dict, nudge: list[dict]) -> tuple[list[dict], str]:
    """A slideshow is stills held evenly with the sound restarting at every
    cut. So: cuts moved onto movement (`nudge`, the smoother's own ops), the
    sound carried across the cuts inside a part, stills held shorter and
    given a slow push so the picture never sits dead."""
    ops = [o for o in nudge if str(o.get("shot", "")).split("~")[0] not in HAND[0]]
    moved = {o["shot"] for o in ops if o.get("shot")}
    stills = pushed = 0
    k = 0
    for _bt, e in _entries(board):
        src = cat.shots.get(e["id"])
        if src is None or src.activity >= STILL:
            continue
        d = e["end"] - e["start"]
        if bd.key(e) not in moved and d > STILL_MIN_S + 0.1:
            a, b = _around(cat, e, max(STILL_MIN_S, d * STILL_KEEP), e["start"], e["end"])
            t = _trims(e, a, b)
            ops += t
            stills += bool(t)
        if not e.get("punch") and not e.get("effect"):
            ops.append({"op": "set_shot", "shot": bd.key(e), "punch": PUSH if k % 2 == 0 else -PUSH})
            pushed += 1
            k += 1
    carried = 0
    joins = board.get("joins") or {}
    for bt in board.get("beats", []):
        for e, nxt in zip(bt["shots"], bt["shots"][1:]):
            if bd.is_gap(e) or bd.is_gap(nxt) or e.get("freeze") or nxt.get("freeze") or bd.key(e) in joins:
                continue
            if (e.get("speed") or 1) != 1 or (nxt.get("speed") or 1) != 1 or e.get("mute") or bd.key(e) in bd.locked_keys(board) \
                    or e["id"] in HAND[0] or nxt["id"] in HAND[0]:
                continue
            ops.append({"op": "set_join", "shot": bd.key(e), "sound": "carry_out"})
            carried += 1
    if not ops:
        return [], "The cuts already sit on movement and the sound already runs across them."
    n_moved = len(moved)
    said = [f"moved {n_moved} cut{'s' * (n_moved != 1)} onto movement" if n_moved else "",
            f"let the sound run across {carried} cut{'s' * (carried != 1)}" if carried else "",
            f"held {stills} still shot{'s' * (stills != 1)} shorter" if stills else "",
            f"gave {pushed} still shot{'s' * (pushed != 1)} a slow push" if pushed else ""]
    return ops, _sentence([s for s in said if s])


def _put_back(board: dict, cat, pool: list, want, vision: bool, most: int = ADD_MAX) -> tuple[list[dict], list]:
    """add_shot ops for the best left-out moments `want(shot)` scores above
    zero, each where it happened (brief._put_back), never a look-alike of
    something already in."""
    held = set(bd.locked(board))
    beats = [{"id": bt["id"], "title": bt.get("title", ""), "locked": bt["id"] in held,
              "shots": [{"key": bd.key(e), "id": e.get("id"), "len": e["end"] - e["start"], "gap": bool(e.get("gap"))}
                        for e in bt["shots"]]} for bt in board.get("beats", [])]
    hook = 1 if beats and beats[0]["title"] in ("Opening", "Hook", bd.TEASER_BEAT) and len(beats) > 1 else 0
    on = {e["id"] for bt in beats for e in bt["shots"] if e["id"]}
    kept = [cat.shots[i] for i in on if i in cat.shots]
    ranked = sorted(((want(s), s) for s in pool if s.id not in on and s.id in cat.shots and s.end > s.start),
                    key=lambda x: -x[0])
    ops, added = [], []
    for score, s in ranked:
        if score <= 0 or len(added) >= most:
            break
        if vision and any(brief.alike(s, k) for k in kept):
            continue
        op = brief._put_back(beats, hook, cat, s)
        if op is None:
            break
        ops.append(op)
        kept.append(s)
        added.append(s)
    return ops, added


def personality(board: dict, cat, pool: list, talk: set[str], vision: bool) -> tuple[list[dict], str]:
    """More of the person: the left-out moments where they laugh, sing or
    talk to the camera, then where they're simply in the picture."""
    def want(s) -> float:
        why = " ".join(s.worth_why or []).lower()
        return (3.0 if ("laugh" in why or "sing" in why) else 0.0) + (2.0 if s.id in talk else 0.0) \
            + (1.0 if s.faces and s.face_area > 0.02 else 0.0) + (s.worth or 0.0) * 0.5 \
            if (s.id in talk or s.faces or "laugh" in why or "sing" in why) else 0.0
    ops, added = _put_back(board, cat, pool, want, vision)
    if not ops:
        return [], "Every moment with you in it that the clips have is already in the video."
    n = len(added)
    heard = sum(1 for s in added if s.id in talk)
    return ops, (f"Put back {n} moment{'s' * (n != 1)} with you in {'them' if n != 1 else 'it'}"
                 + (f", {heard} where you talk to the camera" if heard else "") + ", each where it happened in the day.")


def talking(board: dict, cat, pool: list, windows: dict, talk: set[str], vision: bool) -> tuple[list[dict], str]:
    """The talking that was left out comes back, and talking already in the
    video gets its whole sentence back where it was cut short."""
    ops, whole = [], 0
    for _bt, e in _entries(board):
        src = cat.shots.get(e["id"])
        if e["id"] not in talk or src is None:
            continue
        lo, hi = windows.get(e["id"], (src.start, src.end))
        t = _trims(e, min(lo, e["start"]), max(hi, e["end"]))
        ops += t
        whole += bool(t)
    more, added = _put_back(board, cat, pool, lambda s: (1.0 + (s.worth or 0.0)) if s.id in talk else 0.0, vision)
    ops += more
    if not ops:
        return [], ("Nobody talks to the camera in these clips." if not talk
                    else "All the talking to the camera that the clips have is already in, whole.")
    n = len(added)
    said = [f"put back {n} moment{'s' * (n != 1)} where someone talks to the camera" if n else "",
            f"gave {whole} talking shot{'s' * (whole != 1)} {'their' if whole != 1 else 'its'} whole sentence back" if whole else ""]
    return ops, _sentence([s for s in said if s])


def less_text(board: dict) -> tuple[list[dict], str]:
    """Fewer captions: of the lines for moments and stops, every other one
    goes; with one or none left, they all go and the title stays; with only
    a title, that goes too."""
    ovs = [o for o in board.get("overlays") or [] if o.get("id") not in HAND[1]]   # lines she wrote stay
    lines = [o for o in ovs if o.get("kind") in ("caption", "part")]
    if len(lines) >= 2:
        gone = lines[1::2]
        return ([{"op": "drop_overlay", "overlay": o["id"]} for o in gone],
                f"Took off {len(gone)} of the {len(lines)} lines; the other{'s' * (len(lines) - len(gone) != 1)} and the title stay.")
    if lines:
        return [{"op": "drop_overlay", "overlay": lines[0]["id"]}], "Took the last line off; only the title is left."
    if ovs:
        return ([{"op": "drop_overlay", "overlay": o["id"]} for o in ovs],
                f"Took the last {len(ovs)} caption{'s' * (len(ovs) != 1)} off. There is no text on the video now.")
    return [], "There is no text on the video."


def _sentence(parts: list[str]) -> str:
    if not parts:
        return ""
    s = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    return s[0].upper() + s[1:] + "."


def lengths(before: dict, after: dict | None) -> str:
    """How long it was and is, said only when it moved."""
    a, b = _len(before), _len(after or before)
    return f" The video is about {brief.say_length(b)} now (was {brief.say_length(a)})." if abs(a - b) >= 1.0 else ""
