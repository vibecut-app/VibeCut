"""Reference intelligence: one moment of a reference, kept as its own thing.

remix.fingerprint takes the median of every reference it is given, so the
cut somebody loved in one film and the sound somebody loved in another are
both gone before a shot is picked. Here a reference is read closely
(cutgrammar/deepref.py: every event with its seconds, frame and numbers),
the creator marks a stretch of it and says why, and that stretch is saved
as a technique by itself: what the footage must have, how the camera moves
into and out of it, how it is timed, what the sound does. Techniques are
never merged. Each is then looked for in the creator's own clips as ranked
pairs of moments, and a pair lands on the edit as ordinary board ops.

Nothing of a reference is ever put into a video: its frames are looked at
on this computer and that is all. No model is asked anything here; the
optional providers are in refproviders.py and are off unless switched on.
Every limit is a prior.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from cutgrammar import deepref, media, style
from . import indexer, reference

ROOT = indexer.CACHE / "techniques"
SAVED = ROOT / "saved.json"
VERSION = 1
LOCK = threading.Lock()

STEP_S = 0.25          # a moment of a clip is looked at this often
LEAD_S = 1.2           # a shot needs this much before (or after) the cut to be worth cutting to [prior]
MIN_SIDE_S = 0.5
TOP = 8
SPEED_FIX = (0.5, 2.0)  # how far a shot may be sped or slowed to meet the other's movement
SHAPE_OK = 0.3         # edges agreeing this well between two of her moments is a match worth showing [prior]
HIT_OK = 1.0
QUIET_DB, HEARD_DB = -34.0, -18.0   # a sound under the first is too quiet to cut on; at the second it counts in full [prior]
OWN_GAIN = 2.0         # a shot cut on its own sound plays that sound at the board's most [prior]
DUCK_S, DUCK_TO = 1.6, 0.2   # and the music steps down this long, to this share, from the cut [prior]
INSET_OWN = 0.75       # a picture inside her own shot must fit this well: at the reference's 0.6, three chance fits came back from 28 clips [prior, one shoot]
MIXED = 0.6            # an upright clip against a wide one: bars appear at the cut, so the pair counts for less [prior]


# ---------------------------------------------------------------------------
# reading a reference
# ---------------------------------------------------------------------------

def tl_path(rid: str) -> Path:
    return reference.ref_dir(rid) / "timeline.json"


def timeline(rid: str) -> dict | None:
    p = tl_path(rid)
    if not p.exists():
        return None
    tl = json.loads(p.read_text())
    return tl if tl.get("version") == deepref.VERSION else None


@dataclass
class Job:
    id: str
    rid: str
    stage: str = "queued"
    progress: float = 0.0
    error: str | None = None

    def public(self) -> dict:
        return {"id": self.id, "rid": self.rid, "stage": self.stage, "progress": round(self.progress, 3), "error": self.error}


JOBS: dict[str, Job] = {}


def _transcript(path: str, seconds: float) -> tuple[list[dict] | None, str | None]:
    """What is said, heard on this Mac (Apple's recogniser), or (None, why)."""
    import tempfile
    from . import speech
    try:
        binary = speech.ensure_built()
    except Exception as e:  # noqa: BLE001 -- not a Mac, or no compiler
        return None, f"speech isn't read on this computer ({str(e)[:80]})"
    with tempfile.TemporaryDirectory() as d:
        wav = str(Path(d) / "a.wav")
        p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-t", f"{seconds:.2f}", "-i", path, "-vn", "-ac", "1", "-ar", "16000", wav], capture_output=True)
        if p.returncode:
            return None, "the reference has no sound that could be read"
        try:
            p = subprocess.run([str(binary), wav, "en-US"], capture_output=True, text=True, timeout=900)
        except subprocess.TimeoutExpired:
            return None, "the recogniser didn't finish"
    if p.returncode != 0:
        return None, (p.stderr.strip()[-160:] or "the recogniser failed")
    return [{"t0": round(float(x["start"]), 2), "t1": round(float(x["end"]), 2), "text": x["text"]} for x in speech.parse(p.stdout)], None


def analyse(rid: str, again: bool = False) -> Job:
    r = reference.load(rid)
    if not r:
        raise ValueError("no such reference")
    job = Job(id=uuid.uuid4().hex[:10], rid=rid)
    JOBS[job.id] = job
    if timeline(rid) and not again:
        job.stage, job.progress = "done", 1.0
        return job
    if not Path(r.get("path") or "").is_file():
        raise ValueError("The reference's file isn't where it was any more, so it can't be read. Learn it again from its link.")
    threading.Thread(target=_analyse, args=(job, r), daemon=True).start()
    return job


def _analyse(job: Job, r: dict) -> None:
    try:
        d = reference.ref_dir(job.rid)
        path, lim = r["path"], reference.LIMIT_S
        job.stage, job.progress = "reading", 0.05
        m = media.load(path, limit_s=lim)
        job.stage, job.progress = "words", 0.15
        text = reference.text_events(path, d / ".text", min(m.duration, lim))
        said, why_not = _transcript(path, min(m.duration, lim))

        def prog(stage, p):
            job.stage, job.progress = stage, 0.2 + 0.7 * p
        tl = deepref.read(path, media=m, text=text, transcript=said, limit_s=lim, stills=d / "stills", progress=prog)
        tl["transcript_why_not"] = why_not
        tl["rid"], tl["title"], tl["read_at"] = job.rid, r.get("title"), time.time()
        job.stage, job.progress = "sheets", 0.92
        tl["sheets"] = contact_sheets(d, tl)
        tl_path(job.rid).write_text(json.dumps(tl))
        job.stage, job.progress = "done", 1.0
    except Exception as e:  # noqa: BLE001 -- said to the creator
        job.stage, job.error = "error", str(e)[:400]


def _load_jpeg(p: Path, w: int, h: int) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3).copy() if len(raw) == w * h * 3 else np.zeros((h, w, 3), np.uint8)


def _stamp(img: np.ndarray, s: str, x: int, y: int, scale: int = 2) -> None:
    from . import selfcheck
    s = "".join(ch for ch in s if ch in selfcheck._GLYPHS or ch == " ")
    w = selfcheck._text_w(s, scale)
    img[max(0, y - 2):y + 7 * scale + 2, max(0, x - 3):x + w + 3] = (12, 12, 12)
    selfcheck._text(img, s, x, y, scale)


