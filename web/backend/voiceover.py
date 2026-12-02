"""Follow the voiceover: the creator's own narration as the spine of the edit.

Adapted from the semantic-anchor method in montage-vlog-compiler (MIT; see
NOTICE). It is opt-in: VibeCut's default path needs no transcript, because
most vlog footage has none. But when the creator has recorded narration --
or written one -- the words decide what is on screen and for how long, and
footage that matches nothing said is decoration.

What is taken from the method, and why:

- **The voice sets the time.** Each line holds the screen from when it
  starts until the next begins. Picture is cut to the words, not the other
  way round.
- **What is said decides what is shown.** A line that names something
  filmable (food, the sea, a temple, people) is matched to shots whose
  on-device labels say so. The labels only *recall* candidates; which one
  is used is decided by how well it is made, never by the label's own
  confidence -- a confident label is still a guess about the picture.
- **A gap is a gap.** A line nothing on the shelf shows -- or an abstract
  line ("I finally felt free") that needs an action, a reaction or a place
  to stand for it -- is left as a gap of the right length and listed, not
  covered with a pretty unrelated shot. Covering it hides the problem in
  the film; listing it lets the creator film one or choose one.
- **The same clip doesn't play twice in a row**, and a long line is split
  across a few shots rather than chopped into fragments.
- **Timing says where it came from.** A recording transcribed on this Mac
  (speech.py) gives `measured` timing: each line starts where the voice
  does. A subtitle file gives `estimated` timing (it was never checked
  against the recording); a plain script gives `text_only` (lengths guessed
  from word counts). Nothing here ever claims the picture is locked to the
  voice -- only watching it can.

Since 2026-10-26 the voiceover is reachable in the app (the Audio tab with
nothing clicked, and the name menu): a recording is transcribed here
(`from_transcript`), the proposal lands as one turn on the working board
(app.api_voiceover: choose_option + the narration on its own sound strip +
subtitles of it as heard captions, `caption_ops`), music ducks under the
strip (audiomix, bed.TALK_DUCK), and a gap is filled from Media with
board.fill_gap. No model writes or picks anything; no speech leaves the Mac.
**Hold to record** (the user, 2026-10-26: "press hold and do a voice over"):
each hold is a take recorded over the picture from the playhead
(`take`, `merge_takes`, `script_of_takes`); a take over an earlier one
replaces that stretch, and the takes together are the script.
"""

from __future__ import annotations

import re

from . import storyboard as sb

MIN_SHOT_S = 1.5        # shorter than this is a flash, not a shot
SHOT_EVERY_S = 3.0      # a long line gets roughly one shot per this much
CJK_PER_S = 4.0         # spoken Mandarin, characters per second
WORDS_PER_S = 2.5       # spoken English, words per second

# Chinese words for the same themes the direction line understands.
ZH = {
    "吃": "food", "美食": "food", "饭": "food", "餐": "food", "咖啡": "food", "早餐": "food",
    "甜品": "food", "面": "food", "小吃": "food", "市场": "food", "菜": "food",
    "海": "sea", "沙滩": "sea", "海边": "sea", "船": "sea",
    "夜": "night", "晚上": "night", "灯": "night", "烟花": "night",
    "寺": "temple", "神社": "temple", "庙": "temple", "教堂": "temple",
    "猫": "animal", "狗": "animal", "鸟": "animal", "动物": "animal",
    "朋友": "people", "家人": "people", "宝宝": "people", "孩子": "people", "妈妈": "people",
    "爸爸": "people", "人群": "people",
    "山": "nature", "花": "nature", "树": "nature", "公园": "nature", "湖": "nature", "河": "nature",
    "街": "city", "城市": "city", "地铁": "city", "车站": "city", "楼": "city",
    "音乐": "music", "演出": "music", "唱": "music", "跳舞": "dance",
}

