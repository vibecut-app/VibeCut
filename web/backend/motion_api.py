"""Motion designs over HTTP (motion.py holds the rules, hyperframes.py the
optional engine). Kept apart from app.py so the two meet in a few lines
there: the router's mount, `_graphic_op` for a saved design, and the AI
spend that counts a director's or a sentence's cost.

Every change is a turn of add_graphic / edit_graphic / drop_graphic on the
board, exactly as the Graphic animations tab makes them, so Undo, the
turn's line and the computed diff are the board's own.
"""

from __future__ import annotations

import copy
import subprocess
import time
import uuid

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import board as bd
from . import graphics
from . import hyperframes as hf
from . import motion
from . import resources

router = APIRouter(prefix="/api/motion")


def _app():
    from . import app as A     # at call time: app.py mounts this router as it finishes loading
    return A


def _board() -> dict:
    A = _app()
    if A.PROJECT["p"] is None:
        raise HTTPException(409, "Open a video first.")
    if not A.SESSION.board or not A.SESSION.board.get("beats"):
        raise HTTPException(409, "Make your video first.")
    return A.SESSION.board


def _found() -> dict:
    A = _app()
    return A.places.lookup([c.get("gps") for c in A.CLIPS.values()])   # the Mac's geocoder, cached


def _name() -> str:
    A = _app()
    return A.PROJECT["p"].name if A.PROJECT["p"] else ""


def mine() -> dict:
    """Her own saved designs ({design: params}), newest first: a saved intro
    or sign-off is what the director reaches for before the plain one."""
    out: dict = {}
    for it in resources.all_items():
        v = it.get("value") or {}
        if it["kind"] == "graphic" and v.get("piece") == "motion" and v.get("design") not in out:
            out[v["design"]] = v.get("params") or {}
    return out


def _quiet_end() -> bool:
    """She told the Director the ending is quiet: no sign-off over it."""
    pr = _app().PROJECT["p"]
    facts = ((pr.director or {}).get("facts") or []) if pr else []
    return any(isinstance(f.get("means"), dict) and f["means"].get("ending") == "quiet" for f in facts)


def _try(ops: list[dict]) -> None:
    """Tried on a copy first, so what can't go on leaves no turn behind."""
    A = _app()
    b = copy.deepcopy(A.SESSION.board)
    for op in ops:
        try:
            b, _ = bd.apply(b, copy.deepcopy(op), A.CATALOG["cat"], A.SESSION.proposals, new_id=lambda: "x")
        except bd.OpError as e:
            raise HTTPException(409, str(e)) from e


def _turn(ops: list[dict], text: str, reply: str, cost: float | None = None) -> dict:
    A = _app()
    for op in ops:
        if op["op"] == "add_graphic":
            op.setdefault("id", "g" + uuid.uuid4().hex[:8])
    _try(ops)
    A.SESSION.add({"by": "tool:graphics", "kind": "direct", "text": text, "ops": ops, "reply": reply, **({"cost": cost} if cost else {})},
                  A.CATALOG["cat"], A._make_proposals)
    return A._session()


def _event(what: str, usage: dict | None, **kw) -> float:
    A = _app()
    cost = float((usage or {}).get("cost") or 0.0)
    A.PROJECT["p"].events.append({"kind": "motion", "at": time.time(), "what": what, "cost": cost,
                                  "model": (usage or {}).get("model"), **kw})
    return cost


# --------------------------------------------------------------------------

@router.get("")
def api_motion(t: float = 0.0) -> dict:
    """The designs, what each needs here, and the engines."""
    A = _app()
    b = A.SESSION.board if A.PROJECT["p"] else None
    from . import oai
    return {"designs": motion.catalogue(), "can": motion.can(b, A.CATALOG["cat"], t) if b else
            {d: "Make your video first" for d in motion.DESIGNS},
            "faces": {k: {"family": f["family"], "weight": f["weight"], "style": f["style"], "label": f["label"]}
                      for k, f in motion.FACES.items()},
            "inks": motion.INKS, "engine": hf.status(),
            "ai": {"on": oai.enabled(), **(motion.price() if oai.enabled() else {})}}