def contact_sheets(d: Path, tl: dict, cols: int = 6, per: int = 36) -> list[str]:
    """The storyboard as pictures: one still per shot, in order, each marked
    with its shot number and the second it starts. Files beside the reference."""
    shots = [s for s in tl["shots"] if s.get("still")]
    if not shots:
        return []
    W, H = tl["source"]["width"] or 16, tl["source"]["height"] or 9
    tw = 320
    th = int(round(tw * H / W / 2)) * 2
    out = []
    (d / "sheets").mkdir(exist_ok=True)
    for k in range(0, len(shots), per):
        part = shots[k:k + per]
        rows = (len(part) + cols - 1) // cols
        sheet = np.full((rows * (th + 8) + 8, cols * (tw + 8) + 8, 3), 12, np.uint8)
        for i, s in enumerate(part):
            y, x = 8 + (i // cols) * (th + 8), 8 + (i % cols) * (tw + 8)
            sheet[y:y + th, x:x + tw] = _load_jpeg(d / "stills" / s["still"], tw, th)
            _stamp(sheet, f"#{s['i'] + 1}  {s['t0']:.1f}s", x + 6, y + 6)
        name = f"sheet-{k // per + 1:02d}.jpg"
        deepref.jpeg(sheet, d / "sheets" / name, q=3)
        out.append(name)
    return out


def join_sheet(rid: str, i: int) -> Path | None:
    """The frames either side of one join, in a strip: what the eye is asked
    to accept there. Made when asked for, kept beside the reference."""
    r, tl = reference.load(rid), timeline(rid)
    if not r or not tl or not (0 <= i < len(tl["joins"])):
        return None
    d = reference.ref_dir(rid) / "sheets"
    out = d / f"join-{i:03d}.jpg"
    if out.exists():
        return out
    j = tl["joins"][i]
    n, f = deepref.NEAR_N, j["f"]
    got = deepref.frames_at(r["path"], [(max(0, f - n), f + n - 1)], 240, reference.LIMIT_S)[0]
    if not len(got):
        return None
    h, w = got.shape[1:3]
    sheet = np.full((2 * (h + 6) + 6, n * (w + 6) + 6, 3), 12, np.uint8)
    f0 = max(0, f - n)
    for k, img in enumerate(got[:2 * n]):
        fr = f0 + k
        row, col = (0, k) if fr < f else (1, fr - f)
        if col >= n:
            continue
        y, x = 6 + row * (h + 6), 6 + col * (w + 6)
        sheet[y:y + h, x:x + w] = img
        _stamp(sheet, f"{fr}", x + 4, y + 4, 1)
    d.mkdir(exist_ok=True)
    deepref.jpeg(sheet, out, q=3)
    return out


# ---------------------------------------------------------------------------
# a stretch of the reference, and a technique saved from it
# ---------------------------------------------------------------------------

KINDS = {
    "motion_match": {
        "name": "Movement carried across a cut", "category": "motion",
        "needs": ["two shots in which the camera (or what fills the frame) moves the same way at about the same speed",
                  "sharp frames right at the cut on both sides"],
        "does": "can", "how": "The first shot is cut while it is still moving and the second starts already moving the same way. A plain cut, no effect drawn over it.",
        "ops": ["add_shot", "trim", "move_shot", "set_transition", "set_shot"],
        "function": "joins two places as one movement, so the eye crosses the cut without landing"},
    "zoom_through": {
        "name": "Push or pull through a cut", "category": "motion",
        "needs": ["two shots that both push in (or both pull back) at the cut"],
        "does": "near", "how": "Looked for as shots filmed pushing in; where there are none, VibeCut's own push on both shots (a slow one: it has no fast zoom).",
        "ops": ["add_shot", "trim", "set_shot"], "function": "carries the eye forward into the next place"},
    "shape_match": {
        "name": "Shape or composition match", "category": "cut",
        "needs": ["two shots whose outlines, or whose light and dark, sit in the same places in the frame"],
        "does": "can", "how": "The two moments whose frames line up best are put either side of a plain cut.",
        "ops": ["add_shot", "trim", "move_shot", "set_transition"],
        "function": "ties two different things together by how they look"},
    "inset": {
        "name": "A picture that becomes the scene", "category": "cut",
        "needs": ["a shot with a flat picture inside it (a print, a screen, a window, a page) that holds still enough to read",
                  "the place in that picture, filmed for real, from about the same angle"],
        "does": "near", "how": "VibeCut can cut from the shot holding the picture to the real place when both were filmed; it cannot draw one picture inside another or grow it to full screen.",
        "ops": ["add_shot", "trim", "set_transition"], "missing": "one picture drawn inside another in the preview and the export",
        "function": "a reveal: what looked like an object turns out to be where we are going"},
    "passage": {
        "name": "A join with no single cut", "category": "cut",
        "needs": ["something that fills the lens at the end of one shot or the start of the next (a passer-by, a hand, a doorway)"],
        "does": "near", "how": "Cut where the frame is covered. VibeCut does not draw a wipe that follows a shape.",
        "ops": ["add_shot", "trim"], "function": "hides the cut inside something that happens in the shot"},
    "sound_on_cut": {
        "name": "The shot's own sound lands on the cut", "category": "sound",
        "needs": ["a clip with one clear sound in it (a door, a step, a splash, a clap)"],
        "does": "can", "how": "The second shot starts a frame before its own sound, with that sound kept up and nothing carried across the cut.",
        "ops": ["add_shot", "trim", "set_join", "set_shot"],
        "function": "makes the cut felt: the picture and a sound change in the same instant"},
    "rhythm": {
        "name": "A run of shots in a rhythm", "category": "timing",
        "needs": ["as many distinct, sharp moments as the run has shots"],
        "does": "can", "how": "The same number of her moments, each held for the same share of the run, scaled to her music's beat where there is one.",
        "ops": ["add_shot", "trim"], "function": "builds energy by the cutting alone"},
    "stepped": {
        "name": "Stepped motion (stop motion)", "category": "motion",
        "needs": ["a shot from a camera that does not move while something in it does, or a run of photographs taken from one spot"],
        "does": "cannot", "how": "", "ops": [], "missing": "playing a shot at a lower frame rate (each frame held); a run of very short pieces from one still shot is the nearest thing",
        "function": "makes ordinary movement look made by hand"},
    "speed_ramp": {
        "name": "Speed change inside a shot", "category": "motion",
        "needs": ["a moving shot long enough to speed through its middle"],
        "does": "can", "how": "The shot is cut in two and one part runs faster (a step, not a smooth ramp).",
        "ops": ["split", "set_shot"], "function": "skips the dull part of a movement without cutting away"},
    "sound_shape": {
        "name": "What the sound does", "category": "sound",
        "needs": ["music under the edit", "for the sound stepping out: a shot with sound of its own worth hearing"],
        "does": "can", "how": "The music is taken right down over one of her shots and brought back after it.",
        "ops": ["set_music"], "function": "a breath: the film stops pushing for a moment so the next push lands"},
    "soft_join": {
        "name": "A drawn transition", "category": "cut", "needs": ["footage past the cut on both shots, for the blend"],
        "does": "can", "how": "The same kind of transition at one cut.", "ops": ["set_transition"], "function": "marks time passing or a change of place"},
    "words": {
        "name": "Words on screen", "category": "words", "needs": ["her own words: none are written for her"],
        "does": "near", "how": "A title or caption where she puts one; the reference's lettering is never copied.", "ops": ["add_overlay"],
        "function": "says what the picture cannot"},
    "structure": {
        "name": "How it builds", "category": "story",
        "needs": ["an edit with at least as many shots as the stretch has"],
        "does": "near", "how": "Her shots are re-timed to the stretch's own shape: where it holds, where it quickens. It cannot know what her story is.",
        "ops": ["apply_style"], "function": "the order of calm and push that the stretch has"},
}


def _mmss(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:04.1f}"


def facts(tl: dict, t0: float, t1: float) -> dict:
    """Everything read between two seconds of a reference."""
    t0, t1 = max(0.0, min(t0, t1)), min(tl["source"]["duration"], max(t0, t1))
    shots = [s for s in tl["shots"] if s["t1"] > t0 and s["t0"] < t1]
    joins = [j for j in tl["joins"] if t0 <= j["t"] <= t1]
    notes = [a for a in tl["annotations"] if a["t1"] > t0 and a["t0"] < t1]
    snd = tl.get("audio") or {}
    events = [e for e in snd.get("events") or [] if t0 <= e["t"] <= t1]
    sec = [s for s in (tl.get("structure") or {}).get("sections") or [] if s["t1"] > t0 and s["t0"] < t1]
    level = (snd.get("level") or [])[int(t0):int(np.ceil(t1))]
    return {"t0": round(t0, 3), "t1": round(t1, 3), "shots": shots, "joins": joins, "annotations": notes, "sound_events": events,
            "sections": sec, "text": [x for x in tl.get("text") or [] if x["t1"] > t0 and x["t0"] < t1],
            "said": [x for x in tl.get("transcript") or [] if x["t1"] > t0 and x["t0"] < t1],
            "level": round(float(np.mean(level)), 1) if level else None, "level_ref": snd.get("level_ref"), "bpm": snd.get("bpm")}


def _pick_kind(f: dict, category: str | None) -> tuple[str, dict | None]:
    notes = [a for a in f["annotations"] if a["kind"] in KINDS]
    if category:
        notes = [a for a in notes if a["kind"] == category or KINDS[a["kind"]]["category"] == category] or notes
        if category in KINDS and not any(a["kind"] == category for a in notes):
            return category, None
    if notes:
        mid = (f["t0"] + f["t1"]) / 2
        # what a cut does comes before what the sound does there, the run it sits in, and words; then
        # the surest reading; of equals, the one nearest the middle of what was marked
        first = {"cut": 0, "motion": 0, "sound": 1, "timing": 2, "story": 3, "words": 4}
        a = min(notes, key=lambda a: (first.get(KINDS[a["kind"]]["category"], 5), -a["confidence"], abs((a["t0"] + a["t1"]) / 2 - mid)))
        return a["kind"], a
    if len(f["shots"]) >= 4:
        return "rhythm", None
    return ("structure" if f["t1"] - f["t0"] >= 12 else "rhythm"), None


def build(rid: str, tl: dict, t0: float, t1: float, reason: str = "", category: str | None = None, name: str | None = None) -> dict:
    """A technique from one stretch of one reference. Nothing from any other
    reference, or any other stretch, is in it."""
    r = reference.load(rid) or {}
    f = facts(tl, t0, t1)
    fps = tl["source"]["fps"]
    kind, note = _pick_kind(f, category)
    K = KINDS[kind]
    join = None
    if note and note.get("joins"):
        join = tl["joins"][note["joins"][0]]
    elif f["joins"]:
        mid = (f["t0"] + f["t1"]) / 2
        join = min(f["joins"], key=lambda j: abs(j["t"] - mid))
    shots = f["shots"]
    # a shot counts toward the timing when most of it, or a good part of a second, is inside what was marked
    inside = [(s, min(s["t1"], f["t1"]) - max(s["t0"], f["t0"])) for s in shots]
    durs = [round(s["dur"] if o >= 0.8 * s["dur"] else o, 3) for s, o in inside if o >= min(0.3, 0.5 * s["dur"])]
    bpm = f.get("bpm")
    a_shot = tl["shots"][join["from_shot"]] if join and join.get("from_shot") is not None else (shots[0] if shots else None)
    b_shot = tl["shots"][join["to_shot"]] if join and join.get("to_shot") is not None else (shots[-1] if shots else None)
    m = (join or {}).get("match") or {}
    js = (join or {}).get("sound") or {}
    dur = tl["source"]["duration"]
    sec = f["sections"][0] if f["sections"] else None
    ev: list[dict] = []
    if join:
        ev.append({"what": f"{join['kind']} at {_mmss(join['t'])}", "t": join["t"], "f": join["f"], "stills": join.get("stills"),
                   "numbers": {k: v for k, v in {"camera_before": join.get("out"), "camera_after": join.get("in"), "match": m or None,
                                                 "sound": js or None, "through": join.get("through")}.items() if v}})
    for a in f["annotations"]:
        ev.append({"what": a["name"], "t": a["t0"], "f": a["f0"], "t1": a["t1"], "summary": a["summary"], "numbers": a["evidence"], "confidence": a["confidence"]})
    for s in shots[:12]:
        ev.append({"what": f"shot {s['i'] + 1}", "t": s["t0"], "f": s["f0"], "t1": s["t1"], "stills": [s.get("still")],
                   "numbers": {"camera": s["camera"], "colour": s["colour"], "composition": s["composition"]}})
    behaviour = []
    if js:
        if js.get("onset_dt") is not None and abs(js["onset_dt"]) <= deepref.BEAT_TOL:
            behaviour.append(f"a sound lands {js['onset_dt'] * 1000:+.0f} ms from the cut")
        if js.get("beat_dt") is not None:
            behaviour.append("the cut is on the beat" if abs(js["beat_dt"]) <= deepref.BEAT_TOL else f"the cut is {js['beat_dt'] * 1000:+.0f} ms off the beat")
        if js.get("change_usual") and js.get("change", 0) > 1.5 * js["change_usual"]:
            behaviour.append("the sound changes with the picture")
        elif js.get("change_usual"):
            behaviour.append("the sound runs on across the cut")
    for e in f["sound_events"]:
        behaviour.append({"hit": "a hit", "drop": "a drop", "drop_out": "the sound steps out", "riser": "a rise"}[e["kind"]] + f" at {_mmss(e['t'])}")
    conf = note["confidence"] if note else (0.4 if kind in ("rhythm", "structure") else 0.2)
    tech = {
        "id": "t" + uuid.uuid4().hex[:10], "version": VERSION, "rid": rid,
        "reference": {"title": r.get("title") or tl.get("title"), "url": r.get("url"), "uploader": r.get("uploader")},
        "range": {"t0": f["t0"], "t1": f["t1"], "f0": int(round(f["t0"] * fps)), "f1": int(round(f["t1"] * fps))},
        "kind": kind, "category": K["category"], "name": (name or (note["name"] if note else K["name"])).strip()[:80],
        "reason": reason.strip()[:600],
        "read_as": note["summary"] if note else ("Nothing in this stretch was read as a named technique; what was measured there is kept."),
        "prerequisites": K["needs"],
        "motion": {"source": (join or {}).get("out") or (a_shot or {}).get("camera"), "destination": (join or {}).get("in") or (b_shot or {}).get("camera")},
        "composition": {"source": (a_shot or {}).get("composition"), "destination": (b_shot or {}).get("composition"),
                        "match": {k: m[k] for k in ("shape", "layout", "spot", "inset_next", "inset_prev", "colour_step", "luma_step") if k in m} or None,
                        "colour": {"source": (a_shot or {}).get("colour"), "destination": (b_shot or {}).get("colour")}},
        "audio": {"behaviour": behaviour, "at_cut": js or None, "events": f["sound_events"], "bpm": bpm,
                  "level_db": f["level"], "against_usual_db": round(f["level"] - f["level_ref"], 1) if f["level"] is not None and f.get("level_ref") is not None else None},
        "timing": {"seconds": round(f["t1"] - f["t0"], 3), "shots": durs,
                   "beats": [round(d / (60.0 / bpm), 2) for d in durs] if bpm else None,
                   "join_at": round(join["t"] - f["t0"], 3) if join else None,
                   "lead_s": round(join["t"] - max(a_shot["t0"], 0), 3) if join and a_shot else None,
                   "tail_s": round(b_shot["t1"] - join["t"], 3) if join and b_shot else None,
                   "transition": {"kind": join["kind"], "dur": join["dur"]} if join else None},
        "narrative": {"section": sec["name"] if sec else None, "position": round(((f["t0"] + f["t1"]) / 2) / max(dur, 1e-6), 3),
                      "function": K["function"],
                      "measured": (f"in the film's {sec['name']} ({_mmss(sec['t0'])} to {_mmss(sec['t1'])}), where shots run {sec['shot_s']} s" if sec and sec.get("shot_s") else None),
                      "said_here": [x["text"] for x in f["said"]][:4], "words_here": [x["text"] for x in f["text"]][:4]},
        "implementation": {"does": K["does"], "how": K["how"], "ops": K["ops"], "missing": K.get("missing"),
                           "transforms": _transforms(kind, join)},
        "confidence": conf,
        "confidence_means": "how far past its limit the reading is (0.5 = just past); the limits are first guesses, so this is not a probability",
        "evidence": ev, "annotations": [a["id"] for a in f["annotations"]], "saved_at": time.time(),
    }
    return tech


def _transforms(kind: str, join: dict | None) -> list[str]:
    if kind == "motion_match":
        return ["mirror the second shot when it moves the other way", f"speed either shot between {SPEED_FIX[0]}x and {SPEED_FIX[1]}x so the two movements meet"]
    if kind == "shape_match":
        return ["none: the frames are used as filmed, the cut is placed where they line up"]
    if kind == "sound_on_cut":
        return ["start the second shot a frame before its sound", "no sound carried across the cut"]
    if kind == "rhythm":
        return ["each moment trimmed to its share of the run", "onto the half-beat when the edit has music"]
    return []


def _all() -> list[dict]:
    try:
        return json.loads(SAVED.read_text())
    except (OSError, ValueError):
        return []


def _write(rows: list[dict]) -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    tmp = SAVED.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows))
    tmp.replace(SAVED)


