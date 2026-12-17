"""VibeCut local server. Footage never leaves this machine; with a key set,
the storyboard *text* goes to the chat model (see llm.py).

    python -m web.backend            # from the repo root; serves :8765
"""

from __future__ import annotations

import asyncio
import copy
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Callable
from urllib.parse import quote, unquote

from contextlib import asynccontextmanager

import numpy as np

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel

from cutgrammar import grade
from cutgrammar import media
from cutgrammar import music as mu

from . import board as bd
from . import peaks
from . import perf
from . import chrono
from . import direct
from . import projects as pj
from . import shipcheck
from . import techniques
from . import templates as tpl
from . import audiomix, bed, brief, trendy, captionmem, cloud, cutnotes, defaults, director, habits, make, match, recipes, review, sfx, songs, trend, vibes, vlog, ytlib, tempo, ink, moment, cut, export, looks, pitch, seams, selfcheck, smooth, sound, subtitles, places, indexer, llm, locate, musiclib, oai, overlays, reference, remix, share, covers, postcopy, speech, story, storyboard, talk, timeline, vision, voiceover, youtube
from .preferences import PreferenceError, Preferences
from .workflow import GATE, Workflow, WorkflowError
from . import agent, dna, graphics, mic, resources, reverse, show, transitions
from . import narration
from . import scenes
from . import stretch
from . import budget, hosted

@asynccontextmanager
async def lifespan(_: FastAPI):
    # Compiling the Vision helper takes ~30s the first time ever; do it now,
    # not when the first folder lands. Same for spinning up the workers.
    threading.Thread(target=vision.ensure_built, daemon=True).start()
    if hosted.on():
        # one person's copy on a server (hosted.py): every ffmpeg run is bounded, and what
        # earlier sittings left in the upload folder without ever importing it goes
        hosted.watch_children()
        threading.Thread(target=_sweep_uploads, daemon=True).start()
    # videos named by their dates before 2026-12-09 become Project 1, 2, 3 ...
    try:
        pj.number_unnamed()
    except Exception:  # noqa: BLE001 -- a label, never a reason not to start
        pass
    indexer.pool()
    if musiclib.load_setting() and os.path.isdir(musiclib.load_setting()):
        musiclib.set_folder(musiclib.load_setting())
    # VibeCut's own songs, rendered once on the first run (songpack.warm):
    # before, the first time the free catalogues failed the creator waited
    # a minute while the bed rendered them inside its job.
    if os.environ.get("VIBECUT_BED", "1") != "0" and not hosted.on():   # hosted: the gateway renders them once for everyone
        from cutgrammar import songlibrary, songpack
        songpack.warm()
        # the song library (FreePD, Free Music Archive, Tanner Helland), ~5 MB a song,
        # fetched once in the background; a Make only uses what has arrived
        songlibrary.warm()
    # What the mirror knows that this Mac doesn't yet (cloud.py): defaults and
    # rules newer than the local copies. In a thread: start must not wait on the net.
    threading.Thread(target=_cloud_pull, daemon=True).start()
    # The project that was open last time is open again, as it was left.
    last = pj.open_id()
    if last:
        try:
            _open_project(last)
        except pj.ProjectError:
            pj.set_open(None)
    yield


app = FastAPI(title="VibeCut", docs_url="/api/docs", lifespan=lifespan)

# The open project: whatever has been dropped into it, the working
# storyboard's turn log, and the shelf catalogue the ops resolve against.
# Everything here is rebuilt from the project's record (projects.py) and
# the per-file index cache; nothing lives only in memory.
PROJECT: dict = {"p": None}
CLIPS: dict[str, dict] = {}
VISION_USED = {"value": False}
SESSION = bd.Session()
CATALOG = {"cat": bd.Catalog({}, {})}
LOCK = threading.RLock()
# The rough cut (reject + trim) and where the edit stands relative to its gate.
PLAN: dict = {"plan": None}
WORKFLOW = Workflow()
# What the creator's edits have taught -- only what they confirmed.
PREFS = Preferences(indexer.CACHE / "preferences.json")


def _open_project(pid: str) -> pj.Project:
    """Make `pid` the open project: its clips from the cache, its log
    replayed, its gate where it was left."""
    global SESSION, WORKFLOW
    pr = pj.load(pid)
    with LOCK:
        clips, missing = pj.restore_clips(pr)
        MISSING.clear()
        MISSING.update({m["id"]: {"path": m["path"], "rec": m.pop("rec")} for m in missing if m.get("id")})
        # Clips indexed before the voice reading existed get it once, here.
        sound.add_sound(list(clips.values()))
        ink.fill(list(clips.values()))
        # and which way faces look (talking to the lens vs chatting), once
        indexer.refresh_faces(list(clips.values()))
        CLIPS.clear()
        CLIPS.update(clips)
        VISION_USED["value"] = vision.status() == "ready" and any(
            s.get("labels") for c in CLIPS.values() for s in c["shots"])
        SESSION = pj.restore_session(pr)
        WORKFLOW = pj.restore_workflow(pr)
        PREFS.new_project()
        pj.restore_prefs(pr, PREFS)
        old = cut.Plan(overrides=dict(pr.cut_overrides), targets=dict(pr.cut_targets),
                       windows=dict(pr.cut_windows))
        PLAN["plan"] = cut.compute(CLIPS, old) if CLIPS else None
        # A project whose files went missing since it was saved says so on
        # the footage screen; it never pretends they are there.
        if missing:
            missing = [{"path": m["path"], "error": m["error"]} for m in missing]
            pr.import_errors = missing + [e for e in pr.import_errors
                                          if e.get("path") not in {m["path"] for m in missing}]
        if not CLIPS and WORKFLOW.state != "intake":
            WORKFLOW = Workflow()
        PROJECT["p"] = pr
        _refresh_catalog()
        # A story picked before the repeat check existed gets it once, here.
        _drop_repeats(only_once=True)
    pj.set_open(pid)
    return pr


REPEATS_TEXT = "Took out shots that repeat another"


def _drop_repeats(only_once: bool = False) -> None:
    """No shot in the edit repeats another (sarah: never put identical
    shots in): the weaker of each look-alike goes, as one undoable turn.
    Runs when a story is chosen, and once for a story chosen before this
    existed; after that the creator's own edits are never second-guessed."""
    b = SESSION.board
    if not b or not VISION_USED["value"]:
        return
    if only_once:
        last = max((i for i, t in enumerate(SESSION.turns) if not t.undone
                    and any(o.get("op") == "choose_option" for o in t.ops)), default=None)
        if last is None or any(t.text == REPEATS_TEXT for t in SESSION.turns[last + 1:]):
            return
    ops, names = brief.repeat_ops(b, CATALOG["cat"])
    if not ops:
        return
    words = ", ".join(names[:4]) + (f" and {len(names) - 4} more" if len(names) > 4 else "")
    reply = (f"Took out {len(ops)} shot{'s' * (len(ops) != 1)} that repeated another one in the edit "
             f"({words}); the better-made of each stays. Undo puts {'them' if len(ops) != 1 else 'it'} back.")
    SESSION.add({"kind": "direct", "text": REPEATS_TEXT, "ops": ops, "reply": reply},
                CATALOG["cat"], _make_proposals)


def _close_project() -> None:
    global SESSION, WORKFLOW
    with LOCK:
        PROJECT["p"] = None
        CLIPS.clear()
        MISSING.clear()
        SESSION = bd.Session()
        WORKFLOW = Workflow()
        PLAN["plan"] = None
        PREFS.new_project()
        _refresh_catalog()
    pj.set_open(None)


def _save() -> None:
    """The open project, as it stands, to disk. Cheap; called after every change."""
    pr = PROJECT["p"]
    if pr is None:
        return
    with LOCK:
        # a clip whose file is missing stays on the project until it is found again (MISSING)
        pj.capture(pr, CLIPS, SESSION, WORKFLOW, PLAN["plan"], PREFS)
        pr.clips.update({cid: m["path"] for cid, m in MISSING.items() if cid not in pr.clips})
    pj.save(pr)


def _meta() -> dict | None:
    pr = PROJECT["p"]
    return None if pr is None else pr.summary(CLIPS, SESSION.board)


def _cloud_pull() -> None:
    if not cloud.available():
        return
    rows = cloud.pull()
    local_at = float((defaults._read().get("defaults") or {}).get("at") or 0)
    picks = {r["key"]: r["value"] for r in cloud.newer([r for r in rows if r.get("kind") == "default"], local_at)}
    if picks:
        defaults.note(_sync=False, **picks)
    with LOCK:
        PREFS.absorb([r for r in rows if r.get("kind") == "rule"])
    prof = [r for r in rows if r.get("kind") == "profile" and r.get("key") == "me"]
    if prof:
        _profile_store(prof[-1]["value"], prof[-1].get("at") or 0, sync=False)
    resources.absorb([r for r in rows if r.get("kind") == "resource"])
    dna.absorb([r for r in rows if r.get("kind") == "dna"])


def _profile_store(profile: dict, at: float, sync: bool = True) -> dict:
    """The creator's profile, kept beside the defaults so it can be mirrored
    (the browser keeps its own copy in localStorage; this one follows them)."""
    with cloud._lock:
        try:
            data = json.loads(defaults.SETTINGS.read_text())
        except (OSError, ValueError):
            data = {}
        have = data.get("profile") or {}
        # a save by hand always wins; only a copy *from* the mirror defers to a newer local one
        if not sync and have and float(have.get("at") or 0) >= at:
            return have
        data["profile"] = {"at": at, "value": profile}
        defaults.SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        tmp = defaults.SETTINGS.with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        tmp.replace(defaults.SETTINGS)
    if sync:
        cloud.push("profile", "me", profile, at)
    return data["profile"]


class ProfileReq(BaseModel):
    profile: dict


@app.get("/api/profile")
def api_profile_get() -> dict:
    try:
        data = json.loads(defaults.SETTINGS.read_text())
    except (OSError, ValueError):
        data = {}
    return {"profile": (data.get("profile") or {}).get("value"), "at": (data.get("profile") or {}).get("at"),
            "cloud": cloud.status()}


@app.post("/api/profile")
def api_profile_put(req: ProfileReq) -> dict:
    rec = _profile_store(req.profile, time.time())
    return {"profile": rec["value"], "at": rec["at"], "cloud": cloud.status()}


# --------------------------------------------------------------------------
# My resources: what the creator saved to keep, in the left rail and the profile
# --------------------------------------------------------------------------

SIGN_IN = "You need to log in to save your resources."


def _who(request: Request) -> dict:
    return resources.who(request.client.host if request.client else None, request.headers)


def _owner(request: Request) -> None:
    if not _who(request)["signed_in"]:
        raise HTTPException(401, SIGN_IN)


def _song_title(track_id: str) -> str | None:
    t = musiclib.find(track_id)
    return t.title if t else None


@app.get("/api/resources")
def api_resources(request: Request) -> dict:
    me = _who(request)
    return {**me, "signin_url": resources.signin_url(), "signup_url": resources.signup_url(),
            "kinds": [{"id": k, "title": resources.TITLES[k]} for k in resources.KINDS],
            "items": resources.all_items() if me["signed_in"] else []}


class ResourceSaveReq(BaseModel):
    kind: str
    name: str | None = None
    shot: str | None = None     # the clicked shot (effect, shot settings)
    after: str | None = None    # the clicked cut: the shot before it (transition)
    graphic: str | None = None  # the clicked graphic animation


@app.post("/api/resources")
def api_resources_save(req: ResourceSaveReq, request: Request) -> dict:
    """A Save button: what's on the video now, kept in the folder."""
    _owner(request)
    with LOCK:
        try:
            value = resources.capture(req.kind, SESSION.board, req.shot, req.after, title_of=_song_title, graphic=req.graphic)
        except resources.ResourceError as e:
            raise HTTPException(409, str(e)) from e
    try:
        item = resources.add(req.kind, value, req.name)
    except resources.ResourceError as e:
        raise HTTPException(400, str(e)) from e
    return {"item": item, "items": resources.all_items()}


class ResourceNameReq(BaseModel):
    name: str


@app.patch("/api/resources/{rid}")
def api_resources_rename(rid: str, req: ResourceNameReq, request: Request) -> dict:
    _owner(request)
    try:
        resources.rename(rid, req.name)
    except resources.ResourceError as e:
        raise HTTPException(404 if "no longer" in str(e) else 400, str(e)) from e
    return {"items": resources.all_items()}


@app.delete("/api/resources/{rid}")
def api_resources_delete(rid: str, request: Request) -> dict:
    _owner(request)
    resources.remove(rid)
    return {"items": resources.all_items()}


class ResourceUseReq(BaseModel):
    shot: str | None = None
    after: str | None = None
    t: float | None = None      # the playhead, where a graphic animation goes


@app.post("/api/resources/{rid}/use")
def api_resources_use(rid: str, req: ResourceUseReq, request: Request) -> dict:
    """One click in the folder: it goes on the video as one undoable turn."""
    _owner(request)
    item = next((x for x in resources.all_items() if x["id"] == rid), None)
    if item is None:
        raise HTTPException(404, "That's no longer in your resources.")
    with LOCK:
        try:
            ops, said = resources.ops_for(item, SESSION.board, req.shot, req.after,
                                          have_track=lambda t: musiclib.find(t) is not None,
                                          graphic_op=lambda v: _graphic_op(v["piece"], req.t or 0.0,
                                                                          **{k: x for k, x in v.items() if k != "piece"}))
        except (resources.ResourceError, graphics.GraphicError) as e:
            raise HTTPException(409, str(e)) from e
        if item["kind"] == "song":
            musiclib.use(item["value"]["track"])
        SESSION.add({"kind": "direct", "text": f"From My resources: {item['name']}", "ops": ops,
                     "reply": said + "."}, CATALOG["cat"], _make_proposals)
        return _session()


# --------------------------------------------------------------------------
# graphic animations (graphics.py): a piece from the tab goes on at the
# playhead, filled from what the edit knows, as one undoable turn
# --------------------------------------------------------------------------

def _graphic_op(piece: str, t: float, **picked) -> dict:
    b = SESSION.board
    if piece == "motion":
        # a saved design: her own words and dress, this video's facts (motion.fill)
        from . import motion
        design = picked.get("design")
        if design not in motion.DESIGNS:
            raise graphics.GraphicError("that design isn't one VibeCut has any more")
        gps = [c.get("gps") for c in CLIPS.values()]
        params = motion.fill(design, b or {}, CATALOG["cat"], t, PROJECT["p"].name if PROJECT["p"] else "",
                             places.lookup(gps), CLIPS, picked.get("params") or {})
        op = {"op": "add_graphic", "piece": "motion", "design": design, "params": params, "start": round(max(0.0, t), 3)}
        for k in ("place", "size"):
            if picked.get(k) is not None:
                op[k] = picked[k]
        return op
    gps = [c.get("gps") for c in CLIPS.values()]
    found = places.lookup(gps) if piece in ("route", "pin", "title", "asset") else None   # the Mac's geocoder, cached
    name = PROJECT["p"].name if PROJECT["p"] else ""
    return graphics.op_for(piece, b or {}, CATALOG["cat"], t, name, found,
                           **{k: picked.get(k) for k in ("tint", "sticker", "place", "size", "asset", "params", "dur")})


class GraphicReq(BaseModel):
    piece: str
    t: float = 0.0
    tint: str | None = None
    sticker: str | None = None
    # a creative asset (piece "asset"): which one, and what it says / where it
    # points; what is left out is filled from what the edit knows
    asset: str | None = None
    params: dict | None = None
    dur: float | None = None


@app.post("/api/graphics")
def api_graphics_add(req: GraphicReq) -> dict:
    """A tile in the Graphic animations tab: that piece at the playhead."""
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "Make your video first.")
        try:
            op = _graphic_op(req.piece, req.t, tint=req.tint, sticker=req.sticker,
                             asset=req.asset, params=req.params, dur=req.dur)
        except graphics.GraphicError as e:
            raise HTTPException(409, str(e)) from e
        op["id"] = "g" + uuid.uuid4().hex[:8]
        try:   # tried on a copy first, so a piece that can't go on leaves no turn behind
            bd.apply(SESSION.board, copy.deepcopy(op), CATALOG["cat"], SESSION.proposals, new_id=lambda: "x")
        except bd.OpError as e:
            raise HTTPException(409, str(e)) from e
        what = graphics.label(req.piece, req.asset).lower()
        SESSION.add({"kind": "direct", "text": f"You added the {what}", "ops": [op],
                     "reply": f"Added the {what}. Undo takes it away."}, CATALOG["cat"], _make_proposals)
        return {**_session(), "added": op["id"]}


# --------------------------------------------------------------------------
# your profile's start: asked once after an export (sarah, 2026-10-14; back
# 2026-10-19: "there isnt any page for me to build my own profile after my
# export"), the start of every next video. The name and email live with the
# profile page's profile; the picks live with the defaults (defaults.py).
# --------------------------------------------------------------------------

MAKES = ("vlog", "lesson")


def _start_public(request: Request) -> dict:
    me = _who(request)
    if not me["signed_in"]:
        return {"signed_in": False, "ask": False, "made": False}
    d, how = defaults.get(), defaults.asked()
    return {"signed_in": True, "ask": how is None, "made": how == "made", "makes": d.get("makes"),
            "pace": d.get("pace"), "transition": d.get("transition"),
            "captions": d.get("captions") != "off", "template": d.get("caption_template")}


@app.get("/api/profile/start")
def api_profile_start(request: Request) -> dict:
    return _start_public(request)


class StartReq(BaseModel):
    makes: str | None = None
    pace: str | None = None
    transition: str | None = None
    captions: bool | None = None
    template: str | None = None     # a caption style (overlays.TEMPLATES); None = Soft


@app.post("/api/profile/start")
def api_profile_start_save(req: StartReq, request: Request) -> dict:
    """Saved from the popup after an export, or one tap on the profile page:
    only the picks sent change."""
    _owner(request)
    sent = req.model_fields_set
    allowed = {"makes": MAKES, "pace": tuple(tempo.NAMES), "transition": tuple(transitions.KINDS),
               "template": tuple(overlays.TEMPLATES)}
    for k, ok in allowed.items():
        v = getattr(req, k)
        if k in sent and v is not None and v not in ok:
            raise HTTPException(422, f"{k} is one of {', '.join(ok)}")
    picks: dict = {k: getattr(req, k) for k in ("makes", "pace", "transition") if k in sent}
    if "transition" in picks and picks["transition"] == "cut":
        picks["transition"] = None          # a plain cut is what every video starts with anyway
    if "captions" in sent:
        picks["captions"] = None if req.captions is not False else "off"
    if "template" in sent:
        picks["caption_template"] = req.template
    defaults.note(**picks)
    defaults.answer("made")
    return _start_public(request)


@app.post("/api/profile/skip")
def api_profile_skip(request: Request) -> dict:
    """Not now: the question isn't asked again."""
    _owner(request)
    defaults.answer("skipped")
    return _start_public(request)


def _from_profile(captions: bool, about: str = "") -> None:
    """A video was just made (or a story chosen): what the creator's profile
    says their videos start with, as its own turn so Undo takes only that away
    -- no captions, or for lessons subtitles of what's said, in place of the
    lines Make wrote; their transition at every cut; on a chosen story, their
    caption style (Make brings that itself). `captions` False when the words
    were already put on as the brief asked (_words_as_asked). Nothing without
    a profile."""
    if defaults.asked() != "made":
        return
    mine, b, cat = defaults.get(), SESSION.board, CATALOG["cat"]
    if not b:
        return
    ops: list[dict] = []
    said: list[str] = []
    if captions and mine.get("captions") == "off":
        gone = [{"op": "drop_overlay", "overlay": o["id"]} for o in b.get("overlays") or []]
        if gone:
            ops += gone
            said.append("no captions")
    elif captions and (mine.get("makes") == "lesson" or mine.get("captions") == "subtitles"):
        subs, _ = subtitles.caption_ops(b, cat, CLIPS, about)
        if subs:
            ops += [{"op": "drop_overlay", "overlay": o["id"]} for o in b.get("overlays") or [] if o.get("kind") == "part"]
            ops += subs
            said.append("subtitles of what's said")
    if not captions and mine.get("caption_template") and b.get("overlays"):
        ops.append({"op": "overlay_style", "template": mine["caption_template"], "source": "defaults"})
        said.append(f"{overlays.TEMPLATES[mine['caption_template']]} captions")
    kind = mine.get("transition")
    if kind in transitions.KINDS and sum(len(bt.get("shots") or []) for bt in b.get("beats") or []) > 1:
        ops.append({"op": "set_transition", "all": True, "kind": kind})
        said.append(f"{transitions.KINDS[kind]['name'].lower()} at every cut")
    if ops:
        SESSION.add({"kind": "direct", "text": "From your profile", "ops": ops,
                     "reply": "From your profile: " + " and ".join(said) + ". Undo takes it away."},
                    cat, _make_proposals)


TREND: dict = {"period": None}


def _trend_turn(trend: str | None) -> None:
    """A trendy vibe's dress on the video just made (trendy.ops), as its own
    turn "Vibe: <name>" so one Undo takes it away and leaves the cut."""
    b, cat = SESSION.board, CATALOG["cat"]
    if trend not in trendy.VIBES or not b:
        return
    name = (PROJECT["p"].name if PROJECT["p"] else None) or "My day"
    try:
        found = places.lookup([c.get("gps") for c in CLIPS.values()])
    except Exception:   # noqa: BLE001 -- no names: the date stamp still shows
        found = None
    ops_, said = trendy.ops(b, cat, trend, TREND["period"], name, found)
    if len(ops_) > 1:
        v = trendy.VIBES[trend]
        SESSION.add({"kind": "direct", "text": trendy.TURN + v["name"], "ops": ops_,
                     "reply": f"{v['name']}: " + (said or "plain cuts") + ". Undo takes the vibe off and leaves the cut."},
                    cat, _make_proposals)


def _prefs_public() -> dict:
    out = PREFS.public(SESSION, PROJECT["p"].exports if PROJECT["p"] else None)
    # a habit used three times without an undo is offered once as a rule, in the creator's words
    for h in habits.load():
        if h.get("offered") and not h.get("off") and f"habit:{h['id']}" not in PREFS.suggested:
            out["suggestions"].append({"id": f"habit:{h['id']}", "source": "habit",
                                       "said": f"The app has kept {h['text']} on {h['n']} videos",
                                       "rule": h["text"].capitalize(), "suggested": "long_term"})
    return out


def _capabilities() -> dict:
    """What this machine can do, so the UI says so instead of failing later."""
    return {
        "cloud": cloud.available(),
        "llm": llm.available(),
        # who answers the chat now: "openai" (the course key, AI switch on), "claude", or None
        "chat": llm.chat_provider(),
        "speech": sys.platform == "darwin" and shutil.which("swiftc") is not None,
        "vision": vision.status(),
        "sound": sound.status(),
        "links": reference.ytdlp() is not None,
        "music_folder": musiclib.STATE.get("folder"),
        "youtube": youtube.configured(),
        "platform": sys.platform,
        # a copy on a server (hosted.py): the page hides what needs this computer's own files and
        # apps, uploads in pieces, and says the limits before they are hit
        "hosted": hosted.on(),
        "limits": hosted.limits_public() if hosted.on() else None,
    }


# Mutating calls need an open project (the dashboard has none), and after
# they succeed the project is written to disk. Uploads, the finished-video
# tool and the reference library stand apart: they are not project state.
_NO_PROJECT_OK = ("/api/projects", "/api/upload", "/api/sample", "/api/locate", "/api/polish", "/api/music/folder",
                  "/api/references", "/api/profile", "/api/vibes", "/api/recipes", "/api/youtube")
_NOT_SAVED = ("/api/projects", "/api/upload", "/api/sample", "/api/voiceover/upload", "/api/locate", "/api/polish", "/api/music/folder", "/api/profile", "/api/vibes",
              "/api/recipes", "/api/youtube")


# My resources stand apart too: the profile page renames and deletes them with no video open.
_NO_PROJECT_OK += ("/api/resources",)
# So do the profile page's own answers: where you post, and your caption voice (not the
# Captions switch, /api/captions, which changes the video)
_PROFILE_ONLY = ("/api/post-to", "/api/captions/voice", "/api/captions/lines", "/api/captions/rules")
_NO_PROJECT_OK += _PROFILE_ONLY
_NOT_SAVED += _PROFILE_ONLY
# learning a template is not project state either (making one from it is)
_NO_PROJECT_OK += ("/api/templates/learn",)
_NOT_SAVED += ("/api/templates/learn",)
# and what VibeCut knows about the creator, with their answers (dna.py)
_NO_PROJECT_OK += ("/api/dna",)
_NOT_SAVED += ("/api/dna",)
# and her review of what the taste network rates highest (taste/review.py): no video's state
_NO_PROJECT_OK += ("/api/taste/review",)
_NOT_SAVED += ("/api/taste/review",)


@app.middleware("http")
async def project_scope(request: Request, call_next):
    path = request.url.path
    mutating = request.method in ("POST", "DELETE", "PATCH", "PUT") and path.startswith("/api/")
    if mutating and PROJECT["p"] is None:
        if not path.startswith(_NO_PROJECT_OK) or path.endswith(("/apply", "/look")):
            return JSONResponse({"detail": "Open a project first."}, status_code=409)
    response = await call_next(request)
    if mutating and response.status_code < 400 and not path.startswith(_NOT_SAVED) \
            and "/frames/" not in path:
        _save()
    return response


_PROPOSALS = perf.Memo("proposals", 8)
_BEFORE = perf.Memo("board before a turn", 8)


def _footage_key() -> tuple[tuple, tuple]:
    """(a name for the footage as it stands, what to hold on to so the name
    stays true): the catalogue and each clip's record with its readings,
    which are replaced, not edited, when a clip is read again (perf.py)."""
    recs = list(CLIPS.values())
    held = [CATALOG["cat"], *recs, *(r.get(k) for r in recs for k in ("shots", "sound", "faces", "signals"))]
    return perf.ident(*held), tuple(held)


def _session_stamp() -> tuple[tuple, tuple]:
    """What a replay of the log reads besides the log: the footage and the rough cut."""
    name, held = _footage_key()
    return (name, perf.digest(cut.for_story(PLAN["plan"]), VISION_USED["value"])), held


bd.STAMP = _session_stamp      # a new turn and the latest undo no longer replay every earlier turn (board.Session)


# A hosted worker (hosted.py): requests come only from the gateway, name no file but the
# person's own, and never reach a desktop-only endpoint. Added last, so it runs first.
app.add_middleware(hosted.Firewall)


@app.exception_handler(hosted.Refused)
async def _refused(_: Request, e: hosted.Refused) -> JSONResponse:
    return JSONResponse({"detail": e.detail}, status_code=e.status)


@app.get("/api/_worker/busy")
def api_worker_busy() -> dict:
    """For the gateway only (it never passes this address on): is anything of this
    person's still running? A worker with a job in flight isn't stopped for being idle."""
    live = lambda jobs, done: any(getattr(j, "stage", "done") not in done for j in jobs.values())  # noqa: E731
    busy = (live(indexer.JOBS, ("done", "error")) or live(export.JOBS, ("waiting", "done", "error", "cancelled"))
            or live(make.JOBS, ("done", "error")) or live(remix.JOBS, ("done", "error"))
            or live(reference.JOBS, ("done", "error")) or live(tpl.JOBS, ("done", "error"))
            or hosted.running_children() > 0)
    return {"busy": bool(busy)}


def _sweep_uploads() -> None:
    """Uploads no project uses, a day after they arrived: a drop that was never made into
    a video, a voiceover that was replaced. What any saved project points at stays."""
    try:
        used: set[str] = set()
        for pr in pj.list_all():
            used |= _paths_in(vars(pr))
        for folder in (UPLOADS, UPLOADS / "voiceover", UPLOADS / "parts"):
            if folder.is_dir():
                hosted.sweep(folder, 24 * 3600, keep=used | {str(UPLOADS / "voiceover"), str(UPLOADS / "parts")})
    except Exception as e:  # noqa: BLE001 -- housekeeping never stops the app
        print(f"sweep: {e!r}", file=sys.stderr)


def _paths_in(value, out: set[str] | None = None) -> set[str]:
    """Every string in a project's record that is a file under the upload folder."""
    out = set() if out is None else out
    if isinstance(value, dict):
        for v in value.values():
            _paths_in(v, out)
    elif isinstance(value, (list, tuple)):
        for v in value:
            _paths_in(v, out)
    elif isinstance(value, str) and value.startswith(str(UPLOADS)):
        out.add(value)
    elif hasattr(value, "__dict__") and not isinstance(value, type):
        _paths_in(vars(value), out)
    return out


def _make_proposals(direction: dict) -> dict:
    """The stories the shoot could be, for one direction. The same footage,
    rough cut and direction give the same stories, so they are built once
    (a session read and every replay of the log ask again)."""
    lean = None if direction.get("keywords") else (direction.get("themes", []), direction.get("labels", []))
    story_cut = cut.for_story(PLAN["plan"])

    def build() -> dict:
        return storyboard.build(list(CLIPS.values()), direction.get("text", ""),
                                vision=VISION_USED["value"], lean=lean, cut=story_cut,
                                voiceover=direction.get("voiceover"), style=direction.get("style"))
    if not perf.on():
        return build()
    name, held = _footage_key()
    return _PROPOSALS.get((name, perf.digest(direction, story_cut, VISION_USED["value"])), build, pin=held)


def _direction() -> dict | None:
    """The direction the proposals are currently built from."""
    for t in reversed(SESSION.turns):
        if t.direction is not None and not t.undone:
            return t.direction
    return None


def _lean_labels() -> set[str]:
    for t in reversed(SESSION.turns):
        if t.direction is not None and not t.undone:
            return set(t.direction.get("labels", []))
    return set()


def _board_public(b: dict | None) -> dict | None:
    """The board as the UI draws it: each shot with its clip, thumbnail and span."""
    cat = CATALOG["cat"]
    lean = _lean_labels()

    def shot(e: dict) -> dict:
        if bd.is_gap(e):
            return {**e, "key": bd.key(e), "clip_id": None, "thumb": "", "src_start": 0,
                    "src_end": e["end"], "lean": False}
        s = cat.shots.get(e["id"])
        return {**e, "key": bd.key(e), "clip_id": s.clip_id if s else e["id"].split(":")[0],
                "thumb": s.thumb if s else "", "src_start": s.start if s else e["start"],
                "src_end": s.end if s else e["end"],
                "lean": bool(s and lean and any(s.labels.get(l, 0) >= 0.2 for l in lean))}

    return None if b is None else {
        **{k: b[k] for k in ("option", "name", "structure")},
        "style": _style(b),
        "mood": b.get("mood"),       # the look leaned for the whole video (moods.py); parts and shots carry their own
        "locked": bd.locked(b),
        "beats": [{**bt, "shots": [shot(x) for x in bt["shots"]]} for bt in b["beats"]],
    }


def _session() -> dict:
    """Everything the UI renders: the board (enriched for display), the log, proposals."""
    cat = CATALOG["cat"]
    b = SESSION.board
    if perf.on() and b is not None:
        # the board as it stands is "the board before" whatever turn comes next: kept under the
        # log's name now, so the read after the next edit doesn't replay the log to find it
        name, held = _footage_key()
        _BEFORE.get((name, _log_name(SESSION.turns)), lambda: b, pin=held)
    board = _board_public(b)
    tl = timeline.build(b, CLIPS, _track())
    tl["frame"] = export.frame_size(tl["items"], CLIPS, _want())
    last = SESSION.last_active()
    ghosts = []
    cuts = seams.check(tl["items"], CLIPS) if b else []
    review: list[dict] = []
    if last and last.diff and not last.diff["replaced"]:
        # What the latest turn removed, so the board can show it struck through.
        prev = _board_before(last)
        # A second look at the turn: did it make any cut rougher (or fix one)?
        review = seams.review(seams.check(timeline.build(prev, CLIPS, _track())["items"], CLIPS) if prev else [], cuts)
        for r in last.diff["beats"]["removed"]:
            old = next((x for x in (prev or {}).get("beats", []) if x["id"] == r["id"]), None)
            idx = [x["id"] for x in (prev or {}).get("beats", [])].index(r["id"]) if old else 0
            ghosts.append({"index": idx, "title": r["title"],
                           "thumbs": [cat.shots[x["id"]].thumb for x in (old or {}).get("shots", [])
                                      if x["id"] in cat.shots]})
    return {
        "board": board,
        "structure_note": _structure_note(b),
        "last": {"turn": last.id, "diff": last.diff, "ghosts": ghosts, "review": review} if last else None,
        "scenes": {e["beat"]: e["word"] for e in (PROJECT["p"].events if PROJECT["p"] else []) if e.get("kind") == "scene_verdict"},
        "seams": cuts,
        "turns": [{
            "id": t.id, "kind": t.kind, "text": t.text, "reply": t.reply, "question": t.question,
            "choices": t.choices, "lines": _with_thumbs(t.lines, cat), "skipped": t.skipped,
            "undone": t.undone, "at": t.at, "has_ops": bool(t.ops) or t.direction is not None, "cost": t.cost,
            "sheets": t.sheets,
            "direction": {k: t.direction[k] for k in ("themes",) if k in t.direction} if t.direction else None,
        } for t in SESSION.turns],
        "proposals": SESSION.proposals,
        "llm": llm.available(),
        "ai_spent": _ai_spent(),
        "timeline": tl,
        "overlays": _overlays_public(b, cat, tl),
        "graphics": graphics.public(b, cat, tl.get("grid"), graphics.cached_places()),
        "workflow": WORKFLOW.public(),
        "cut": cut.summary(PLAN["plan"]) if PLAN["plan"] else None,
        "music": _music_public(),
        "bed": BED["job"].public() if BED["job"] else None,
        "mix": _mix_public(b, tl),
        "preferences": _prefs_public(),
        "habits": MAKE.get("last_habits") or [],
        "prefer": _prefer_public(),
        "voiceover": _voiceover_public(),
        # every voice on the video as one list, whichever way it came in (narration.py)
        "narration": narration.assets(b),
        "director": _director_brief(),
        "review": _review_brief(),
        "storyboard": _storyboard(),
        "version": _version(),
        "family": versions_api.brief_public(PROJECT["p"]),     # the versions of this video (versions.py)
        "project": _meta(),
        "brief": PROJECT["p"].brief if PROJECT["p"] else None,
        "exports": list(PROJECT["p"].exports) if PROJECT["p"] else [],
        "import_errors": list(PROJECT["p"].import_errors) if PROJECT["p"] else [],
        "reading": _reading(),
        "missing": _missing(),
        "capabilities": _capabilities(),
        # the sample project (sample.py), and "would you post this?" answered about this cut
        "sample": sample.is_sample(PROJECT["p"]),
        "verdict": _post_verdict(),
    }


# --------------------------------------------------------------------------
# smoother cuts: asked for, one undoable turn (smooth.py)
# --------------------------------------------------------------------------

class SmoothReq(BaseModel):
    order: bool = True
    nudge: bool = True


@app.post("/api/cutnotes")
def api_cutnotes() -> dict:
    """Check my cut: timestamped notes on the edit as it stands, from the
    checks every turn already runs (cutnotes.py). Free, no model, changes
    nothing; the check is kept on the project (kind `cut_check`) with what
    it found, so later turns can show whether the notes were acted on."""
    with LOCK:
        b = SESSION.board
        if not b:
            raise HTTPException(400, "There's no edit to check yet.")
        tl = timeline.build(b, CLIPS, _track())
        rep = cutnotes.notes(tl["items"], seams.check(tl["items"], CLIPS), overlays.resolve(b),
                             overlays.check(b, CATALOG["cat"]))
        last = SESSION.last_active()
        rep["turn"] = last.id if last else None
        if PROJECT["p"]:
            by: dict[str, int] = {}
            for n in rep["notes"]:
                for k in n["checks"]:
                    by[k] = by.get(k, 0) + 1
            PROJECT["p"].events.append({"kind": "cut_check", "turn": rep["turn"], "notes": len(rep["notes"]),
                                        "checks": by, "at": time.time()})
        return rep


@app.post("/api/smooth")
def api_smooth(req: SmoothReq) -> dict:
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "Choose a story first — there are no cuts to smooth yet.")
        ops, said = smooth.propose(SESSION.board, CLIPS, CATALOG["cat"], order=req.order, nudge=req.nudge)
        if not ops:
            raise HTTPException(409, said)
        SESSION.add({"kind": "direct", "text": "Smoother cuts", "ops": ops, "reply": said},
                    CATALOG["cat"], _make_proposals)
        return _session()


# --------------------------------------------------------------------------
# the sound under the edit: the board's own music, and one mixed track
# --------------------------------------------------------------------------

def _track():
    """The track under the edit: the storyboard's (set_music -- undoable,
    replayed), else whatever the music card last put under it."""
    m = (SESSION.board or {}).get("music")
    if m is not None and "track" in m:
        return musiclib.find(m["track"])
    return musiclib.current()


def _story_pixels(b: dict | None):
    """A sample of the story's pixels (its shots' thumbnails at 48×27), for
    fitting a look's grade. Reads JPEGs only; never the original files."""
    if not b:
        return None
    thumbs = reference._board_thumbs(b, CATALOG["cat"])
    if not thumbs:
        return None
    pick = [thumbs[i] for i in np.unique(np.linspace(0, len(thumbs) - 1, min(looks.GRADE_SHOTS, len(thumbs))).astype(int))]
    small = [x for x in (reference._read_jpeg(q, 48, 27) for q in pick) if x is not None]
    return grade.pixels(np.stack(small)) if small else None


def _style(b: dict | None, for_export: bool = False) -> dict | None:
    """The board's rendering style: a borrowed style, with the look filling
    in the joins and (at export, where pixels are touched) the grade.
    Preview and export both come through here so they can't disagree."""
    return looks.picture(b, _story_pixels(b) if for_export else None)


def _music_public() -> dict | None:
    return _music_of(SESSION.board, _track())


