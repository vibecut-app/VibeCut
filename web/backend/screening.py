"""Watching the finished file as an editor would: the screening.

Why this exists (the brief of 2026-12-14, phase 7: "review the actual
render ... rather than relying solely on the edit plan"). shipcheck.py
reads an export for faults (a black frame, clipping, a caption off the
frame). Nothing read it for the *edit*: whether the voice the plan kept can
be heard in the file, whether the music ever moves, whether the rhythm is a
metronome, whether two shots in a row are the same picture, whether a cut
lands inside a word.

`screen(path, board, clips)` reads the rendered file once more, small:

- frames of it at a steady step on timestamped sheets (`sheets`), for
  whoever reviews it to look at -- the file, not the plan;
- its sound, second by second: loudness, and Apple's on-device classifier
  on the *mix* (a voice, music, laughter), nothing leaving the Mac;
- and holds both against the timeline the file was made from.

It returns notes in the file's own seconds, each with the number behind it,
and what it could not check. It changes nothing: a note is for the director
(a person or a model) to revise the cut plan with, and Make it again.

Every limit is a prior. `tests/test_screening.py`.
"""

from __future__ import annotations

import math
import subprocess

import numpy as np

from . import reading, timeline

STEP_S = 1.0               # one frame of the file a second on the sheets
SHEET_FRAMES = 48
EVEN_CV = 0.35             # shot lengths this alike read as a metronome (the pros: 0.8-1.6, house.py)
FLAT_DB = 2.5              # the music moving less than this over the whole file is "one level"
VOICE_LOST = 0.3           # a kept voice the classifier hears in under this share of its seconds
ALIKE = 0.86               # two shots in a row this alike are the same picture again
OPEN_S = 3.0               # the opening: what the first seconds hold
LONG_NOTHING_S = 6.0       # a shot this long in which nothing measured happens
FOLLOWS = 0.3              # a shot's sound is in the file when the file's loudness follows the clip's at least this closely
DEAD_DB = -70.0            # the file this quiet under a shot that has sound: nothing is there


def _mmss(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:04.1f}"


def probe(path: str) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "csv=p=0", path], capture_output=True, text=True)
    nums = [x for x in p.stdout.replace("\n", ",").split(",") if x.strip()]
    try:
        return {"w": int(nums[0]), "h": int(nums[1]), "seconds": float(nums[2])}
    except (IndexError, ValueError):
        return {"w": 0, "h": 0, "seconds": 0.0}


def frames(path: str, step: float = STEP_S, cell: tuple[int, int] | None = None) -> tuple[np.ndarray, list[float]]:
    """The file's picture every `step` seconds, small. -> (frames, their seconds)."""
    info = probe(path)
    tall = info["h"] > info["w"]
    w, h = cell or ((108, 192) if tall else (192, 108))
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps=1/{step},scale={w}:{h}", "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-"], capture_output=True, timeout=600)
    n = len(p.stdout) // (w * h * 3)
    fr = np.frombuffer(p.stdout[:n * w * h * 3], np.uint8).reshape(n, h, w, 3) if n else np.zeros((0, h, w, 3), np.uint8)
    # ffmpeg's fps filter takes the frame nearest each step's middle
    return fr, [round(k * step + step / 2, 2) for k in range(n)]


def sheets(path: str, step: float = STEP_S, cols: int = 12, marks: list[float] | None = None) -> list[bytes]:
    """Timestamped contact sheets of the file itself. `marks`: seconds where
    the timeline cuts; the frame after each gets a line down its left edge,
    so a reviewer sees where the shots are."""
    from . import selfcheck as sc
    fr, ts = frames(path, step)
    out = []
    for i in range(0, len(fr), SHEET_FRAMES):
        part, tpart = fr[i:i + SHEET_FRAMES], ts[i:i + SHEET_FRAMES]
        h, w = part.shape[1:3]
        rows = math.ceil(len(part) / cols)
        pad = 4
        sheet = np.zeros((rows * (h + pad) + pad, cols * (w + pad) + pad, 3), np.uint8)
        sheet[:] = (12, 12, 12)
        for j, (f, t) in enumerate(zip(part, tpart)):
            r, c = divmod(j, cols)
            y, x = pad + r * (h + pad), pad + c * (w + pad)
            sheet[y:y + h, x:x + w] = f
            if marks and any(t - step < m <= t for m in marks):
                sheet[y:y + h, x:x + 3] = (255, 80, 60)
            label = f"{int(t // 60)}.{int(t % 60):02d}"
            sheet[y:y + 18, x:x + sc._text_w(label, 2) + 6] = (0, 0, 0)
            sc._text(sheet, label, x + 3, y + 2, 2, (255, 230, 120))
        out.append(sc._jpeg(sheet))
    return out