# A recording's lines: a sentence the recogniser returned, split again where
# the speaker stops for this long -- a new thought wants a new picture. [prior]
LINE_PAUSE_S = 0.8
CAPTION_TAIL_S = 0.15   # a subtitle stays this much past its last word
MIN_PIECE_S = 0.3       # what's left of a take after a newer one over it, if it's worth keeping
# What a recording may be: anything ffmpeg reads sound from.
AUDIO_EXT = {".m4a", ".mp3", ".wav", ".aiff", ".aif", ".caf", ".aac", ".ogg", ".flac", ".opus", ".webm",
             ".mp4", ".mov"}

TC = r"(?:(\d+):)?(\d{1,2}):(\d{2})[,.](\d{1,3})"
CUE = re.compile(rf"{TC}\s*-->\s*{TC}")


def _secs(h, m, s, ms) -> float:
    return int(h or 0) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000


def _speak_time(text: str) -> float:
    cjk = len(re.findall(r"[㐀-鿿]", text))
    words = len(re.findall(r"[A-Za-z0-9']+", text))
    return max(MIN_SHOT_S, cjk / CJK_PER_S + words / WORDS_PER_S)


def parse(text: str) -> dict:
    """Subtitles (SRT / WebVTT) or a plain script -> timed lines."""
    lines: list[dict] = []
    if CUE.search(text):
        for block in re.split(r"\n\s*\n", text.replace("\r", "").strip()):
            rows = block.strip().split("\n")
            for k, row in enumerate(rows):
                m = CUE.search(row)
                if m:
                    words = " ".join(r.strip() for r in rows[k + 1:] if r.strip())
                    words = re.sub(r"<[^>]+>", "", words).strip()
                    if words:
                        g = m.groups()
                        lines.append({"text": words, "start": _secs(*g[:4]), "end": _secs(*g[4:])})
                    break
        lines.sort(key=lambda x: x["start"])
        timing, source = "estimated", "subtitles"
    else:
        t = 0.0
        for chunk in re.split(r"(?<=[。！？!?；;])|(?<=\.)\s+|\n+", text):
            chunk = (chunk or "").strip()
            if not chunk:
                continue
            d = _speak_time(chunk)
            lines.append({"text": chunk, "start": round(t, 3), "end": round(t + d, 3)})
            t += d
        timing, source = "text_only", "script"
    _finish(lines)
    return {"source": source, "timing": timing, "lines": lines,
            "total": round(lines[-1]["to"], 3) if lines else 0.0}


def _finish(lines: list[dict]) -> None:
    for i, ln in enumerate(lines):
        # A line holds the screen until the next one starts; the first from 0.
        ln["i"] = i
        ln["from"] = 0.0 if i == 0 else ln["start"]
        ln["to"] = lines[i + 1]["start"] if i + 1 < len(lines) else ln["end"]


def _lines_of(rows: list[dict], offset: float = 0.0) -> list[dict]:
    """speech.transcribe's rows -> lines with their words, `offset` seconds
    later in the edit than in the file (a take recorded from the playhead).
    A sentence is split again at a pause of LINE_PAUSE_S or more."""
    cjk = any(re.search(r"[㐀-鿿]", r.get("text", "")) for r in rows)
    lines: list[dict] = []
    for r in rows:
        ws = [w for w in r.get("words", []) if w.get("t", "").strip()]
        if not ws:
            continue
        groups: list[list[dict]] = [[ws[0]]]
        for prev, w in zip(ws, ws[1:]):
            if w["s"] - prev["e"] >= LINE_PAUSE_S:
                groups.append([w])
            else:
                groups[-1].append(w)
        for g in groups:
            text = ("".join(w["t"].strip() for w in g) if cjk else " ".join(w["t"].strip() for w in g)).strip()
            if text:
                lines.append({"text": text, "start": round(float(g[0]["s"]) + offset, 3),
                              "end": round(float(g[-1]["e"]) + offset, 3),
                              "words": [{"t": w["t"], "s": round(w["s"] + offset, 3), "e": round(w["e"] + offset, 3),
                                         "c": w.get("c")} for w in g]})
    lines.sort(key=lambda x: x["start"])
    return lines