def _music_of(b: dict | None, t) -> dict | None:
    """The music under board `b` (track `t`) as the UI shows it."""
    if t is None:
        return None
    from cutgrammar import openverse as ov
    lic = (t.meta or {}).get("licence")
    m = (b or {}).get("music") or {}
    guide = bool(m.get("guide")) and m.get("track") == t.id
    return {"id": t.id, "title": t.title, "duration": round(t.duration, 2),
            "bpm": t.bpm, "audio": f"/api/music/audio/{t.id}",
            # the Volume slider: 1 = as it was placed (board.set_music volume)
            "volume": float(m.get("volume", 1.0)),
            # the fade handles on the music strip (board.set_music fade_in / fade_out)
            "fade_in": round(float(m.get("fade_in") or 0.0), 2),
            "fade_out": round(float(m.get("fade_out", 2.0)), 2),
            # the licence's credit line, for the caption (pasted with it on Save);
            # a trending sound (trend.py) has none: it isn't in the file
            "credit": None if guide else _credit_line(lic),
            # a song from YouTube's Audio Library on its standard licence: YouTube only (ytlib.py)
            "yt_only": ytlib.yt_only(lic),
            "guide": guide, "start_at": round(float(m.get("in") or 0.0), 2) if guide else None,
            # where in the song the edit's first second is (slid under the edit on its strip)
            "start": round(float(m.get("in") or 0.0), 3),
            "sfx": len(m.get("sfx") or [])}


def _credit_line(lic: dict | None) -> str | None:
    """The credit a track's licence asks for, whichever catalogue it came from."""
    if not lic:
        return None
    if ytlib.is_library(lic):
        return ytlib.credit(lic)
    from cutgrammar import openverse as ov
    return ov.credit(lic)


# Specs of mixes the UI has been told about, by key; the file is rendered
# on first request, so a session poll never waits for audio.
MIXES: dict[str, dict] = {}


_SESSION_TRACK = object()


def _mix_spec(b: dict | None, items: list[dict], track=_SESSION_TRACK) -> dict | None:
    """`track`: the music under `b`, when it isn't the session's board (a card's version)."""
    if not b or not items:
        return None
    t = _track() if track is _SESSION_TRACK else track
    sp = export.spans(items)
    plan, _ = export.plan_transitions(sp, CLIPS, _style(b))
    music = export.music_spec(t.path if t else None, b.get("music"))
    return audiomix.spec(sp, CLIPS, b.get("joins"), plan, music, audiomix.strips_of(b))


def _keep_mix(sp: dict) -> str:
    """Remember a mix spec so /api/mix can render it; its key."""
    k = audiomix.key_of(sp)
    MIXES[k] = sp
    while len(MIXES) > 64:   # only recent edits can still be asked for
        MIXES.pop(next(iter(MIXES)))
    return k


def _mix_public(b: dict | None, tl: dict, track=_SESSION_TRACK, keep: bool = True) -> dict | None:
    """What the preview plays: the same sound export will write. `keep`
    False: the joins and transitions only, with no sound to fetch (Watch it
    edit's steps, show.py, play nothing)."""
    sp = _mix_spec(b, tl["items"], track)
    if sp is None:
        return None
    k = _keep_mix(sp) if keep else ""
    joins = audiomix.joins_for(sp["items"], sp["joins"])
    # The picture side of the same plan export renders (plan_transitions):
    # per shot, frames of handle for a dissolve and any dip or flash, so the
    # player can show the join the file will have. Only non-trivial entries.
    trans = [{"key": it["key"], "head": p["head"], "tail": p["tail"], "blend": p.get("blend"),
              "fade_in": list(p["fade_in"]) if p["fade_in"] else None,
              "fade_out": list(p["fade_out"]) if p["fade_out"] else None,
              "swipe": bool(p.get("swipe"))}
             for it, p in zip(sp["items"], sp["transitions"] or [])
             if p["head"] or p["tail"] or p["fade_in"] or p["fade_out"] or p.get("blend")]
    size = tl.get("frame") or {"w": 1920, "h": 1080}
    bar = export._bar(size, _style(b))
    return {"key": k, "audio": f"/api/mix/{k}.wav" if keep else "", "transitions": trans,
            "bars": round(bar / size["h"], 4) if bar else 0.0,
            # `fits`: False where a carry was asked for but the shot wasn't
            # filmed long enough past the cut -- it plays as a clean break, and says so
            "joins": [{"after": it["key"], "at": sp["items"][i + 1]["seq_start"], **j,
                       "fits": audiomix.fits(sp["items"], CLIPS, i, j["sound"]),
                       **_picture_at(b, sp["transitions"] or [], i, it["key"])}
                      for i, (it, j) in enumerate(zip(sp["items"], joins))]}


def _picture_at(b: dict, plan: list[dict], i: int, k: str) -> dict:
    """What the picture does at the cut after item i (what will play), and
    what the creator picked there, if anything (transitions.py)."""
    p, q = (plan[i] if i < len(plan) else {}), (plan[i + 1] if i + 1 < len(plan) else {})
    if p.get("blend"):
        shown = p["blend"]
    elif p.get("fade_out") and q.get("fade_in"):
        shown = "flash" if p["fade_out"][1] == "white" else "dip_black"
    else:
        shown = "cut"
    one = (b.get("picture_joins") or {}).get(k)
    pick = one or b.get("picture_all") or {}
    return {"picture": shown, "picked": pick.get("kind"), "picked_dur": pick.get("dur"),
            "picked_all": bool(pick) and not one}


@app.get("/api/peaks")
def api_peaks() -> dict:
    """The sound waves the timeline draws: every shot's own sound, the
    sound strips, recorded takes and the music, in edit time (peaks.py)."""
    b = SESSION.board
    if not b:
        return {"per_s": peaks.PER_S, "shots": {}, "strips": {}, "voice": {}, "music": None}
    t = _track()
    items = timeline.build(b, CLIPS, t)["items"]
    return peaks.lanes(b, items, CLIPS, t.path if t else None)


@app.get("/api/captions.srt")
def api_captions_srt() -> Response:
    """The captions as a subtitle file (.srt), named after the video: for
    YouTube's subtitle upload, or another editor."""
    b = SESSION.board
    text = overlays.srt(b) if b else ""
    if not text:
        raise HTTPException(404, "this video has no captions to save")
    pr = PROJECT["p"]
    name = ((pr.name if pr else "") or (b or {}).get("name") or "Captions").replace('"', "'").replace("/", "-")
    return Response(text, media_type="application/x-subrip; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}.srt"; filename*=UTF-8\'\'{quote(name)}.srt'})


class CaptionsSrtReq(BaseModel):
    text: str               # the subtitle file's words (.srt / .vtt)
    name: str = ""          # its file name, for the turn's line


@app.post("/api/captions/srt")
def api_captions_srt_in(req: CaptionsSrtReq) -> dict:
    """A subtitle file brought in as captions (Premiere's and CapCut's
    import): each cue a caption at its time, as long as it was, hanging off
    the shot under it. One undoable turn; cues past the video's end are
    left out and said."""
    parsed = voiceover.parse(req.text or "")
    if parsed["source"] != "subtitles" or not parsed["lines"]:
        raise HTTPException(400, "That isn't a subtitle file: no timed lines (00:00:01,000 --> 00:00:03,000) in it.")
    with LOCK:
        b = SESSION.board
        if not b or not timeline.layout(b):
            raise HTTPException(409, "Put a shot on the timeline first: captions hang off the video.")
        total = bd._total(b)
        ops, past = [], 0
        for ln in parsed["lines"]:
            a, z = float(ln["start"]), min(float(ln["end"]), total)
            if a >= total - 0.05:
                past += 1
                continue
            if z - a < 0.1:
                continue
            ops.append({"op": "add_overlay", "kind": "caption", "text": ln["text"][:200], "start": round(a, 3),
                        "dur": round(z - a, 3)})
        if not ops:
            raise HTTPException(400, "Every line in that file starts after the video ends.")
        name = Path(req.name).name or "a subtitle file"
        text = f"{len(ops)} caption{'s' if len(ops) != 1 else ''} from {name}"
        reply = text + "." + (f" {past} line{'s' if past != 1 else ''} after the video's end left out." if past else "")
        SESSION.add({"kind": "direct", "text": text, "ops": ops, "reply": reply}, CATALOG["cat"], _make_proposals)
        return _session()


@app.get("/api/mix/{name}")
def api_mix(name: str) -> FileResponse:
    k = name.removesuffix(".wav")
    sp = MIXES.get(k)
    if sp is None:
        raise HTTPException(404, "that mix is out of date")
    try:
        path = audiomix.preview_file(sp, dict(CLIPS))
    except (OSError, subprocess.CalledProcessError) as e:
        raise HTTPException(500, f"couldn't mix the sound: {e}") from e
    return FileResponse(path, media_type="audio/wav",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})


def _overlays_public(b: dict | None, cat, tl: dict) -> dict:
    """Words on screen as both preview and export draw them: resolved times
    (on the beat, if the look says so), one style with the look's motion."""
    style = overlays.style_of(b)
    items = overlays.resolve(b)
    if (style.get("motion") or {}).get("beat_lock"):
        items = looks.beat_lock(items, tl.get("grid"), tl.get("total", 0.0))
    # each overlay's colour against what's behind it, from the video's own palette
    items = ink.for_board(items, style, timeline.layout(b), CLIPS)
    return {"items": items, "style": style, "findings": overlays.check(b, cat), "mode": _captions_mode(b),
            "look": {"id": (b or {}).get("look"), "overrides": looks.overrides(b), "all": looks.public()}}


def _voiceover_public() -> dict | None:
    """The voiceover the edit follows, for the Audio tab: its lines, where
    its timing came from, the lines left empty (from the proposal, so a
    filled gap still counts until the line is covered) and its strip."""
    v = (_direction() or {}).get("voiceover")
    if not v:
        return None
    b = SESSION.board or {}
    opt = next((o for o in (SESSION.proposals or {}).get("options", []) if o["key"] == "voice"), None)
    gaps = [{"line": g["line"], "text": g["text"], "at": g["at"], "dur": g["dur"], "reason": g["reason"]}
            for g in (opt or {}).get("gaps") or []]
    strip = next((x["id"] for x in (b.get("sound") or {}).get("strips") or [] if x.get("role") == "voice"), None)
    return {"source": v["source"], "timing": v["timing"], "lines": len(v["lines"]), "total": v["total"],
            "name": v.get("name"), "following": b.get("option") == "voice", "gaps": gaps, "strip": strip,
            "takes": len(v.get("takes") or []), "recorded": bool(v.get("recorded")),
            "unheard": sum(1 for t in v.get("takes") or [] if not t.get("heard")),
            "empty_now": sum(1 for bt in b.get("beats", []) for e in bt["shots"] if bd.is_gap(e)) if b else 0}


def _board_before(turn: bd.Turn) -> dict | None:
    """Replay up to (not including) `turn` -- cheap, the log is short."""
    def replay() -> dict | None:
        sub = bd.Session()
        sub.turns = earlier
        sub.replay(CATALOG["cat"], _make_proposals)
        return sub.board
    earlier = [t for t in SESSION.turns if t.id < turn.id]
    if not perf.on():
        return replay()
    # the same log over the same footage and rough cut replays to the same board: every
    # session read asked for it again (it is only read, to show what the last turn changed)
    name, held = _footage_key()
    return _BEFORE.get((name, _log_name(earlier)), replay, pin=held)


def _log_name(turns: list) -> str:
    """A name for a stretch of the turn log over the rough cut as it stands. Turns that are
    undone leave no mark on a board, so they are left out: the log before a turn that was
    just redone names the same board as before it was undone."""
    return perf.digest([(t.id, t.kind, t.ops, t.direction) for t in turns if not t.undone],
                       cut.for_story(PLAN["plan"]), VISION_USED["value"])


def _structure_note(b: dict | None) -> str | None:
    if not b:
        return None
    edits = sum(1 for t in SESSION.turns if not t.undone and t.ops
                and not any(o.get("op") == "choose_option" for o in t.ops))
    return b["structure"] + (f" Edited {edits}×." if edits else "")


def _with_thumbs(lines: list[dict], cat: bd.Catalog) -> list[dict]:
    out = []
    for l in lines:
        l = dict(l)
        if l.get("shot") and l["shot"] in cat.shots:
            l["thumb"] = cat.shots[l["shot"]].thumb
        out.append(l)
    return out


def _refresh_catalog() -> None:
    CATALOG["cat"] = bd.Catalog.from_clips(list(CLIPS.values()))
    SESSION.replay(CATALOG["cat"], _make_proposals)


def _public_clip(c: dict) -> dict:
    return {
        **{k: c[k] for k in ("id", "name", "duration", "width", "height", "capture_time",
                             "gps", "sampling", "index_seconds")},
        "video": f"/api/video/{c['id']}",
        "cut": _cut_of(c["id"]),
        "shots": [{
            "id": f"{c['id']}:{s['index']}", "index": s["index"], "start": s["start"],
            "end": s["end"], "best_t": s["best_t"], "quality": s["quality"],
            "aesthetic": s.get("aesthetic"), "labels": s.get("labels", [])[:4],
            "faces": s.get("faces", 0), "utility": s.get("utility"),
            "thumb": f"/api/thumbs/{c['id']}/{s['thumb']}",
        } for s in c["shots"]],
        # ~1 frame a second, for the rough cut's hover preview before the video seeks
        "samples": {"times": (c.get("samples") or {}).get("times", []),
                    "base": f"/api/samples/{c['id']}/"},
    }


def _cut_of(cid: str) -> dict | None:
    """What the rough cut decided about a clip: shown on the shelf, with its reason."""
    p = PLAN["plan"]
    d = p.clips.get(cid) if p else None
    if not d:
        return None
    return {"rejected": d["rejected"], "auto_rejected": d["auto_rejected"], "zh": d["zh"], "en": d["en"],
            "override": d["override"], "flags": d["flags"],
            "windows": {sid: s["use"] for sid, s in d["shots"].items()}}


def _project() -> dict:
    clips = sorted(CLIPS.values(), key=lambda c: (storyboard.parse_when(c.get("capture_time"))
                                                  or storyboard.datetime.max, c["name"]))
    return {"clips": [_public_clip(c) for c in clips], "vision": vision.status(), "project": _meta()}


# --------------------------------------------------------------------------
# import
# --------------------------------------------------------------------------

class LocateReq(BaseModel):
    files: list[dict]


@app.post("/api/locate")
def api_locate(req: LocateReq) -> dict:
    if hosted.on():
        # nothing on the server's disk is ever matched to a file in someone's browser: every clip is uploaded
        return {"resolved": {}, "missing": [f["relpath"] for f in req.files]}
    return locate.resolve(req.files, known=[c["path"] for c in CLIPS.values()])


UPLOADS = indexer.CACHE / "uploads"


# --------------------------------------------------------------------------
# The Google Fonts library for captions (fontlib.py): a list, a font, a file
# --------------------------------------------------------------------------

@app.get("/api/fonts/library")
def api_fonts_library(q: str = "", category: str | None = None, sort: str = "popular", offset: int = 0) -> dict:
    from . import fontlib
    try:
        return fontlib.search(q, category, sort if sort in fontlib.SORTS else "popular", max(0, offset))
    except fontlib.FontError as e:
        raise HTTPException(503, str(e)) from e


@app.get("/api/fonts/meta/{tid}")
def api_fonts_meta(tid: str) -> dict:
    from . import fontlib
    try:
        return fontlib.meta(tid)
    except fontlib.FontError as e:
        raise HTTPException(404, str(e)) from e


@app.get("/api/fonts/file/{tid}/{name}")
def api_fonts_file(tid: str, name: str) -> FileResponse:
    from . import fontlib
    try:
        path = fontlib.file(tid, name)
    except fontlib.FontError as e:
        raise HTTPException(404, str(e)) from e
    return FileResponse(path, media_type="font/woff2", headers={"Cache-Control": "public, max-age=31536000, immutable"})


@app.post("/api/upload")
async def api_upload(request: Request) -> dict:
    """Raw-body upload of one file the locator couldn't find on disk."""
    rel = unquote(request.headers.get("x-relpath", ""))
    batch = request.headers.get("x-batch", "default")
    name = hosted.safe_name(Path(rel).name) if hosted.on() else Path(rel).name
    if Path(name).suffix.lower() not in indexer.MEDIA_EXT:
        raise HTTPException(400, "only videos (.mp4 / .mov) and photos (.jpg / .heic / .png)")
    declared = request.headers.get("content-length")
    hosted.room_for_upload(UPLOADS, int(declared) if declared and declared.isdigit() else None)
    d = UPLOADS / ("".join(ch for ch in batch if ch.isalnum())[:32] or "default")
    d.mkdir(parents=True, exist_ok=True)
    dest = d / uuid.uuid4().hex[:8] / name  # keep the creator's file name
    dest.parent.mkdir()
    await _to_disk(request, dest, hosted.upload_bytes() if hosted.on() else None)
    hosted.check_file(dest)      # hosted: it must be the kind of file its name says, before ffmpeg opens it
    return {"path": str(dest)}


async def _to_disk(request: Request, dest: Path, cap: int | None, mode: str = "wb") -> int:
    """A request's body, streamed to `dest` as it arrives: never held in memory. Past
    `cap` bytes the file is removed and the upload refused. -> bytes written."""
    n = 0
    try:
        with open(dest, mode) as fh:
            async for chunk in request.stream():
                n += len(chunk)
                if cap is not None and n > cap:
                    raise hosted.Refused(f"That file is larger than the {round(cap / 1024 / 1024)} MB a clip can be "
                                         "in the beta.", 413)
                fh.write(chunk)
    except hosted.Refused:
        dest.unlink(missing_ok=True)
        raise
    return n


PART_ID = set("0123456789abcdef")


@app.post("/api/upload/chunk")
async def api_upload_chunk(request: Request) -> dict:
    """One piece of a clip (the hosted page sends a file in pieces, so no single
    request is large and a dropped connection costs one piece, not the file).
    Headers: x-upload (an id the page made up, hex), x-offset (where this
    piece starts), x-total (the file's size), x-relpath, x-batch. Pieces come
    in order; the last one finishes the file and answers as /api/upload does."""
    up = request.headers.get("x-upload", "")
    if not 8 <= len(up) <= 40 or set(up) - PART_ID:
        raise HTTPException(400, "bad upload id")
    try:
        offset, total = int(request.headers.get("x-offset", "")), int(request.headers.get("x-total", ""))
    except ValueError:
        raise HTTPException(400, "x-offset and x-total are numbers") from None
    name = hosted.safe_name(Path(unquote(request.headers.get("x-relpath", ""))).name)
    if Path(name).suffix.lower() not in indexer.MEDIA_EXT:
        raise HTTPException(400, "only videos (.mp4 / .mov) and photos (.jpg / .heic / .png)")
    cap = hosted.upload_bytes() if hosted.on() else None
    if cap is not None and total > cap:
        raise hosted.Refused(f"That file is larger than the {hosted.limits_public()['upload_mb']} MB a clip can be "
                             "in the beta.", 413)
    if total <= 0 or offset < 0 or offset >= total:
        raise HTTPException(400, "bad offset")
    parts = UPLOADS / "parts"
    parts.mkdir(parents=True, exist_ok=True)
    part = parts / f"{up}.part"
    have = part.stat().st_size if part.exists() else 0
    if offset == 0:
        hosted.room_for_upload(UPLOADS, total)
        have = 0
    elif offset != have:
        # a piece sent twice or out of order: say where the file stands, so the page carries on from there
        return JSONResponse({"detail": "out of order", "have": have}, status_code=409)
    wrote = await _to_disk(request, part, None if cap is None else max(0, min(cap, total) - offset),
                           "wb" if offset == 0 else "ab")
    if offset == 0:
        try:
            with open(part, "rb") as fh:
                head = fh.read(64)
        except OSError:
            head = b""
        if not hosted.kind_ok(name, head):
            part.unlink(missing_ok=True)
            raise hosted.Refused("That file isn't the kind its name says, so it wasn't kept.", 400)
    if offset + wrote < total:
        return {"have": offset + wrote}
    batch = request.headers.get("x-batch", "default")
    d = UPLOADS / ("".join(ch for ch in batch if ch.isalnum())[:32] or "default") / uuid.uuid4().hex[:8]
    d.mkdir(parents=True, exist_ok=True)
    dest = d / name
    os.replace(part, dest)
    return {"path": str(dest), "have": total}


class ImportReq(BaseModel):
    paths: list[str] = []
    folder: str | None = None


@app.post("/api/import")
def api_import(req: ImportReq) -> dict:
    paths = list(req.paths)
    if hosted.on():
        # only what this person uploaded: never a path or a folder of the server's own disk
        if req.folder:
            raise hosted.Refused("Adding a folder by its path " + hosted.HOSTED_ONLY_LOCAL)
        paths = [hosted.own(p, "That clip") for p in paths]
    if req.folder:
        if not os.path.isdir(req.folder):
            raise HTTPException(400, f"not a folder: {req.folder}")
        paths += indexer.find_videos(req.folder)
    asked = list(dict.fromkeys(paths))
    paths = [p for p in asked if os.path.isfile(p) and Path(p).suffix.lower() in indexer.MEDIA_EXT]
    pr = PROJECT["p"]
    # A file that isn't there (moved since the project was saved, a bad
    # path) is reported on the footage screen, not dropped on the floor.
    gone = [{"path": p, "error": "no such file" if not os.path.isfile(p) else "only videos and photos"}
            for p in asked if p not in paths]
    if pr is not None and gone:
        with LOCK:
            pr.import_errors = [e for e in pr.import_errors if e.get("path") not in {g["path"] for g in gone}] + gone
    if not paths:
        raise HTTPException(400, "no videos or photos" if not gone else gone[0]["error"] + ": " + Path(gone[0]["path"]).name)
    # Adding to a session: only what isn't on the shelf already gets indexed.
    fresh = [p for p in paths if indexer.clip_id(p) not in CLIPS]

    def done(job: indexer.Job) -> None:
        with LOCK:
            for c in job.clips:
                CLIPS[c["id"]] = c
                MISSING.pop(c["id"], None)  # found again by adding it once more
            VISION_USED["value"] = vision.status() == "ready"
            _refresh_catalog()
            if pr is not None:
                # Files that couldn't be read stay listed (with a retry) until they can.
                tried = {p for p in paths}
                pr.import_errors = [e for e in pr.import_errors if e.get("path") not in tried] + list(job.errors)
            _said("clips_added", clips=len(job.clips), photos=sum(1 for c in job.clips if c.get("photo")),
                  seconds=sum(float(c.get("duration") or 0) for c in job.clips), unreadable=len(job.errors))
            if job.errors:
                _said("import_failed", files=len(job.errors))
            if not job.clips:
                return
            # Stage 1 + 2: reject and trim, then stop at the gate for a person.
            PLAN["plan"] = cut.compute(CLIPS, PLAN["plan"])
            if WORKFLOW.state in ("intake", "indexing"):
                if WORKFLOW.state == "intake":
                    WORKFLOW.advance("indexing", f"{len(job.clips)} clips indexed")
                WORKFLOW.advance("rough-cut", "reject + trim computed")
                WORKFLOW.advance("cut-review", cut.summary(PLAN["plan"])["line_en"])
                # the clips are read: start fetching music for their pace now, so
                # "Make my video" finds tracks waiting rather than hunting (make.py)
                if musiclib.STATE["status"] != "ready" and os.environ.get("VIBECUT_BED", "1") != "0":
                    try:
                        bed.prefetch(tempo.read(list(CLIPS.values()), cut.for_story(PLAN["plan"]))["pace"])
                    except Exception:  # noqa: BLE001 -- a warm-up, nothing more
                        pass
            else:
                WORKFLOW.reopen("system", f"{len(job.clips)} new clip(s) to review")
            SESSION.replay(CATALOG["cat"], _make_proposals)
        if pr is not None and pr is PROJECT["p"]:
            _save()

    job = indexer.start(fresh, done, known=len(paths) - len(fresh))
    if pr is not None:
        READING[pr.id] = job.id      # a reload while it reads picks the progress back up (session "reading")
    return job.public()


def _missing() -> list[dict]:
    """Clips whose file isn't where it was read (moved, renamed, a drive not
    plugged in): named on the page with a way to point at the file again,
    instead of a black picture and nothing said. `in_edit` = a shot of it is
    in the video, so the preview and the export are what it costs. Those
    found missing when the video was opened wait in MISSING, kept on the
    project; one that vanishes while it is open is still in CLIPS."""
    on = {e.get("id", "").split(":")[0] for bt in (SESSION.board or {}).get("beats", []) for e in bt["shots"] if e.get("id")}
    out = []
    for cid, m in MISSING.items():
        if cid in CLIPS:
            continue
        rec = m.get("rec") or {}
        out.append({"id": cid, "name": rec.get("name") or Path(m["path"]).name, "path": m["path"], "in_edit": cid in on,
                    "can": rec != {}})
    for cid, c in CLIPS.items():
        p = c.get("path") or ""
        if c.get("photo") or os.path.isfile(p):
            continue
        out.append({"id": cid, "name": c.get("name") or Path(p).name, "path": p, "in_edit": cid in on, "can": True})
    if hosted.on():  # a hosted copy never shows its own file paths
        for m in out:
            m["path"] = ""
    return out


# Clips of the open project whose file was gone when it was opened: their
# path and reading, by id, until the file is pointed at again (/relink).
MISSING: dict[str, dict] = {}


class RelinkReq(BaseModel):
    path: str


@app.post("/api/clips/{cid}/relink")
def api_relink(cid: str, req: RelinkReq) -> dict:
    """The file of a clip that went missing, pointed at again. Only the same
    clip is taken: as long, the same size of picture (a copy, or the file
    moved). Its reading, the edit and everything made from it stay as they
    are; only where the file lives changes."""
    path = hosted.own(req.path, "That clip") if hosted.on() else req.path
    with LOCK:
        c = CLIPS.get(cid) or (MISSING.get(cid) or {}).get("rec")
        if c is None:
            raise HTTPException(404, "That clip isn't in this video, or its reading is gone: add the file again.")
        if not os.path.isfile(path):
            raise HTTPException(400, f"Can't find {Path(path).name} on this computer.")
        try:
            info = media.probe(path)
        except Exception:  # noqa: BLE001 -- not a file ffprobe can read
            raise HTTPException(400, f"{Path(path).name} isn't a video VibeCut can open.") from None
        v = next((st for st in info.get("streams", []) if st.get("codec_type") == "video"), None)
        dur = float(info.get("format", {}).get("duration") or 0)
        want = float(c.get("duration") or 0)
        dims = {(int(v.get("width") or 0), int(v.get("height") or 0))} if v else set()
        same = v is not None and abs(dur - want) <= max(0.15, want * 0.01) and \
            (int(c.get("width") or 0), int(c.get("height") or 0)) in dims | {(h, w) for w, h in dims}
        if not same:
            raise HTTPException(409, f"{Path(path).name} isn't the same clip: it is {dur:.1f} s long and "
                                     f"{c.get('name') or 'the missing one'} was {want:.1f} s. Pick the file it was copied or moved to.")
        was = (MISSING.get(cid) or {}).get("path") or c.get("path")
        c["path"] = path
        pr = PROJECT["p"]
        if pr is not None:   # the footage screen's "has moved" line for it goes too
            pr.import_errors = [e for e in pr.import_errors if e.get("path") != was]
        if cid in MISSING:
            MISSING.pop(cid)
            CLIPS[cid] = c
            PLAN["plan"] = cut.compute(CLIPS, PLAN["plan"])
            _refresh_catalog()
            SESSION.replay(CATALOG["cat"], _make_proposals)
    _save()
    return _session()


# The import job each project is reading right now, by project id: the page
# asks for it again after a reload instead of showing an empty Clips page.
READING: dict[str, str] = {}


def _reading() -> dict | None:
    pr = PROJECT["p"]
    jid = READING.get(pr.id) if pr is not None else None
    job = indexer.JOBS.get(jid) if jid else None
    if job is None or job.stage in ("done", "error"):
        return None
    return job.public()


@app.get("/api/jobs/{job_id}")
def api_job(job_id: str) -> dict:
    job = indexer.JOBS.get(job_id)
    if not job:
        raise HTTPException(404)
    return job.public()


@app.get("/api/project")
def api_project() -> dict:
    return _project()


@app.delete("/api/project")
def api_clear() -> dict:
    """Start the open project over: its footage, log and gate. The files
    on disk and their index are untouched."""
    global SESSION, WORKFLOW
    with LOCK:
        CLIPS.clear()
        MISSING.clear()
        SESSION = bd.Session()
        PREFS.new_project()
        WORKFLOW = Workflow()
        PLAN["plan"] = None
        if PROJECT["p"]:
            PROJECT["p"].brief = None
            PROJECT["p"].import_errors = []
        _refresh_catalog()
    return _project()


# --------------------------------------------------------------------------
# projects: the dashboard's list, and which one is open (projects.py)
# --------------------------------------------------------------------------

class ProjectReq(BaseModel):
    name: str = ""


class BriefReq(BaseModel):
    message: str | None = None
    style: dict | None = None
    said: str = ""


def _summaries(stale: list[str] | None = None) -> list[dict]:
    cur = PROJECT["p"]
    out = []
    for p in pj.list_all():
        if cur is not None and p.id == cur.id:
            out.append(cur.summary(CLIPS, SESSION.board))
        else:
            if stale is not None and pj.stale(p):
                stale.append(p.id)
            out.append(p.summary())
    return versions.mark_main(out)     # one card per family at Home: which version it shows


# Projects saved before Home showed the made video get its picture and
# length filled once, in the background (projects.refresh_snapshot).
FILL: dict = {"running": False, "tried": set()}


def _fill(ids: list[str]) -> None:
    for pid in ids:
        try:
            pj.refresh_snapshot(pid)
        except Exception as e:  # noqa: BLE001 -- the card keeps its clip's picture
            print(f"[recent] couldn't fill {pid}: {e}", flush=True)
    FILL["running"] = False


@app.get("/api/projects")
def api_projects() -> dict:
    stale: list[str] = []
    out = {"projects": _summaries(stale), "open": PROJECT["p"].id if PROJECT["p"] else None,
           "capabilities": _capabilities()}
    todo = [pid for pid in stale if pid not in FILL["tried"]]
    if todo and not FILL["running"]:
        FILL["running"] = True
        FILL["tried"].update(todo)
        threading.Thread(target=_fill, args=(todo,), daemon=True).start()
    # Home asks again while this is non-zero, to show the filled cards
    out["filling"] = len(todo) + (1 if FILL["running"] and not todo else 0)
    return out


@app.post("/api/projects")
def api_project_create(req: ProjectReq) -> dict:
    _save()
    pr = pj.create(req.name)
    _open_project(pr.id)
    return {"project": _meta(), "session": _session()}


@app.post("/api/sample")
def api_sample_project() -> dict:
    """A made-up shoot to try the app with (sample_clips.py; sample.py is the prepared set of the first run): a new video, and seven
    generated clips copied into this person's own uploads for it to read.
    Offered on the hosted beta's Home, never started by itself. -> the video
    and the clips' paths, which the page imports like any others."""
    from . import sample_clips
    if not hosted.on():
        raise HTTPException(404, "The sample clips are for the hosted beta.")
    hosted.room_for_upload(UPLOADS, None)
    try:
        paths = sample_clips.copy_into(UPLOADS)
    except sample_clips.SampleError as e:
        raise HTTPException(503, str(e)) from e
    _save()
    pr = pj.create("Sample video")
    _open_project(pr.id)
    return {"project": _meta(), "paths": paths}


@app.post("/api/projects/{pid}/open")
def api_project_open(pid: str) -> dict:
    if PROJECT["p"] is not None and PROJECT["p"].id == pid:
        return {"project": _meta(), "session": _session()}
    _save()
    try:
        _open_project(pid)
    except pj.ProjectError as e:
        raise HTTPException(404, str(e)) from e
    return {"project": _meta(), "session": _session()}


@app.post("/api/projects/close")
def api_project_close() -> dict:
    _save()
    _close_project()
    return {"projects": _summaries(), "open": None}


@app.patch("/api/projects/{pid}")
def api_project_rename(pid: str, req: ProjectReq) -> dict:
    name = req.name.strip()[:80]
    if not name:
        raise HTTPException(400, "give it a name")
    cur = PROJECT["p"]
    if cur is not None and cur.id == pid:
        cur.name, cur.auto_name = name, False
        _save()
        versions.rename_family(versions.family_of(cur), name, live=cur)    # one name for all its versions
        return {"project": _meta()}
    try:
        pr = pj.load(pid)
    except pj.ProjectError as e:
        raise HTTPException(404, str(e)) from e
    pr.name, pr.auto_name = name, False
    pj.save(pr)
    versions.rename_family(versions.family_of(pr), name, live=cur)
    return {"project": pr.summary()}


@app.get("/api/projects/{pid}/poster")
def api_project_poster(pid: str) -> FileResponse:
    """The picture on a video's card at Home: a frame of its export (recent.py)."""
    from . import recent
    cur = PROJECT["p"]
    try:
        pr = cur if cur is not None and cur.id == pid else pj.load(pid)
    except pj.ProjectError as e:
        raise HTTPException(404, str(e)) from e
    v = recent.video_of(pr.exports)
    if v is None:
        raise HTTPException(404, "not exported")
    try:
        return FileResponse(recent.poster(v[1]), media_type="image/jpeg")
    except ValueError as e:
        raise HTTPException(500, str(e)) from e


@app.get("/api/projects/{pid}/picture")
def api_project_picture(pid: str) -> FileResponse:
    """The picture on a video's card at Home: the edit at its clearest, a
    full-size frame of the original clip (recent.pick_still). A clip that
    has moved is a 404, and the card falls back to the next picture."""
    from . import recent
    cur = PROJECT["p"]
    if cur is not None and cur.id == pid:
        st = pj.snapshot_of(CLIPS, SESSION.board).get("still")
    else:
        try:
            st = (pj.load(pid).snapshot or {}).get("still")
        except pj.ProjectError as e:
            raise HTTPException(404, str(e)) from e
    if not st:
        raise HTTPException(404, "no picture yet")
    try:
        return FileResponse(recent.clip_still(st), media_type="image/jpeg")
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except ValueError as e:
        raise HTTPException(500, str(e)) from e


@app.post("/api/projects/{pid}/share")
def api_project_share(pid: str) -> dict:
    """Share from Home: the video's export, ready for the Share box. The
    project is opened, because the words to post with, the music credit
    and the cover are read from it; an export from an earlier run of the
    app is taken up again from its record (recent.revive)."""
    from . import recent
    if PROJECT["p"] is None or PROJECT["p"].id != pid:
        _save()
        try:
            _open_project(pid)
        except pj.ProjectError as e:
            raise HTTPException(404, str(e)) from e
    pr = PROJECT["p"]
    v = recent.video_of(pr.exports)
    if v is None:
        raise HTTPException(409, "Its exported file isn't where it was saved any more. Open it and export it again.")
    rec = v[1]
    job = export.JOBS.get(rec.get("job") or "")
    if job is None or job.stage != "done" or job.path != rec["path"]:
        with LOCK:
            if not rec.get("job"):
                rec["job"] = uuid.uuid4().hex[:10]
            try:
                items = timeline.build(SESSION.board, CLIPS, _track())["items"] if SESSION.board else []
            except Exception:  # noqa: BLE001 -- clips gone since: the file still shares
                items = []
            job = recent.revive(rec, items, dict(CLIPS))
    return job.public()


@app.delete("/api/projects/{pid}")
def api_project_delete(pid: str, family: bool = False) -> dict:
    """Removes the project record only -- never a clip, never an export.
    `family`: every version of that video (Home's card is the whole family)."""
    ids = [pid]
    if family:
        try:
            ids = [p.id for p in versions.members(versions.family_of(pj.load(pid)), live=PROJECT["p"])] or [pid]
        except pj.ProjectError as e:
            raise HTTPException(404, str(e)) from e
    if PROJECT["p"] is not None and PROJECT["p"].id in ids:
        _close_project()
    try:
        for one in ids:
            pj.delete(one)
    except pj.ProjectError as e:
        raise HTTPException(404, str(e)) from e
    return {"projects": _summaries(), "open": PROJECT["p"].id if PROJECT["p"] else None}


@app.post("/api/project/brief")
def api_project_brief(req: BriefReq) -> dict:
    """The one-line description and style answers, kept on the project
    until the story is built (and after, as a record of what was asked)."""
    pr = PROJECT["p"]
    if pr is None:
        raise HTTPException(409, "Open a project first.")
    if req.message is None or not req.message.strip():
        pr.brief = None
    else:
        pr.brief = {"message": req.message.strip(), "style": brief.clean_style(req.style) or {},
                    "said": req.said, "at": time.time()}
        if pr.brief["style"].get("captions") == "transcribe":
            # Transcribing takes a while; start now so the subtitles are
            # ready when a story is chosen. On this Mac, free, cached.
            subtitles.prefetch(list(CLIPS.values()), req.message)
    return _session()


# --------------------------------------------------------------------------
# storyboards
# --------------------------------------------------------------------------

class ChatReq(BaseModel):
    message: str
    # Answers to the style questions (brief.py), sent with the first description.
    style: dict | None = None
    # The cost the chat box showed for this message (/api/chat/estimate). On
    # the course key only a message sent with its cost shown is answered.
    ai_ok: float | None = None
    # The moment it's about (edit seconds: a clicked shot or the paused
    # frame), or None for the whole video.
    t: float | None = None
    # The box's id for this message, so Stop can find it.
    rid: str | None = None
    # A stretch of the edit dragged on the timeline, [from, to] in edit
    # seconds: the message is about exactly those seconds. It names seconds
    # of one state of the edit, so it comes with that state's `version`
    # (session.version.rev) and is refused once the edit has moved on.
    range: list[float] | None = None
    version: str | None = None


def _stretch_of(rng: list[float] | None, version: str | None) -> dict | None:
    """The stretch a request is about, mapped onto the edit as it is (under
    LOCK), or None when it's about no stretch. Refused, in a plain sentence,
    when the edit isn't the one the stretch was dragged on: the same seconds
    may hold a different picture now."""
    if rng is None:
        return None
    if len(rng) != 2:
        raise HTTPException(422, "a stretch is two times: where it starts and where it ends")
    if not SESSION.board:
        raise HTTPException(409, "There's no video to select a stretch of yet.")
    if version != _version()["rev"]:
        raise HTTPException(409, stretch.STALE)
    try:
        return timeline.under(SESSION.board, rng[0], rng[1])
    except timeline.RangeError as e:
        raise HTTPException(409, str(e)) from e


def _stretch_locked(ops: list[dict]) -> str | None:
    """A plain sentence when a change on a stretch would alter a scene she
    locked (worked out on a copy; nothing lands), else None."""
    hurt = scenes.in_the_way(SESSION.board, copy.deepcopy(ops), CATALOG["cat"], SESSION.proposals)
    if not hurt:
        return None
    names = overlays.what_list([f"“{n}”" for n in hurt])
    return (f"{names} {'is' if len(hurt) == 1 else 'are'} locked, so these seconds stay as you left them. "
            f"Unlock {'it' if len(hurt) == 1 else 'them'} under Scenes, above the timeline, to change them.")


