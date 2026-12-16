"""The sample project: "Try with sample footage" opens a finished, editable
video at once, made by the real pipeline from footage we are allowed to show.

**The footage is never in the repo.** `samples/manifest.json` lists a set's
files with where each came from, its licence and its credit; the files
themselves live outside git, in `$VIBECUT_CACHE/samples/<set>/` (or
`$VIBECUT_SAMPLE_DIR/<set>/`, which may also hold its own `manifest.json`
for footage the team owns and drops in by hand). A file with no licence
written down is never used, and a file that doesn't match its recorded
sha256 is refused.

Three steps, the first two run once by a person on the machine that serves
the app, never by the app itself:

    python -m web.backend.sample fetch     # download the listed files (asks nothing of the app)
    python -m web.backend.sample prepare   # index them and make the video once, with the real pipeline
    python -m web.backend.sample           # where it stands

`prepare` creates a project, reads the clips (the same index every shoot
gets), runs Make with the set's picks (rules only: no AI is asked and
nothing is spent), and keeps the project's record as the set's *template*.
`open_copy` then gives each visitor a project of their own from it: the
same clips by reference (nothing is copied), the same turn log. So what
opens is not a recording of an edit: it is an edit, and the chat, Make it
again, Undo, the preview and the export work on it as on any other.

What is on the page for a visitor is only whether a set is ready
(`status`); until one is, Home shows no sample button rather than one that
can't deliver.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import uuid
from dataclasses import asdict
from pathlib import Path

from . import indexer
from . import projects as pj

MANIFEST = Path(__file__).resolve().parent.parent.parent / "samples" / "manifest.json"
# licences a file may be shown under; anything else is refused until a person adds it here
OPEN = ("CC0-1.0", "Public domain", "CC-BY-4.0", "CC-BY-3.0", "CC-BY-2.0", "CC-BY-SA-4.0", "Team-owned")
NEEDS_CREDIT = ("CC-BY-4.0", "CC-BY-3.0", "CC-BY-2.0", "CC-BY-SA-4.0")
TEMPLATE = "template.json"
EVENT = "sample"


class SampleError(Exception):
    pass


def root() -> Path:
    return Path(os.environ.get("VIBECUT_SAMPLE_DIR") or (indexer.CACHE / "samples")).expanduser()


def manifest() -> dict:
    """The team's own manifest beside the files wins over the repo's."""
    for p in (root() / "manifest.json", MANIFEST):
        try:
            data = json.loads(p.read_text())
            if isinstance(data, dict) and isinstance(data.get("sets"), list):
                return data
        except (OSError, ValueError):
            continue
    return {"sets": []}


def problems(s: dict) -> list[str]:
    """Why a set can't be used as written: nothing is shown on trust."""
    out = []
    if not s.get("id") or not s.get("name"):
        out.append("the set needs an id and a name")
    if not s.get("files"):
        out.append("the set lists no files")
    for f in s.get("files") or []:
        n = f.get("name") or "?"
        if os.path.basename(n) != n or Path(n).suffix.lower() not in indexer.MEDIA_EXT:
            out.append(f"{n}: not a video or photo file name")
        if f.get("licence") not in OPEN:
            out.append(f"{n}: no licence we can show it under ({f.get('licence') or 'none written'})")
        if not f.get("source"):
            out.append(f"{n}: where it came from isn't written down")
        if f.get("licence") in NEEDS_CREDIT and not f.get("credit"):
            out.append(f"{n}: its licence asks for a credit and none is written")
    return out


def the_set() -> dict | None:
    """The set the app offers: the one named by VIBECUT_SAMPLE_SET, else the first usable one."""
    want = os.environ.get("VIBECUT_SAMPLE_SET")
    sets = manifest().get("sets") or []
    if want:
        s = next((x for x in sets if x.get("id") == want), None)
        return s if s and not problems(s) else None
    return next((x for x in sets if not problems(x)), None)


def folder(s: dict) -> Path:
    return root() / str(s["id"])


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def missing(s: dict) -> list[str]:
    return [f["name"] for f in s["files"] if not (folder(s) / f["name"]).is_file()]


def verify(s: dict) -> list[str]:
    """Files that are there but aren't the ones the manifest recorded."""
    bad = []
    for f in s["files"]:
        p = folder(s) / f["name"]
        if p.is_file() and f.get("sha256") and _sha(p) != f["sha256"]:
            bad.append(f["name"])
    return bad


def credits(s: dict) -> list[str]:
    """Who filmed it, each name once, then the licences: short enough for Home.
    The full lines (title, creator, licence, link) are `full_credits`, and in NOTICE."""
    names: list[str] = []
    for f in s["files"]:
        who = f.get("author") or f.get("creator") or f.get("credit")
        if who and who not in names:
            names.append(who)
    lics = sorted({f["licence"] for f in s["files"]})
    return names + [" / ".join(lics) + ", full credits in NOTICE"] if names else []


