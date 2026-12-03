"""A stretch of the edit, changed on its own.

The creator drags a stretch on the timeline (0:12 to 0:18) and says, or
picks, what should change. The change has to land on exactly those seconds:
not on the whole shot the stretch starts in, not on "this part" guessed.

Nothing new is added to the board for this. A stretch is made changeable by
cutting at its two ends where they fall inside a shot (`split`), and then the
change is the ordinary ops on the pieces between: `set_shot` on each for
speed, sound, an effect or colour, `drop_range` to take the stretch out,
`add_overlay` for words over it. One turn, one Undo, replayed like any other.

What a change does outside the stretch is never hidden: slowing six seconds
makes everything after them later, and the music and any sound on its own
strip don't move with the picture. `reach` says so in plain words, from the
boards before and after, never from what a model claims it did.
"""

from __future__ import annotations

from . import board as bd
from . import overlays as ov
from . import timeline as tl

# What can be set on a stretch: the shot fixes that mean something on a few
# seconds of picture. A fade or a push belongs to a whole shot's ends, and a
# turn or a crop on half a shot is a jump the creator didn't ask for.
FIELDS = ("speed", "gain", "mute", "effect", "effect_amount", "brightness", "contrast", "saturation",
          "reverse", "mirror", "stabilize")
STILL = ("speed", "reverse", "stabilize")    # nothing to do on a held frame: it doesn't move
CAPTION_MAX = ov.TEXT_MAX
STALE = "Your edit has changed since you selected that stretch, so nothing was changed. Select the stretch again."