def _chat_gate(ai_ok: float | None) -> str | None:
    """Who answers this message, or a refusal. On OpenAI's course key ($25
    for the whole team) a message goes only when the box showed its cost."""
    who = llm.chat_provider()
    if who == "openai" and ai_ok is None:
        raise HTTPException(409, "Send it from the chat box, which shows what a message costs before it goes.")
    return who


def _chat_spent(out: dict, where: str) -> float | None:
    """Keep what an answer cost with the project; -> dollars."""
    u = out.get("usage") or {}
    if "cost" not in u:
        return None
    if PROJECT["p"] is not None:
        PROJECT["p"].events.append({"kind": "chat", "at": time.time(), "where": where, "model": u.get("model"),
                                    "cost": u["cost"], "tokens_in": u.get("prompt_tokens"),
                                    "tokens_out": u.get("completion_tokens"),
                                    # which server answered, and whether it was the real model (oai.url)
                                    "live": u.get("live"), "endpoint": u.get("endpoint")})
    return u["cost"]


def _ai_spent() -> float:
    """Dollars AI has cost on this video: every chat answer, AI-planned Make,
    check of the edit and reading in the talk before it (director.py)."""
    pr = PROJECT["p"]
    if pr is None:
        return 0.0
    return round(sum(float(e.get("cost") or (e.get("ai") or {}).get("cost") or 0) for e in pr.events
                     if e.get("kind") in ("chat", "make", "check", "director", "motion")), 4)     # a review note's answer is a "chat" event


class QuestionsReq(BaseModel):
    message: str


@app.get("/api/session")
def api_session() -> dict:
    with LOCK:
        return _session()


@app.post("/api/chat")
def api_chat(req: ChatReq) -> dict:
    """One conversational turn: message -> operations -> applied, diffed, undoable.
    The AI is asked outside the lock, so the app keeps playing and answering
    while it thinks; the answer is applied to the edit as it is when it lands."""
    msg = req.message.strip()
    if not msg:
        raise HTTPException(400, "empty message")
    if not CLIPS:
        raise HTTPException(400, "drop some clips in first")
    if WORKFLOW.state not in ("story", "styling"):
        # The gate: nothing is built on the rough cut until a person has seen it.
        raise HTTPException(409, "Look over what was cut first — approve it, then we’ll build the story.")
    with LOCK:
        cat = CATALOG["cat"]
        if llm.chat_provider() == "openai" and req.ai_ok is None and SESSION.board is None:
            # The first story built from the brief, by the app, not a message
            # someone priced and sent: by keywords, free, as with no AI.
            who = None
        else:
            who = _chat_gate(req.ai_ok)
        # a stretch dragged on the timeline: refused here if the edit moved on since
        over = _stretch_of(req.range, req.version)
        if who:
            context, image = _target(req.t if over is None else (over["a"] + over["b"]) / 2)
            if over is not None:
                context = stretch.describe(over, cat)     # the stretch, not the one shot under its middle
            asked, asked_on = llm.prepare(msg, cat, SESSION, PREFS.for_model(), moment=context), SESSION
        else:
            out = llm.interpret_offline(msg, cat, SESSION, PREFS.for_model())
            if over is not None and out.get("error"):
                # said where the box is: what still works on the stretch without AI
                out["error"] = out["error"].replace(" Timeline edits and Undo still work.", "") + (
                    f" The stretch {stretch.name(over)} is still selected: Speed, Effects, Colour and a caption "
                    "on the right change just those seconds.")
    if who:
        rid = req.rid or ""
        try:
            out = llm.ask(asked, image, who)
        except llm.LLMError as e:
            with LOCK:
                paid = _chat_spent({"usage": e.usage}, "chat")
                if paid:
                    _save()     # a failed request isn't saved by the middleware; what it cost must be
            STOPPED.discard(rid)
            raise HTTPException(502, str(e) + (f" That try cost {_cents(paid)}." if paid else "")) from e
    with LOCK:
        if out.get("error"):
            raise HTTPException(409, out["error"])
        cost = _chat_spent(out, "chat") if who else None
        if who and rid in STOPPED:
            # Stop was pressed while it thought: the answer is dropped, its cost is kept
            STOPPED.discard(rid)
            return {**_session(), "stopped": True, "stop_cost": cost}
        if who and asked_on is not SESSION:
            raise HTTPException(409, "Another video was opened while the AI answered, so nothing was changed.")
        if over is not None and req.version != _version()["rev"]:
            # the edit moved on while it thought: its answer was about seconds that may hold something else now
            if cost:
                _save()
            raise HTTPException(409, "Your edit changed while the AI was answering, so nothing was changed: the "
                                     "stretch you selected may not be the same seconds any more. Select it again."
                                     + (f" That answer cost {_cents(cost)}." if cost else ""))
        direction = out.get("direction")
        if direction is not None:
            direction = {**direction, "text": msg}
            # A new description of the video keeps the voiceover it's told over.
            vo = (_direction() or {}).get("voiceover")
            if vo:
                direction["voiceover"] = vo
            # ...and the style answers, unless this message brings new ones.
            style = brief.clean_style(req.style) or (_direction() or {}).get("style")
            if style:
                direction["style"] = style
        ops = out.get("ops", [])
        if req.t is not None or over is not None:
            ops = [o for o in ops if o.get("op") != "choose_option"]   # about a moment of this edit, never a new one
        ops = llm.expand(ops, SESSION.board, CATALOG["cat"], SESSION.proposals)
        said = out.get("reply", "")
        if over is not None and out.get("stretch"):
            # the change on the stretch itself: cuts at its two ends, then the ordinary ops on what is
            # between (stretch.py). First, so the model's other ops find the shots by the ids it read.
            try:
                mine = stretch.ops(SESSION.board, cat, SESSION.proposals, over["a"], over["b"], out["stretch"])
                held = _stretch_locked(mine)
                if held:
                    said = held      # whatever the model said it did, it didn't: the scene is locked
                else:
                    ops = mine + ops
            except timeline.RangeError as e:
                said = f"{said} {e}".strip()
        was = SESSION.board
        turn = SESSION.add({"kind": "chat", "text": msg, "ops": ops,
                            "reply": said, "question": out.get("question"),
                            "choices": out.get("choices", []) if out.get("question") else [],
                            "direction": direction, "cost": cost}, CATALOG["cat"], _make_proposals)
        if over is not None and ops:
            # what it did outside the stretch, read off the boards, never off what the model says it did
            turn.reply = " ".join([turn.reply, *stretch.reach(was, SESSION.board, over["a"], over["b"])]).strip()
        landed = (SESSION.board or {}).get("overlay_style") or {}
        for o in ops:   # a caption look asked for in words follows the creator too, once it is on the edit
            picks = {f"caption_{k}": o[k] for k in ("template", "enter") if k in o and landed.get(k, "-") == o[k]}
            if o.get("op") == "overlay_style" and SESSION.board is not None and picks:
                defaults.note(**picks)
        if over is not None:
            # where that stretch is now (a new speed made it longer or shorter), for the band on the timeline
            return {**_session(), "stretch": stretch.after(was, SESSION.board, over["a"], over["b"])}
        return _session()


# Chat requests whose Stop was pressed while the AI thought (by the id the box gave them).
STOPPED: set[str] = set()


class StopReq(BaseModel):
    rid: str


@app.post("/api/chat/stop")
def api_chat_stop(req: StopReq) -> dict:
    """Stop: the answer, when it comes, changes nothing. What it cost is still
    counted (the AI has already been asked). Needs no lock: the chat that is
    waiting holds none."""
    if req.rid:
        STOPPED.add(req.rid)
    return {"ok": True}


def _cents(usd: float) -> str:
    return "under 1¢" if usd < 0.01 else f"{round(usd * 100)}¢" if usd < 1 else f"${usd:.2f}"


def _target(t: float | None) -> tuple[str, str | None]:
    """The moment a chat message is about (a clicked shot or the paused
    frame), as text for the model and its frame; nothing when it's about the
    whole video or there's nothing there."""
    if t is None or not SESSION.board:
        return "", None
    try:
        m = _moment(t)
    except HTTPException:
        return "", None
    return moment.describe(m), moment.image(m)


@app.get("/api/chat/estimate")
def api_chat_estimate(t: float | None = None) -> dict:
    """What one chat message would cost now, before it is sent (about the
    moment at `t`, if given), and what AI has cost on this video so far.
    Never calls a model."""
    with LOCK:
        who = llm.chat_provider()
        if not who:
            return {"provider": None, "model": None, "tokens_in": 0, "usd": [0.0, 0.0], "on": False,
                    "spent": _ai_spent()}
        extra, frame = 300, False
        if t is not None and SESSION.board:
            try:
                m = _moment(t, words=False)
                extra, frame = extra + 400 + len(moment.describe(m)), bool(m.get("frame"))
            except HTTPException:
                pass
        est = llm.estimate(_prompt_chars() + extra, frame)
        # what each typed character adds, so a long message's price moves as it's typed
        per_char = llm.chat_prices()[1] / llm.CHARS_PER_TOKEN / 1e6
        return {**est, "on": True, "spent": _ai_spent(), "per_char": per_char, "base_chars": 300}


def _prompt_chars() -> int:
    """The chat prompt's length before the creator's words. It hardly moves
    between messages, so it is measured once per state of the edit."""
    state = (id(SESSION), len(SESSION.turns), sum(1 for x in SESSION.turns if x.undone), id(CATALOG["cat"]))
    if _ESTIMATE.get("state") != state:
        _ESTIMATE.update(state=state, chars=llm.prompt_chars(CATALOG["cat"], SESSION, PREFS.for_model()))
    return _ESTIMATE["chars"]


class MomentReq(BaseModel):
    t: float
    message: str = ""
    # earlier exchanges in this pause's chat box, oldest first: {"who": "you"|"ai", "text"}
    history: list[dict] = []
    # the cost the box showed (see ChatReq.ai_ok)
    ai_ok: float | None = None


def _moment(t: float, words: bool = True) -> dict:
    b = SESSION.board
    if not b:
        raise HTTPException(409, "Pick a story first.")
    # the words on screen need every overlay resolved (ink included), which
    # is slow; the box's header doesn't need them, only the message does
    items = _overlays_public(b, CATALOG["cat"], {})["items"] if words else []
    m = moment.at(b, CATALOG["cat"], CLIPS, items, t)
    if m is None:
        raise HTTPException(404, "Nothing in the edit at that moment.")
    return m


@app.post("/api/moment")
def api_moment(req: MomentReq) -> dict:
    """The paused moment: what the chat box is pinned to, and what one message
    about it would cost. Never calls the model."""
    with LOCK:
        m = _moment(req.t, words=False)
        who = llm.chat_provider()
        # + the moment's own lines and words, roughly
        return {"header": moment.header(m), "key": m["key"], "llm": who is not None, "provider": who,
                "estimate": moment.estimate(_prompt_chars() + 400 + len(moment.describe(m)), bool(m.get("frame")))}


_ESTIMATE: dict = {}


@app.post("/api/moment/chat")
def api_moment_chat(req: MomentReq) -> dict:
    """One message about the paused moment -> a reply and, where it fits, the
    edit it proposes. Proposed only: Apply sends the ops to /api/ops, one
    undoable turn, like every other edit."""
    msg = req.message.strip()
    if not msg:
        raise HTTPException(400, "empty message")
    if llm.chat_provider() is None:
        raise HTTPException(409, "Chatting about a moment needs AI: turn AI on in the top bar. Each message shows "
                                 "what it costs before it's sent." if oai.has_key() else
                                 "Chatting about a moment needs AI, and there's no AI key on this Mac.")
    with LOCK:
        who = _chat_gate(req.ai_ok)
        m = _moment(req.t)
        said = "\n".join(f"{'CREATOR' if h.get('who') == 'you' else 'YOU (earlier)'}: {h.get('text', '')}"
                         for h in req.history[-6:] if isinstance(h, dict))
        context = moment.describe(m) + (f"\nEarlier in this conversation about this moment:\n{said}" if said else "")
        try:
            out = llm.interpret(msg, CATALOG["cat"], SESSION, PREFS.for_model(), moment=context,
                                image_b64=moment.image(m), who=who)
        except llm.LLMError as e:
            paid = _chat_spent({"usage": e.usage}, "moment")
            if paid:
                _save()     # a failed request isn't saved by the middleware; what it cost must be
            raise HTTPException(502, str(e) + (f" That try cost {_cents(paid)}." if paid else "")) from e
        cost = _chat_spent(out, "moment")
        ops = llm.expand([o for o in out.get("ops") or [] if o.get("op") != "choose_option"], SESSION.board,
                         CATALOG["cat"], SESSION.proposals)
        preview = None
        if ops:
            # what Apply would change, computed on a copy -- never reported by the model
            try:
                trial = bd.Session()
                trial.turns = copy.deepcopy(SESSION.turns)
                trial._next = SESSION._next
                trial.replay(CATALOG["cat"], _make_proposals)
                t = trial.add({"kind": "direct", "text": msg, "ops": ops}, CATALOG["cat"], _make_proposals)
                preview = {"lines": [l["text"] for l in t.lines], "skipped": t.skipped}
            except Exception as e:  # noqa: BLE001 -- a proposal that can't apply is shown as such
                preview = {"lines": [], "skipped": [str(e)]}
        return {"reply": out.get("question") or out.get("reply") or "", "choices": out.get("choices", []),
                "ops": ops, "preview": preview, "header": moment.header(m), "cost": cost, "spent": _ai_spent()}


SUGGESTED: dict = {}     # clip ids -> suggestions, so a revisit doesn't ask again


def _portrait_share() -> float:
    """How much of the usable footage was filmed upright, by seconds."""
    up = total = 0.0
    for sh in _pool():
        c = CLIPS.get(sh.clip_id) or {}
        d = sh.end - sh.start
        total += d
        if c.get("height", 0) > c.get("width", 0):
            up += d
    return up / total if total else 0.0


def _want() -> str | None:
    """The frame the creator picked up front (brief.FORMATS), if any."""
    pr = PROJECT["p"]
    return ((pr.brief or {}).get("style") or {}).get("format") if pr else None


def _direction_words(about: str, remembered: dict) -> dict:
    """What the story proposal says about the video's title, sound and
    captions before it is made: each read from the footage or from what the
    creator picked before, in the words Make will act on. Nothing invented."""
    feel = tempo.read(list(CLIPS.values()), cut.for_story(PLAN["plan"]))
    mine = defaults.get() if defaults.asked() == "made" else {}
    pace = mine.get("pace") if mine.get("pace") in tempo.NAMES else feel["pace"]
    lo, hi = bed.PACE_BPM.get(pace, bed.PACE_BPM["balanced"])
    tpl = remembered.get("caption_template")
    return {"title": (about or "").split(",")[0].strip()[:40] or "My video",
            "pace": tempo.NAMES.get(pace, "Steady cuts"), "pace_why": feel.get("why") if pace == feel["pace"] else "As in your profile.",
            "music": f"around {lo:.0f}–{hi:.0f} beats a minute", "moods": list(bed.MOODS.get(pace, bed.MOODS["balanced"])[:3]),
            "captions": (f"{overlays.TEMPLATES[tpl]} captions, as last time" if tpl in overlays.TEMPLATES
                         else "No captions, as in your profile" if remembered.get("captions") == "off"
                         else "Soft captions: small, lowercase, low on the left"),
            "lines": "A line per part of the day, from what you said or where you were. No model writes them."}


@app.get("/api/brief/setup")
def api_brief_setup() -> dict:
    """What the up-front popup shows: the frame the footage suggests, the
    looks, and the lengths the slider knows -- defaults only, nothing chosen."""
    with LOCK:
        if not CLIPS:
            raise HTTPException(409, "Add clips first.")
        about = pitch.guess(list(CLIPS.values())) or "My video"
        marks = brief.length_marks(_footage_s(), about)
        share = _portrait_share()
        remembered = dna.allowed(defaults.get())      # a pick refused on Your style isn't offered again
        vs = vibes.choices()          # a remembered pick that's gone (a deleted recipe) isn't shown as picked
        mine = dna.choices(getattr(PROJECT["p"], "id", None), PREFS)
        # where they post sets the frame (brief.frame_for); asked once, then a pick in the setup wins
        posted = brief.frame_for(remembered.get("post_to"), share, marks["max"])
        return {"format": remembered.get("format") or (posted[0] if posted else None) or brief.suggest_format(share, marks["max"]),
                "post_to": remembered.get("post_to"), "ask_post": not remembered.get("post_to"),
                "post_why": posted[1] if posted and not remembered.get("format") else None,
                "suggested": brief.suggest_format(share, marks["max"]), "remembered": remembered,
                "music": remembered.get("music", "on") != "off", "portrait_share": round(share, 2),
                "formats": [{"key": k, "label": v, "seconds": round(brief.length_for(k, marks, _vlog_reach()))} for k, v in brief.FORMATS.items()],
                "look": (_direction() or {}).get("style", {}).get("look") or remembered.get("look") or "cozy",
                "vibes": vs, "vibe": remembered.get("vibe") if any(v["id"] == remembered.get("vibe") for v in vs) else None,
                # "In your style" (dna.py): a named style, or everything said yes to so far
                "styles": mine, "style": remembered.get("dna") if any(s["id"] == remembered.get("dna") for s in mine) else None,
                "looks": looks.public(), "about": about, "direction": _direction_words(about, remembered),
                # the creative directions (direct.py) sit in the same list as the trendy vibes: one pick, "How should it be cut?"
                "trends": direct.names() + trendy.names(),
                "trend": remembered.get("trend") if (remembered.get("trend") in trendy.VIBES or direct.style_of(remembered.get("trend"))) else "classic"}


class PostToReq(BaseModel):
    platforms: list[str]


@app.post("/api/post-to")
def api_post_to(req: PostToReq) -> dict:
    """Where the creator posts (the profile's "Where you share"), asked once
    in the setup or tapped on the profile page. It becomes the default frame:
    the remembered frame is set to what it asks for when the footage is open
    (the setup), else cleared so the next setup works it out."""
    got = [p for p in brief.PLATFORMS if p in req.platforms]
    if [p for p in req.platforms if p not in brief.PLATFORMS]:
        raise HTTPException(422, f"platforms are {', '.join(brief.PLATFORMS)}")
    with LOCK:
        frame = None
        if got and CLIPS:
            marks = brief.length_marks(_footage_s(), pitch.guess(list(CLIPS.values())) or "")
            frame = brief.frame_for(got, _portrait_share(), marks["max"])
        defaults.note(post_to=got or None, format=frame[0] if frame else None)
    return {"post_to": got, "format": frame[0] if frame else None, "why": frame[1] if frame else None}


class BriefAutoReq(BaseModel):
    format: str | None = None
    look: str | None = None
    music: bool | None = None       # None = as last time (defaults.py), else this time's switch
    vibe: str | None = None         # "Cut it like": a library vibe id or ref:<rid> (vibes.py); None = the frame's prior
    trend: str | None = None        # "Vibe" (trendy.py): montage / digicam / cinematic / photodump; "classic" = the vlog
    dna: str | None = None          # "In your style": a named style (style:<id>) or "current" (dna.py)
    ai_ok: float | None = None      # Make only: the AI estimate the creator saw and went ahead with
    cut: dict | None = None         # Make only: a cut plan written for this footage (cutplan.py), carried out as written
    making: str | None = None       # "What are we making?" (brief.MAKING): picks for what wasn't chosen by hand; None = not asked


def _trend_of(v):
    """The picked way to cut it: a trendy vibe's id, a creative direction (`dir:…`), else None (the classic vlog)."""
    return v if (v in trendy.VIBES or direct.style_of(v)) else None


@app.post("/api/brief/auto")
def api_brief_auto(req: BriefAutoReq | None = None) -> dict:
    """Two picks and no more (the format and the look, plan step 2; the rest
    was dropped by sarah on 2026-10-07): what the video is comes from the
    clips, its length from the format, captions on, the pace read from the
    footage. All changeable in Frames. No model."""
    pr = PROJECT["p"]
    if pr is None:
        raise HTTPException(409, "Open a project first.")
    req = req or BriefAutoReq()
    if req.format is not None and req.format not in brief.FORMATS:
        raise HTTPException(422, "format is short, tall or wide")
    if req.look is not None and req.look not in brief.LOOK_IDS:
        raise HTTPException(422, "no such look")
    if req.making is not None and req.making not in brief.MAKING and req.making != "skipped":
        raise HTTPException(422, "making is one of " + ", ".join(brief.MAKING))
    with LOCK:
        about = pitch.guess(list(CLIPS.values())) or "My video"
        # the one question (brief.MAKING): its picks fill in what wasn't chosen by hand
        kind = brief.making_picks(req.making, brief.suggest_format(_portrait_share(), brief.length_marks(_footage_s(), about)["max"]),
                                  can_hear=_capabilities()["speech"])
        marks = brief.length_marks(_footage_s(), kind.get("hint") or about)
        # the tempo the footage asks for (sarah, 2026-10-07), not a question
        feel = tempo.read(list(CLIPS.values()), cut.for_story(PLAN["plan"]))
        # ... unless the creator's profile says how they like it (asked after an export)
        mine = defaults.get() if defaults.asked() == "made" else {}
        if mine.get("pace") in tempo.NAMES:
            feel = {**feel, "pace": mine["pace"], "why": f"{tempo.NAMES[mine['pace']]}, as in your profile."}
        if kind.get("pace") in tempo.NAMES:
            feel = {**feel, "pace": kind["pace"], "why": f"{tempo.NAMES[kind['pace']]}, for {brief.MAKING[req.making]['label'].lower()}."}
        said_words = ("none" if mine.get("captions") == "off" else "transcribe" if mine.get("makes") == "lesson"
                      else kind.get("captions") or "describe")
        if said_words == "transcribe":
            subtitles.prefetch(list(CLIPS.values()), about)
        fmt = req.format or kind.get("format") or brief.suggest_format(_portrait_share(), marks["max"])
        trend_ = req.trend if req.trend is not None else kind.get("trend") or defaults.get().get("trend")
        style = {"seconds": brief.length_for(fmt, marks, _vlog_reach()), "captions": said_words, "pace": feel["pace"],
                 "format": fmt, "look": req.look or kind.get("look") or "cozy", "vibe": req.vibe or None, "dna": req.dna or None,
                 # the Vibe: this time's pick, else the answer's, else last time's ("classic" = the vlog);
                 # a trendy vibe or a creative direction (`dir:…`)
                 "trend": _trend_of(trend_)}
        pr.brief = {"message": about, "style": brief.clean_style(style) or {}, "tempo": feel["why"],
                    **({"making": req.making} if req.making else {}),
                    "said": f"{brief.FORMATS[fmt].split(' ·')[0]} · about {brief.say_length(style['seconds'])} · "
                            f"{tempo.NAMES[feel['pace']].lower()} · {looks.get(style['look'])['name']} · "
                            f"{dict(none='no captions', transcribe='subtitles').get(said_words, 'captions')}",
                    "at": time.time()}
        # the pace is known now: start fetching the free tracks for it, so the
        # bed under the story lands in seconds rather than minutes (bed.py)
        if musiclib.STATE["status"] != "ready" and os.environ.get("VIBECUT_BED", "1") != "0":
            bed.prefetch(feel["pace"])
        return _session()


# --------------------------------------------------------------------------
# the Director: a talk about the footage before it is cut (director.py)
# --------------------------------------------------------------------------

def _version() -> dict:
    """Which state of the project this is: the turn log is the versioned
    state (the board is only ever its replay), so its ids and which are
    undone name a version exactly. Anything that reasons about "the edit as
    it is" (a chat answer, a check, a talk) can carry this and tell when the
    edit has moved on under it."""
    key = "|".join(f"{t.id}{'u' if t.undone else ''}" for t in SESSION.turns)
    live = [t.id for t in SESSION.turns if not t.undone]
    return {"turn": live[-1] if live else 0, "turns": len(SESSION.turns),
            "rev": hashlib.sha1(key.encode()).hexdigest()[:10]}


DAY: dict = {"key": None, "scenes": []}


def _storyboard() -> dict | None:
    """The board as scenes a person would name (scenes.py): one card per
    part, read from the board on every request, so the Scenes view and the
    timeline can't disagree. The Director's scenes of the day are worked out
    once per set of clips and rough cut; place names only from the cache
    (a session request never waits on the geocoder)."""
    b, pr = SESSION.board, PROJECT["p"]
    if not b or pr is None:
        return None
    key = (id(CATALOG["cat"]), id(PLAN["plan"]), len(CLIPS))
    if DAY["key"] != key:
        cut_now = cut.for_story(PLAN["plan"])
        DAY["scenes"] = director.scenes(CLIPS, cut_now, places.cached([c.get("gps") for c in CLIPS.values()]))
        DAY["key"] = key
    st = director.state_of(pr)
    renamed = {o.get("beat") for t in SESSION.turns if not t.undone for o in t.ops if o.get("op") == "retitle_beat"}
    told = st.get("story") or {}
    return {"cards": scenes.cards(b, CATALOG["cat"], DAY["scenes"], st["facts"], renamed),
            "story": (told.get("text") or "") or None, "talked": bool(st["facts"] or told)}


def _director_brief() -> dict | None:
    pr = PROJECT["p"]
    if pr is None:
        return None
    st = director.state_of(pr)
    return {"mode": st["mode"], "done": st["done"], "facts": len(st["facts"]), "story": bool(st["story"]),
            "voices": sum(1 for f in st["facts"] if (f.get("audio") or {}).get("use"))}


def _director_now() -> tuple[dict, list, list]:
    """(state, scenes, shots) for the open project, under LOCK."""
    pr = PROJECT["p"]
    if pr is None:
        raise HTTPException(409, "Open a project first.")
    cut_now = cut.for_story(PLAN["plan"])
    shots = director.shots_of(CLIPS, cut_now)
    found = places.lookup([c.get("gps") for c in CLIPS.values()])
    return director.state_of(pr), director.scenes(CLIPS, cut_now, found, shots), shots


def _director_public(st: dict) -> dict:
    pr = PROJECT["p"]
    pr.director = st
    found = places.lookup([c.get("gps") for c in CLIPS.values()])
    out = director.public(st, CLIPS, cut.for_story(PLAN["plan"]), found, ai=oai.enabled())
    return {**out, "can_hear": _capabilities().get("speech", False), "ai": oai.enabled(), "made": bool(SESSION.board)}


def _director_ask(scs: list, ask_id: str) -> dict:
    q = director.ask_by_id(scs, ask_id)     # one of the talk's own questions, or any scene she picked herself
    if q is None:
        raise HTTPException(404, "That question isn't about this footage any more.")
    return q


class DirectorSceneReq(BaseModel):
    emphasis: str | None = None   # "highlight" | "leave_out" | "quiet" | "say" | "usual": what the scene is for
    line: str | None = None       # the line that goes on screen there, as typed


@app.post("/api/director/scenes/{sid}")
def api_director_scene(sid: str, req: DirectorSceneReq) -> dict:
    """Her own hand on one scene of the story proposal: what it is for, and
    the line on screen there. No question is answered and no model reads
    it; it is kept as hers and Make follows it like anything she said."""
    means = None
    if req.emphasis is not None:
        table = {"highlight": {"highlight": True}, "leave_out": {"leave_out": True}, "quiet": {"ending": "quiet"},
                 "say": {"ending": "say"}, "usual": {}}
        if req.emphasis not in table:
            raise HTTPException(422, "a scene is the highlight, left out, a quiet ending, or just part of the day")
        means = table[req.emphasis]
    with LOCK:
        st, scs, _shots = _director_now()
        q = director.ask_for(scs, sid)
        if q is None:
            raise HTTPException(404, "That scene isn't in this footage any more.")
        if means and means.get("ending") and sid != scs[-1]["id"]:
            raise HTTPException(422, "Only the last scene can be the ending.")
        director.mark(st, q, means, req.line)
        return _director_public(st)


@app.get("/api/director")
def api_director() -> dict:
    """The talk as it stands: what the footage looks like, the few
    questions worth asking with the seconds each is about, what she has
    said, and what Make will do with it. Free; no model."""
    with LOCK:
        if not CLIPS:
            raise HTTPException(409, "Add clips first.")
        st, _scs, _shots = _director_now()
        return _director_public(st)


class DirectorModeReq(BaseModel):
    mode: str | None = None       # tell | talk | surprise
    done: bool | None = None
    ai_ok: float | None = None    # with a mode: the most this talk may cost, as the price she saw; None = read by the rules, free


@app.post("/api/director/mode")
def api_director_mode(req: DirectorModeReq) -> dict:
    """How she wants to go on. Choosing to talk or tell with `ai_ok` is her
    yes to at most that much for AI to read this talk; without it (or with
    the AI switch off) the rules read it, free."""
    with LOCK:
        st, _scs, _shots = _director_now()
        if req.mode is not None:
            if req.mode not in director.MODES:
                raise HTTPException(422, "tell, talk or surprise")
            st["mode"] = req.mode
            if req.mode != "surprise":
                director.agree(st, req.ai_ok if (req.ai_ok is not None and oai.enabled()) else None)
        if req.done is not None:
            st["done"] = bool(req.done)
        return _director_public(st)


def _director_event(pr, what: str, usage: dict | None, error: str | None = None) -> None:
    """One reading by the model, kept with the video: what it cost, even when it failed."""
    pr.events.append({"kind": "director", "at": time.time(), "what": what, "cost": float((usage or {}).get("cost") or 0.0),
                      "model": (usage or {}).get("model"), **({"error": error[:160]} if error else {})})


def _director_read(pr, fid: str, ask_id: str) -> str | None:
    """Have the model read one answer, outside LOCK (it can take seconds),
    and put its checked reading on that answer if it is still the answer.
    -> a line for her when the model couldn't be used, else None."""
    with LOCK:
        if PROJECT["p"] is not pr:
            return None
        st, scs, _shots = _director_now()
        f = next((x for x in st["facts"] if x["id"] == fid), None)
        q = director.ask_by_id(scs, ask_id)
        if f is None or q is None or not director.said_of(f) or st.get("ai") is None:
            return None
        if not director.can_spend(st, len(director.asks(scs))):
            return ("AI is switched off now, so I read that by the usual rules." if not oai.enabled()
                    else "The amount you agreed for AI in this talk is used up, so I read that by the usual rules.")
        may_follow = len(f.get("more") or []) < director.FOLLOW_MAX and not f.get("follow")
        snap, words = copy.deepcopy(st), director.said_of(f)
    try:
        reading, usage = director.read_answer(scs, q, copy.deepcopy(f), snap, may_follow)
        err = None
    except oai.OAIError as e:
        reading, usage, err = None, getattr(e, "usage", None), str(e)
    with LOCK:
        if PROJECT["p"] is not pr:
            return None
        st = director.state_of(pr)
        director.spent(st, usage)
        _director_event(pr, "answer", usage, err)
        f = next((x for x in st["facts"] if x["id"] == fid), None)
        if reading and f is not None and director.said_of(f) == words:     # still what she said
            director.apply_reading(f, reading)
        pr.director = st
        return f"AI couldn't read that ({err}), so I read it by the usual rules." if err else None


class DirectorSayReq(BaseModel):
    ask: str | None = None        # the question answered; None = the story of the whole video
    text: str = ""
    chip: str | None = None
    audio: str | None = None      # a recording just heard (/api/director/voice), now confirmed as this answer


@app.post("/api/director/answer")
def api_director_answer(req: DirectorSayReq) -> dict:
    """Her answer, as given: typed words, a tapped suggestion, or a
    recording she has just read back and confirmed. The rules read it at
    once; when she agreed a price for AI in this talk and said something in
    words, the model reads it too (its reading replaces the rules', never
    her tap) and may ask one more thing. A tap alone is never sent."""
    note = None
    with LOCK:
        st, scs, _shots = _director_now()
        pr = PROJECT["p"]
        if req.audio and req.audio not in st["audio"]:
            raise HTTPException(404, "That recording is gone. Say it again.")
        fid = None
        # words about the whole video ("keep it in the order I filmed it"), wherever she says them: heard
        # and said back at once, and acted on now when there is a cut (sarah, 2026-12-06)
        wants = director.read_wants(req.text) if (req.text or "").strip() else {}
        only = False
        if req.ask is None:
            director.tell(st, req.text, req.audio)
            if not st["story"]:
                director.drop(st, [f["id"] for f in st["facts"] if f.get("kind") == "story"])
            only = bool(wants) and len((req.text or "").split()) <= WANT_ONLY_WORDS
        else:
            try:
                fact = director.answer(st, _director_ask(scs, req.ask), req.text, req.chip, req.audio)
            except ValueError as e:
                raise HTTPException(422, str(e)) from e
            fid = fact["id"]
            if wants and not fact["means"]:
                fact["want"] = next(iter(wants))     # only that: not read again as about its scene
                only = True
        if wants:
            director.want(st, wants, req.text, fid or "story")
            if director.order_of(st) == "time" and SESSION.board:
                st["wants"]["order"]["cut"] = _in_filmed_order()
        pr.director = st
        if only:
            fid = None                     # an instruction, heard by the rules: nothing for AI to read, nothing spent
        told = (st.get("story") or {}).get("text") if req.ask is None and not only else None
        story_ai = bool(told) and st.get("ai") is not None and director.can_spend(st, len(director.asks(scs)))
        if told and st.get("ai") is not None and not story_ai:
            note = "The amount you agreed for AI in this talk is used up, so your story is kept as you told it."
    if fid:
        note = _director_read(pr, fid, req.ask)
    elif story_ai:
        try:
            rows, usage, err = *director.read_story(scs, told), None
        except oai.OAIError as e:
            rows, usage, err = [], getattr(e, "usage", None), str(e)
        with LOCK:
            if PROJECT["p"] is pr:
                st = director.state_of(pr)
                director.spent(st, usage)
                _director_event(pr, "story", usage, err)
                if not err and (st.get("story") or {}).get("text") == told:
                    director.story_facts(st, rows)
                pr.director = st
        note = f"AI couldn't read your story ({err}); it is kept as you told it." if err else None
    with LOCK:
        if PROJECT["p"] is not pr:
            raise HTTPException(409, "Another video is open now.")
        return {**_director_public(director.state_of(pr)), "note": note}


WANT_ONLY_WORDS = 15     # a whole-video word in a story this short is all the story says: AI isn't asked to read it


def _in_filmed_order() -> str:
    """The cut there is, put in the order it was filmed, as one turn she
    can undo (chrono.ops). -> what happened, in a sentence."""
    ops_, said = chrono.ops(SESSION.board, CATALOG["cat"])
    if not ops_:
        return said
    try:
        SESSION.add({"kind": "direct", "text": ORDER_TEXT, "ops": ops_, "reply": said + " Undo puts it back."},
                    CATALOG["cat"], _make_proposals)
    except Exception as e:  # noqa: BLE001 -- the next Make still follows it; said, not hidden
        return f"I couldn't reorder the cut you have ({str(e)[:120]}); the next Make will follow it."
    return said + " Undo puts it back."


ORDER_TEXT = "In the order you filmed it"


class DirectorWantReq(BaseModel):
    what: str = "order"


@app.post("/api/director/unwant")
def api_director_unwant(req: DirectorWantReq) -> dict:
    """'Not what I meant' on something read as about the whole video: it
    goes, and the answer it came in is an ordinary answer again. A cut
    already reordered stays as it is (Undo takes that back)."""
    with LOCK:
        st, _scs, _shots = _director_now()
        if not director.unwant(st, req.what):
            raise HTTPException(404, "That's already gone.")
        return _director_public(st)


class DirectorFollowReq(BaseModel):
    ask: str
    text: str = ""       # empty: she passed on the follow-up


@app.post("/api/director/follow")
def api_director_follow(req: DirectorFollowReq) -> dict:
    """What she said to the one more thing the model asked (or that she
    passed on it). Her words join her answer; the model reads the whole of
    it once more, and asks nothing further."""
    with LOCK:
        st, scs, _shots = _director_now()
        pr = PROJECT["p"]
        q = _director_ask(scs, req.ask)
        f = next((x for x in st["facts"] if x.get("ask") == q["id"]), None)
        if f is None:
            raise HTTPException(404, "That answer is gone.")
        try:
            said = director.follow_up(f, req.text)
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
        pr.director = st
        fid = f["id"]
    note = _director_read(pr, fid, req.ask) if said else None
    with LOCK:
        if PROJECT["p"] is not pr:
            raise HTTPException(409, "Another video is open now.")
        return {**_director_public(director.state_of(pr)), "note": note}


class DirectorSkipReq(BaseModel):
    ask: str


@app.post("/api/director/skip")
def api_director_skip(req: DirectorSkipReq) -> dict:
    with LOCK:
        st, scs, _shots = _director_now()
        q = _director_ask(scs, req.ask)
        director.drop(st, [f["id"] for f in st["facts"] if f.get("ask") == q["id"]])
        if q["id"] not in st["skipped"]:
            st["skipped"].append(q["id"])
        return _director_public(st)


class DirectorFactReq(BaseModel):
    text: str | None = None
    means: dict | None = None     # {} clears what the rules read into her words
    line: str | None = None       # "" = don't put the words AI picked on screen
    use_voice: bool | None = None  # her own recording in the finished video: only ever set by her


@app.post("/api/director/facts/{fid}")
def api_director_fact(fid: str, req: DirectorFactReq) -> dict:
    with LOCK:
        st, _scs, _shots = _director_now()
        f = next((x for x in st["facts"] if x["id"] == fid), None)
        if f is None:
            raise HTTPException(404, "no such answer")
        if req.text is not None:
            f["text"] = " ".join(req.text.split())[:600]
        if req.means is not None:
            f["means"] = {k: v for k, v in req.means.items() if k in ("highlight", "leave_out", "ending") and v}
            f["read"] = "you"      # her own word on it: a later reading (rules or AI) leaves it be
        if req.line is not None:
            f["line"] = director._within(req.line, director.said_of(f))     # only ever words of hers
        if req.use_voice is not None:
            if not f.get("audio"):
                raise HTTPException(409, "That answer was typed, so there's no recording to use.")
            f["audio"]["use"] = bool(req.use_voice)
            f["audio"]["approved_at"] = time.time() if req.use_voice else None
        return _director_public(st)


