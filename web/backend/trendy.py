"""Trendy vibes: the cut a creator picks when the safe vlog isn't the point.

sarah, 2026-12-11: "not the kind of thing Apple can make, or a Mac's
automatic edit; I want trendy", then, offered four kinds, "implement all and
the user can select which kind of vibe they want". The classic vlog
(plain cuts, a fade where the day jumps, vlog.py) stays the default; a vibe
is picked in the two-picks popup ("Vibe") and remembered like the frame.

Each vibe is two things:
- **a pace** (`fingerprint`): it is cut with the reel grammar (cuts on the
  beat, the hook, the drop), not the vlog's, at its own shot length and
  length cap; `fp["trend"]` names it so make.ops knows which motion to add.
- **a dress** (`ops`): one turn after Make, "Vibe: <name>", undone on its
  own, built only from ops a person could do by hand (set_transition,
  set_shot effect / speed, split, trim, freeze_frame, add_graphic), so it
  shows in History and the preview and export draw it as they draw any
  edit. Nothing generated: every picture is a frame she filmed.

The four (all numbers are priors, none measured):
- **montage** ("Fast montage", her Template 1: 35 cuts in 14 s): ~0.5 s
  shots on the beat, the 2x into the drop, a white flash on the drop and at
  each new scene, push-ins on the bars.
- **digicam**: an old digital camera's look: the camcorder frame with the
  day's date over each part, film grain, a flash like a camera's at each new
  scene, a burst of stills on a couple of shots.
- **cinematic** ("Aesthetic cinematic"): ~1.4 s shots, speed ramps through
  the middle of moving shots (the length kept, so the beat holds), light
  grain, the Cinematic look's colour, plain cuts.
- **photodump** ("Stop-motion photo dump"): shots open on a flick of stills
  from their own first seconds (two a beat), then play; a flash at each new
  scene.
"""

from __future__ import annotations

from . import board as bd

VIBES: dict[str, dict] = {
    "montage":   {"name": "Fast montage", "line": "Quick cuts on every hit of the song, like your Template 1.",
                  "median": 0.5, "hook_s": 1.0, "max_s": 45.0, "pace": "fast", "look": "clean"},
    "digicam":   {"name": "Digicam", "line": "An old digital camera: date stamp, flash, grain, photo bursts.",
                  "median": 0.9, "hook_s": 1.2, "max_s": 60.0, "pace": "balanced", "look": "playful"},
    "cinematic": {"name": "Aesthetic cinematic", "line": "Speed ramps, film grain, soft colour, lowercase words.",
                  "median": 1.4, "hook_s": 2.0, "max_s": 60.0, "pace": "balanced", "look": "cinematic"},
    "photodump": {"name": "Stop-motion photo dump", "line": "Stills flicked on the beat, then the moment plays.",
                  "median": 0.8, "hook_s": 1.2, "max_s": 45.0, "pace": "fast", "look": "clean"},
}
FLASH = ("montage", "digicam", "photodump")   # a white flash on the drop and at each new scene
PUSHES = ("montage",)                         # push-ins on the bars
FLASH_S = 0.12          # a camera flash, not a fade [prior]
GRAIN = {"digicam": 0.8, "cinematic": 0.45}   # film grain strength (effects.py, 1 = 100%) [prior]
BURSTS = {"digicam": 2, "photodump": 6}       # shots that open on a flick of stills [prior]
BURST_N = 4             # stills in a flick
STILL_S = (0.12, 0.3)   # one still's time on screen: half a beat, held to this [prior]
RAMPS = 4               # cinematic: moving shots that ramp [prior]
RAMP_SPEED = 2.5        # through the middle third [prior]
RAMP_MIN_S = 1.2        # a shot shorter than this has no middle to ramp
MOVING = 25.0           # a clip's `activity` above this is a moving shot (vlog.hold_for's scale) [prior]


def names() -> list[dict]:
    return [{"id": k, "name": v["name"], "line": v["line"]} for k, v in VIBES.items()]


def fingerprint(trend: str, fmt: str, seconds: float) -> dict:
    """The shape Make cuts to for this vibe: the reel grammar at the vibe's
    own shot length, the length capped as the vibe's videos run."""
    from . import make
    v = VIBES[trend]
    fp = make.fingerprint("short", v["pace"], min(float(seconds or v["max_s"]), v["max_s"]))
    fp.update(median_s=v["median"], hook_s=v["hook_s"], vertical=fmt != "wide",
              duration=round(max(15.0, min(float(seconds or v["max_s"]), v["max_s"])), 1),
              refs_used=True, trend=trend, like=v["name"])
    return fp


def look_for(trend: str | None, look: str | None) -> str | None:
    return VIBES[trend]["look"] if trend in VIBES else look


def song_pace(trend: str | None, pace: str) -> str:
    """Which catalogue search the vibe's song comes from (bed.MOODS)."""
    from . import bed
    if trend == "cinematic":
        return bed.VLOG
    return bed.TRENDY if trend in VIBES else pace


# --------------------------------------------------------------------------
# the dress, on the board Make left
# --------------------------------------------------------------------------