def saved(rid: str | None = None) -> list[dict]:
    return [t for t in _all() if rid is None or t["rid"] == rid]


def get(tid: str) -> dict | None:
    return next((t for t in _all() if t["id"] == tid), None)


def save(rid: str, t0: float, t1: float, reason: str = "", category: str | None = None, name: str | None = None) -> dict:
    tl = timeline(rid)
    if not tl:
        raise ValueError("This reference hasn't been read closely yet.")
    if abs(t1 - t0) < 0.2:
        raise ValueError("Mark a stretch of at least a fifth of a second.")
    if category and category not in KINDS and category not in {k["category"] for k in KINDS.values()}:
        raise ValueError(f"not a kind of technique: {category}")
    tech = build(rid, tl, t0, t1, reason, category, name)
    with LOCK:
        _write(_all() + [tech])
    return tech


def edit(tid: str, reason: str | None = None, name: str | None = None) -> dict:
    with LOCK:
        rows = _all()
        t = next((x for x in rows if x["id"] == tid), None)
        if t is None:
            raise ValueError("no such technique")
        if reason is not None:
            t["reason"] = reason.strip()[:600]
        if name is not None and name.strip():
            t["name"] = name.strip()[:80]
        _write(rows)
    return t


def forget(tid: str) -> None:
    with LOCK:
        _write([t for t in _all() if t["id"] != tid])


# ---------------------------------------------------------------------------
# her footage, read the same way
# ---------------------------------------------------------------------------