@app.delete("/api/director/facts/{fid}")
def api_director_fact_drop(fid: str) -> dict:
    with LOCK:
        st, _scs, _shots = _director_now()
        director.drop(st, [fid])
        out = _director_public(st)
        # its approved copy goes with it, unless the video is still playing it: then it is said
        still = narration.sweep(pj.folder(PROJECT["p"].id), st["facts"], SESSION.board) if PROJECT["p"] is not None else []
        if still:
            out["note"] = ("That answer is forgotten. Your voice from it is still on the video: delete its strip on the "
                           "timeline (or undo “" + VOICES_TEXT + "”) to take it out.")
        return out


@app.delete("/api/director")
def api_director_forget() -> dict:
    """Everything she said about this video, gone, recordings included."""
    with LOCK:
        st, _scs, _shots = _director_now()
        out = _director_public(director.forget(st))
        still = narration.sweep(pj.folder(PROJECT["p"].id), [], SESSION.board) if PROJECT["p"] is not None else []
        if still:
            out["note"] = ("Everything you said is forgotten. Your voice is still on the video where you approved it: "
                           "delete its strip on the timeline (or undo “" + VOICES_TEXT + "”) to take it out.")
        return out


@app.post("/api/director/voice")
async def api_director_voice(request: Request) -> dict:
    """A spoken answer (hold to talk): kept in the project's own folder,
    heard on this Mac, and handed back as words for her to read and
    confirm. It is not an answer yet, and it is never part of the video
    unless she later says so for that answer. Where there's no recogniser
    the reply says so and she types instead; the recording isn't kept."""
    pr = PROJECT["p"]
    if pr is None:
        raise HTTPException(409, "Open a project first.")
    mime = (request.headers.get("x-type") or request.headers.get("content-type") or "").split(";")[0].strip().lower()
    ext = TAKE_EXT.get(mime) or (Path(unquote(request.headers.get("x-relpath", ""))).suffix.lower() or ".webm")
    loc = request.headers.get("x-locale") or "en-US"
    if loc not in speech.LOCALES:
        raise HTTPException(422, "the language is en-US or zh-CN")
    folder = pj.folder(pr.id) / "director"
    folder.mkdir(parents=True, exist_ok=True)
    aid = uuid.uuid4().hex[:8]
    raw = folder / f"said-{aid}{ext}"
    with open(raw, "wb") as fh:
        async for chunk in request.stream():
            fh.write(chunk)
    wav = raw.with_suffix(".wav")
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-vn", "-ac", "1", "-ar", str(speech.SR),
                        "-c:a", "pcm_s16le", str(wav)], capture_output=True, text=True)
    dur = voiceover.duration_of(str(wav)) if p.returncode == 0 else 0.0

    def gone() -> None:
        raw.unlink(missing_ok=True)
        wav.unlink(missing_ok=True)
    if dur < MIN_TAKE_S:
        gone()
        raise HTTPException(400, "That was too short to hear — hold the button while you talk.")
    rec = {"id": "dr" + hashlib.sha1(str(wav).encode()).hexdigest()[:10], "name": raw.name, "path": str(wav), "duration": dur}
    try:
        rows = await asyncio.get_running_loop().run_in_executor(None, speech.transcribe, rec, loc)
    except speech.SpeechError as e:
        gone()
        raise HTTPException(409, f"{e} Type your answer instead.") from e
    text = " ".join(r.get("text", "").strip() for r in rows).strip()
    if not text:
        gone()
        raise HTTPException(409, "Nothing was heard in that. Say it again, or type it.")
    with LOCK:
        if PROJECT["p"] is not pr:
            gone()
            raise HTTPException(409, "Another video is open now.")
        st = director.state_of(pr)
        # one unconfirmed recording at a time: an earlier one she didn't keep goes
        for old in st["audio"].values():
            director._unlink(old.get("path"), old.get("raw"))
        st["audio"] = {aid: {"id": aid, "path": str(wav), "raw": str(raw), "seconds": round(dur, 2), "text": text,
                             "rows": rows, "locale": loc}}
        pr.director = st
        return {"audio": aid, "text": text, "seconds": round(dur, 2)}


VOICES_TEXT = "Your voice, from our talk"


def _director_voices(st: dict, scs: list) -> tuple[list[dict], list[str], list[str]]:
    """The spoken answers she approved, as ops on the board as it is: each
    recording on its own strip where its scene starts in the edit, with what
    she said as subtitles. -> (ops, placed fact ids, what couldn't be placed)."""
    tl = timeline.build(SESSION.board, CLIPS, None)
    ops_: list[dict] = []
    placed: list[str] = []
    missed: list[str] = []
    takes = []
    for f in st["facts"]:
        a = f.get("audio") or {}
        if not a.get("use"):
            continue
        cs = set(director.clips_of(f, scs))
        it = next((x for x in tl["items"] if x["kind"] == "shot" and x.get("clip_id") in cs), None)
        if it is None or not os.path.isfile(a.get("path", "")):
            missed.append(f["id"])
            continue
        # the video plays an approved copy, never the private recording itself (narration.py)
        mine = narration.keep(pj.folder(PROJECT["p"].id), a["path"], f["id"])
        takes.append(voiceover.take(len(takes) + 1, a.get("rows") or [], float(it["seq_start"]), float(a["seconds"]),
                                    mine, None))
        placed.append(f["id"])
    if takes:
        script = voiceover.script_of_takes(takes)
        caps, _doubted = voiceover.caption_ops(script)
        ops_ = voiceover.strip_ops(script, source="talk") + caps
    return ops_, placed, missed


# --------------------------------------------------------------------------
# match my clips: each shot toward the rest of its own scene, on her yes (match.py)
# --------------------------------------------------------------------------

MATCH_TEXT = "Matched your clips"


class MatchReq(BaseModel):
    strength: float = 1.0       # the tab's slider: 0 = leave them, 1 = as far as it goes


def _match_proposal(strength: float) -> tuple[dict, list[dict]]:
    if not SESSION.board:
        raise HTTPException(409, "There's no video to match yet.")
    items = timeline.layout(SESSION.board)
    prop = match.propose(items, CLIPS, strength)
    cat = CATALOG["cat"]
    for r in prop["shots"]:
        sh = cat.shots.get(r["shot_id"] or "")
        r["thumb"] = sh.thumb if sh else ""
    return prop, items


@app.post("/api/match/preview")
def api_match_preview(req: MatchReq | None = None) -> dict:
    """What matching would change, shot by shot, with the readings behind
    each. Changes nothing; free; no model."""
    with LOCK:
        prop, items = _match_proposal((req or MatchReq()).strength)
        return {**prop, "matched": sum(1 for it in items if it.get("tone")), "would": match.say(prop)}


@app.post("/api/match")
def api_match(req: MatchReq | None = None) -> dict:
    """Her yes: the proposal lands as one undoable turn. A shot matched
    before and now inside the tolerance goes back to as filmed."""
    with LOCK:
        prop, items = _match_proposal((req or MatchReq()).strength)
        want = {r["key"] for r in prop["shots"]}
        ops_ = match.ops(prop) + [{"op": "set_shot", "shot": it["key"], "tone": None}
                                  for it in items if it.get("tone") and it["key"] not in want]
        if not ops_:
            raise HTTPException(409, match.say(prop))
        SESSION.add({"kind": "direct", "text": MATCH_TEXT, "ops": ops_, "reply": match.say(prop)}, CATALOG["cat"], _make_proposals)
        if PROJECT["p"] is not None:
            # the record the limits will be set from: what was proposed, with its readings
            PROJECT["p"].events.append({"kind": "match", "at": time.time(), "strength": prop["strength"], "shots": len(prop["shots"]),
                                        "same": prop["same"], "unread": prop["unread"], "alone": prop["alone"], "scenes": prop["scenes"],
                                        "rows": [{"key": r["key"], "tone": r["tone"], "before": r["before"], "target": r["target"]}
                                                 for r in prop["shots"]]})
        return _session()


@app.post("/api/match/clear")
def api_match_clear() -> dict:
    """Every shot back to as filmed, as one turn."""
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "There's no video yet.")
        toned = [it["key"] for it in timeline.layout(SESSION.board) if it.get("tone")]
        if not toned:
            raise HTTPException(409, "No shot is matched.")
        SESSION.add({"kind": "direct", "text": "Took the match off", "ops": [{"op": "set_shot", "shot": k, "tone": None} for k in toned],
                     "reply": f"{len(toned)} shot{'s' * (len(toned) != 1)} back to how {'it was' if len(toned) == 1 else 'they were'} filmed."},
                    CATALOG["cat"], _make_proposals)
        return _session()


# --------------------------------------------------------------------------
# the review pass: watch it once and say what should change (review.py)
# --------------------------------------------------------------------------

REVIEW_TEXT = "Review note: "


def _review_brief() -> dict | None:
    pr = PROJECT["p"]
    if pr is None:
        return None
    cur = review.state_of(pr).get("pass")
    return {"open": cur is not None, "queued": sum(1 for n in (cur or {}).get("notes", []) if n["state"] == "queued")}


def _review_now() -> tuple[dict, list[dict]]:
    pr = PROJECT["p"]
    if pr is None:
        raise HTTPException(409, "Open a project first.")
    if not SESSION.board:
        raise HTTPException(409, "There's no video to watch yet.")
    return review.state_of(pr), timeline.layout(SESSION.board)


def _review_price(st: dict, items: list[dict]) -> dict:
    """What applying the queue would cost, before anything is sent: the
    notes a rule can do are free; each of the others is one chat message
    about its moment. Never calls a model."""
    cur = st.get("pass") or {"notes": []}
    live = [n for n in cur["notes"] if n["state"] == "queued" and review.locate(n["target"], items) is not None]
    n_ai = sum(1 for n in live if review.needs(n) == "ai")
    who = llm.chat_provider()
    if not who or not n_ai:
        return {"provider": who, "ai": n_ai, "free": len(live) - n_ai, "usd": [0.0, 0.0], "per": [0.0, 0.0]}
    est = llm.estimate(_prompt_chars() + 900, True)
    lo, hi = est["usd"]
    return {"provider": who, "model": est["model"], "ai": n_ai, "free": len(live) - n_ai,
            "usd": [round(lo * n_ai, 4), round(hi * n_ai, 4)], "per": [lo, hi]}


def _review_public(st: dict, items: list[dict] | None = None) -> dict:
    pr = PROJECT["p"]
    pr.review = st
    items = timeline.layout(SESSION.board) if items is None else items
    return {"review": review.public(st, items), "price": _review_price(st, items),
            "can_hear": _capabilities().get("speech", False), "version": _version()}


@app.get("/api/review")
def api_review() -> dict:
    with LOCK:
        st, items = _review_now()
        return _review_public(st, items)


@app.post("/api/review/start")
def api_review_start() -> dict:
    """Begin watching: notes are taken against this version of the edit.
    A pass with notes still waiting is picked up again, not thrown away."""
    with LOCK:
        st, items = _review_now()
        review.start(st, _version()["rev"])
        return _review_public(st, items)


class ReviewNoteReq(BaseModel):
    text: str
    t0: float                 # the edit second she began to type (or speak)
    t1: float | None = None


@app.post("/api/review/note")
def api_review_note(req: ReviewNoteReq) -> dict:
    """A typed note, about what was on screen when she started typing."""
    with LOCK:
        st, items = _review_now()
        try:
            review.add(st, req.text, req.t0, req.t1, items)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        return _review_public(st, items)


@app.post("/api/review/voice")
async def api_review_voice(request: Request) -> dict:
    """A spoken note (hold to talk while the video plays): heard on this
    Mac and written down as a note about the second she began to speak
    (`x-t0`). The recording is deleted as soon as it is heard, whatever
    happens: what is said while reviewing is never narration and never in
    the video. No recogniser here: said so, and she types instead."""
    pr = PROJECT["p"]
    if pr is None:
        raise HTTPException(409, "Open a project first.")
    try:
        t0 = max(0.0, float(request.headers.get("x-t0") or 0.0))
        t1 = float(request.headers.get("x-t1") or t0)
    except ValueError as e:
        raise HTTPException(400, "x-t0 is the second you began to speak") from e
    mime = (request.headers.get("x-type") or request.headers.get("content-type") or "").split(";")[0].strip().lower()
    ext = TAKE_EXT.get(mime) or ".webm"
    loc = request.headers.get("x-locale") or "en-US"
    if loc not in speech.LOCALES:
        raise HTTPException(422, "the language is en-US or zh-CN")
    tmp = Path(tempfile.mkdtemp(prefix="vibecut-review-"))
    raw, wav = tmp / f"note{ext}", tmp / "note.wav"
    rid = "rv" + uuid.uuid4().hex[:10]
    try:
        with open(raw, "wb") as fh:
            async for chunk in request.stream():
                fh.write(chunk)
        p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-vn", "-ac", "1", "-ar", str(speech.SR),
                            "-c:a", "pcm_s16le", str(wav)], capture_output=True, text=True)
        dur = voiceover.duration_of(str(wav)) if p.returncode == 0 else 0.0
        if dur < MIN_TAKE_S:
            raise HTTPException(400, "That was too short to hear — hold the button while you talk.")
        rec = {"id": rid, "name": raw.name, "path": str(wav), "duration": dur}
        try:
            rows = await asyncio.get_running_loop().run_in_executor(None, speech.transcribe, rec, loc)
        except speech.SpeechError as e:
            raise HTTPException(409, f"{e} Type your note instead.") from e
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(indexer.clip_dir(rid), ignore_errors=True)    # the recogniser's own copy of this take goes too
    text = " ".join(r.get("text", "").strip() for r in rows).strip()
    if not text:
        raise HTTPException(409, "Nothing was heard in that. Say it again, or type it.")
    with LOCK:
        if PROJECT["p"] is not pr:
            raise HTTPException(409, "Another video is open now.")
        st, items = _review_now()
        if st.get("pass") is None:
            review.start(st, _version()["rev"])
        review.add(st, text, t0, t1, items, said="spoken")
        return {**_review_public(st, items), "heard": text}


class ReviewEditReq(BaseModel):
    text: str | None = None
    scope: str | None = None      # shot | previous | next | scene | video: what it is about, as she corrects it


def _review_note(st: dict, nid: str) -> dict:
    n = next((x for x in (st.get("pass") or {}).get("notes", []) if x["id"] == nid), None)
    if n is None:
        raise HTTPException(404, "That note is gone.")
    return n


@app.post("/api/review/notes/{nid}")
def api_review_edit(nid: str, req: ReviewEditReq) -> dict:
    with LOCK:
        st, items = _review_now()
        n = _review_note(st, nid)
        if n["state"] != "queued":
            raise HTTPException(409, "That note was already dealt with.")
        if req.text is not None:
            text = " ".join(req.text.split())[:review.NOTE_CHARS]
            if not text:
                raise HTTPException(422, "A note needs words. Remove it instead.")
            n["text"] = text
        if req.scope is not None:
            try:
                review.retarget(n, req.scope, items)
            except ValueError as e:
                raise HTTPException(422, str(e)) from e
        return _review_public(st, items)


@app.delete("/api/review/notes/{nid}")
def api_review_drop(nid: str) -> dict:
    with LOCK:
        st, items = _review_now()
        _review_note(st, nid)
        st["pass"]["notes"] = [x for x in st["pass"]["notes"] if x["id"] != nid]
        return _review_public(st, items)


class ReviewApplyReq(BaseModel):
    ai_ok: float | None = None    # the most the queue's AI notes may cost, as the button showed; None = only what's free


@app.post("/api/review/apply")
def api_review_apply(req: ReviewApplyReq | None = None) -> dict:
    """Apply the queue, in the video's order, each note as its own
    undoable turn. A note finds its shot again by what it is (review.locate)
    however the edit has moved under it; one whose shot is gone is skipped
    and says so. Runs as a job: GET /api/review shows where it is."""
    ai_ok = req.ai_ok if req else None
    with LOCK:
        st, items = _review_now()
        cur = st.get("pass")
        if cur is None or not any(n["state"] == "queued" for n in cur["notes"]):
            raise HTTPException(409, "There are no notes waiting.")
        if (cur.get("job") or {}).get("state") == "running":
            return _review_public(st, items)
        order = [n["id"] for n in sorted(cur["notes"], key=lambda n: n["t0"]) if n["state"] == "queued"]
        cur["job"] = {"state": "running", "done": 0, "total": len(order), "spent": 0.0}
        pr, sess = PROJECT["p"], SESSION
        pr.review = st
        out = _review_public(st, items)

    def one(nid: str) -> None:
        with LOCK:
            if PROJECT["p"] is not pr or SESSION is not sess:
                raise RuntimeError("another video was opened")
            st = review.state_of(pr)
            job = st["pass"]["job"]
            n = next((x for x in st["pass"]["notes"] if x["id"] == nid), None)
            if n is None or n["state"] != "queued":
                return
            items = timeline.layout(SESSION.board)
            where = review.locate(n["target"], items)
            if where is None:
                n["state"], n["reason"] = "skipped", "Its shot isn't in the video any more."
                return
            got = review.plain(n, where, overlays.resolve(SESSION.board), SESSION.board)
            if got is not None:
                ops, said = got
                if ops:
                    t = SESSION.add({"kind": "direct", "text": REVIEW_TEXT + n["text"][:80], "ops": ops, "reply": said},
                                    CATALOG["cat"], _make_proposals)
                    if t.skipped and len(t.skipped) >= len(ops):
                        # the board refused it (a scene she locked stays as she left it): said, not claimed
                        n["state"], n["turn"] = "skipped", t.id
                        n["reason"] = t.skipped[0][:1].upper() + t.skipped[0][1:] + "."
                    else:
                        n["state"], n["turn"], n["reply"] = "applied", t.id, said
                else:
                    n["state"], n["reason"] = "skipped", said
                return
            who = llm.chat_provider()
            if not who or ai_ok is None:
                n["state"] = "kept"
                n["reason"] = ("It needs AI to read it. It stays here as a note: click it to go to that moment."
                               if not who else "Kept as a note: AI wasn't asked for this pass.")
                return
            per_hi = llm.estimate(_prompt_chars() + 900, True)["usd"][1]
            if job["spent"] + per_hi > ai_ok + 1e-9:
                n["state"], n["reason"] = "kept", "Kept as a note: the amount you agreed for this pass is used up."
                return
            mid = None if n["target"]["kind"] == "video" else (where["a"] + min(0.5, (where["b"] - where["a"]) / 2))
            context, image = _target(mid)
            asked = llm.prepare(review.message(n, where), CATALOG["cat"], SESSION, PREFS.for_model(), moment=context)
        try:
            ans = llm.ask(asked, image, who)
        except llm.LLMError as e:
            with LOCK:
                paid = _chat_spent({"usage": e.usage or {}}, "review") or 0.0
                job["spent"] = round(job["spent"] + paid, 4)
                n["state"], n["reason"] = "failed", f"AI couldn't answer ({e}). It stays here as a note."
            return
        with LOCK:
            cost = _chat_spent(ans, "review") or 0.0
            job["spent"] = round(job["spent"] + cost, 4)
            if PROJECT["p"] is not pr or SESSION is not sess:
                raise RuntimeError("another video was opened")
            if ans.get("error"):
                n["state"], n["reason"] = "failed", str(ans["error"])
                return
            ops = [o for o in ans.get("ops", []) if o.get("op") != "choose_option"]     # a note about this edit never starts a new one
            ops = llm.expand(ops, SESSION.board, CATALOG["cat"], SESSION.proposals)
            if not ops:
                n["state"] = "kept"
                n["reply"] = ans.get("question") or ans.get("reply") or ""
                n["reason"] = "AI changed nothing for this one. It stays here as a note."
                return
            t = SESSION.add({"kind": "chat", "text": REVIEW_TEXT + n["text"], "ops": ops, "reply": ans.get("reply", ""),
                             "cost": cost}, CATALOG["cat"], _make_proposals)
            if t.skipped and len(t.skipped) >= len(ops):
                n["state"], n["turn"] = "skipped", t.id
                n["reason"] = t.skipped[0][:1].upper() + t.skipped[0][1:] + "."
            else:
                n["state"], n["turn"], n["reply"] = "applied", t.id, ans.get("reply", "")

    def run() -> None:
        try:
            for nid in order:
                one(nid)
                with LOCK:
                    if PROJECT["p"] is pr:
                        review.state_of(pr)["pass"]["job"]["done"] += 1
                _save()
        except RuntimeError:
            pass
        finally:
            with LOCK:
                if PROJECT["p"] is pr and (review.state_of(pr).get("pass") or {}).get("job"):
                    review.state_of(pr)["pass"]["job"]["state"] = "done"
            _save()

    threading.Thread(target=run, daemon=True, name="review-apply").start()
    return out


@app.post("/api/review/done")
def api_review_done() -> dict:
    """Stop reviewing. What became of the notes is kept as counts with the
    video (how many, applied, kept, how many she had to point elsewhere)."""
    with LOCK:
        st, items = _review_now()
        row = review.finish(st)
        pr = PROJECT["p"]
        pr.review = st
        if row and row["notes"]:
            pr.events.append({"kind": "review", "at": time.time(), **{k: v for k, v in row.items() if k not in ("id", "at")}})
        return _review_public(st, items)


# --------------------------------------------------------------------------
# make: the two picks -> a finished video on the board (make.py)
# --------------------------------------------------------------------------

MAKE: dict = {"job": None}
MAKE_TEXT = "Made your video"


@app.post("/api/make")
def api_make(req: BriefAutoReq | None = None) -> dict:
    """The main path since 2026-10-17: the brief from the two picks, the gate
    passed in the creator's name (pressing Make *is* the decision), then the
    one pipeline runs as a job and lands as one undoable turn. Returns the
    job; poll /api/make/{id}; the session has the video when it's done."""
    api_brief_auto(req)
    if hosted.on() and req and req.ai_ok is not None and not oai.enabled():
        # asked for with its price shown, but AI can't answer (switched off, or the allowance is
        # used up): said now, so the person chooses "without AI" rather than getting it unasked
        raise HTTPException(409, "AI can't plan this edit right now: "
                                 + ("it is switched off for the beta." if not oai.has_key() else "the AI switch is off.")
                                 + " Make it without AI, or turn AI on and try again.")
    with LOCK:
        if not CLIPS:
            raise HTTPException(409, "Add clips first.")
        # a Make still running is handed back only to the film it was started for (beta QA,
        # 2026-12-14: started on one film, it landed on whichever film was open when it finished)
        if MAKE["job"] and MAKE["job"].stage not in ("done", "error") and MAKE.get("pid") == getattr(PROJECT["p"], "id", None):
            return MAKE["job"].public()
        if WORKFLOW.state == GATE:
            WORKFLOW.approve("user", "made from the two picks")
        pr = PROJECT["p"]
        made_for = getattr(pr, "id", None)
        style = (pr.brief or {}).get("style") or {}
        about = (pr.brief or {}).get("message") or "My video"
        # the direction turn: the other stories (Other stories…) are built from it
        if not any(t.direction for t in SESSION.turns if not t.undone):
            SESSION.add({"kind": "chat", "text": about, "ops": [],
                         "direction": {"text": about, "style": style, "themes": [], "labels": []}},
                        CATALOG["cat"], _make_proposals)
        own = musiclib.STATE["tracks"] if musiclib.STATE["status"] == "ready" else None
        clips = dict(CLIPS)
        cut_now = cut.for_story(PLAN["plan"])
        # scenes she locked stay as they are: the new cut is made from the rest of
        # the footage and is shorter by what they already hold (scenes.carry puts them back)
        held = scenes.kept(SESSION.board)
        if held["ids"]:
            if not (set(clips) - set(cut_now[0]) - held["clips"]):
                raise HTTPException(409, "Every clip is in a scene you locked, so there is nothing to make again. "
                                         "Unlock a scene first (Scenes, above the timeline).")
            cut_now = (set(cut_now[0]) | held["clips"], cut_now[1])
        remembered = dna.allowed(defaults.get())
        # the creator's habits, from every video so far (habits.py): a nudge
        # on the picks, the music switch's default, their own phrasing
        hab = habits.derive(pj.list_all())
        h_music = habits.music_default(hab)
        want_music = (req.music if (req and req.music is not None)
                      else (h_music if h_music is not None else remembered.get("music", "on") != "off"))
        h_bias = habits.bias(hab)
        h_used = [h for h in habits.active(hab) if (h.get("label") and h["label"] in h_bias) or (h["id"] == "music_off" and not want_music)]
        found = places.lookup([c.get("gps") for c in CLIPS.values()])
        # ...and the venues around the shots whose picture vouches for one
        # (places.with_venues): a restaurant's name goes on without typing
        found = places.with_venues(found, CATALOG["cat"].shots.values())
        # the creator's own picks follow them to the next video (defaults.py, layer 1)
        vibe_id = style.get("trend") if style.get("trend") in trendy.VIBES else None
        direction = direct.style_of(style.get("trend"))       # a creative direction (direct.py), not a trendy vibe
        defaults.note(format=style.get("format"), look=style.get("look"), music="on" if want_music else "off",
                      vibe=style.get("vibe") or None, dna=style.get("dna") or None,
                      trend=vibe_id or (direct.PREFIX + direction if direction else "classic"))
        # a trendy vibe (trendy.py) sets the cut itself, over "Cut it like"
        vibe_fp = (trendy.fingerprint(vibe_id, style.get("format", "tall"), float(style.get("seconds") or 60.0))
                   if vibe_id else vibes.fingerprint_for(style.get("vibe")))
        # the creator's own style (dna.py): each group from the source they chose for it, laid over the
        # fingerprint; its dress rides on the Make turn below, as a recipe's does
        mine = dna.style_of(style.get("dna"), getattr(pr, "id", None), PREFS)
        # a saved recipe (recipes.py) also brings its dress and the creator's lines
        recipe = recipes.get(style.get("vibe")) if str(style.get("vibe") or "").startswith(recipes.PREFIX) else None
        phrasing = list(dict.fromkeys(recipes.phrasing(recipe) + (mine["phrasing"] if mine else []) + habits.phrases()))
        try:
            prof = (json.loads(defaults.SETTINGS.read_text()).get("profile") or {}).get("value")
        except (OSError, ValueError):
            prof = None
        taste = make.taste_text(prof, PREFS.for_model())
        caption_style = {k: remembered[f"caption_{k}"] for k in ("template", "enter") if remembered.get(f"caption_{k}")}
        # what she said about this footage (director.py): it outranks the measurements
        d_state = director.state_of(pr)
        d_shots = director.shots_of(clips, cut_now)
        d_scenes = director.scenes(clips, cut_now, found, d_shots)
        told = director.effects(d_state, d_scenes, d_shots, ai=bool(req and req.ai_ok is not None and oai.enabled()))
        told["lift"] = director.HIGHLIGHT_LIFT
        making_ = (pr.brief or {}).get("making")
        if making_:
            _said("question_answered", choice=making_)
        _said("make_started", format=style.get("format", "tall"), trend=vibe_id or "classic", look=style.get("look"),
              music=bool(want_music), making=making_, again=SESSION.board is not None,
              ai=bool(req and req.ai_ok is not None and oai.enabled()))

    def on_done(job: make.Job) -> None:
        with LOCK:
            if job.ai_failed and PROJECT["p"] is not None:
                # the AI was asked and failed: nothing lands, and what the try cost stays on the record
                PROJECT["p"].events.append({"kind": "make", "at": time.time(), "failed": True, "ai": job.ai_failed,
                                            "elapsed": round(time.time() - job.started, 1)})
                _save()
            if MAKE["job"] is job and job.stage == "error":
                # the footage and the edit as it was are untouched; the record says where it stopped
                if PROJECT["p"] is not None:
                    PROJECT["p"].events.append({"kind": "make_failed", "at": time.time(), "stage": job.failed_at,
                                                "error": job.error, "elapsed": round(time.time() - job.started, 1)})
                _said("make_failed", stage=job.failed_at or "start", elapsed=time.time() - job.started)
            if MAKE["job"] is not job or job.stage != "done" or not job.result:
                return
            if getattr(PROJECT["p"], "id", None) != made_for:
                return      # the creator left for another film: this cut is not that film's
            mx = job.result["music"]
            if mx:
                t = mx["track"]
                if not any(x.id == t.id for x in musiclib.STATE["tracks"]):
                    musiclib.STATE["tracks"].append(t)
                musiclib.use(t.id)
            ops_ = list(job.result["ops"])
            directed_ = bool(job.result.get("directed"))     # a cut plan names its own scenes and is not re-cut below
            if not directed_ and not (job.result.get("ai") or {}).get("chapters") and ops_ and isinstance(ops_[0].get("snapshot"), dict):
                # parts go by the names the Director gave their scenes (AI chapters name their own)
                ops_[0] = {**ops_[0], "snapshot": copy.deepcopy(ops_[0]["snapshot"])}
                scenes.name_parts(ops_[0]["snapshot"], d_scenes)
            worn: list[dict] = []
            if mine:
                # their style, on the board those ops make: what it asks not to have added taken out, then its
                # captions, transitions, effect and borrowed grade put on; same turn, same Undo
                own_, worn, why_not = dna.dress(mine, ops_, lambda o: bd.applied(SESSION.board, o, CATALOG["cat"], SESSION.proposals),
                                                CATALOG["cat"], style.get("format") == "wide")
                job.result["ops"], ops_ = own_, list(own_)
                job.result["reply"] += (" In your style." if mine["id"] == dna.CURRENT else f" In your style ({mine['name']}).") \
                    + "".join(" " + w for w in why_not)
            kept_names: list[str] = []
            if bd.locked(SESSION.board):
                try:
                    ops_, kept_names = scenes.carry(SESSION.board, ops_, CATALOG["cat"])
                except scenes.CantKeep as e:
                    # said plainly, and nothing changes: no turn is added
                    job.stage, job.error = "error", f"Couldn't make it again: {e}. Nothing was changed."
                    return
            made_n = len(ops_)
            if mine:
                # the style goes on after the locked scenes are back in: a shot a locked scene already
                # shows was taken out of the new cut, so nothing of the style is put on it
                there = {bd.key(e) for bt in (bd.applied(SESSION.board, ops_, CATALOG["cat"], SESSION.proposals) or {}).get("beats", [])
                         for e in bt["shots"]} if kept_names else None
                ops_ += [o for o in worn if there is None or o.get("op") != "set_shot" or o.get("shot") in there]
            elif caption_style:
                ops_.append({"op": "overlay_style", **caption_style, "source": "defaults"})   # as last time
            if recipe:
                # its caption style, its transition and its effect, on the board those ops make; same turn, same Undo
                ops_ += recipes.dress_ops(recipe, bd.applied(SESSION.board, ops_, CATALOG["cat"], SESSION.proposals))
            acted = [h for h in h_used if (h.get("label") and any(h["label"] in (CATALOG["cat"].shots[e["id"]].labels if e["id"] in CATALOG["cat"].shots else {})
                                                                       for bt in job.result["ops"][0]["snapshot"]["beats"] for e in bt["shots"]))
                     or h["id"] == "music_off"]
            said = habits.describe(acted)
            job.result["habits"] = [{"id": h["id"], "text": h["text"]} for h in acted]
            MAKE["last_habits"] = job.result["habits"]
            if acted:
                due = habits.used([h["id"] for h in acted])
                for h in due:
                    habits.mark_offered(h["id"])
            # what the talk changed, said plainly; a line of hers the cut has no room for isn't claimed
            on_board = {e["id"].split(":")[0] for bt in job.result["ops"][0]["snapshot"]["beats"] for e in bt["shots"] if e.get("id")}
            heard = [x for x in told["said"] if not x.startswith("“")] + [
                f"“{line}” is on screen." for line in dict.fromkeys(told["lines"].values())
                if any(c in on_board for c, l in told["lines"].items() if l == line)]
            kept_said = ""
            if kept_names:
                kept_said = (" Kept " + overlays.what_list([f"“{n_}”" for n_ in kept_names]) + " as you locked "
                             + ("it" if len(kept_names) == 1 else "them") + " and cut the rest around "
                             + ("it." if len(kept_names) == 1 else "them."))
            made_turn = SESSION.add({"kind": "direct", "text": MAKE_TEXT, "ops": ops_,
                                     "reply": job.result["reply"] + kept_said + (" " + said if said else "")
                                              + (" From what you told me: " + " ".join(heard) if heard else "")},
                                    CATALOG["cat"], _make_proposals)
            # the editor pass (agent.py): its kept moves as a turn of their own, so one Undo takes them back
            MAKE["agent"] = None
            ed_ = job.result.get("agent")
            if ed_ is not None and not kept_names:
                a_turn = None
                if ed_["ops"]:
                    a_turn = SESSION.add({"kind": "direct", "text": agent.TEXT, "ops": copy.deepcopy(ed_["ops"]),
                                          "reply": agent.reply(ed_)}, CATALOG["cat"], _make_proposals)
                MAKE["agent"] = {**ed_, "turn": a_turn.id if a_turn else None, "make_turn": made_turn.id}
            # Watch it edit (show.py): each shot's window as picked, before the music moved it onto the beat
            raw_ = (job.result.get("remake") or {}).get("raw")
            MAKE["show"] = {"turn": made_turn.id, "raw": {p.shot.id: (p.start, p.end) for p in raw_.hook + [q for s_ in raw_.sessions for q in s_]}
                            if raw_ is not None else None}
            # the songs to swap between (songs.py), and what a remake on another one needs
            _songs_set(mx, job.result.get("remake"), made_turn.id, style.get("look"), style.get("format", "tall"),
                       extra=ops_[made_n:])
            # "which do you like better?" (prefer.py): the versions the taste model weighed
            pick_ = job.result.get("taste_pick") or {}
            PREFER["deck"] = (prefer.Deck(job.result["deck"], pick_, made_turn.id, getattr(PROJECT["p"], "id", None),
                                          extra=ops_[made_n:])
                              # a version one change apart is a whole new cut: not offered around a locked scene
                              if job.result.get("deck") and len(pick_.get("specs") or []) > 1 and not kept_names else None)
            if job.result.get("check"):
                _check_landed(job.result["check"], PROJECT["p"], "make")     # its fixes undo on their own
            after_ = len(SESSION.turns)
            if (style.get("format", "tall") != "short" and not job.result["fp"].get("refs_used") and SESSION.board
                    # not after the AI editor's cut (editorial.py) or a cut plan (cutplan.py): the nudge moves
                    # a window up to 2 s onto movement, and there the seconds are the decision
                    and not (job.result.get("ai") or {}).get("editor") and not directed_):
                # a vlog's cuts sit on movement (vlog.py step 5): the smoother's nudge, as its
                # own turn so one undo takes it back and an undo is heard (preferences.py)
                try:
                    n_ops, n_said = smooth.propose(SESSION.board, clips, CATALOG["cat"], order=False, nudge=True)
                    if n_ops:
                        SESSION.add({"kind": "direct", "text": "Smoother cuts", "ops": n_ops, "reply": n_said},
                                    CATALOG["cat"], _make_proposals)
                except Exception as e:  # noqa: BLE001 -- a nudge that fails leaves the cut as made
                    job.result.setdefault("notes", []).append(f"no nudge: {e}")
            if not mine and not directed_:  # a chosen style already says how the video starts; so does a cut plan
                _from_profile(True, about)      # its own Undo, like the check
            if vibe_id:
                TREND["period"] = (mx or {}).get("period") if isinstance(mx, dict) else None
                try:
                    _trend_turn(vibe_id)         # the vibe's dress, its own Undo
                except Exception as e:  # noqa: BLE001 -- the cut stands without its dress
                    job.result.setdefault("notes", []).append(f"no vibe: {e}")
            if told["voices"] and SESSION.board:
                # her own recordings, only the ones she approved, as a turn she can undo on its own
                v_ops, placed, missed = _director_voices(d_state, d_scenes)
                if v_ops:
                    SESSION.add({"kind": "direct", "text": VOICES_TEXT, "ops": v_ops,
                                 "reply": (f"{len(placed)} of your answers play in your own voice, each where its scene starts, "
                                           "with the music lowered under it. You approved each one; Undo takes them out."
                                           + (f" {len(missed)} couldn't be placed: that scene isn't in this cut." if missed else ""))},
                                CATALOG["cat"], _make_proposals)
            pr_ = PROJECT["p"]
            if pr_ is not None and pr_.brief:
                # the chips read the brief: after Make it must describe the cut, not the guess
                fp_ = job.result["fp"]
                pace_ = make.pace_of(fp_)
                pr_.brief = {**pr_.brief,
                             "style": {**(pr_.brief.get("style") or {}), "pace": pace_,
                                       # as it landed: the editor pass may have made it a little longer or shorter
                                       "seconds": round(bd._total(SESSION.board) if SESSION.board else job.result["plan"].duration, 1)},
                             "tempo": f"{tempo.NAMES[pace_]}: about {fp_['median_s']:.1f} s a shot, "
                                      + ("from your reels." if fp_.get("refs_used") else "the way a short is cut." if fp_["median_s"] < 1.3 else "the way a vlog breathes.")}
            if PROJECT["p"] is not None:
                b_ = SESSION.board or {}
                _said("make_finished", format=style.get("format", "tall"), seconds=job.result["plan"].duration,
                      elapsed=time.time() - job.started, shots=sum(len(bt["shots"]) for bt in b_.get("beats", [])),
                      scenes=len(b_.get("beats", [])), music=bool(mx), captions=len(b_.get("overlays") or []),
                      making=making_, ai=bool((job.result.get("ai") or {}).get("chapters")))
                PROJECT["p"].events.append({"kind": "make", "at": time.time(), "music": bool(mx), "making": making_,
                                            "seconds": round(job.result["plan"].duration, 1),
                                            "ai": job.result.get("ai"),
                                            # the talk behind this cut, to compare guided against unguided (the brief, 19)
                                            "director": {"mode": d_state["mode"], "facts": len(d_state["facts"]),
                                                         "skipped": len(d_state["skipped"]), "story": bool(d_state["story"]),
                                                         "highlight": bool(told["boost"]), "left_out": len(told["skip"]),
                                                         "lines": len(set(told["lines"].values())), "voices": len(told["voices"]),
                                                         "order": told.get("order")},
                                            "elapsed": round(time.time() - job.started, 1)})
                try:
                    # what actually ran, beside the project (GET /api/make/trace): the job's own steps, then
                    # what the app put on top once it landed and the timeline as it now stands
                    tl_ = [it for it in timeline.layout(SESSION.board) if it.get("kind") == "shot"] if SESSION.board else []
                    job.note("after landing", turns_added=[t.text for t in SESSION.turns[after_:]],
                             skipped=(["Smoother cuts (it moves windows up to 2 s)", "From your profile (it restyles every cut)"]
                                      if directed_ else []),
                             shots=len(tl_), seconds=round(tl_[-1]["seq_end"], 2) if tl_ else 0.0,
                             timeline=[{"at": round(it["seq_start"], 2), "clip": (clips.get(it["clip_id"]) or {}).get("name"),
                                        "in": round(it["src_start"], 2), "out": round(it["src_end"], 2)} for it in tl_])
                    tf = pj.folder(PROJECT["p"].id) / "make-trace.json"
                    tf.parent.mkdir(parents=True, exist_ok=True)
                    tf.write_text(json.dumps({"at": time.time(), "job": job.id, "trace": job.trace,
                                              "explain": job.result.get("explain"), "cut": job.result.get("directed")},
                                             default=str, indent=1))
                except OSError:
                    pass
        _save()

    def register(job: make.Job) -> None:
        MAKE["job"] = job     # before the thread runs: a fast job must not land as "not mine"
        MAKE["pid"] = made_for

    # the AI plans this edit only when it is switched on and the creator went
    # ahead having seen what it would cost (/api/make/estimate); a chosen vibe
    # sets the cut itself, so it never spends then
    use_ai = bool(req and req.ai_ok is not None and oai.enabled() and not vibe_fp
                  and not (mine and mine["shape"].get("refs_used")))

    def check_made(ops_: list[dict], period: float | None, after: list[dict] | None = None) -> dict:
        # the finished cut as it will land, worked out on a copy of the log (the price shown covered this look)
        with LOCK:
            trial = bd.Session()
            trial.turns = copy.deepcopy(SESSION.turns)
            trial._next = SESSION._next
            ops_c = copy.deepcopy(ops_)
            try:
                ops_c, _kept = scenes.carry(SESSION.board, ops_c, CATALOG["cat"])    # as it will land, locked scenes in
            except scenes.CantKeep:
                pass
            trial.add({"kind": "direct", "text": MAKE_TEXT, "ops": ops_c}, CATALOG["cat"], _make_proposals)
            if after:       # the editor pass lands before the check, so the check looks at the cut after it
                trial.add({"kind": "direct", "text": agent.TEXT, "ops": copy.deepcopy(after)}, CATALOG["cat"], _make_proposals)
            board_, cat_, clips_ = trial.board, CATALOG["cat"], dict(CLIPS)
        return _check(board_, cat_, clips_, style.get("format", "tall"), float(style.get("seconds") or 60.0), period)

    job = make.start(clips, cut_now, style.get("format", "tall"), style.get("pace", "balanced"),
                     trendy.look_for(vibe_id, style.get("look")), about,
                     max(scenes.MIN_REMAKE_S, float(style.get("seconds") or 60.0) - held["seconds"]), own, None, None, on_done,
                     want_music=want_music, register=register, vibe=vibe_fp, taste=taste,
                     bias=h_bias, found=found, phrasing=phrasing, told=told,
                     use_ai=use_ai, check=check_made if use_ai else None,
                     # hosted: an AI plan that fails is a failed Make with a retry, never the rules' cut unasked
                     strict_ai=hosted.on(),
                     # transition sounds only when she turned them on (2026-12-11: whooshes are
                     # a reel's, no pro vlog in taste/ has them; the Music panel's switch adds them)
                     want_sfx=remembered.get("sfx") == "on" and not (mine and mine["sfx"] is False),
                     shape=dna.shape_for(mine), directed=(req.cut if req else None), direction=direction,
                     director_ok=(req.ai_ok if use_ai else None))
    return job.public()