def _entries(board: dict) -> list[tuple[str, dict]]:
    return [(b["id"], e) for b in board.get("beats") or [] for e in b.get("shots") or []
            if not bd.is_gap(e) and not bd.is_freeze(e)]


def _shot(cat, e: dict):
    try:
        return cat.get(e["id"]) if cat is not None else None
    except Exception:   # noqa: BLE001 -- not in the catalogue: treat as still, no footage past it
        return None


def _moving(cat, e: dict) -> float:
    return float(getattr(_shot(cat, e), "activity", 0.0) or 0.0)


def _src_end(cat, e: dict) -> float:
    return float(getattr(_shot(cat, e), "end", e["end"]) or e["end"])


def ops(board: dict, cat, trend: str, period: float | None, name: str = "My day",
        found: dict | None = None) -> tuple[list[dict], str]:
    """(ops, what it did in words) for the vibe on this board."""
    if trend not in VIBES or not board or not board.get("beats"):
        return [], ""
    out: list[dict] = [{"op": "set_transition", "all": True, "kind": "cut"}]   # nothing of the look's own joins
    said: list[str] = []
    beats = [b for b in board["beats"] if any(not bd.is_gap(e) for e in b.get("shots") or [])]
    ents = _entries(board)
    # a flash at each new scene: on the last shot of the scene before (picture_joins is keyed by the outgoing shot)
    if trend in FLASH and len(beats) > 1:
        n = 0
        for b in beats[:-1]:
            last = next((e for e in reversed(b["shots"]) if not bd.is_gap(e)), None)
            if last:
                out.append({"op": "set_transition", "shot": bd.key(last), "kind": "flash", "dur": FLASH_S})
                n += 1
        said.append(f"a camera flash into each of {n} new scenes" if trend == "digicam" else f"a white flash into each of {n} new scenes")
    if trend in GRAIN:
        for _, e in ents:
            out.append({"op": "set_shot", "shot": bd.key(e), "effect": "grain", "effect_amount": GRAIN[trend]})
        said.append("film grain")
    if trend == "digicam":
        from . import graphics, overlays as ov
        spans, _, _ = ov._spans(board)
        n = 0
        for bid, (a, _z) in spans.items():
            try:
                g = graphics.op_for("camcorder", board, cat, a + 0.01, name, found)
            except Exception:   # noqa: BLE001 -- a part with no recording time shows no date; skip it
                continue
            out.append(g)
            n += 1
        if n:
            said.append("the camcorder frame with the day's date")
    used: set[str] = set()
    if trend == "cinematic":
        n = 0
        for _, e in sorted(ents, key=lambda be: -_moving(cat, be[1])):
            if n >= RAMPS or _moving(cat, e) < MOVING:
                break
            dur = e["end"] - e["start"]
            if dur < RAMP_MIN_S or float(e.get("speed") or 1.0) != 1.0 or e.get("reverse"):
                continue
            a, z = e["start"] + dur / 3, e["start"] + 2 * dur / 3
            saved = (z - a) * (1 - 1 / RAMP_SPEED)     # seconds the ramp gives back, filled from past the out-point
            if _src_end(cat, e) < e["end"] + saved:
                continue
            k = bd.key(e)
            mid = f"{k}~{int(round(a * 1000))}" if "~" not in k else None
            if mid is None:
                continue
            tail = f"{e['id']}~{int(round(z * 1000))}"
            out += [{"op": "split", "shot": k, "at": round(a, 3)},
                    {"op": "split", "shot": mid, "at": round(z, 3)},
                    {"op": "set_shot", "shot": mid, "speed": RAMP_SPEED},
                    {"op": "trim", "shot": tail, "edge": "out", "to": round(e["end"] + saved, 3)}]
            used.add(k)
            n += 1
        if n:
            said.append(f"speed ramps through {n} moving shots")
    if trend in BURSTS:
        step = min(STILL_S[1], max(STILL_S[0], (period or 0.5) / 2))
        n = 0
        cands = sorted(ents, key=lambda be: -_moving(cat, be[1]))
        for _, e in cands:
            if n >= BURSTS[trend]:
                break
            k = bd.key(e)
            if k in used or e.get("reverse") or float(e.get("speed") or 1.0) != 1.0 or _moving(cat, e) < 1.0:
                continue        # a photo (or a locked-off still) has nothing to flick through
            if e["end"] - e["start"] < BURST_N * step + 0.4:
                continue
            s = e["start"]
            for j in range(BURST_N):
                # each still holds the frame at the shot's start, then the shot starts that much later:
                # the shot is as long as it was, so the cut after it stays on its beat
                out.append({"op": "freeze_frame", "shot": k, "at": round(s + j * step, 3), "dur": round(step, 3)})
                out.append({"op": "trim", "shot": k, "edge": "in", "to": round(s + (j + 1) * step, 3)})
            used.add(k)
            n += 1
        if n:
            said.append(f"{n} shots open on a flick of stills")
    return out, ", ".join(said)


TURN = "Vibe: "   # the turn's text starts so; app.REDRESS keys on it
