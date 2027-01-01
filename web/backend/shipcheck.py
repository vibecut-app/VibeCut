"""The check of the rendered file: what should never ship.

Everything else that checks an edit checks its *plan* -- each cut
(seams.py), each caption (overlays.check), the contact sheets the AI looks
at (selfcheck.py). None of them looks at the file the export wrote, and
that file is the only thing a viewer ever sees. A decoder that hiccups, a
caption frame that never reached the encoder, a mix that ran past full
scale: the plan is fine and the video is not.

So after an export this reads the file once (cutgrammar/rendered.py: the
picture small, the sound in short windows) and holds it against what the
export was meant to be:

- **keep** runs inside the export, just before its working folder goes:
  it notes the transitions as they were rendered, the mix as it was
  written (its level over time, where it ran past full scale, how the
  music sat against the voice), and a small copy of each caption frame the
  check will look for.
- **expect** takes what the browser drew: each caption and graphic, its
  words, when, and the box it was drawn in.
- **check** reads the file and writes the report: a short list in plain
  words, each with its time and the numbers behind it.

It reports. It never changes the edit: a note that is the edit's doing
(a caption too near the edge, music over a voice) says what usually
helps, in words. The one repair is exporting again, offered only when the
*file* is wrong and the edit is fine -- a new file from the same edit
changes nothing the creator made.

A check the file can't support is listed as not checked, never as fine.
Every limit here is a prior: nothing has been calibrated on real exports.
"""

from __future__ import annotations

import os
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from cutgrammar import rendered as rd

from . import audiomix, overlays

FPS = audiomix.FPS
ENV_S = 0.05            # the mix's level is kept in windows this long

# ---- limits, all priors ---------------------------------------------------
LENGTH_TOL = 2          # frames the file may differ from the edit by
AV_TOL_S = 0.1          # how far the sound's length may be from the picture's
DARK_FILMED = 0.6       # the clip this dark there: a darker frame is its own night, graded [prior]
KEPT_LIGHT = 0.1        # ...as long as the file keeps this share of the clip's light: a grade darkens
                        # a night, it doesn't take it to nothing (cycle 8: 1 s painted black over a
                        # night shot at 60% dark was excused as the clip's own) [prior]
REPEAT_MIN = 15         # frames (0.5 s) of the same picture again before it is said [prior]
SAME_SECONDS_S = 0.5    # the same clip twice within this of its own seconds is the edit's repeat [prior]
SAME_VIEW_RMS = 4.0     # the clip itself this alike (of 255, 32x18) at two moments: one view filmed twice [prior]
FROZEN_MIN = 8          # frames a picture must stick for before it's a fault (~1/4 s)
STILL_SRC = 0.5         # a source stretch that changes less than this is a still scene
SEP_MIN = 8.0           # two shots less different than this (0-255) can't be told apart at a cut
SOUND_ON_DB = -50.0     # the mix louder than this: the edit has sound here
SILENT_S = 0.3          # digital silence this long where the edit has sound
OVER_OK_DB = 1.0        # the mix this far past full scale bends under it unheard; past it, squashed [prior]
CLIP_FEW = 6            # clipped samples under this aren't heard
CLIP_MANY = 200         # ...over this they are a crackle
LOUD_TARGET = -14.0     # what a levelled mix asks for (audiomix.write_wav)
LOUD_TOL = 2.0          # LU the file may sit from the level asked
MUX_TOL = 1.0           # LU the file may sit from the mix that went into it
VOICE_MARGIN_DB = 6.0   # a voice should sit at least this far over the music
TALK_MAX = 0.5          # a duck at or under this share is the music stepping under a voice
GAP_MS = 40.0           # a hole at a join longer than its own micro-fade
CLICK_DB = 14.0         # a step at a join this far over the sound around it
CLICK_STEP = 0.03       # ...and at least this large (share of full scale)
EDGE = 0.005            # a caption box this far past the frame is cut off
MATCH = 0.6             # share of a caption's pixels the file must agree with
MATCH_TOL = 30          # brightness slack for the encoder and the small frame (0-255)
INK = 0.5               # a caption pixel this opaque is looked at
MAX_LOOKS = 200         # captions looked for in the file per check
BRIEF_S = 0.25          # on screen for less than this, nobody sees it: its entrance has barely begun
OVERLAP = 0.1           # two captions sharing this much of the smaller one overlap
# effects that change whole frames by design: black, frozen and cut checks skip their shots
LOUD_FX = {"flash", "strobe", "glitch", "old_film", "disco", "vhs", "shake", "pulse"}


def clock(t: float) -> str:
    t = max(0.0, float(t))
    return f"{int(t // 60)}:{int(t % 60):02d}"


def _s(n: int) -> str:
    return "" if n == 1 else "s"


# --------------------------------------------------------------------------
# what the export was meant to be
# --------------------------------------------------------------------------

def expect(job, drawn: list[dict] | None, left: dict | None, safe: dict | None = None) -> None:
    """What the browser drew, as it reported it at start: each caption and
    graphic ({id, what: words | art, kind, name (what the app calls a
    graphic), text, start, end, box: [x, y, w, h] in shares of the frame or
    None, speech, placed}), what the creator
    switched off for this export (`left`), and the safe area it laid the
    words out in (shares: l, t, r, b)."""
    clean = []
    for d in drawn or []:
        try:
            box = [float(v) for v in d["box"]] if d.get("box") else None
            clean.append({"id": str(d.get("id")), "what": "art" if d.get("what") == "art" else "words",
                          "kind": str(d.get("kind") or ""), "name": str(d.get("name") or "")[:60], "text": str(d.get("text") or "")[:200],
                          "start": float(d["start"]), "end": float(d["end"]),
                          "box": box if box and len(box) == 4 else None,
                          "speech": bool(d.get("speech")), "placed": bool(d.get("placed"))})
        except (KeyError, TypeError, ValueError):
            continue
    job.expect = {"drawn": clean, "left": dict(left or {}),
                  "safe": {k: float(v) for k, v in (safe or {}).items() if k in ("l", "t", "r", "b")} or None}


def keep(job, plan: list[dict], buf: np.ndarray, wav: Path, stems: dict | None,
         raw: np.ndarray | None = None) -> None:
    """Called by the export while its working folder still exists. Never
    raises: a check that can't be prepared must not cost the creator the
    export. `buf` is the mix as written; `raw` the mix before its peaks were
    kept under full scale (audiomix.safe_peak), where the edit's own overs
    are read."""
    try:
        job.ship = _keep(job, plan, buf, wav, stems or {}, raw)
    except Exception as e:  # noqa: BLE001
        job.ship = {"error": str(e)}


def _env(x: np.ndarray) -> np.ndarray:
    """Level per ENV_S window of an (n, 2) buffer, linear."""
    w = int(audiomix.SR * ENV_S)
    k = len(x) // w
    if not k:
        return np.zeros(0, np.float32)
    return np.sqrt((x[:k * w].astype(np.float64) ** 2).reshape(k, w, -1).mean(axis=(1, 2))).astype(np.float32)


