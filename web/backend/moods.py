"""A mood per part: the video's one look, turned a little for a scene.

Why this exists (the user's brief of 2026-11-30, sections 22.4 and 22.5,
and her "Yes, per scene"): one look over a whole day makes the soft
morning, the hard light of rehearsal and the warm evening the same
picture. A colourist keeps one look and leans it scene by scene. The brief
calls it consistency without uniformity.

So this is deliberately **not** a different look per scene. CLAUDE.md's
own count of what reads as amateur includes a video that changes its
look as it goes ("one LUT, one font"). The video keeps its one look
(looks.py), and a part of it can be leaned along three plain directions,
two steps either way:

- **warmth**: cooler … warmer
- **light**: darker … brighter
- **punch**: softer … punchier (contrast and colour together)

at three levels that add up: the **whole video**, a **part** (a beat of
the board) and one **shot**. A shot's own lean survives a change to its
part, and a part's survives a change to the video: turning the whole
video warmer does not flatten the evening she already warmed. Together
they stop at LIMIT steps, so three small leans can't stack into a
different look.

One formula per shot, applied after the match (match.py) and before the
look's LUT, the same in the player (an SVG filter) and the export
(ffmpeg), so what she sees is what the file has:

    v  = clip(gain_c * in ** p)              warmth, light
    v  = clip((v - 0.5) * k + 0.5)           punch: contrast
    out = clip(saturate(v, s))               punch: colour

Nothing is measured here and nothing is decided for her: every lean is a
choice she makes, in the Adjust tab or by saying it while watching
(review.py: "make this part warmer"). Each is one undoable turn. The step
sizes are priors.
"""

from __future__ import annotations

import numpy as np

AXES = ("warm", "light", "punch")
STEPS = 2            # steps either way at one level
LIMIT = 3            # steps either way once the levels are added up [prior]
WARM_STEP = 0.035    # red up and blue down by this share a step [prior]
LIGHT_STEP = 0.075   # the exposure exponent, per step: about a fifth of a stop on a mid grey [prior]
PUNCH_K = 0.07       # contrast a step [prior]
PUNCH_S = 0.08       # colour a step [prior]
LUMA = (0.213, 0.715, 0.072)     # the weights SVG's `saturate` uses, so the two renderers agree

# Shortcuts, in a creator's words: a point on the three directions each.
MOODS = {
    "soft": {"name": "Soft", "line": "a little brighter and gentler", "levels": {"warm": 0, "light": 1, "punch": -1}},
    "golden": {"name": "Golden", "line": "warm, as late light is", "levels": {"warm": 2, "light": 0, "punch": 0}},
    "crisp": {"name": "Crisp", "line": "cooler, with more bite", "levels": {"warm": -1, "light": 0, "punch": 1}},
    "moody": {"name": "Moody", "line": "darker, with more bite", "levels": {"warm": 0, "light": -1, "punch": 1}},
}
WORDS = {"warm": ("cooler", "warmer"), "light": ("darker", "brighter"), "punch": ("softer", "punchier")}


def clean(levels, limit: int = STEPS) -> dict | None:
    """Levels as the board keeps them: whole steps inside the range, the
    zeros left out; None when nothing is leaned."""
    if not isinstance(levels, dict):
        return None
    out = {}
    for a in AXES:
        try:
            v = int(round(float(levels.get(a) or 0)))
        except (TypeError, ValueError):
            v = 0
        v = max(-limit, min(limit, v))
        if v:
            out[a] = v
    return out or None


def add(*parts) -> dict | None:
    """The video's, the part's and the shot's leans together, held to LIMIT."""
    total = {a: sum(int((p or {}).get(a, 0)) for p in parts) for a in AXES}
    return clean(total, LIMIT)


def numbers(levels: dict | None) -> dict | None:
    """Levels -> the transfer's numbers {p, r, b, k, s}; None for no lean."""
    lv = clean(levels, LIMIT)
    if not lv:
        return None
    w, light, punch = lv.get("warm", 0), lv.get("light", 0), lv.get("punch", 0)
    return {"p": round((1 - LIGHT_STEP) ** light if light >= 0 else (1 + LIGHT_STEP) ** -light, 4),
            "r": round(1 + WARM_STEP * w, 4), "b": round(1 - WARM_STEP * w, 4),
            "k": round(1 + PUNCH_K * punch, 4), "s": round(1 + PUNCH_S * punch, 4)}


