"""The edit's sound, as one track: what the preview plays and export muxes.

Why this exists, in editing terms: an amateur edit is heard before it is
seen. Every cut that also cuts the sound -- a room tone snapping off, a
voice clipped mid-breath, a click where two waveforms meet -- tells the
viewer "this is a pile of clips". Professional edits glue picture with
sound: the music bed runs under everything, a place's sound carries a
beat past the cut into the next part (an L cut) or arrives a beat early
(a J cut), and no join is ever a raw step.

Before this, preview and export disagreed: the browser played each clip's
own sound through one seeking <video> (a hard cut at every shot) with the
music at full volume, while export mixed the music at 0.35 and ducked it
only for Remix. Now both hear the same thing, built once here:

- **Every join gets a micro-fade** (MICRO_S) so waveforms never meet in a
  step -- a step is a click.
- **Joins** are per cut, stored on the storyboard (`set_join` op):
  `cut` (hard, micro-faded), `carry_out` (L: the outgoing sound runs on
  under the next shot), `carry_in` (J: the next shot's sound starts early).
  Between parts the default is `carry_out`; inside a part, `cut`. Carrying
  needs footage past the cut in the source file (a handle); where there
  isn't enough, the join falls back to a cut and says so. No picture
  changes: the frame count of every shot is untouched.
- **Borrowed-style transitions** (export.plan_transitions) are honoured the
  same way the picture honours them: a dissolve crossfades the sound over
  its overlap, a dip to black takes the sound down with it.
- **Music** (the storyboard's `set_music`, or the track in use): from its
  in-point, at its gain, ducked where asked, faded out at the end; sound
  effects dropped in at their times; loudness levelled if asked.

Only sound is decoded (48 kHz stereo, cached per file); pixels are not
touched. CARRY_S and MICRO_S are first guesses, like every threshold in
cutgrammar -- calibrate before trusting.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import time
import tempfile
import threading
import wave
from pathlib import Path

import numpy as np

from .indexer import CACHE

SR = 48000
FPS = 30
MICRO_S = 0.015      # 15 ms: long enough to hide a step, too short to hear as a fade
CARRY_S = 0.5        # how far a place's sound runs past a part boundary (prior: 0.3–1.0 s)
MIN_CARRY_S = 0.12   # less footage than this past the cut: not worth carrying
MUSIC_GAIN = 0.35    # music under the original sound, not over it
DUCK_RAMP_S = 0.25   # attack/release of a duck; a step would be heard
SOUNDS = ("cut", "carry_out", "carry_in")

AUDIO_CACHE = CACHE / "audio"
MIX_CACHE = CACHE / "mix"


# --------------------------------------------------------------------------
# decoding: once per file, 48 kHz stereo float32, memory-mapped
# --------------------------------------------------------------------------

def _file_key(path: str) -> str:
    st = os.stat(path)
    return hashlib.sha1(f"{os.path.realpath(path)}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:16]


NO_SOUND = "no audio stream"     # what a marker says once the file itself was read and has none
RETRY_S = 60.0                   # a file that couldn't be read is tried again after this long
UNREAD: dict[str, float] = {}    # path -> when reading its sound last failed (this sitting)


def _has_audio(path: str) -> bool | None:
    """Whether the file has a sound track; None when the file couldn't be read."""
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    return None if p.returncode != 0 else bool(p.stdout.strip())


def decode(path: str) -> np.ndarray | None:
    """(n, 2) float32 at SR, or None when the file has no sound.

    "No sound" is only remembered when the file was read and has no sound
    track. Any failed read used to be remembered as that, for good: on the
    one real shoot here (2026-12-14) 24 of 42 clips had been marked silent
    on a day their folder couldn't be read, and every edit and export since
    played them with no sound of their own. A read that fails is tried
    again (`UNREAD`), and a marker from before this says nothing and is
    looked at once more."""
    AUDIO_CACHE.mkdir(parents=True, exist_ok=True)
    k = _file_key(path)
    raw, none = AUDIO_CACHE / f"{k}.f32", AUDIO_CACHE / f"{k}.none"
    if none.exists():
        if none.read_text() == NO_SOUND:
            return None
        none.unlink(missing_ok=True)
    if not raw.exists():
        if time.time() - UNREAD.get(path, 0.0) < RETRY_S:
            return None
        p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-vn", "-map", "0:a:0?",
                            "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True)
        if p.returncode != 0 or not p.stdout:
            if _has_audio(path) is False:
                none.write_text(NO_SOUND)
            else:
                UNREAD[path] = time.time()
            return None
        UNREAD.pop(path, None)
        tmp = raw.with_suffix(".part")
        tmp.write_bytes(p.stdout)
        tmp.replace(raw)
    if raw.stat().st_size < 8:
        return None
    return np.memmap(raw, dtype=np.float32, mode="r").reshape(-1, 2)


DECLIP_FROM = 3.0     # cut-off tops a minute (music.clipped_rate, as the library measures) past which a song is mended [prior]


