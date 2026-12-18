"""The sound: the provided track untouched, and each shot's own sound under it.

Every shot's sound is levelled to where it should sit (quiet under the groove,
present in the soft opening, in front when the music stops) and joined to the
next over a few hundredths of a second. The loop's two halves are one piece of
the same recording, stretched once and split on a sample, so the last sample
and the first are neighbours.
"""

from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

from . import FPS
from .motion import Clip

SR = 48000
SPF = SR // FPS
CROSS = 5 * SPF // 2        # 83 ms: a place's sound hands over, it doesn't switch
UNDER_DB, OPEN_DB, HEARD_DB = -36.0, -29.0, -19.0    # RMS the shot's own sound is brought to [priors]
MAX_LIFT_DB = 12.0


def music(path: Path, n: int) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], stdout=subprocess.PIPE, check=True).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, 2)
    out = np.zeros((n, 2), np.float32)
    out[:min(n, len(x))] = x[:n]
    return out


def _take(clip: Clip, a: float, n: int, speed: float) -> np.ndarray | None:
    """n samples of the clip's sound from second a. At up to 1.25x it is
    stretched with the picture; a faster shot keeps the place's sound at its
    own speed (a street at 2x sounds like a mistake)."""
    from web.backend import audiomix
    if not clip.has_audio:
        return None
    sp = speed if 0.8 <= speed <= 1.25 else 1.0
    b = a + n / SR * sp + 0.05
    if abs(sp - 1) < 1e-3:
        whole = audiomix.decode(clip.path)
        x = None if whole is None else np.array(whole[int(round(a * SR)):int(round(a * SR)) + n])
    else:
        x = audiomix.stretched(clip.path, a, min(b, clip.n / clip.fps), sp)
    if x is None or not len(x) or np.abs(x).max() < 1e-4:
        return None
    y = np.zeros((n, 2), np.float32)
    y[:min(n, len(x))] = x[:n]
    return y


def _db(x: np.ndarray) -> float:
    return float(20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9))


def build(plan: dict, clips: dict[str, Clip], track: Path, out: Path) -> dict:
    n = plan["frames"] * SPF
    bed = music(track, n)
    amb = np.zeros((n + CROSS, 2), np.float32)
    notes = []
    shots = plan["shots"]
    loop = plan.get("loop")
    joined = None
    if loop:
        s0, s1 = shots[0], shots[-1]
        c = clips[s0["clip"]]
        whole = _take(c, s1["src"] / c.fps, (s1["frames"] + s0["frames"]) * SPF + CROSS, s0["step"] * FPS / c.fps)
        if whole is not None:
            joined = (whole[:s1["frames"] * SPF], whole[s1["frames"] * SPF:])
            level = _db(whole)
    for i, s in enumerate(shots):
        snd = s.get("sound") or {}
        if snd.get("off"):
            notes.append({"shot": s["id"], "sound": "off"})
            continue
        c = clips[s["clip"]]
        lead = int(snd.get("lead", 0)) * SPF
        m = s["frames"] * SPF + lead + CROSS
        speed = s["step"] * FPS / c.fps
        if joined is not None and i in (0, len(shots) - 1):
            x = joined[1] if i == 0 else np.r_[joined[0], joined[1][:CROSS]]
            x, lead, m = x[:s["frames"] * SPF + CROSS], 0, s["frames"] * SPF + CROSS
            now = level
        else:
            a = s["src"] / c.fps - lead / SR
            if a < 0:
                lead += int(round(a * SR))
                m, a = s["frames"] * SPF + lead + CROSS, 0.0
            x = _take(c, a, m, speed if not s.get("map") else 1.0)
            now = _db(x) if x is not None else None
        if x is None:
            notes.append({"shot": s["id"], "sound": "the clip has none"})
            continue
        want = {"under": UNDER_DB, "open": OPEN_DB, "heard": HEARD_DB}[snd.get("level", "under")] + float(snd.get("db", 0))
        g = min(want - now, MAX_LIFT_DB)
        x = x * 10 ** (g / 20)
        env = np.ones(len(x), np.float32)
        seam_in, seam_out = joined is not None and i == 0, joined is not None and i == len(shots) - 1
        if not seam_in:
            r = min(len(x) // 2, max(CROSS, lead // 2))
            env[:r] = np.sin(np.linspace(0, np.pi / 2, r)) ** 2
        if not seam_out:
            env[-CROSS:] *= np.cos(np.linspace(0, np.pi / 2, CROSS)) ** 2
        if snd.get("ride"):                      # [[output offset, dB], …] a hand on the fader
            k = np.array([p[0] * SPF + lead for p in snd["ride"]], float)
            env *= (10 ** (np.interp(np.arange(len(x)), k, [p[1] for p in snd["ride"]]) / 20)).astype(np.float32)
        a0 = s["at"] * SPF - lead
        e = min(len(amb), a0 + len(x))
        amb[a0:e] += (x * env[:, None])[:e - a0]
        notes.append({"shot": s["id"], "from_db": round(now, 1), "gain_db": round(g, 1), "starts_early_frames": lead // SPF})
    mix = bed * float(plan.get("music_gain", 1.0)) + amb[:n]
    # one fixed gain and a short look-ahead limit; nothing that depends on what came before, so the ends still meet
    from web.backend import audiomix
    peak = float(np.abs(mix).max())
    mix = audiomix.limit(mix, -1.5) if peak > 10 ** (-1.5 / 20) else mix
    pcm = (np.clip(mix, -1, 1) * 32767).astype("<i2")
    with wave.open(str(out), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(pcm.tobytes())
    step = float(np.abs(mix[0] - mix[-1]).max())
    usual = float(np.percentile(np.abs(np.diff(mix, axis=0)).max(1), 99))
    return {"samples": n, "peak_before_limit": round(peak, 3), "shots": notes,
            "loop_step": round(step, 5), "usual_step_p99": round(usual, 5)}
