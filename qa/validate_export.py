"""Check an exported MP4 with ffprobe / ffmpeg.

    python qa/validate_export.py <file.mp4> [--expect-s 17.08] [--expect-size 1920x1080]
                                 [--expect-audio yes|no] [--frames outdir]

Prints one line per check (PASS / FAIL / INFO) and exits 1 on any FAIL.
Reads the file only.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def run(*a: str) -> str:
    r = subprocess.run(a, capture_output=True, text=True)
    return r.stdout + r.stderr


def probe(path: str) -> dict:
    return json.loads(subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
                                     capture_output=True, text=True).stdout or "{}")


def validate(path: str, expect_s: float | None = None, expect_size: str | None = None, expect_audio: str | None = None,
             frames: str | None = None, tol_s: float = 0.1) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []

    def add(ok: bool | None, name: str, detail: str) -> None:
        out.append(("INFO" if ok is None else "PASS" if ok else "FAIL", name, detail))

    p = probe(path)
    v = next((s for s in p.get("streams", []) if s["codec_type"] == "video"), None)
    a = next((s for s in p.get("streams", []) if s["codec_type"] == "audio"), None)
    add(v is not None, "has a video stream", v["codec_name"] if v else "none")
    if v is None:
        return out
    dur = float(p["format"]["duration"])
    vdur = float(v.get("duration", dur))
    # full decode: any error line means a player may choke
    err = run("ffmpeg", "-v", "error", "-xerror", "-i", path, "-f", "null", "-").strip()
    add(not err, "decodes start to end without errors", err[:200] or "clean")
    w, h = v["width"], v["height"]
    add(None, "container", f'{p["format"]["format_name"].split(",")[0]} {v["codec_name"]} {v.get("pix_fmt")} {v.get("r_frame_rate")} fps, '
        f'{int(p["format"]["size"]) / 1e6:.1f} MB, {int(p["format"].get("bit_rate", 0)) / 1e6:.1f} Mb/s')
    if expect_size:
        add(f"{w}x{h}" == expect_size, "resolution", f"{w}x{h} (expected {expect_size})")
    else:
        add(None, "resolution", f"{w}x{h}")
    sar = v.get("sample_aspect_ratio", "1:1")
    add(sar in ("1:1", "0:1"), "square pixels", sar)
    rot = [sd for sd in v.get("side_data_list", []) if "rotation" in sd] or v.get("tags", {}).get("rotate")
    add(not rot, "no rotation metadata", str(rot or "none"))
    add(v.get("pix_fmt") == "yuv420p", "plays everywhere (8-bit 4:2:0)", str(v.get("pix_fmt")))
    add(None, "colour", f'{v.get("color_space")}/{v.get("color_transfer")}/{v.get("color_primaries")}/{v.get("color_range")}')
    if expect_s is not None:
        add(abs(dur - expect_s) <= tol_s, "length matches the timeline", f"{dur:.3f}s vs {expect_s:.3f}s")
    else:
        add(None, "length", f"{dur:.3f}s")
    if expect_audio == "no":
        add(a is None, "no audio stream", "none" if a is None else a["codec_name"])
    else:
        add(a is not None or expect_audio is None, "has an audio stream", f'{a["codec_name"]} {a.get("sample_rate")} Hz {a.get("channels")}ch' if a else "none")
    if a:
        adur = float(a.get("duration", dur))
        add(abs(adur - vdur) <= 0.1, "audio and video are the same length", f"video {vdur:.3f}s, audio {adur:.3f}s")
        st = run("ffmpeg", "-v", "info", "-i", path, "-map", "0:a:0", "-af", "astats=metadata=0,ebur128=peak=true", "-f", "null", "-")
        peak = re.findall(r"Peak level dB: ([-\d.inf]+)", st)
        lufs = re.findall(r"I:\s+([-\d.]+) LUFS", st)
        tp = re.findall(r"Peak:\s+([-\d.]+) dBFS", st)
        pk = float(peak[-1]) if peak and peak[-1] not in ("-inf", "inf") else -99.0
        add(pk < -0.05, "audio is not clipped", f"sample peak {pk:.2f} dBFS, true peak {tp[-1] if tp else '?'} dBFS")
        add(pk > -60, "audio is not silent", f"peak {pk:.2f} dBFS")
        add(None, "loudness", f"{lufs[-1] if lufs else '?'} LUFS")
        sil = run("ffmpeg", "-v", "info", "-i", path, "-map", "0:a:0", "-af", "silencedetect=n=-55dB:d=1.0", "-f", "null", "-")
        gaps = re.findall(r"silence_start: ([\d.]+)", sil)
        add(None if gaps else True, "no silent stretches over 1 s", ", ".join(gaps) or "none")
    bl = run("ffmpeg", "-v", "info", "-i", path, "-vf", "blackdetect=d=0.2:pix_th=0.08", "-an", "-f", "null", "-")
    blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", bl)
    add(not blacks, "no black stretches over 0.2 s", "; ".join(f"{s}-{e}" for s, e in blacks) or "none")
    fr = run("ffmpeg", "-v", "info", "-i", path, "-vf", "freezedetect=n=0.001:d=1.0", "-an", "-f", "null", "-")
    freezes = re.findall(r"freeze_start: ([\d.]+)", fr)
    ends = re.findall(r"freeze_end: ([\d.]+)", fr)
    add(None if freezes else True, "no frozen picture over 1 s", "; ".join(f"{s}-{ends[i] if i < len(ends) else 'end'}" for i, s in enumerate(freezes)) or "none")
    nb = run("ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", path).strip()
    try:
        fps = eval(v["r_frame_rate"])  # noqa: S307 -- "30/1" from ffprobe
        add(abs(int(nb) - round(vdur * fps)) <= 2, "frame count matches length", f"{nb} frames at {fps:g} fps over {vdur:.3f}s")
    except Exception:  # noqa: BLE001
        add(None, "frame count", nb)
    if frames:
        Path(frames).mkdir(parents=True, exist_ok=True)
        n = 8
        for i in range(n):
            t = dur * (i + 0.5) / n
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", "-vf", "scale=480:-2",
                            f"{frames}/{Path(path).stem[:24].replace(' ', '_')}-{i:02d}-{t:05.2f}s.jpg"])
        add(None, "frames written", frames)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--expect-s", type=float)
    ap.add_argument("--expect-size")
    ap.add_argument("--expect-audio", choices=["yes", "no"])
    ap.add_argument("--frames")
    ap.add_argument("--tol-s", type=float, default=0.1)
    a = ap.parse_args()
    res = validate(a.file, a.expect_s, a.expect_size, a.expect_audio, a.frames, a.tol_s)
    for st, name, detail in res:
        print(f"{st:4}  {name}: {detail}")
    sys.exit(1 if any(st == "FAIL" for st, _, _ in res) else 0)