def clip_read(rec: dict) -> dict | None:
    """One clip at 320 px (deepref.scan), kept beside it: how the camera
    moves through it, a small copy of every frame, and where its sounds are."""
    path = rec.get("path")
    if not path or not Path(path).is_file():
        return None
    d = indexer.clip_dir(rec["id"])
    f = d / f"deepref.v{deepref.VERSION}c.npz"
    if f.exists():
        z = dict(np.load(f))
        z["fps"], z["n"] = float(z["fps"]), int(z["n"])
        return z
    sc = deepref.scan(path)
    if sc["n"] < 4:
        return None
    try:
        m = media.load_audio(path)
        on = style.onsets(m)
        from cutgrammar import features
        flux = features.spectral_flux(m, 0.01).astype(np.float64)
        st = np.array([flux[max(0, int(t / 0.01) - 4):int(t / 0.01) + 2].max() if len(flux) else 0.0 for t in on])
        st = np.where(st >= deepref.HIT_OVER * float(np.median(flux)), st, 0.0) if len(st) else st      # hiss makes onsets too; a hit stands out of the sound itself
        st = st / (np.percentile(st, deepref.HIT_PCT) + 1e-9) if len(st) else st
        # how loud each one really is: strength is against the clip's own sounds, and a quiet clip's loudest is still quiet
        au = m.audio.astype(np.float64)
        lv = np.array([20 * np.log10(np.sqrt(np.mean(au[int(t * media.AUDIO_SR):int((t + 0.12) * media.AUDIO_SR)] ** 2)) + 1e-9) if int(t * media.AUDIO_SR) < len(au) else -90.0 for t in on])
    except Exception:  # noqa: BLE001 -- a clip with no sound has no onsets
        on, st, lv = np.zeros(0), np.zeros(0), np.zeros(0)
    keep = {k: v for k, v in sc.items() if isinstance(v, np.ndarray)}
    keep.update(fps=np.float32(sc["fps"]), n=np.int32(sc["n"]), onsets=np.asarray(on, np.float32), onset_strength=np.asarray(st, np.float32), onset_db=np.asarray(lv, np.float32))
    d.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(f, **keep)
    keep["fps"], keep["n"] = float(sc["fps"]), int(sc["n"])
    return keep


def _edges(tiny: np.ndarray) -> np.ndarray:
    g = deepref.grad(tiny.astype(np.float32))
    g = deepref.shrink(g, 18, 32)
    g = g - g.mean(axis=(-2, -1), keepdims=True)
    return g / (np.sqrt((g * g).sum(axis=(-2, -1), keepdims=True)) + 1e-6)


def moments(rec: dict, sc: dict) -> list[dict]:
    """Places in a clip a cut could go: every STEP_S, with how the camera is
    moving just before and just after, and whether the frame is sharp."""
    fps, n = sc["fps"], sc["n"]
    cuts, _, _ = deepref.cuts_of(sc)
    edges = [0, *cuts, n]
    soft = float(np.median(sc["sharp"]))
    w, h = (rec.get("width") or 16), (rec.get("height") or 9)
    if int(rec.get("rotation") or 0) % 180:
        w, h = h, w
    upright = bool(h > w)
    out = []
    step = max(1, int(round(STEP_S * fps)))
    for a, b in zip(edges[:-1], edges[1:]):
        for f in range(a + step, b - step, step):
            sharp = float(sc["sharp"][max(a, f - 1):f + 2].min() / (soft + 1e-6))
            held = bool(sc["diff"][max(a + 1, f - 2):f + 3].max() < deepref.HELD)
            out.append({"clip": rec["id"], "name": rec.get("name"), "f": int(f), "t": round(f / fps, 3),
                        "before": deepref.camera(sc, max(a + 1, f - deepref.NEAR_N), f), "after": deepref.camera(sc, f + 1, min(b, f + 1 + deepref.NEAR_N)),
                        "room_before": round((f - a) / fps, 3), "room_after": round((b - f) / fps, 3),
                        "sharp": round(sharp, 2), "held": held, "luma": float(sc["luma"][f]),
                        "spot": [float(sc["cx"][f]), float(sc["cy"][f])], "spread": float(sc["spread"][f]), "upright": upright})
    return out


def _still(rec: dict, t: float) -> str | None:
    """A frame of her clip at a second, as a file to show; -> its name."""
    d = ROOT / "stills"
    d.mkdir(parents=True, exist_ok=True)
    name = hashlib.sha1(f"{rec['id']}:{t:.3f}".encode()).hexdigest()[:16] + ".jpg"
    out = d / name
    if not out.exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0.0, t):.3f}", "-i", rec["path"], "-frames:v", "1",
                        "-vf", "scale=360:-2", "-q:v", "4", str(out)], capture_output=True)
    return name if out.exists() else None


def still_path(name: str) -> Path | None:
    p = ROOT / "stills" / Path(name).name
    return p if p.is_file() else None


def _side(m: dict, want: float, out: bool) -> tuple[float, float]:
    room = m["room_before"] if out else m["room_after"]
    d = max(MIN_SIDE_S, min(want, room))
    return (round(m["t"] - d, 3), m["t"]) if out else (m["t"], round(m["t"] + d, 3))


def _cand(tech: dict, a: dict, b: dict, score: float, why: str, parts: dict, fixes: list[dict], feas: str) -> dict:
    lead = (tech["timing"].get("lead_s") or LEAD_S)
    tail = (tech["timing"].get("tail_s") or LEAD_S)
    lead, tail = float(np.clip(lead, MIN_SIDE_S, 4.0)), float(np.clip(tail, MIN_SIDE_S, 4.0))
    return {"score": round(float(score), 3), "why": why, "parts": parts, "transforms": fixes, "feasibility": feas,
            "source": {"clip": a["clip"], "name": a["name"], "t": a["t"], "f": a["f"], "window": _side(a, lead, True), "camera": a["before"]},
            "destination": {"clip": b["clip"], "name": b["name"], "t": b["t"], "f": b["f"], "window": _side(b, tail, False), "camera": b["after"]}}


def _usable(m: dict, out: bool) -> bool:
    return (m["room_before"] if out else m["room_after"]) >= MIN_SIDE_S and m["sharp"] >= deepref.BLUR and not m["held"]


def _motion_pairs(tech: dict, ms: list[dict]) -> list[dict]:
    want = (tech["motion"].get("source") or {}).get("speed") or 0.5
    outs = [m for m in ms if _usable(m, True) and m["before"]["speed"] >= deepref.MOVE]
    ins = [m for m in ms if _usable(m, False) and m["after"]["speed"] >= deepref.MOVE]
    got = []
    for a in outs:
        va = np.array([a["before"]["vx"], a["before"]["vy"]])
        for b in ins:
            if a["clip"] == b["clip"]:
                continue                       # two pieces of one recording is a jump cut, not a match
            vb = np.array([b["after"]["vx"], b["after"]["vy"]])
            fixes = []
            cos = float(va @ vb / (np.linalg.norm(va) * np.linalg.norm(vb) + 1e-9))
            if cos < 0 and abs(va[0]) > 2 * abs(va[1]) and abs(vb[0]) > 2 * abs(vb[1]):
                vb = vb * np.array([-1, 1])      # a sideways move the other way: mirrored, it goes the same way
                cos = float(va @ vb / (np.linalg.norm(va) * np.linalg.norm(vb) + 1e-9))
                fixes.append({"what": "mirror the second shot", "op": {"mirror": True}, "on": "destination"})
            if cos < deepref.SAME_DIR:
                continue
            sa, sb = a["before"]["speed"], b["after"]["speed"]
            ratio = min(sa, sb) / max(sa, sb)
            if ratio < 0.8:
                k = float(np.clip(sa / sb, *SPEED_FIX))
                if abs(np.log(sa / (sb * k))) < abs(np.log(sa / sb)) - 0.05:
                    fixes.append({"what": f"play the second shot at {k:.2f}x so it moves as fast as the first", "op": {"speed": round(k, 2)}, "on": "destination"})
                    ratio = min(sa, sb * k) / max(sa, sb * k)
            if ratio < 0.4:
                continue
            near = float(np.exp(-abs(np.log(max(sa, 1e-3) / max(want, 1e-3)))))     # how like the reference's own speed
            mixed = a.get("upright") != b.get("upright")
            score = cos * ratio * (0.6 + 0.4 * near) * min(a["sharp"], b["sharp"], 1.0) * (0.92 ** len(fixes)) * (MIXED if mixed else 1.0)
            got.append(_cand(tech, a, b, score,
                             f"{a['name']} is {a['before']['kind']} at {sa:.2f} frame widths a second when it is cut; {b['name']} starts {b['after']['kind']} at {sb:.2f}"
                             + (", mirrored" if any('mirror' in x['what'] for x in fixes) else "") + ". One move over two places.",
                             {"direction": round(cos, 2), "speed_ratio": round(ratio, 2), "like_reference_speed": round(near, 2),
                              "sharp": round(min(a["sharp"], b["sharp"]), 2)}, fixes,
                             ("ready" if not fixes else "needs the changes listed") + ("; one clip is upright and the other wide, so bars show at the cut" if mixed else "")))
    return got


