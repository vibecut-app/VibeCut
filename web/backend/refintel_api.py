"""Reference intelligence, served (refintel.py): a learnt reference read
closely, its pictures and sheets, questions about it, techniques saved from
stretches of it, each looked for in the open video's clips and put on the
edit as one turn that Undo takes back."""

from __future__ import annotations

import os
import threading
import uuid

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import reference, refintel, refproviders

router = APIRouter(prefix="/api/refintel")
FINDS: dict[str, dict] = {}       # technique id -> the last search (the candidates an apply names by rank)


def _ref(rid: str) -> dict:
    try:
        r = reference.load(rid)
    except ValueError:
        r = None
    if not r:
        raise HTTPException(404, "no such reference")
    return r


@router.get("/references")
def api_refs() -> dict:
    """Every learnt reference, with whether it has been read closely and how
    many techniques were saved from it."""
    rows = []
    n: dict[str, int] = {}
    for t in refintel.saved():
        n[t["rid"]] = n.get(t["rid"], 0) + 1
    for r in reference.library():
        rid = r.get("rid") or r.get("id")
        full = reference.load(rid) or {}
        rows.append({"rid": rid, "title": full.get("title"), "duration": full.get("duration"), "url": full.get("url"),
                     "read": refintel.timeline(rid) is not None, "file": bool(full.get("path") and os.path.isfile(full["path"])), "saved": n.get(rid, 0)})
    return {"references": rows, "providers": refproviders.status()}


@router.post("/{rid}/read")
def api_read(rid: str, again: bool = False) -> dict:
    _ref(rid)
    try:
        return refintel.analyse(rid, again=again).public()
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@router.get("/jobs/{jid}")
def api_job(jid: str) -> dict:
    j = refintel.JOBS.get(jid)
    if not j:
        raise HTTPException(404, "no such job")
    return j.public()


@router.get("/{rid}/timeline")
def api_timeline(rid: str) -> dict:
    r = _ref(rid)
    tl = refintel.timeline(rid)
    if not tl:
        return {"state": "unread", "rid": rid, "title": r.get("title")}
    return {"state": "read", "rid": rid, "title": r.get("title"), "url": r.get("url"), "video": f"/api/references/{rid}/video",
            "timeline": tl, "saved": refintel.saved(rid), "kinds": refintel.KINDS, "providers": refproviders.status()}


def _file(p) -> FileResponse:
    if p is None or not os.path.isfile(p):
        raise HTTPException(404, "not there")
    return FileResponse(p, headers={"cache-control": "private, max-age=3600"})


@router.get("/{rid}/still/{name}")
def api_still(rid: str, name: str) -> FileResponse:
    return _file(reference.ref_dir(rid) / "stills" / os.path.basename(name))


@router.get("/{rid}/sheet/{name}")
def api_sheet(rid: str, name: str) -> FileResponse:
    return _file(reference.ref_dir(rid) / "sheets" / os.path.basename(name))


@router.get("/{rid}/join/{i}")
def api_join_sheet(rid: str, i: int) -> FileResponse:
    _ref(rid)
    return _file(refintel.join_sheet(rid, i))


class AskReq(BaseModel):
    q: str


@router.post("/{rid}/ask")
def api_ask(rid: str, req: AskReq) -> dict:
    _ref(rid)
    tl = refintel.timeline(rid)
    if not tl:
        raise HTTPException(409, "This reference hasn't been read closely yet.")
    return refintel.ask(tl, req.q[:400])


@router.get("/{rid}/range")
def api_range(rid: str, a: float, b: float) -> dict:
    """What was read between two seconds, and what saving them would keep.
    Changes nothing."""
    _ref(rid)
    tl = refintel.timeline(rid)
    if not tl:
        raise HTTPException(409, "This reference hasn't been read closely yet.")
    t = refintel.build(rid, tl, a, b)
    return {"would_save": {k: t[k] for k in ("kind", "category", "name", "read_as", "confidence", "prerequisites", "implementation", "timing")},
            "annotations": [x["id"] for x in refintel.facts(tl, a, b)["annotations"]]}


class SaveReq(BaseModel):
    rid: str
    t0: float
    t1: float
    reason: str = ""
    category: str | None = None
    name: str | None = None


@router.get("/techniques")
def api_saved(rid: str | None = None) -> dict:
    return {"techniques": refintel.saved(rid)}


@router.post("/techniques")
def api_save(req: SaveReq) -> dict:
    _ref(req.rid)
    try:
        return refintel.save(req.rid, req.t0, req.t1, req.reason, req.category, req.name)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None


class EditReq(BaseModel):
    reason: str | None = None
    name: str | None = None


@router.patch("/techniques/{tid}")
def api_edit(tid: str, req: EditReq) -> dict:
    try:
        return refintel.edit(tid, req.reason, req.name)
    except ValueError:
        raise HTTPException(404, "no such technique") from None


@router.delete("/techniques/{tid}")
def api_forget(tid: str) -> dict:
    refintel.forget(tid)
    FINDS.pop(tid, None)
    return {"ok": True}


