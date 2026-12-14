"""A clip read over time: what happens in it, second by second.

Why this exists (the brief of 2026-12-14: the videos "feel like an
automatically generated Apple Photos memory slideshow"). The audit of what
Make actually ran on a real day (42 clips, 486 s filmed) found the reason in
the unit it edits with. A clip is one shot (50 units for 42 clips: the
indexer splits at a change of picture, and a phone clip rarely has one);
each unit is known by one best frame, a label list read from that frame, a
face count and a few averages; and the cut is "N seconds around the busiest
second" of it. Nothing knew that someone says a sentence between 4.2 and
7.9 s, that the laugh is at 12 s, or that the pour starts at 3 s and ends at
6 s, so nothing could cut on any of it. An editor works from those.

This module reads the same clip as a timeline, from what the Mac already
measured at import and nothing more decoded than the sound:

- `track(rec)`: one row per index sample (about one a second): who is in
  the picture (faces, how large, looking into the lens), how much it moves,
  what is heard (a voice, music in the room, laughter, singing);
- `level(rec)`: the sound's loudness ten times a second, for where a sound
  starts and stops (a pause, a clink, a door);
- `words(rec)`: what is said and exactly when, heard on this Mac (Apple's
  recogniser, the one the subtitles use; nothing leaves it), only for clips
  where a voice is heard;
- `events(rec)`: the above as timestamped events an editor would name
  ("says: …", "laughs", "starts moving", "settles", "turns to the lens");
- `moments(rec)`: candidate moments, each with source in and out points
  that follow its events (a sentence whole with a breath either side, a
  laugh with what led to it, an action from its start to its end), and a
  line saying what happens across it;
- `filmstrip(rec, …)`: the clip as timestamped frames on one sheet, more of
  them where the picture changes and fewer where it holds, so whoever
  directs the edit (a model, or a person) sees it over time.

Every number is a prior. `tests/test_reading.py`.
"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import numpy as np

from . import indexer

LEVEL_HZ = 10                 # loudness windows a second
FACING_YAW = 25.0             # looking into the lens: |yaw| under this (trim.addressed's line)
VOICE_ON = 0.45               # a voice is heard (signals.VOICE_HI)
LAUGH_ON = 0.35               # laughter is heard for that second [prior]
MUSIC_ON = 0.6                # music is playing where it was filmed [prior]
MOVING = 30.0                 # the picture moves (tempo.MOVING)
STILL = 12.0                  # the picture holds
BREATH_S = 0.25               # room left before a first word and after a last one
SENTENCE_GAP_S = 0.7          # a pause this long ends a run of talk
LEAD_S = 1.5                  # what led to a laugh: this much before it is part of the moment
MIN_MOMENT_S = 0.8
SILENT_DB = -42.0             # under this the sound is a pause


# --------------------------------------------------------------------------
# the readings
# --------------------------------------------------------------------------

def _dir(rec: dict) -> Path:
    return indexer.clip_dir(rec["id"])


def _load(rec: dict, name: str):
    try:
        return json.loads((_dir(rec) / name).read_text())
    except (OSError, ValueError):
        return None


def times(rec: dict) -> list[float]:
    return [float(t) for t in (rec.get("samples") or {}).get("times") or []]


def _at(xs, t: float, default: float = 0.0) -> float:
    """A per-second list read at second `t`."""
    if not xs:
        return default
    k = min(len(xs) - 1, max(0, int(t)))
    return float(xs[k])


def track(rec: dict) -> list[dict]:
    """One row per index sample: {t, faces, face (largest, share of the
    frame's height), lens (a face looking into the lens), where (its centre
    across, 0..1), motion, voice, music, laugh, sing}."""
    ts = times(rec)
    sig = rec.get("signals") or {}
    boxes = _load(rec, "faceboxes.json") or []
    snd = rec.get("sound") or _load(rec, "sound.json") or {}
    mot = sig.get("motion") or []
    out = []
    for k, t in enumerate(ts):
        fb = boxes[k] if k < len(boxes) and isinstance(boxes[k], list) else []
        big = max(fb, key=lambda b: b[2] * b[3]) if fb else None
        out.append({
            "t": round(t, 2),
            "faces": len(fb),
            "face": round(float(big[3]), 3) if big else 0.0,
            "where": round(float(big[0]), 2) if big else None,
            "lens": bool(fb) and any(len(b) > 4 and b[4] is not None and abs(float(b[4])) <= FACING_YAW for b in fb),
            "motion": round(float(mot[k]), 1) if k < len(mot) else 0.0,
            "voice": round(_at(snd.get("voice"), t), 2),
            "music": round(_at(snd.get("music"), t), 2),
            "laugh": round(_at(snd.get("laughter"), t), 2),
            "sing": round(_at(snd.get("singing"), t), 2),
        })
    return out


def level(rec: dict) -> np.ndarray:
    """The sound's loudness in dB, LEVEL_HZ times a second (cached beside the
    clip). An empty array for a clip with no sound."""
    f = _dir(rec) / f"level{LEVEL_HZ}.npy"
    if f.exists():
        try:
            return np.load(f)
        except (OSError, ValueError):
            pass
    sr = 8000
    read = False
    try:
        p = subprocess.run(["ffmpeg", "-v", "error", "-i", rec["path"], "-vn", "-ac", "1", "-ar", str(sr),
                            "-f", "s16le", "-"], capture_output=True, timeout=300)
        x = np.frombuffer(p.stdout[:len(p.stdout) // 2 * 2], "<i2").astype(np.float32) / 32768.0
        read = p.returncode == 0
    except (OSError, subprocess.TimeoutExpired, KeyError):
        x = np.zeros(0, np.float32)
    hop = sr // LEVEL_HZ
    n = len(x) // hop
    if n == 0:
        db = np.zeros(0, np.float32)
    else:
        rms = np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
        db = (20 * np.log10(rms + 1e-9)).astype(np.float32)
    if not read and n == 0:
        return db                # the file couldn't be read: not remembered as a clip with no sound
    try:
        np.save(f, db)
    except OSError:
        pass
    return db


def hears_voice(rec: dict) -> bool:
    snd = rec.get("sound") or _load(rec, "sound.json") or {}
    v = snd.get("voice") or []
    return sum(1 for x in v if x >= VOICE_ON) >= 2


def words(rec: dict, locale: str = "en-US", listen: bool = True) -> list[dict]:
    """What is said in the clip, [{text, start, end, words}] in its own
    seconds: from the cache, else (with `listen`) heard now on this Mac --
    only where a voice is heard at all. [] when there's no recogniser."""
    from . import speech
    cache = _dir(rec) / "speech" / f"{locale}.v3.json"
    if cache.exists():
        try:
            return json.loads(cache.read_text())
        except (OSError, ValueError):
            return []
    if not listen or not hears_voice(rec):
        return []
    try:
        return speech.transcribe(rec, locale)
    except Exception:  # noqa: BLE001 -- no recogniser, no sound: the clip is read without its words
        return []