@app.get("/api/habits")
def api_habits() -> dict:
    """What the app has learned about the creator, each with its evidence and its switch."""
    return {"habits": habits.load(), "phrases": habits.phrases(), "last": MAKE.get("last_habits") or []}


class HabitReq(BaseModel):
    off: bool
    remake: bool = False


@app.post("/api/habits/{hid}")
def api_habit_switch(hid: str, req: HabitReq) -> dict:
    """The one tap: a habit off (or on), recorded; `remake` makes the video again without it."""
    h = habits.switch(hid, req.off)
    if h is None:
        raise HTTPException(404, "no such habit")
    if req.remake and SESSION.board is not None:
        pr = PROJECT["p"]
        style = ((pr.brief or {}).get("style") or {}) if pr else {}
        last = next((t for t in reversed(SESSION.turns) if t.text == MAKE_TEXT and not t.undone), None)
        with LOCK:
            if last:
                SESSION.toggle(last.id, CATALOG["cat"], _make_proposals)
        return api_make(BriefAutoReq(format=style.get("format"), look=style.get("look"),
                                     music=None, vibe=style.get("vibe")))
    return {"habit": h}


@app.get("/api/captions/voice")
def api_caption_voice() -> dict:
    """Her caption voice (captionmem.py): the rules her edits support, in
    plain words with their switches, and her lines. Local; never mirrored."""
    return captionmem.voice()


class CaptionLineReq(BaseModel):
    text: str
    remove: bool = False


@app.post("/api/captions/lines")
def api_caption_line(req: CaptionLineReq) -> dict:
    """Add one of her lines by hand, or take one out of the bank."""
    if not req.text.strip():
        raise HTTPException(422, "a line needs some words")
    (captionmem.remove_line if req.remove else captionmem.add_line)(req.text)
    return captionmem.voice()


class CaptionRuleReq(BaseModel):
    on: bool


@app.post("/api/captions/rules/{rid}")
def api_caption_rule(rid: str, req: CaptionRuleReq) -> dict:
    captionmem.switch(rid, req.on)
    return captionmem.voice()


# --------------------------------------------------------------------------
# recipes: an edit the creator liked, saved to cut the next one the same way
# --------------------------------------------------------------------------

class RecipeReq(BaseModel):
    name: str


def _recipe_measured() -> dict:
    board = SESSION.board
    m = (board or {}).get("music") or {}
    try:
        return recipes.measure(board, musiclib.find(m.get("track")) if m.get("track") else None, _want())
    except recipes.RecipeError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/recipes/draft")
def api_recipe_draft() -> dict:
    """What "Save as my recipe" would keep from this edit, before it's kept."""
    with LOCK:
        measured = _recipe_measured()
        pr = PROJECT["p"]
    return {"name": ((pr.name if pr else "") or "My recipe")[:recipes.NAME_MAX], "words": recipes.words(measured),
            "names": [r["name"] for r in recipes.list_all()]}


@app.get("/api/recipes")
def api_recipes() -> dict:
    return {"recipes": [recipes.public(r) for r in recipes.list_all()]}


@app.post("/api/recipes")
def api_recipe_save(req: RecipeReq) -> dict:
    """Keep this edit as a recipe; the same name again replaces that one."""
    with LOCK:
        measured = _recipe_measured()
        pr = PROJECT["p"]
        src = {"project": pr.id, "name": pr.name} if pr else {}
    try:
        rec, replaced = recipes.save(req.name, measured, src)
    except recipes.RecipeError as e:
        raise HTTPException(422, str(e)) from e
    return {"recipe": recipes.public(rec), "replaced": replaced}


@app.patch("/api/recipes/{rid}")
def api_recipe_rename(rid: str, req: RecipeReq) -> dict:
    try:
        return {"recipe": recipes.public(recipes.rename(rid, req.name))}
    except KeyError as e:
        raise HTTPException(404, "no such recipe") from e
    except recipes.RecipeError as e:
        raise HTTPException(422, str(e)) from e


@app.delete("/api/recipes/{rid}")
def api_recipe_delete(rid: str) -> dict:
    if not recipes.delete(rid):
        raise HTTPException(404, "no such recipe")
    return {"recipes": [recipes.public(r) for r in recipes.list_all()]}


@app.get("/api/vibes")
def api_vibes() -> dict:
    """The library's vibes and the creator's own learnt reels, for "Cut it like"."""
    return {"vibes": vibes.choices()}


class AIReq(BaseModel):
    on: bool


def _ai_public() -> dict:
    out = {"available": oai.has_key(), "on": oai.enabled(), "model": oai.model()}
    if hosted.on():
        # what this person's AI allowance has left (budget.py); the shared total is the owner's to see
        b = budget.state()
        out["budget"] = {"cap": b.get("user_cap"), "spent": b.get("user_spent", 0.0), "left": b.get("user_left", 0.0),
                         "paused": b.get("total_left", 1.0) <= 0.0, "allowed": bool(b.get("allowed"))}
    return out


@app.get("/api/ai")
def api_ai() -> dict:
    """The AI switch (sarah, 2026-10-18): off by default; on means each
    edit shows its cost first. No key in web/.env: it can't be turned on."""
    return _ai_public()


@app.post("/api/ai")
def api_ai_set(req: AIReq) -> dict:
    if req.on and not oai.has_key():
        raise HTTPException(409, "AI isn't switched on for the hosted beta, so it can't be turned on here."
                            if hosted.on() else "There's no AI key in web/.env on this Mac, so AI can't be turned on.")
    oai.switch(req.on)
    return _ai_public()


@app.get("/api/ai/log")
def api_ai_log() -> dict:
    """Every time AI was asked on this video, from the project's own record:
    what for, which model answered, what it cost, whether it failed, and
    whether the answer came from the real model or a stand-in (`live`).
    Nothing here is an estimate: each row is read from a reply's usage."""
    pr = PROJECT["p"]
    rows = []
    for e in (pr.events if pr is not None else []):
        if e.get("kind") not in ("chat", "make", "check", "director"):
            continue
        ai = e.get("ai") if e.get("kind") == "make" else e
        if not ai:
            continue        # a Make the rules cut: no model was asked
        rows.append({"kind": e["kind"], "where": e.get("where"), "at": e.get("at"), "model": ai.get("model"),
                     "cost": float(ai.get("cost") or 0.0), "tokens_in": ai.get("tokens_in"),
                     "tokens_out": ai.get("tokens_out"), "live": ai.get("live"), "endpoint": ai.get("endpoint"),
                     "error": ai.get("error") or None, "failed": bool(e.get("failed") or ai.get("error"))})
    return {"calls": rows, "spent": _ai_spent(), "ai": _ai_public()}


@app.get("/api/make/estimate")
def api_make_estimate() -> dict:
    """What letting the AI plan this edit would cost, before anything is
    sent: how many moments it would see, and dollars at the model's price."""
    with LOCK:
        if not CLIPS:
            raise HTTPException(409, "Add clips first.")
        clips = dict(CLIPS)
        cut_now = cut.for_story(PLAN["plan"]) if PLAN["plan"] else None
    out = _ai_public()
    if not out["on"]:
        return {**out, "moments": 0, "dollars": 0.0}
    from . import cutplan, editorial
    frames = 0
    if editorial.on():
        # the AI editor reads every clip whole (editorial.py): the price is worked out from the sheet
        # it would be sent, and what leaves the computer is said with it
        items, _hidden = editorial.offered(clips, cut_now)
        n, frames = len(items), sum(o.want_frames for o in items)
        plan_usd = editorial.estimate(items)
    else:
        n = len(story.candidates(clips, cut_now))
        plan_usd = story.estimate(n)
    # planning it, then one look at the finished cut (selfcheck.py); the plan
    # keeps at most CHECK_SHOTS of the moments [prior], so this never comes out low
    check_usd = selfcheck.estimate(min(n, CHECK_SHOTS))
    # a creative direction is planned by another call (cutplan.ask: every clip's frames go, and no look
    # at the finished cut follows it), so it has its own price: the popup shows it once a direction is
    # picked, and Make asks that model only for a Make that agreed to it (cutplan.agreed)
    directed = ({"directed": round(cutplan.estimate(clips, cut_now), 3),
                 "directed_frames": sum(cutplan.frames_for(r) for r in cutplan._order(clips, cut_now[0] if cut_now else set()))}
                if cutplan.enabled() else {})
    return {**out, "moments": n, "frames": frames, "reads": "clips" if frames else "moments",
            "dollars": round(plan_usd + check_usd, 3), "plan": round(plan_usd, 3), "check": round(check_usd, 3), **directed}


class VibeReq(BaseModel):
    niche: str
    name: str | None = None
    links: list[str]


@app.post("/api/vibes")
def api_vibe_start(req: VibeReq) -> dict:
    """Learn a vibe from reels (links or files on this Mac), as a job."""
    srcs = [hosted.source(x, "That reel") for x in req.links if x.strip()]
    if len(srcs) < vibes.MIN_REELS:
        raise HTTPException(400, f"A vibe needs at least {vibes.MIN_REELS} reels.")
    if not req.niche.strip():
        raise HTTPException(400, "Say what these reels have in common.")
    return vibes.start(req.niche.strip(), (req.name or "").strip() or None, srcs).public()


@app.get("/api/vibes/jobs/{jid}")
def api_vibe_status(jid: str) -> dict:
    job = vibes.JOBS.get(jid)
    if not job:
        raise HTTPException(404, "no such job")
    return job.public()


@app.get("/api/vibes/{vid}")
def api_vibe_get(vid: str) -> dict:
    """Get a vibe's data including full blueprint and emotional intelligence."""
    rec = vibes.get(vid)
    if not rec:
        raise HTTPException(404, "no such vibe")
    blueprint = rec.get("blueprint", {})
    return {
        "id": rec["id"],
        "name": rec["name"],
        "niche": rec.get("niche"),
        "n": rec.get("n"),
        "recipe": rec.get("recipe"),
        "blueprint": blueprint,  # Full detailed analysis
        "emotional_blueprint": blueprint.get("emotional_blueprint"),  # Emotional intelligence layer
        "summary": rec.get("words", []),
    }


# the turns the app adds by itself right after Make (show.LATER, the AI's check)
SHOW_LATER = ("Smoother cuts", "From your profile", agent.TEXT)


@app.get("/api/make/show")
def api_make_show() -> dict:
    """Watch it edit (show.py): the moves the last Make made, one at a time,
    each as the editor draws it (`views`, shared by steps that show the same
    board). Changes nothing. No steps once the edit has been touched since,
    or when the last Make wasn't one with a board to play back."""
    with LOCK:
        made = next((t for t in reversed(SESSION.turns) if t.text == MAKE_TEXT and not t.undone), None)
        if made is None:
            return {"steps": [], "views": []}
        later = [t for t in SESSION.turns if t.id > made.id and not t.undone]
        if any(t.ops and not (t.kind == "check" or t.text in SHOW_LATER) for t in later):
            return {"steps": [], "views": []}
        m = next((op for op in made.ops if op.get("op") == "set_music"), None)
        t_ = musiclib.find(m["track"]) if m and m.get("track") else None
        look = next((op.get("look") for op in made.ops if op.get("op") == "set_look"), None)
        name = next((x.get("name") for x in looks.public() if x.get("id") == look), None) if look else None
        st = MAKE.get("show") or {}
        raw = st.get("raw") if st.get("turn") == made.id else None
        cat = CATALOG["cat"]
        steps = show.steps(made, later, cat, SESSION.proposals, raw, clips=len(CLIPS),
                           names={"track": t_.title if t_ else None, "look": name}, edit=MAKE.get("agent"))
        if not steps:
            return {"steps": [], "views": []}
        tl_real = timeline.build(SESSION.board, CLIPS, _track())
        frame = export.frame_size(tl_real["items"], CLIPS, _want())
        real_mix = _mix_public(SESSION.board, tl_real)
        last = SESSION.last_active()
        boards = [s.pop("board") for s in steps]     # all held here, so no id is reused while they're told apart
        views: list[dict] = []
        seen: dict[int, int] = {}
        prev = None
        for s, b in zip(steps, boards):
            if id(b) not in seen:
                seen[id(b)] = len(views)
                views.append(_view_of(b, prev, frame, real_mix, last.id if last else None))
                prev = b
            s["view"] = seen[id(b)]
        return {"steps": steps, "views": views}


def _view_of(b: dict, prev: dict | None, frame: dict, real_mix: dict | None, turn: int | None) -> dict:
    """What the editor draws for one step of Watch it edit: the parts of the
    session that come from the board. The picture keeps the edit's frame and
    the sound stays the finished edit's (nothing plays while it's shown)."""
    m = b.get("music") or {}
    t = musiclib.find(m["track"]) if m.get("track") else None
    tl = timeline.build(b, CLIPS, t)
    tl["frame"] = frame
    mix = _mix_public(b, tl, track=t, keep=False)
    if mix is not None and real_mix is not None:
        mix = {**mix, "key": real_mix["key"], "audio": real_mix["audio"]}
    return {
        "board": _board_public(b),
        "timeline": tl,
        "overlays": _overlays_public(b, CATALOG["cat"], tl),
        "graphics": graphics.public(b, CATALOG["cat"], tl.get("grid"), graphics.cached_places()),
        "music": _music_of(b, t),
        "mix": mix if real_mix is not None else None,
        "seams": [],
        "last": {"turn": turn, "diff": bd.diff(prev, b) if prev is not None else None, "ghosts": [], "review": []},
    }


@app.get("/api/make/package")
def api_make_package() -> dict:
    """What a director of this video gets (cutplan.package), written beside the project: every
    clip as timestamped frames and timestamped events, and the instructions and the shape of the
    answer. Whoever reads it (a model, or a person) answers with a cut plan for POST /api/make
    {cut: …}. Free: nothing is sent anywhere; speech is heard on this Mac."""
    from . import cutplan
    with LOCK:
        pr = PROJECT["p"]
        if pr is None or not CLIPS:
            raise HTTPException(409, "Open a video with clips first.")
        clips = dict(CLIPS)
        cut_now = cut.for_story(PLAN["plan"]) if PLAN["plan"] else None
        style = (pr.brief or {}).get("style") or {}
        about = (pr.brief or {}).get("message") or ""
    pkg = cutplan.package(clips, cut_now, style.get("format", "tall"), float(style.get("seconds") or 60.0), about)
    saved = cutplan.save_package(pkg, pj.folder(pr.id) / "cutplan")
    return {**saved, "clips": len(pkg["clips"]), "instructions": cutplan.SYSTEM, "schema": cutplan.SCHEMA,
            "dollars_if_a_model_reads_it": round(cutplan.estimate(clips, cut_now), 3)}


@app.post("/api/screen")
def api_screen() -> dict:
    """Watch this video's newest export as an editor would (screening.py): frames of the file
    itself on timestamped sheets, its sound second by second, held against the timeline. Notes
    only; nothing is changed, nothing leaves the Mac."""
    from . import screening
    with LOCK:
        pr = PROJECT["p"]
        if pr is None or SESSION.board is None:
            raise HTTPException(409, "Open a video that has an edit first.")
        rec = next((e for e in reversed(pr.exports or []) if e.get("path") and os.path.isfile(e["path"])), None)
        if rec is None:
            raise HTTPException(409, "Export the video first: the screening watches the file, not the plan.")
        board_, clips = copy.deepcopy(SESSION.board), dict(CLIPS)
        stale = rec.get("rev") != _version().get("rev")
        folder = pj.folder(pr.id) / "screening"
    rep = screening.screen(rec["path"], board_, clips)
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for i, jpg in enumerate(screening.sheets(rec["path"], marks=rep["cuts"], cols=14)):
        f = folder / f"sheet{i}.jpg"
        f.write_bytes(jpg)
        files.append(str(f))
    (folder / "report.json").write_text(json.dumps(rep, indent=1))
    return {"file": rec["path"], "edit_changed_since_export": stale, "sheets": files,
            **{k: rep[k] for k in ("seconds", "stats", "notes", "not_checked")}}


class ScreenReviseReq(BaseModel):
    again: bool = False      # never set by the app: a second round on the same export is refused


@app.post("/api/screen/revise")
def api_screen_revise(req: ScreenReviseReq | None = None) -> dict:
    """One bounded revision from the screening of the newest export (screening.revise): the notes
    a timeline operation can answer (a repeated picture, a long shot where nothing happens, a
    sentence cut off, an ending that just stops) become one undoable turn, "Screening fixes".
    One round per export (screening.ROUNDS): asked again for the same file it changes nothing and
    says so, so it can never loop. Free; nothing leaves the Mac. The notes it can't answer come
    back for whoever directs the next version."""
    from . import screening
    with LOCK:
        pr = PROJECT["p"]
        if pr is None or SESSION.board is None:
            raise HTTPException(409, "Open a video that has an edit first.")
        rec = next((e for e in reversed(pr.exports or []) if e.get("path") and os.path.isfile(e["path"])), None)
        if rec is None:
            raise HTTPException(409, "Export the video first: the screening watches the file, not the plan.")
        if rec.get("rev") != _version().get("rev"):
            raise HTTPException(409, "The edit has changed since that export. Export it again, then screen it.")
        done = sum(1 for e in pr.events if e.get("kind") == "screen_revise" and e.get("export") == rec["path"])
        if done >= screening.ROUNDS:
            return {"changed": 0, "said": [], "why": "This export was already revised once; export the new cut to screen it again.",
                    **_session()}
        board_, clips = copy.deepcopy(SESSION.board), dict(CLIPS)
    rep = screening.screen(rec["path"], board_, clips)
    ops, said, left = screening.revise(rep, board_, clips)
    with LOCK:
        if PROJECT["p"] is not pr or rec.get("rev") != _version().get("rev"):
            raise HTTPException(409, "The edit changed while it was being screened; nothing was changed.")
        if ops:
            SESSION.add({"kind": "direct", "text": "Screening fixes", "ops": ops, "reply": " ".join(said)},
                        CATALOG["cat"], _make_proposals)
        pr.events.append({"kind": "screen_revise", "at": time.time(), "export": rec["path"], "fixes": len(said),
                          "notes": [{"t": n["t"], "kind": n["kind"], "value": n.get("value")} for n in rep["notes"]],
                          "left": [n["kind"] for n in left]})
        _save()
        return {"changed": len(said), "said": said, "left": left, "not_checked": rep["not_checked"], **_session()}


@app.get("/api/make/trace")
def api_make_trace() -> dict:
    """What the last Make of this video actually ran, step by step (make.Job.trace): which planner
    chose the moments and why another didn't, each window as picked and as the beat left it."""
    pr = PROJECT["p"]
    if pr is None:
        raise HTTPException(409, "Open a video first.")
    tf = pj.folder(pr.id) / "make-trace.json"
    if not tf.exists():
        raise HTTPException(404, "No Make has been traced for this video yet.")
    return json.loads(tf.read_text())


@app.get("/api/make/{jid}")
def api_make_status(jid: str) -> dict:
    job = make.JOBS.get(jid)
    if not job:
        raise HTTPException(404, "no such job")
    return job.public()


@app.post("/api/make/{jid}/skip-music")
def api_make_skip_music(jid: str) -> dict:
    """Make it without music: the song search is taking a while and the
    creator would rather have the video now. Only while the job is finding
    music; the cut it has already chosen is made as it is, with no song
    (Music in the rail can still put one under it afterwards)."""
    job = make.JOBS.get(jid)
    if not job:
        raise HTTPException(404, "no such job")
    if job.stage != "music":
        raise HTTPException(409, "it isn't looking for music right now")
    job.skip_music = True
    return job.public()


# --------------------------------------------------------------------------
# which do you like better? a few cards after Make (prefer.py; sarah, 2026-10-21)
# --------------------------------------------------------------------------

from . import prefer  # noqa: E402

PREFER: dict = {"deck": None}
PREFER_LOCK = threading.Lock()     # builds a card outside LOCK; never taken while holding LOCK
# what the app puts on a made video by itself, from what the creator told it, as a turn of its own
# after Make (a profile's captions or transition at every cut), by that turn's text -> what puts it
# on again. Under such a turn the video is still as made, so a pick may land; the picked version
# then gets it too, inside the pick's own turn, so one Undo brings the other version back whole.
REDRESS: dict[str, Callable[[prefer.Deck], None]] = {}
# the editor pass is the machine's own edit of the same cut: a picked version replaces it whole
REDRESS[agent.TEXT] = lambda d: None
for _k, _v in trendy.VIBES.items():
    REDRESS[trendy.TURN + _v["name"]] = (lambda k: lambda _d: _trend_turn(k))(_k)


def _basis(d: prefer.Deck) -> int | None:
    """Under LOCK: the turn the video's version is read from, the last live
    one, looking past what REDRESS put on by itself since."""
    live = [t for t in SESSION.turns if not t.undone and t.ops]
    while live and live[-1].text in REDRESS and live[-1].id not in d.turns:
        live.pop()
    return live[-1].id if live else None


def _follow(d: prefer.Deck) -> bool:
    """Under LOCK: whether the video is as Make or the last pick left it (Deck.follow)."""
    return d.follow(_basis(d))


def _prefer_deck() -> prefer.Deck | None:
    """The cards for the video on screen: gone when another project is open,
    or the Make they came from was undone or made again. Under LOCK."""
    d, pr = PREFER["deck"], PROJECT["p"]
    if d is None or pr is None or d.project != pr.id:
        return None
    mk = next((t for t in SESSION.turns if t.id == d.make_turn), None)
    if mk is None or mk.undone or any(t.text == MAKE_TEXT and t.id > d.make_turn and not t.undone for t in SESSION.turns):
        return None
    return d


def _prefer_public() -> dict | None:
    d = _prefer_deck()
    # `on`: the turn the video's version is read from; when it moves (an Undo) the card is fetched again
    return None if d is None or d.done() else {"at": min(d.i + 1, len(d.kinds)), "of": len(d.kinds),
                                               "deck": d.make_turn, "on": _basis(d)}


def _card_public(card: dict) -> dict:
    sides = []
    for side, win in zip(card["sides"], card["windows"]):
        m = side.board.get("music") or {}
        t = musiclib.find(m["track"]) if m.get("track") else None
        out = prefer.side_public(side, win)
        sp = _mix_spec(side.board, timeline.layout(side.board), track=t)
        out["audio"] = f"/api/mix/{_keep_mix(sp)}.wav" if sp else None
        # its first shot's still, shown until it plays (as the player holds a frame while loading)
        first = next((CATALOG["cat"].shots.get(it["shot_id"]) for it in out["items"] if it["kind"] == "shot"), None)
        out["poster"] = first.thumb if first else None
        sides.append(out)
    return {"id": card["id"], "ask": card["ask"], "at": card["at"], "of": card["of"], "sides": sides}


@app.get("/api/prefer")
def api_prefer() -> dict:
    """The card on show: two versions of the video that differ in one part,
    each as the shots that play and the sound they play with."""
    with PREFER_LOCK:
        with LOCK:
            d = _prefer_deck()
            if d is not None:
                _follow(d)
            frame = export.frame_size(timeline.layout(SESSION.board), CLIPS, _want()) if d is not None else None
        card = d.next_card() if d is not None else None
        with LOCK:
            return {"card": _card_public(card) if card else None, "frame": frame}


class PreferReq(BaseModel):
    pick: int | None = None      # 0 / 1 = the left / right version; None = can't tell


@app.post("/api/prefer/{cid}")
def api_prefer_pick(cid: int, req: PreferReq) -> dict:
    """Her pick: kept as a pair for her layer of the taste model, and the
    picked version put on the video while it is as Make (or the last pick)
    left it, as one undoable turn."""
    if req.pick not in (None, 0, 1):
        raise HTTPException(400, "pick is 0, 1 or nothing")
    with PREFER_LOCK:
        with LOCK:
            d = _prefer_deck()
            if d is None:
                raise HTTPException(409, "These versions are for a video that has changed since.")
            last = SESSION.last_active()
            as_made = _follow(d)
            redress = list(dict.fromkeys(t.text for t in SESSION.turns
                                         if not t.undone and t.ops and t.id > d.make_turn and t.text in REDRESS))
        try:
            got = d.answer(cid, req.pick)
        except KeyError as e:
            raise HTTPException(409, "That card has gone; here is the next one.") from e
        with LOCK:
            side, words = got["side"], got["words"]
            landed = False
            if side is None:
                said = "Skipped."
            elif not got["change"]:
                said = "Noted. Your video already has that one."
            elif as_made and _prefer_deck() is d and SESSION.last_active() is last:
                t = SESSION.add({"kind": "direct", "text": prefer.TURN_TEXT,
                                 "ops": copy.deepcopy(side.ops) + copy.deepcopy(d.extra),
                                 "reply": f"Your video now has {words}."}, CATALOG["cat"], _make_proposals)
                for text in redress:
                    n = len(SESSION.turns)
                    REDRESS[text](d)
                    for x in SESSION.turns[n:]:        # into the pick's turn: one Undo takes it all back
                        t.ops += x.ops
                    del SESSION.turns[n:]
                if redress:
                    SESSION.replay(CATALOG["cat"], _make_proposals)
                d.landed(t.id, side)
                landed = True
                said = f"Your video now has {words}."
            elif last is not None and last.kind == "check":
                said = "Noted for your next videos. This one keeps the fixes from the check."
            else:
                said = "Noted for your next videos. This one keeps the changes you made."
            if PROJECT["p"] is not None:
                PROJECT["p"].events.append({"kind": "prefer", "at": time.time(), "ask": d.answers[-1]["kind"],
                                            "pick": req.pick, "versions": d.answers[-1]["names"],
                                            "video": d.answers[-1]["video"], "landed": landed})
            out = {**_session(), "prefer_said": said, "prefer_landed": landed}
    _save()
    return out


# --------------------------------------------------------------------------
# the AI checks its own edit (selfcheck.py; sarah, 2026-10-18)
# --------------------------------------------------------------------------

CHECK_TEXT = "Checked its own edit"
CHECK_SHOTS = 48


def _music_period(board: dict | None) -> float | None:
    """The beat of the edit's music, when its tempo is known: shortening keeps it."""
    t = musiclib.find(((board or {}).get("music") or {}).get("track"))
    return 60.0 / t.bpm if t is not None and t.bpm else None


def _check(board: dict | None, cat, clips: dict[str, dict], fmt: str, target: float | None,
           period: float | None) -> dict:
    """One look at the cut, outside the lock. -> selfcheck.review's answer, or
    {error, usage} (a failed answer can still have cost something)."""
    try:
        return selfcheck.review(board, cat, clips, fmt, target, period)
    except Exception as e:  # noqa: BLE001 -- the edit stands as it is, and the turn says so
        return {"error": str(e)[:200], "usage": getattr(e, "usage", None) or {}}


def _check_cost(res: dict, pr, where: str) -> float | None:
    """What a check cost goes with the video it was asked about."""
    u = res.get("usage") or {}
    if "cost" not in u:
        return None
    if pr is not None:
        pr.events.append({"kind": "check", "at": time.time(), "where": where, "model": u.get("model"),
                          "cost": u["cost"], "tokens_in": u.get("prompt_tokens"),
                          "tokens_out": u.get("completion_tokens"), "fixes": len(res.get("ops") or []),
                          "error": res.get("error"), "live": u.get("live"), "endpoint": u.get("endpoint")})
    return u["cost"]


def _check_landed(res: dict, pr, where: str) -> bd.Turn:
    """Under LOCK: the check as one turn (its fixes undo together), with what it cost."""
    cost = _check_cost(res, pr, where)
    if res.get("error"):
        said = f"I couldn't check the finished cut ({res['error']}), so your edit is as it was."
        if cost:
            said += f" That try cost {_cents(cost)}."
        return SESSION.add({"kind": "check", "text": CHECK_TEXT, "ops": [], "reply": said, "cost": cost},
                           CATALOG["cat"], _make_proposals)
    ops = list(res["ops"])
    if ops:
        # the fixes move shots under the chapter titles and captions: keep each where it can be read
        ops += story.fit_captions(bd.applied(SESSION.board, ops, CATALOG["cat"], SESSION.proposals))
    return SESSION.add({"kind": "check", "text": CHECK_TEXT, "ops": ops, "reply": res["reply"],
                        "cost": cost, "sheets": res.get("sheets") or []}, CATALOG["cat"], _make_proposals)


@app.get("/api/check/estimate")
def api_check_estimate() -> dict:
    """What one check of the edit as it stands would cost, before it's sent. Never calls a model."""
    with LOCK:
        n = len(selfcheck.shots_of(SESSION.board))
        spent = _ai_spent()
    on = oai.enabled() and n >= 3
    return {"on": on, "available": oai.has_key(), "model": oai.model(), "shots": n,
            "dollars": round(selfcheck.estimate(n), 3) if on else 0.0, "spent": spent}


class CheckReq(BaseModel):
    ai_ok: float | None = None    # the price the button showed
    rid: str | None = None        # so Stop can find it


@app.post("/api/check")
def api_check(req: CheckReq) -> dict:
    """Check my edit: the AI looks at the cut as it stands (a contact sheet of
    every shot) and fixes what's clearly wrong, as one undoable turn. Only with
    the AI switch on and the price shown on the button. Asked outside the
    lock, like the chat; applied to the edit as it is when it lands."""
    if not oai.enabled():
        raise HTTPException(409, "Checking the edit needs AI: turn AI on in the top bar." if oai.has_key()
                            else "Checking the edit needs AI, and there's no AI key on this Mac.")
    if req.ai_ok is None:
        raise HTTPException(409, "Press Check my edit, which shows what it costs before it goes.")
    with LOCK:
        if len(selfcheck.shots_of(SESSION.board)) < 3:
            raise HTTPException(409, "Make your video first: there's nothing to check yet.")
        board, cat, clips = copy.deepcopy(SESSION.board), CATALOG["cat"], dict(CLIPS)
        pr, asked_on = PROJECT["p"], SESSION
        style = ((pr.brief or {}).get("style") or {}) if pr else {}
        period = _music_period(board)
    res = _check(board, cat, clips, style.get("format") or "tall", style.get("seconds"), period)
    rid = req.rid or ""
    with LOCK:
        if rid in STOPPED or asked_on is not SESSION:
            # Stop was pressed, or another video opened: nothing changes; what it cost is kept
            STOPPED.discard(rid)
            cost = _check_cost(res, pr, "button")
            if asked_on is not SESSION:
                if cost and pr is not None:
                    pj.save(pr)     # an error isn't saved by the middleware; what it cost must be
                raise HTTPException(409, "Another video was opened while the AI looked, so nothing was changed.")
            return {**_session(), "stopped": True, "stop_cost": cost}
        _check_landed(res, pr, "button")
        return _session()


@app.get("/api/check/sheet/{name}")
def api_check_sheet(name: str):
    """A contact sheet the AI looked at, so the creator can see it too."""
    p = selfcheck.sheet_path(name)
    if p is None:
        raise HTTPException(404, "no such sheet")
    return FileResponse(p, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=31536000, immutable"})


class FormatReq(BaseModel):
    format: str


@app.post("/api/format")
def api_format(req: FormatReq) -> dict:
    """The frame, changed in Frames: short / tall (vertical) or wide. Not a
    board op (nothing in the cut moves), so not in the log; the preview's
    stage and the export follow it at once."""
    if req.format not in brief.FORMATS:
        raise HTTPException(422, "format is short, tall or wide")
    pr = PROJECT["p"]
    if pr is None:
        raise HTTPException(409, "Open a project first.")
    with LOCK:
        pr.brief = {**(pr.brief or {"message": "", "said": "", "at": time.time()}),
                    "style": {**((pr.brief or {}).get("style") or {}), "format": req.format}}
        defaults.note(format=req.format)
        return _session()


class PaceReq(BaseModel):
    pace: str


@app.post("/api/pace")
def api_pace(req: PaceReq) -> dict:
    """Quick / steady / calm cuts in Frames, as one undoable turn: every shot
    back to its rough-trim window, at most the pace's longest shot around its
    best frame. Talking keeps its whole window."""
    if req.pace not in brief.PACE_CAP_S:
        raise HTTPException(422, "pace is fast, balanced or calm")
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "Pick a story first.")
        cat = CATALOG["cat"]
        _, windows = cut.for_story(PLAN["plan"])
        talk = tempo.talking(list(CLIPS.values()), _pool())
        pr = PROJECT["p"]
        ops = tempo.pace_ops(SESSION.board, cat, windows, req.pace, talk,
                             ((pr.brief or {}).get("style") if pr is not None else None))
        name = tempo.NAMES[req.pace]
        if ops:
            SESSION.add({"kind": "direct", "text": name, "ops": ops,
                         "reply": f"{name} now. Talking keeps its whole sentence. Undo puts it back."},
                        cat, _make_proposals)
        pr = PROJECT["p"]
        if pr is not None and pr.brief:
            pr.brief = {**pr.brief, "style": {**(pr.brief.get("style") or {}), "pace": req.pace},
                        "tempo": f"{name}, as you chose."}
        if defaults.asked() == "made":
            defaults.note(pace=req.pace)        # the profile keeps up
        return _session()


class CaptionsReq(BaseModel):
    on: bool
    mode: str | None = None     # describe (the time, the place, what's happening) | subtitles (what's said)


# The Captions switch's kinds, as the brief's answers name them.
CAPTION_MODES = {"describe": "describe", "subtitles": "transcribe"}
# What the switch replaces: a line for a moment or a stop (daylog, Make) or a
# subtitle -- never a title or a chapter heading, which aren't about a moment.
STOP_KINDS = ("caption", "part")


def _captions_mode(b: dict | None) -> str:
    """What's on the video now, read from the board (never kept apart from
    it, so Undo moves the switch too): off, describe, or subtitles when the
    captions were heard (`heard`, subtitles.py)."""
    ovs = (b or {}).get("overlays") or []
    if not ovs:
        return "off"
    return "subtitles" if any(o.get("heard") for o in ovs) else "describe"


@app.post("/api/captions")
def api_captions(req: CaptionsReq) -> dict:
    """The Captions switch in Frames, one undoable turn: Off takes every
    caption away; Describe puts the time and place of each moment on; Subtitles
    puts on what's said, heard on this Mac (subtitles.py), with the words the
    recogniser doubted marked for the creator to check. Switching kinds
    replaces the captions of the other kind; what can't be done (no
    recogniser, nobody talking) is said, and nothing changes."""
    with LOCK:
        b = SESSION.board
        if not b:
            raise HTTPException(409, "Choose a story first.")
        if not req.on:
            ops = [{"op": "drop_overlay", "overlay": o["id"]} for o in b.get("overlays", [])]
            if ops:
                SESSION.add({"kind": "direct", "text": "Captions off", "ops": ops,
                             "reply": "Captions off. Undo puts them back."}, CATALOG["cat"], _make_proposals)
            if defaults.asked() == "made":
                defaults.note(captions="off")
            return _session()
        if req.mode is not None and req.mode not in CAPTION_MODES:
            raise HTTPException(422, "captions are describe or subtitles")
        have = _captions_mode(b)
        if req.mode is None:
            if have == "off":
                _words_as_asked(force=True)
        elif req.mode != have:
            added, notes = _words_as_asked(force=True, answer=CAPTION_MODES[req.mode], replace=have != "off")
            if not added:
                raise HTTPException(409, " ".join(notes) or "There's nothing to put on screen.")
        if defaults.asked() == "made":
            defaults.note(captions="subtitles" if (req.mode or have) == "subtitles" else None)
        return _session()