def from_transcript(rows: list[dict], duration: float, path: str, name: str) -> dict:
    """What the Mac heard in a recording (speech.transcribe's rows, with a
    confidence per word) -> timed lines, `measured`: the picture changes
    where the voice does, not where a file or a word count guessed. Each
    line keeps its words, so subtitles of it can mark what was doubted."""
    lines = _lines_of(rows)
    _finish(lines)
    return {"source": "recording", "timing": "measured", "lines": lines,
            "total": round(lines[-1]["to"], 3) if lines else 0.0,
            "file": path, "name": name, "duration": round(float(duration), 3)}


# ---- takes: held down and spoken over the picture ------------------------

def take(n: int, rows: list[dict], at: float, dur: float, path: str, raw: str | None = None) -> dict:
    """One hold of the record button: `path` (the file the strip plays),
    recorded from edit second `at` for `dur` seconds, with what was heard
    in it (empty rows: nothing heard, or no recogniser here). `src` is the
    window of the file still in use: a later take over this one trims it."""
    return {"id": f"t{n}", "n": n, "at": round(float(at), 3), "src": [0.0, round(float(dur), 3)],
            "path": path, "raw": raw, "lines": _lines_of(rows, float(at)), "heard": bool(rows)}


def merge_takes(takes: list[dict], new: dict) -> list[dict]:
    """A new take replaces the stretch it covers: an earlier take under it
    loses that part (its strip trimmed to the piece before and the piece
    after, as its own entries; its lines inside the stretch dropped). Takes
    come back in edit order."""
    a, b = new["at"], new["at"] + (new["src"][1] - new["src"][0])
    out: list[dict] = []
    for t in takes:
        p, q = t["at"], t["at"] + (t["src"][1] - t["src"][0])
        if q <= a + 1e-6 or p >= b - 1e-6:
            out.append(t)
            continue
        keep = [ln for ln in t["lines"] if ln["end"] <= a + 1e-6 or ln["start"] >= b - 1e-6]
        if a - p >= MIN_PIECE_S:
            out.append({**t, "id": f"{t['id']}a", "src": [t["src"][0], round(t["src"][0] + (a - p), 3)],
                        "lines": [ln for ln in keep if ln["end"] <= a + 1e-6]})
        if q - b >= MIN_PIECE_S:
            out.append({**t, "id": f"{t['id']}b", "at": round(b, 3), "src": [round(t["src"][0] + (b - p), 3), t["src"][1]],
                        "lines": [ln for ln in keep if ln["start"] >= b - 1e-6]})
    out.append(new)
    out.sort(key=lambda t: t["at"])
    return out


def script_of_takes(takes: list[dict]) -> dict:
    """The takes together, as the script the proposal and the captions read:
    their lines in edit order. `recorded`: timed against the picture while it
    played, so this is the one case the picture really is locked to the voice."""
    lines = sorted((dict(ln) for t in takes for ln in t["lines"]), key=lambda x: x["start"])
    _finish(lines)
    return {"source": "recorded", "timing": "measured", "recorded": True, "takes": takes, "lines": lines,
            "total": round(lines[-1]["to"], 3) if lines else 0.0, "name": "Your voice",
            "heard": all(t["heard"] for t in takes)}