# --------------------------------------------------------------------------
# events: what an editor would name, with its seconds
# --------------------------------------------------------------------------

def _runs(flags: list[bool], ts: list[float], end: float) -> list[tuple[float, float]]:
    """Stretches where `flags` holds, as (from, to) in seconds; a sample
    stands for the time until the next one."""
    out, a = [], None
    for k, f in enumerate(flags):
        if f and a is None:
            a = ts[k]
        if not f and a is not None:
            out.append((a, ts[k]))
            a = None
    if a is not None:
        out.append((a, end))
    return out


def sentences(ws: list[dict]) -> list[dict]:
    """The recogniser's results as runs of talk: words joined until a pause
    of SENTENCE_GAP_S or a sentence end. -> [{t0, t1, text}]."""
    flat = [w for r in ws for w in r.get("words") or []]
    out: list[dict] = []
    cur: list[dict] = []
    for w in flat:
        if cur and (w["s"] - cur[-1]["e"] >= SENTENCE_GAP_S or cur[-1]["t"].rstrip().endswith((".", "?", "!", "。", "？", "！"))):
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return [{"t0": round(c[0]["s"], 2), "t1": round(c[-1]["e"], 2), "text": " ".join("".join(w["t"] for w in c).split())
             if any(ord(ch) > 0x2E80 for w in c for ch in w["t"]) else " ".join(" ".join(w["t"].strip() for w in c).split())}
            for c in out]


def pauses(rec: dict, least: float = 0.3) -> list[tuple[float, float]]:
    """Where the sound drops to nothing for at least `least` seconds."""
    db = level(rec)
    if not len(db):
        return []
    quiet = db < max(SILENT_DB, float(np.percentile(db, 10)) + 3.0) if float(np.percentile(db, 90)) - float(np.percentile(db, 10)) > 12 else db < SILENT_DB
    out, a = [], None
    for k, q in enumerate(quiet):
        if q and a is None:
            a = k
        if not q and a is not None:
            if (k - a) / LEVEL_HZ >= least:
                out.append((a / LEVEL_HZ, k / LEVEL_HZ))
            a = None
    if a is not None and (len(quiet) - a) / LEVEL_HZ >= least:
        out.append((a / LEVEL_HZ, len(quiet) / LEVEL_HZ))
    return out