def _shape_pairs(tech: dict, ms: list[dict], reads: dict[str, dict], weak: bool = False) -> list[dict]:
    pick = [m for m in ms if m["sharp"] >= 0.8 and not m["held"] and m["room_before"] >= MIN_SIDE_S and m["room_after"] >= MIN_SIDE_S]
    pick = pick[::2] if len(pick) > 500 else pick
    if len(pick) < 2:
        return []
    E = np.stack([_edges(reads[m["clip"]]["tiny"][m["f"]]) for m in pick]).reshape(len(pick), -1)
    L = np.stack([deepref.shrink(reads[m["clip"]]["tiny"][m["f"]].astype(np.float32), 9, 16) for m in pick]).reshape(len(pick), -1)
    L = L - L.mean(1, keepdims=True)
    L /= np.linalg.norm(L, axis=1, keepdims=True) + 1e-6
    S, Y = E @ E.T, L @ L.T
    got = []
    ids = np.array([m["clip"] for m in pick])
    rank = S + 0.5 * Y
    rank[ids[:, None] == ids[None, :]] = -9.0        # two moments of one recording look alike and are no match
    up = np.array([bool(m.get("upright")) for m in pick])
    rank[up[:, None] != up[None, :]] = -9.0          # an upright frame and a wide one share no outline once both are on screen
    rank = np.triu(rank, 1) + np.tril(np.full_like(rank, -9.0))
    order = np.dstack(np.unravel_index(np.argsort(-rank, axis=None), S.shape))[0]
    seen: set[tuple[str, str]] = set()
    for i, j in order[:6000]:
        a, b = pick[int(i)], pick[int(j)]
        if rank[i, j] <= -9.0:
            break
        if (a["clip"], b["clip"]) in seen or (b["clip"], a["clip"]) in seen:
            continue
        shape, layout = float(S[i, j]), float(Y[i, j])
        if shape < SHAPE_OK and layout < deepref.LAYOUT and (not weak or len(got) >= 3):
            break
        seen.add((a["clip"], b["clip"]))
        if a["room_before"] < b["room_before"]:
            a, b = b, a                       # the one with more before the moment leads
        apart = float(np.hypot(a["spot"][0] - b["spot"][0], (a["spot"][1] - b["spot"][1]) * 9 / 16))
        still = float(np.exp(-4 * (a["before"]["speed"] + b["after"]["speed"])))         # a shape is read best when neither frame is smeared by a move
        score = (0.6 * max(shape, 0) / 0.6 + 0.4 * max(layout, 0)) * (0.7 + 0.3 * still)
        got.append(_cand(tech, a, b, score,
                         f"The last frame of {a['name']} and the first of {b['name']} share their outlines (edges agree {shape:.2f}) and where light and dark sit ({layout:.2f}).",
                         {"edges_agree": round(shape, 2), "layout_agree": round(layout, 2), "detail_apart": round(apart, 3)}, [],
                         "ready" if shape >= SHAPE_OK else "weak: the layout matches, the outlines only loosely"))
        if len(got) >= 60:
            break
    return got


def _frame(rec: dict, t: float, w: int = 160, h: int = 90) -> np.ndarray | None:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", rec["path"], "-frames:v", "1", "-vf", f"scale={w}:{h}",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w).astype(np.float32) if len(raw) == w * h else None


def _inset_pairs(tech: dict, ms: list[dict], reads: dict[str, dict], recs: dict[str, dict]) -> list[dict]:
    """A shot that already holds the next one, small. The tiny copies only
    say where to look (at 36 x 64 a smooth frame fits anywhere); a pair
    counts when the real frames agree, by the same limits the reference's
    own join was read with."""
    pick = [m for m in ms if m["sharp"] >= 0.8 and not m["held"] and abs(m["t"] % 1.0) < STEP_S and m["before"]["speed"] < 2 * deepref.MOVE]
    rough = []
    for a in pick:
        if not _usable(a, True):
            continue
        fa = reads[a["clip"]]["tiny"][a["f"]].astype(np.float32)
        for b in pick:
            if a["clip"] == b["clip"] or not _usable(b, False) or a.get("upright") != b.get("upright"):
                continue
            r = deepref.inset(fa, reads[b["clip"]]["tiny"][b["f"]].astype(np.float32))
            rough.append((r["fit"] - r.get("null", 0), a, b))
    rough.sort(key=lambda x: -x[0])
    got, frames = [], {}

    def fr(m):
        k = (m["clip"], m["f"])
        if k not in frames:
            frames[k] = _frame(recs[m["clip"]], m["t"])
        return frames[k]
    for _, a, b in rough[:24]:
        fa, fb = fr(a), fr(b)
        if fa is None or fb is None:
            continue
        r = deepref.inset(fa, fb)
        over = r["fit"] - r.get("null", 0)
        if r["fit"] >= INSET_OWN and over >= deepref.INSET_OVER:
            got.append(_cand(tech, a, b, r["fit"] * (0.5 + over),
                             f"The opening frame of {b['name']} is already inside {a['name']} at {r['scale']:.0%} of its size.",
                             {"fit": round(r["fit"], 2), "mirrored_fit": round(r.get("null", 0), 2), "scale": r["scale"], "at": [r["x"], r["y"]]},
                             [{"what": "a plain cut from the shot holding the picture to the place itself; the picture is not grown to full screen", "op": {}, "on": "cut"}],
                             "near: the cut can be made, the growing picture cannot"))
    return got


def _sound_pairs(tech: dict, ms: list[dict], reads: dict[str, dict], recs: dict[str, dict]) -> list[dict]:
    outs = sorted([m for m in ms if _usable(m, True)], key=lambda m: -m["sharp"])
    got = []
    for cid, sc in reads.items():
        on, st = sc.get("onsets"), sc.get("onset_strength")
        if on is None or not len(on):
            continue
        fps = sc["fps"]
        dbs = sc.get("onset_db")
        dbs = dbs.tolist() if dbs is not None and len(dbs) == len(on) else [HEARD_DB] * len(on)
        for t, s, db in sorted(zip(on.tolist(), st.tolist(), dbs), key=lambda x: -(x[1] * max(0.0, (x[2] - QUIET_DB) / (HEARD_DB - QUIET_DB))))[:3]:
            f = int(round(t * fps)) - 1
            if s < HIT_OK or db < QUIET_DB or f < 2 or (sc["n"] - f) / fps < MIN_SIDE_S:
                continue
            loud = float(np.clip((db - QUIET_DB) / (HEARD_DB - QUIET_DB), 0.0, 1.0))
            b = {"clip": cid, "name": recs[cid].get("name"), "f": f, "t": round(f / fps, 3), "before": deepref.camera(sc, max(1, f - 6), f),
                 "after": deepref.camera(sc, f + 1, min(sc["n"], f + 7)), "room_before": f / fps, "room_after": (sc["n"] - f) / fps,
                 "sharp": 1.0, "held": False}
            a = next((m for m in outs if m["clip"] != cid), None)
            if a is None:
                continue
            got.append(_cand(tech, a, b, min(s / 3, 1.0) * (0.4 + 0.6 * loud),
                             f"{b['name']} has a sharp sound of its own at {t:.2f} s ({s:.1f} times a strong onset for that clip, {db:.0f} dB). The cut goes a frame before it, so picture and sound change together.",
                             {"onset_strength": round(s, 2), "onset_at": round(t, 3), "onset_db": round(db, 1)},
                             [{"what": "the second shot's own sound turned up and the music taken down under it for a moment, nothing carried across the cut",
                               "op": {"gain": OWN_GAIN}, "on": "destination", "duck": [DUCK_S, DUCK_TO]}], "ready" if loud >= 0.5 else "weak: the sound is quiet in the clip, so it is felt as the place coming in rather than a hit"))
    return got


