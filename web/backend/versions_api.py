"""Versions of the open video, over HTTP (versions.py holds the rules).

Kept apart from app.py so the two only meet in a few lines there: the
router's mount, `family` on the session, the family on an export's record
and Home's rename / delete of a whole family.
"""

from __future__ import annotations

import json
from dataclasses import asdict

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import board as bd
from . import looks
from . import projects as pj
from . import versions as vs

router = APIRouter(prefix="/api/versions")


def _app():
    from . import app as A     # at call time: app.py mounts this router as it finishes loading
    return A


def _open() -> pj.Project:
    pr = _app().PROJECT["p"]
    if pr is None:
        raise HTTPException(409, "Open a video first.")
    return pr


def _member(pid: str) -> pj.Project:
    """A version of the open video's family, by id."""
    cur = _open()
    if pid == cur.id:
        return cur
    try:
        pr = pj.load(pid)
    except pj.ProjectError as e:
        raise HTTPException(404, "That version isn't there any more.") from e
    if vs.family_of(pr) != vs.family_of(cur):
        raise HTTPException(404, "That isn't a version of this video.")
    return pr


def board_of(pr: pj.Project) -> tuple[dict | None, bd.Catalog]:
    """A version's board: the live one for the open video, else its log
    replayed (a chosen story is kept in the log, so nothing is rebuilt)."""
    A = _app()
    if A.PROJECT["p"] is not None and pr.id == A.PROJECT["p"].id:
        return A.SESSION.board, A.CATALOG["cat"]
    if set(pr.clips) == set(A.CLIPS):
        cat = A.CATALOG["cat"]
    else:
        clips, _ = pj.restore_clips(pr)
        cat = bd.Catalog.from_clips(list(clips.values()))
    s = pj.restore_session(pr)
    s.replay(cat, lambda direction: None)
    return s.board, cat


def _settle(cur: pj.Project) -> None:
    """The open video as it stands, in its record, before a version is
    made from it. It is written to disk only if what's there differs
    (every change is saved as it happens, so it almost never does):
    branching itself must not leave a mark on the video it reads."""
    A = _app()
    pj.capture(cur, A.CLIPS, A.SESSION, A.WORKFLOW, A.PLAN["plan"], A.PREFS)
    try:
        disk = json.loads((pj.DIR / f"{cur.id}.json").read_text())
    except (OSError, ValueError):
        disk = None
    live = json.loads(json.dumps(asdict(cur)))
    if disk is None or {k: v for k, v in disk.items() if k != "updated"} != {k: v for k, v in live.items() if k != "updated"}:
        pj.save(cur)


def _row(p: pj.Project, cur: pj.Project, main: pj.Project | None) -> dict:
    A = _app()
    s = p.summary(A.CLIPS, A.SESSION.board) if p.id == cur.id else p.summary()
    return {"id": p.id, "name": vs.name_of(p), "original": vs.is_original(p), "main": main is not None and p.id == main.id,
            "open": p.id == cur.id, "seconds": s.get("seconds"), "parts": (s.get("board") or {}).get("parts"),
            "poster": s.get("poster") or s.get("cover"), "updated": p.updated, "exports": len(p.exports),
            "from": (p.parent or {}).get("name"), "before": (p.parent or {}).get("before") is not None}


def brief_public(pr: pj.Project | None) -> dict | None:
    """What every screen needs: which version this is, and the others to
    switch to (on the session as `family`)."""
    if pr is None:
        return None
    ms = vs.members(vs.family_of(pr), live=pr)
    main = vs.main_of(ms)
    return {"id": vs.family_of(pr), "name": vs.name_of(pr), "original": vs.is_original(pr),
            "versions": [_row(p, pr, main) for p in ms]}


def _public() -> dict:
    A, cur = _app(), _open()
    out = brief_public(cur)
    ms = vs.members(vs.family_of(cur), live=cur)
    out["suggest"] = vs.suggest_name(ms)
    # "as it was before this step": the steps that changed the edit and still stand
    out["steps"] = [{"id": t.id, "text": (t.lines[0]["text"] if t.kind == "chat" and t.lines else t.text) or "A change",
                     "at": t.at} for t in A.SESSION.turns if t.ops and not t.undone]
    return out


@router.get("")
def api_versions() -> dict:
    with _app().LOCK:
        return _public()


class NewReq(BaseModel):
    name: str = ""
    before: int | None = None     # a turn id: the edit as it was before that step


@router.post("")
def api_version_new(req: NewReq) -> dict:
    """Branch the open video into a named version and open it. The video
    it came from is saved as it stands first, and not touched after."""
    A = _app()
    with A.LOCK:
        cur = _open()
        if not A.SESSION.board:
            raise HTTPException(409, "There's no video to make a version of yet.")
        _settle(cur)
        try:
            new = vs.branch(cur, req.name or vs.suggest_name(vs.members(vs.family_of(cur), live=cur)), req.before)
        except vs.VersionError as e:
            raise HTTPException(400, str(e)) from e
        A._open_project(new.id)
        return {"id": new.id, "versions": _public(), "session": A._session()}


class NameReq(BaseModel):
    name: str


@router.patch("/{pid}")
def api_version_rename(pid: str, req: NameReq) -> dict:
    A = _app()
    with A.LOCK:
        cur, pr = _open(), _member(pid)
        try:
            vs.rename(pr, req.name, vs.members(vs.family_of(cur), live=cur))
        except vs.VersionError as e:
            raise HTTPException(400, str(e)) from e
        if pr is not cur:
            pj.save(pr, touch=False)
        return _public()