def accents(rec: dict, rise_db: float = 14.0) -> list[float]:
    """Seconds where a sound jumps out of the quiet around it (a clink, a
    door, a clap, a shout): louder by `rise_db` than the half second before."""
    db = level(rec)
    out: list[float] = []
    for k in range(5, len(db)):
        before = float(np.median(db[k - 5:k]))
        if db[k] - before >= rise_db and db[k] > -30 and (not out or k / LEVEL_HZ - out[-1] > 0.6):
            out.append(round(k / LEVEL_HZ, 1))
    return out


def events(rec: dict, listen: bool = True) -> list[dict]:
    """The clip as timestamped events, in time order: {t0, t1, kind, text}.
    kinds: says · laughs · sings · music (playing where it was filmed) ·
    moves · holds · lens (someone looks into the lens) · enters / leaves (a
    face) · close (a face fills the frame) · sound (a sharp sound) ·
    quiet (a pause in the sound)."""
    tr = track(rec)
    dur = float(rec.get("duration") or (tr[-1]["t"] + 1 if tr else 0.0))
    ts = [r["t"] for r in tr]
    out: list[dict] = []

    def add(kind: str, t0: float, t1: float, text: str = "") -> None:
        if t1 - t0 > 0.05 or kind == "sound":
            out.append({"t0": round(max(0.0, t0), 2), "t1": round(min(dur, t1), 2), "kind": kind, "text": text})

    said = sentences(words(rec, listen=listen))
    for s in said:
        add("says", s["t0"], s["t1"], s["text"])
    for a, b in _runs([r["laugh"] >= LAUGH_ON for r in tr], ts, dur):
        add("laughs", a, b)
    for a, b in _runs([r["sing"] >= 0.5 for r in tr], ts, dur):
        add("sings", a, b)
    for a, b in _runs([r["music"] >= MUSIC_ON for r in tr], ts, dur):
        if b - a >= 2.0:
            add("music", a, b, "music is playing where this was filmed")
    for a, b in _runs([r["motion"] >= MOVING for r in tr], ts, dur):
        add("moves", a, b)
    for a, b in _runs([r["motion"] <= STILL for r in tr], ts, dur):
        if b - a >= 1.5:
            add("holds", a, b)
    for a, b in _runs([r["lens"] for r in tr], ts, dur):
        add("lens", a, b)
    had = None
    for r in tr:
        now = r["faces"] > 0
        if had is not None and now != had:
            add("enters" if now else "leaves", r["t"], r["t"] + 0.5)
        had = now
    for a, b in _runs([r["face"] >= 0.3 for r in tr], ts, dur):
        add("close", a, b)
    for t in accents(rec):
        add("sound", t, t + 0.3)
    for a, b in pauses(rec, 0.6):
        add("quiet", a, b)
    if not said and hears_voice(rec):
        for a, b in _runs([r["voice"] >= VOICE_ON for r in tr], ts, dur):
            add("says", a, b, "")      # a voice, its words not read
    out.sort(key=lambda e: (e["t0"], e["kind"]))
    return out


# --------------------------------------------------------------------------
# candidate moments: in and out points that follow what happens
# --------------------------------------------------------------------------

def _line(kind: str, evs: list[dict], a: float, b: float) -> str:
    """What happens across [a, b], in time order, as one line."""
    bits = []
    for e in evs:
        if e["t1"] <= a or e["t0"] >= b:
            continue
        at = f"{max(0.0, e['t0'] - a):.1f}s"
        if e["kind"] == "says":
            bits.append(f"{at} says “{e['text']}”" if e["text"] else f"{at} someone talks")
        elif e["kind"] in ("laughs", "sings"):
            bits.append(f"{at} {e['kind']}")
        elif e["kind"] == "moves":
            bits.append(f"{at} the picture moves until {min(b, e['t1']) - a:.1f}s")
        elif e["kind"] == "holds":
            bits.append(f"{at} holds still")
        elif e["kind"] == "lens":
            bits.append(f"{at} looks into the lens")
        elif e["kind"] in ("enters", "leaves"):
            bits.append(f"{at} a face {e['kind']}")
        elif e["kind"] == "sound":
            bits.append(f"{at} a sharp sound")
    return "; ".join(bits[:8])