class MusicVolumeReq(BaseModel):
    volume: float   # 1 = as placed, 0 = silent, 2 = twice as loud


@app.post("/api/music/volume")
def api_music_volume(req: MusicVolumeReq) -> dict:
    """The music's Volume slider, let go: one undoable turn, the rest of the
    bed (track, in-point, ducks) as it was."""
    with LOCK:
        b = SESSION.board
        m = (b or {}).get("music") or {}
        if not b or not m.get("track"):
            raise HTTPException(409, "There's no music under this video.")
        v = max(0.0, min(bd.MUSIC_VOLUME_MAX, float(req.volume)))
        SESSION.add({"kind": "direct", "text": f"Music volume {round(v * 100)}%",
                     "ops": [{"op": "set_music", **{**m, "volume": v}}],
                     "reply": f"Music at {round(v * 100)}%."}, CATALOG["cat"], _make_proposals)
        return _session()


class MusicFadesReq(BaseModel):
    fade_in: float | None = None    # seconds; None = leave it
    fade_out: float | None = None


MUSIC_FADE_MAX = 10.0   # the longest fade the handles and sliders give


@app.post("/api/music/fades")
def api_music_fades(req: MusicFadesReq) -> dict:
    """The music's fade in / fade out, dragged on its strip or typed in the
    Audio tab: one undoable turn, the rest of the bed as it was. Each fade
    is at most half the edit, so the two never cross."""
    with LOCK:
        b = SESSION.board
        m = (b or {}).get("music") or {}
        if not b or not m.get("track"):
            raise HTTPException(409, "There's no music under this video.")
        half = max(0.0, bd._total(b) / 2)
        new = dict(m)
        said = []
        for k, v, name in (("fade_in", req.fade_in, "in"), ("fade_out", req.fade_out, "out")):
            if v is None:
                continue
            v = round(max(0.0, min(MUSIC_FADE_MAX, half, float(v))), 2)
            new[k] = v
            said.append(f"fade {name} {v:g} s" if v else f"no fade {name}")
        if not said:
            return _session()
        text = "Music " + ", ".join(said)
        SESSION.add({"kind": "direct", "text": text, "ops": [{"op": "set_music", **new}],
                     "reply": text + "."}, CATALOG["cat"], _make_proposals)
        return _session()


class MusicStartReq(BaseModel):
    at: float    # seconds into the song that play at the edit's first second


@app.post("/api/music/start")
def api_music_start(req: MusicStartReq) -> dict:
    """Slide the song under the edit (Premiere's slip, CapCut's drag of the
    music clip's content): which part of it plays, the cuts left where they
    are. One undoable turn; at least a second of song stays under the edit."""
    with LOCK:
        b = SESSION.board
        m = (b or {}).get("music") or {}
        t = _track()
        if not b or not m.get("track") or t is None:
            raise HTTPException(409, "There's no music under this video.")
        v = round(max(0.0, min(float(req.at), max(0.0, float(t.duration) - 1.0))), 3)
        if abs(v - float(m.get("in") or 0.0)) < 1e-3:
            return _session()
        mm, ss = divmod(v, 60)
        text = f"The music starts {int(mm)}:{ss:05.2f} into the song"
        reply = text + ". The cuts stay where they are, so they may no longer sit on its beat."
        if float(t.duration) - v < bd._total(b) - 0.05:
            reply += " The song ends before the video does."
        SESSION.add({"kind": "direct", "text": text, "ops": [{"op": "set_music", **{**m, "in": v}}],
                     "reply": reply}, CATALOG["cat"], _make_proposals)
        return _session()


@app.get("/api/brief/guess")
def api_brief_guess() -> dict:
    """What the video is, read from the footage (no model, no cost)."""
    with LOCK:
        clips = list(CLIPS.values())
    return {"about": pitch.guess(clips)}


@app.get("/api/brief/suggestions")
def api_brief_suggestions() -> dict:
    """Three one-line descriptions read from the footage, to click instead of typing."""
    with LOCK:
        clips = list(CLIPS.values())
    if not clips:
        return {"suggestions": [], "source": "none"}
    key = ",".join(sorted(c["id"] for c in clips))
    if key not in SUGGESTED:
        SUGGESTED.clear()
        SUGGESTED[key] = pitch.suggest(clips)
    return SUGGESTED[key]


def _pool() -> list:
    """Every shot an edit may use: kept by the rough cut, as its window."""
    shots, _ = storyboard.usable(storyboard.shots_from_clips(list(CLIPS.values()), cut.for_story(PLAN["plan"])))
    return shots


def _usable_s() -> float:
    """The good footage an edit can actually use: look-alikes count once."""
    if not CLIPS:
        return 0.0
    return brief.reachable_s(SESSION.board, CATALOG["cat"], _pool(), VISION_USED["value"])


def _footage_s() -> float:
    """The good footage a *new* Make can use: the pool with look-alikes once,
    whatever the edit on the board is. _usable_s counts from the edit (the
    length slider's end), so after a 35 s Short her setup offered a 51 s
    vlog at most and kept suggesting a Short (2026-12-10)."""
    if not CLIPS:
        return 0.0
    return brief.reachable_s(None, CATALOG["cat"], _pool(), VISION_USED["value"])


def _vlog_reach() -> float:
    """How long a vlog Make can run on this footage (vlog.reach): what the setup may promise."""
    return vlog.reach(_pool(), VISION_USED["value"]) if CLIPS else 0.0


def _about() -> str:
    """What the creator said the video is, for the length marks."""
    text = (_direction() or {}).get("text") or ""
    if not text and PROJECT["p"] is not None:
        text = (PROJECT["p"].brief or {}).get("message", "")
    return text.split("\n")[0]


class LengthReq(BaseModel):
    seconds: float


@app.get("/api/length")
def api_length() -> dict:
    """The length slider in Frames: the same marks the questions showed, and
    how long the edit is now. Free; nothing leaves the Mac."""
    with LOCK:
        b = SESSION.board
        now = sum(bd.seq_dur(e) for bt in (b or {}).get("beats", []) for e in bt["shots"])
        return {**brief.length_marks(_usable_s(), _about()), "current": round(now, 1)}


@app.post("/api/length")
def api_length_set(req: LengthReq) -> dict:
    """Bring the edit to about this long, as one undoable turn."""
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "Pick a story first.")
        target = max(5.0, float(req.seconds))
        ops, said = brief.length_ops(SESSION.board, CATALOG["cat"], _pool(), target, VISION_USED["value"],
                                     mine=bd.hand_touched(SESSION.turns)[0])
        if ops:
            SESSION.add({"kind": "direct", "text": f"Make it about {brief.say_length(target)}", "ops": ops,
                         "reply": said}, CATALOG["cat"], _make_proposals)
        return {**_session(), "length_note": said}


class PileReq(BaseModel):
    clip: str
    into: bool


@app.post("/api/pile")
def api_pile(req: PileReq) -> dict:
    """A clip moved between Frames' two piles, Kept (in the video) and Left
    out: in or out of the edit as one undoable turn. The rough cut's call is
    set to match, so Footage's stacks agree and the length slider never puts
    back a clip the creator took out."""
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "Pick a story first.")
        c = CLIPS.get(req.clip)
        if c is None:
            raise HTTPException(404, "no such clip")
        d = PLAN["plan"].clips.get(req.clip) if PLAN["plan"] else None
        if d and d["rejected"] == req.into:
            action = ("keep" if d["auto_rejected"] else "auto") if req.into else ("auto" if d["auto_rejected"] else "reject")
            PLAN["plan"] = cut.override(PLAN["plan"], req.clip, action, CLIPS)
            WORKFLOW.revise("user", f"{action} {req.clip}")
            SESSION.replay(CATALOG["cat"], _make_proposals)
        windows = [s for s in _pool() if s.clip_id == req.clip]
        ops = brief.clip_ops(SESSION.board, CATALOG["cat"], req.clip, req.into, windows)
        if ops:
            SESSION.add({"kind": "direct", "ops": ops,
                         "text": f"You {'put' if req.into else 'left'} {c['name']} {'in the video' if req.into else 'out'}"},
                        CATALOG["cat"], _make_proposals)
        return _session()


@app.post("/api/brief/questions")
def api_brief_questions(req: QuestionsReq) -> dict:
    """The style questions asked once, after the first description."""
    with LOCK:
        shots, _ = storyboard.usable(storyboard.shots_from_clips(list(CLIPS.values())))
        qs = brief.fixed_questions(brief.theme_counts(shots), _usable_s(), req.message)
    tailored = False
    if llm.available() and req.message.strip():
        try:
            extra = llm.tailor_questions(req.message.strip(), qs)
            qs += extra
            tailored = bool(extra)
        except llm.LLMError:
            pass  # the fixed questions are enough on their own
    return {"questions": qs, "tailored": tailored}


# --------------------------------------------------------------------------
# the creator's voiceover as the spine (opt-in)
# --------------------------------------------------------------------------

class VoiceoverReq(BaseModel):
    text: str | None = None      # the subtitles (.srt / .vtt) or the script itself
    path: str | None = None      # a recording on this Mac (from /api/voiceover/upload or a picked file)
    locale: str | None = None    # en-US / zh-CN; else read from the brief (subtitles.locale_for)


VOICE_NAME = "Your voiceover"


@app.post("/api/voiceover/upload")
async def api_voiceover_upload(request: Request) -> dict:
    """Raw-body upload of the creator's recording (any audio or video file
    ffmpeg reads sound from). Kept under the cache so the strip plays after
    a restart."""
    name = Path(unquote(request.headers.get("x-relpath", ""))).name or "voiceover"
    if Path(name).suffix.lower() not in voiceover.AUDIO_EXT:
        raise HTTPException(400, "a recording: .m4a, .mp3, .wav, .aiff, .caf, .mp4 or .mov")
    if hosted.on():
        name = hosted.safe_name(name, "voiceover")
        hosted.room_for_upload(UPLOADS, None)
    d = UPLOADS / "voiceover" / uuid.uuid4().hex[:8]
    d.mkdir(parents=True, exist_ok=True)
    dest = d / name
    await _to_disk(request, dest, hosted.body_bytes() if hosted.on() else None)
    hosted.check_file(dest)
    dur = voiceover.duration_of(str(dest))
    if dur <= 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(400, f"{name} has no sound in it")
    return {"path": str(dest), "duration": round(dur, 3), "name": name}


def _hear_voiceover(path: str, locale: str) -> dict:
    """A recording -> timed lines, by the Mac's own recogniser (speech.py).
    Nothing leaves the Mac. Outside LOCK: it can take a while."""
    if not os.path.isfile(path):
        raise HTTPException(400, "that recording isn't on this Mac")
    dur = voiceover.duration_of(path)
    if dur <= 0:
        raise HTTPException(400, f"{Path(path).name} has no sound in it")
    rec = {"id": "vo" + hashlib.sha1(f"{os.path.realpath(path)}|{os.path.getsize(path)}".encode()).hexdigest()[:10],
           "name": Path(path).name, "path": path, "duration": dur}
    try:
        rows = speech.transcribe(rec, locale)
    except speech.SpeechError as e:
        raise HTTPException(409, str(e)) from e
    script = voiceover.from_transcript(rows, dur, path, Path(path).name)
    if not script["lines"]:
        raise HTTPException(409, f"Nothing was heard in {Path(path).name}. Is it the right file, and the right language?")
    return script


def _voiceover_snapshot(opt: dict, cur: dict | None, span: tuple[float, float] | None) -> dict:
    """The board the voice proposal gives, keeping the creator's own work on
    the lines a new take didn't touch: a part that already followed the same
    line (an empty space filled from Media, a trim) keeps its shots."""
    snap = bd.board_from_option(opt)
    if not cur or cur.get("option") != "voice":
        return snap
    mine = {bt.get("line"): bt for bt in cur.get("beats", []) if bt.get("line")}
    t = 0.0
    for bt in snap["beats"]:
        d = sum(bd.seq_dur(e) for e in bt["shots"])
        a, z = t, t + d
        t = z
        old = mine.get(bt.get("line"))
        if old is None:
            continue
        if span is not None and not (z <= span[0] + 1e-6 or a >= span[1] - 1e-6):
            continue   # the new take re-cuts this stretch
        if all(bd.is_gap(e) for e in old["shots"]):
            continue   # nothing of theirs to keep
        bt["shots"] = copy.deepcopy(old["shots"])
        bt["id"] = old["id"]
    return snap


def _voiceover_turn(script: dict, how: str, span: tuple[float, float] | None = None,
                    new_strip_only: list[dict] | None = None) -> tuple[bd.Turn, dict]:
    """The voiceover lands as one undoable turn of ops on the working board,
    never a regenerated one (under LOCK). With lines: the voice proposal is
    chosen (each line holds the screen for as long as it's said; a line
    nothing filmed shows stays an empty space), the look, caption style and
    music the edit had stay, the narration goes on its own sound strip(s)
    under the picture (music ducks under them), and the words go on as
    subtitles, the doubted ones marked. Without lines (a take nothing could
    be heard in): only the strip, on the board as it is. -> (turn, what
    the reply can say)."""
    before = SESSION.board or {}
    cur = {k: v for k, v in (_direction() or {"text": ""}).items() if k != "voiceover"}
    direction = {**cur, "voiceover": script}
    ops: list[dict] = []
    opt = None
    if script.get("lines"):
        opt = next((o for o in _make_proposals(direction)["options"] if o["key"] == "voice"), None)
        if opt is None:
            raise HTTPException(409, "Nothing usable was cut yet, so there's nothing to follow the voice with.")
        ops.append({"op": "choose_option", "option": "voice", "snapshot": _voiceover_snapshot(opt, before, span)})
        if before.get("look"):
            ops.append({"op": "set_look", "look": before["look"]})   # the look stays
        if before.get("overlay_style"):
            ops.append({"op": "overlay_style", **before["overlay_style"], "source": "voiceover"})
        if (before.get("music") or {}).get("track"):
            m = {k: v for k, v in before["music"].items() if k != "duck"}   # the old ducks were the old cut's
            ops.append({"op": "set_music", **m})
        ops += voiceover.strip_ops(script)
        caps, doubted = voiceover.caption_ops(script)
        ops += caps
    else:
        if not before:
            raise HTTPException(409, "Choose a story first.")
        ops += new_strip_only or voiceover.strip_ops(script)
        doubted = 0
    n, gaps = len(script.get("lines") or []), (opt or {}).get("gaps") or []
    empty = len({g["line"] for g in gaps})
    info = {"lines": n, "empty": empty, "doubted": doubted, "matched": n - empty}
    t = SESSION.add({"kind": "direct", "text": how, "ops": ops, "direction": direction}, CATALOG["cat"], _make_proposals)
    return t, info


def _voiceover_reply(script: dict, info: dict) -> str:
    n, empty, doubted = info["lines"], info["empty"], info["doubted"]
    how = {"measured": "timed from your recording", "estimated": "timed from your subtitles",
           "text_only": "timed from the words"}[script["timing"]]
    if script.get("recorded"):
        how = "recorded over the picture"
    reply = f"Your voiceover sets the time: {n} line{'s' * (n != 1)}, {how}. "
    reply += (f"{n - empty} matched to footage; {empty} left as empty space{'s' * (empty != 1)} on the timeline — "
              "drag a clip from Media onto each." if empty else "Every line found footage.")
    if script.get("takes") or script["source"] == "recording":
        reply += " Your voice plays on its own strip under the picture; music sits under it."
    if doubted:
        reply += f" {doubted} word{'s' * (doubted != 1)} weren't heard clearly — check them under Captions."
    return reply


def _voiceover_event(t: bd.Turn, script: dict, info: dict, **more) -> None:
    pr = PROJECT["p"]
    if pr is not None:
        pr.events.append({"kind": "voiceover", "at": time.time(), "turn": t.id, "source": script["source"],
                          "timing": script["timing"], "lines": info["lines"], "gaps": info["empty"],
                          "doubted": info["doubted"], "skipped": list(t.skipped), **more})


@app.post("/api/voiceover")
def api_voiceover(req: VoiceoverReq) -> dict:
    """The creator's own narration becomes the spine of the edit: a recording
    (heard on this Mac; elsewhere it says so and a subtitle file or the
    script still works) or the words, as one undoable turn (_voiceover_turn).
    No model writes or picks. A new one replaces the takes recorded in the
    app, as it replaces any voiceover before it."""
    if not CLIPS:
        raise HTTPException(400, "drop some clips in first")
    if WORKFLOW.state not in ("story", "styling"):
        raise HTTPException(409, "Look over what was cut first — approve it, then we’ll build the story.")
    if req.path:
        hosted.own(req.path, "That recording")
        loc = req.locale or subtitles.locale_for((_direction() or {}).get("text", ""))
        if loc not in speech.LOCALES:
            raise HTTPException(422, "the language is en-US or zh-CN")
        script = _hear_voiceover(req.path, loc)
    elif req.text and req.text.strip():
        script = voiceover.parse(req.text)
        if not script["lines"]:
            raise HTTPException(400, "no lines found — paste subtitles (.srt) or the script itself")
    else:
        raise HTTPException(400, "bring a recording, the subtitles or the script")
    with LOCK:
        how = {"measured": "timed from your recording", "estimated": "from your subtitles",
               "text_only": "timed from the words"}[script["timing"]]
        t, info = _voiceover_turn(script, f"Voiceover: {len(script['lines'])} lines, {how}")
        t.reply = _voiceover_reply(script, info)
        _voiceover_event(t, script, info)
        return _session()


TAKE_EXT = {"audio/webm": ".webm", "video/webm": ".webm", "audio/ogg": ".ogg", "audio/mp4": ".m4a",
            "audio/aac": ".aac", "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/mpeg": ".mp3"}
MIN_TAKE_S = 0.4


@app.post("/api/voiceover/record")
async def api_voiceover_record(request: Request) -> dict:
    """One hold of the record button (Voiceover.tsx): the take the browser
    recorded, spoken over the picture from edit second `x-at`. The original
    is kept in the project's own folder and converted to the 16 kHz wav the
    recogniser reads; then the same path as a dropped recording: heard on
    this Mac, the lines through voiceover.py, the take on a sound strip at
    the second it was recorded from, subtitles as heard captions, one
    undoable turn. A take over an earlier one replaces that stretch. Where
    there's no recogniser the take is still placed and the reply says so."""
    if PROJECT["p"] is None:
        raise HTTPException(409, "open a video first")
    if WORKFLOW.state not in ("story", "styling"):
        raise HTTPException(409, "Look over what was cut first — approve it, then we’ll build the story.")
    try:
        at = max(0.0, float(request.headers.get("x-at") or 0.0))
    except ValueError as e:
        raise HTTPException(400, "x-at is the second the take started at") from e
    mime = (request.headers.get("x-type") or request.headers.get("content-type") or "").split(";")[0].strip().lower()
    ext = TAKE_EXT.get(mime) or (Path(unquote(request.headers.get("x-relpath", ""))).suffix.lower() or ".webm")
    loc = request.headers.get("x-locale") or subtitles.locale_for((_direction() or {}).get("text", ""))
    if loc not in speech.LOCALES:
        raise HTTPException(422, "the language is en-US or zh-CN")
    pr = PROJECT["p"]
    folder = pj.folder(pr.id) / "voiceover"
    folder.mkdir(parents=True, exist_ok=True)
    n = sum(1 for e in pr.events if e.get("kind") == "voiceover" and e.get("how") == "recorded") + 1
    raw = folder / f"take-{n:03d}-{uuid.uuid4().hex[:6]}{ext}"
    with open(raw, "wb") as fh:
        async for chunk in request.stream():
            fh.write(chunk)
    wav = raw.with_suffix(".wav")
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-vn", "-ac", "1", "-ar", str(speech.SR),
                        "-c:a", "pcm_s16le", str(wav)], capture_output=True, text=True)
    dur = voiceover.duration_of(str(wav)) if p.returncode == 0 else 0.0
    if dur < MIN_TAKE_S:
        raw.unlink(missing_ok=True)
        wav.unlink(missing_ok=True)
        raise HTTPException(400, "That take was too short to use — hold the button while you talk.")
    rec = {"id": "vo" + hashlib.sha1(str(wav).encode()).hexdigest()[:10], "name": raw.name, "path": str(wav), "duration": dur}
    rows, why = [], None
    try:
        rows = await asyncio.get_running_loop().run_in_executor(None, speech.transcribe, rec, loc)
    except speech.SpeechError as e:
        why = str(e)
    with LOCK:
        cur = (_direction() or {}).get("voiceover") or {}
        takes = list(cur.get("takes") or []) if cur.get("recorded") else []
        new = voiceover.take(n, rows, at, dur, str(wav), str(raw))
        takes = voiceover.merge_takes(takes, new)
        script = voiceover.script_of_takes(takes)
        text = f"Take {n}: {voiceover._mmss(at)}, {dur:.1f}s" + ("" if rows else " (not heard)")
        strip_only = voiceover.strip_ops(script) if not takes[:-1] else [
            o for o in voiceover.strip_ops(script) if o["at"] == new["at"] and o["path"] == new["path"]]
        t, info = _voiceover_turn(script, text, span=(at, at + dur), new_strip_only=strip_only)
        where = f"at {voiceover._mmss(at)}"
        if rows:
            heard = len(new["lines"])
            t.reply = (f"Take {n} recorded {where}, {dur:.1f} s: {heard} line{'s' * (heard != 1)} heard. "
                       + _voiceover_reply(script, info))
        else:
            t.reply = (f"Take {n} is under the picture {where}, {dur:.1f} s. "
                       + (why if why and "macOS" in why else "Nothing was heard in it.")
                       + " Type its lines under Add a voiceover… and the picture will follow them.")
        _voiceover_event(t, script, info, how="recorded", take=n, at_s=round(at, 3), seconds=round(dur, 3),
                         heard=bool(rows), why=why)
        return _session()


# --------------------------------------------------------------------------
# what edits teach: candidates, sorted only by the creator
# --------------------------------------------------------------------------

class ClassifyReq(BaseModel):
    turn: int
    klass: str
    rule: str = ""
    scope: str = ""
    counter: str = ""
    reason: str = ""


@app.post("/api/preferences/classify")
def api_pref_classify(req: ClassifyReq) -> dict:
    with LOCK:
        try:
            PREFS.classify(SESSION, req.turn, req.klass, "user", req.rule, req.scope, req.counter, req.reason)
        except PreferenceError as e:
            raise HTTPException(400, str(e)) from e
        return _session()


class SuggestReq(BaseModel):
    id: str
    klass: str
    rule: str = ""
    scope: str = ""
    counter: str = ""


@app.post("/api/preferences/suggest")
def api_pref_suggest(req: SuggestReq) -> dict:
    """A suggested rule (from an undo or a "no" at export) becomes a rule, or is dismissed."""
    with LOCK:
        try:
            PREFS.take(req.id, req.klass, "user", req.rule, req.scope, req.counter)
        except PreferenceError as e:
            raise HTTPException(400, str(e)) from e
        return _session()


@app.post("/api/preferences/{rid}/{action}")
def api_pref_change(rid: str, action: str) -> dict:
    with LOCK:
        try:
            if action == "forget":
                PREFS.revoke(rid, "user")
            elif action == "narrow":
                PREFS.narrow(rid, "user")
            else:
                raise HTTPException(404)
        except PreferenceError as e:
            raise HTTPException(400, str(e)) from e
        return _session()


# --------------------------------------------------------------------------
# the rough cut and its gate
# --------------------------------------------------------------------------

@app.get("/api/cut")
def api_cut() -> dict:
    with LOCK:
        p = PLAN["plan"]
        return {"workflow": WORKFLOW.public(), "summary": cut.summary(p) if p else None,
                "clips": list(p.clips.values()) if p else []}


class OverrideReq(BaseModel):
    target: str          # clip id, or shot id "clip:index"
    action: str          # keep | reject | full | longer | shorter | set | auto
    start: float | None = None   # set: the creator's in and out points
    end: float | None = None


@app.post("/api/cut/override")
def api_cut_override(req: OverrideReq) -> dict:
    with LOCK:
        if not PLAN["plan"]:
            raise HTTPException(400, "nothing to override yet")
        try:
            PLAN["plan"] = cut.override(PLAN["plan"], req.target, req.action, CLIPS, req.start, req.end)
        except (ValueError, KeyError) as e:
            raise HTTPException(400, str(e)) from e
        WORKFLOW.revise("user", f"{req.action} {req.target}")
        SESSION.replay(CATALOG["cat"], _make_proposals)
    return api_cut()


@app.post("/api/cut/approve")
def api_cut_approve() -> dict:
    with LOCK:
        try:
            WORKFLOW.approve("user", cut.summary(PLAN["plan"])["line_en"] if PLAN["plan"] else "")
        except WorkflowError as e:
            raise HTTPException(409, str(e)) from e
        SESSION.replay(CATALOG["cat"], _make_proposals)
        return _session()


CAPTION_KINDS = ("caption", "part", "title")      # the words VibeCut writes for a stop or the video


def _caption_memory(ops: list[dict], before: dict[str, dict]) -> None:
    """Her hand edits of captions, kept with what they sat over
    (captionmem.py): a retype, a deletion, a line written over a
    placeholder. Kept on this Mac only. Never raises into the request."""
    try:
        board = SESSION.board or {}
        now = {o["id"]: o for o in board.get("overlays", [])}
        for op in ops:
            oid = op.get("overlay")
            if op.get("op") not in ("edit_overlay", "drop_overlay") or oid not in before:
                continue
            old = before[oid]
            if old.get("kind") not in CAPTION_KINDS or old.get("heard"):
                continue                  # a fixed subtitle is what she said, not a line she writes
            if op["op"] == "edit_overlay" and "text" not in op and "sub" not in op:
                continue                  # moved, restyled: not her words
            new = now.get(oid) if op["op"] == "edit_overlay" else None
            captionmem.record(old.get("text"), (new or {}).get("text", ""), _caption_ctx(old),
                              old.get("sub"), (new or {}).get("sub", ""),
                              project=getattr(PROJECT["p"], "id", None))
    except Exception as e:  # noqa: BLE001 -- memory is a nicety; the edit itself already landed
        print(f"caption memory: {e!r}", file=sys.stderr)


def _caption_ctx(o: dict) -> dict:
    """The moment under a caption, read the way make.plain_lines chose its
    line: the stop (beat) it sits in -- its first shots' labels together,
    its first time and place -- not only the shot under its first frame
    (shots inside a stop are reordered after the lines are written)."""
    where = "title" if o.get("kind") == "title" else "stop"
    entries = overlays._entries(SESSION.board or {})
    beat = next((bid for bid, _k, a, z in entries if a <= float(o.get("start", 0.0)) < z), None)
    cat = CATALOG["cat"]
    shots = [cat.shots.get(k.split("~")[0]) for bid, k, _a, _z in entries if bid == beat] if cat and beat else []
    shots = [s_ for s_ in shots if s_ is not None]
    if not shots:
        return captionmem.context([], None, None, where)
    labels: dict[str, float] = {}
    for s_ in shots[:4]:
        for k, v in (s_.labels or {}).items():
            labels[k] = max(labels.get(k, 0.0), float(v))
    when = min((s_.when for s_ in shots if s_.when), default=None)
    gps = next((s_.gps for s_ in shots if s_.gps), None)
    place = places.name_at(gps, places.cached([gps])) if gps else None
    fmt = ((PROJECT["p"].brief or {}).get("style") or {}).get("format") if PROJECT["p"] is not None else None
    return captionmem.context(labels, when, place, where, fmt)


class OpsReq(BaseModel):
    ops: list[dict]
    label: str
    over_lock: bool = False     # the creator's yes to changing a scene they locked


@app.post("/api/ops")
def api_ops(req: OpsReq) -> dict:
    """Direct manipulation (Apply, timeline drag/delete) -- same log, same undo."""
    with LOCK:
        if bd.locked(SESSION.board):
            if req.over_lock:
                req.ops = [{**o, "over_lock": True} for o in req.ops]
            else:
                # a hand edit inside a locked scene asks first: nothing lands, the scene is named
                hit = scenes.in_the_way(SESSION.board, copy.deepcopy(req.ops), CATALOG["cat"], SESSION.proposals)
                if hit:
                    return {**_session(), "locked_ask": hit}
        before = {o["id"]: o for o in overlays.resolve(SESSION.board)} if SESSION.board else {}
        SESSION.add({"kind": "direct", "text": req.label, "ops": req.ops, "hand": True},
                    CATALOG["cat"], _make_proposals)
        _caption_memory(req.ops, before)
        for o in req.ops:   # picks made by hand follow the creator to the next video
            if o.get("op") == "set_look" and o.get("look"):
                defaults.note(look=o["look"])
            if o.get("op") == "edit_overlay" and isinstance(o.get("text"), str) and o["text"].strip():
                habits.remember_phrase(o["text"])   # how they phrase things, for the writer
            if o.get("op") == "overlay_style" and o.get("source") != "defaults":
                defaults.note(**{f"caption_{k}": o[k] for k in ("template", "enter") if k in o})
            if o.get("op") == "set_transition" and o.get("all") and defaults.asked() == "made":
                defaults.note(transition=None if o.get("kind") == "cut" else o.get("kind"))
        if [o.get("op") for o in req.ops] == ["choose_option"]:
            _drop_repeats()
            _words_as_asked()
            _from_profile(False)
            _bed_start()
        return _session()


@app.get("/api/range")
def api_range_read(a: float, b: float) -> dict:
    """What lies under a stretch of the edit, read only: the shot pieces with
    their source seconds, the scenes, words, graphics, sound and voice, which
    of those scenes are locked, and the state of the edit this was read on.
    Free; no model. What the chat is told about a selected stretch, for
    anything else that needs to know what is at a time (a live assistant)."""
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "There's no video to select a stretch of yet.")
        try:
            over = timeline.under(SESSION.board, a, b)
        except timeline.RangeError as e:
            raise HTTPException(409, str(e)) from e
        lk = set(bd.locked(SESSION.board))
        return {**over, "version": _version(),
                "locked": [{"id": x["id"], "title": x["title"], "holds": list(bd.lock_parts(SESSION.board, x["id"]))}
                           for x in over["beats"] if x["id"] in lk],
                "narration": [v for v in narration.assets(SESSION.board) if v["at"] < over["b"] and v["end"] > over["a"]]}


class PreviewReq(BaseModel):
    ops: list[dict]
    ai: bool = False              # judge them as an AI's turn would be (it may not re-dress the whole video over a lock)
    version: str | None = None    # the state they were written for; refused when the edit has moved on


@app.post("/api/ops/preview")
def api_ops_preview(req: PreviewReq) -> dict:
    """What these ops would do, worked out on a copy: the same lines a turn
    would show, what would be skipped and why, which locked scenes are in
    the way, what would be left behind. Nothing is logged and nothing
    changes; apply them with /api/ops (one undoable turn)."""
    with LOCK:
        if req.version is not None and req.version != _version()["rev"]:
            raise HTTPException(409, "Your edit has changed since those changes were worked out, so they weren't tried. Work them out again.")
        cat, was = CATALOG["cat"], SESSION.board
        trial, skipped, hit = was, [], []
        for k, op in enumerate(copy.deepcopy(req.ops)):
            try:
                trial, _ = bd.apply(trial, op, cat, SESSION.proposals, new_id=lambda k=k: f"preview{k}", whole_ok=not req.ai)
            except bd.LockError as e:
                skipped.append(str(e))
                if e.scene not in hit:
                    hit.append(e.scene)
            except (bd.OpError, overlays.OverlayError) as e:
                skipped.append(str(e))
        lines = bd.describe(bd.diff(was, trial), was, trial, req.ops) if trial is not was else []
        total = lambda b_: round(timeline.layout(b_)[-1]["seq_end"], 3) if b_ and timeline.layout(b_) else 0.0   # noqa: E731
        return {"version": _version(), "lines": [{"kind": l["kind"], "text": l["text"]} for l in lines], "skipped": skipped,
                "locked": hit, "seconds": [total(was), total(trial)], "changes": trial is not was and trial != was}


class RangeReq(BaseModel):
    range: list[float]            # [from, to] in edit seconds
    version: str | None = None    # session.version.rev the stretch was dragged on
    # what to set between its two ends: any of stretch.FIELDS (speed, gain, mute, effect,
    # effect_amount, brightness, contrast, saturation, reverse, mirror, stabilize), `remove`, `caption`
    change: dict
    label: str | None = None
    over_lock: bool = False       # her own yes to changing a scene she locked


@app.post("/api/range")
def api_range(req: RangeReq) -> dict:
    """A change on a stretch of the edit from the app's own controls (Speed,
    an effect, colour, a caption, Delete): cut at its two ends, change only
    what is between, one undoable turn. No model. The same composing the chat
    uses (stretch.py), so a stretch means the same seconds either way."""
    with LOCK:
        over = _stretch_of(req.range, req.version)
        try:
            ops = stretch.ops(SESSION.board, CATALOG["cat"], SESSION.proposals, over["a"], over["b"], req.change,
                              over_lock=req.over_lock)
        except timeline.RangeError as e:
            raise HTTPException(409, str(e)) from e
        if not req.over_lock:
            held = _stretch_locked(ops)
            if held:
                raise HTTPException(409, held)     # said before anything is cut: a half-applied stretch helps nobody
        was = SESSION.board
        turn = SESSION.add({"kind": "direct", "text": (req.label or f"You changed {stretch.name(over)}")[:160], "ops": ops, "hand": True},
                           CATALOG["cat"], _make_proposals)
        turn.reply = " ".join(stretch.reach(was, SESSION.board, over["a"], over["b"]))
        return {**_session(), "stretch": stretch.after(was, SESSION.board, over["a"], over["b"])}


@app.post("/api/voice")
async def api_voice(request: Request, at: float = 0.0) -> dict:
    """A take from the Record button (mic.py): saved as WAV, then on its own
    strip where recording started, as one undoable turn, like CapCut's."""
    data = await request.body()
    kind = request.headers.get("content-type", "")
    suffix = next((x for k, x in (("ogg", ".ogg"), ("mp4", ".mp4"), ("aac", ".m4a"), ("wav", ".wav")) if k in kind), ".webm")

    def land() -> dict:
        try:
            vid, dur = mic.save(data, suffix)
        except mic.MicError as e:
            raise HTTPException(400, str(e)) from e
        with LOCK:
            if not SESSION.board:
                raise HTTPException(409, "There's no video to record over yet")
            t = max(0.0, at)
            SESSION.add({"kind": "direct", "text": f"You recorded your voice at {int(t // 60)}:{int(t % 60):02d}",
                         "ops": [{"op": "add_voice", "voice": vid, "at": round(t, 3), "dur": dur}]},
                        CATALOG["cat"], _make_proposals)
            return _session()
    return await run_in_threadpool(land)


# --------------------------------------------------------------------------
# the bed: music by default, cuts on its beat (bed.py)
# --------------------------------------------------------------------------

BED: dict = {"job": None}
BED_TEXT = "Music and the beat"


def _bed_start(force: bool = False) -> None:
    """A story was just chosen: find a track and put the cuts on its beat, as
    one undoable turn that lands when the pick is ready (online it can take
    a minute). Not for a Remix (has its own), a talking-head cut or a
    voiceover story (the voice sets time), nor when music is already under
    the edit -- unless the Music switch asks (`force`)."""
    b = SESSION.board
    if not b or os.environ.get("VIBECUT_BED", "1") == "0":   # VIBECUT_BED=0: tests that must not go online
        return
    if not force:
        if b.get("option") in ("remix", "talk") or b.get("music") is not None:
            return
        if any(bt.get("line") for bt in b["beats"]):
            return
    job = BED["job"]
    if job and job.stage == "looking":
        return
    pr = PROJECT["p"]
    pace = ((pr.brief or {}).get("style") or {}).get("pace") if pr else None
    own = musiclib.STATE["tracks"] if musiclib.STATE["status"] == "ready" else None
    need_s = timeline.build(b, CLIPS, None)["total"]
    talking = tempo.talking(list(CLIPS.values()), _pool())
    board = copy.deepcopy(b)

    def on_done(job: bed.Job) -> None:
        with LOCK:
            if PROJECT["p"] is pr and pr is not None:
                pr.events.append({"kind": "bed", "at": time.time(), "stage": job.stage, "why": job.why,
                                  "source": job.source, "elapsed": round(time.time() - job.started, 1)})
        if job.stage != "done" or not job.result:
            _save()
            return
        with LOCK:
            if BED["job"] is not job or SESSION.board is None:
                return
            if SESSION.board.get("music") is not None and not force:
                job.stage, job.why = "nothing", "Music was put under the edit meanwhile; kept yours."
                return
            mx = job.result["music"]
            t = mx["track"]
            if not any(x.id == t.id for x in musiclib.STATE["tracks"]):
                musiclib.STATE["tracks"].append(t)
            musiclib.use(t.id)
            SESSION.add({"kind": "direct", "text": BED_TEXT, "ops": job.result["ops"],
                         "reply": job.result["reply"]}, CATALOG["cat"], _make_proposals)
            _songs_set(mx, None, None, SESSION.board.get("look") if SESSION.board else None, None)
        _save()

    BED["job"] = bed.start(board, CATALOG["cat"], pace, own, need_s, talking, on_done)


class BedReq(BaseModel):
    on: bool


@app.post("/api/bed")
def api_bed(req: BedReq) -> dict:
    """The Music switch in Frames. Off: one undoable turn that takes the bed
    away (the cuts stay where the beat put them). On: find a track again."""
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "Choose a story first.")
        defaults.note(music="on" if req.on else "off")
        if req.on:
            _bed_start(force=True)
        else:
            musiclib.use(None)
            SESSION.add({"kind": "direct", "text": "No music",
                         "ops": [{"op": "set_music", "track": None}],
                         "reply": "Music off — the edit plays with its own sound. Undo puts the track back."},
                        CATALOG["cat"], _make_proposals)
        return _session()