def _keep(job, plan: list[dict], buf: np.ndarray, wav: Path, stems: dict, raw: np.ndarray | None = None) -> dict:
    sr = audiomix.SR
    ship: dict = {"plan": [{k: p.get(k) for k in ("head", "tail", "fade_in", "fade_out", "blend")} for p in plan],
                  "level": bool((job.mix or {}).get("level")) and bool(job.music)}
    # the mix as written: its level over time, and its loudness
    ship["env"] = _env(_read_wav(wav))
    from cutgrammar.media import loudness_lufs
    ship["mix_lufs"] = loudness_lufs(str(wav))
    # where the mix itself ran past full scale (write_wav cuts it off there)
    # Since 2026-12-06 the export bends peaks under full scale, so the file
    # never crackles from them; an edit that pushes OVER_OK_DB past it is
    # still squashed audibly, so those overs are read from the mix before.
    src = raw if raw is not None and len(raw) == len(buf) else buf
    line = 10 ** (OVER_OK_DB / 20) if raw is not None else 1.0
    over = np.abs(src).max(axis=1) > line if len(src) else np.zeros(0, bool)
    ship["over"] = []
    for a, b in rd._runs(over):
        ev = {"start": a / sr, "end": b / sr, "samples": b - a, "over_db": rd.db(float(np.abs(src[a:b]).max()))}
        if ship["over"] and ev["start"] - ship["over"][-1]["end"] <= 0.05:
            last = ship["over"][-1]
            last.update(end=ev["end"], samples=last["samples"] + ev["samples"], over_db=max(last["over_db"], ev["over_db"]))
        else:
            ship["over"].append(ev)
    # the music against the voice it was told to sit under
    music = stems.get("music")
    ship["music"] = {"asked": bool(job.music), "heard": bool(music is not None and float(np.abs(music).max()) > 1e-4)}
    ship["talk"] = []
    if music is not None:
        rest = buf - music
        for a, b, g in stems.get("talk") or []:
            if float(g) > TALK_MAX or b - a < 0.3:
                continue
            i, j = max(0, int(a * sr)), min(len(buf), int(b * sr))
            if j - i < int(0.3 * sr):
                continue
            v = rd.db(float(np.sqrt((rest[i:j].astype(np.float64) ** 2).mean())))
            m = rd.db(float(np.sqrt((music[i:j].astype(np.float64) ** 2).mean())))
            ship["talk"].append({"start": round(float(a), 3), "end": round(float(b), 3), "voice_db": v, "music_db": m})
    # strips and takes the edit has: can each be read?
    ship["strips"] = []
    snd = job.sound or {}
    for st in snd.get("strips") or []:
        path = st.get("path") or ((job.clips.get(st.get("clip_id")) or {}).get("path"))
        dur = (float(st["src"][1]) - float(st["src"][0])) / float(st.get("speed") or 1.0)
        ship["strips"].append({"what": "voiceover" if st.get("path") else "sound strip", "start": float(st["at"]),
                               "end": float(st["at"]) + dur, "name": os.path.basename(path or ""),
                               "ok": bool(path and audiomix.decode(path) is not None), "gain": float(st.get("gain", 1.0))})
    for v in snd.get("voice") or []:
        got = audiomix.decode(v["path"]) if os.path.isfile(v.get("path", "")) else None
        ship["strips"].append({"what": "voice recording", "start": float(v["at"]),
                               "end": float(v["at"]) + (len(got) / sr if got is not None else 0.0),
                               "name": os.path.basename(v.get("path", "")), "ok": got is not None,
                               "gain": float(v.get("gain", 1.0))})
    # the caption frames the check will look for, small
    ship["looks"], ship["pngs"] = _looks(job)
    ship["schedule"] = [dict(s) for s in job.schedule]
    return ship


def _read_wav(path: Path) -> np.ndarray:
    import wave
    with wave.open(str(path), "rb") as w:
        raw = w.readframes(w.getnframes())
        ch = w.getnchannels()
    return (np.frombuffer(raw, "<i2").astype(np.float32) / 32768.0).reshape(-1, ch)


def _frame_at(schedule: list[dict], t: float):
    """The caption frame on screen at t: its number, None for blank."""
    for s in schedule:
        if s["start"] - 1e-6 <= t < s["end"] - 1e-6:
            return s["frame"]
    return None


def _starts(items: list[dict]) -> list[int]:
    out, at = [], 0
    for it in items:
        out.append(at)
        at += it["frames"]
    return out + [at]


def _looks(job) -> tuple[list[dict], dict]:
    """Which moments of the file to hold against which caption frame.

    With the browser's list: one per caption or graphic, at the middle of
    its time on screen. Without it (an export started some other way): one
    per held frame of the schedule, longest first. Each look also names a
    `control` frame nearby where nothing is drawn, so the check can tell
    "the words are there" from "the picture is that colour anyway"."""
    sched = job.schedule
    total_f = sum(it["frames"] for it in job.items)
    drawn = (getattr(job, "expect", None) or {}).get("drawn") or []
    looks: list[dict] = []
    if drawn:
        for d in drawn[:MAX_LOOKS]:
            a, z = max(0.0, d["start"]), min(d["end"], total_f / FPS)
            if z <= a:
                continue
            f = min(total_f - 1, int(round((a + z) / 2 * FPS)))
            looks.append({"id": d["id"], "f": f, "png": _frame_at(sched, (f + 0.5) / FPS), "a": a, "z": z})
    else:
        held = sorted((s for s in sched if s["frame"] is not None and s["end"] - s["start"] >= 0.2),
                      key=lambda s: s["start"] - s["end"])[:40]
        for s in sorted(held, key=lambda s: s["start"]):
            f = min(total_f - 1, int(round((s["start"] + s["end"]) / 2 * FPS)))
            looks.append({"id": None, "f": f, "png": s["frame"], "a": s["start"], "z": s["end"]})
    starts = _starts(job.items)

    def shot_of(f: int) -> int:
        return max(0, int(np.searchsorted(starts, f, side="right")) - 1)

    for lk in looks:
        lk["control"] = None
        # the nearest frame with nothing drawn, in the same shot if there is one
        cands = []
        for step in range(2, 4 * FPS):
            for f in (int(round(lk["a"] * FPS)) - step, int(round(lk["z"] * FPS)) + step):
                if 0 <= f < total_f and _frame_at(sched, (f + 0.5) / FPS) is None:
                    cands.append((shot_of(f) != shot_of(lk["f"]), abs(f - lk["f"]), f))
            if any(not c[0] for c in cands):
                break
        if cands:
            lk["control"] = min(cands)[2]
    aw, ah = rd.analysis_size(job.size["w"], job.size["h"])
    pngs: dict = {}
    from . import export
    lut = "" if getattr(job, "sdr", True) else export.words_lut(job.items, job.clips)    # as the export laid them on
    for n in {lk["png"] for lk in looks if lk["png"] is not None}:
        p = job.dir / "frames" / f"{n:05d}.png"
        # premultiplied, so a pixel half covered by white reads half white
        raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(p),
                              "-vf", f"format=rgba{lut},premultiply=inplace=1,scale={aw}:{ah}:flags=area",
                              "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-"], capture_output=True).stdout
        if len(raw) == aw * ah * 4:
            pngs[n] = np.frombuffer(raw, np.uint8).reshape(ah, aw, 4).copy()
    return looks, pngs