def _snap_out(rec: dict, t: float, lo: float, hi: float) -> float:
    """An out (or in) point moved to the nearest pause in the sound inside
    [lo, hi], so a cut never lands inside a word or a sound: the middle of
    the pause. `t` itself when there is none."""
    best, gap = t, None
    for a, b in pauses(rec, 0.15):
        m = (a + b) / 2
        if lo <= m <= hi and (gap is None or abs(m - t) < gap):
            best, gap = m, abs(m - t)
    return best


def moments(rec: dict, listen: bool = True) -> list[dict]:
    """Candidate moments of one clip, each {id, clip, t0, t1, kind, what,
    events}: source seconds that begin and end where something does.

    - talk: a run of sentences with a breath either side, never cut inside a
      word (ends moved into the nearest pause);
    - laugh: from what led to it (LEAD_S before) to just after it dies;
    - action: a stretch of movement from just before it starts until it
      settles;
    - hold: a still stretch (a view, a detail), its steadiest seconds;
    - whole: a short clip as filmed.
    Moments may overlap: they are choices, and the plan's checker keeps two
    that share seconds from both being shown."""
    evs = events(rec, listen=listen)
    dur = float(rec.get("duration") or 0.0)
    out: list[dict] = []

    def add(kind: str, a: float, b: float) -> None:
        a, b = max(0.0, a), min(dur, b)
        if b - a < MIN_MOMENT_S:
            return
        for m in out:           # the same seconds again under another name
            if m["kind"] == kind and abs(m["t0"] - a) < 0.4 and abs(m["t1"] - b) < 0.4:
                return
        out.append({"clip": rec["id"], "name": rec.get("name"), "t0": round(a, 2), "t1": round(b, 2), "kind": kind,
                    "what": _line(kind, evs, a, b)})

    says = [e for e in evs if e["kind"] == "says"]
    # runs of talk: sentences less than 1.2 s apart belong together
    run: list[dict] = []
    groups: list[list[dict]] = []
    for e in says:
        if run and e["t0"] - run[-1]["t1"] > 1.2:
            groups.append(run)
            run = []
        run.append(e)
    if run:
        groups.append(run)
    for g in groups:
        a = _snap_out(rec, g[0]["t0"] - BREATH_S, g[0]["t0"] - 0.8, g[0]["t0"] - 0.05)
        b = _snap_out(rec, g[-1]["t1"] + BREATH_S, g[-1]["t1"] + 0.05, g[-1]["t1"] + 0.9)
        add("talk", a, b)
        if len(g) > 1:          # each sentence alone is a choice too
            for e in g:
                add("talk", _snap_out(rec, e["t0"] - BREATH_S, e["t0"] - 0.6, e["t0"] - 0.05),
                    _snap_out(rec, e["t1"] + BREATH_S, e["t1"] + 0.05, e["t1"] + 0.7))
    for e in evs:
        if e["kind"] == "laughs":
            add("laugh", e["t0"] - LEAD_S, e["t1"] + 0.6)
        elif e["kind"] == "moves" and e["t1"] - e["t0"] >= 1.0:
            add("action", e["t0"] - 0.4, e["t1"] + 0.5)
        elif e["kind"] == "holds":
            add("hold", e["t0"] + 0.2, min(e["t1"] - 0.1, e["t0"] + 6.0))
    if dur <= 6.0 or not out:
        add("whole", 0.15 if dur > 1.5 else 0.0, dur - (0.15 if dur > 1.5 else 0.0))
    out.sort(key=lambda m: (m["t0"], m["t1"]))
    for k, m in enumerate(out, 1):
        m["id"] = f"{rec['id']}@{k}"
    return out


# --------------------------------------------------------------------------
# the filmstrip: the clip as timestamped frames
# --------------------------------------------------------------------------