def _rhythm_runs(tech: dict, ms: list[dict], reads: dict[str, dict]) -> list[dict]:
    durs = [d for d in tech["timing"]["shots"] if d > 0.08][:10]
    if len(durs) < 2:
        return []
    best: dict[str, dict] = {}
    for m in ms:
        if m["held"] or m["room_after"] < max(durs) + 0.1 or m["sharp"] < 0.9:
            continue
        if m["clip"] not in best or m["sharp"] * (1 + m["after"]["speed"]) > best[m["clip"]]["sharp"] * (1 + best[m["clip"]]["after"]["speed"]):
            best[m["clip"]] = m
    pool = sorted(best.values(), key=lambda m: -m["sharp"])
    if len(pool) < 2:
        return []
    # each next shot is the one least like those already in the run
    E = {m["clip"]: _edges(reads[m["clip"]]["tiny"][m["f"]]).ravel() for m in pool}
    run = [pool[0]]
    while len(run) < len(durs) and len(run) < len(pool):
        rest = [m for m in pool if m not in run]
        run.append(min(rest, key=lambda m: max(float(E[m["clip"]] @ E[x["clip"]]) for x in run)))
    got = []
    for k in range(len(run) - 1):
        a, b = run[k], run[k + 1]
        a2 = {**a, "t": round(a["t"] + durs[k], 3), "f": a["f"] + int(durs[k] * reads[a["clip"]]["fps"]), "room_before": durs[k]}
        c = _cand(tech, a2, b, 1.0 - 0.05 * k, f"Shot {k + 1} of {len(run)} in the run: held {durs[k]:.2f} s, as the reference holds its own.",
                  {"hold_s": durs[k], "next_hold_s": durs[min(k + 1, len(durs) - 1)]}, [], "ready" if len(run) == len(durs) else f"short: {len(run)} of the {len(durs)} shots the run has")
        c["source"]["window"] = (a["t"], round(a["t"] + durs[k], 3))
        c["destination"]["window"] = (b["t"], round(b["t"] + durs[min(k + 1, len(durs) - 1)], 3))
        c["run"] = k
        got.append(c)
    return got


FALLBACK = {
    "motion_match": "No two of these clips move the same way at a place they could be cut. Film a pan or a walk that ends moving and another that starts moving the same way; until then a plain cut on a hit of the music is the honest stand-in.",
    "zoom_through": "None of these clips pushes in or pulls back at a usable moment. VibeCut's own slow push on both shots is the nearest thing, and it is slower than a zoom through.",
    "shape_match": "No two of these clips line up by shape. A plain cut between two shots with the subject in the same part of the frame is the nearest thing.",
    "inset": "None of these clips holds a picture of a place that another clip shows for real. This one has to be filmed on purpose: hold up the print, the phone or the postcard in front of the place it shows, keep it still for two seconds, then film the place from the same spot.",
    "passage": "Nothing here covers the lens at the end of a shot. Walk into the camera, or let someone pass close in front of it, and cut there.",
    "sound_on_cut": "None of these clips has one clear sound to cut on. The transition sounds VibeCut makes itself are the stand-in, and they are not the place's own sound.",
    "rhythm": "There are fewer distinct sharp moments here than the run has shots.",
    "stepped": "VibeCut cannot hold each frame of a shot, so stop motion from video isn't made. Photographs taken from one spot, brought in as photos, each held a few frames, is the way to it.",
    "speed_ramp": "No clip here moves long enough to speed through its middle.",
    "sound_shape": "This is about the edit's music, not a pair of shots: it is put on the edit once there is one.",
    "soft_join": "A drawn transition needs footage past the cut on both shots.",
    "words": "Words are hers to write.", "structure": "This is about the whole edit, not a pair of shots.",
}


def find(tech: dict, clips: dict[str, dict], top: int = TOP, stills: bool = True, progress=None, avoid: set[str] | None = None) -> dict:
    """Where this one technique could go in her footage: ranked pairs of
    moments, each with why, what would have to change, and how sure. And
    what to do when there is nowhere."""
    reads: dict[str, dict] = {}
    recs = {cid: r for cid, r in clips.items() if not r.get("photo")}
    for k, (cid, rec) in enumerate(recs.items()):
        sc = clip_read(rec)
        if sc is not None:
            reads[cid] = sc
        if progress:
            progress((k + 1) / max(1, len(recs)))
    if avoid:
        reads = {cid: sc for cid, sc in reads.items() if cid not in avoid}      # clips another technique already has
    ms = [m for cid, sc in reads.items() for m in moments(recs[cid], sc)]
    kind = tech["kind"]
    if kind == "motion_match":
        got = _motion_pairs(tech, ms)
    elif kind == "zoom_through":
        zs = [m for m in ms if abs(m["before"]["zoom"]) >= deepref.ZOOM or abs(m["after"]["zoom"]) >= deepref.ZOOM]
        got = [_cand(tech, a, b, min(abs(a["before"]["zoom"]), abs(b["after"]["zoom"])) / (3 * deepref.ZOOM),
                     f"Both {a['name']} and {b['name']} are {'pushing in' if a['before']['zoom'] > 0 else 'pulling back'} at the cut.",
                     {"zoom_out": a["before"]["zoom"], "zoom_in": b["after"]["zoom"]}, [], "ready")
               for a in zs for b in zs if a["clip"] != b["clip"] and _usable(a, True) and _usable(b, False)
               and abs(a["before"]["zoom"]) >= deepref.ZOOM and abs(b["after"]["zoom"]) >= deepref.ZOOM and a["before"]["zoom"] * b["after"]["zoom"] > 0]
    elif kind in ("shape_match", "passage"):
        got = _shape_pairs(tech, ms, reads) if kind == "shape_match" else []
    elif kind == "inset":
        got = _inset_pairs(tech, ms, reads, recs)
    elif kind == "sound_on_cut":
        got = _sound_pairs(tech, ms, reads, recs)
    elif kind == "rhythm":
        got = _rhythm_runs(tech, ms, reads)
    else:
        got = []
    # one pair per two clips, best first; a clip may not lead more than twice
    got.sort(key=lambda c: -c["score"])
    out, used, led = [], set(), {}
    for c in got:
        key = (c["source"]["clip"], c["destination"]["clip"])
        if key in used or (kind != "rhythm" and led.get(key[0], 0) >= 2):
            continue
        used.add(key)
        led[key[0]] = led.get(key[0], 0) + 1
        out.append(c)
        if len(out) >= (top if kind != "rhythm" else 12):
            break
    if kind == "rhythm":
        out.sort(key=lambda c: c.get("run", 0))
    for n, c in enumerate(out):
        c["rank"] = n + 1
        c["confidence"] = round(float(np.clip(c["score"], 0, 1)) * (0.5 + 0.5 * tech.get("confidence", 0.5)), 2)
        if stills:
            c["source"]["still"] = _still(recs[c["source"]["clip"]], max(0.0, c["source"]["t"] - 1 / 30))
            c["destination"]["still"] = _still(recs[c["destination"]["clip"]], c["destination"]["t"])
    fb = FALLBACK.get(kind, "")
    if kind in ("inset", "shape_match", "passage") and not out:
        alt = sorted(_shape_pairs({**tech, "kind": "shape_match"}, ms, reads, weak=True), key=lambda c: -c["score"])[:3]
        for n, c in enumerate(alt):
            c["rank"], c["confidence"] = n + 1, round(0.4 * float(np.clip(c["score"], 0, 1)), 2)
            c["stand_in"] = "the closest two frames by shape, a loose match" if c["parts"]["edges_agree"] < SHAPE_OK else "shape match"
            if stills:
                c["source"]["still"] = _still(recs[c["source"]["clip"]], max(0.0, c["source"]["t"] - 1 / 30))
                c["destination"]["still"] = _still(recs[c["destination"]["clip"]], c["destination"]["t"])
        return {"technique": tech["id"], "kind": kind, "candidates": [], "stand_ins": alt, "fallback": fb, "clips_read": len(reads), "moments": len(ms)}
    return {"technique": tech["id"], "kind": kind, "candidates": out, "stand_ins": [], "fallback": fb if not out else None,
            "clips_read": len(reads), "moments": len(ms)}


# ---------------------------------------------------------------------------
# onto the edit
# ---------------------------------------------------------------------------

def _shot_at(cat, clip: str, t: float):
    best = None
    for s in cat.shots.values():
        if s.clip_id == clip and s.start - 1e-3 <= t <= s.end + 1e-3:
            best = s
            break
    if best is None:
        near = [s for s in cat.shots.values() if s.clip_id == clip]
        best = min(near, key=lambda s: min(abs(s.start - t), abs(s.end - t))) if near else None
    return best


