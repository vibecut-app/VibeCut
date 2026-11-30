"""A template is followed shot for shot: its cuts on its song's hits, its layouts kept.

2026-11-30, sarah: "make this template 1 in template folder in vibecut that
is allowed to learn". A synthetic template, 3 s at 60 fps, with clicks for a
song; each check differs from its control in one respect:

- a cut two frames off a click goes onto the click; a cut with no click near
  it (control) stays where the picture changed;
- a picture landing on a scene that keeps moving at the sides is `inset`; a
  plain cut (control) is `full`; a picture on a white page is `page`;
- its song is kept only when it's allowed (control: not allowed, no song);
- filling: the held and framed slots get the clips with people, the flashes
  the others; with more slots than clips a clip comes back only APART slots
  later; a framed picture sits over the clip of the slot before it;
- the rendered video is the template's length and cuts where it cuts.

Needs ffmpeg. Takes ~20 s.

    python tests/test_templates.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TMP = Path(tempfile.mkdtemp(prefix="vibecut-templates-"))
os.environ["VIBECUT_CACHE"] = str(TMP / "cache")

from web.backend import templates as T  # noqa: E402

failures: list[str] = []
W, H, R = 320, 180, 60
CLICKS = [0.5167, 1.0, 1.5333, 2.0]        # the song's hits
VISUAL = [0.4833, 1.0, 1.5, 2.0, 2.5]      # where the picture changes: two frames early, on, ..., none near 2.5


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def template_video(path: Path) -> None:
    rng = np.random.default_rng(3)
    n = int(3.0 * R)
    tex = rng.integers(0, 60, (H, W * 2), dtype=np.uint8)
    frames = np.zeros((n, H, W), np.uint8)
    for i in range(n):
        t = i / R
        if t < VISUAL[0]:
            f = 40 + tex[:, :W]
        elif t < VISUAL[1]:
            f = 150 + tex[:, :W] // 2
        elif t < VISUAL[3]:
            # a scene that moves (the texture slides), from VISUAL[2] with a picture over its middle
            f = (90 + tex[:, (i * 3) % W:(i * 3) % W + W]).astype(np.uint8)
            if t >= VISUAL[2]:
                f = f.copy()
                f[20:160, 60:260] = 220
        elif t < VISUAL[4]:
            f = np.full((H, W), 245, np.uint8)       # a page
            f[30:150, 100:220] = 30 + tex[30:150, 100:220]
        else:
            f = 120 + tex[:, W:] // 3
        frames[i] = f
    song = TMP / "song.wav"
    sr = 22050
    x = np.zeros(int(3.0 * sr), np.float32)
    for c in CLICKS:
        k = int(c * sr)
        x[k:k + 400] += np.hanning(400) * np.sin(np.arange(400) * 0.9) * 0.9
    x += rng.normal(0, 0.002, len(x)).astype(np.float32)
    with wave.open(str(song), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32000).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{W}x{H}", "-r", str(R),
                    "-i", "-", "-i", str(song), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                    str(path)], input=frames.tobytes(), check=True)


def clip(cid: str, w: int, h: int, level: int) -> dict:
    """Plain grey at its own level with a little grain, so every cut between two clips shows."""
    p = TMP / f"{cid}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x{level:02x}{level:02x}{level:02x}:s={w}x{h}:r=30:d=3",
                    "-vf", "noise=alls=12:allf=t", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(p)], check=True)
    return {"id": cid, "path": str(p), "name": cid, "duration": 3.0, "capture_time": f"2026-11-0{cid[-1]}T10:00:00"}


def learning() -> dict:
    print("learning a template")
    v = TMP / "template.mp4"
    template_video(v)
    r = T.learn(str(v), "Test template", allowed=True)
    cuts = r["cuts"]
    check("five cuts found", len(cuts) == 5, str(cuts))
    if len(cuts) != 5:
        return r
    check("a cut two frames early goes onto the hit", abs(cuts[0] - CLICKS[0]) < 1 / R, f"{cuts[0]} vs {CLICKS[0]}")
    check("…and one a frame or two late too", abs(cuts[2] - CLICKS[2]) < 1 / R, f"{cuts[2]} vs {CLICKS[2]}")
    check("control: no hit near it, the cut stays where the picture changed", abs(cuts[4] - VISUAL[4]) < 1.5 / R, str(cuts[4]))
    lay = r["layouts"]
    check("a picture landing on a moving scene is framed over it", lay[3] == "inset", str(lay))
    check("control: a plain cut is the whole frame", lay[1] == "full" and lay[2] == "full", str(lay))
    check("a picture on a white page is a page", lay[4] == "page", str(lay))
    check("its song is kept when allowed", bool(r["song"]) and os.path.isfile(r["song"]))
    r2 = T.learn(str(v), "Not allowed", allowed=False)
    check("control: not allowed, no song kept", r2["song"] is None and not (T.HOME / "not-allowed" / "song.m4a").exists())
    check("it's in the templates folder", any(x["id"] == r["id"] for x in T.all_templates()))
    check("…and never its pictures", not any(p.suffix in (".png", ".jpg", ".mp4") for p in (T.HOME / r["id"]).iterdir()))
    return r


def filling(r: dict) -> tuple[list[dict], dict]:
    print("filling it with clips")
    clips = {f"c{i}": clip(f"c{i}", 640, 360, 20 + 25 * i) for i in range(1, 9)}
    people = {c: (1.0 if c in ("c1", "c2", "c3") else 0.0) for c in clips}
    # more slots than clips: 10 slots for 8, three of them people; held at 2, 6, 9, a framed picture at 5
    rec = {"id": "x", "name": "x", "duration": 5.0, "aspect": 1.78,
           "cuts": [0.2, 0.4, 1.2, 1.4, 1.6, 2.4, 3.4, 3.6, 3.8],
           "layouts": ["full", "full", "full", "full", "full", "inset", "full", "full", "full", "full"]}
    plan = T.fill(rec, clips, people)
    slots = T.slots_of(rec)
    held = [i for i, s in enumerate(slots) if s["end"] - s["start"] >= T.HELD_S or s["layout"] != "full"]
    check("held and framed slots get people", all(people[plan[i]["clip_id"]] > 0 for i in held),
          str([(i, plan[i]["clip_id"]) for i in held]))
    flashes = [i for i in range(len(plan)) if i not in held]
    check("…the flashes the others", all(people[plan[i]["clip_id"]] == 0 for i in flashes),
          str([plan[i]["clip_id"] for i in flashes]))
    ids = [p["clip_id"] for p in plan]
    close = [(i, j) for i in range(len(ids)) for j in range(i + 1, min(len(ids), i + T.APART + 1)) if ids[i] == ids[j]]
    check(f"a clip comes back only {T.APART}+ slots later", not close, f"{ids} {close}")
    fr = plan[5]
    check("a framed picture sits over the slot before it, still playing", fr.get("bg", {}).get("clip_id") == plan[4]["clip_id"]
          and abs(fr["bg"]["src_start"] - (plan[4]["src_start"] + slots[5]["start"] - slots[4]["start"])) < 1e-3, str(fr))
    return plan, clips


def rendering(r: dict) -> None:
    print("rendering")
    clips = {f"c{i}": clip(f"c{i}", 640 if i % 2 else 360, 360 if i % 2 else 640, 15 + 38 * i) for i in range(1, 7)}
    plan = T.fill(r, clips, {c: (1.0 if c in ("c1", "c2") else 0.0) for c in clips})
    out = TMP / "made.mp4"
    res = T.render(r, plan, clips, str(out))
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                               capture_output=True, text=True).stdout)
    check("the template's length", abs(dur - r["duration"]) < 0.1, f"{dur:.2f} vs {r['duration']}")
    check("with its song", res["song"])
    fr = T._frames(str(out), 30)
    got = T.cut_times(fr, 30)
    miss = [c for c in r["cuts"] if not any(abs(c - g) <= 1.5 / 30 for g in got)]
    check("it cuts where the template cuts (within a frame)", not miss, f"missing {miss}, got {got}")


def main() -> int:
    r = learning()
    filling(r)
    if r.get("song"):
        rendering(r)
    print(f"\n{'all passed' if not failures else str(len(failures)) + ' failed: ' + ', '.join(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
