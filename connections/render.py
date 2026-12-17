"""A planned sequence as things the app already knows how to do.

Nothing new is drawn here. A plan becomes a storyboard and a handful of the
board's own operations (board.py), so it lands as one undoable turn like any
other edit, plays in the app's player and goes through the one export:

    choose_option   the sequence itself: each shot with its exact in and out
    set_transition  a dissolve / zoom-through / swipe at a join that asks for one
    set_shot punch  a slow push into (or out of) a shot that a match needs

`CAN` is the whole of what a connection may ask of the renderer. Anything
else a connection would need (sliding a picture to line it up, pushing
towards a point that is not the middle, bending one shape into another) the
export cannot do: propose.py marks those "near" or "cannot" and says what is
done instead, and nothing here pretends otherwise.
"""

from __future__ import annotations

from .plan import Plan

# what the export can draw at a join, and what each needs (transitions.py, export.py)
CAN = {
    "cut": "a cut on an exact frame of each clip",
    "dissolve": "one picture fading through the other; needs footage past the cut on both sides",
    "zoom": "a zoom-through into the middle of the frame; needs footage past the cut on both sides",
    "swipe": "a slide to the left with a smear; needs footage past the cut on both sides",
    "punch": "a slow push into the middle of a shot over its whole length, up to 25%, or the reverse",
}
CANNOT = [
    "slide or turn a picture over time so its lines land on the next shot's (only a push into the middle)",
    "push or zoom towards a point that is not the middle of the frame",
    "bend one shape into another (a morph): nothing is generated, the viewer only sees filmed frames",
    "a swipe in any direction but left",
]


def board(plan: Plan, name: str = "Connected") -> dict:
    """The plan as a storyboard: a new part whenever the place changes."""
    beats, cur, n = [], None, 0
    for s in plan.steps:
        key = s.rep.place or f"stop {s.rep.stop}"
        if cur is None or (key != cur["_key"] and len(cur["shots"]) >= 2):
            n += 1
            cur = {"id": f"x{n}", "title": s.rep.place or f"Part {n}", "detail": f"{plan.mode}: {s.rep.role}", "shots": [], "_key": key}
            beats.append(cur)
        cur["shots"].append({"id": s.rep.id, "start": round(s.t_in, 3), "end": round(s.t_out, 3)})
    for b in beats:
        b.pop("_key")
    return {"option": "connect", "name": name,
            "structure": f"Shots joined by what their frames share, told the {plan.mode} way.", "beats": beats}


def ops(plan: Plan, name: str = "Connected") -> list[dict]:
    """The one turn that puts the plan on the working board."""
    out: list[dict] = [{"op": "choose_option", "option": "connect", "snapshot": board(plan, name)}]
    punches: dict[str, float] = {}
    for k, s in enumerate(plan.steps):
        c = s.join
        if c is None or c.kind == "cut":
            continue
        p = (c.transform or {}).get("punch")
        if p:
            sid = s.rep.id if p["shot"] == "from" else plan.steps[k + 1].rep.id
            punches[sid] = float(p["amount"])
        kind = c.join.get("kind", "cut")
        if kind != "cut":
            out.append({"op": "set_transition", "shot": s.rep.id, "kind": kind, "dur": float(c.join.get("dur", 0.5))})
    for sid, amount in punches.items():
        out.append({"op": "set_shot", "shot": sid, "punch": round(max(-0.25, min(0.25, amount)), 3)})
    return out


def landed(plan: Plan, clips: list[dict], name: str = "Connected") -> tuple[dict, list[str]]:
    """The board those ops make, by the board's own rules: (board, what was
    refused). An op the board refuses is a fault here, so it is reported."""
    from web.backend import board as bd
    cat = bd.Catalog.from_clips(clips)
    b, refused = None, []
    for k, op in enumerate(ops(plan, name)):
        try:
            b, _ = bd.apply(b, dict(op), cat, None, new_id=lambda k=k: f"cx{k}")
        except Exception as e:  # noqa: BLE001 -- said, not swallowed
            refused.append(f"{op['op']}: {e}")
    return b, refused


def export(plan: Plan, clips: dict[str, dict], name: str = "connected", want: str | None = None, wait: bool = True):
    """Render the plan through the app's one export. Returns the job (its
    `path` is the file, `notes` what the export changed, e.g. a blend that
    became a cut for want of footage)."""
    import time
    from web.backend import export as ex, looks, timeline
    b, refused = landed(plan, list(clips.values()), name)
    if b is None:
        raise RuntimeError("the plan did not land on a board: " + "; ".join(refused))
    items = timeline.layout(b)
    style = looks.picture(b, None)
    job = ex.create(items, clips, name, None, style, want=want) if want else ex.create(items, clips, name, None, style)
    ex.start(job, [])
    while wait and job.stage not in ("done", "error", "cancelled"):
        time.sleep(0.3)
    job.refused = refused
    return job
