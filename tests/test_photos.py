"""Photos as shots (photos.py): a photo becomes a still clip once at import
and is then read, kept and cut like any clip; a Live Photo's still is left
out of a folder because its video is the moment.

    python tests/test_photos.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TMP = Path(tempfile.mkdtemp(prefix="vibecut-photos-"))
os.environ["VIBECUT_CACHE"] = str(TMP / "cache")

from web.backend import cut, indexer, photos  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def probe(path: str) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration:format_tags=creation_time:stream=codec_type,width,height,pix_fmt",
                        "-of", "json", path], capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


def main() -> int:
    shoot = TMP / "shoot"
    shoot.mkdir()
    jpg = shoot / "IMG_0101.JPG"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=3000x4000:d=1", "-frames:v", "1",
                    "-q:v", "3", str(jpg)], check=True)
    when = time.mktime((2026, 11, 3, 9, 41, 0, 0, 0, -1))
    os.utime(jpg, (when, when))

    print("a photo becomes a still clip")
    t0 = time.time()
    clip = photos.as_clip(str(jpg))
    info = probe(clip)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    check("6 s long, with a (silent) sound track", abs(float(info["format"]["duration"]) - photos.PHOTO_S) < 0.1
          and any(s["codec_type"] == "audio" for s in info["streams"]), str(info["format"]))
    check("held to 2160 on its long side, upright as taken, even sizes", (v["width"], v["height"]) == (1620, 2160)
          and v["pix_fmt"] == "yuv420p", f"{v['width']}x{v['height']} {v['pix_fmt']}")
    check("its time is the photo's", info["format"].get("tags", {}).get("creation_time", "").startswith(
        time.strftime("%Y-%m-%dT%H:%M", time.gmtime(when))), str(info["format"].get("tags")))
    check("named after the photo", Path(clip).name == "IMG_0101.mp4", clip)
    t1 = time.time()
    again = photos.as_clip(str(jpg))
    check("made once: the same photo gives the same file at once", again == clip and time.time() - t1 < 0.5 * max(0.2, t1 - t0))

    print("in a folder")
    live = shoot / "IMG_0102.HEIC"
    live.write_bytes(b"not read")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x240:d=2", "-c:v", "libx264",
                    str(shoot / "IMG_0102.MOV")], check=True)
    (shoot / "notes.txt").write_text("x")
    found = [Path(p).name for p in indexer.find_videos(str(shoot))]
    check("the photo and the Live Photo's video, not its still or other files", found == ["IMG_0101.JPG", "IMG_0102.MOV"], str(found))

    print("read and kept like any clip")
    rec = indexer.index_clip(clip)
    check("Media shows the photo's own name, marked as a photo", rec["name"] == "IMG_0101.JPG" and rec.get("photo") is True,
          f"{rec['name']} {rec.get('photo')}")
    check("indexed: one shot, the whole 6 s", len(rec["shots"]) == 1 and abs(rec["shots"][0]["end"] - photos.PHOTO_S) < 0.2,
          str([(s["start"], s["end"]) for s in rec["shots"]]))
    plan = cut.compute({rec["id"]: rec})
    rejected, windows = cut.for_story(plan)
    check("the rough cut keeps it (a still isn't a bad clip)", rec["id"] not in rejected, str(rejected))

    print("a file that isn't a picture")
    bad = shoot / "broken.png"
    bad.write_bytes(b"nope")
    try:
        photos.as_clip(str(bad))
        check("refused in words", False)
    except ValueError as e:
        check("refused in words", "photo" in str(e), str(e))

    print()
    if failures:
        print(f"{len(failures)} failed: {', '.join(failures)}")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
