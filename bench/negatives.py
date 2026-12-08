"""Damage a good export and check both judges rank it lower.

The protocol's section 8.4 asks for synthetic negatives at file level: a
judge that never sees a broken file can't be trusted to see one. Here the
benchmark's own export (real clips, real Make) is damaged one way at a time
with ffmpeg, the rest of the file left as it was, and each copy goes
through the app's check of the rendered file (held against the same export
job, so it knows what was meant) and the critic (the taste model reading
the file as it reads a pro's vlog).

A damage passes when the file check reports it (a new note of that kind, or
a worse verdict), or the critic scores it under the clean file. Both are
said, so a damage only one of them sees is visible as such.

    python -m bench.negatives --clips /tmp/bench/london --format short --look hype --out /tmp/bench/neg
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def probe(path: str) -> tuple[float, float]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate:format=duration",
                          "-of", "json", path], capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    n, m = d["streams"][0]["r_frame_rate"].split("/")
    return float(d["format"]["duration"]), float(n) / float(m)


def damages(src: str, out: Path) -> list[tuple[str, str, str]]:
    """(name, what was done, path) for each damaged copy. Times are shares
    of the file so the same list fits a short and a wide."""
    dur, fps = probe(src)
    a, b = round(dur * 0.4, 2), round(dur * 0.4 + 1.0, 2)
    f0 = int(dur * 0.6 * fps)
    v = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p"]
    made = []

    def pic(name: str, what: str, *args: str) -> None:
        p = str(out / f"{name}.mp4")
        ff("-i", src, *args, *v, "-c:a", "copy", p)
        made.append((name, what, p))

    def snd(name: str, what: str, af: str) -> None:
        p = str(out / f"{name}.mp4")
        ff("-i", src, "-af", af, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", p)
        made.append((name, what, p))

    pic("black", f"1 s of black at {a:.1f} s", "-vf", f"drawbox=c=black:t=fill:enable='between(t,{a},{b})'")
    pic("stuck", f"the picture stuck for 1 s at {dur * 0.6:.1f} s", "-filter_complex",
        f"[0:v][0:v]freezeframes=first={f0}:last={f0 + int(fps)}:replace={f0}[v]", "-map", "[v]", "-map", "0:a")
    pic("late", "every cut 4 frames late against the sound", "-vf", f"tpad=start=4:start_mode=clone,trim=end_frame={int(round(dur * fps))}")
    r0 = round(dur * 0.1, 2)
    pic("repeat", f"1.5 s from {r0:.1f} s shown again at {a:.1f} s", "-filter_complex",
        f"[0:v]split[m][c];[c]trim={r0}:{r0 + 1.5},setpts=PTS-STARTPTS+{a}/TB[r];[m][r]overlay=enable='between(t,{a},{a + 1.5})'[v]",
        "-map", "[v]", "-map", "0:a")
    snd("clipped", "the sound pushed 12 dB into hard clipping", "volume=12dB,aformat=sample_fmts=s16")
    snd("loud", "the sound 6 dB too loud", "volume=6dB,alimiter=limit=0.98:level=disabled")
    snd("quiet", "the sound 8 dB too quiet", "volume=-8dB")
    snd("dropout", f"0.5 s of silence at {a:.1f} s", f"volume=0:enable='between(t,{a},{a + 0.5})'")
    return made


def summary(rep: dict) -> dict:
    notes = rep.get("notes", [])
    return {"verdict": rep.get("verdict"),
            "notes": sorted({(n.get("check"), n.get("level") or n.get("verdict")) for n in notes}),
            "n": len(notes)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", required=True)
    ap.add_argument("--format", default="short")
    ap.add_argument("--look", default="hype")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    from bench import critic, e2e
    from web.backend import export, shipcheck

    d = Path(a.clips)
    clips = sorted(str(p) for p in d.iterdir() if p.suffix.lower() in (".mov", ".mp4", ".m4v"))
    row = e2e.run(clips, a.format, a.look, f"neg-{a.format}", out)
    src = row.get("file")
    job = next((j for j in export.JOBS.values() if getattr(j, "path", None) == src), None)
    if not src or job is None:
        print("no export to damage:", row.get("stage"), row.get("export_error"))
        return 1
    t0 = time.time()
    clean = summary(shipcheck.check(job))
    cj = critic.judge(src, a.format)
    rows = [{"name": "clean", "what": "the export as made", "check": clean, "critic": cj.get("score"),
             "net": (cj.get("net") or {}).get("score")}]
    for name, what, p in damages(src, out):
        rep = summary(shipcheck.check(job, p))
        j = critic.judge(p, a.format)
        new = [n for n in rep["notes"] if n not in clean["notes"]]
        seen_check = bool(new) or (rep["verdict"] != clean["verdict"] and rep["verdict"] in ("warn", "bad"))
        seen_critic = j.get("score") is not None and j["score"] < cj["score"] - 0.05
        rows.append({"name": name, "what": what, "check": rep, "new_notes": new, "critic": j.get("score"),
                     "net": (j.get("net") or {}).get("score"), "seen_by_check": seen_check, "seen_by_critic": seen_critic})
    res = {"format": a.format, "file": os.path.basename(src), "edit_sig": row.get("edit_sig"), "rows": rows,
           "seconds": round(time.time() - t0, 1)}
    (out / f"negatives-{a.format}.json").write_text(json.dumps(res, indent=1, default=str))
    for r in rows:
        print(f"{r['name']:8} check {str(r['check']['verdict']):5} +{len(r.get('new_notes', []))} notes "
              f"{'SEEN' if r.get('seen_by_check') else '-   '}  critic {r['critic']} {'LOWER' if r.get('seen_by_critic') else ''}"
              f"  net {r['net']}  {r.get('new_notes', '')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