def sound_of(path: str) -> dict:
    """The file's own sound: loudness LEVEL_HZ times a second (dB), and per
    second what the on-device classifier hears in the mix. `heard` False
    when there is no classifier (not a Mac): the voice checks are then
    "not checked"."""
    from . import sound
    sr = 8000
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                       capture_output=True, timeout=600)
    x = np.frombuffer(p.stdout[:len(p.stdout) // 2 * 2], "<i2").astype(np.float32) / 32768.0
    hop = sr // reading.LEVEL_HZ
    n = len(x) // hop
    db = (20 * np.log10(np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12) + 1e-9)) if n else np.zeros(0)
    out = {"db": db, "heard": False, "voice": [], "music": [], "laughter": []}
    try:
        binary = sound.ensure_built()
        ws = sound._classify(binary, path) if binary is not None else None
    except Exception:  # noqa: BLE001 -- no classifier: said in the report
        ws = None
    if ws:
        secs = int(math.ceil(len(x) / sr))
        out.update(heard=True, **{k: sound.per_second(ws, secs, k) for k in ("voice", "music", "laughter")})
    return out


def _mean(xs: list[float], a: float, b: float) -> float | None:
    part = xs[int(a):max(int(a) + 1, int(math.ceil(b)))]
    return float(np.mean(part)) if part else None


def screen(path: str, board: dict, clips: dict[str, dict], listen: bool = True) -> dict:
    """-> {seconds, shots, stats, notes: [{t, kind, text, value}], not_checked,
    sound}. Notes in the file's seconds; nothing is changed."""
    items = [it for it in timeline.layout(board) if it.get("kind") == "shot"]
    info = probe(path)
    snd = sound_of(path)
    notes: list[dict] = []
    not_checked: list[str] = []

    def note(t: float, kind: str, text: str, value=None) -> None:
        notes.append({"t": round(t, 2), "at": _mmss(t), "kind": kind, "text": text, "value": value})

    lens = [it["seq_end"] - it["seq_start"] for it in items]
    stats: dict = {"shots": len(items), "seconds": round(info["seconds"], 2)}
    if lens:
        med = float(np.median(lens))
        cv = float(np.std(lens) / (np.mean(lens) + 1e-9))
        stats.update(median_shot_s=round(med, 2), shortest_s=round(min(lens), 2), longest_s=round(max(lens), 2),
                     unevenness=round(cv, 2))
        if len(lens) >= 6 and cv < EVEN_CV:
            note(0.0, "mechanical pacing", f"The shots are nearly all one length ({med:.1f} s, unevenness {cv:.2f}; "
                                           f"vlogs people love run 0.8-1.6): it reads as a metronome.", round(cv, 2))

    # ---- sound: does the music ever move, is the voice the plan kept heard in the file
    m = (board.get("music") or {})
    db = snd["db"]
    if len(db):
        per = [float(np.mean(db[k * reading.LEVEL_HZ:(k + 1) * reading.LEVEL_HZ])) for k in range(len(db) // reading.LEVEL_HZ)]
        stats["loudness_spread_db"] = round(float(np.percentile(per, 90) - np.percentile(per, 10)), 1) if per else 0.0
    if m.get("track"):
        ducks = m.get("duck") or []
        total = items[-1]["seq_end"] if items else 0.0
        low = sum(min(b, total) - max(a, 0.0) for a, b, g in ducks if g <= 0.3 and b > a)
        stats["music_out_of_the_way_s"] = round(low, 1)
        stats["music_levels"] = sorted({round(float(g), 2) for _a, _b, g in ducks} | {1.0})
        if snd["heard"]:
            mus = snd["music"]
            stats["music_heard_share"] = round(float(np.mean([x >= 0.5 for x in mus])), 2) if mus else 0.0
        if total and low < 0.05 * total and stats.get("loudness_spread_db", 99) < FLAT_DB * 2:
            note(0.0, "music at one level", "The music plays under everything at one level; nothing in the sound "
                                            "marks a scene, a line or a pause.", stats.get("loudness_spread_db"))
    else:
        stats["music_out_of_the_way_s"] = None

    for it in items:
        rec = clips.get(it["clip_id"]) or {}
        a, b = float(it["src_start"]), float(it["src_end"])
        t0, t1 = float(it["seq_start"]), float(it["seq_end"])
        evs = [e for e in reading.events(rec, listen=listen) if e["t0"] < b and e["t1"] > a] if rec else []
        said = [e for e in evs if e["kind"] == "says"]
        # a cut inside a word
        for r in reading.words(rec, listen=listen) if rec else []:
            for w in r.get("words") or []:
                if not any(ch.isalnum() for ch in w["t"]):
                    continue            # a punctuation mark the recogniser timed is not a word
                for edge, name in ((a, "starts"), (b, "ends")):
                    if w["s"] + 0.06 < edge < w["e"] - 0.06:
                        note(t0 if name == "starts" else t1, "interrupted dialogue",
                             f"The shot {name} inside the word “{w['t'].strip()}” ({rec.get('name')} at {edge:.2f} s).",
                             round(edge, 2))
        # a sentence cut off: it began in the shot and runs past its end by more than a breath
        for e in said:
            if e["text"] and a <= e["t0"] < b - 0.3 and e["t1"] > b + 0.4 and not it.get("mute"):
                note(t1, "interrupted dialogue", f"“{e['text'][:60]}” is cut off {e['t1'] - b:.1f} s before it ends "
                                                 f"({rec.get('name')}).", round(e["t1"] - b, 2))
        # the voice the edit kept: is it in the file
        talk_s = sum(min(b, e["t1"]) - max(a, e["t0"]) for e in said)
        if talk_s >= 1.0 and not it.get("mute") and float(it.get("gain", 1.0) or 1.0) >= 0.8:
            if snd["heard"]:
                v = _mean(snd["voice"], t0, t1)
                mu = _mean(snd["music"], t0, t1)
                if v is not None and v < VOICE_LOST:
                    note(t0, "voice lost in the mix", f"Someone talks in this shot ({rec.get('name')}) but the file's sound "
                                                      f"reads as voice only {v:.2f} there (music {mu or 0:.2f}).", round(v, 2))
            elif "voice in the mix" not in not_checked:
                not_checked.append("voice in the mix")
        # sound that should lead: is the clip's own sound in the file at all. Only where the music
        # is out of the way (else the song's loudness is what the file follows), at filmed speed.
        gain = 0.0 if it.get("mute") else float(it.get("gain", 1.0) or 1.0)
        clear = not m.get("track") or any(x <= t0 + 0.4 and y >= t1 - 0.4 and g <= 0.1 for x, y, g in (m.get("duck") or []))
        if rec and clear and gain >= 0.3 and t1 - t0 >= 1.0 and float(it.get("speed") or 1.0) == 1.0 and not it.get("freeze"):
            want = reading.level(rec)[int(a * reading.LEVEL_HZ):int(b * reading.LEVEL_HZ)]
            got = db[int(t0 * reading.LEVEL_HZ):int(t1 * reading.LEVEL_HZ)]
            k = min(len(want), len(got))
            if k >= reading.LEVEL_HZ and float(np.median(want[:k])) > reading.SILENT_DB:
                dead = float(np.median(got[:k])) < DEAD_DB
                c = None
                if float(np.std(want[:k])) >= 2.0 and float(np.std(got[:k])) > 1e-6:
                    c = float(np.corrcoef(want[:k], got[:k])[0, 1])
                if dead or (c is not None and c < FOLLOWS):
                    note(t0, "kept sound missing", f"This shot's own sound should lead here ({rec.get('name')}), but the file "
                         + ("is silent." if dead else f"doesn't follow it (its loudness matches the clip's only {c:.2f})."),
                         None if c is None else round(c, 2))
        # a long shot where nothing measured happens
        if t1 - t0 >= LONG_NOTHING_S and not [e for e in evs if e["kind"] in ("says", "laughs", "moves", "sound", "enters", "lens")]:
            note(t0, "nothing happens", f"{t1 - t0:.1f} s of {rec.get('name')} in which nothing measured happens "
                                        "(no one talks, nothing moves).", round(t1 - t0, 1))

    # ---- picture: the same view twice in a row, read from the file's own frames
    fr, ts = frames(path, 0.5, (32, 18) if info["w"] >= info["h"] else (18, 32))
    if len(fr) and len(items) > 1:
        def sig(t: float) -> np.ndarray | None:
            k = int(np.argmin([abs(x - t) for x in ts]))
            v = fr[k].astype(np.float32).reshape(-1)
            v = v - v.mean()
            return v / (np.linalg.norm(v) + 1e-6)
        for x, y in zip(items, items[1:]):
            if x["clip_id"] == y["clip_id"] and abs(y["src_start"] - x["src_end"]) < 0.05:
                continue            # one shot cut in two: not a repeat
            sa = sig((x["seq_start"] + x["seq_end"]) / 2)
            sb_ = sig((y["seq_start"] + y["seq_end"]) / 2)
            c = float(sa @ sb_)
            if c >= ALIKE:
                note(y["seq_start"], "same picture again", f"This shot looks like the one before it "
                                                           f"(the file's frames are {c:.2f} alike).", round(c, 2))
    elif not len(fr):
        not_checked.append("the picture (the file's frames couldn't be read)")

    # ---- the opening and the ending
    if items:
        first = [it for it in items if it["seq_start"] < OPEN_S]
        happens = False
        for it in first:
            rec = clips.get(it["clip_id"]) or {}
            evs = reading.events(rec, listen=listen) if rec else []
            happens |= any(e["kind"] in ("says", "laughs", "moves", "lens") and e["t0"] < it["src_end"] and e["t1"] > it["src_start"]
                           for e in evs)
        if not happens:
            note(0.0, "weak opening", f"In the first {OPEN_S:.0f} s nobody talks, laughs or looks at the lens and nothing moves.")
        last = items[-1]
        stats["last_shot_s"] = round(last["seq_end"] - last["seq_start"], 2)
        if stats["last_shot_s"] < 1.2:
            note(last["seq_start"], "weak ending", f"The last shot is on for {stats['last_shot_s']:.1f} s: the video stops rather than ends.",
                 stats["last_shot_s"])
    if abs(info["seconds"] - (items[-1]["seq_end"] if items else 0.0)) > 0.25:
        note(0.0, "plan and file differ", f"The timeline is {items[-1]['seq_end'] if items else 0:.2f} s, the file {info['seconds']:.2f} s.",
             round(info["seconds"] - (items[-1]["seq_end"] if items else 0.0), 2))
    notes.sort(key=lambda n: n["t"])
    return {"seconds": round(info["seconds"], 2), "stats": stats, "notes": notes, "not_checked": not_checked,
            "cuts": [round(it["seq_start"], 2) for it in items[1:]],
            "sound": {"heard": snd["heard"], "voice": snd["voice"], "music": snd["music"], "laughter": snd["laughter"]}}


# --------------------------------------------------------------------------
# a bounded revision: the notes that a timeline operation can answer
# --------------------------------------------------------------------------

MAX_FIXES = 6              # one revision changes at most this many shots
MAX_DROP_SHARE = 0.25      # ...and takes out at most this share of them
NOTHING_TO_S = 3.5         # a long shot where nothing happens is brought down to this
FINISH_S = 1.6             # a sentence cut off by no more than this is let finish
END_TO_S = 2.0             # a last shot that just stops is held this long, where it was filmed
ROUNDS = 1                 # one revision per export: never a loop


def revise(report: dict, board: dict, clips: dict[str, dict], listen: bool = True) -> tuple[list[dict], list[str], list[dict]]:
    """The screening's notes answered with the board's own operations, once:
    -> (ops, what each does in plain words, the notes left for a person).

    - the same picture again -> the later of the two is taken out (never a
      shot someone talks in, never the first or last);
    - a long shot where nothing happens -> trimmed to NOTHING_TO_S around
      its middle;
    - a sentence cut off by at most FINISH_S -> the shot runs until it ends
      (only where that footage exists and isn't shown next);
    - a last shot that just stops -> held to END_TO_S where it was filmed.

    Everything else (a weak opening, music at one level, mechanical pacing,
    a voice lost in the mix) is a judgment about the whole cut: it is left
    as a note for whoever directs the next version. At most MAX_FIXES
    changes and MAX_DROP_SHARE of the shots dropped."""
    items = [it for it in timeline.layout(board) if it.get("kind") == "shot"]
    ops: list[dict] = []
    said: list[str] = []
    left: list[dict] = []
    touched: set[str] = set()
    drops = 0

    def at(t: float, end: bool = False):
        for k, it in enumerate(items):
            edge = it["seq_end"] if end else it["seq_start"]
            if abs(edge - t) < 0.06:
                return k, it
        return None, None

    for n in report.get("notes") or []:
        if len(said) >= MAX_FIXES:
            left.append(n)
            continue
        kind = n["kind"]
        if kind == "same picture again":
            k, it = at(n["t"])
            rec = clips.get(it["clip_id"]) if it else None
            talks = bool(rec) and any(e["kind"] in ("says", "laughs") and e["t0"] < it["src_end"] and e["t1"] > it["src_start"]
                                      for e in reading.events(rec, listen=listen))
            if it and 0 < k < len(items) - 1 and not talks and it["key"] not in touched and not it.get("freeze") \
                    and drops + 1 <= MAX_DROP_SHARE * len(items):
                ops.append({"op": "drop_shot", "shot": it["key"]})
                said.append(f"Took out the shot at {n['at']}: it showed the same picture as the one before it.")
                touched.add(it["key"])
                drops += 1
                continue
        elif kind == "nothing happens":
            k, it = at(n["t"])
            if it and it["key"] not in touched and not it.get("freeze") and k < len(items) - 1:
                mid = (it["src_start"] + it["src_end"]) / 2
                ops.append({"op": "trim", "shot": it["key"], "edge": "in", "to": round(mid - NOTHING_TO_S / 2, 3)})
                ops.append({"op": "trim", "shot": it["key"], "edge": "out", "to": round(mid + NOTHING_TO_S / 2, 3)})
                said.append(f"Shortened the shot at {n['at']} from {it['seq_end'] - it['seq_start']:.1f} s to {NOTHING_TO_S:.1f} s: nothing happens in it.")
                touched.add(it["key"])
                continue
        elif kind == "interrupted dialogue" and "cut off" in n["text"]:
            k, it = at(n["t"], end=True)
            more = float(n.get("value") or 0.0)
            rec = clips.get(it["clip_id"]) if it else None
            nxt = items[k + 1] if it and k + 1 < len(items) else None
            free = rec and it["src_end"] + more + 0.2 <= float(rec.get("duration") or 0.0) and not (
                nxt and nxt["clip_id"] == it["clip_id"] and nxt["src_start"] < it["src_end"] + more + 0.2 and nxt["src_end"] > it["src_end"])
            if it and 0 < more <= FINISH_S and free and it["key"] not in touched and float(it.get("speed") or 1.0) == 1.0:
                ops.append({"op": "trim", "shot": it["key"], "edge": "out", "to": round(it["src_end"] + more + 0.2, 3)})
                said.append(f"Let the sentence at {n['at']} finish ({more:.1f} s more).")
                touched.add(it["key"])
                continue
        elif kind == "weak ending" and items:
            it = items[-1]
            rec = clips.get(it["clip_id"]) or {}
            room = float(rec.get("duration") or 0.0) - it["src_start"]
            if room >= END_TO_S and it["key"] not in touched and not it.get("freeze") and float(it.get("speed") or 1.0) == 1.0:
                ops.append({"op": "trim", "shot": it["key"], "edge": "out", "to": round(it["src_start"] + END_TO_S, 3)})
                said.append(f"Held the last shot {END_TO_S:.1f} s instead of {it['seq_end'] - it['seq_start']:.1f}: the video ended abruptly.")
                touched.add(it["key"])
                continue
        left.append(n)
    return ops, said, left