def _clips() -> dict:
    from . import app as backend
    return {cid: c for cid, c in backend.CLIPS.items() if c.get("path")}


FIND_JOBS: dict[str, dict] = {}


@router.post("/techniques/{tid}/find")
def api_find(tid: str) -> dict:
    """Look for one saved technique in the open video's clips. Reading each
    clip the first time takes a few seconds, so this is a job."""
    tech = refintel.get(tid)
    if not tech:
        raise HTTPException(404, "no such technique")
    clips = _clips()
    if not clips:
        raise HTTPException(409, "Open a video with clips in it first: a technique is looked for in your own footage.")
    jid = uuid.uuid4().hex[:10]
    FIND_JOBS[jid] = {"id": jid, "stage": "reading", "progress": 0.0, "error": None, "result": None, "technique": tid}

    def run() -> None:
        j = FIND_JOBS[jid]
        try:
            res = refintel.find(tech, clips, progress=lambda p: j.update(progress=round(0.95 * p, 3)))
            FINDS[tid] = res
            j.update(stage="done", progress=1.0, result=res)
        except Exception as e:  # noqa: BLE001 -- said to the creator
            j.update(stage="error", error=str(e)[:300])
    threading.Thread(target=run, daemon=True).start()
    return FIND_JOBS[jid]


@router.get("/find/{jid}")
def api_find_job(jid: str) -> dict:
    j = FIND_JOBS.get(jid)
    if not j:
        raise HTTPException(404, "no such job")
    return j


@router.get("/footage/{name}")
def api_footage_still(name: str) -> FileResponse:
    return _file(refintel.still_path(name))


class ApplyReq(BaseModel):
    rank: int = 1
    stand_in: bool = False


@router.post("/techniques/{tid}/apply")
def api_apply(tid: str, req: ApplyReq) -> dict:
    """Put one found pair on the open edit: one turn, one Undo."""
    from . import app as backend
    tech, res = refintel.get(tid), FINDS.get(tid)
    if not tech:
        raise HTTPException(404, "no such technique")
    if not res:
        raise HTTPException(409, "Look for it in your footage first.")
    pool = res["stand_ins"] if req.stand_in else res["candidates"]
    cand = next((c for c in pool if c["rank"] == req.rank), None)
    if cand is None:
        raise HTTPException(404, "no such match")
    with backend.LOCK:
        if not backend.SESSION.board:
            raise HTTPException(409, "Make a video first: a technique is put on an edit.")
        cat = backend.CATALOG["cat"]
        try:
            ops, notes = refintel.ops_for(tech, cand, backend.SESSION.board, cat)
        except ValueError as e:
            raise HTTPException(409, str(e)) from None
        title = tech["reference"].get("title") or "a reference"
        what = tech["name"] if not req.stand_in else f"{cand.get('stand_in', 'the nearest thing')} (in place of {tech['name'].lower()})"
        reply = (f"{what}, from “{title}” at {refintel._mmss(tech['range']['t0'])}: {cand['source']['name']} now cuts to {cand['destination']['name']}. {cand['why']}"
                 + ("".join(f" {x['what'][0].upper()}{x['what'][1:]}." for x in cand.get("transforms") or [] if x.get("op")))
                 + ("".join(f" Note: {n}." for n in notes)))
        t = backend.SESSION.add({"kind": "direct", "text": f"Technique: {what}", "ops": ops, "reply": reply}, cat, backend._make_proposals)
        if t.skipped and len(t.skipped) >= len(ops):
            backend.SESSION.turns.remove(t)
            backend.SESSION.replay(cat, backend._make_proposals)
            raise HTTPException(400, t.skipped[0])
        return backend._session()


class DescribeReq(BaseModel):
    consent: bool = False
    agreed_usd: float | None = None


@router.get("/{rid}/providers")
def api_providers(rid: str) -> dict:
    tl = refintel.timeline(rid)
    return {"providers": [{**p, "estimate": refproviders.estimate(p["id"], tl) if tl else None} for p in refproviders.status()]}


@router.post("/{rid}/describe")
def api_describe(rid: str, req: DescribeReq) -> dict:
    """A model's words for the shots the measurements found. Refused unless
    the provider is set up, the creator said yes to what is sent, and to
    the price she was shown."""
    _ref(rid)
    tl = refintel.timeline(rid)
    if not tl:
        raise HTTPException(409, "This reference hasn't been read closely yet.")
    try:
        got = refproviders.describe(rid, tl, reference.ref_dir(rid), req.consent, req.agreed_usd)
    except refproviders.Refused as e:
        raise HTTPException(409, str(e)) from None
    except Exception as e:  # noqa: BLE001 -- the service's failure is said, nothing changes
        raise HTTPException(502, f"The service didn't answer ({str(e)[:120]}). Nothing changed.") from None
    tl["semantic"] = got
    import json
    refintel.tl_path(rid).write_text(json.dumps(tl))
    return got
