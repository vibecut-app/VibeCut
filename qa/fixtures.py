"""Deterministic synthetic fixtures for the beta QA matrix.

    python qa/fixtures.py [outdir]      (default /tmp/vcqa/fx)

Everything is drawn by ffmpeg's own test sources, macOS `say` and `sips`:
no real footage, no downloads. Re-running skips files that already exist.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/vcqa/fx")
SRCS = ["testsrc2", "mandelbrot", "life=mold=10:ratio=0.1", "smptebars", "rgbtestsrc",
        "gradients=speed=0.05", "cellauto=rule=110", "testsrc"]


MAC = sys.platform == "darwin"
# Off a Mac there is no VideoToolbox: the same pictures go through the software encoders.
SOFT = {"h264_videotoolbox": "libx264", "hevc_videotoolbox": "libx265"}


def ff(*a: str) -> None:
    a = tuple(a) if MAC else tuple(SOFT.get(x, x) for x in a)
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)


def src(i: int, size: str, rate: int = 30) -> str:
    s = SRCS[i % len(SRCS)]
    return f"{s}{':' if '=' in s else '='}size={size}:rate={rate}"


def clip(path: Path, i: int, d: float, size: str = "1280x720", when: str | None = None, audio: str | None = "noise",
         codec: tuple[str, ...] = ("-c:v", "h264_videotoolbox", "-b:v", "2M", "-g", "15", "-pix_fmt", "yuv420p"),
         extra: tuple[str, ...] = (), rate: int = 30) -> str:
    if path.exists():
        return str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    a = ["-f", "lavfi", "-i", src(i, size, rate)]
    if audio == "noise":
        a += ["-f", "lavfi", "-i", f"anoisesrc=d={d}:c=pink:r=48000:a=0.02"]
    elif audio == "tone":  # a 1 kHz beep every second: lets sync be measured against the testsrc counter
        a += ["-f", "lavfi", "-i", f"sine=f=1000:b=4:d={d}:r=48000"]
    elif audio:  # a file
        a += ["-i", audio]; extra = (*extra, "-af", "apad")
    a += ["-t", str(d)]
    if when:
        a += ["-metadata", f"creation_time={when}"]
    a += [*codec, *extra]
    a += ["-c:a", "aac", "-ac", "2"] if audio else ["-an"]
    ff(*a, str(path))
    return str(path)


def when(i: int, day: str = "2026-11-20") -> str:
    m = 9 * 60 + 47 * i  # spread over a day so there are several scenes
    return f"{day}T{m // 60:02d}:{m % 60:02d}:00Z"


def base(n: int = 8, size: str = "1280x720", name: str = "base") -> list[str]:
    return [clip(OUT / name / f"clip-{i + 1:02d}.mp4", i, 7 + i % 3, size, when(i)) for i in range(n)]


def speech(path: Path, text: str) -> str:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        aiff = path.with_suffix(".aiff")
        if shutil.which("say") is None:  # no macOS voice: a talking-paced tone stands in
            ff("-f", "lavfi", "-i", "sine=f=180:d=9:r=48000", "-af",
               "volume='0.1+0.9*gt(sin(2*PI*3*t),0)':eval=frame", str(path))
            return str(path)
        subprocess.run(["say", "-o", str(aiff), text], check=True)
        ff("-i", str(aiff), "-ar", "48000", str(path))
        aiff.unlink()
    return str(path)


def music(path: Path, d: float = 30, bpm: int = 120) -> str:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        beat = 60 / bpm
        ff("-f", "lavfi", "-i", f"sine=f=220:d={d}:r=48000", "-f", "lavfi", "-i", f"sine=f=330:d={d}:r=48000",
           "-filter_complex", f"[0][1]amix=2,volume='0.25+0.75*lt(mod(t,{beat}),0.08)':eval=frame", str(path))
    return str(path)


def edge() -> dict[str, str]:
    e = OUT / "edge"
    e.mkdir(parents=True, exist_ok=True)
    f: dict[str, str] = {}
    f["one_short"] = clip(e / "one-short.mp4", 0, 4, when=when(0))
    f["vertical"] = clip(e / "vertical.mp4", 1, 6, "720x1280", when(1))
    f["horizontal"] = clip(e / "horizontal.mp4", 2, 6, "1920x1080", when(2))
    f["square"] = clip(e / "square.mp4", 3, 6, "720x720", when(3))
    f["iphone_mov"] = clip(e / "IMG_0001.MOV", 4, 6, "1920x1080", when(4), codec=(
        "-c:v", "hevc_videotoolbox", "-tag:v", "hvc1", "-pix_fmt", "yuv420p", "-b:v", "6M"))
    f["hevc_mp4"] = clip(e / "hevc.mp4", 5, 6, when=when(5), codec=("-c:v", "hevc_videotoolbox", "-tag:v", "hvc1", "-pix_fmt", "yuv420p", "-b:v", "2M"))
    # variable frame rate: drop an irregular set of frames and keep their real timestamps
    f["vfr"] = clip(e / "vfr.mp4", 6, 6, when=when(6), extra=("-vf", "select='not(eq(mod(n,7),3)+eq(mod(n,11),5))'", "-fps_mode", "vfr"))
    # rotated the way a phone does it: stored sideways, a display matrix says turn it
    p = e / "rotated90.mp4"
    if not p.exists():
        tmp = clip(e / "_rot_src.mp4", 7, 6, "1280x720", when(7))
        ff("-display_rotation", "90", "-i", tmp, "-c", "copy", "-metadata", f"creation_time={when(7)}", str(p))
        os.unlink(tmp)
    f["rotated"] = str(p)
    f["silent"] = clip(e / "silent.mp4", 0, 6, when=when(8), audio=None)
    talk = speech(e / "_talk.wav", "Hi everyone, welcome back to my channel. Today we are walking to class, then getting lunch "
                  "with friends, and after that I will show you where I study. Let's go.")
    f["dialogue"] = clip(e / "dialogue.mp4", 1, 9, when=when(9), audio=talk)
    f["music"] = clip(e / "with-music.mp4", 2, 8, when=when(10), audio=music(e / "_music.wav"))
    f["dup_a"] = clip(e / "dup-a.mp4", 3, 6, when=when(11))
    p = e / "dup-b.mp4"
    if not p.exists():
        p.write_bytes(Path(f["dup_a"]).read_bytes())
    f["dup_b"] = str(p)  # same bytes, another name
    f["samename_1"] = clip(e / "d1" / "clip.mp4", 4, 6, when=when(12))  # same name, different pictures
    f["samename_2"] = clip(e / "d2" / "clip.mp4", 5, 6, when=when(13))
    f["unicode"] = clip(e / "旅行 🎬 café — día 1.mp4", 6, 6, when=when(14))
    f["spaces"] = clip(e / "my  trip   clip (final) #2.mp4", 7, 6, when=when(15))
    p = e / "empty.mp4"
    p.write_bytes(b"")
    f["empty"] = str(p)
    p = e / "truncated.mp4"
    if not p.exists():
        p.write_bytes(Path(f["horizontal"]).read_bytes()[:20000])
    f["truncated"] = str(p)
    p = e / "garbage.mp4"
    if not p.exists():
        import random
        p.write_bytes(random.Random(7).randbytes(200_000))
    f["garbage"] = str(p)
    p = e / "notes.txt"
    p.write_text("not a video")
    f["text"] = str(p)
    f["tiny"] = clip(e / "very-short.mp4", 0, 0.4, when=when(16))
    f["long"] = clip(e / "long-5min.mp4", 0, 300, "1280x720", when(17))
    # sync probe: testsrc's seconds counter + a beep each second
    f["sync"] = clip(e / "sync.mp4", 7, 12, when=when(18), audio="tone")
    for ext, extra in (("jpg", ()), ("png", ())):
        p = e / f"photo.{ext}"
        if not p.exists():
            ff("-f", "lavfi", "-i", "testsrc2=size=1600x1200", "-frames:v", "1", *extra, str(p))
        f[f"photo_{ext}"] = str(p)
    p = e / "photo.heic"
    if not p.exists():
        shutil.which("sips") and subprocess.run(["sips", "-s", "format", "heic", f["photo_jpg"], "--out", str(p)], capture_output=True)
    if p.exists():
        f["photo_heic"] = str(p)
    return f


def big(mb: int = 600) -> str:
    """A large file: high bitrate noise so the size is real."""
    p = OUT / "big" / f"big-{mb}mb.mp4"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        d = 60
        ff("-f", "lavfi", "-i", f"testsrc2=size=1920x1080:rate=30,noise=alls=40:allf=t", "-f", "lavfi", "-i", f"anoisesrc=d={d}:r=48000:a=0.02",
           "-t", str(d), "-c:v", "h264_videotoolbox", "-b:v", f"{mb * 8 // d}M", "-c:a", "aac", "-metadata", f"creation_time={when(19)}", str(p))
    return str(p)


if __name__ == "__main__":
    import json
    out = {"base": base(), "vertical": base(6, "720x1280", "vertical"), "edge": edge()}
    if "--big" in sys.argv:
        out["big"] = big()
    (OUT / "manifest.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps({k: (len(v) if isinstance(v, list) else v if isinstance(v, str) else len(v)) for k, v in out.items()}))