# --------------------------------------------------------------------------
# the check
# --------------------------------------------------------------------------

@dataclass
class Check:
    job: str
    stage: str = "checking"      # checking | done | error
    report: dict | None = None
    error: str | None = None
    started: float = field(default_factory=time.time)
    logged: bool = False
    after: str | None = None     # the export this one was made again for

    def public(self) -> dict:
        return {"job": self.job, "stage": self.stage, "report": self.report, "error": self.error}


CHECKS: dict[str, Check] = {}


def start(job, after: str | None = None) -> Check:
    """Check this export's file in the background, once."""
    c = CHECKS.get(job.id)
    if c is not None:
        return c
    c = CHECKS[job.id] = Check(job=job.id, after=after if after in CHECKS else None)

    def run() -> None:
        try:
            rep = check(job)
            prev = CHECKS.get(c.after or "")
            if prev is not None and prev.report:
                rep["again"] = _again(prev.report, rep)
            c.report, c.stage = rep, "done"
        except Exception as e:  # noqa: BLE001 -- said to the creator, the export itself stands
            c.error, c.stage = str(e), "error"
    threading.Thread(target=run, daemon=True).start()
    return c


def _again(before: dict, now: dict) -> dict:
    """An export made again because its file was wrong: is it right now?"""
    was = sorted({n["check"] for n in before["notes"] if n["whose"] == "file"})
    still = sorted({n["check"] for n in now["notes"] if n["whose"] == "file"} & set(was))
    if not still:
        line = "Exported again, and this file doesn't have what the first one did. The first file is still in the folder."
    else:
        line = ("Exported again and the same thing is in this file too, so it isn't a one-off. "
                "Both files are in the folder; nothing in your edit was changed.")
    return {"fixed": not still, "was": was, "still": still, "line": line}


def event(job, c: Check, n: int | None) -> dict:
    """The check as it goes on the project's record (kind `ship_check`):
    what fired with its number, what couldn't be checked -- for calibration."""
    rep = c.report or {}
    return {"kind": "ship_check", "at": time.time(), "export": n, "job": job.id,
            "seconds": round(time.time() - c.started, 1), "verdict": rep.get("verdict"),
            "notes": [{"check": x["check"], "t": x["t"], "value": x.get("value"), "unit": x.get("unit"),
                       "verdict": x["verdict"], "whose": x["whose"]} for x in rep.get("notes", [])],
            "checked": [x["key"] for x in rep.get("checked", [])], "unchecked": [x["key"] for x in rep.get("unchecked", [])],
            "measured": rep.get("measured"), "repair": bool((rep.get("repair") or {}).get("can")),
            "again": (rep.get("again") or {}).get("fixed"), "planned": rep.get("planned"), "error": c.error}


def check(job, path: str | None = None) -> dict:
    """Read the export's file and hold it against the export. `path`: a
    file to check in its place (the tests' damaged copies)."""
    path = path or job.path
    if not path or not os.path.isfile(path):
        raise ValueError("The file isn't where it was saved any more, so there's nothing to check.")
    ship = getattr(job, "ship", None) or {}
    planned = bool(ship) and "error" not in ship and bool(job.items) and "frames" in job.items[0]
    looks = ship.get("looks") or [] if planned else []
    want = {lk["f"] for lk in looks} | {lk["control"] for lk in looks if lk.get("control") is not None}
    r = rd.read(path, want)
    out = _Report(job, r, ship if planned else {}, planned)
    _file(out)
    _picture(out)
    _sound(out)
    _words(out)
    _missing(out)
    return out.done()


class _Report:
    def __init__(self, job, r: rd.Rendered, ship: dict, planned: bool) -> None:
        self.job, self.r, self.ship, self.planned = job, r, ship, planned
        self.notes: list[dict] = []
        self.checked: list[dict] = []
        self.unchecked: list[dict] = []
        self.left: list[str] = []
        self.starts = _starts(job.items) if planned else []

    def note(self, t: float, kind: str, check: str, verdict: str, title: str, lines: list[str],
             whose: str, helps: str | None = None, value: float | None = None, unit: str = "",
             whole: bool = False) -> None:
        """`whole`: about the file as a whole, not a moment of it."""
        self.notes.append({"t": round(max(0.0, float(t)), 2), "at": "all" if whole else clock(t), "kind": kind, "check": check,
                           "verdict": verdict, "title": title, "lines": lines, "helps": [helps] if helps else [],
                           "whose": whose, "value": None if value is None else round(float(value), 3), "unit": unit})

    def ok(self, key: str, label: str) -> None:
        self.checked.append({"key": key, "label": label})

    def skip(self, key: str, label: str) -> None:
        self.unchecked.append({"key": key, "label": label})

    def shot(self, f: int) -> int:
        """The item of the edit frame f belongs to."""
        return min(len(self.job.items) - 1, max(0, int(np.searchsorted(self.starts, f, side="right")) - 1))

    def n_of(self, k: int) -> str:
        n = self.job.items[k].get("n")
        return f"shot {n}" if n else "a gap" if self.job.items[k].get("kind") == "gap" else "a shot"

    def done(self) -> dict:
        rank = {"bad": 2, "warn": 1}
        self.notes.sort(key=lambda n: (n["t"], -rank.get(n["verdict"], 0)))
        bad = sum(1 for n in self.notes if n["verdict"] == "bad")
        file_bad = [n for n in self.notes if n["whose"] == "file" and n["verdict"] == "bad"]
        if not self.notes:
            head = f"Nothing in the file that shouldn't ship, by {len(self.checked)} check{_s(len(self.checked))}."
        else:
            k = len(self.notes)
            head = (f"{k} thing{_s(k)} to look at before you post"
                    + (f"; {bad} would be noticed." if bad else "."))
        r = self.r
        return {"headline": head, "verdict": "bad" if bad else "warn" if self.notes else "ok",
                "notes": self.notes, "checked": self.checked, "unchecked": self.unchecked, "left": self.left,
                "planned": self.planned,
                "measured": {"w": r.w, "h": r.h, "frames": r.n, "seconds": round(r.n / FPS, 3), "lufs": r.lufs,
                             "true_peak": r.true_peak, "sound_seconds": round(r.audio_s, 3)},
                "repair": {"can": bool(file_bad),
                           "why": ("The file came out wrong where your edit is fine, which exporting again usually "
                                   "puts right. It makes a new file; nothing in your edit changes.") if file_bad else None},
                "priors": "Every limit behind these checks is a first guess, not yet measured on real exports: "
                          "a note says where to look."}


# ---- the file itself ------------------------------------------------------