def _sat(s: float) -> np.ndarray:
    lr, lg, lb = LUMA
    return np.array([[lr + (1 - lr) * s, lg - lg * s, lb - lb * s],
                     [lr - lr * s, lg + (1 - lg) * s, lb - lb * s],
                     [lr - lr * s, lg - lg * s, lb + (1 - lb) * s]], dtype=np.float32)


def apply(px: np.ndarray, n: dict | None) -> np.ndarray:
    """`px` (…, 3) in 0..1 through the mood's numbers (the formula above)."""
    if not n:
        return px
    v = np.clip(np.power(np.clip(px, 0, 1), n["p"]) * np.array([n["r"], 1.0, n["b"]], dtype=np.float32), 0, 1)
    v = np.clip((v - 0.5) * n["k"] + 0.5, 0, 1)
    return np.clip(v @ _sat(n["s"]).T, 0, 1)


def ffmpeg(n: dict | None) -> str:
    """The same formula as ffmpeg filters (with the trailing comma), or ""."""
    if not n:
        return ""

    def ch(g: float) -> str:
        return (f"'clip((clip(255*{g:.4f}*pow(val/255\\,{n['p']:.4f})\\,0\\,255)-127.5)*{n['k']:.4f}+127.5\\,0\\,255)'")
    m = _sat(n["s"])
    mix = ":".join(f"{row}{col}={m[i][j]:.5f}" for i, row in enumerate("rgb") for j, col in enumerate("rgb"))
    return f"format=gbrp,lutrgb=r={ch(n['r'])}:g={ch(1.0)}:b={ch(n['b'])},colorchannelmixer={mix},format=yuv420p,"


def say(levels: dict | None) -> str:
    """"warmer and a little softer": the lean in a creator's words."""
    lv = clean(levels, LIMIT) or {}
    bits = []
    for a in AXES:
        v = lv.get(a, 0)
        if v:
            bits.append(("a little " if abs(v) == 1 else "much " if abs(v) >= 3 else "") + WORDS[a][v > 0])
    return " and ".join(bits) if bits else "as the look has it"


def set_op(b: dict, op: dict, where) -> None:
    """set_mood {all | beat | shot, warm?, light?, punch?, mood?}: the lean
    at one level, given whole (a direction left out is level 0). `mood`: a
    shortcut's id. `where(board, key) -> (beat, index)` is board._where."""
    if op.get("mood") is not None:
        if op["mood"] not in MOODS:
            raise ValueError(f"no mood called {op['mood']!r}")
        lv = clean(MOODS[op["mood"]]["levels"])
    else:
        lv = clean({a: op.get(a, 0) for a in AXES})
    if op.get("shot"):
        beat, i = where(b, op["shot"])
        e = beat["shots"][i]
        if e.get("gap"):
            raise ValueError("an empty space has no picture to lean")
        target = e
    elif op.get("beat"):
        target = next((bt for bt in b["beats"] if bt["id"] == op["beat"]), None)
        if target is None:
            raise ValueError("that part isn't in the video")
    elif op.get("all"):
        target = b
    else:
        raise ValueError("a mood is for the whole video, a part or a shot")
    if lv:
        target["mood"] = lv
    else:
        target.pop("mood", None)


def of(board: dict | None) -> dict[str, dict]:
    """Entry key -> the levels its picture is leaned by (video + part +
    shot), only where there is a lean."""
    from . import board as bd
    out: dict[str, dict] = {}
    if not board:
        return out
    for bt in board.get("beats", []):
        for e in bt["shots"]:
            if bd.is_gap(e):
                continue
            lv = add(board.get("mood"), bt.get("mood"), e.get("mood"))
            if lv:
                out[bd.key(e)] = lv
    return out


def public() -> list[dict]:
    return [{"id": k, "name": v["name"], "line": v["line"], "levels": v["levels"]} for k, v in MOODS.items()]