def ops_for(tech: dict, cand: dict, board: dict | None, cat) -> tuple[list[dict], list[str]]:
    """One pair as ordinary board operations: both shots at their windows,
    side by side, a plain cut between, and the changes the pair asked for.
    -> (ops, notes)."""
    from . import board as bd
    a, b = _shot_at(cat, cand["source"]["clip"], cand["source"]["t"]), _shot_at(cat, cand["destination"]["clip"], cand["destination"]["t"])
    if a is None or b is None:
        raise ValueError("One of the two clips isn't in this video's footage any more.")
    if a.id == b.id:
        raise ValueError("Both moments are in the same shot.")
    # a shot already on the edit is named by its own key there (a made board gives every entry one)
    keys: dict[str, tuple[str, str, float, float]] = {}
    beats = (board or {}).get("beats") or []
    if not beats:
        raise ValueError("Make a video first: a technique is put on an edit.")
    for bt in beats:
        for e in bt["shots"]:
            if e.get("id") and not e.get("teaser") and not e.get("freeze"):
                keys.setdefault(e["id"], (bd.key(e), bt["id"], float(e["start"]), float(e["end"])))
    wa, wb = cand["source"]["window"], cand["destination"]["window"]
    wa = (max(a.start, wa[0]), min(a.end, wa[1]))
    wb = (max(b.start, wb[0]), min(b.end, wb[1]))
    notes, ops = [], []
    if wa[1] < cand["source"]["t"] - 0.05 or wb[0] > cand["destination"]["t"] + 0.05:
        notes.append("the rough cut's shot ends before the moment, so the cut sits a little off where it was found")

    def window(k: str, old: tuple[float, float], new: tuple[float, float]) -> list[dict]:
        # the end that grows goes first, so the shot is never asked to end before it starts
        i = {"op": "trim", "shot": k, "edge": "in", "to": round(new[0], 3)}
        o = {"op": "trim", "shot": k, "edge": "out", "to": round(new[1], 3)}
        return [o, i] if new[1] > old[1] else [i, o]

    ka, home = (keys[a.id][0], keys[a.id][1]) if a.id in keys else (a.id, beats[-1]["id"])
    kb = keys[b.id][0] if b.id in keys else b.id
    if a.id in keys:
        ops += window(ka, keys[a.id][2:], wa)
    else:
        # the board takes a new shot whole when its window is under its shortest shot, so the window is set by its ends
        ops.append({"op": "add_shot", "shot": a.id, "beat": home})
        ops += window(ka, (a.start, a.end), wa)
    if b.id in keys:
        ops += window(kb, keys[b.id][2:], wb)
        ops.append({"op": "move_shot", "shot": kb, "after": ka, "beat": home})
    else:
        ops.append({"op": "add_shot", "shot": b.id, "after": ka, "beat": home})
        ops += window(kb, (b.start, b.end), wb)
    # the join after the first shot of the pair: a plain cut, whatever the look or a "for every cut" pick says
    ops.append({"op": "set_transition", "shot": ka, "kind": "cut"})
    if tech["kind"] == "sound_on_cut":
        ops.append({"op": "set_join", "shot": ka, "sound": "cut"})
    for fx in cand.get("transforms") or []:
        if fx.get("op") and fx.get("on") in ("source", "destination"):
            ops.append({"op": "set_shot", "shot": ka if fx["on"] == "source" else kb, **fx["op"]})
    return ops, notes


def weave(plan, clips: dict[str, dict], techs: list[dict], cat, say=print, only: bool = False) -> list[dict]:
    """Remix's plan with saved techniques put into it: for each technique its
    best pair that the plan can take becomes two picks side by side, their
    windows fixed (the beat fit may not move the matched frames); a run of
    shots goes in whole, last. Each technique keeps to its own shots; none
    is blended with another. The plan stays as long as it was: the weakest
    of its own picks make room. -> what was placed."""
    from . import select as sel
    placed: list[dict] = []
    taken: set[str] = set()
    before = plan.duration
    cursor = 1                      # where the next pair goes in the longest part: after its first shot, then after the pair before
    where = max(range(len(plan.sessions)), key=lambda k: len(plan.sessions[k])) if plan.sessions else None
    if where is None:
        plan.sessions.append([])
        plan.titles.append("")
        where, cursor = 0, 0
    runs: list[list] = []

    def label(tech):
        return f"{tech['name']} (from “{(tech['reference'].get('title') or 'a reference')[:40]}” at {_mmss(tech['range']['t0'])})"

    def drop(ids):
        nonlocal cursor
        for k, ss in enumerate(plan.sessions):
            if k == where:
                cursor -= sum(1 for p in ss[:cursor] if p.shot.id in ids and not p.fixed)
            ss[:] = [p for p in ss if p.shot.id not in ids or p.fixed]
        plan.hook[:] = [p for p in plan.hook if p.shot.id not in ids]

    for tech in techs:
        res = find(tech, clips, top=12, stills=False, avoid={cat.shots[x].clip_id for x in taken if x in cat.shots})
        if tech["kind"] == "rhythm" and res["candidates"]:
            run = []
            for c in res["candidates"]:
                for side in ("source", "destination"):
                    w = c[side]["window"]
                    sh = _shot_at(cat, c[side]["clip"], w[0])
                    if sh is not None and sh.id not in taken and all(sh.id != x[0].id for x in run):
                        w = (max(sh.start, w[0]), min(sh.end, w[1]))
                        if w[1] - w[0] >= 0.08:
                            run.append((sh, w))
            if len(run) >= 2:
                ids = {sh.id for sh, _ in run}
                drop(ids)
                runs.append([sel.Pick(sh, "hero", round(w[0], 3), round(w[1], 3), 1.0, f"{label(tech)}: {k + 1} of {len(run)}", fixed=True, hold="both")
                             for k, (sh, w) in enumerate(run)])
                taken |= ids
                placed.append({"technique": tech["id"], "name": tech["name"], "kind": "rhythm", "run": [sh.id for sh, _ in run],
                               "windows": [list(w) for _, w in run], "transforms": [], "score": res["candidates"][0]["score"],
                               "why": f"{len(run)} shots held {', '.join(f'{w[1] - w[0]:.2f}' for _, w in run)} s, the reference's own run",
                               "source": run[0][0].id, "destination": run[-1][0].id})
                say(f"technique: {tech['name']} -> a run of {len(run)}: " + " | ".join(sh.clip_name for sh, _ in run))
                continue
        done = False
        for c in res["candidates"]:
            a, b = _shot_at(cat, c["source"]["clip"], c["source"]["t"]), _shot_at(cat, c["destination"]["clip"], c["destination"]["t"])
            if a is None or b is None or a.id == b.id or a.id in taken or b.id in taken:
                continue
            wa = (max(a.start, c["source"]["window"][0]), min(a.end, c["source"]["window"][1]))
            wb = (max(b.start, c["destination"]["window"][0]), min(b.end, c["destination"]["window"][1]))
            # the cut must still be on the matched frames once held to the rough cut's shots
            if wa[1] - wa[0] < MIN_SIDE_S or wb[1] - wb[0] < MIN_SIDE_S or abs(wa[1] - c["source"]["t"]) > 0.04 or abs(wb[0] - c["destination"]["t"]) > 0.04:
                continue
            drop({a.id, b.id})
            pa = sel.Pick(a, "hero", round(wa[0], 3), round(wa[1], 3), 1.0, label(tech) + ": out", fixed=True, hold="out")
            pb = sel.Pick(b, "hero", round(wb[0], 3), round(wb[1], 3), 1.0, label(tech) + ": in", fixed=True, hold="in")
            s = plan.sessions[where]
            at = max(0, min(len(s), cursor))
            s[at:at] = [pa, pb]
            cursor = at + 3 if at + 2 < len(s) else at + 2      # one of the plan's own shots between two techniques, where there is one
            taken |= {a.id, b.id}
            placed.append({"technique": tech["id"], "name": tech["name"], "kind": tech["kind"], "source": a.id, "destination": b.id,
                           "windows": [list(wa), list(wb)], "why": c["why"], "transforms": c.get("transforms") or [], "score": c["score"],
                           "rank": c["rank"]})
            say(f"technique: {tech['name']} -> {a.clip_name} | {b.clip_name} ({c['score']:.2f})")
            done = True
            break
        if not done:
            why = res.get("fallback") or "The pairs found all use a shot another technique already has."
            say(f"technique: {tech['name']} -> nowhere in this footage. {why}")
            placed.append({"technique": tech["id"], "name": tech["name"], "kind": tech["kind"], "nowhere": True, "fallback": why})
    for run in runs:
        plan.sessions[-1].extend(run)                 # a run of quick shots builds toward the end
    if only:
        # nothing but what the techniques placed: a short proof of them, with no cut of Remix's own between
        plan.hook[:] = []
        plan.teaser[:] = []
        for s in plan.sessions:
            s[:] = [p for p in s if p.fixed]
        return placed
    # as long as it was: the plan's own weakest picks make room for what was put in
    own = sorted((p for s in plan.sessions for p in s if not p.fixed), key=lambda p: p.score)
    while plan.duration > before + 0.5 and own:
        p = own.pop(0)
        for s in plan.sessions:
            if p in s:
                s.remove(p)
    return placed


# ---------------------------------------------------------------------------
# questions, answered only from what was read, each answer with its seconds
# ---------------------------------------------------------------------------

def _cite(t0: float, t1: float | None, what: str) -> dict:
    return {"t0": round(float(t0), 2), "t1": round(float(t1 if t1 is not None else t0), 2), "what": what}