def _file(o: _Report) -> None:
    job, r = o.job, o.r
    W, H = (job.size or {}).get("w"), (job.size or {}).get("h")
    if W and H:
        if (r.w, r.h) != (W, H):
            turned = (r.w > r.h) != (W > H)
            o.note(0, "picture", "frame_size", "bad", "The picture is the wrong size",
                   [f"The file is {r.w}×{r.h}; this export was for {W}×{H}"
                    + (", so it would play on its side or with bars." if turned else ".")], "file",
                   value=r.w / max(r.h, 1), unit="aspect", whole=True)
        else:
            o.ok("frame_size", f"Frame size ({r.w}×{r.h})")
    else:
        o.skip("frame_size", "Frame size: what was asked for isn't on record")
    want = int(round(float(job.total or 0) * FPS))
    if want:
        d = r.n - want
        if abs(d) > LENGTH_TOL:
            o.note(max(0.0, min(r.n, want) / FPS - 1), "picture", "length", "bad",
                   "The video is " + ("longer" if d > 0 else "shorter") + " than your edit",
                   [f"The file has {r.n} frames ({r.n / FPS:.2f} s); the edit is {want} ({want / FPS:.2f} s): "
                    f"{abs(d)} frame{_s(abs(d))} {'more' if d > 0 else 'missing'}."], "file", value=d, unit="frames")
        else:
            o.ok("length", f"Length ({r.n / FPS:.2f} s, as the edit)")
    else:
        o.skip("length", "Length: the edit's length isn't on record")
    if not r.has_audio:
        o.note(0, "sound", "no_sound", "bad", "The file has no sound at all",
               ["There is no sound track in the file."], "file", whole=True)
    elif abs(r.audio_s - r.n / FPS) > AV_TOL_S:
        d = r.audio_s - r.n / FPS
        o.note(max(0.0, min(r.audio_s, r.n / FPS) - 1), "sound", "sound_length", "warn",
               "The sound " + ("runs on after" if d > 0 else "stops before") + " the picture",
               [f"The sound is {r.audio_s:.2f} s, the picture {r.n / FPS:.2f} s ({abs(d):.2f} s apart)."], "file",
               value=d, unit="s")


# ---- the picture ----------------------------------------------------------

