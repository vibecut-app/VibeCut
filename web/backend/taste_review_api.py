"""Her review of what the taste network rates highest, served (taste/review.py).

sarah, 2026-12-03: "once in a while it asks me (admin) which videos they
scored as high to be actually good". The page lists the queue the nightly
run built (the platform's own thumbnail and link, nothing of the video kept
here), and her Good / Not good / Can't tell lands in taste/review/
marks.csv, which the next training round learns from. Only the owner
of this computer answers; a visitor may look. Free: no model is called.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from taste import net, review

router = APIRouter(prefix="/api/taste/review")


def _mine(request: Request) -> None:
    from . import app as backend
    backend._owner(request)


def _agreement() -> dict:
    """How often the latest round agreed with her marks, on creators it
    never saw, per group (None until she has marked enough)."""
    out = {}
    for g in ("long", "short"):
        past = net.rounds(g)
        sc = ((past[-1] if past else {}).get("scores") or {}).get("admin")
        out[g] = None if not sc else {"net": sc.get("net"), "pairs": sc.get("pairs"),
                                       "round": past[-1].get("round"), "date": past[-1].get("date")}
    return out


def _page() -> dict:
    q = review.load()
    return {"items": q.get("items") or [], "marked": q.get("marked", 0), "built": q.get("built"),
            "agreement": _agreement()}


@router.get("")
def api_review() -> dict:
    return _page()


class MarkReq(BaseModel):
    id: str
    mark: str


@router.post("/mark")
def api_mark(req: MarkReq, request: Request) -> dict:
    _mine(request)
    if req.mark not in review.VERDICTS:
        raise HTTPException(422, "A mark is good, not or skip.")
    shown = {x["id"] for x in (review.load().get("items") or [])}
    if req.id not in shown and req.id not in review.seen():
        raise HTTPException(404, "That video isn't in the review.")
    review.mark(req.id, req.mark)
    return _page()


@router.post("/build")
def api_build(request: Request) -> dict:
    """Score the described vlogs again with the latest network (free, a few
    seconds) and list the next ones for her."""
    _mine(request)
    try:
        review.build()
    except (OSError, ValueError, json.JSONDecodeError) as e:
        raise HTTPException(500, f"The review couldn't be built: {e}") from e
    return _page()
