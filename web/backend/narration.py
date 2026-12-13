"""Her voice on the video, read as one thing.

Three ways put the creator's voice on an edit, and they grew up apart:

- **Recorded** over the finished video (the Record button, mic.py): a take
  under `sound.voice`, its file under $VIBECUT_CACHE/voice/ by id
  (`board.add_voice`).
- **Brought or held-to-record** narration that leads the cut (voiceover.py):
  a file she dropped (`upload`) or takes spoken over the picture (`take`),
  each a strip under `sound.strips` with `role: "voice"` (`board.add_audio`).
- **Said to the Director** and approved for the video (director.py): the
  same kind of strip (`talk`).

They stay three ways in -- they are three different things to do -- and the
ops that made them stay as logged, so every saved project replays as it did.
What was missing is one description of the result. `assets` is that: every
voice on the board as the same record, whichever way it came in -- its
file, the seconds of that file it plays, where it sits in the edit, the scene
under it, its level. Anything that has to reason about narration (what a
stretch of time has under it, what a locked scene holds, what moves when the
picture gets shorter, a live assistant asking "is she talking here?") reads
this and never the two lists.

Private is kept apart from approved. What she says to the Director is
hers and stays in the project's `director/` folder until she ticks it for
the video; `keep` then copies that one recording into the project's
`narration/` folder, and the board only ever names the copy. So no path on
a board leads into the private folder, and forgetting an answer can delete
its recording without pulling a file out from under the video.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from . import board as bd
from . import timeline as tl

# How a voice came to be on the edit, as the creator would say it.
KINDS = {"recorded": "recorded over the video", "upload": "a recording you brought",
         "take": "spoken over the picture, take by take", "talk": "said to the Director, and approved by you"}
SOURCES = ("upload", "take", "talk")      # what add_audio may record as a strip's `source`
PRIVATE_DIR = "director"                  # where the Director's recordings live until approved
ASSET_DIR = "narration"                   # approved copies: the only place a board points for a `talk` voice


def source_of(strip: dict) -> str:
    """Which way a voice strip came in. New strips say (`source`); ones saved
    before that are told by where their file lives, as they always were."""
    s = strip.get("source")
    if s in SOURCES:
        return s
    p = Path(str(strip.get("path") or ""))
    if PRIVATE_DIR in p.parts or ASSET_DIR in p.parts:
        return "talk"
    return "take" if p.name.startswith("take-") else "upload"


def assets(board: dict | None) -> list[dict]:
    """Every voice on the board, in the order heard. One record each:
    id (what edit_audio / drop_audio take), kind, lane (which list it is
    kept in), file, src (the seconds of the file it plays), at / end / dur
    (where it sits in the edit), scene (the part under where it starts),
    gain, mute, fades. Everything here is on the video, so it is approved."""
    snd = (board or {}).get("sound") or {}
    items = tl.layout(board)

    def scene(at: float) -> dict | None:
        it = next((x for x in items if x["seq_start"] - tl.EDGE <= at < x["seq_end"] - tl.EDGE), items[-1] if items else None)
        return {"id": it["beat_id"], "title": it["beat_title"]} if it else None

    out: list[dict] = []
    for v in snd.get("voice") or []:
        from . import mic
        try:
            path = str(mic.path_of(v["file"]))
        except mic.MicError:
            path = ""
        out.append({"id": v["id"], "kind": "recorded", "lane": "voice", "file": path, "src": [float(v.get("skip") or 0.0), float(v.get("skip") or 0.0) + float(v["dur"])],
                    "at": float(v["at"]), "dur": float(v["dur"])})
    for s in snd.get("strips") or []:
        if s.get("role") != "voice":
            continue
        d = (float(s["end"]) - float(s["start"])) / float(s.get("speed") or 1.0)
        out.append({"id": s["id"], "kind": source_of(s), "lane": "strips", "file": str(s.get("path") or ""),
                    "src": [float(s["start"]), float(s["end"])], "at": float(s["at"]), "dur": round(d, 4)})
    by_id = {x["id"]: x for x in (snd.get("voice") or []) + (snd.get("strips") or [])}
    for a in out:
        raw = by_id[a["id"]]
        a.update(end=round(a["at"] + a["dur"], 4), scene=scene(a["at"]), gain=float(raw.get("gain", 1.0)),
                 mute=bool(raw.get("mute")), fade_in=float(raw.get("fade_in") or 0.0), fade_out=float(raw.get("fade_out") or 0.0),
                 said=KINDS[a["kind"]], approved=True)
    return sorted(out, key=lambda a: (a["at"], a["id"]))


def private(state: dict | None) -> list[dict]:
    """The recordings of the talk with the Director: each answer she spoke
    (approved for the video or not) and anything heard but not yet confirmed.
    None of this is on the board; `approved` only says she ticked it."""
    st = state or {}
    out = [{"fact": f["id"], "scene": f.get("scene"), "seconds": (f.get("audio") or {}).get("seconds"),
            "path": (f.get("audio") or {}).get("path"), "approved": bool((f.get("audio") or {}).get("use")), "confirmed": True}
           for f in st.get("facts") or [] if f.get("audio")]
    story = (st.get("story") or {}).get("audio")
    if story:
        out.append({"fact": None, "scene": None, "seconds": story.get("seconds"), "path": story.get("path"),
                    "approved": bool(story.get("use")), "confirmed": True})
    out += [{"fact": None, "scene": None, "seconds": a.get("seconds"), "path": a.get("path"), "approved": False, "confirmed": False}
            for a in (st.get("audio") or {}).values()]
    return out


def keep(project_dir: Path | str, path: str, fact_id: str) -> str:
    """An approved recording copied out of the private folder: the file the
    board will name. The same answer approved again reuses its copy."""
    src = Path(path)
    dest = Path(project_dir) / ASSET_DIR / f"talk-{fact_id}{src.suffix or '.wav'}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists() or dest.stat().st_size != src.stat().st_size:
        shutil.copyfile(src, dest)
    return str(dest)


def in_use(board: dict | None, turns: list | None = None) -> set[str]:
    """Files a voice on the board plays, and (given the log) files any turn
    could bring back with Redo."""
    used = {a["file"] for a in assets(board) if a["file"]}
    for t in turns or []:
        used |= {str(o["path"]) for o in getattr(t, "ops", []) if o.get("op") == "add_audio" and o.get("path")}
    return used


def sweep(project_dir: Path | str, facts: list[dict], board: dict | None) -> list[str]:
    """After an answer is forgotten: its approved copy goes too, unless the
    video is still playing it. -> the names of copies kept because they are
    on the video (the caller says so; her voice doesn't leave the video
    behind her back, and doesn't stay behind it either)."""
    d = Path(project_dir) / ASSET_DIR
    if not d.is_dir():
        return []
    known = {f"talk-{f['id']}" for f in facts if (f.get("audio") or {}).get("use")}
    playing = {a["file"] for a in assets(board)}
    kept: list[str] = []
    for p in d.iterdir():
        if p.stem in known:
            continue
        if str(p) in playing:
            kept.append(p.name)
        else:
            p.unlink(missing_ok=True)
    return kept


def ducks_under(a: dict) -> bool:
    """Whether the music gives way under this voice. It always does; said
    here so nothing has to know which list a voice is kept in."""
    return not a.get("mute") and a.get("gain", 1.0) > 0