def _source_gray(clip: dict, t: float, dur: float = 0.0) -> np.ndarray | None:
    """The clip itself at a moment, tiny: one frame, or `dur` seconds of
    them. Only ever read for a stretch the file already looks wrong in, to
    ask whether the footage is like that too."""
    try:
        args = ["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{max(0.0, t):.3f}"]
        if dur:
            args += ["-t", f"{dur:.3f}"]
        args += ["-i", clip["path"], "-vf", f"scale=32:18:flags=area,fps={FPS}"]
        if not dur:
            args += ["-frames:v", "1"]
        raw = subprocess.run(args + ["-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, timeout=60).stdout
        k = len(raw) // (32 * 18)
        return np.frombuffer(raw[:k * 32 * 18], np.uint8).reshape(k, 18, 32) if k else None
    except (OSError, subprocess.SubprocessError, KeyError):
        return None


def _src_time(it: dict, into_frames: int) -> float:
    sp = float(it.get("speed") or 1.0)
    if it.get("reverse"):
        return float(it["src_end"]) - into_frames / FPS * sp
    return float(it["src_start"]) + into_frames / FPS * sp


def _meant_black(o: _Report) -> np.ndarray:
    """Frames the edit itself makes dark: gaps, and fades to or from black."""
    n = o.starts[-1]
    meant = np.zeros(max(n, o.r.n), bool)
    for k, it in enumerate(o.job.items):
        a, z = o.starts[k], o.starts[k + 1]
        p = o.ship["plan"][k] if k < len(o.ship["plan"]) else {}
        if it.get("kind") != "shot":
            meant[a:z] = True
        if p.get("fade_in"):
            meant[a:a + int(p["fade_in"][0]) + 2] = True
        if p.get("fade_out"):
            meant[max(a, z - int(p["fade_out"][0]) - 2):z] = True
    return meant


def _picture(o: _Report) -> None:
    job, r = o.job, o.r
    if not o.planned:
        # the file alone can't say which black frames were asked for
        runs = [x for x in rd.black_runs(r, 2) if 0 < x["a"] and x["b"] < r.n]
        for x in runs[:5]:
            o.note(x["a"] / FPS, "picture", "black", "warn", "The picture goes black",
                   [f"Black for {(x['b'] - x['a']) / FPS:.2f} s ({x['b'] - x['a']} frames). From the file alone "
                    "it can't be told whether that is a fade or a gap you put there."], "unknown",
                   value=(x["b"] - x["a"]) / FPS, unit="s")
        if not runs:
            o.ok("black", "Black frames in the middle of the video")
        o.skip("frozen", "A stuck picture: needs the export's own plan, gone since the app was restarted")
        o.skip("cut_frame", "Cuts on their frame: needs the export's own plan")
        return
    items, starts = job.items, o.starts
    meant = _meant_black(o)
    fx = [bool(it.get("effect") in LOUD_FX) for it in items]

    # 1. black where the edit has footage
    found = in_clip = 0
    blacked: list[tuple[int, int]] = []     # said here; a cut beside one isn't judged on top of it
    for x in rd.black_runs(r):
        a, b = x["a"], min(x["b"], len(meant))
        bad = [f for f in range(a, b) if not meant[f]]
        if not bad:
            continue
        a, b = bad[0], bad[-1] + 1
        k = o.shot(a)
        it = items[k]
        if fx[k]:
            continue
        clip = job.clips.get(it.get("clip_id") or "")
        src = _source_gray(clip, _src_time(it, (a + b) // 2 - starts[k])) if clip and not it.get("freeze") else None
        src_dark = float((src[0] <= rd.BLACK).mean()) if src is not None else 0.0
        if src_dark >= DARK_FILMED and (src_dark >= rd.BLACK_SHARE
                                        or float(r.luma[a:b].mean()) >= KEPT_LIGHT * float(src[0].mean())):
            # the footage is (nearly) black there: what was filmed. A look's grade
            # takes a dark night a little darker, so the clip is held to a lower
            # line than the file (bench 2026-12-06: a fire pit at night, 0.86-0.93
            # of the graded picture black, was told "a flash of black").
            in_clip += 1
            continue
        found += 1
        blacked.append((a, b))
        n = b - a
        at_cut = min((abs(a - starts[k]), abs(b - starts[k + 1])))
        where = (f"at the cut {'into' if abs(a - starts[k]) <= 2 else 'out of'} {o.n_of(k)}" if at_cut <= 2 and n <= 6
                 else f"inside {o.n_of(k)}")
        lines = [f"{n} black frame{_s(n)} ({n / FPS:.2f} s) {where}."]
        if src is not None:
            lines.append(f"The clip isn't black there (its brightness is {float(src[0].mean()):.0f} of 255), "
                         "and the edit has no fade at that point.")
        o.note(a / FPS, "picture", "black", "bad",
               "A flash of black" if n <= 6 else "The picture goes black", lines, "file", value=n / FPS, unit="s")
    if not found:
        o.ok("black", "Black frames where the edit has footage"
             + (f" ({in_clip} dark stretch{'es' * (in_clip != 1)} are the clip's own)" if in_clip else ""))

    # 2. a picture that sticks while the clip keeps moving
    found = skipped = 0
    for x in rd.frozen_runs(r, FROZEN_MIN):
        k = o.shot(x["a"])
        it = items[k]
        a, b = max(x["a"], starts[k]), min(x["b"], starts[k + 1])
        if b - a < FROZEN_MIN or it.get("kind") != "shot" or it.get("freeze") or fx[k]:
            continue
        if float(r.dark[a:b].mean()) >= rd.BLACK_SHARE:
            continue          # black, said above
        hold = FPS / (float((job.clips.get(it["clip_id"]) or {}).get("fps") or FPS) * float(it.get("speed") or 1.0))
        if b - a < 3 * hold:
            continue          # slow motion holds each frame; that's the edit
        clip = job.clips.get(it["clip_id"])
        t0 = _src_time(it, a - starts[k])
        t1 = _src_time(it, b - starts[k])
        src = _source_gray(clip, min(t0, t1), abs(t1 - t0)) if clip else None
        if src is None or len(src) < 3:
            skipped += 1
            continue
        moving = float(np.abs(np.diff(src.astype(np.int16), axis=0)).mean(axis=(1, 2)).max())
        if moving < STILL_SRC:
            continue          # the scene is still in the clip too
        found += 1
        n = b - a
        o.note(a / FPS, "picture", "frozen", "bad", "The picture sticks",
               [f"The same frame for {n / FPS:.2f} s ({n} frames) inside {o.n_of(k)}.",
                f"The clip keeps moving there (it changes by up to {moving:.1f} of 255 from frame to frame; "
                f"the file by {x['change']:.2f})."], "file", value=n / FPS, unit="s")
    if skipped:
        o.skip("frozen", f"A stuck picture: {skipped} still stretch{'es' * (skipped != 1)} couldn't be held against the clip")
    elif not found:
        o.ok("frozen", "A picture that sticks while the clip moves")

    # 2b. the same seconds shown twice where the edit has two different shots
    # (cycle 8: a stretch of an earlier shot pasted over a later one went
    # unseen). The same clip twice is the edit's own (a teaser glimpse, a
    # callback; the plan's repeat checks judge that), so only a picture whose
    # shot comes from another clip is the file's fault.
    found = meant_twice = 0
    for x in rd.repeats(r, REPEAT_MIN):
        k, k0 = o.shot(x["a"]), o.shot(x["src"])
        it, it0 = items[k], items[k0]
        if k == k0 or it.get("kind") != "shot" or it0.get("kind") != "shot" or it.get("freeze") or fx[k] or fx[k0]:
            continue
        same_clip = it.get("clip_id") == it0.get("clip_id")
        if same_clip:
            # the edit shows the clip twice: its own repeat (a teaser glimpse, a
            # callback) only where both showings are the same seconds of it, or
            # where the clip itself looks the same at both moments (a tripod).
            # Other seconds of it pasted there are the file's (cycle 37).
            t, t0 = _src_time(it, x["a"] - starts[k]), _src_time(it0, x["src"] - starts[k0])
            if abs(t - t0) <= SAME_SECONDS_S:
                meant_twice += 1
                continue
            clip = job.clips.get(it["clip_id"])
            g1 = _source_gray(clip, t) if clip else None
            g0 = _source_gray(clip, t0) if clip else None
            if g1 is None or g0 is None or \
                    float(np.sqrt(((g1[0].astype(np.float32) - g0[0]) ** 2).mean())) <= SAME_VIEW_RMS:
                meant_twice += 1
                continue
        found += 1
        n = x["b"] - x["a"]
        o.note(x["a"] / FPS, "picture", "repeat", "bad", "The same picture twice",
               [f"{n / FPS:.1f} s inside {o.n_of(k)} show what {o.n_of(k0)} showed at {clock(x['src'] / FPS)}, "
                + (f"though the edit takes other seconds of that clip there ({t:.1f} s into it, not {t0:.1f} s)."
                   if same_clip else "though the edit has a different clip there.")], "file", value=n / FPS, unit="s")
    if not found:
        o.ok("repeat", "No picture shown twice where the edit has different shots"
             + (f" ({meant_twice} repeat{_s(meant_twice)} of the same clip, the edit's own)" if meant_twice else ""))

    # 3. every plain cut on its frame
    found = alike = cuts = 0
    for k in range(len(items) - 1):
        a, b = items[k], items[k + 1]
        p, q = o.ship["plan"][k], o.ship["plan"][k + 1]
        if a.get("kind") != "shot" or b.get("kind") != "shot" or p.get("tail") or q.get("head") or p.get("fade_out") or q.get("fade_in") \
                or fx[k] or fx[k + 1] or min(a["frames"], b["frames"]) < 8:
            continue
        f = starts[k + 1]
        if f >= r.n - 2 or any(x < f + 7 and y > f - 7 for x, y in blacked):
            continue
        cuts += 1
        got = rd.cut_side(r, f, reach=min(4, a["frames"] // 2, b["frames"] // 2), ref=min(6, a["frames"], b["frames"]))
        if got["sep"] < SEP_MIN:
            alike += 1
            continue
        off = got["late"] or -got["early"]
        odd = [j for j in got["odd"] if r.dark[j] < rd.BLACK_SHARE]   # black is said above
        if off:
            found += 1
            n = abs(off)
            o.note(f / FPS, "picture", "cut_frame", "bad" if n >= 2 else "warn",
                   f"The cut from {o.n_of(k)} to {o.n_of(k + 1)} lands {n} frame{_s(n)} {'late' if off > 0 else 'early'}",
                   [(f"{n} frame{_s(n)} after the cut still show{'s' * (n == 1)} the shot before it."
                     if off > 0 else f"{n} frame{_s(n)} before the cut already show{'s' * (n == 1)} the next shot."),
                    f"(The two shots differ by {got['sep']:.0f} of 255, so they are easy to tell apart.)"],
                   "file", value=off, unit="frames")
        elif odd:
            found += 1
            o.note(odd[0] / FPS, "picture", "cut_frame", "warn",
                   f"A stray frame at the cut from {o.n_of(k)} to {o.n_of(k + 1)}",
                   [f"{len(odd)} frame{_s(len(odd))} at the cut look{'s' * (len(odd) == 1)} like neither shot."],
                   "file", value=len(odd), unit="frames")
    if alike:
        o.skip("cut_frame", f"Cuts on their frame: not checked at {alike} cut{_s(alike)} (the two shots look too alike to tell)")
    if cuts - alike > 0 and not found:
        o.ok("cut_frame", f"{cuts - alike} cut{_s(cuts - alike)} on {'their' if cuts - alike != 1 else 'its'} frame")


# ---- the sound ------------------------------------------------------------

def _sound(o: _Report) -> None:
    job, r, ship = o.job, o.r, o.ship
    if not r.has_audio or r.rms is None:
        for key, label in (("clipping", "Clipping"), ("silence", "Silence"), ("loudness", "Loudness"),
                           ("join_sound", "Gaps and clicks at cuts")):
            o.skip(key, f"{label}: the file has no sound to measure")
        return

    # 1. clipping: in the mix as it was written, and in the file
    said: list[tuple[float, float]] = []
    for ev in ship.get("over") or []:
        if ev["samples"] < CLIP_FEW:
            continue
        said.append((ev["start"] - 0.1, ev["end"] + 0.1))
        ms = (ev["end"] - ev["start"]) * 1000
        o.note(ev["start"], "sound", "clipping", "bad" if ev["samples"] >= CLIP_MANY else "warn",
               "The sound is too loud and gets squashed",
               [f"For {ms:.0f} ms the mix runs {ev['over_db']:.1f} dB past the loudest a file can hold. "
                f"The export bent those {ev['samples']} samples under it so they don't crackle, "
                "but that much flattens the sound there."], "edit",
               "Turn down the loudest thing playing there: the shot's Volume, or the music.",
               value=ev["over_db"], unit="dB over")
    for ev in rd.clip_runs(r):
        if ev["samples"] < CLIP_FEW or any(a <= ev["start"] <= z or a <= ev["end"] <= z for a, z in said):
            continue
        o.note(ev["start"], "sound", "clipping", "bad" if ev["samples"] >= CLIP_MANY else "warn",
               "The sound is cut off flat, which crackles",
               [f"{ev['samples']} samples sit flat at the top of the wave over {(ev['end'] - ev['start']) * 1000:.0f} ms "
                f"(peak {ev['peak_db']:.1f} dB)."], "edit" if o.planned else "unknown",
               "Turn down the loudest thing playing there.", value=ev["samples"], unit="samples")
    if not any(n["check"] == "clipping" for n in o.notes):
        o.ok("clipping", "Clipping" + (f" (peak {r.true_peak:.1f} dB)" if r.true_peak is not None else ""))

    # 2. silence where the edit has sound
    env = ship.get("env")
    if env is not None and len(env):
        found = 0
        for ev in rd.silent_runs(r, SILENT_S):
            i, j = int(ev["start"] / ENV_S), min(len(env), int(np.ceil(ev["end"] / ENV_S)))
            want = env[i:j]
            loud = want > 10 ** (SOUND_ON_DB / 20)
            if j <= i or loud.sum() * ENV_S < SILENT_S * 0.6:
                continue
            found += 1
            o.note(ev["start"], "sound", "silence", "bad", "The sound drops out",
                   [f"Silent for {ev['end'] - ev['start']:.2f} s.",
                    f"The mix that went into the file has sound there (about {rd.db(float(want[loud].mean())):.0f} dB)."],
                   "file", value=ev["end"] - ev["start"], unit="s")
        if not found:
            o.ok("silence", "Silence where the edit has sound")
    else:
        o.skip("silence", "Silence where the edit has sound: needs the export's own mix, gone since the app was restarted")

    # 3. loudness against what was asked
    if r.lufs is None:
        o.skip("loudness", "Loudness: too little sound to measure")
    else:
        mix = ship.get("mix_lufs")
        if mix is not None and abs(r.lufs - mix) > MUX_TOL:
            o.note(0, "sound", "loudness", "warn", "The file isn't as loud as the mix that went into it",
                   [f"The file measures {r.lufs:.1f} LUFS; the mix was {mix:.1f} ({abs(r.lufs - mix):.1f} apart)."],
                   "file", value=r.lufs - mix, unit="LU", whole=True)
        elif ship.get("level") and abs(r.lufs - LOUD_TARGET) > LOUD_TOL:
            d = r.lufs - LOUD_TARGET
            o.note(0, "sound", "loudness", "warn", "The video is " + ("louder" if d > 0 else "quieter") + " than it was levelled for",
                   [f"It measures {r.lufs:.1f} LUFS; the edit asks for {LOUD_TARGET:.0f} ({abs(d):.1f} apart). "
                    "The apps turn a video up or down to about that when it plays."], "edit",
                   "Usually nothing: a short video is hard to level exactly.", value=d, unit="LU", whole=True)
        elif ship.get("level"):
            o.ok("loudness", f"Loudness ({r.lufs:.1f} LUFS, levelled for {LOUD_TARGET:.0f})")
        elif mix is not None:
            o.ok("loudness", f"Loudness ({r.lufs:.1f} LUFS, as mixed; this edit asks for no level)")
        else:
            o.skip("loudness", f"Loudness: {r.lufs:.1f} LUFS, with no record of what was asked")

    # 4. the music against a voice it was told to sit under
    talk = ship.get("talk")
    if talk is None:
        o.skip("music_over_voice", "Music under a voice: needs the export's own mix")
    else:
        heard = [x for x in talk if x["voice_db"] > SOUND_ON_DB]
        low = sorted((x for x in heard if x["voice_db"] - x["music_db"] < VOICE_MARGIN_DB),
                     key=lambda x: x["voice_db"] - x["music_db"])
        for x in sorted(low[:4], key=lambda x: x["start"]):
            m = x["voice_db"] - x["music_db"]
            o.note(x["start"], "sound", "music_over_voice", "bad" if m < 0 else "warn",
                   "The music is louder than the voice" if m < 0 else "The music is close to drowning the voice",
                   [f"From {clock(x['start'])} to {clock(x['end'])} the voice sits at {x['voice_db']:.0f} dB and the music "
                    f"at {x['music_db']:.0f}: the voice is {abs(m):.0f} dB {'under' if m < 0 else 'over'} it "
                    f"(it wants about {VOICE_MARGIN_DB:.0f} over). Measured in the mix; a finished file can't be pulled apart."]
                   + ([f"The same at {len(low) - 4} more place{_s(len(low) - 4)}."] if len(low) > 4 and x is low[0] else []),
                   "edit", "Turn the music down (Audio), or the voice up.", value=m, unit="dB")
        if heard and not low:
            o.ok("music_over_voice", f"Music under the voice at {len(heard)} place{_s(len(heard))}")
        elif not heard:
            o.ok("music_over_voice", "Music under a voice (nobody talks over music in this edit)")

    # 5. a hole or a click where two shots meet
    if o.planned and env is not None and len(env):
        found = looked = 0
        for k in range(len(job.items) - 1):
            p, q = ship["plan"][k], ship["plan"][k + 1]
            if p.get("tail") or q.get("head") or p.get("fade_out") or q.get("fade_in"):
                continue
            t = o.starts[k + 1] / FPS
            i = int(t / ENV_S)
            on = 10 ** (SOUND_ON_DB / 20)
            if i < 4 or i + 4 > len(env) or env[i - 4:i - 1].min() < on or env[i + 1:i + 4].min() < on:
                continue      # one side is meant to be quiet: nothing to hear a hole in
            looked += 1
            gap = rd.gap_at(r, t)
            if gap["ms"] >= GAP_MS:
                found += 1
                o.note(t, "sound", "join_sound", "bad" if gap["ms"] >= 100 else "warn",
                       f"A hole in the sound at the cut from {o.n_of(k)} to {o.n_of(k + 1)}",
                       [f"The sound drops away for {gap['ms']:.0f} ms, with sound at about {gap['around_db']:.0f} dB either side."],
                       "file", value=gap["ms"], unit="ms")
                continue
            ck = rd.click_at(r, t)
            if ck["over_db"] >= CLICK_DB and ck["step"] >= CLICK_STEP:
                found += 1
                o.note(t, "sound", "join_sound", "warn", f"A click at the cut from {o.n_of(k)} to {o.n_of(k + 1)}",
                       [f"The sound jumps by {ck['step']:.0%} of full scale between two samples, "
                        f"{ck['over_db']:.0f} dB over the sound around it."], "file", value=ck["step"], unit="of full scale")
        if not found:
            o.ok("join_sound", f"Gaps and clicks at {looked} cut{_s(looked)} with sound on both sides")
    else:
        o.skip("join_sound", "Gaps and clicks at cuts: needs the export's own plan")


# ---- words and graphics ---------------------------------------------------

def _luma(x: np.ndarray) -> np.ndarray:
    return x[..., :3].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)


def _fit(frame: np.ndarray, png: np.ndarray, box: list[float] | None) -> tuple[float, int]:
    """How well a file frame agrees with a caption frame drawn over it:
    (share of the caption's solid pixels that could be it, how many).

    A pixel covered a share `a` by the caption must be at least as bright
    as the caption's own (premultiplied) contribution and at most that
    plus what any picture behind could add through the rest."""
    a = png[..., 3].astype(np.float32) / 255.0
    mask = a >= INK
    if box:
        H, W = a.shape
        x0, y0 = int(np.floor(box[0] * W)) - 1, int(np.floor(box[1] * H)) - 1
        x1, y1 = int(np.ceil((box[0] + box[2]) * W)) + 1, int(np.ceil((box[1] + box[3]) * H)) + 1
        inside = np.zeros_like(mask)
        inside[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = True
        if (mask & inside).sum() >= 4:
            mask &= inside
    n = int(mask.sum())
    if n < 4:
        return 0.0, n
    y, p = _luma(frame)[mask], _luma(png)[mask]
    lo, hi = p - MATCH_TOL, p + (1.0 - a[mask]) * 255.0 + MATCH_TOL
    return float(((y >= lo) & (y <= hi)).mean()), n


def _words(o: _Report) -> None:
    job, r, ship = o.job, o.r, o.ship
    exp = getattr(job, "expect", None) or {}
    drawn = exp.get("drawn") or []
    left = exp.get("left") or {}
    if left.get("words"):
        o.left.append(f"{left['words']} caption{_s(left['words'])} left out: you switched Captions off for this export.")
    if left.get("art"):
        o.left.append(f"{left['art']} graphic animation{_s(left['art'])} left out: switched off for this export.")
    if left.get("music"):
        o.left.append("The music left out: switched off for this export.")
    if not o.planned:
        if job.overlays:
            o.skip("words", "Captions and graphics in the file: needs the frames the export drew, gone since the app was restarted")
        return
    looks, pngs, sched = ship.get("looks") or [], ship.get("pngs") or {}, ship.get("schedule") or []
    by = {d["id"]: d for d in drawn}
    if not looks and not drawn:
        return

    # 1. is each one in the file?
    found = unsure = 0
    total = sum(it["frames"] for it in job.items) / FPS
    short: set[str] = set()
    for lk in looks:
        d = by.get(lk["id"]) or {}
        name = _name(d) if d else "Something drawn on the picture"
        if d and lk["z"] - lk["a"] < BRIEF_S - 1e-6:
            # on the edit for a frame or two: whatever the file shows of it, nobody will see it, and
            # a new export of the same edit would show no more
            short.add(d["id"])
            n = max(1, int(round((lk["z"] - lk["a"]) * FPS)))
            end = lk["z"] >= total - 0.5 / FPS
            o.note(lk["a"], "words", "words_brief", "bad",
                   f"{name} {'starts too close to the end' if end else 'is on screen too briefly'} to be seen",
                   [f"The video ends {n} frame{_s(n)} after it starts." if end else f"It is on screen for {n} frame{_s(n)}."], "edit",
                   "Move it earlier on the timeline, then export again." if end else "Make it last longer, then export again.",
                   value=n / FPS, unit="s on screen")
            continue
        if lk["png"] is None:
            found += 1
            o.note(lk["a"], "missing", "missing_words", "bad", f"{name} isn't in the file",
                   ["It was on your edit at this time, and no frame was drawn for it."], "file")
            continue
        png, frame = pngs.get(lk["png"]), r.kept.get(lk["f"])
        if png is None or frame is None or frame.shape[:2] != png.shape[:2]:
            unsure += 1       # (a file of the wrong size can't be held against the frames drawn for the right one)
            continue
        fit, n = _fit(frame, png, d.get("box"))
        if n < 4:
            unsure += 1       # too thin to see at this size
            continue
        ctrl = r.kept.get(lk["control"]) if lk.get("control") is not None else None
        base = _fit(ctrl, png, d.get("box"))[0] if ctrl is not None else None
        if fit < MATCH:
            found += 1
            o.note(lk["a"], "missing", "missing_words", "bad", f"{name} isn't in the file",
                   [f"At {clock(lk['f'] / FPS)} only {fit:.0%} of where it was drawn looks like it in the file "
                    f"(it should be near 100%)."], "file", value=fit, unit="share")
        elif base is not None and base >= MATCH:
            unsure += 1       # the picture is that colour with or without it
    kinds = {(by.get(lk["id"]) or {}).get("what", "words") for lk in looks}
    noun = ("captions and graphics" if len(kinds) > 1 else "graphic animations" if kinds == {"art"} else "captions")
    if unsure:
        o.skip("missing_words", f"In the file: couldn't be told for {unsure} of the {len(looks)} {noun} (too fine to see at the "
                                "size the file is read at, or the same tone as the picture behind)")
    if looks and not found and len(looks) > unsure + len(short):
        o.ok("missing_words", f"{len(looks) - unsure - len(short)} of the {len(looks)} {noun} found in the file")

    words = [d for d in drawn if d["what"] == "words"]
    if not drawn:
        # no list from the browser: only what the drawn pixels themselves show
        edge = 0
        for lk in looks:
            png = pngs.get(lk["png"])
            if png is None:
                continue
            a = png[..., 3] > 64
            sides = [s for s, m in (("left", a[:, 0]), ("right", a[:, -1]), ("top", a[0]), ("bottom", a[-1])) if m.sum() >= 2]
            if sides:
                edge += 1
                o.note(lk["a"], "words", "words_frame", "warn", "Something drawn runs off the picture",
                       [f"It reaches the {' and '.join(sides)} edge of the frame, so part of it may be cut off."], "edit",
                       "Move it in from the edge.")
        if looks and not edge:
            o.ok("words_frame", "Nothing drawn runs off the picture")
        o.skip("words_read", "Reading time and overlaps: the export didn't say which words were drawn where")
        return

    # 2. inside the picture, and clear of where the apps put their buttons
    safe = exp.get("safe")
    off = tight = 0
    for d in words:
        if not d["box"]:
            continue
        x, y, w, h = d["box"]
        if w <= 0 or h <= 0:
            continue
        out = (max(0.0, -x) + max(0.0, x + w - 1.0)) / w + (max(0.0, -y) + max(0.0, y + h - 1.0)) / h
        if max(-x, x + w - 1.0, -y, y + h - 1.0) > EDGE:
            off += 1
            side = [s for s, v in (("left", -x), ("right", x + w - 1), ("top", -y), ("bottom", y + h - 1)) if v > EDGE]
            o.note(d["start"], "words", "words_frame", "bad", f"{_name(d)} is cut off by the edge of the picture",
                   [f"About {min(1.0, out):.0%} of it is past the {' and '.join(side)} edge."], "edit",
                   "Drag it back into the picture, or make it smaller.", value=min(1.0, out), unit="share outside")
        elif safe:
            over = max(safe["l"] - x, x + w - (1 - safe["r"]), safe["t"] - y, y + h - (1 - safe["b"]))
            if over > EDGE:
                tight += 1
                side = [s for s, v in (("left", safe["l"] - x), ("right", x + w - (1 - safe["r"])), ("top", safe["t"] - y),
                                       ("bottom", y + h - (1 - safe["b"]))) if v > EDGE]
                o.note(d["start"], "words", "words_safe", "warn", f"{_name(d)} sits where apps put their buttons",
                       [f"It reaches {over:.0%} of the frame into the {' and '.join(side)} margin, "
                        "where a platform's own buttons and captions are drawn."], "edit",
                       "Fine if you placed it there on purpose; otherwise move it in.", value=over, unit="share of frame")
    boxed = sum(1 for d in words if d["box"])
    if boxed and not off:
        o.ok("words_frame", f"{boxed} caption{_s(boxed)} inside the picture")
    if boxed and safe and not tight and not off:
        o.ok("words_safe", "Captions clear of the apps' buttons")
    if len(words) > boxed:
        o.skip("words_frame", f"Inside the picture: {len(words) - boxed} caption{_s(len(words) - boxed)} came with no box")

    # 3. on screen long enough to read (as the file shows it: the schedule's frames)
    brief = 0
    for d in words:
        if d["speech"] or d["kind"] == "chapters" or not d["text"].strip() or d["id"] in short:
            continue
        shown = sum(max(0.0, min(s["end"], d["end"]) - max(s["start"], d["start"]))
                    for s in sched if s["frame"] is not None)
        need = overlays.read_time(d["text"])
        if shown and shown / need < 1:
            brief += 1
            o.note(d["start"], "words", "words_read", "bad" if shown / need < 0.6 else "warn", f"{_name(d)} is too quick to read",
                   [f"On screen {shown:.1f} s in the file; reading it takes about {need:.1f} s."], "edit",
                   "Hold it longer, or say it in fewer words.", value=shown / need, unit="of the time needed")
    if words and not brief and not any(d["id"] in short for d in words):
        o.ok("words_read", "Captions on screen long enough to read")

    # 4. two on top of each other
    hit = 0
    boxes = [d for d in words if d["box"] and d["kind"] != "chapters"]
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            both = min(a["end"], b["end"]) - max(a["start"], b["start"])
            if both <= 1.5 / FPS:
                continue
            ax, ay, aw, ah = a["box"]
            bx, by_, bw, bh = b["box"]
            ix = max(0.0, min(ax + aw, bx + bw) - max(ax, bx)) * max(0.0, min(ay + ah, by_ + bh) - max(ay, by_))
            share = ix / max(1e-9, min(aw * ah, bw * bh))
            if share > OVERLAP:
                hit += 1
                o.note(max(a["start"], b["start"]), "words", "words_overlap", "bad", f"{_name(b)} is drawn over {_name(a).lower()}",
                       [f"For {both:.1f} s they share {share:.0%} of the smaller one's space."], "edit",
                       "Move one of them, or let one finish before the other starts.", value=share, unit="share")
    if len(boxes) > 1 and not hit:
        o.ok("words_overlap", "No two captions on top of each other")


def _name(d: dict) -> str:
    text = " ".join((d.get("text") or "").split())
    if len(text) > 32:
        text = text[:text.rfind(" ", 0, 32) if " " in text[:32] else 32].rstrip() + "…"
    what = {"title": "The title", "heading": "The chapter title", "part": "The part label", "chapters": "The chapter list",
            "tag": "The name tag", "date": "The date"}.get(d.get("kind") or "", "The caption")
    if d.get("what") == "art":
        if d.get("name"):
            return f"The graphic “{d['name']}”"
        return "A graphic animation" + (f" ({str(d['kind']).replace('_', ' ')})" if d.get("kind") else "")
    return f"{what} “{text}”" if text else what


# ---- things the edit has and the file lacks -------------------------------

def _missing(o: _Report) -> None:
    job, ship = o.job, o.ship
    if o.planned:
        mus = ship.get("music") or {}
        if mus.get("asked") and not mus.get("heard"):
            o.note(0, "missing", "missing_music", "bad", "The music isn't in the file",
                   ["The edit has a song under it, and none of it reached the mix (its file couldn't be read)."], "edit",
                   "Choose the song again (Audio): the file it was read from can't be opened any more.", whole=True)
        elif mus.get("asked"):
            o.ok("missing_music", "The music is in the mix")
        bad = 0
        env = ship.get("env")
        for st in ship.get("strips") or []:
            if not st["ok"]:
                bad += 1
                o.note(st["start"], "missing", "missing_sound", "bad", f"A {st['what']} isn't in the file",
                       [f"Its sound file ({st['name']}) couldn't be read, so the video plays without it."], "edit",
                       "Record or add it again; the file it was saved in is gone.")
            elif st["gain"] > 0 and env is not None and st["end"] > st["start"]:
                i, j = int(st["start"] / ENV_S), min(len(env), int(np.ceil(st["end"] / ENV_S)))
                if j > i and float(env[i:j].max()) < 10 ** (rd.SILENT_DB / 20):
                    bad += 1
                    o.note(st["start"], "missing", "missing_sound", "warn", f"A {st['what']} can't be heard",
                           [f"From {clock(st['start'])} to {clock(st['end'])} the mix is silent where it should play."], "file")
        if ship.get("strips") and not bad:
            o.ok("missing_sound", f"{len(ship['strips'])} sound strip{_s(len(ship['strips']))} in the mix")
    # what the export itself already said it couldn't do
    for line in job.notes or []:
        low = line.lower()
        if "became a cut" in low or "became cuts" in low:
            o.note(0, "missing", "fell_back", "warn", "Some transitions came out as plain cuts", [line], "edit",
                   "Trim those shots a little shorter, so there is footage past the cut to blend with.", whole=True)
        elif "isn't in the mix" in low or "couldn't read" in low:
            if not any(n["check"] == "missing_sound" for n in o.notes):
                o.note(0, "missing", "missing_sound", "bad", "A sound isn't in the file", [line], "edit", whole=True)
        elif "goes out without it" in low or "add it in" in low:
            o.left.append(line)