def mmss(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"


def name(u: dict) -> str:
    """The stretch as the creator reads it: "0:12–0:18"."""
    return f"{mmss(u['a'])}–{mmss(u['b'])}"


def clean(change: dict | None) -> dict:
    """Only what a stretch can take, in the board's own terms."""
    c = {k: v for k, v in (change or {}).items() if k in FIELDS and (v is not None or k == "effect")}
    if (change or {}).get("remove"):
        c["remove"] = True
    words = str((change or {}).get("caption") or "").strip()
    if words:
        c["caption"] = words[:CAPTION_MAX]
    return c


def ops(board: dict | None, cat, proposals: dict | None, a: float, b: float, change: dict,
        over_lock: bool = False) -> list[dict]:
    """The board ops that make `change` on the stretch [a, b] and nowhere
    else. Raises tl.RangeError (in the creator's words) when there is nothing
    under it the change could go on. `over_lock`: her own yes to changing a
    scene she locked; every op carries it, and the pieces are found on the
    board as those ops really leave it (a refused cut makes no piece)."""
    yes = {"over_lock": True} if over_lock else {}
    change = clean(change)
    if not change:
        raise tl.RangeError("Nothing to change on that stretch.")
    u = tl.under(board, a, b)
    shots = [p for p in u["pieces"] if p["kind"] == "shot"]
    if change.get("remove"):
        # the whole stretch out, empty spaces in it too; drop_range cuts at both ends itself
        first, last = u["pieces"][0], u["pieces"][-1]
        return [{"op": "drop_range", "from_shot": first["key"], "from_at": round(first["at"][0], 3),
                 "to_shot": last["key"], "to_at": round(last["at"][1], 3), **yes}]
    if not shots:
        raise tl.RangeError("That stretch is an empty space: there's no picture in it to change.")
    out: list[dict] = []
    fx = {k: v for k, v in change.items() if k in FIELDS}
    a2, b2 = u["a"], u["b"]
    if fx:
        out += [{**o, **yes} for o in u["splits"]]
        cut = bd.applied(board, out, cat, proposals)
        keys = []
        for p in tl.under(cut, a, b)["pieces"]:
            one = {k: v for k, v in fx.items() if not (p.get("freeze") and k in STILL)}
            if p["kind"] == "shot" and one:
                out.append({"op": "set_shot", "shot": p["key"], **one, **yes})
            keys.append(p["key"])
        if not any(o["op"] == "set_shot" for o in out):
            raise tl.RangeError("That stretch is a held frame: it doesn't move, so there's nothing there to "
                                + ("speed up or slow down." if "speed" in fx else "change that way."))
        # where the stretch is once the change is on it (a new speed makes it longer or shorter)
        done = bd.applied(board, out, cat, proposals)
        spans = [(it["seq_start"], it["seq_end"]) for it in tl.layout(done) if it["key"] in keys]
        if spans:
            a2, b2 = spans[0][0], spans[-1][1]
    if change.get("caption"):
        # words over the stretch for as long as it lasts, hung off the shot it starts in
        out.append({"op": "add_overlay", "kind": "caption", "text": change["caption"],
                    "start": round(a2, 3), "dur": round(max(0.5, b2 - a2), 3), **yes})
    return out


def after(board: dict | None, done: dict | None, a: float, b: float) -> list[float]:
    """Where the stretch [a, b] of `board` sits on `done` (the board after a
    turn): it starts where it did; its end moves by as much as the video got
    longer or shorter, when that happened inside it."""
    t0 = tl.layout(board)[-1]["seq_end"] if board and tl.layout(board) else 0.0
    items = tl.layout(done)
    t1 = items[-1]["seq_end"] if items else 0.0
    return [round(min(a, t1), 4), round(max(min(a, t1), min(t1, b + (t1 - t0))), 4)]


def _outside(board: dict | None, lo: float, hi: float) -> list[tuple]:
    """The picture between lo and hi of the edit as (shot, source seconds,
    how it's shown), with a shot cut in two read as one: what a viewer sees
    there, whatever keys the board gives the pieces."""
    out: list[list] = []
    for it in tl.layout(board):
        s, e = max(lo, it["seq_start"]), min(hi, it["seq_end"])
        if e - s <= tl.EDGE:
            continue
        look = tuple((f, it[f]) for f in bd.SHOT_FX if f in it and f not in ("fade_in", "fade_out"))
        x, y = sorted((tl.cut_at(it, s), tl.cut_at(it, e)))
        if it["kind"] == "gap" or it.get("freeze"):
            x, y = 0.0, round(e - s, 2)
        if out and out[-1][0] == it["shot_id"] and out[-1][3] == look and abs(out[-1][2] - x) < 0.02 and not it.get("reverse"):
            out[-1][2] = y
        elif out and out[-1][0] == it["shot_id"] and out[-1][3] == look and abs(out[-1][1] - y) < 0.02 and it.get("reverse"):
            out[-1][1] = x
        else:
            out.append([it["shot_id"], x, y, look])
    return [(sid, round(x, 1), round(y, 1), look) for sid, x, y, look in out]


def reach(board: dict | None, done: dict | None, a: float, b: float) -> list[str]:
    """What a turn about the stretch [a, b] changed outside it, in plain
    words, read off the board before and after (so it is true whatever was
    asked and whoever answered). Empty when it stayed inside."""
    if not board or not done:
        return []
    t0, t1 = tl.layout(board)[-1]["seq_end"], (tl.layout(done) or [{"seq_end": 0.0}])[-1]["seq_end"]
    d = t1 - t0
    notes: list[str] = []
    moved = abs(d) > tl.EDGE
    tail = t0 - b > tl.EDGE
    if moved and tail:
        notes.append(f"Everything after {mmss(b)} now starts {abs(d):.1f} s {'later' if d > 0 else 'earlier'}.")
        snd = done.get("sound") or {}
        n = sum(1 for x in (snd.get("strips") or []) + (snd.get("voice") or []) if float(x.get("at") or 0.0) >= b - tl.EDGE)
        if n:
            notes.append(f"{'The sound strip' if n == 1 else f'The {n} sound strips'} after it stayed where "
                         f"{'it was' if n == 1 else 'they were'}, so {'it sits' if n == 1 else 'they sit'} under a different picture now.")
    if moved and (done.get("music") or {}).get("track") and (board.get("music") or {}) == (done.get("music") or {}):
        notes.append("The music didn't move with it, so the cuts after it may no longer land on the beat.")
    before = _outside(board, 0.0, a) != _outside(done, 0.0, a)
    later = _outside(board, b, t0) != _outside(done, b + d, t1)
    if before or later:
        where = "before and after" if before and later else "before" if before else "after"
        notes.append(f"This also changed the video {where} the stretch you selected.")
    whole = [w for w, k in (("look", "look"), ("caption style", "overlay_style")) if board.get(k) != done.get(k)]
    if (board.get("music") or {}) != (done.get("music") or {}):
        whole.append("music")
    if whole:
        notes.append(f"The {ov.what_list(whole)} {'is' if len(whole) == 1 else 'are'} one for the whole video, "
                     f"so {'it' if len(whole) == 1 else 'they'} changed everywhere.")
    return notes


def describe(u: dict, cat=None) -> str:
    """The stretch as the chat model reads it, above the creator's message."""
    where = " and ".join(f"“{x['title']}” (beat {x['id']})" for x in u["beats"])
    out = [f"SELECTED STRETCH: {name(u)} of the edit ({u['a']:.2f}s to {u['b']:.2f}s, {u['dur']:.1f}s long), in {where}. "
           "The message is about exactly these seconds: not the whole shots they fall in, not the part around them. "
           "To change them fill `stretch`; VibeCut cuts at the two ends itself and changes only what is between. "
           "An op with a shot id still acts on that whole shot."]
    for p in u["pieces"]:
        if p["kind"] == "gap":
            out.append(f"  {p['key']} (empty space) {p['seq'][0]:.2f}–{p['seq'][1]:.2f}s of the edit, taken whole")
            continue
        s = cat.shots.get(p["shot_id"]) if cat is not None else None
        labels = ",".join(l for l, _ in sorted(s.labels.items(), key=lambda kv: -kv[1])[:4]) if s else ""
        part = ("the whole shot" if p["whole"] else "starts and ends inside it" if p["cut_in"] and p["cut_out"]
                else "starts inside it" if p["cut_in"] else "ends inside it")
        how = [f"speed {p['speed']:g}x"] if p.get("speed") else []
        how += ["plays backwards"] if p.get("reverse") else []
        how += ["a held frame"] if p.get("freeze") else []
        how += ["muted"] if p.get("mute") else [f"volume {p['gain']:g}"] if "gain" in p else []
        how += [f"effect {p['effect']}"] if p.get("effect") else []
        how += [f"{f} {round(p[f] * 100):+d}" for f in ("brightness", "contrast", "saturation") if p.get(f)]
        how += ["its sound is on its own strip"] if p["key"] in u["off"] else []
        out.append(f"  {p['key']} (shot {p['n']}) {p['seq'][0]:.2f}–{p['seq'][1]:.2f}s of the edit, {part}; "
                   f"clip seconds {p['src'][0]:.2f}–{p['src'][1]:.2f}" + (f" [{labels}]" if labels else "")
                   + (f"; {', '.join(how)}" if how else ""))
    for o in u["overlays"]:
        sub = f" / {o['sub']}" if o.get("sub") else ""
        out.append(f"  on screen: {o['id']} {o['kind']} “{o['text']}{sub}” {mmss(o['start'])}–{mmss(o['end'])}")
    for g in u["graphics"]:
        out.append(f"  drawn over it: {g['id']} {g['piece']} {mmss(g['start'])}–{mmss(g['end'])} (changed in the Graphic animations tab)")
    for x in u["strips"] + u["voice"]:
        what = "the creator's recorded voice" if x.get("voice") or x.get("role") == "voice" else "sound on its own strip"
        out.append(f"  {what} {mmss(x['at'])}–{mmss(x['at'] + x['dur'])} (stays where it is when the picture moves)")
    if u["music"]:
        out.append(f"  music under it: seconds {u['music']['from']:.1f}–{u['music']['to']:.1f} of the song "
                   "(it doesn't move when the stretch gets longer or shorter)")
    return "\n".join(out)
