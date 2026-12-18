"""The finished file read back and held against the plan. Nothing here trusts the renderer."""

from __future__ import annotations

import json
import subprocess
import wave
from pathlib import Path

import numpy as np

from . import FPS, SIZE


def probe(video: Path) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
                        "stream=codec_type,codec_name,pix_fmt,width,height,r_frame_rate,avg_frame_rate,nb_read_frames,duration,start_time,sample_rate,channels,color_space,color_range",
                        "-of", "json", str(video)], stdout=subprocess.PIPE, check=True)
    return {s["codec_type"]: s for s in json.loads(p.stdout)["streams"]}


def times(video: Path) -> np.ndarray:
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=pts_time", "-of", "csv=p=0", str(video)],
                       stdout=subprocess.PIPE, text=True, check=True)
    return np.array([float(x.strip(",")) for x in p.stdout.split()])


def small(video: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", "scale=54:96:flags=area,format=gray", "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-"], stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 96, 54).astype(np.float32)


def drift(video: Path, wav: Path, at: float, span: float = 1.5) -> float | None:
    """Milliseconds the file's sound is late against the mix near second `at`; None where there's nothing to line up."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:a", "-f", "f32le", "-ac", "1", "-ar", "48000", "-"],
                         stdout=subprocess.PIPE, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    with wave.open(str(wav)) as f:
        y = np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, 2).mean(1) / 32768
    a, n = int(at * 48000), int(span * 48000)
    x, y = x[a:a + n], y[a:a + n]
    m = min(len(x), len(y))
    if m < 4800 or np.sqrt((y[:m] ** 2).mean()) < 1e-4:
        return None
    N = 2 ** int(np.ceil(np.log2(2 * m)))
    c = np.fft.irfft(np.fft.rfft(x[:m], N) * np.conj(np.fft.rfft(y[:m], N)), N)
    k = int(c.argmax())
    return round((k - N if k > N // 2 else k) / 48, 3)


def check(video: Path, plan: dict, recs: list[dict], wav: Path, sound: dict) -> dict:
    n, bad = plan["frames"], []
    s = probe(video)
    v, a = s.get("video", {}), s.get("audio", {})
    want = {"codec_name": "h264", "pix_fmt": "yuv420p", "width": SIZE["w"], "height": SIZE["h"], "r_frame_rate": f"{FPS}/1", "avg_frame_rate": f"{FPS}/1",
            "nb_read_frames": str(n)}
    bad += [f"video {k} is {v.get(k)}, not {x}" for k, x in want.items() if v.get(k) != x]
    bad += [f"audio {k} is {a.get(k)}, not {x}" for k, x in {"codec_name": "aac", "sample_rate": "48000"}.items() if a.get(k) != x]
    gaps = np.diff(times(video))
    if len(gaps) and np.abs(gaps - 1 / FPS).max() > 1e-3:
        bad.append(f"frames aren't evenly spaced: {gaps.min():.4f}-{gaps.max():.4f} s")
    if abs(float(v.get("duration", 0)) - n / FPS) > 0.5 / FPS or abs(float(a.get("duration", 0)) - n / FPS) > 1 / FPS:
        bad.append(f"picture {v.get('duration')} s, sound {a.get('duration')} s, plan {n / FPS} s")
    fr = small(video)
    black = [int(i) for i in np.nonzero(fr.mean((1, 2)) < 5)[0]]
    if black:
        bad.append(f"black frames: {black[:8]}")
    d = np.abs(np.diff(fr, axis=0)).mean((1, 2))
    held = [int(i) + 1 for i in np.nonzero(d < 0.02)[0]]
    # each cut is where the plan puts it: the change there is the biggest within three frames
    cuts = []
    for sh in plan["shots"][1:]:
        k = sh["at"] - 1
        near = d[max(0, k - 3):k + 4]
        cuts.append({"frame": sh["at"], "change": round(float(d[k]), 1), "biggest_nearby": round(float(near.max()), 1)})
    src = [(r["clip"], r["source_frame"]) for r in recs]
    twice = [r["frame"] for p, r in zip(recs, recs[1:]) if p["clip"] == r["clip"] and p["source_frame"] == r["source_frame"]]
    if twice:
        bad.append(f"source frames shown twice in a row: {twice[:8]}")
    if len(recs) != n:
        bad.append(f"{len(recs)} frames were drawn of {n}")
    late = {f"{t:.1f}": drift(video, wav, t) for t in ([0.5, n / FPS / 2 - .7, n / FPS - 2.0])}
    if any(x is not None and abs(x) > 2 for x in late.values()):
        bad.append(f"sound is off by {late} ms")
    out = {"ok": not bad, "problems": bad, "video": v, "audio": a, "frames": int(v.get("nb_read_frames", 0)), "black_frames": black,
           "frames_that_barely_change": held, "cuts": cuts, "sound_late_ms": late, "sound": sound, "distinct_source_frames": len(set(src))}
    if plan.get("loop"):
        x, y = recs[-1], recs[0]
        st = plan["shots"][0]["step"]
        near = x["clip"] == y["clip"] and y["source_frame"] - x["source_frame"] == st
        inside = float(np.median(np.r_[d[-20:], d[:20]]))
        wrap = float(np.abs(fr[0] - fr[-1]).mean())
        out["loop"] = {"last": [x["clip"], x["source_frame"]], "first": [y["clip"], y["source_frame"]], "adjacent": near,
                       "change_over_the_loop": round(wrap, 2), "usual_change": round(inside, 2), "sound_step": sound["loop_step"], "usual_sound_step_p99": sound["usual_step_p99"]}
        if not near:
            bad.append("the loop's last and first source frames aren't neighbours")
        out["ok"] = not bad
    for k, sh in enumerate(plan["shots"]):
        if sh.get("portal"):
            edge = sh["at"] + sh["frames"]
            x, y = recs[edge - 1].get("inside") or {}, recs[edge]
            good = x.get("clip") == y["clip"] and y["source_frame"] - x["source_frame"] == plan["shots"][k + 1]["step"]
            out["portal"] = {"handoff_frame": edge, "inside_before": x, "full_screen_after": {"clip": y["clip"], "source_frame": y["source_frame"]}, "continuous": good,
                             "track": sh["portal"].get("track")}
            if not good:
                bad.append("the portal's next shot jumps at the handoff")
            out["ok"] = not bad
    return out