class AddReq(BaseModel):
    design: str
    t: float = 0.0
    params: dict | None = None


@router.post("")
def api_motion_add(req: AddReq) -> dict:
    """A design from the gallery at the playhead, filled from the edit."""
    A = _app()
    with A.LOCK:
        b = _board()
        if req.design not in motion.DESIGNS:
            raise HTTPException(404, "No such design.")
        why = motion.can(b, A.CATALOG["cat"], req.t).get(req.design)
        if why:
            raise HTTPException(409, why + ".")
        params = motion.fill(req.design, b, A.CATALOG["cat"], req.t, _name(), _found(), A.CLIPS, mine().get(req.design))
        params.update(req.params or {})
        op = {"op": "add_graphic", "piece": "motion", "design": req.design, "params": params, "start": round(max(0.0, req.t), 3)}
        spot, _ = motion.spot_for(req.design, b, A.CATALOG["cat"], A.CLIPS, req.t)   # off the faces, as the director would
        if spot:
            op["place"] = spot
        what = motion.label(req.design).lower()
        s = _turn([op], f"You added the {what}", f"Added the {what}. Undo takes it away.")
        return {**s, "added": op["id"]}


@router.get("/suggest")
def api_motion_suggest() -> dict:
    """Where the director would put designs (rules, free; changes nothing)."""
    A = _app()
    with A.LOCK:
        b = _board()
        r = motion.suggest(b, A.CATALOG["cat"], _name(), _found(), A.CLIPS, mine(), _quiet_end())
    from . import oai
    return {**r, "ai": {"on": oai.enabled(), **(motion.price() if oai.enabled() else {})}}


class DirectReq(BaseModel):
    ai_ok: float | None = None     # the price she saw and said yes to; None = the rules only


@router.post("/direct")
def api_motion_direct(req: DirectReq) -> dict:
    """The director's picks onto the video as one undoable turn; each
    design is its own graphic, removable or switched off alone."""
    A = _app()
    from . import oai
    with A.LOCK:
        b = _board()
        r = motion.suggest(b, A.CATALOG["cat"], _name(), _found(), A.CLIPS, mine(), _quiet_end())
        cands = r["picks"] + r["held"]
        budget = r.get("budget", 0)
    picks, note, cost = r["picks"], None, None
    if req.ai_ok is not None and cands:
        if not oai.enabled():
            note = "AI is off, so the rules chose."
        elif req.ai_ok + 1e-9 < motion.price()["most"]:
            note = "The price you agreed to is under what this costs now, so the rules chose."
        else:
            phrases = _phrases(b)
            try:
                picks, usage = motion.ai_pick(cands, budget, phrases)   # outside nothing: one short call
                with A.LOCK:
                    cost = _event("direct", usage, kept=len(picks))
            except oai.OAIError as e:
                with A.LOCK:
                    _event("direct", e.usage, failed=str(e)[:120])
                picks, note = r["picks"], "The AI couldn't answer, so the rules chose."
    with A.LOCK:
        if not picks:
            return {**A._session(), "said": r["why"], "note": note}
        ops = motion.ops_for(picks)
        said = "; ".join(f"{motion.label(c['design'])} at {c['start']:.0f} s ({c['why']})" for c in picks)
        reply = f"{r['why']} {said}. Each one is its own graphic: switch it off or remove it alone."
        s = _turn(ops, "Motion designs where they fit", reply, cost)
        return {**s, "said": reply, "note": note}


def _phrases(b: dict) -> list[str]:
    """The words a model may use: the video's name, its parts' names, the
    places filmed, and what she told the Director."""
    A = _app()
    out = [_name()] + [bt.get("title") or "" for bt in b.get("beats", [])]
    found = _found()
    out += [s["name"] for s in graphics.stops(b, A.CATALOG["cat"], found) if s.get("name")]
    pr = A.PROJECT["p"]
    for f in ((pr.director or {}).get("facts") or []) if pr else []:
        if isinstance(f.get("text"), str):
            out.append(f["text"])
    seen, uniq = set(), []
    for x in out:
        if x and x.lower() not in seen:
            seen.add(x.lower())
            uniq.append(x)
    return uniq