def strip_ops(script: dict, source: str = "take") -> list[dict]:
    """The narration under the picture: one sound strip per take (its window
    of its file, at its place), or the one dropped file from 0. `source`
    says which way the takes came in (narration.py): spoken over the picture
    ("take"), or said to the Director and approved ("talk")."""
    if script.get("takes"):
        return [{"op": "add_audio", "path": t["path"], "start": t["src"][0], "end": t["src"][1],
                 "dur": round(t["src"][1] - t["src"][0], 3), "at": t["at"], "role": "voice", "source": source,
                 "name": f"Your voice · take {t['n']}" if len(script["takes"]) > 1 else "Your voice"}
                for t in script["takes"]]
    if script.get("file"):
        return [{"op": "add_audio", "path": script["file"], "dur": script["duration"], "at": 0.0,
                 "name": "Your voiceover", "role": "voice", "source": "upload"}]
    return []


def duration_of(path: str) -> float:
    """Seconds of sound in a file, by ffprobe; 0 when it has none."""
    import subprocess
    # the stream's own duration first; a webm (a take from the browser) only
    # knows it at the container level
    for args in (["-select_streams", "a:0", "-show_entries", "stream=duration"], ["-show_entries", "format=duration"]):
        p = subprocess.run(["ffprobe", "-v", "error", *args, "-of", "csv=p=0", path], capture_output=True, text=True)
        try:
            d = float(p.stdout.strip().splitlines()[0])
        except (ValueError, IndexError):
            continue
        if d > 0:
            return d
    return 0.0


def caption_ops(script: dict) -> tuple[list[dict], int]:
    """Subtitles of the narration, anchored to the edit at the seconds the
    voice says them (the strip starts at 0, so edit time is recording time).
    A transcribed line is broken where subtitles.py breaks any heard line and
    marked `heard`, with the words the recogniser doubted (`unsure`) for the
    creator to check; a line from a file or a script is shown as written.
    -> (add_overlay ops, words to check)."""
    from . import subtitles
    ops: list[dict] = []
    doubted = 0
    lines = script.get("lines") or []
    for ln in lines:
        nxt = ln["to"]
        if ln.get("words"):
            cjk = bool(re.search(r"[㐀-鿿]", ln["text"]))
            parts = subtitles.lines([{**w, "n": ln["i"]} for w in ln["words"]], cjk)
            for k, ws in enumerate(parts):
                at = float(ws[0]["s"])
                end = min(float(ws[-1]["e"]) + CAPTION_TAIL_S, nxt)
                if k + 1 < len(parts):
                    end = min(end, float(parts[k + 1][0]["s"]))
                dur = min(max(end - at, subtitles.MIN_DUR), subtitles.MAX_DUR)
                text = subtitles.join(ws, cjk)
                unsure = subtitles.unsure(ws)
                doubted += len(unsure)
                if text:
                    ops.append({"op": "add_overlay", "kind": "caption", "text": text[:140], "heard": True,
                                **({"unsure": unsure} if unsure else {}),
                                "anchor": {"to": "edit"}, "at": round(at, 2), "dur": round(dur, 2)})
        else:
            dur = max(0.5, min(ln["end"], nxt) - ln["start"])
            ops.append({"op": "add_overlay", "kind": "caption", "text": ln["text"][:140],
                        "anchor": {"to": "edit"}, "at": round(ln["start"], 2), "dur": round(dur, 2)})
    return ops, doubted


def _labels(text: str, shots: list[sb.Shot]) -> tuple[list[str], set[str]]:
    d = sb.read_direction(text, shots)
    themes, labels = list(d.themes), set(d.labels)
    for zh, theme in ZH.items():
        if zh in text and theme not in themes:
            themes.append(theme)
            labels |= sb.THEMES[theme]
    return themes, labels


def _window(s: sb.Shot, best: float, dur: float) -> tuple[float, float]:
    dur = min(dur, s.duration)
    c = min(max(best, s.start), s.end)
    a = min(max(s.start, c - dur / 2), s.end - dur)
    return round(a, 3), round(a + dur, 3)


def _gap(i: int, k: int, dur: float, why: str) -> dict:
    return {"id": None, "key": f"gap~vo{i}.{k}", "gap": True, "start": 0.0, "end": round(dur, 3),
            "clip_id": None, "thumb": "", "lean": False, "why": why}