def _words_as_asked(force: bool = False, answer: str | None = None,
                    replace: bool = False) -> tuple[bool, list[str]]:
    """A story was just chosen: put on screen the words the style questions
    asked for, as their own turn so Undo takes only the words away. `force`
    (the Captions switch in Frames) puts captions on even if none were asked;
    `answer` says which kind over the brief's; `replace` (switching kinds)
    takes the captions already on off in the same turn. -> (a turn was
    added, notes on what couldn't be done)."""
    b = SESSION.board
    d = _direction() or {}
    style = d.get("style") or {}
    answer = answer or style.get("captions")
    if force and answer not in ("describe", "transcribe"):
        answer = "describe"
    if not b or (b.get("overlays") and not replace) or (b.get("look") and not force) or not (d or force):
        return False, []
    said = (d.get("text") or "").split("\n")[0].strip()
    found = places.lookup([c.get("gps") for c in CLIPS.values()]) if answer in ("describe", None, "day") else {}
    ops, notes = brief.caption_ops(b, CATALOG["cat"], answer, said if len(said) <= 48 else None, said,
                                   look=style.get("look") or style.get("caption_look"), clips=CLIPS, places=found)
    if replace:
        # the look is already on; the other kind's lines go (a subtitle, a stop's
        # line: STOP_KINDS), the rest (a title, a chapter heading) stays
        ops = [o for o in ops if o["op"] != "set_look"]
        gone = [{"op": "drop_overlay", "overlay": o["id"]} for o in b.get("overlays") or [] if o.get("kind") in STOP_KINDS]
        ops = gone + ops if ops else []
    if not ops:
        return False, notes
    n = sum(o["op"] == "add_overlay" for o in ops)
    what = {"transcribe": "subtitles of what's said", "none": "words"}.get(answer or "", "captions: the time, the place and what's happening")
    reply = (f"Added {n} caption{'s' * (n != 1)} — {what}. Click one to retype it." if n
             else f"The {looks.get(ops[0]['look'])['name']} look, as you picked.")
    if notes:
        reply += " " + " ".join(notes)
    text = ("Subtitles of what's said" if answer == "transcribe" else "Captions: the time and place") if replace \
        else "Captions, as you asked"
    SESSION.add({"kind": "direct", "text": text, "ops": ops, "reply": reply}, CATALOG["cat"], _make_proposals)
    return True, notes


@app.post("/api/turns/{tid}/toggle")
def api_toggle(tid: int) -> dict:
    with LOCK:
        SESSION.toggle(tid, CATALOG["cat"], _make_proposals)
        t = next((x for x in SESSION.turns if x.id == tid), None)
        if t is not None:
            _said("undo", redo=not t.undone, what="quick" if t.text in quick.ACTIONS.values() else "make" if t.text == MAKE_TEXT
                  else t.kind if t.kind in ("chat", "check") else "edit")
        return _session()


# --------------------------------------------------------------------------
# talking-head mode (口播): transcribe on this Mac, cut pauses and retakes,
# a gate to review every cut, then a storyboard with subtitles
# --------------------------------------------------------------------------

TALK: dict = {"plan": None, "job": None}


class TalkReq(BaseModel):
    locale: str = "zh-CN"
    script: str = ""
    clips: list[str] | None = None


def _talk_clips(ids: list[str] | None) -> list[dict]:
    rejected, _ = cut.for_story(PLAN["plan"])
    pool = [c for c in CLIPS.values() if (c["id"] in ids if ids else c["id"] not in rejected)]
    return sorted(pool, key=lambda c: (storyboard.parse_when(c.get("capture_time")) or storyboard.datetime.max, c["name"]))


@app.post("/api/talk")
def api_talk(req: TalkReq) -> dict:
    if not CLIPS:
        raise HTTPException(400, "drop some clips in first")
    if req.locale not in speech.LOCALES:
        raise HTTPException(400, f"language must be one of {', '.join(speech.LOCALES)}")
    job = TALK["job"]
    if job and job["stage"] in ("transcribing", "reviewing"):
        raise HTTPException(409, "already transcribing")
    clips = _talk_clips(req.clips)
    job = {"stage": "transcribing", "done": 0, "total": len(clips), "current": "", "error": None, "silent": []}
    TALK["job"] = job

    def work() -> None:
        try:
            transcripts, levels, used = {}, {}, {}
            for c in clips:
                job["current"] = c["name"]
                try:
                    res = speech.transcribe(c, req.locale)
                except speech.SpeechError as e:
                    if "no sound" in str(e):
                        res = []
                    else:
                        raise
                if res:
                    transcripts[c["id"]] = res
                    levels[c["id"]] = talk.active(speech.audio(c))
                    used[c["id"]] = c
                else:
                    job["silent"].append(c["name"])
                job["done"] += 1
            if not transcripts:
                raise speech.SpeechError("No speech found in these clips — is the language right?")
            job["stage"] = "reviewing"
            agent = llm.review_talk if llm.available() else None
            plan = talk.build(transcripts, used, req.locale, levels, req.script, agent)
            with LOCK:
                TALK["plan"] = plan
            job["stage"] = "done"
        except Exception as e:  # noqa: BLE001 -- shown at the gate
            job["stage"], job["error"] = "error", str(e)

    threading.Thread(target=work, daemon=True).start()
    return {"job": job, "plan": None, "llm": llm.available()}


@app.get("/api/talk")
def api_talk_state() -> dict:
    with LOCK:
        p = TALK["plan"]
        return {"job": TALK["job"], "plan": talk.public(p) if p else None, "llm": llm.available()}


class TalkToggleReq(BaseModel):
    id: str


@app.post("/api/talk/toggle")
def api_talk_toggle(req: TalkToggleReq) -> dict:
    """Put a cut back, or take something out -- the creator's call at the gate."""
    with LOCK:
        if not TALK["plan"]:
            raise HTTPException(400, "nothing transcribed yet")
        try:
            talk.toggle(TALK["plan"], req.id)
        except KeyError as e:
            raise HTTPException(404, f"no item {req.id}") from e
        return {"job": TALK["job"], "plan": talk.public(TALK["plan"]), "llm": llm.available()}


class TalkApplyReq(BaseModel):
    captions: bool = True
    profile: dict = {}


@app.post("/api/talk/apply")
def api_talk_apply(req: TalkApplyReq) -> dict:
    """The reviewed cut becomes the working storyboard -- one turn, undoable."""
    with LOCK:
        p = TALK["plan"]
        if not p:
            raise HTTPException(400, "nothing transcribed yet")
        snap = talk.board(p, captions=req.captions, style=overlays.style_from_profile(req.profile) or None)
        if not snap["beats"]:
            raise HTTPException(409, "Everything was cut — put something back first.")
        s = talk.public(p)["summary"]
        SESSION.add({"kind": "direct", "text": "You used the talking-head cut",
                     "ops": [{"op": "choose_option", "option": "talk", "snapshot": snap}],
                     "reply": s["line_en"] + (" · subtitles added" if req.captions else "")},
                    CATALOG["cat"], _make_proposals)
        return _session()


# --------------------------------------------------------------------------
# words on screen: suggested from what the edit knows, then edited like shots
# --------------------------------------------------------------------------

class SuggestReq(BaseModel):
    profile: dict = {}
    title: str | None = None
    kinds: list[str] | None = None


@app.post("/api/overlays/suggest")
def api_overlays_suggest(req: SuggestReq) -> dict:
    """Fill in the overlays the edit is missing. One turn: Undo takes them all away."""
    with LOCK:
        b = SESSION.board
        if not b:
            raise HTTPException(409, "Choose a story first — titles hang off its parts and shots.")
        ops, notes = overlays.suggest(b, CATALOG["cat"], req.profile, req.title, req.kinds)
        style = overlays.style_from_profile(req.profile)
        if style and not b.get("overlay_style"):
            ops.insert(0, {"op": "overlay_style", **style, "source": "profile"})
        if not ops:
            raise HTTPException(409, "Nothing to add — " + (notes[0][0].lower() + notes[0][1:] if notes
                                                              else "every part already has its words."))
        n = sum(o["op"] == "add_overlay" for o in ops)
        reply = f"Added {n} overlay{'s' * (n != 1)} from what the edit already knows."
        if notes:
            reply += " " + " ".join(notes)
        SESSION.add({"kind": "direct", "text": "You asked for titles and labels", "ops": ops, "reply": reply},
                    CATALOG["cat"], _make_proposals)
        return _session()


# --------------------------------------------------------------------------
# export: the edit + its words on screen + music, as one file
# --------------------------------------------------------------------------

class ExportReq(BaseModel):
    music: bool = True
    # "tall" / "wide": the same edit in the other frame, for the other
    # platforms (the Share box's "make a vertical version too"); the
    # project's own frame is unchanged. None = the frame picked up front.
    frame: str | None = None
    # the file's name as she typed it in the Export dialog; None / "" = the
    # video's own (_export_title). Made safe for a file name by export.create.
    name: str | None = None


def _export_title() -> str:
    """What a file is called unless she names it: what the video says it is
    (its title), else the story; a cut put together by hand has no story
    name of its own, so the video's name ("Project 3")."""
    pr = PROJECT["p"]
    b = SESSION.board or {}
    hand = b.get("option") == "manual" and pr is not None and pr.name
    return next((o["text"] for o in b.get("overlays", []) if o["kind"] == "title"), None) \
        or (pr.name if hand else b.get("name", "")) or (pr.name if pr else "")


@app.get("/api/export/name")
def api_export_name() -> dict:
    """The name the next export's file gets unless she types another, for the
    Export dialog's File name box."""
    with LOCK:
        return {"name": _export_title()}


@app.post("/api/export")
def api_export(req: ExportReq) -> dict:
    """Create an export. The browser then uploads its overlay frames and starts it."""
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "Choose a story first — there's nothing to export yet.")
        tl = timeline.build(SESSION.board, CLIPS, _track())
        track = _track() if req.music else None
        if req.frame not in (None, "tall", "wide"):
            raise HTTPException(400, "frame is tall or wide")
        try:
            pr = PROJECT["p"]
            title = (req.name or "").strip()[:80] or _export_title()
            if pr is not None and not versions.is_original(pr):
                title += " · " + versions.name_of(pr)      # two versions' files side by side in one folder
            if req.frame:
                title += " · " + ("vertical" if req.frame == "tall" else "wide")
            job = export.create(looks.camera(tl["items"], SESSION.board), dict(CLIPS), title or SESSION.board.get("name", ""),
                                track.path if track else None, _style(SESSION.board, for_export=True),
                                mix=SESSION.board.get("music"), joins=SESSION.board.get("joins"),
                                want=req.frame or _want(), sound=audiomix.strips_of(SESSION.board),
                                crop=bool(req.frame))
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return job.public()


def _job(jid: str) -> export.Job:
    job = export.JOBS.get(jid)
    if not job:
        raise HTTPException(404, "no such export")
    return job


@app.post("/api/export/{jid}/frames/{n}")
async def api_export_frame(jid: str, n: int, request: Request) -> dict:
    job = _job(jid)
    try:
        export.save_frame(job, n, await request.body())
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"ok": True}


class ExportStartReq(BaseModel):
    schedule: list[dict] = []
    moved: int = 0      # captions the browser moved off faces (a version in the other frame)
    # for the check of the finished file (shipcheck.py): what the browser drew
    # and where, what was switched off for this export, the safe area it used
    drawn: list[dict] = []
    left: dict = {}
    safe: dict | None = None


@app.post("/api/export/{jid}/start")
def api_export_start(jid: str, req: ExportStartReq) -> dict:
    job = _job(jid)
    if req.moved > 0 and job.stage == "waiting":
        job.notes.append(f"{req.moved} caption{'s' * (req.moved != 1)} moved so {'they don’t' if req.moved != 1 else 'it doesn’t'} "
                         "sit on anyone’s face in this frame.")
    shipcheck.expect(job, req.drawn, req.left, req.safe)
    try:
        export.start(job, req.schedule)
    except (ValueError, KeyError, TypeError) as e:
        raise HTTPException(400, str(e)) from e
    pub = job.public()
    _said("export_started", frame=_frame_word(pub.get("size")), music=bool(pub.get("music")), captions=bool(req.schedule),
          other_frame=bool(pub.get("alt")))
    return pub


class ShipCheckReq(BaseModel):
    after: str | None = None    # the export this one was made again for


@app.post("/api/export/{jid}/check")
def api_export_check(jid: str, req: ShipCheckReq) -> dict:
    """Check the file this export wrote (shipcheck.py): read once, held
    against what the export was meant to be. Starts in the background;
    the same call again, or the GET, says how far it is. Reports only."""
    job = _job(jid)
    if job.stage != "done" or not job.path:
        raise HTTPException(404, "not finished")
    return _ship_public(job, shipcheck.start(job, req.after))


@app.get("/api/export/{jid}/check")
def api_export_checked(jid: str) -> dict:
    job = _job(jid)
    c = shipcheck.CHECKS.get(jid)
    if c is None:
        raise HTTPException(404, "not checked yet")
    return _ship_public(job, c)


def _ship_public(job: export.Job, c: "shipcheck.Check") -> dict:
    """The check's state; once it has finished, also a `ship_check` event on
    the project (what fired, with its number, and what couldn't be checked:
    the record the limits will be calibrated from)."""
    pr = PROJECT["p"]
    if c.stage != "checking" and not c.logged and pr is not None:
        with LOCK:
            if not c.logged:
                c.logged = True
                n = next((k for k, e in enumerate(pr.exports) if e.get("job") == job.id), None)
                pr.events.append(shipcheck.event(job, c, n))
        _save()
    return c.public()


@app.get("/api/export/{jid}/faces")
def api_export_faces(jid: str) -> dict:
    """Where faces sit in a version's frame, for laying its captions out
    again off them; none for an export in the edit's own frame, whose
    captions are where the creator saw them in the preview."""
    job = _job(jid)
    if not job.alt:
        return {"faces": []}
    return {"faces": export.face_areas(job)}


@app.get("/api/export/{jid}")
def api_export_status(jid: str) -> dict:
    job = _job(jid)
    pub = job.public()
    # A finished export is part of the project's record: the dashboard and
    # the Export stage list it, and it is how "done" is known after a restart.
    pr = PROJECT["p"]
    if pub["stage"] == "done" and pr is not None and not any(e.get("job") == jid for e in pr.exports):
        live = [t for t in SESSION.turns if not t.undone]
        pr.exports.append({"job": jid, "file": pub["file"], "path": pub["path"], "at": time.time(),
                           "seconds": pub["total"], "size": pub["size"], "music": pub["music"],
                           # the hook's middle: the frame Home shows for it (recent.py)
                           "poster_t": next(iter(covers.candidates(job.items)), None),
                           "overlays": pub["overlays"], "bytes": os.path.getsize(pub["path"]) if pub["path"] and os.path.isfile(pub["path"]) else None,
                           # for launchlog.py: how it was made and what it cost
                           "elapsed": pub["elapsed"], "style": pub.get("style"), "alt": pub.get("alt", False),
                           # which version of the video this file is (versions.py), so what was posted
                           # and how it did can be tied to the edit that made it
                           "project": pr.id, "family": versions.family_of(pr), "version": versions.name_of(pr),
                           "rev": _version()["rev"],
                           "turns": len(live), "undone": sum(t.undone for t in SESSION.turns),
                           "chat_turns": sum(1 for t in live if t.kind == "chat" and t.ops),
                           "default_path": not any(t.kind == "chat" and t.ops for t in live)})
        # what this video's edits say, for the next one (habits.py)
        habits.record(pr, SESSION.turns, CATALOG["cat"])
        _said("export_finished", frame=_frame_word(pub.get("size")), seconds=pub["total"], elapsed=pub["elapsed"],
              megabytes=(pr.exports[-1].get("bytes") or 0) / 1e6, music=bool(pub["music"]))
        _save()
    if pub["stage"] == "error" and jid not in _EXPORT_FAILED:
        _EXPORT_FAILED.add(jid)
        if pr is not None:
            pr.events.append({"kind": "export_failed", "at": time.time(), "job": jid})
        _said("export_failed", stage="render")
    return pub


class VerdictReq(BaseModel):
    post: bool | None = None        # the old yes / no; `answer` says it with three
    answer: str | None = None       # yes (right now) | changes (with a few changes) | no (probably not)
    note: str = ""


POST_ANSWERS = ("yes", "changes", "no")


def _verdict_of(req: VerdictReq) -> dict:
    """One record for both places the question is asked. `post` stays what
    launchlog counts: True only for a plain yes, False only for a no."""
    answer = req.answer if req.answer in POST_ANSWERS else ("yes" if req.post else "no") if req.post is not None else None
    if answer is None:
        raise HTTPException(422, "answer is yes, changes or no")
    return {"post": True if answer == "yes" else False if answer == "no" else None, "answer": answer,
            "note": req.note.strip()[:500], "at": time.time()}


@app.post("/api/exports/{n}/verdict")
def api_export_verdict(n: int, req: VerdictReq) -> dict:
    """The one question after an export -- would you post this? -- kept on
    the export's record. It is the launch metric (launchlog.py): a
    completion is an export, a success is a yes."""
    pr = PROJECT["p"]
    if pr is None or not (0 <= n < len(pr.exports)):
        raise HTTPException(404, "no such export")
    v = _verdict_of(req)
    with LOCK:
        pr.exports[n]["verdict"] = v
        pr.events.append({"kind": "verdict", "at": v["at"], "export": n, "post": v["post"], "answer": v["answer"], "where": "export"})
        _said("post_verdict", answer=v["answer"], where="export", note=bool(v["note"]))
        return _session()


@app.post("/api/verdict")
def api_post_verdict(req: VerdictReq) -> dict:
    """The same question after watching, before any export: would you
    actually post this? Kept on the project with the state of the edit it
    was about; the words stay here, on the record (launchlog.py)."""
    pr = PROJECT["p"]
    if pr is None or SESSION.board is None:
        raise HTTPException(409, "Make a video first.")
    v = _verdict_of(req)
    with LOCK:
        pr.events.append({"kind": "verdict", "where": "preview", **v, "rev": _version()["rev"],
                          "seconds": round(sum(bd.seq_dur(e) for bt in SESSION.board["beats"] for e in bt["shots"]), 1)})
        _said("post_verdict", answer=v["answer"], where="preview", note=bool(v["note"]))
        return _session()


class SceneReq(BaseModel):
    word: str


@app.post("/api/scenes/{beat}/verdict")
def api_scene_verdict(beat: str, req: SceneReq) -> dict:
    """One word per scene after watching -- keep, cut, longer (vlog.py step
    8). Cut and longer are one undoable turn each, so habits.py hears them
    as removed / held; every word is kept on the project's record."""
    pr = PROJECT["p"]
    with LOCK:
        if SESSION.board is None:
            raise HTTPException(409, "Make a video first.")
        try:
            ops, text, rec = vlog.verdict_ops(SESSION.board, CATALOG["cat"], beat, req.word.strip().lower())
        except ValueError as e:
            raise HTTPException(400, str(e))
        if ops:
            SESSION.add({"kind": "direct", "text": text, "ops": ops, "reply": text + "."}, CATALOG["cat"], _make_proposals)
        if pr is not None:
            pr.events = [e for e in pr.events if not (e.get("kind") == "scene_verdict" and e.get("beat") == beat)]
            pr.events.append({**rec, "at": time.time()})
        return _session()


@app.get("/api/exports/{n}/file")
def api_export_saved_file(n: int) -> FileResponse:
    """A past export of the open project, by its index in the list."""
    pr = PROJECT["p"]
    if pr is None or n < 0 or n >= len(pr.exports):
        raise HTTPException(404)
    path = pr.exports[n].get("path")
    if not path or not os.path.isfile(path):
        raise HTTPException(404, "that file is no longer where it was saved")
    return FileResponse(path, media_type="video/mp4", filename=Path(path).name)


@app.post("/api/export/{jid}/cancel")
def api_export_cancel(jid: str) -> dict:
    job = _job(jid)
    job.cancel = True
    if job.stage == "waiting":
        job.stage = "cancelled"
    return job.public()


@app.get("/api/export/{jid}/file")
def api_export_file(jid: str) -> FileResponse:
    job = _job(jid)
    if job.stage != "done" or not job.path or not os.path.isfile(job.path):
        raise HTTPException(404, "not finished")
    return FileResponse(job.path, media_type="video/mp4", filename=Path(job.path).name)


@app.post("/api/export/{jid}/photos")
def api_export_photos(jid: str) -> dict:
    """Save to Photos (macOS): the file goes into the Photos library through
    AppleScript, where AirDrop and the phone find it. Elsewhere: 409 and why."""
    job = _job(jid)
    if job.stage != "done" or not job.path:
        raise HTTPException(404, "not finished")
    if sys.platform != "darwin":
        raise HTTPException(409, "Save to Photos needs a Mac; the file is in your exports folder.")
    script = f'tell application "Photos" to import POSIX file "{job.path}"'
    p = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        raise HTTPException(500, "Photos didn't take it: " + (p.stderr.strip()[-200:] or "unknown error"))
    _shared(jid, "photos")
    return {"ok": True}


@app.post("/api/export/{jid}/reveal")
def api_export_reveal(jid: str) -> Response:
    job = _job(jid)
    if job.stage != "done" or not job.path:
        raise HTTPException(404, "not finished")
    if sys.platform == "darwin":
        subprocess.Popen(["open", "-R", job.path])
        _shared(jid, "finder")
    return Response(status_code=204)


def _shared(jid: str, how: str) -> None:
    """A share is on the project's record (kind "share"), against the export
    it moved on, so launchlog.py counts shares next to "would you post this?"."""
    pr = PROJECT["p"]
    if pr is None:
        return
    with LOCK:
        n = next((k for k, e in enumerate(pr.exports) if e.get("job") == jid), None)
        pr.events.append({"kind": "share", "how": how, "export": n, "at": time.time()})
    _said("export_shared", how=how)
    _save()


@app.get("/api/export/{jid}/share")
def api_export_share(jid: str) -> dict:
    """Where this file can go next: one button per platform, each checked
    against the file's frame and length (share.py). Nothing is posted --
    a button copies the caption and opens the platform's own upload page."""
    job = _job(jid)
    if job.stage != "done" or not job.path:
        raise HTTPException(404, "not finished")
    w, h = (job.size or {}).get("w", 0), (job.size or {}).get("h", 0)
    rec = _export_rec(jid)
    platforms = share.targets(w, h, job.total)
    if job.music and (_music_public() or {}).get("yt_only"):
        platforms = share.youtube_only(platforms)
    return {"shape": share.shape(w, h), "seconds": round(job.total, 2), "platforms": platforms,
            "mac": sys.platform == "darwin",
            # words to post with it (postcopy.py) and the licence's credit, kept apart
            "post": _post_words(job), "credit": _credit(job),
            "covers": [{"t": t, "url": f"/api/export/{jid}/still/{int(round(t * 1000))}"} for t in covers.candidates(job.items)],
            # the same edit in the other frame, one click away
            "other": share.other_version(w, h, job.total, job.alt),
            "cover": _cover_public(jid, rec)}


def _export_rec(jid: str) -> dict | None:
    pr = PROJECT["p"]
    return next((e for e in pr.exports if e.get("job") == jid), None) if pr else None


def _is_short(job: export.Job) -> bool:
    w, h = (job.size or {}).get("w", 0), (job.size or {}).get("h", 0)
    return share.fit("youtube", w, h, job.total)["name"] == "YouTube Shorts"


def _post_words(job: export.Job) -> dict:
    with LOCK:
        ovs = overlays.resolve(SESSION.board)
    return postcopy.draft(job.items, job.clips, ovs, job.total, _is_short(job))


def _credit(job: export.Job) -> str | None:
    return (_music_public() or {}).get("credit") if job.music else None   # the licence asks for it


def _cover_public(jid: str, rec: dict | None) -> dict | None:
    c = (rec or {}).get("cover")
    if not c or not os.path.isfile(c.get("path") or ""):
        return None
    return {"t": c["t"], "file": Path(c["path"]).name, "url": f"/api/export/{jid}/cover?v={int(c['t'] * 1000)}"}


@app.get("/api/export/{jid}/still/{ms}")
def api_export_still(jid: str, ms: int) -> FileResponse:
    """A small frame of the exported file, for the cover picker."""
    job = _job(jid)
    if job.stage != "done" or not job.path or not 0 <= ms <= job.total * 1000:
        raise HTTPException(404)
    try:
        return FileResponse(covers.still(job.path, jid, ms / 1000), media_type="image/jpeg")
    except ValueError as e:
        raise HTTPException(500, str(e)) from e


class CoverReq(BaseModel):
    t: float


@app.post("/api/export/{jid}/cover")
def api_export_cover(jid: str, req: CoverReq) -> dict:
    """The creator's cover: that frame of the file, full size, saved beside
    it (covers.py) and kept on the export's record for YouTube."""
    job = _job(jid)
    if job.stage != "done" or not job.path:
        raise HTTPException(404, "not finished")
    if not 0 <= req.t <= job.total:
        raise HTTPException(400, "That moment isn't in the video.")
    try:
        dest = covers.save(job.path, jid, req.t)
    except (ValueError, OSError) as e:
        raise HTTPException(500, str(e)) from e
    rec = _export_rec(jid)
    if rec is not None:
        with LOCK:
            rec["cover"] = {"t": round(req.t, 3), "path": str(dest)}
    else:
        rec = {"cover": {"t": round(req.t, 3), "path": str(dest)}}
    return _cover_public(jid, rec)


@app.get("/api/export/{jid}/cover")
def api_export_cover_file(jid: str) -> FileResponse:
    c = (_export_rec(jid) or {}).get("cover")
    if not c or not os.path.isfile(c.get("path") or ""):
        raise HTTPException(404, "no cover chosen")
    return FileResponse(c["path"], media_type="image/jpeg", filename=Path(c["path"]).name)


class SharedReq(BaseModel):
    how: str


@app.post("/api/export/{jid}/shared")
def api_export_shared(jid: str, req: SharedReq) -> dict:
    """What the browser did with the file (download, the share sheet, a
    platform's page, the caption copied), for the record only."""
    job = _job(jid)
    if job.stage != "done" or not job.path:
        raise HTTPException(404, "not finished")
    if req.how not in share.HOWS or req.how in share.SERVER_HOWS:
        raise HTTPException(400, f"unknown share: {req.how}")
    _shared(jid, req.how)
    return {"ok": True}


# --------------------------------------------------------------------------
# posting to YouTube: the creator's own channel, one confirmed post at a time
# --------------------------------------------------------------------------

# Single-use codes from the confirm screen: code -> (export job, when).
# A post must carry one, so nothing reaches YouTube that the creator didn't
# see (title, channel, who can see it) and press Post on.
YT_CONFIRMS: dict[str, tuple[str, float]] = {}
YT_CONFIRM_S = 60 * 60


def _yt(fn, *a):
    try:
        return fn(*a)
    except youtube.YouTubeError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/youtube")
def api_youtube() -> dict:
    return youtube.status()


@app.post("/api/youtube/connect")
def api_youtube_connect() -> dict:
    """Google's sign-in page for the creator to open; the answer comes back
    to a one-time listener on this Mac (youtube.py)."""
    return {"url": _yt(youtube.connect)}


@app.post("/api/youtube/disconnect")
def api_youtube_disconnect() -> dict:
    youtube.disconnect()
    return youtube.status()


@app.post("/api/export/{jid}/youtube/prepare")
def api_youtube_prepare(jid: str) -> dict:
    """What the confirm screen shows -- the channel it would land on, the
    title and description to start from, whether it will be a Short -- and
    the single-use code its Post button carries."""
    job = _job(jid)
    if job.stage != "done" or not job.path:
        raise HTTPException(404, "not finished")
    if not youtube.status()["connected"]:
        raise HTTPException(409, "Connect your YouTube channel first.")
    ch = _yt(youtube.channel)
    if not ch:
        raise HTTPException(409, "This Google account has no YouTube channel yet. Make one on youtube.com, then connect again.")
    now = time.time()
    for k, (_, at) in list(YT_CONFIRMS.items()):
        if now - at > YT_CONFIRM_S:
            YT_CONFIRMS.pop(k, None)
    code = secrets.token_urlsafe(16)
    YT_CONFIRMS[code] = (jid, now)
    w, h = (job.size or {}).get("w", 0), (job.size or {}).get("h", 0)
    yt = _post_words(job)["youtube"]
    credit = _credit(job)
    clean = lambda x: x.replace("<", "").replace(">", "")  # noqa: E731 -- YouTube refuses both
    short = _is_short(job)
    cover = _cover_public(jid, _export_rec(jid))
    return {"confirm": code, "channel": ch, "title": clean(yt["title"])[:youtube.TITLE_MAX],
            "description": clean(yt["description"] + (f"\n\nMusic: {credit}" if credit else "")),
            "fit": share.fit("youtube", w, h, job.total), "seconds": round(job.total, 2), "file": Path(job.path).name,
            # the cover goes with the post (not for a Short: YouTube picks those in its app)
            "cover": {**cover, "sent": not short} if cover else None}


class YouTubePostReq(BaseModel):
    confirm: str
    title: str
    description: str = ""
    privacy: str
    made_for_kids: bool | None = None
    cover_t: float | None = None      # the cover the confirm screen showed; None = none


@app.post("/api/export/{jid}/youtube")
def api_youtube_post(jid: str, req: YouTubePostReq) -> dict:
    """Post this export to the creator's channel. Only with the code from
    this export's confirm screen, once."""
    job = _job(jid)
    if job.stage != "done" or not job.path:
        raise HTTPException(404, "not finished")
    held = YT_CONFIRMS.get(req.confirm)
    if not held or held[0] != jid or time.time() - held[1] > YT_CONFIRM_S:
        raise HTTPException(409, "Open the YouTube confirm screen for this video and press Post there.")
    try:
        meta = youtube.check_meta(req.title, req.description, req.privacy, req.made_for_kids)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    YT_CONFIRMS.pop(req.confirm, None)
    pr = PROJECT["p"]
    w, h = (job.size or {}).get("w", 0), (job.size or {}).get("h", 0)
    short = share.fit("youtube", w, h, job.total)["name"] == "YouTube Shorts"

    def landed(post: youtube.Post) -> None:
        # on the project's record: a share event, and the post on its export
        if pr is None or post.stage != "done":
            return
        with LOCK:
            n = next((k for k, e in enumerate(pr.exports) if e.get("job") == jid), None)
            rec = {"platform": "youtube", "video": post.video, "privacy": post.privacy, "asked": req.privacy,
                   "short": short, "cover": post.cover_state, "at": time.time()}
            pr.events.append({"kind": "share", "how": "youtube_post", "export": n, "at": rec["at"],
                              "video": post.video, "privacy": post.privacy})
            if n is not None:
                pr.exports[n].setdefault("posted", []).append(rec)
        if PROJECT["p"] is pr:
            _save()
        else:
            pj.save(pr)

    # only the cover the creator saw on the confirm screen goes with the post
    c = (_export_rec(jid) or {}).get("cover")
    if not c or req.cover_t is None or abs(c["t"] - req.cover_t) > 0.01:
        c = None
    post = _yt(youtube.start, job.path, meta, short, landed, c["path"] if c and os.path.isfile(c["path"]) else None)
    return post.public()


@app.get("/api/youtube/posts/{pid}")
def api_youtube_post_status(pid: str) -> dict:
    post = youtube.POSTS.get(pid)
    if not post:
        raise HTTPException(404, "no such post")
    return post.public()


@app.post("/api/youtube/posts/{pid}/stop")
def api_youtube_post_stop(pid: str) -> dict:
    """Stop between chunks; an upload that never finishes leaves nothing on YouTube."""
    post = youtube.POSTS.get(pid)
    if not post:
        raise HTTPException(404, "no such post")
    if post.stage == "uploading":
        post.stop = True
    return post.public()


# --------------------------------------------------------------------------
# music: tracks from the creator's own folder that fit the storyboard's shape
# --------------------------------------------------------------------------

class MusicFolderReq(BaseModel):
    folder: str | None


@app.post("/api/music/folder")
def api_music_folder(req: MusicFolderReq) -> dict:
    try:
        return musiclib.set_folder(req.folder)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


class MusicUseReq(BaseModel):
    track_id: str | None


@app.post("/api/music/use")
def api_music_use(req: MusicUseReq) -> dict:
    """Put a track under the edit -- its beat grid becomes snap targets."""
    try:
        musiclib.use(req.track_id)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    with LOCK:
        if SESSION.board is not None:
            # On the board, so it's in the log: undoable, and a Remix's own
            # mix (in-point, levels) is replaced rather than silently kept.
            t = musiclib.current()
            SESSION.add({"kind": "direct", "text": f"Music: {t.title}" if t else "No music",
                         "ops": [{"op": "set_music", "track": req.track_id}]}, CATALOG["cat"], _make_proposals)
        return _session()


@app.get("/api/music/suggest")
def api_music_suggest() -> dict:
    with LOCK:
        return musiclib.suggest(SESSION.board, CATALOG["cat"])


@app.get("/api/music/audio/{track_id}")
def api_music_audio(track_id: str) -> FileResponse:
    p = musiclib.path_for(track_id)  # only known tracks: the chosen folder, or VibeCut's own music cache
    if not p:
        raise HTTPException(404)
    return FileResponse(p)


# --------------------------------------------------------------------------
# songs to swap between, transition sounds, a trending sound (songs.py,
# sfx.py, trend.py; the user, 2026-10-24)
# --------------------------------------------------------------------------

SONGS: dict = {"list": [], "remake": None, "make_turn": None, "look": None, "fmt": None, "extra": [],
               "project": None, "job": None, "why": None, "trend": None}
SONG_TEXT = "Song: "


def _songs_set(mx: dict | None, remake: dict | None, make_turn: int | None, look: str | None, fmt: str | None,
               extra: list[dict] | None = None) -> None:
    """Keep the ranked songs a Make or the bed found, best first."""
    lst = ([mx] + list(mx.get("others") or [])) if mx else []
    for x in lst:
        if not any(t.id == x["track"].id for t in musiclib.STATE["tracks"]):
            musiclib.STATE["tracks"].append(x["track"])     # so the panel can play it (/api/music/audio)
    SONGS.update(list=lst, remake=remake, make_turn=make_turn, look=look, fmt=fmt, extra=list(extra or []),
                 project=getattr(PROJECT["p"], "id", None), why=None)


def _fmt_now() -> str:
    pr = PROJECT["p"]
    return (((pr.brief or {}).get("style") or {}).get("format") if pr else None) or SONGS.get("fmt") or "tall"


def _made_untouched() -> bool:
    """The video is as Make left it: since its turn only the app's own turns
    (a profile's redress, the vlog's nudge, earlier song swaps)."""
    mt = SONGS.get("make_turn")
    if mt is None or not SESSION.board or SESSION.board.get("option") != "made":
        return False
    make_turn = next((t for t in SESSION.turns if t.id == mt), None)
    if make_turn is None or make_turn.undone:
        return False
    return all(t.undone or not t.ops or t.text in REDRESS or t.text in ("Smoother cuts", agent.TEXT) or t.text.startswith(SONG_TEXT)
               for t in SESSION.turns if t.id > mt)


def _vlog_board() -> bool:
    """A made vlog: its cuts follow the action, so a new song only moves the music."""
    b = SESSION.board or {}
    fp = (SONGS.get("remake") or {}).get("fp") or {}
    return b.get("option") == "made" and _fmt_now() != "short" and not fp.get("refs_used")


def _rank_now() -> None:
    """Rank songs for the board as it is (no Make or bed result to read from)."""
    b = copy.deepcopy(SESSION.board)
    pr = PROJECT["p"]
    pace = ((pr.brief or {}).get("style") or {}).get("pace") if pr else None
    own = musiclib.STATE["tracks"] if musiclib.STATE["status"] == "ready" else None
    need_s = timeline.build(b, CLIPS, None)["total"]
    cat, look = CATALOG["cat"], b.get("look")

    def run() -> None:
        try:
            fp = bed.fingerprint(b, cat, pace)
            pool, source = bed.candidates(fp["pace"], own)
            mx = bed.pick(fp, pool, need_s, look)
            with LOCK:
                _songs_set(mx, SONGS.get("remake"), SONGS.get("make_turn"), look, SONGS.get("fmt"), SONGS.get("extra"))
                SONGS["why"] = None if mx else f"None of the {len(pool)} songs fits this edit's length with a steady beat."
        except Exception as e:  # noqa: BLE001 -- the panel says so
            SONGS["why"] = f"Couldn't look for songs: {str(e)[:160]}"
        finally:
            SONGS["job"] = None

    SONGS["job"] = "looking"
    threading.Thread(target=run, daemon=True).start()


@app.get("/api/music/options")
def api_music_options() -> dict:
    """The songs that fit this edit, best first, to listen to and swap; the
    one under the video marked. Looked for in the background when there's
    no list for this video yet."""
    with LOCK:
        if not SESSION.board:
            return {"status": "none", "songs": []}
        cur = ((SESSION.board.get("music") or {}).get("track"))
        mine = SONGS.get("project") == getattr(PROJECT["p"], "id", None)
        if (not SONGS["list"] or not mine) and SONGS.get("job") is None and SESSION.board.get("music") is not None:
            SONGS["list"] = []
            _rank_now()
        taste = songs.load()
        return {"status": "looking" if SONGS.get("job") else "ready" if SONGS["list"] else "none",
                "songs": [songs.public(x, SONGS.get("look"), cur, taste) for x in SONGS["list"]] if mine or SONGS["list"] else [],
                "why": SONGS.get("why"), "rebuilds": _made_untouched() and not _vlog_board(),
                "sfx": len((SESSION.board.get("music") or {}).get("sfx") or []),
                "sounds": sfxpack_public(), "trend": SONGS.get("trend"),
                "can_link": bool(trend.ytdlp()),
                # a song dropped in from YouTube's Audio Library (ytlib.py)
                "library": ytlib.public()}


def sfxpack_public() -> list[dict]:
    from cutgrammar import sfxpack
    return sfxpack.public()