def ask(tl: dict, q: str) -> dict:
    """An answer from the timeline's own readings, with the seconds each part
    of it rests on. No model: it matches the question to what was measured
    and says so when the question is about something that wasn't."""
    import re
    w = q.lower()
    shots, joins, notes = tl["shots"], tl["joins"], tl["annotations"]
    snd = tl.get("audio") or {}
    cites: list[dict] = []
    out: list[str] = []
    m = re.search(r"(\d+):(\d{1,2}(?:\.\d+)?)", w) or re.search(r"\b(?:at|around|near)\s+(\d+(?:\.\d+)?)\s*(?:s|sec|seconds)?\b", w)
    if m:
        t = float(m.group(1)) * 60 + float(m.group(2)) if m.lastindex == 2 else float(m.group(1))
        f = facts(tl, max(0, t - 1.0), t + 1.0)
        s = next((x for x in shots if x["t0"] <= t < x["t1"]), None)
        if s:
            out.append(f"At {_mmss(t)} it is shot {s['i'] + 1} ({_mmss(s['t0'])} to {_mmss(s['t1'])}, {s['dur']:.2f} s): the camera is {s['camera']['kind']}, the detail sits {s['composition']['sits']}.")
            cites.append(_cite(s["t0"], s["t1"], f"shot {s['i'] + 1}"))
        for a in f["annotations"][:5]:
            out.append(f"{a['name']} ({_mmss(a['t0'])}): {a['summary']}")
            cites.append(_cite(a["t0"], a["t1"], a["name"]))
        for x in f["said"][:2]:
            out.append(f"Said: “{x['text']}”")
            cites.append(_cite(x["t0"], x["t1"], "speech"))
        return {"answer": " ".join(out) or "Nothing was read at that second.", "cites": cites, "from": "measurements"}

    def has(*ks):
        return any(k in w for k in ks)
    groups = [
        # a match cut is any cut that carries something across: a shape, a composition, or a movement
        (("match cut", "match-cut", "matched cut"), ("shape_match", "motion_match", "zoom_through"), "match cuts (a shape, a composition or a movement carried across)"),
        (("shape", "composition", "match"), ("shape_match",), "shape or composition matches"),
        (("whip", "movement", "motion", "camera move", "pan"), ("motion_match", "zoom_through"), "cuts that carry a movement across"),
        (("paper", "picture", "screen", "window", "reveal", "inside", "inset", "portal"), ("inset", "passage"), "joins where the next shot is inside the frame first"),
        (("sound", "audio", "sfx", "hit", "whoosh"), ("sound_on_cut", "sound_shape"), "things the sound does"),
        (("stop motion", "stop-motion", "stepped", "frame rate"), ("stepped",), "stretches of stepped motion"),
        (("speed", "ramp", "slow", "fast forward"), ("speed_ramp",), "speed changes inside a shot"),
        (("rhythm", "montage", "burst", "quick", "fast cut", "on the beat", "beat"), ("rhythm",), "runs of shots in a rhythm"),
        (("dissolve", "fade", "transition", "wipe"), ("soft_join", "motion_match", "inset", "passage"), "drawn or disguised transitions"),
        (("title", "text", "caption", "words on"), ("words",), "titles on screen"),
    ]
    if has("how many", "count", "number of") and has("cut", "shot"):
        d = [s["dur"] for s in shots]
        out.append(f"{len(shots)} shots and {len(joins)} joins in {_mmss(tl['source']['duration'])}: a shot lasts {np.median(d):.2f} s in the middle of the range, the shortest {min(d):.2f} s, the longest {max(d):.2f} s.")
        lo, hi = min(shots, key=lambda s: s["dur"]), max(shots, key=lambda s: s["dur"])
        cites += [_cite(lo["t0"], lo["t1"], "shortest shot"), _cite(hi["t0"], hi["t1"], "longest shot")]
    elif has("longest", "shortest", "fastest"):
        s = max(shots, key=lambda s: s["dur"]) if has("longest") else min(shots, key=lambda s: s["dur"])
        out.append(f"Shot {s['i'] + 1}, {s['dur']:.2f} s, from {_mmss(s['t0'])}.")
        cites.append(_cite(s["t0"], s["t1"], f"shot {s['i'] + 1}"))
    elif has("bpm", "tempo", "music", "drop", "song"):
        if not snd.get("have"):
            out.append("The reference has no sound that could be read.")
        else:
            out.append(f"The music keeps a steady {snd['bpm']:.0f} BPM." if snd.get("bpm") else "No steady tempo was found, so nothing is said about the beat.")
            for e in [e for e in snd.get("events") or [] if e["kind"] in ("drop", "drop_out", "riser")][:6]:
                out.append({"drop": "A drop", "drop_out": "The sound steps out", "riser": "A rise"}[e["kind"]] + f" at {_mmss(e['t'])}.")
                cites.append(_cite(e["t"], e.get("t1"), e["kind"]))
            onb = [a for a in notes if a["name"] == "Cuts on the beat"]
            for a in onb[:3]:
                out.append(a["summary"])
                cites.append(_cite(a["t0"], a["t1"], a["name"]))
    elif has("structure", "build", "story", "arc", "emotion", "feel", "peak", "climax"):
        for s in (tl.get("structure") or {}).get("sections") or []:
            out.append(f"{s['name'].capitalize()} {_mmss(s['t0'])} to {_mmss(s['t1'])}: {s['shots']} shots" + (f" of about {s['shot_s']} s" if s.get("shot_s") else "") + f", intensity {s['intensity']:+.2f}.")
            cites.append(_cite(s["t0"], s["t1"], s["name"]))
        out.append("This is how hard it cuts, moves and sounds, second by second. What the film means, or why it moves someone, was not read: that needs a person, or a model you switch on.")
    elif has("opening", "hook", "start", "first"):
        f = facts(tl, 0, min(6.0, tl["source"]["duration"]))
        s0 = shots[0]
        out.append(f"It opens on a shot held {s0['dur']:.2f} s with the camera {s0['camera']['kind']}; {len(f['joins'])} cuts in the first six seconds.")
        cites.append(_cite(0, s0["t1"], "opening shot"))
        for a in f["annotations"][:4]:
            out.append(f"{a['name']} at {_mmss(a['t0'])}.")
            cites.append(_cite(a["t0"], a["t1"], a["name"]))
        out.append("Whether that works on a viewer is a judgement, and nothing here judges.")
    elif has("say", "said", "transcript", "spoken", "talk", "voice"):
        if not tl.get("transcript_read"):
            out.append("What is said wasn't read: " + (tl.get("transcript_why_not") or "speech is heard only on a Mac that has the recogniser") + ".")
        elif not tl["transcript"]:
            out.append("Nobody was heard speaking.")
        else:
            words = [x for x in re.findall(r"[a-z']+", w) if len(x) > 3 and x not in ("what", "said", "says", "does", "when", "where", "transcript", "spoken", "about")]
            hits = [x for x in tl["transcript"] if any(k in x["text"].lower() for k in words)] or tl["transcript"][:5]
            for x in hits[:6]:
                out.append(f"{_mmss(x['t0'])}: “{x['text']}”")
                cites.append(_cite(x["t0"], x["t1"], "speech"))
    else:
        for keys, kinds, label in groups:
            if has(*keys):
                got = [a for a in notes if a["kind"] in kinds]
                if not got:
                    out.append(f"No {label} were read in this reference.")
                else:
                    out.append(f"{len(got)} {label}:")
                    for a in sorted(got, key=lambda a: -a["confidence"])[:6]:
                        out.append(f"{_mmss(a['t0'])} {a['name']} ({a['confidence']:.2f}).")
                        cites.append(_cite(a["t0"], a["t1"], a["name"]))
                break
    if has("recreate", "how do i", "how would i", "how can i", "make this", "do this"):
        kinds = {a["kind"] for a in notes if any(c["t0"] <= a["t0"] <= c["t1"] or a["t0"] <= c["t0"] <= a["t1"] for c in cites)} or {a["kind"] for a in notes[:3]}
        for k in list(kinds)[:3]:
            K = KINDS.get(k)
            if K:
                out.append(f"To make “{K['name'].lower()}” you need " + "; ".join(K["needs"]) + ". " + ({"can": "VibeCut does this: ", "near": "VibeCut comes close: ", "cannot": "VibeCut can't do this yet: "}[K["does"]] + (K["how"] or K.get("missing") or "")))
    if not out:
        return {"answer": "I can't answer that from what was measured. I can say how many shots there are, what happens at a time (“what happens at 0:42”), "
                          "where the match cuts, carried movements, sound hits, drops and titles are, how it builds, and what is said.",
                "cites": [], "from": "nothing"}
    return {"answer": " ".join(out), "cites": cites, "from": "measurements"}