def _mmss(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:04.1f}"


def propose(script: dict, shots: list[sb.Shot], best_t: dict[str, float]) -> dict:
    """The fourth proposal: one part per spoken line."""
    used: set[str] = set()
    prev_clip = None
    beats, gaps, matched = [], [], 0
    for ln in script["lines"]:
        dur = ln["to"] - ln["from"]
        themes, labels = _labels(ln["text"], shots)
        entries, why = [], ""
        if not labels:
            why = "nothing filmable is named — show it with an action, a reaction or a place"
        else:
            recall = [s for s in shots if s.id not in used and any(s.labels.get(l, 0) >= 0.2 for l in labels)]
            pool = sorted((s for s in recall if s.clip_id != prev_clip), key=lambda s: (-s.score, s.order))
            if not recall:
                why = f"nothing on the shelf shows {' / '.join(themes)}"
            elif not pool:
                why = "only the clip just used shows this — film another angle, or accept the repeat"
            else:
                k = max(1, min(len(pool), int(dur // SHOT_EVERY_S) or 1, int(dur // MIN_SHOT_S) or 1))
                picks, left = pool[:k], dur
                for n, s in enumerate(picks):
                    want = left / (len(picks) - n)
                    a, b = _window(s, best_t.get(s.id, (s.start + s.end) / 2), want)
                    entries.append({"id": s.id, "clip_id": s.clip_id, "start": a, "end": b,
                                    "thumb": s.thumb, "lean": True})
                    used.add(s.id)
                    left -= b - a
                prev_clip = picks[-1].clip_id
                if left > 0.05:
                    # the footage that matches runs out before the line does
                    entries.append(_gap(ln["i"], len(entries), left, "the matching footage is shorter than the line"))
                    gaps.append({"line": ln["i"] + 1, "text": ln["text"], "at": ln["from"],
                                 "dur": round(left, 2), "reason": "the matching footage is shorter than the line"})
                matched += 1
        if not entries:
            entries = [_gap(ln["i"], 0, dur, why)]
            gaps.append({"line": ln["i"] + 1, "text": ln["text"], "at": ln["from"], "dur": round(dur, 2),
                         "reason": why})
            prev_clip = None
        title = ln["text"] if len(ln["text"]) <= 48 else ln["text"][:47] + "…"
        detail = f"{_mmss(ln['from'])}–{_mmss(ln['to'])} · " + (
            f"shows {' / '.join(themes)}" if not why else f"gap: {why}")
        beats.append({"title": title, "detail": detail, "lean": not why, "line": ln["text"],
                      "shots": entries})

    n, short = len(script["lines"]), len({g["line"] for g in gaps})
    notes = [{
        "measured": ("Recorded over the picture as it played, so this is the one case the picture is "
                     "locked to your voice (heard on this Mac, nothing sent anywhere)." if script.get("recorded")
                     else "Timed from your recording: each line starts where your voice does (heard on "
                          "this Mac, nothing sent anywhere)."),
        "estimated": "Timed from your subtitle file, not from the recording itself — play it "
                     "against the voice before trusting a cut.",
        "text_only": "No recording yet, so each line's length is guessed from its words "
                     "(expect it to be off by 15% or so). Record it and bring the subtitles.",
    }.get(script["timing"], "No timing information available.")]
    if gaps:
        notes.append(f"{short} of {n} lines aren't (fully) shown by anything on the shelf. They're "
                     "left as gaps of the right length — not covered with something unrelated.")
    return {
        "key": "voice", "name": "Follow the voiceover", "axis": "voice",
        "summary": f"One part per line of your voiceover: {n} lines, {_mmss(script['total'])}; "
                   f"{matched} matched to footage.",
        "notes": notes, "degraded": False, "same_order_as_time": None,
        "timing": script["timing"], "gaps": gaps, "beats": beats,
    }