def full_credits(s: dict) -> list[str]:
    """One line per clip, as the licences ask: what it is, who made it, its licence, where it is from."""
    out: list[str] = []
    for f in s["files"]:
        who = f.get("credit") or f.get("author")
        line = f"{who}, {f['licence']}, {f.get('source', '')}".rstrip(", ") if who else None
        if line and line not in out:
            out.append(line)
    return out


def _template(s: dict) -> Path:
    return folder(s) / TEMPLATE


_ready: dict = {"key": None, "ok": False}


def _template_ok(s: dict) -> bool:
    """The template still opens here: every clip's file and index are where it left them."""
    p = _template(s)
    try:
        key = (str(p), p.stat().st_mtime_ns)
    except OSError:
        return False
    if _ready["key"] == key:
        return _ready["ok"]
    try:
        data = json.loads(p.read_text())
        ok = bool(data.get("clips")) and bool(data.get("turns")) and all(
            os.path.isfile(path) and indexer.load_indexed(cid) is not None for cid, path in data["clips"].items())
    except (OSError, ValueError):
        ok = False
    _ready.update(key=key, ok=ok)
    return ok


def status() -> dict:
    """ready: opens at once · prepare: the files are here, the video isn't
    made yet · missing: listed but not fetched · none: no usable set."""
    s = the_set()
    if s is None:
        return {"state": "none", "why": "; ".join(p for x in manifest().get("sets") or [] for p in problems(x)) or "no sample set is listed"}
    gone = missing(s)
    state = "missing" if gone else "ready" if _template_ok(s) else "prepare"
    return {"state": state, "id": s["id"], "name": s["name"], "line": s.get("line") or "", "clips": len(s["files"]),
            "credits": credits(s), "missing": gone}


def public() -> dict:
    """What Home needs: is there a sample to try, what it's called, who to credit."""
    st = status()
    return {"ready": st["state"] == "ready", "name": st.get("name"), "line": st.get("line") or "",
            "clips": st.get("clips", 0), "credits": st.get("credits", [])}


def fetch(s: dict | None = None, say=print) -> list[str]:
    """Download the set's listed files that aren't here yet, each checked
    against its recorded sha256. Run by a person; the app never calls it."""
    s = s or the_set()
    if s is None:
        raise SampleError("no usable sample set is listed: " + status().get("why", ""))
    d = folder(s)
    d.mkdir(parents=True, exist_ok=True)
    got = []
    for f in s["files"]:
        dest = d / f["name"]
        if dest.is_file():
            continue
        if not f.get("url"):
            say(f"  {f['name']}: no link listed; put the file in {d}")
            continue
        say(f"  {f['name']} ← {f['url']}")
        tmp = dest.with_suffix(dest.suffix + ".part")
        req = urllib.request.Request(f["url"], headers={"User-Agent": "VibeCut-sample-fetch"})
        with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as fh:
            shutil.copyfileobj(r, fh)
        if f.get("sha256") and _sha(tmp) != f["sha256"]:
            tmp.unlink()
            raise SampleError(f"{f['name']} isn't the file the manifest recorded (sha256 differs); nothing was kept")
        os.replace(tmp, dest)
        got.append(f["name"])
    return got


def paths(s: dict) -> list[str]:
    """The files as the app will read them. A file with `filmed_at` and no
    time of its own gets a copy that carries it (stream copy, no re-encode),
    so the shoot reads as the day it was."""
    out = []
    for f in s["files"]:
        src = folder(s) / f["name"]
        when = f.get("filmed_at")
        if not when or Path(f["name"]).suffix.lower() not in indexer.VIDEO_EXT:
            out.append(str(src))
            continue
        dest = folder(s) / "timed" / f["name"]
        if not dest.is_file() or dest.stat().st_mtime < src.stat().st_mtime:
            dest.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-map", "0", "-c", "copy",
                            "-metadata", f"creation_time={when}", str(dest)], check=True)
        out.append(str(dest))
    return out