def song(path: str) -> np.ndarray | None:
    """A song as it goes under the edit: decoded once, and if it was mastered
    into hard clipping (DECLIP_FROM tops a minute or more, read as the
    library reads it: mono at 16 kHz) its flat tops drawn back in
    (`music.declip`, cycle 38). Cached beside the plain decode."""
    track = decode(path)
    if track is None:
        return None
    k = _file_key(path)
    mended, clean = AUDIO_CACHE / f"{k}.dc.f32", AUDIO_CACHE / f"{k}.dc.none"
    if clean.exists():
        return track
    if not mended.exists():
        from cutgrammar import music as _music
        rate = _music.clipped_rate(np.asarray(track, np.float32).mean(axis=1)[::3], SR // 3)
        if rate is None or rate < DECLIP_FROM:
            clean.touch()
            return track
        fixed, _ = _music.declip(np.asarray(track, np.float32), SR)
        tmp = mended.with_suffix(".part")
        fixed.astype(np.float32).tofile(tmp)
        tmp.replace(mended)
    return np.memmap(mended, dtype=np.float32, mode="r").reshape(-1, 2)


def _tempo(speed: float) -> str:
    """atempo takes 0.5–2 per stage; chain stages for 0.25 or 4."""
    stages, x = [], speed
    while x > 2.0:
        stages.append(2.0)
        x /= 2.0
    while x < 0.5:
        stages.append(0.5)
        x /= 0.5
    stages.append(x)
    return ",".join(f"atempo={v:.6f}" for v in stages)


def stretched(path: str, a: float, b: float, speed: float) -> np.ndarray | None:
    """Source seconds [a, b) played at `speed`, pitch kept: (n, 2) float32 at SR.
    Cached per file, range and speed."""
    AUDIO_CACHE.mkdir(parents=True, exist_ok=True)
    k = hashlib.sha1(f"{_file_key(path)}|{a:.4f}|{b:.4f}|{speed:.4f}".encode()).hexdigest()[:16]
    raw, none = AUDIO_CACHE / f"t{k}.f32", AUDIO_CACHE / f"t{k}.none"
    if none.exists():
        return None
    if not raw.exists():
        p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{max(0.0, a):.4f}", "-t", f"{b - a:.4f}",
                            "-i", path, "-vn", "-map", "0:a:0?", "-af", _tempo(speed),
                            "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True)
        if p.returncode != 0 or not p.stdout:
            none.touch()
            return None
        tmp = raw.with_suffix(".part")
        tmp.write_bytes(p.stdout)
        tmp.replace(raw)
    return np.fromfile(raw, dtype=np.float32).reshape(-1, 2)


# --------------------------------------------------------------------------
# joins
# --------------------------------------------------------------------------

def joins_for(items: list[dict], board_joins: dict | None = None) -> list[dict]:
    """One entry per cut (between items k and k+1): {sound, set}.

    `board_joins` maps the outgoing entry's key to {"sound": ...}, as the
    `set_join` op records it. Unset joins take the default: the sound
    carries across a part boundary (the viewer is moved on by the picture,
    not jolted by the sound), and cuts hard inside a part.
    """
    out = []
    for a, b in zip(items, items[1:]):
        chosen = (board_joins or {}).get(a.get("key"))
        if chosen and chosen.get("sound") in SOUNDS:
            out.append({"sound": chosen["sound"], "set": True})
        elif a["kind"] == "shot" and b["kind"] == "shot" and a.get("beat_id") != b.get("beat_id"):
            out.append({"sound": "carry_out", "set": False})
        else:
            out.append({"sound": "cut", "set": False})
    return out


def _room(it: dict, clips: dict, side: str) -> float:
    """Seconds of footage in the source file beyond this span's edge."""
    c = clips.get(it.get("clip_id") or "") or {}
    if side == "head":
        return max(0.0, float(it["src_start"]))
    dur = float(c.get("duration") or 0.0)
    return max(0.0, dur - float(it["src_end"]) - 1 / FPS)


SWAP_LOUDER_DB = 6.0   # an L cut turned J (or J turned L) may bring sound at most this much louder [prior]


def _louder(clips: dict, it: dict, a0: float, a1: float, under: dict, b0: float, b1: float) -> float:
    """How many dB louder `it`'s sound over [a0, a1] (source seconds) is than
    `under`'s over [b0, b1]; 0 when either can't be read."""
    def rms(x: dict, t0: float, t1: float) -> float | None:
        c = clips.get(x.get("clip_id") or "") or {}
        snd = decode(c["path"]) if c.get("path") else None
        if snd is None:
            return None
        seg = snd[max(0, int(t0 * SR)):max(0, int(t1 * SR))]
        return float(np.sqrt(np.mean(seg.astype(np.float64) ** 2))) if len(seg) else None
    m, u = rms(it, a0, a1), rms(under, b0, b1)
    if m is None or u is None:
        return 0.0
    return 20 * math.log10(max(m, 1e-6) / max(u, 1e-6))


def fits(items: list[dict], clips: dict, k: int, sound: str) -> bool:
    """Can the join after item k carry its sound? (enough footage past the cut)"""
    a, b = items[k], items[k + 1]
    if sound == "cut" or a["kind"] != "shot" or b["kind"] != "shot":
        return sound == "cut"
    if float(a.get("speed") or 1) != 1 or float(b.get("speed") or 1) != 1:
        return False
    if any(x.get("reverse") or x.get("freeze") for x in (a, b)):
        return False   # backwards or held, the footage past the cut isn't what plays next to it
    # either way round (plan turns an L cut into a J cut when only that side was filmed)
    out_ok = min(CARRY_S, _room(a, clips, "tail"), (b["seq_end"] - b["seq_start"]) / 2) >= MIN_CARRY_S
    in_ok = min(CARRY_S, _room(b, clips, "head"), (a["seq_end"] - a["seq_start"]) / 2) >= MIN_CARRY_S
    return out_ok or in_ok


def plan(items: list[dict], clips: dict, joins: list[dict] | None = None,
         transitions: list[dict] | None = None) -> tuple[list[dict], list[str]]:
    """Per shot: which source seconds sound where, and how each edge fades.

    Each span is {clip_id, src, seq, fin, fout} with src/seq as [start, end]
    seconds and fin/fout as (seconds, "micro" | "cross" | "dip"). A carried
    or dissolved join lengthens one or both spans past the cut and
    crossfades them; the picture is unchanged.
    """
    joins = joins if joins is not None else joins_for(items)
    spans: list[dict | None] = []
    for it in items:
        if it["kind"] != "shot" or it.get("freeze"):
            spans.append(None)   # a gap, or a held frame: silent
            continue
        spans.append({"key": it.get("key"), "speed": float(it.get("speed") or 1.0), "reverse": bool(it.get("reverse")),
                      "gain": 0.0 if it.get("mute") else float(1.0 if it.get("gain") is None else it["gain"]),
                      "fades": (float(it.get("fade_in") or 0.0), float(it.get("fade_out") or 0.0)), "clip_id": it["clip_id"], "src": [float(it["src_start"]), float(it["src_end"])],
                      "seq": [float(it["seq_start"]), float(it["seq_end"])],
                      "fin": (MICRO_S, "micro"), "fout": (MICRO_S, "micro")})
    notes: list[str] = []
    fell_back = 0
    tr = transitions or [{} for _ in items]

    for k in range(len(items) - 1):
        a, b, sa, sb = items[k], items[k + 1], spans[k], spans[k + 1]
        tail, head = int(tr[k].get("tail") or 0), int(tr[k + 1].get("head") or 0)
        if sa and sb and (tail or head):
            # a dissolve: the picture overlaps [cut - head, cut + tail]; so does the sound
            sa["src"][1] += tail / FPS
            sa["seq"][1] += tail / FPS
            sb["src"][0] -= head / FPS
            sb["seq"][0] -= head / FPS
            ov = (tail + head) / FPS
            sa["fout"], sb["fin"] = (ov, "cross"), (ov, "cross")
            continue
        sound = joins[k]["sound"] if k < len(joins) else "cut"
        if sound == "cut" or not (sa and sb):
            continue
        if sa["reverse"] or sb["reverse"]:
            continue   # played backwards, the sound past the cut is on the wrong side
        if sa["speed"] != 1 or sb["speed"] != 1:
            continue   # a sped-up or slowed shot's sound isn't carried: its handle would play at the wrong speed
        out_d = min(CARRY_S, _room(a, clips, "tail"), (b["seq_end"] - b["seq_start"]) / 2)
        in_d = min(CARRY_S, _room(b, clips, "head"), (a["seq_end"] - a["seq_start"]) / 2)
        # The sound runs across the cut the way it was asked; when the shot
        # wasn't filmed past that side (a phone clip used to its last frame:
        # 11 of a wide Make's 13 L cuts, 2026-12-07), it runs the other way.
        # An L cut and a J cut both carry the place over the cut; a hard
        # sound cut is what both are there to avoid.
        # Only when the sound that moves isn't much louder than what it lands on:
        # a loud street pre-lapped over a quiet room reads as a mistake, not a
        # J cut (bench 2026-12-07: one turned 0.5 s at -25 dB into -4 dB).
        if sound == "carry_out" and out_d < MIN_CARRY_S <= in_d \
                and _louder(clips, b, b["src_start"] - in_d, b["src_start"], a, a["src_end"] - in_d, a["src_end"]) <= SWAP_LOUDER_DB:
            sound = "carry_in"
        elif sound == "carry_in" and in_d < MIN_CARRY_S <= out_d \
                and _louder(clips, a, a["src_end"], a["src_end"] + out_d, b, b["src_start"], b["src_start"] + out_d) <= SWAP_LOUDER_DB:
            sound = "carry_out"
        if sound == "carry_out":
            d = out_d
            if d < MIN_CARRY_S:
                fell_back += 1
                continue
            sa["src"][1] += d
            sa["seq"][1] += d
        else:  # carry_in
            d = in_d
            if d < MIN_CARRY_S:
                fell_back += 1
                continue
            sb["src"][0] -= d
            sb["seq"][0] -= d
        sa["fout"], sb["fin"] = (d, "cross"), (d, "cross")

    for k, it in enumerate(items):
        s = spans[k]
        if not s:
            continue
        # a dip to black takes the sound down with the picture; a flash doesn't
        for edge, key in (("fade_in", "fin"), ("fade_out", "fout")):
            f = tr[k].get(edge)
            if f and f[1] == "black":
                s[key] = (max(s[key][0], f[0] / FPS), "dip")
    if fell_back:
        notes.append(f"{fell_back} sound carr{'ies' if fell_back != 1 else 'y'} became a cut: "
                     "the shot wasn't filmed long enough past the cut")
    return [s for s in spans if s], notes


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------

def _ramp(n: int, kind: str, rising: bool) -> np.ndarray:
    x = (np.arange(n, dtype=np.float32) + 0.5) / max(n, 1)
    if kind == "cross":          # equal power: two different sounds don't dip in the middle
        g = np.sin(x * np.pi / 2)
    elif kind == "micro":        # raised cosine: no corner to click on
        g = 0.5 - 0.5 * np.cos(x * np.pi)
    else:                        # a dip follows the picture's linear fade
        g = x
    return g if rising else g[::-1]


def duck_envelope(n: int, ducks: list) -> np.ndarray:
    """1 outside the ducks, `gain` inside, ramped over DUCK_RAMP_S. Overlaps take the quieter."""
    env = np.ones(n, np.float32)
    t = np.arange(n, dtype=np.float32) / SR
    for a, b, g in ducks or []:
        a, b, g = float(a), float(b), float(g)
        if b <= a or not 0 <= g < 1:
            continue
        dist = np.clip(np.maximum(a - t, t - b) / DUCK_RAMP_S, 0, 1)
        env = np.minimum(env, g + (1 - g) * dist)
    return env


def render(items: list[dict], clips: dict, *, joins: list[dict] | None = None,
           transitions: list[dict] | None = None, music: dict | None = None,
           sound: dict | None = None, stems: dict | None = None) -> tuple[np.ndarray, list[str]]:
    """The whole edit's sound: (n, 2) float32 at SR, exactly the timeline's length.

    `stems`, when given, is filled with the music as it went into the mix
    and the stretches it ducked for, so the check of an export
    (shipcheck.py) can hold the music against the voice it sits under.

    `sound` is `strips_of(board)`: shots whose own sound was taken off, and
    the strips it went to, each placed and levelled on its own; and the
    creator's recorded voice, with the music ducked where it is heard."""
    total = float(items[-1]["seq_end"]) if items else 0.0
    n = int(round(total * SR))
    out = np.zeros((n, 2), np.float32)
    spans, notes = plan(items, clips, joins, transitions)
    original = float((music or {}).get("original", 1.0)) if (music or {}).get("path") else 1.0
    off = set((sound or {}).get("off") or [])
    unread: set[str] = set()
    for s in spans:
        if s.get("key") in off:
            continue
        c = clips.get(s["clip_id"])
        if s["gain"] <= 0 or not c:
            continue
        q0 = int(round(s["seq"][0] * SR))
        if s["speed"] != 1:
            # played faster or slower: the same seconds, stretched to the
            # shot's length in the edit, pitch kept (atempo), like any editor
            length = int(round((s["seq"][1] - s["seq"][0]) * SR))
            got = stretched(c["path"], s["src"][0], s["src"][1], s["speed"])
            if got is None or length <= 0:
                continue
            seg = np.zeros((length, 2), np.float32)
            seg[:min(length, len(got))] = got[:length]
        else:
            snd = decode(c["path"])
            if snd is None:
                if c["path"] in UNREAD:
                    unread.add(c.get("name") or os.path.basename(c["path"]))
                continue
            s0, s1 = int(round(s["src"][0] * SR)), int(round(s["src"][1] * SR))
            length = s1 - s0
            if length <= 0:
                continue
            seg = np.zeros((length, 2), np.float32)
            lo, hi = max(0, s0), min(len(snd), s1)
            if hi > lo:
                seg[lo - s0:hi - s0] = snd[lo:hi]
        if s.get("reverse"):
            seg = np.ascontiguousarray(seg[::-1])   # backwards, like the picture
        env = np.ones(length, np.float32)
        fi = min(length, int(round(s["fin"][0] * SR)))
        fo = min(length, int(round(s["fout"][0] * SR)))
        if fi:
            env[:fi] *= _ramp(fi, s["fin"][1], True)
        if fo:
            env[length - fo:] *= _ramp(fo, s["fout"][1], False)
        # the shot's own fades (the Sound bar), over its place in the edit
        # (from where its picture starts to where it ends: a carried join's
        # overlap is the crossfade's, not the fade's)
        fa, fz = s["fades"]
        if fa or fz:
            q = s["seq"][0] + np.arange(length, dtype=np.float32) / SR
            start = s["seq"][0] + (s["fin"][0] if s["fin"][1] == "cross" else 0.0)
            end = s["seq"][1] - (s["fout"][0] if s["fout"][1] == "cross" else 0.0)
            if fa:
                env *= np.clip((q - start) / fa, 0, 1)
            if fz:
                env *= np.clip((end - q) / fz, 0, 1)
        seg *= (env * original * s["gain"])[:, None]
        # clip to the edit: a carry before the first frame or after the last is dropped
        a, z = max(0, q0), min(n, q0 + length)
        if z > a:
            out[a:z] += seg[a - q0:z - q0]

    if unread:
        names = sorted(unread)
        notes.append(f"Couldn't read the sound of {', '.join(names[:4])}{' and others' if len(names) > 4 else ''}, "
                     f"so {'that clip plays' if len(names) == 1 else 'those clips play'} with no sound of {'its' if len(names) == 1 else 'their'} own.")
    for st in (sound or {}).get("strips") or []:
        if not _place(out, st, clips, original) and st.get("path"):
            notes.append(f"Couldn't read the sound file {os.path.basename(st['path'])}, so it isn't in the mix.")
    # the creator's voice (mic.py): on top of everything, the music ducks under it
    talk: list = []
    for v in (sound or {}).get("voice") or []:
        talk += _voice(out, v)

    m = dict(music or {})
    # The creator's own voice (a voiceover strip) is talking the music must
    # sit under, the way the bed ducks under talking in a shot: wherever the
    # strip plays, the music drops to its `duck` share (bed.TALK_DUCK).
    under = [[float(st["at"]), float(st["at"]) + (float(st["src"][1]) - float(st["src"][0])) / float(st.get("speed") or 1.0),
              float(st["duck"])] for st in (sound or {}).get("strips") or [] if st.get("duck")]
    if under:
        m["duck"] = list(m.get("duck") or []) + under
    if m.get("path"):
        track = song(m["path"])
        if track is not None:
            i0 = int(round(float(m.get("in") or 0.0) * SR))
            bed = np.zeros((n, 2), np.float32)
            got = extend(track, i0, n, m.get("grid"))
            bed[:len(got)] = got
            gain = float(m.get("gain", MUSIC_GAIN))
            env = np.full(n, gain, np.float32) * duck_envelope(n, list(m.get("duck") or []) + talk)
            env *= music_fades(n, m)
            layer = bed * env[:, None]
            out += layer
            if stems is not None:
                stems["music"], stems["talk"] = layer, [list(d) for d in list(m.get("duck") or []) + talk]
        for fx in m.get("sfx") or []:
            snd = decode(fx["path"]) if os.path.isfile(fx.get("path", "")) else None
            if snd is None:
                continue
            at = int(round(float(fx["at"]) * SR))
            z = min(n, at + len(snd))
            if z > at:
                out[at:z] += snd[:z - at] * float(fx.get("gain", 0.5))
    return out, notes


def music_fades(n: int, m: dict) -> np.ndarray:
    """The music's own fade in at the start of the edit and fade out at its
    end (the handles on the music strip), as a gain per sample. Linear, like
    iMovie's and CapCut's fade handles. No `fade_out` on the board = the 2 s
    every edit has always had; no `fade_in` = none. When the two would
    overlap (a short edit, long fades) each is cut to half the edit, so the
    music never jumps."""
    env = np.ones(n, np.float32)
    fi = int(round(max(0.0, float(m.get("fade_in") or 0.0)) * SR))
    fo = int(round(max(0.0, float(m.get("fade_out", 2.0))) * SR))
    if fi + fo > n:
        fi, fo = min(fi, n // 2), min(fo, n - min(fi, n // 2))
    if fi > 0:
        env[:fi] *= np.linspace(0, 1, fi, endpoint=False, dtype=np.float32)
    if fo > 0:
        env[n - fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
    return env


# A song shorter than the video (2026-12-06, the autonomous-editor audit: a
# 20 s pack song or a 70 s library song under a 90 s vlog simply stopped,
# mid-bar, and the rest of the video was silent; the pickers refused every
# track shorter than the video, so an offline Make had no music at all).
# An editor carries a short song on by repeating a stretch of it, cut on a
# bar line so the beat never stumbles, with a short equal-power crossfade
# so the join isn't a click.
LOOP_BARS = 8          # the repeated stretch is a whole number of these, when the track allows [prior]
LOOP_TAIL_S = 4.0      # jump back before the track's last seconds: its fade-out or ring-out [prior]
LOOP_XFADE_S = 0.08    # on a bar line: short enough to keep the downbeat's attack [prior]
LOOP_XFADE_FREE_S = 1.0  # no beat known: a longer blend hides the seam [prior]


def loop_points(length: int, i0: int, grid: dict | None) -> tuple[int, int] | None:
    """(start, end) samples of the stretch to repeat, both on bar lines when
    the grid is known; None when the track is too short to loop at all."""
    tail = int(LOOP_TAIL_S * SR)
    end = length - tail if length - tail > i0 + 4 * SR else length - int(0.25 * SR)
    if grid and grid.get("bpm"):
        bar = 4 * 60.0 / float(grid["bpm"])
        ph = float(grid.get("phase") or 0.0) % bar
        end_s = ph + np.floor((end / SR - ph) / bar) * bar
        if end_s * SR <= i0:
            return None
        n_bars = int((end_s - max(i0 / SR, ph)) // bar)
        if n_bars < 2:
            return None
        take = (n_bars // LOOP_BARS) * LOOP_BARS or n_bars
        start_s = end_s - take * bar
        return int(round(start_s * SR)), int(round(end_s * SR))
    start = max(i0, end - int(30 * SR))
    if end - start < 4 * SR:
        return None
    return start, end


def extend(track: np.ndarray, i0: int, n: int, grid: dict | None = None) -> np.ndarray:
    """n samples of the track from i0; past its end, a stretch of it repeated
    on bar lines (see LOOP_*). Shorter than n only when the track can't loop."""
    got = np.asarray(track[i0:i0 + n], np.float32)
    if len(got) >= n:
        return got
    pts = loop_points(len(track), i0, grid)
    if pts is None:
        return got
    a, b = pts
    xf = int((LOOP_XFADE_S if grid and grid.get("bpm") else LOOP_XFADE_FREE_S) * SR)
    xf = max(1, min(xf, (b - a) // 4))
    fade_in = np.sin(np.linspace(0, np.pi / 2, xf, dtype=np.float32))[:, None]
    fade_out = np.cos(np.linspace(0, np.pi / 2, xf, dtype=np.float32))[:, None]
    out = [np.asarray(track[i0:b], np.float32).copy()]
    have = len(out[0])
    while have < n:
        piece = np.asarray(track[a:b], np.float32).copy()
        # the seam: what would have come after b fades out under the stretch's start fading in
        after = np.asarray(track[b:b + xf], np.float32)
        piece[:len(after)] = piece[:len(after)] * fade_in[:len(after)] + after * fade_out[:len(after)]
        out.append(piece)
        have += len(piece)
    return np.concatenate(out)[:n]


def _place(out: np.ndarray, st: dict, clips: dict, original: float) -> bool:
    """One strip into the mix: its own source seconds at its own place,
    micro-faded at both ends (it was cut out of a longer sound). A strip
    taken off a shot reads the clip; one of the creator's own files (a
    voiceover, `path`) reads that file. -> whether the file could be read."""
    path = st.get("path") or ((clips.get(st.get("clip_id")) or {}).get("path"))
    snd = decode(path) if path else None
    if snd is None:
        return False
    if st["gain"] <= 0:
        return True
    q0 = int(round(st["at"] * SR))
    speed = float(st.get("speed") or 1.0)
    if abs(speed - 1.0) > 1e-6:
        got = stretched(path, st["src"][0], st["src"][1], speed)
        if got is None or not len(got) or q0 >= len(out):
            return True
        seg = np.array(got, np.float32)
    else:
        s0, s1 = int(round(st["src"][0] * SR)), int(round(st["src"][1] * SR))
        s0, s1 = max(0, s0), min(len(snd), s1)
        if s1 <= s0 or q0 >= len(out):
            return True
        seg = np.array(snd[s0:s1], np.float32)
    f = min(len(seg) // 2, int(round(MICRO_S * SR)))
    if f:
        seg[:f] *= _ramp(f, "micro", True)[:, None]
        seg[-f:] *= _ramp(f, "micro", False)[:, None]
    fa, fz = st.get("fades") or (0.0, 0.0)
    if fa or fz:
        q = np.arange(len(seg), dtype=np.float32) / SR
        env = np.ones(len(seg), np.float32)
        if fa:
            env *= np.clip(q / fa, 0, 1)
        if fz:
            env *= np.clip((len(seg) / SR - q) / fz, 0, 1)
        seg *= env[:, None]
    z = min(len(out), q0 + len(seg))
    # the creator's own voice is placed as recorded, not at the shots' level
    out[q0:z] += seg[:z - q0] * float(st["gain"]) * (1.0 if st.get("path") else original)
    return True


def _voice(out: np.ndarray, v: dict) -> list:
    """One recorded take into the mix at its place; where the music ducks under it."""
    from . import mic
    snd = decode(v["path"]) if os.path.isfile(v.get("path", "")) else None
    q0 = int(round(float(v["at"]) * SR))
    if snd is None or v["gain"] <= 0 or q0 >= len(out):
        return []
    # a take trimmed or split plays only its own seconds of the recording
    k0 = int(round(float(v.get("skip") or 0.0) * SR))
    k1 = k0 + int(round(float(v["dur"]) * SR)) if v.get("dur") else len(snd)
    snd = snd[k0:k1]
    seg = np.array(snd[:len(out) - q0], np.float32)
    f = min(len(seg) // 2, int(round(MICRO_S * SR)))
    if f:
        seg[:f] *= _ramp(f, "micro", True)[:, None]
        seg[-f:] *= _ramp(f, "micro", False)[:, None]
    fa, fz = v.get("fades") or (0.0, 0.0)
    if fa or fz:
        q = np.arange(len(seg), dtype=np.float32) / SR
        env = np.ones(len(seg), np.float32)
        if fa:
            env *= np.clip(q / fa, 0, 1)
        if fz:
            env *= np.clip((len(snd) / SR - q) / fz, 0, 1)
        seg *= env[:, None]
    out[q0:q0 + len(seg)] += seg * float(v["gain"])
    at = float(v["at"])
    return [(at + a, at + b, mic.VOICE_DUCK) for a, b in mic.speaking(snd)]


def strips_of(board: dict | None) -> dict | None:
    """The board's extracted sound (board.extract_audio), as the mixer needs
    it: which shots play silent, and each strip's file, seconds, place and
    level. A muted strip is simply left out."""
    snd = (board or {}).get("sound")
    if not snd or not (snd.get("off") or snd.get("strips") or snd.get("voice")):
        return None
    from . import mic

    def one(x: dict) -> dict:
        st = {"clip_id": x["shot"].split(":")[0] if x.get("shot") else None, "src": [x["start"], x["end"]], "at": x["at"],
              "speed": float(x.get("speed") or 1.0),
              "gain": 0.0 if x.get("mute") else float(x.get("gain", 1.0)),
              "fades": (float(x.get("fade_in") or 0.0), float(x.get("fade_out") or 0.0))}
        if x.get("path"):
            st["path"] = x["path"]
        if x.get("role") == "voice":
            from .bed import TALK_DUCK
            st["duck"] = TALK_DUCK   # music under the creator's voice, as under talking in a shot
        return st
    return {"voice": [{"path": str(mic.path_of(x["file"])), "at": x["at"], "gain": float(x.get("gain", 1.0)),
                       "skip": float(x.get("skip") or 0.0), "dur": float(x["dur"]),
                       "fades": (float(x.get("fade_in") or 0.0), float(x.get("fade_out") or 0.0))}
                      for x in snd.get("voice") or [] if not x.get("mute")],
            "off": list(snd.get("off") or []),
            "strips": [one(x) for x in snd.get("strips") or [] if not x.get("mute")]}


KNEE = 0.9   # above this a peak is bent, not cut [prior]


def safe_peak(buf: np.ndarray, scale_only: bool = False) -> np.ndarray:
    """The mix kept under full scale: scaled down whole (scale_only, for a mix
    that is levelled next), else bent smoothly above KNEE so nothing is ever
    cut flat. A mix already under KNEE is returned as it was."""
    peak = float(np.max(np.abs(buf))) if buf.size else 0.0
    if peak <= KNEE:
        return buf
    if scale_only:
        return buf * (KNEE / peak)
    out = buf.copy()
    hi = np.abs(out) > KNEE
    x = np.abs(out[hi])
    room = 1.0 - KNEE
    out[hi] = np.sign(out[hi]) * (KNEE + room * np.tanh((x - KNEE) / room))
    return out


def write_wav(buf: np.ndarray, path: Path, level: bool = False) -> None:
    """16-bit WAV. `level` brings the mix to -14 LUFS, its peaks limited."""
    # The mix adds the clips' own sound (1.0) and the music (up to 0.5) and can
    # run past full scale; clipped here, it was flat-topped before loudnorm
    # ever saw it and the export crackled (2026-12-06 benchmark on her London
    # clips: 20 flat-topped stretches found in the file). Levelled: scale the
    # whole mix under full scale first, level_buf brings it to -14 LUFS. Not levelled: a soft knee above KNEE.
    buf = safe_peak(np.asarray(buf, np.float32), scale_only=level)
    path.parent.mkdir(parents=True, exist_ok=True)
    if level:
        # measured, set to -14 LUFS by one gain, and a gentle peak limiter for the
        # few tops that gain pushes past LIMIT_DB (level_buf). ffmpeg's one-pass
        # loudnorm pumped and still let peaks through (bench 2026-12-06: +0.4 dBTP);
        # capped afterwards, a hot song left the video 1.8 LU quiet.
        buf = level_buf(buf, path.parent)
    pcm = (np.clip(buf, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    if level:
        cap_true_peak(path)       # the backstop: never past LEVEL_TP + TP_SLACK


TARGET_LUFS = -14.0
LIMIT_DB = -2.0      # the limiter's sample-peak ceiling; true peak lands under LEVEL_TP [prior]
LOOK_S = 0.005       # lookahead: the gain is down before the peak arrives [prior]
HOLD_S = 0.03        # and held this long after, longer than a bass wave's crest, so the
                     # gain never follows the wave and squares it off (bench 2026-12-07:
                     # with no hold the file check found bass tops flattened at the ceiling) [prior]
RELEASE_S = 0.08     # then comes back up over this, so it doesn't pump [prior]
MAX_GAIN_DB = 24.0   # a near-silent mix isn't blown up past this [prior]
BLOCK = 48           # samples per gain step (1 ms)


def limit(buf: np.ndarray, ceil_db: float = LIMIT_DB) -> np.ndarray:
    """Lookahead peak limiter in numpy. Per 1 ms block: the gain the loudest
    of the next 2 x LOOK_S needs, held HOLD_S, released over RELEASE_S, then
    averaged over LOOK_S so it glides down instead of stepping (a step at a
    wave's crest squares it off). Every gain averaged into a block's edges
    already looked ahead to that block, so no sample passes the ceiling."""
    ceil = 10 ** (ceil_db / 20)
    n = len(buf)
    if n == 0:
        return buf
    nb = -(-n // BLOCK)
    pad = np.zeros((nb * BLOCK, buf.shape[1]), np.float32)
    pad[:n] = np.abs(buf)
    peak = pad.reshape(nb, BLOCK, -1).max(axis=(1, 2))
    need = np.minimum(1.0, ceil / np.maximum(peak, 1e-9))
    la = max(1, int(round(LOOK_S * SR / BLOCK)))
    ahead = need.copy()
    for k in range(1, 2 * la + 1):
        ahead[:-k] = np.minimum(ahead[:-k], need[k:])
    hold = int(round(HOLD_S * SR / BLOCK))
    held = ahead.copy()
    for k in range(1, hold + 1):
        held[k:] = np.minimum(held[k:], ahead[:-k])
    a = 1 - math.exp(-BLOCK / (RELEASE_S * SR))
    env = np.empty(nb)
    g = 1.0
    for i in range(nb):
        g = min(held[i], g + (1 - g) * a)
        env[i] = g
    c = np.concatenate([np.ones(la), env])
    cs = np.cumsum(np.concatenate([[0.0], c]))
    smooth = (cs[la:] - cs[:-la]) / la                # smooth[i] = mean(env[i-la+1 .. i]), ones before the start
    edges = np.concatenate([[smooth[0]], smooth[1:]])  # gain at each block's start (i) and end (i+1)
    gain = np.interp(np.arange(n), np.arange(nb + 1) * BLOCK, edges)
    return (buf * gain[:, None]).astype(np.float32)


def _lufs(buf: np.ndarray, where: Path) -> float | None:
    from cutgrammar import media
    tmp = where / f".lufs-{os.getpid()}-{threading.get_ident()}.wav"
    pcm = (np.clip(buf, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    try:
        v = media.loudness_lufs(str(tmp))
    finally:
        tmp.unlink(missing_ok=True)
    return v if v is not None and v > -69 else None


def level_buf(buf: np.ndarray, where: Path, target: float = TARGET_LUFS) -> np.ndarray:
    """The mix at `target` LUFS: one gain from its measured loudness, the
    limiter, then measured again and the gain corrected once (limiting takes
    a little loudness off). A silent mix is returned as it was."""
    now = _lufs(buf, where)
    if now is None:
        return buf
    db = min(MAX_GAIN_DB, target - now)
    out = buf
    for _ in range(3):
        out = limit(buf * np.float32(10 ** (db / 20)))
        got = _lufs(out, where)
        if got is None or abs(got - target) <= 0.3:
            break
        db = min(MAX_GAIN_DB, db + (target - got))
    return out


LEVEL_TP = -1.5     # dBTP the levelled mix may reach; AAC adds up to about 1 dB on top [prior]
TP_SLACK = 0.3      # loudnorm landing this far over it is left alone


def cap_true_peak(path: Path, limit: float = LEVEL_TP) -> float | None:
    """Turn a WAV down whole so its true peak is at most `limit`; returns the
    dB taken off (None when nothing was)."""
    tp = true_peak(path)
    if tp is None or tp <= limit + TP_SLACK:
        return None
    tmp = path.with_suffix(".tp.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-nostdin", "-i", str(path),
                    "-af", f"volume={limit - tp:.2f}dB", "-c:a", "pcm_s16le", str(tmp)],
                   check=True, capture_output=True)
    tmp.replace(path)
    return round(tp - limit, 2)


SHIP_TP = -1.0      # dBTP the exported file may reach, as the platforms ask [their own numbers]


SHIP_WIN_S = 0.05    # the AAC's overshoot is looked for, and dipped, this many seconds at a time
SHIP_TRIES = 4       # times the whole sound may be turned down further before giving up
SHIP_MARGIN = 0.05   # dB under the limit each further turn-down aims for
SHIP_DIP_TRIES = 3   # times the dips may be deepened where the dipped file still overshoots (cycle 33)
SHIP_RAMP_S = 0.02   # the dip's way in and out: short enough not to pump, long enough not to click


def ship_peak(video: Path, wav: Path, total: float, limit: float = SHIP_TP) -> float | None:
    """Measure the exported file itself; if its AAC came out past `limit`
    (the encoder rings over a peak the WAV kept under it: bench 2026-12-06,
    a wide video's mix at -1.5 dBTP came out +0.4), encode the sound again
    from the same WAV with the sound dipped where the file overshot, the
    picture copied. Turned down whole, one spike took 1.3 dB off a whole
    vlog (bench 2026-12-07: a burst of wind noise rang 1.7 dB over in AAC,
    the file came out at -15.7 LUFS for a -14.4 mix); dipped there, the
    rest keeps its level. If the dipped file still overshoots, the whole
    sound is turned down as before. Returns the most dB taken off anywhere,
    None when the file was already under."""
    tp = true_peak(video)
    if tp is None or tp <= limit:
        return None
    with wave.open(str(wav), "rb") as w:
        n, ch = w.getnframes(), w.getnchannels()
        buf = np.frombuffer(w.readframes(n), "<i2").reshape(-1, ch).astype(np.float32) / 32768
    dipped = wav.with_name(wav.stem + ".dip.wav")
    dips: dict[int, float] = {}          # window -> dB taken off there, over every pass

    def dip(over: list[tuple[int, float]]) -> None:
        for i, db in over:
            dips[i] = dips.get(i, 0.0) + db + 0.3
        g = _dip_gain(len(buf), dips)
        with wave.open(str(dipped), "wb") as w:
            w.setnchannels(ch)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((np.clip(buf * g[:, None], -1, 1) * 32767).astype("<i2").tobytes())
        _mux(video, dipped, total, 0.0)

    dip(_overshoot(video, limit))
    # dipped again where the dipped file still rings over (cycle 33: on the dark
    # clips' vertical vlog the first dip moved the AAC's ringing to a new spot,
    # +1.1 dBTP, and the whole file was turned down 2.15 dB: -16.4 LUFS for a
    # -14.1 mix); only what dipping can't fix turns the whole sound down
    tp2 = true_peak(video)
    for _ in range(SHIP_DIP_TRIES):
        if tp2 is None or tp2 <= limit:
            break
        over = _overshoot(video, limit)
        if not over:
            break
        dip(over)
        tp2 = true_peak(video)
    took = max(dips.values(), default=0.0)
    # turned down whole if the dipped file still rings over, measured again each
    # time: the AAC rings differently at every level, so one cut of the overshoot
    # still left London's cycle 25 file at +0.2 dBTP (cycle 26)
    cut = 0.0
    for k in range(SHIP_TRIES):
        if k:
            tp2 = true_peak(video)
        if tp2 is None or tp2 <= limit:
            break
        cut = round(cut + tp2 - limit + SHIP_MARGIN, 2)
        _mux(video, dipped, total, cut)
    took += cut
    dipped.unlink(missing_ok=True)
    return round(took, 2)


def _dip_gain(n: int, dips: dict[int, float]) -> np.ndarray:
    """A gain per sample: each SHIP_WIN_S window in `dips` down by its dB, ramped in and out."""
    g = np.ones(n, np.float32)
    win, ramp = int(SHIP_WIN_S * SR), max(1, int(SHIP_RAMP_S * SR))
    for i, db in dips.items():
        a, b = i * win, min(n, (i + 1) * win)
        if a >= n:
            continue
        lo = np.float32(10 ** (-db / 20))
        g[a:b] = np.minimum(g[a:b], lo)
        for k, (x0, x1) in enumerate(((max(0, a - ramp), a), (b, min(n, b + ramp)))):
            if x1 > x0:
                r = np.linspace(1.0, float(lo), x1 - x0, dtype=np.float32)
                g[x0:x1] = np.minimum(g[x0:x1], r if k == 0 else r[::-1])
    return g


def _mux(video: Path, wav: Path, total: float, down_db: float) -> None:
    """The video's picture with `wav` as its sound, encoded again, `down_db` off."""
    tmp = video.with_name(video.stem + ".tp" + video.suffix)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-nostdin", "-i", str(video), "-i", str(wav),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", f"volume={-down_db:.2f}dB",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{total:.6f}",
                    "-movflags", "+faststart", str(tmp)], check=True, capture_output=True)
    tmp.replace(video)


def _overshoot(video: Path, limit: float) -> list[tuple[int, float]]:
    """(window index, dB over `limit`) where the file's sound, read at four
    times its rate (the true peak's own oversampling), passes `limit`."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(video), "-vn", "-af", f"aresample={4 * SR}",
                        "-f", "f32le", "-ac", "2", "-"], capture_output=True)
    x = np.frombuffer(r.stdout, np.float32)
    if not len(x):
        return []
    a = np.abs(x.reshape(-1, 2)).max(1)
    win = int(SHIP_WIN_S * SR * 4)
    m = len(a) // win
    peaks = a[:m * win].reshape(m, win).max(1)
    if len(a) > m * win:
        peaks = np.append(peaks, a[m * win:].max())
    db = 20 * np.log10(np.maximum(peaks, 1e-9))
    return [(int(i), float(db[i] - limit)) for i in np.flatnonzero(db > limit)]


def true_peak(path: Path) -> float | None:
    """The file's true peak, dBTP (ffmpeg's EBU R128 meter, 4x oversampled)."""
    r = subprocess.run(["ffmpeg", "-nostdin", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    lines = [l for l in r.stderr.splitlines() if "Peak:" in l]
    try:
        return float(lines[-1].split("Peak:")[1].split()[0]) if lines else None
    except (ValueError, IndexError):
        return None


# --------------------------------------------------------------------------
# the preview's copy, cached by what it's made of
# --------------------------------------------------------------------------

def spec(items: list[dict], clips: dict, board_joins: dict | None, transitions: list[dict] | None,
         music: dict | None, sound: dict | None = None) -> dict:
    """Everything the mix depends on, as plain data -- its hash is the file name."""
    return {
        "items": [{k: it.get(k) for k in ("key", "kind", "clip_id", "src_start", "src_end", "seq_start",
                                          "seq_end", "beat_id", "speed", "gain", "mute", "fade_in", "fade_out",
                                          "reverse", "freeze")}
                  for it in items],
        "files": {cid: [c.get("path"), c.get("duration")] for cid, c in clips.items()
                  if any(it.get("clip_id") == cid for it in items)
                  or any(x.get("clip_id") == cid for x in (sound or {}).get("strips") or [])},
        "joins": board_joins or {},
        "transitions": transitions,
        "music": music,
        "sound": sound,
        "v": 1,
    }


def key_of(sp: dict) -> str:
    return hashlib.sha1(json.dumps(sp, sort_keys=True, default=str).encode()).hexdigest()[:16]


def preview_file(sp: dict, clips: dict) -> Path:
    """Render (or reuse) the preview mix for this spec."""
    MIX_CACHE.mkdir(parents=True, exist_ok=True)
    path = MIX_CACHE / f"{key_of(sp)}.wav"
    if not path.exists():
        buf, _ = render(sp["items"], clips, joins=joins_for(sp["items"], sp["joins"]),
                        transitions=sp["transitions"], music=sp["music"], sound=sp.get("sound"))
        with tempfile.NamedTemporaryFile(dir=MIX_CACHE, suffix=".wav", delete=False) as fh:
            tmp = Path(fh.name)
        write_wav(buf, tmp, level=bool((sp["music"] or {}).get("level")))
        tmp.replace(path)
    return path