def strip_times(rec: dict, most: int = 12, t0: float = 0.0, t1: float | None = None) -> list[int]:
    """Which index samples to show for [t0, t1]: the first and last, then
    the ones where the picture changed most since the one before it, so a
    held shot costs few frames and a busy one gets many. -> sample indices."""
    ts = times(rec)
    t1 = float(rec.get("duration") or 0.0) if t1 is None else t1
    idx = [k for k, t in enumerate(ts) if t0 - 0.5 <= t <= t1 + 0.5]
    if len(idx) <= most:
        return idx
    mot = (rec.get("signals") or {}).get("motion") or []
    sub = (rec.get("signals") or {}).get("subject") or []
    tr = track(rec)
    score = {}
    for j, k in enumerate(idx):
        if j in (0, len(idx) - 1):
            score[k] = 1e9
            continue
        m = float(mot[k]) if k < len(mot) else 0.0
        ds = abs(float(sub[k]) - float(sub[k - 1])) if 0 < k < len(sub) else 0.0
        df = abs(tr[k]["faces"] - tr[k - 1]["faces"]) + (tr[k]["laugh"] >= LAUGH_ON) * 2
        score[k] = m / 40.0 + ds * 3.0 + df
    # half of them spread over the whole clip (one in every stretch), then the busiest of the
    # rest; of equals, the one farthest from a frame already shown
    half = max(2, most // 2)
    keep = {idx[min(len(idx) - 1, int(round(i * (len(idx) - 1) / (half - 1))))] for i in range(half)}
    while len(keep) < most:
        rest = [k for k in idx if k not in keep]
        if not rest:
            break
        keep.add(max(rest, key=lambda k: (round(score[k], 2), min(abs(k - j) for j in keep))))
    return sorted(keep)


def filmstrip(rec: dict, most: int = 12, t0: float = 0.0, t1: float | None = None, cell: tuple[int, int] | None = None,
              cols: int | None = None, raw: bool = False):
    """One sheet of the clip's frames in time order, each with its second
    in the corner (source time), as a JPEG (`raw`: the pixels). None when
    the samples are gone."""
    from . import selfcheck as sc
    idx = strip_times(rec, most, t0, t1)
    files = (rec.get("samples") or {}).get("files") or []
    ts = times(rec)
    paths = [str(_dir(rec) / files[k]) for k in idx if k < len(files)]
    if not paths:
        return None
    tall = (rec.get("height") or 0) > (rec.get("width") or 0)
    w, h = cell or ((135, 240) if tall else (240, 135))
    cols = cols or min(len(paths), 12 if tall else 6)
    rows = math.ceil(len(paths) / cols)
    stills, _missing = sc._decode(paths, w, h)
    pad = 4
    sheet = np.zeros((rows * (h + pad) + pad, cols * (w + pad) + pad, 3), np.uint8)
    sheet[:] = (12, 12, 12)
    for j, k in enumerate(idx[:len(paths)]):
        r, c = divmod(j, cols)
        y, x = pad + r * (h + pad), pad + c * (w + pad)
        sheet[y:y + h, x:x + w] = stills[j]
        label = f"{ts[k]:.0f}s" if ts[k] >= 10 else f"{ts[k]:.1f}s"
        sheet[y:y + 18, x:x + sc._text_w(label, 2) + 6] = (0, 0, 0)
        sc._text(sheet, label, x + 3, y + 2, 2, (255, 230, 120))
    return sheet if raw else sc._jpeg(sheet)


def page(recs: list[dict], most: int = 10, cell: tuple[int, int] | None = None, cols: int = 12) -> bytes | None:
    """Several clips' filmstrips on one sheet, one clip under the other in
    the order given, each row numbered (#1, #2 …) at its left edge."""
    from . import selfcheck as sc
    strips = [(k, filmstrip(r, most, cell=cell, cols=cols, raw=True)) for k, r in enumerate(recs, 1)]
    strips = [(k, s) for k, s in strips if s is not None]
    if not strips:
        return None
    w = max(s.shape[1] for _, s in strips) + 46
    out = np.zeros((sum(s.shape[0] for _, s in strips), w, 3), np.uint8)
    out[:] = (12, 12, 12)
    y = 0
    for k, s in strips:
        out[y:y + s.shape[0], 46:46 + s.shape[1]] = s
        sc._text(out, f"#{k}", 4, y + 10, 2, (255, 255, 255))
        y += s.shape[0]
    return sc._jpeg(out)


def describe(rec: dict, listen: bool = True) -> str:
    """The clip as text for whoever directs the edit: when it was filmed,
    how long, and its events with their seconds."""
    lines = []
    for e in events(rec, listen=listen):
        if e["kind"] in ("enters", "leaves", "quiet") and e["t1"] - e["t0"] < 0.8:
            continue
        span = f"{e['t0']:.1f}-{e['t1']:.1f}s"
        lines.append(f"  {span} {e['kind']}" + (f": “{e['text']}”" if e["kind"] == "says" and e["text"] else ""))
    return "\n".join(lines)