def prepare(s: dict | None = None, say=print, timeout_s: float = 900.0, after_read=None) -> dict:
    """Index the set and make its video once, through the app's own code
    (the same calls the page makes), then keep that project as the template.
    Rules only: no AI estimate is passed, so nothing is asked of a model."""
    s = s or the_set()
    if s is None:
        raise SampleError("no usable sample set is listed: " + status().get("why", ""))
    if missing(s):
        raise SampleError("not fetched yet: " + ", ".join(missing(s)))
    if verify(s):
        raise SampleError("these files aren't the ones the manifest recorded: " + ", ".join(verify(s)))
    from . import app as A
    from . import defaults
    from . import make as mk
    before = pj.open_id()
    remembered = dict(defaults.get())
    A._save()
    A.api_project_create(A.ProjectReq(name=s["name"]))
    pid = A.PROJECT["p"].id
    try:
        say("reading the clips…")
        job = A.api_import(A.ImportReq(paths=paths(s)))
        t0 = time.time()
        while indexer.JOBS[job["id"]].public()["stage"] not in ("done", "error"):
            if time.time() - t0 > timeout_s:
                raise SampleError("reading the clips took too long")
            time.sleep(0.3)
        if len(A.CLIPS) < len(s["files"]):
            errs = "; ".join(f"{Path(e.get('path', '?')).name}: {e.get('error')}" for e in A.PROJECT["p"].import_errors)
            raise SampleError(f"only {len(A.CLIPS)} of {len(s['files'])} files could be read ({errs})")
        if after_read:
            after_read(A)          # tests only: synthetic frames need telling they are footage
        say("making the video…")
        picks = s.get("make") or {}
        j = A.api_make(A.BriefAutoReq(format=picks.get("format"), look=picks.get("look"), music=picks.get("music"),
                                      trend=picks.get("trend") or "classic", making=picks.get("making")))
        t0 = time.time()
        while True:
            mj = mk.JOBS[j["id"]]
            if mj.landed and mj.stage in ("done", "error"):
                break
            if time.time() - t0 > timeout_s:
                raise SampleError("making the video took too long")
            time.sleep(0.3)
        if mj.stage == "error" or A.SESSION.board is None:
            raise SampleError(f"the video couldn't be made: {mj.error or 'no edit landed'}")
        A._save()
        data = asdict(pj.load(pid))
        data["exports"], data["events"], data["import_errors"] = [], [], []
        tmp = _template(s).with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        os.replace(tmp, _template(s))
        _ready.update(key=None, ok=False)
        b = A.SESSION.board
        return {"clips": len(A.CLIPS), "seconds": round(sum(A.bd.seq_dur(e) for bt in b["beats"] for e in bt["shots"]), 1),
                "music": bool(b.get("music"))}
    finally:
        # the template is a record of its own, not one of the creator's films; their picks are theirs
        A._close_project()
        pj.delete(pid)
        pj.set_open(before)
        defaults.note(_sync=False, **{k: remembered.get(k) for k in defaults.KEYS})


def is_sample(pr: pj.Project | None) -> bool:
    return bool(pr) and any(e.get("kind") == EVENT for e in pr.events or [])


def _untouched(pr: pj.Project, tpl: dict) -> bool:
    """Nobody has changed this copy: the template's own steps, none undone, nothing exported
    (opening a project may add its one repeat check, which isn't the visitor's doing)."""
    own = [t for t in pr.turns if t.get("text") != "Took out shots that repeat another"]
    return len(own) == len(tpl.get("turns") or []) and not any(t.get("undone") for t in pr.turns) and not pr.exports


def open_copy(s: dict | None = None) -> tuple[pj.Project, bool]:
    """A project of the visitor's own from the template -> (it, whether it
    is new). A copy nobody has changed yet is handed back instead of making
    another, so trying twice doesn't fill Home with the same film."""
    s = s or the_set()
    if s is None or not _template_ok(s):
        raise SampleError("The sample footage isn't ready on this computer yet.")
    tpl = json.loads(_template(s).read_text())
    for p in pj.list_all():
        if any(e.get("kind") == EVENT and e.get("set") == s["id"] for e in p.events or []) and _untouched(p, tpl):
            return p, False
    now = time.time()
    known = {f.name for f in pj.Project.__dataclass_fields__.values()}
    data = {k: v for k, v in tpl.items() if k in known}
    data.update(id=uuid.uuid4().hex[:12], name=s["name"], auto_name=False, created=now, updated=now, exports=[],
                import_errors=[], events=[{"kind": EVENT, "at": now, "set": s["id"]}], director={}, review={},
                family="", version="", main=False, parent={})
    pr = pj.Project(**data)
    pj.save(pr)
    return pr, True


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    what = args[0] if args else "status"
    try:
        if what == "fetch":
            got = fetch()
            print(f"fetched {len(got)} file(s)")
        elif what == "prepare":
            print(json.dumps(prepare()))
        st = status()
        print(f"sample: {st['state']}" + (f" · {st['name']} · {st['clips']} clips" if st.get("name") else f" · {st.get('why')}"))
        if st.get("missing"):
            print("  not here yet: " + ", ".join(st["missing"]) + f"\n  folder: {folder(the_set())}")
        for c in (full_credits(the_set()) if the_set() else []):
            print("  credit: " + c)
        return 0
    except SampleError as e:
        print(f"sample: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