@router.post("/{pid}/main")
def api_version_main(pid: str) -> dict:
    """Use this one as the main version: the one Home shows, opens and
    shares for this video. Nothing about any edit changes."""
    A = _app()
    with A.LOCK:
        cur, pr = _open(), _member(pid)
        for p in vs.members(vs.family_of(cur), live=cur):
            want = p.id == pr.id
            if p.main != want:
                p.main = want
                if p is not cur:
                    pj.save(p, touch=False)
        return _public()


@router.delete("/{pid}")
def api_version_delete(pid: str, confirm: bool = False) -> dict:
    """Remove one version: its record, never a clip, an export or a
    recording. Never the last one; the Original only with `confirm`."""
    A = _app()
    with A.LOCK:
        cur, pr = _open(), _member(pid)
        ms = vs.members(vs.family_of(cur), live=cur)
        try:
            vs.may_delete(pr, ms, confirm)
        except vs.NeedsConfirm as e:
            raise HTTPException(428, str(e)) from e
        except vs.VersionError as e:
            raise HTTPException(409, str(e)) from e
        left = [p for p in ms if p.id != pr.id]
        if pr is cur:
            A._close_project()
        pj.delete(pr.id)
        if pr is cur:
            A._open_project(vs.main_of(left).id)
        return {"open": A.PROJECT["p"].id, "versions": _public(), "session": A._session()}


def _names(cat: bd.Catalog):
    A = _app()

    def clip(cid):
        c = A.CLIPS.get(cid)
        if c:
            return c["name"]
        return next((s.clip_name for s in cat.shots.values() if s.clip_id == cid), cid)

    def look(lid):
        return (looks.get(lid) or {}).get("name", lid)

    def song(tid):
        return A._song_title(tid) or "a song"
    return clip, look, song


def _thumb(cat: bd.Catalog, sid: str | None) -> str | None:
    s = cat.shots.get(sid) if sid else None
    return s.thumb if s and s.thumb else None


@router.get("/compare")
def api_version_compare(other: str, t: float = 0.0) -> dict:
    """The open version against another of its family: what differs, in
    plain words from the two boards, and where second `t` of this one is
    in the other. Nothing is scored and nothing changes."""
    A = _app()
    with A.LOCK:
        cur, pr = _open(), _member(other)
        if pr is cur:
            raise HTTPException(400, "Pick another version to compare with.")
        mine, cat = board_of(cur)
        theirs, cat_b = board_of(pr)
        fa, fb = vs.facts(mine, cur.brief), vs.facts(theirs, pr.brief)
        clip, look, song = _names(cat)
        diffs = vs.differences(fa, fb, vs.name_of(cur), vs.name_of(pr), clip, look, song)
        at = vs.moment(mine, theirs, t)

        def side(p, f, c, b):
            return {"id": p.id, "name": vs.name_of(p), "seconds": f["seconds"], "scenes": f["scenes"], "shots": f["shots"],
                    "opening": _thumb(c, (f["opening"] or {}).get("shot")),
                    "parts": [{"id": x["id"], "title": x.get("title", ""), "thumb": _thumb(c, next(
                        (e["id"] for e in x["shots"] if not bd.is_gap(e)), None))} for x in (b or {}).get("beats", [])]}
        return {"a": side(cur, fa, cat, mine), "b": side(pr, fb, cat_b, theirs), "differences": diffs,
                "same": not diffs, "moment": {**at, "words": vs.HOW[at["how"]]}}


@router.get("/moment")
def api_version_moment(other: str, t: float = 0.0) -> dict:
    """Where second `t` of the open version is in another one, so a switch
    while watching lands on the same part of the story."""
    A = _app()
    with A.LOCK:
        cur, pr = _open(), _member(other)
        at = vs.moment(board_of(cur)[0], board_of(pr)[0], t)
        return {**at, "words": vs.HOW[at["how"]]}


@router.get("/{pid}/scenes")
def api_version_scenes(pid: str) -> dict:
    """Another version's scenes, each with whether it can come across."""
    A = _app()
    with A.LOCK:
        cur, pr = _open(), _member(pid)
        if pr is cur:
            raise HTTPException(400, "Pick another version to bring a scene from.")
        theirs, cat_b = board_of(pr)
        rows = vs.scenes_of(theirs, A.SESSION.board, A.CATALOG["cat"])
        for r in rows:
            r["thumb"] = _thumb(cat_b, r.pop("first"))
        return {"from": vs.name_of(pr), "scenes": rows}


class SceneReq(BaseModel):
    beat: str


@router.post("/{pid}/scene")
def api_version_scene(pid: str, req: SceneReq) -> dict:
    """Bring one scene of another version into this one: one turn, one Undo."""
    A = _app()
    with A.LOCK:
        cur, pr = _open(), _member(pid)
        if pr is cur:
            raise HTTPException(400, "Pick another version to bring a scene from.")
        if not A.SESSION.board:
            raise HTTPException(409, "There's no video here to bring it into yet.")
        theirs, _ = board_of(pr)
        try:
            op = vs.scene_op(theirs, req.beat, A.SESSION.board, A.CATALOG["cat"], vs.name_of(pr))
        except vs.VersionError as e:
            raise HTTPException(409, str(e)) from e
        title = op["scene"].get("title") or "a scene"
        t = A.SESSION.add({"by": "asked", "kind": "direct", "text": f"Brought “{title}” over from {vs.name_of(pr)}", "ops": [op]},
                          A.CATALOG["cat"], A._make_proposals)
        if t.skipped:
            # an op the board refuses leaves the edit as it was: say why, and leave no empty step behind
            why = t.skipped[0]
            A.SESSION.turns.remove(t)
            A.SESSION.replay(A.CATALOG["cat"], A._make_proposals)
            raise HTTPException(409, why)
        return A._session()