class SayReq(BaseModel):
    text: str
    ai_ok: float | None = None


@router.post("/{gid}/say")
def api_motion_say(gid: str, req: SayReq) -> dict:
    """One sentence about one design: rules first; with AI agreed, a
    sentence the rules can't read goes to the model as a checked patch."""
    A = _app()
    from . import oai
    with A.LOCK:
        b = _board()
        g = next((x for x in graphics.ov.resolve(b, b.get("graphics", [])) if x["id"] == gid), None)
        if g is None:
            raise HTTPException(404, "That graphic isn't on the video any more.")
        read = motion.say(g, req.text) if g["piece"] == "motion" else None
    usage, cost = None, None
    if read is None and g["piece"] == "motion" and req.ai_ok is not None and oai.enabled() \
            and req.ai_ok + 1e-9 >= motion.price()["most"]:
        try:
            ops, usage = motion.ai_say(g, req.text)
            read = (ops, "changed") if ops else None
        except oai.OAIError as e:
            usage = getattr(e, "usage", None)
        with A.LOCK:
            cost = _event("say", usage, text=req.text[:200], read=bool(read))
    if read is None:
        hint = ("Try “make it say …”, “bigger”, “slower”, “in the typewriter”, “cream”, “move it to the top”, "
                "“turn it off” or “remove it”.")
        raise HTTPException(422, "I couldn't read that as a change to this design. " + hint
                            + ("" if oai.enabled() else " With AI on, other sentences can be read too."))
    ops, how = read
    with A.LOCK:
        name = motion.label(g.get("design")).lower()
        return {**_turn(ops, req.text.strip()[:120], f"The {name}: {how}.", cost), "read": how}


@router.get("/still/{clip}/{ms}.jpg")
def api_motion_still(clip: str, ms: int):
    """A frame of her clip for a scrapbook or contact sheet (cached)."""
    from . import recent
    A = _app()
    if clip not in A.CLIPS:
        raise HTTPException(404, "Not one of this video's clips.")
    try:
        p = recent.clip_still({"clip": clip, "t": ms / 1000.0})
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(404, str(e)) from e
    except (subprocess.SubprocessError, OSError) as e:   # a busy Mac: the frame took too long; the page asks again
        raise HTTPException(503, "That frame is still being read from the clip.", headers={"Retry-After": "3"}) from e
    if not p:
        raise HTTPException(503, "That frame is still being read from the clip.", headers={"Retry-After": "3"})
    return FileResponse(p, media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})


class RenderReq(BaseModel):
    w: int = 1080
    h: int = 1920
    fps: int = 30


@router.post("/{gid}/render")
def api_motion_render(gid: str, req: RenderReq) -> dict:
    """The final render of one design through HyperFrames, where installed:
    transparent PNG frames, cached by the composition."""
    from . import recent
    A = _app()
    if not hf.binary():
        raise HTTPException(409, hf.status()["why"])
    with A.LOCK:
        b = _board()
        g = next((x for x in graphics.ov.resolve(b, b.get("graphics", [])) if x["id"] == gid and x["piece"] == "motion"), None)
        if g is None:
            raise HTTPException(404, "That design isn't on the video any more.")
    folder = hf.prepare(g["comp"], req.w, req.h, g["shown_end"] - g["start"], req.fps,
                        lambda c, t: recent.clip_still({"clip": c, "t": t}))
    try:
        frames = hf.render(folder, req.fps)
    except RuntimeError as e:
        raise HTTPException(502, str(e)) from e
    return {"key": folder.name, "frames": [f"/api/motion/render/{folder.name}/{p.name}" for p in frames]}


@router.get("/render/{key}/{name}")
def api_motion_render_frame(key: str, name: str):
    if not key.isalnum() or not name.replace(".", "").replace("_", "").replace("-", "").isalnum():
        raise HTTPException(404, "No such frame.")
    p = hf.ROOT / key / "frames" / name
    if not p.exists():
        raise HTTPException(404, "No such frame.")
    return FileResponse(p, media_type="image/png")