def _swap_ops(mx: dict, guide: bool = False) -> tuple[list[dict], str]:
    """The ops that put `mx` under the video, and what changed. Untouched
    since Make and not a vlog: the video is made again on the new song's
    beat (the same moments, the same changes the taste model kept). A made
    vlog: only the music moves (its cuts follow the action). Otherwise: the
    cuts move onto the new beat, as the Music switch does."""
    b = SESSION.board
    cur = dict(b.get("music") or {})
    fmt = _fmt_now()
    rk = SONGS.get("remake")
    # with a scene locked the video is never made again for a song: the cuts outside it move onto the beat
    if rk and _made_untouched() and not bd.locked(b) and not _vlog_board() and mx.get("drop") is not None:
        from . import tastepick
        made = tastepick.build(rk.get("chosen") or [{"name": "today"}], rk["raw"], rk["clips"], rk["fp"], mx, fmt,
                               rk["look"], rk["about"], rk["talking"], rk.get("lines"))
        if made is not None:
            plan, vmx, ops = made
            if cur.get("sfx") and not guide:
                make.with_sounds(ops, rk["clips"], vmx, fmt, rk["fp"])
            if guide:
                for op in ops:
                    if op.get("op") == "set_music":
                        op["guide"], op["sfx"] = True, []
            return ops + copy.deepcopy(SONGS.get("extra") or []), "made again on its beat"
    if _vlog_board():
        op = {"op": "set_music", **{k: v for k, v in cur.items() if k in bd.MUSIC_KEYS and k != "grid"}, "track": mx["track"].id,
              "in": mx["in"]}
        if remix.grid_of(mx):
            op["grid"] = remix.grid_of(mx)
        if guide:
            op["guide"], op["sfx"] = True, []
        else:
            op.pop("guide", None)
        return [op], "the cuts stay where they are"
    talking = tempo.talking(list(CLIPS.values()), _pool())
    ops, _rep = bed.ops(copy.deepcopy(b), CATALOG["cat"], mx, talking)
    for op in ops:
        if op.get("op") == "set_music":
            for k in ("gain", "original", "level"):
                if k in cur:
                    op[k] = cur[k]
            if guide:
                op["guide"], op["sfx"] = True, []
    if not guide and cur.get("sfx"):
        trial = copy.deepcopy(b)
        for op in ops:
            trial, _ = bd.apply(trial, op, CATALOG["cat"], None, new_id=lambda: "trial")
        m = next(op for op in ops if op.get("op") == "set_music")
        m["sfx"] = sfx.place(trial, CLIPS, mx, False)
    return ops, "the cuts moved onto its beat"


class SwapReq(BaseModel):
    track_id: str


@app.post("/api/music/swap")
def api_music_swap(req: SwapReq) -> dict:
    """Put another of the suggested songs under the video, as one undoable
    turn; the pick teaches the music taste (songs.remember)."""
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "Choose a story first.")
        mx = next((x for x in SONGS["list"] if x["track"].id == req.track_id), None)
        if mx is None:
            raise HTTPException(404, "That song isn't one of the suggestions any more — look again.")
        before = _track()
        ops, how = _swap_ops(mx)
        musiclib.use(mx["track"].id)
        t = mx["track"]
        SESSION.add({"kind": "direct", "text": SONG_TEXT + t.title, "ops": ops,
                     "reply": f"Now playing {t.title} ({round(mx['bpm'])} BPM): {how}."
                              + (f" Undo brings back {before.title}." if before else "")},
                    CATALOG["cat"], _make_proposals)
        if ops and ops[0].get("op") == "choose_option":
            PREFER["deck"] = None          # the cards were cut on the old song
        songs.remember(t, [x["track"] for x in SONGS["list"]])
        try:      # the creator's own layer of the song chooser learns from the swap (taste.musicfit)
            from taste import musicfit
            musicfit.learn_pick(mx.get("footage"), t, [x["track"] for x in SONGS["list"]])
        except Exception:  # noqa: BLE001 -- a lesson missed is not a swap failed
            pass
        if PROJECT["p"] is not None:
            PROJECT["p"].events.append({"kind": "song_swap", "at": time.time(), "to": t.id,
                                        "from": before.id if before else None, "rank": SONGS["list"].index(mx),
                                        "of": len(SONGS["list"]), "remade": how.startswith("made")})
        return _session()


@app.post("/api/music/library")
async def api_music_library(request: Request) -> dict:
    """A song the creator downloaded from YouTube's Audio Library, dropped
    in (ytlib.py): kept under the cache with the licence they named, read
    like any track, and put under the video as one undoable turn -- the
    cuts onto its beat when it has one and is long enough, else as it is.
    Headers: x-relpath (the file's name), x-title, x-creator, x-licence
    (standard | cc-by). Nothing is fetched from YouTube."""
    name = Path(unquote(request.headers.get("x-relpath", ""))).name or "song.mp3"
    title = unquote(request.headers.get("x-title", "")).strip()
    creator = unquote(request.headers.get("x-creator", "")).strip()
    licence = request.headers.get("x-licence", "standard").strip().lower()
    if not title:
        title, guess = ytlib.parse_name(name)
        creator = creator or guess
    data = await request.body()
    try:
        path, rec = ytlib.save(data, name, title, creator, licence)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    loop = asyncio.get_running_loop()
    try:
        t = await loop.run_in_executor(None, mu.analyse, str(path))
    except Exception as e:  # noqa: BLE001 -- not a sound file ffmpeg can read
        raise HTTPException(400, f"Couldn't read that file as a song: {str(e)[:120]}") from e
    ytlib.dress(t, rec)
    with LOCK:
        b = SESSION.board
        if not b:
            raise HTTPException(409, "Choose a story first.")
        if not any(x.id == t.id for x in musiclib.STATE["tracks"]):
            musiclib.STATE["tracks"].append(t)
        pr = PROJECT["p"]
        pace = ((pr.brief or {}).get("style") or {}).get("pace") if pr else None
        need_s = timeline.build(b, CLIPS, None)["total"]
        fp = bed.fingerprint(copy.deepcopy(b), CATALOG["cat"], pace)
        ranked = remix.rank_from([t], fp, need_s + 4.0, fp["hook_s"], 1)
        before = _track()
        cur = dict(b.get("music") or {})
        if ranked:
            mx = ranked[0]
            ops, how = _swap_ops(mx)
        else:
            # too short for the edit, or no steady beat: under the video as it is, from its start
            mx = {"track": t, "in": 0.0, "drop": None, "bpm": float(t.bpm or 0), "period": 60.0 / float(t.bpm) if t.bpm else 0.0,
                  "score": 0.0, "credit": _credit_line(rec)}
            op = {"op": "set_music", **{k: v for k, v in cur.items() if k in bd.MUSIC_KEYS and k not in ("guide", "grid")},
                  "track": t.id, "in": 0.0}
            if "gain" not in op:
                op.update(gain=bed.MUSIC_GAIN, original=1.0, fade_out=bed.FADE_OUT_S, level=True, sfx=[])
            ops, how = [op], ("it's shorter than the video, so it plays from its start and ends before the video does"
                              if t.duration < need_s + 8 else "no steady beat was found, so the cuts stay where they are")
        mx["credit"] = _credit_line(rec)
        musiclib.use(t.id)
        SONGS["list"] = [mx] + [x for x in SONGS["list"] if x["track"].id != t.id]
        SONGS["project"] = getattr(pr, "id", None)
        where = "YouTube's Audio Library"
        reply = f"Now playing {t.title}, from {where}: {how}."
        reply += (" Its licence covers YouTube only; the Share box says so for TikTok and Instagram."
                  if rec.get("yt_only") else " A Creative Commons song: its credit line is added to the words you post with.")
        if before:
            reply += f" Undo brings back {before.title}."
        SESSION.add({"kind": "direct", "text": SONG_TEXT + t.title, "ops": ops, "reply": reply}, CATALOG["cat"], _make_proposals)
        if ops and ops[0].get("op") == "choose_option":
            PREFER["deck"] = None
        if pr is not None:
            pr.events.append({"kind": "song_swap", "at": time.time(), "to": t.id, "from": before.id if before else None,
                              "rank": 0, "of": 1, "remade": how.startswith("made"), "how": "library",
                              "licence": licence})
        return _session()


class SfxReq(BaseModel):
    on: bool


@app.post("/api/sfx")
def api_sfx(req: SfxReq) -> dict:
    """Transition sounds on or off (sfx.py), as one undoable turn; remembered
    for the next video."""
    with LOCK:
        b = SESSION.board
        if not b or not (b.get("music") or {}).get("track"):
            raise HTTPException(409, "Transition sounds ride on the music — put a song under the video first.")
        cur = dict(b["music"])
        if cur.get("guide") and req.on:
            raise HTTPException(409, "With a trending sound the file goes out without music, so there are no transition sounds.")
        defaults.note(sfx="on" if req.on else "off")
        mx = next((x for x in SONGS["list"] if x["track"].id == cur["track"]), None)
        items = sfx.place(b, CLIPS, mx, _vlog_board()) if req.on else []
        op = {"op": "set_music", **{k: v for k, v in cur.items() if k in bd.MUSIC_KEYS}, "sfx": items}
        SESSION.add({"kind": "direct", "text": "Transition sounds" if req.on else "No transition sounds", "ops": [op],
                     "reply": sfx.say(items) if req.on else "Transition sounds off. Undo puts them back."},
                    CATALOG["cat"], _make_proposals)
        return _session()


class TrendReq(BaseModel):
    source: str


@app.post("/api/music/trend")
def api_music_trend(req: TrendReq) -> dict:
    """Cut to a trending sound (trend.py): read it, then fit the video to it
    as one undoable turn. The sound plays in the preview to cut by; the
    export goes out without it, saying which sound to add in the app."""
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "Choose a story first.")
        need_s = timeline.build(SESSION.board, CLIPS, None)["total"]
        pid = getattr(PROJECT["p"], "id", None)

    def on_done(job: trend.Job) -> None:
        with LOCK:
            SONGS["trend"] = job.public()
            if job.stage != "done" or job.track is None or getattr(PROJECT["p"], "id", None) != pid or not SESSION.board:
                return
            t = job.track
            if not any(x.id == t.id for x in musiclib.STATE["tracks"]):
                musiclib.STATE["tracks"].append(t)
            items = SESSION.board.get("beats", [])
            hook_s = bd.opening_s(SESSION.board) or 2.0      # a teaser, else the first shot
            fp = bed.fingerprint(copy.deepcopy(SESSION.board), CATALOG["cat"], None)
            fp = {**fp, "bpm": (float(t.bpm) * 0.8, float(t.bpm) * 1.25)}
            got = remix.rank_from([t], fp, min(need_s, max(4.0, t.duration - 9.0)), hook_s, 1)
            if got:
                mx = got[0]
            else:
                bpm = float(t.bpm)
                mx = {"track": t, "in": 0.0, "drop": None, "bpm": bpm, "period": 60.0 / bpm, "score": 0.0, "credit": None}
            ops, how = _swap_ops(mx, guide=True)
            musiclib.use(t.id)
            short = t.duration < need_s - 1
            SESSION.add({"kind": "direct", "text": SONG_TEXT + t.title, "ops": ops,
                         "reply": f"Cut to {t.title} ({round(mx['bpm'])} BPM): {how}. It plays here so you can cut by ear; "
                                  f"the export goes out without it — add it in TikTok or Instagram when you post, starting at "
                                  f"{int(mx['in']) // 60}:{int(mx['in']) % 60:02d}."
                                  + (f" The sound is {t.duration:.0f} s and the video {need_s:.0f} s." if short else "")},
                        CATALOG["cat"], _make_proposals)
            if PROJECT["p"] is not None:
                PROJECT["p"].events.append({"kind": "trend_sound", "at": time.time(), "bpm": round(mx["bpm"]),
                                            "source": "link" if trend.is_url(req.source) else "file"})
        _save()

    try:
        job = trend.start(req.source, on_done)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    SONGS["trend"] = job.public()
    return job.public()


@app.get("/api/music/trend/{jid}")
def api_music_trend_job(jid: str) -> dict:
    job = trend.JOBS.get(jid)
    if job is None:
        raise HTTPException(404)
    return {**job.public(), "session": _session() if job.stage in ("done", "error") else None}


# --------------------------------------------------------------------------
# borrow a feeling: learn a reference video's style, apply it as one turn
# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# remix: reference reels + the shelf -> one finished short, then the board
# --------------------------------------------------------------------------

class RemixReq(BaseModel):
    refs: list[str]                 # links, or paths on this Mac
    title: str | None = None
    sub: str | None = None
    length: float | None = None
    name: str | None = None


@app.post("/api/remix")
def api_remix_start(req: RemixReq) -> dict:
    with LOCK:
        if not CLIPS:
            raise HTTPException(409, "Drop your clips in first — the remix is made from them.")
        refs = [hosted.source(r, "That reel") for r in req.refs if r.strip()]
        if not refs:
            raise HTTPException(400, "Paste at least one reference link.")
        clips = dict(CLIPS)
        cut_now = cut.for_story(PLAN["plan"]) if PLAN["plan"] else None

    def on_done(job: remix.Job) -> None:
        # the finished remix becomes the working storyboard, one undoable turn,
        # and its track joins the music list so the timeline knows the beat
        with LOCK:
            r = job.result or {}
            if not r:
                return
            mx = r.get("music")
            if mx and not any(t.id == mx["track"].id for t in musiclib.STATE["tracks"]):
                musiclib.STATE["tracks"].append(mx["track"])
            if mx:
                musiclib.use(mx["track"].id)
            # From the home page (the front door, plan step 4) the remix *is*
            # the edit: "Make it" was the creator's decision on the footage, so
            # the gate is passed in their name, and the brief is the reels'
            # own frame and length so the stage reads "story" and the export
            # matches the file they just watched.
            if WORKFLOW.state == GATE:
                WORKFLOW.approve("user", f"remix made from {len(job.refs)} reference(s)")
            pr = PROJECT["p"]
            fp = r.get("fingerprint") or {}
            if pr is not None and not pr.brief:
                pr.brief = {"message": f"A short in the style of {len(job.refs)} reel{'s' * (len(job.refs) != 1)}",
                            "style": {"format": "short" if fp.get("vertical", True) else "wide",
                                      "seconds": float(fp.get("duration") or 30.0), "captions": "none"},
                            "said": f"Remix · {remix.describe(fp)}" if fp else "Remix", "at": time.time()}
            SESSION.add({"kind": "direct", "text": f"Remix in the style of {len(job.refs)} reference(s)",
                         "ops": remix.session_ops(r),
                         "reply": f"{r['plan'].duration:.0f} s, {len(r['plan'].picks)} shots" if r.get("plan") else ""},
                        CATALOG["cat"], _make_proposals)
        _save()

    job = remix.start(refs, clips, cut_now, req.model_dump(), on_done)
    return job.public()


def _remix_job(jid: str) -> remix.Job:
    job = remix.JOBS.get(jid)
    if not job:
        raise HTTPException(404, "no such remix")
    return job


@app.get("/api/remix/{jid}")
def api_remix_status(jid: str) -> dict:
    return _remix_job(jid).public()


@app.get("/api/remix/{jid}/file")
def api_remix_file(jid: str) -> FileResponse:
    job = _remix_job(jid)
    if not job.result or not job.result.get("path"):
        raise HTTPException(409, "not finished yet")
    return FileResponse(job.result["path"], media_type="video/mp4", filename=Path(job.result["path"]).name)


@app.get("/api/remix/{jid}/credits")
def api_remix_credits(jid: str) -> FileResponse:
    job = _remix_job(jid)
    if not job.result or not job.result.get("credits"):
        raise HTTPException(409, "not finished yet")
    return FileResponse(job.result["credits"], media_type="text/plain", filename=Path(job.result["credits"]).name)


# --------------------------------------------------------------------------
# templates: a video followed shot for shot with the creator's clips (templates.py)
# --------------------------------------------------------------------------

@app.get("/api/templates")
def api_templates() -> list[dict]:
    return [tpl.public(r) for r in tpl.all_templates()]


class TemplateLearnReq(BaseModel):
    source: str                 # a video on this Mac (a path, or from /api/upload)
    name: str
    allowed: bool = False       # the creator says its song may be used in their videos


@app.post("/api/templates/learn")
def api_template_learn(req: TemplateLearnReq) -> dict:
    src = hosted.own(os.path.expanduser(req.source.strip()), "That video")
    if not os.path.isfile(src):
        raise HTTPException(400, "Can't find that video on this Mac.")
    if not req.name.strip():
        raise HTTPException(400, "Give the template a name.")
    try:
        return tpl.public(tpl.learn(src, req.name.strip(), req.allowed))
    except subprocess.CalledProcessError:
        raise HTTPException(400, "Couldn't read that video.")


@app.post("/api/templates/{tid}/make")
def api_template_make(tid: str) -> dict:
    with LOCK:
        if not CLIPS:
            raise HTTPException(409, "Drop your clips in first — the template is filled with them.")
        clips = dict(CLIPS)
        pr = PROJECT["p"]
        name = pr.name if pr is not None else "VibeCut"

    def on_done(job: tpl.Job) -> None:
        # the finished video is one of the project's exports: Home shows it, Share takes it
        r = job.result or {}
        with LOCK:
            p = PROJECT["p"]
            if p is not None and r.get("path"):
                p.exports.append({"job": job.id, "file": Path(r["path"]).name, "path": r["path"], "at": time.time(),
                                  "seconds": r["seconds"], "size": r["size"], "music": r["song"],
                                  "poster_t": r["seconds"] / 2, "template": r.get("template"), "default_path": True})
        _save()

    try:
        job = tpl.start(tid, clips, name, on_done)
    except ValueError as e:
        raise HTTPException(404 if "no such" in str(e) else 409, str(e))
    return job.public()


def _template_job(jid: str) -> tpl.Job:
    job = tpl.JOBS.get(jid)
    if not job:
        raise HTTPException(404, "no such template video")
    return job


@app.get("/api/templates/jobs/{jid}")
def api_template_job(jid: str) -> dict:
    return _template_job(jid).public()


@app.get("/api/templates/jobs/{jid}/file")
def api_template_file(jid: str) -> FileResponse:
    job = _template_job(jid)
    if not job.result or not job.result.get("path"):
        raise HTTPException(409, "not finished yet")
    return FileResponse(job.result["path"], media_type="video/mp4", filename=Path(job.result["path"]).name)


class RefReq(BaseModel):
    source: str             # a path on this Mac (from /api/locate or /api/upload), or a link


@app.post("/api/references")
def api_ref_start(req: RefReq) -> dict:
    try:
        return reference.start(req.source).public()
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@app.get("/api/references")
def api_ref_library() -> dict:
    return {"references": reference.library(), "links": reference.ytdlp() is not None}


@app.get("/api/references/jobs/{jid}")
def api_ref_job(jid: str) -> dict:
    job = reference.JOBS.get(jid)
    if not job:
        raise HTTPException(404, "no such job")
    return job.public()


def _grid() -> dict | None:
    return timeline.build(SESSION.board, CLIPS, _track()).get("grid")


@app.get("/api/references/{rid}")
def api_ref_card(rid: str) -> dict:
    with LOCK:
        b = SESSION.board
        landscape = None
        if b:
            fr = export.frame_size(timeline.layout(b), CLIPS, _want())
            landscape = fr["w"] > fr["h"]
        try:
            out = reference.card(rid, _grid(), landscape)
        except ValueError as e:
            raise HTTPException(404, str(e)) from e
        out["music"] = reference.music_matches(rid, musiclib.STATE["tracks"])
        out["music_folder"] = musiclib.STATE["status"] == "ready"
        out["has_story"] = b is not None
        return out


class LookReq(BaseModel):
    strength: str = "full"


@app.post("/api/references/{rid}/look")
def api_ref_look(rid: str, req: LookReq) -> dict:
    """Fit the look to the shots in this story; before/after stills to judge it by."""
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "Choose a story first — the look is fitted to its shots.")
        try:
            return reference.fit_look(rid, SESSION.board, CATALOG["cat"], req.strength)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e


class RefApplyReq(BaseModel):
    traits: list[str]
    strength: str = "full"


@app.post("/api/references/{rid}/apply")
def api_ref_apply(rid: str, req: RefApplyReq) -> dict:
    """One direct turn: the diff says what changed, Undo takes all of it back."""
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "Choose a story first — a style is applied to an edit.")
        try:
            look = reference.fit_look(rid, SESSION.board, CATALOG["cat"], req.strength) if "look" in req.traits else None
            op = reference.make_op(rid, req.traits, _grid(), look)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        t = SESSION.add({"kind": "direct", "text": f"Borrow the feel of “{op['name']}”", "ops": [op]},
                        CATALOG["cat"], _make_proposals)
        if t.skipped:
            SESSION.turns.remove(t)
            SESSION.replay(CATALOG["cat"], _make_proposals)
            raise HTTPException(400, t.skipped[0])
        return _session()


@app.get("/api/techniques")
def api_techniques() -> dict:
    """The technique library: what each is for, where editors use it, and
    whether VibeCut can do it, comes close, or can't (techniques.py)."""
    ctx = techniques.contexts()
    return {"groups": techniques.GROUPS,
            "techniques": [{**techniques.capability(t), "where": (ctx.get(t) or {}).get("words"),
                            "seen_in": (ctx.get(t) or {}).get("share")} for t in techniques.LIBRARY]}


def _ref_techniques(rid: str, only: list[str] | None = None) -> dict:
    got = techniques.of_reel(rid)
    if got["state"] != "read":
        return {**got, "rows": [], "ops": []}
    b = SESSION.board
    if not b:
        ctx = techniques.contexts()
        rows = [{**techniques.capability(f["id"]), "note": f["note"], "n": f["n"], "at": f["at"][:12], "sure": f["sure"],
                 "agree": f["agree"], "where": (ctx.get(f["id"]) or {}).get("words"), "yours": None, "places": [],
                 "why": "Make a video first; then this shows where it would go in it.", "can_place": False} for f in got["found"]]
        return {**got, "rows": rows, "ops": [], "has_story": False}
    out = techniques.carry(got["found"], b, CLIPS, CATALOG["cat"], _want() or "wide", only)
    return {**got, **out, "has_story": True}


@app.get("/api/references/{rid}/techniques")
def api_ref_techniques(rid: str) -> dict:
    """How this reel is cut: the techniques read from it, each with where
    it shows, whether VibeCut can do it, and where it would go in the open
    edit. Free; nothing is applied."""
    with LOCK:
        try:
            out = _ref_techniques(rid)
        except ValueError as e:
            raise HTTPException(404, str(e)) from e
        out.pop("ops", None)
        return out


@app.post("/api/references/{rid}/techniques/read")
def api_ref_techniques_read(rid: str) -> dict:
    """Read a reel learnt before techniques were read (in the background)."""
    try:
        return techniques.start_reading(rid)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/references/{rid}/video")
def api_ref_video(rid: str) -> FileResponse:
    """The reel itself, to play a moment of it beside what was read there.
    Shown to its creator only; nothing of it ever goes into a video."""
    try:
        r = reference.load(rid)
    except ValueError:
        r = None
    path = (r or {}).get("path")
    if not path or not os.path.isfile(path):
        raise HTTPException(404, "the reel's file isn't on this computer any more")
    return FileResponse(path)


class TechApplyReq(BaseModel):
    ids: list[str]


@app.post("/api/references/{rid}/techniques/apply")
def api_ref_techniques_apply(rid: str, req: TechApplyReq) -> dict:
    """Carry the picked techniques over to the open edit: one turn, one Undo.
    The places are chosen from her own shots, never from the reel's."""
    with LOCK:
        if not SESSION.board:
            raise HTTPException(409, "Make a video first — a technique is put on an edit.")
        r = reference.load(rid)
        if not r:
            raise HTTPException(404, "no such reference")
        unknown = [t for t in req.ids if t not in techniques.LIBRARY]
        if unknown:
            raise HTTPException(400, f"not a technique: {unknown[0]}")
        out = _ref_techniques(rid, req.ids)
        if out.get("state") != "read":
            raise HTTPException(409, "This reel's cutting hasn't been read yet.")
        if not out["ops"]:
            why = next((x["why"] for x in out["rows"] if x["id"] in req.ids and x.get("why")), None)
            if why is None:
                # asked for by name, though the reel wasn't read as using it
                lib = techniques.LIBRARY[req.ids[0]]
                why = (f"VibeCut can't do this yet: it needs {lib['missing']}." if lib["does"] == techniques.CANNOT
                       else "This reel wasn't read as using that, so there is nothing to carry over.")
            raise HTTPException(409, why)
        used = [x for x in out["rows"] if x["id"] in req.ids and x["can_place"]]
        names = ", ".join(x["name"].lower() for x in used)
        reply = "From “" + r["title"] + "”: " + "; ".join(
            f"{x['name'].lower()} at {len(x['places'])} place{'s' * (len(x['places']) != 1)}" for x in used) + "."
        t = SESSION.add({"kind": "direct", "text": f"Cut it like “{r['title']}”: {names}", "ops": out["ops"], "reply": reply},
                        CATALOG["cat"], _make_proposals)
        if t.skipped and len(t.skipped) >= len(out["ops"]):
            SESSION.turns.remove(t)
            SESSION.replay(CATALOG["cat"], _make_proposals)
            raise HTTPException(400, t.skipped[0])
        return _session()


@app.delete("/api/references/{rid}")
def api_ref_forget(rid: str) -> dict:
    try:
        reference.forget(rid)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    return api_ref_library()


@app.get("/api/references/{rid}/files/{name}")
def api_ref_file(rid: str, name: str) -> FileResponse:
    try:
        p = reference.file_path(rid, name)
    except ValueError:
        p = None
    if not p:
        raise HTTPException(404)
    return FileResponse(p, media_type="image/jpeg")


# --------------------------------------------------------------------------
# local media -- only files that are in the index, nothing else on disk
# --------------------------------------------------------------------------

@app.get("/api/video/{clip_id}")
def api_video(clip_id: str) -> FileResponse:
    c = CLIPS.get(clip_id)
    if not c:
        raise HTTPException(404)
    # Chrome plays HEVC/H.264 .mov happily when told it's mp4.
    return FileResponse(c["path"], media_type="video/mp4")


@app.get("/api/reversed/{clip_id}")
def api_reversed(clip_id: str, a: float, b: float) -> FileResponse:
    """A reversed shot for the player: browsers can't play backwards, so it
    gets a small copy of the span made backwards (reverse.py, as export)."""
    c = CLIPS.get(clip_id)
    if not c or not 0 <= a < b or b - a > 600:
        raise HTTPException(404)
    try:
        p = reverse.reversed_span(c["path"], a, b)
    except (subprocess.CalledProcessError, ValueError, OSError) as e:
        raise HTTPException(500, f"couldn't play that shot backwards: {e}") from e
    return FileResponse(p, media_type="video/mp4",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})


@app.get("/api/steady/{clip_id}")
def api_steady(clip_id: str, a: float, b: float, s: float, rev: int = 0) -> FileResponse:
    """A shot held steady for the player (stable.py, as export): a small copy
    of the span with footage past both ends, or, backwards, just the span.
    The first ask makes it, so the picture waits a moment the first time."""
    from . import stable
    c = CLIPS.get(clip_id)
    if not c or not 0 <= a < b or b - a > 600 or not 0 < s <= 1:
        raise HTTPException(404)
    try:
        p = (stable.steady_reversed(c["path"], a, b, s) if rev else stable.steady_span(c["path"], a, b, s)[1])
    except (subprocess.CalledProcessError, ValueError, OSError) as e:
        raise HTTPException(500, f"couldn't steady that shot: {e}") from e
    return FileResponse(p, media_type="video/mp4",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})


@app.get("/api/thumbs/{clip_id}/{name}")
def api_thumb(clip_id: str, name: str) -> FileResponse:
    # Any indexed clip, not only the open video's: Home's cards show other videos' shots.
    if not (clip_id in CLIPS or (len(clip_id) == 12 and all(ch in "0123456789abcdef" for ch in clip_id))) \
            or "/" in name or "\\" in name or name.startswith(".") or not name.endswith(".jpg"):
        raise HTTPException(404)
    p = indexer.clip_dir(clip_id) / name
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="image/jpeg",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})


@app.get("/api/samples/{clip_id}/{i}")
def api_sample(clip_id: str, i: int) -> FileResponse:
    files = (CLIPS.get(clip_id) or {}).get("samples", {}).get("files", [])
    if not 0 <= i < len(files):
        raise HTTPException(404)
    p = indexer.clip_dir(clip_id) / files[i]
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="image/jpeg",
                        headers={"Cache-Control": "public, max-age=31536000, immutable"})


# polish: a finished video, the creator pointing at it (polish_api.py)
from . import polish_api  # noqa: E402

app.include_router(polish_api.router)

# your style: what VibeCut knows about the creator, as traits to say yes or no to (dna.py)
from . import dna_api  # noqa: E402

app.include_router(dna_api.router)

# versions of a video: branch, compare, bring a scene across (versions.py, versions_api.py)
from . import versions, versions_api  # noqa: E402

app.include_router(versions_api.router)

# her review of what the taste network rates highest (taste/review.py, taste_review_api.py)
from . import taste_review_api  # noqa: E402

app.include_router(taste_review_api.router)

# motion designs over the footage: the director, plain-word changes, HyperFrames (motion.py, motion_api.py)
from . import motion_api  # noqa: E402

app.include_router(motion_api.router)


# --------------------------------------------------------------------------
# the beta's first run: sample footage, quick edits, analytics (2026-12-14)
# --------------------------------------------------------------------------

from . import analytics, quick, sample  # noqa: E402

# trying the sample and reporting an event need no open video and aren't project state
_NO_PROJECT_OK += ("/api/sample", "/api/analytics")
_NOT_SAVED += ("/api/sample", "/api/analytics")
_EXPORT_FAILED: set[str] = set()


def _said(event: str, **props) -> None:
    """Report one product event (analytics.py decides what of it may leave; nothing without a key)."""
    analytics.capture(event, {**props, "sample": sample.is_sample(PROJECT["p"])})


def _frame_word(size: dict | None) -> str | None:
    if not size:
        return None
    return "wide" if size.get("w", 0) > size.get("h", 0) else "tall"


def _post_verdict() -> dict | None:
    """The answer to "would you post this?" given after watching the cut that is on the board now
    (one given before the last Make was about another video)."""
    pr = PROJECT["p"]
    if pr is None:
        return None
    made = max((e.get("at", 0) for e in pr.events if e.get("kind") == "make"), default=0)
    v = next((e for e in reversed(pr.events) if e.get("kind") == "verdict" and e.get("where") == "preview"), None)
    return {"answer": v.get("answer"), "note": bool(v.get("note")), "at": v.get("at")} if v and v.get("at", 0) >= made else None


@app.get("/api/sample")
def api_sample() -> dict:
    """Is there sample footage to try on this copy, and whose it is (sample.py)."""
    return sample.public()


@app.post("/api/sample/open")
def api_sample_open() -> dict:
    """Try with sample footage: a project of the visitor's own, from the
    set's prepared template -- its clips already read, its video already
    made by the real pipeline. Everything works on it as on their own."""
    try:
        pr, fresh = sample.open_copy()
    except sample.SampleError as e:
        raise HTTPException(409, str(e)) from e
    _save()
    try:
        _open_project(pr.id)
    except pj.ProjectError as e:
        raise HTTPException(409, str(e)) from e
    analytics.capture("sample_opened", {"set": (sample.the_set() or {}).get("id"), "fresh": fresh})
    return {"project": _meta(), "session": _session(), "fresh": fresh}


class AnalyticsReq(BaseModel):
    event: str
    props: dict = {}


@app.get("/api/analytics")
def api_analytics() -> dict:
    return analytics.public()


@app.post("/api/analytics")
def api_analytics_event(req: AnalyticsReq) -> dict:
    """The few events only the page knows about. Anything else is refused,
    and what an event may carry is decided in analytics.py, not here."""
    if req.event in analytics.FROM_BROWSER:
        analytics.capture(req.event, req.props)
    return {"ok": True}


class QuickReq(BaseModel):
    action: str
    sure: bool = False     # "Try another direction" over changes made by hand: her yes, once she was told


def _next_story(b: dict) -> dict | None:
    """Another way to tell the same clips: the next of the stories built from
    them (by time, by place, by who is in it), starting from the one the
    shoot suggests. Never the voiceover's, never the one that is on."""
    props = SESSION.proposals or {}
    opts = [o for o in props.get("options") or [] if o.get("key") != "voice" and o.get("beats")]
    opts.sort(key=lambda o: o.get("key") != props.get("recommended"))
    keys = [o["key"] for o in opts]
    if b.get("option") in keys:
        i = keys.index(b["option"])
        opts = opts[i + 1:] + opts[:i]
    return opts[0] if opts else None


def _another_direction(b: dict) -> tuple[list[dict], str]:
    opt = _next_story(b)
    if opt is None:
        return [], "These clips only tell one way round, so there is no other story to switch to."
    cat = CATALOG["cat"]
    ops: list[dict] = [{"op": "choose_option", "option": opt["key"], "snapshot": bd.board_from_option(opt)}]
    if b.get("look"):
        ops.append({"op": "set_look", "look": b["look"]})
    if b.get("overlay_style"):
        ops.append({"op": "overlay_style", **b["overlay_style"], "source": "quick"})
    if (b.get("music") or {}).get("track"):
        ops.append({"op": "set_music", **{k: v for k, v in b["music"].items() if k not in ("duck", "sfx")}})
    lines = 0
    if b.get("overlays"):
        # it had captions: the new cut gets its own (the place and the time of each moment), not the old cut's
        trial = bd.applied(SESSION.board, ops, cat, SESSION.proposals)
        about = (_direction() or {}).get("text", "").split("\n")[0].strip()
        found = places.lookup([c.get("gps") for c in CLIPS.values()])
        caps, _notes = brief.caption_ops(trial, cat, "describe", about if len(about) <= 48 else None, about,
                                         look=b.get("look"), clips=CLIPS, places=found)
        caps = [o for o in caps if o["op"] != "set_look"]
        ops += caps
        lines = sum(o["op"] == "add_overlay" for o in caps)
    n = len(opt["beats"])
    kept = [w for w, on in (("look", b.get("look")), ("caption style", b.get("overlay_style")),
                            ("song", (b.get("music") or {}).get("track"))) if on]
    return ops, (f"{opt['name']}: the same clips told another way, in {n} part{'s' * (n != 1)}"
                 + (f", with {lines} new caption{'s' * (lines != 1)}" if lines else "") + "."
                 + (f" Your {overlays.what_list(kept)} stayed." if kept else ""))


def _another_song(b: dict) -> tuple[bool, str, bool]:
    """-> (a song was swapped in, what to say, a search was started so it is worth asking again)."""
    cur = (b.get("music") or {}).get("track")
    mine = SONGS.get("project") == getattr(PROJECT["p"], "id", None)
    lst = SONGS["list"] if mine else []
    ids = [x["track"].id for x in lst]
    others = [i for i in ids if i != cur]
    if others:
        i = ids.index(cur) if cur in ids else -1
        nxt = next(x for x in ids[i + 1:] + ids[:i + 1] if x != cur)
        api_music_swap(SwapReq(track_id=nxt))
        return True, (SESSION.turns[-1].reply or "Another song is under the video."), False
    if SONGS.get("job"):
        return False, "Still looking for other songs that fit this edit. Tap it again in a moment.", True
    if os.environ.get("VIBECUT_BED", "1") == "0":
        return False, "Looking for songs is switched off on this copy, so there is no other song to change to.", False
    if cur is None:
        _bed_start(force=True)
        return False, "There was no music, so I'm finding a song that fits and putting the cuts on its beat. It lands by itself.", True
    if lst and mine:
        return False, SONGS.get("why") or "This is the only song that fits this edit's length and beat.", False
    SONGS["list"] = []
    _rank_now()
    return False, "Looking for other songs that fit this edit. Tap it again in a moment.", True


@app.post("/api/quick")
def api_quick(req: QuickReq) -> dict:
    """One tap on what is wrong with the video (quick.py): a rule reads the
    edit and lands ordinary ops as one turn, so one Undo takes it back. No
    model is asked. With nothing to change it says so and hands back the
    sentence the chat could try (`ask`), which the page only offers when
    someone answers the chat, at its price."""
    if req.action not in quick.ACTIONS:
        raise HTTPException(422, "no such quick edit")
    label = quick.ACTIONS[req.action]
    with LOCK:
        b = SESSION.board
        if not b:
            raise HTTPException(409, "Make a video first.")
        cat, pool = CATALOG["cat"], _pool()
        _, windows = cut.for_story(PLAN["plan"]) if PLAN["plan"] else (set(), {})
        talk = tempo.talking(list(CLIPS.values()), pool)
        vis = VISION_USED["value"]
        changed, wait, ops = False, False, []
        quick.HAND = bd.hand_touched(SESSION.turns)
        mine = quick.spared(b).strip()
        if req.action == "direction" and mine and not req.sure:
            # another story replaces the whole cut: what her hand did goes with it, so she is asked first
            n = mine.split(" you changed")[0].removeprefix("The ")
            return {**_session(), "quick": {"action": req.action, "label": label, "changed": False, "wait": False, "ask": None,
                                            "confirm": True,
                                            "said": f"This tells your clips another way and replaces the whole cut, "
                                                    f"including the {n} you changed by hand. Undo would bring them back."}}
        if req.action == "music":
            changed, said, wait = _another_song(b)
        else:
            if req.action == "too_slow":
                ops, said = quick.too_slow(b, cat, talk)
            elif req.action == "too_chaotic":
                ops, said = quick.too_chaotic(b, cat, windows, talk)
            elif req.action == "slideshow":
                ops, said = quick.slideshow(b, cat, CLIPS, smooth.nudge_ops(b, CLIPS, cat)[0])
            elif req.action == "personality":
                ops, said = quick.personality(b, cat, pool, talk, vis)
            elif req.action == "talking":
                ops, said = quick.talking(b, cat, pool, windows, talk, vis)
            elif req.action == "less_text":
                ops, said = quick.less_text(b)
            else:
                ops, said = _another_direction(b)
            if ops:
                t = SESSION.add({"kind": "direct", "text": label, "ops": ops, "reply": said}, cat, _make_proposals)
                changed = bool(t.lines) or bool(t.diff)
                if t.skipped and not changed:
                    said = "Couldn't: " + t.skipped[0]
                else:
                    t.reply = said = said + quick.lengths(b, SESSION.board) + (quick.spared(b) if req.action != "direction" else "") + " Undo puts it back."
                if changed and req.action == "direction":
                    PREFER["deck"] = None      # the cards were cut from the other story
        pr = PROJECT["p"]
        if pr is not None:
            pr.events.append({"kind": "quick", "at": time.time(), "action": req.action, "changed": changed})
        _said("quick_action", action=req.action, changed=changed, by="rules" if changed else "none")
        return {**_session(), "quick": {"action": req.action, "label": label, "changed": changed, "said": said, "wait": wait,
                                        "ask": None if changed or wait else quick.ASK.get(req.action)}}


DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


class _UI(StaticFiles):
    """The page always asks again (sarah kept seeing a page removed two
    builds earlier); the hashed assets it names can be cached for good."""

    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        if r.headers.get("content-type", "").startswith("text/html"):
            r.headers["Cache-Control"] = "no-cache"
        return r


if DIST.exists():
    app.mount("/", _UI(directory=DIST, html=True), name="ui")
