"""Your style, served (dna.py): the page's one read, the creator's answer to
a trait, the named styles, and the two ways to take it back. Stands apart
from any one video, like the profile page it is reached from; a yes "for
this video" is the only thing here that needs one open."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from . import dna

router = APIRouter(prefix="/api/dna")


def _ctx() -> tuple[str | None, object]:
    from . import app as backend      # the open project and the confirmed rules live there
    pr = backend.PROJECT["p"]
    return (pr.id if pr is not None else None), backend.PREFS


def _page() -> dict:
    from . import app as backend
    project, prefs = _ctx()
    pr = backend.PROJECT["p"]
    page = dna.public(project, prefs)
    # a recipe's picture is a frame of the video it was saved from, which exists once that video was exported
    seen: dict[str, bool] = {}
    for g in page["groups"]:
        for t in g["traits"]:
            pid = (t.get("frame") or "").split("/")[-2] if t.get("frame") else None
            if pid and pid not in seen:
                seen[pid] = _exported(backend, pid)
            if pid and not seen[pid]:
                t["frame"] = None
    return {**page, "video": pr.name if pr is not None else None}


def _exported(backend, pid: str) -> bool:
    from . import projects as pj, recent
    try:
        cur = backend.PROJECT["p"]
        pr = cur if cur is not None and cur.id == pid else pj.load(pid)
        return recent.video_of(pr.exports) is not None
    except Exception:  # noqa: BLE001 -- a video that is gone has no picture
        return False


def _mine(request: Request) -> None:
    from . import app as backend
    backend._owner(request)           # a visitor may look; only the owner answers


@router.get("")
def api_dna() -> dict:
    return _page()


class TraitReq(BaseModel):
    id: str
    verdict: str | None = None        # "approved" | "rejected" | "clear"; None = only the strength changes
    scope: str = "always"             # "always" | "video"
    strength: float | None = None


@router.post("/trait")
def api_dna_trait(req: TraitReq, request: Request) -> dict:
    """Yes, no or neither on one trait; a little less or more of it."""
    _mine(request)
    project, prefs = _ctx()
    try:
        if req.verdict is not None:
            dna.decide(req.id, None if req.verdict == "clear" else req.verdict, req.scope, project, prefs)
        if req.strength is not None:
            dna.set_strength(req.id, req.strength, prefs)
    except KeyError as e:
        raise HTTPException(404, "VibeCut doesn't know that about you any more.") from e
    except dna.DNAError as e:
        raise HTTPException(422, str(e)) from e
    return _page()


class NameReq(BaseModel):
    name: str


@router.post("/styles")
def api_dna_save(req: NameReq, request: Request) -> dict:
    """Keep what's yours and in use under a name; the same name again replaces it."""
    _mine(request)
    _, prefs = _ctx()
    try:
        rec, replaced = dna.save_style(req.name, prefs)
    except dna.DNAError as e:
        raise HTTPException(422, str(e)) from e
    return {**_page(), "saved": dna.PREFIX + rec["id"], "replaced": replaced}


@router.patch("/styles/{sid}")
def api_dna_rename(sid: str, req: NameReq, request: Request) -> dict:
    _mine(request)
    try:
        dna.rename_style(sid, req.name)
    except KeyError as e:
        raise HTTPException(404, "no such style") from e
    except dna.DNAError as e:
        raise HTTPException(422, str(e)) from e
    return _page()


@router.delete("/styles/{sid}")
def api_dna_delete(sid: str, request: Request) -> dict:
    _mine(request)
    if not dna.delete_style(sid):
        raise HTTPException(404, "no such style")
    return _page()


@router.post("/reset")
def api_dna_reset(request: Request) -> dict:
    """Every answer given on the page taken back; nothing learnt is deleted."""
    _mine(request)
    _, prefs = _ctx()
    return {"reset": dna.reset(prefs), **_page()}


class ForgetReq(BaseModel):
    sure: bool = False


@router.post("/forget")
def api_dna_forget(req: ForgetReq, request: Request) -> dict:
    """Delete everything VibeCut has learnt. Asked for twice: the button, then this flag."""
    _mine(request)
    if not req.sure:
        raise HTTPException(422, "Say you're sure: this can't be undone.")
    _, prefs = _ctx()
    return {"deleted": dna.forget_all(prefs), **_page()}
