"""Photos as shots (CapCut, iMovie and Premiere all take stills on the
timeline). A photo becomes a short still clip once, at import: its picture
held for `PHOTO_S` seconds with silence under it, written to the cache.
From then on it is a clip like any other: indexed, trimmed, cut, coloured,
exported, with nothing new in the board or the export.

A Live Photo comes off the phone as a still and a short .mov of the same
name: the .mov is the moment, so the still beside it is left alone.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

PHOTO_EXT = {".jpg", ".jpeg", ".png", ".heic", ".heif"}
# How long a photo can be held. The board can't hold a clip past its own
# length, so this is the longest a photo shot can be dragged out to; a
# held frame (Freeze) goes further. iMovie's default photo is 4 s, CapCut's 3 s.
PHOTO_S = 6.0
# The long side of the still clip: the export's own largest frame, so a
# photo is never enlarged in a 4K export and never 48 MP through the indexer.
LONG_SIDE = 2160
VERSION = 1


def is_photo(path: str) -> bool:
    return Path(path).suffix.lower() in PHOTO_EXT


def live_pair(path: str) -> bool:
    """A Live Photo's still: a video of the same name sits beside it."""
    p = Path(path)
    return any(p.with_suffix(s).exists() for s in (".mov", ".MOV", ".mp4", ".MP4"))


def _cache() -> Path:
    return Path(os.environ.get("VIBECUT_CACHE", "~/.cache/vibecut")).expanduser() / "photos"


def _readable(path: str, work: Path) -> str:
    """ffmpeg reads JPEG and PNG; a HEIC it can't read goes through the
    Mac's own converter first (sips), else the import says it can't."""
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width", "-of", "csv=p=0", path],
                           capture_output=True, text=True, timeout=60)
    w = probe.stdout.strip().split(",")[0].strip()
    if probe.returncode == 0 and w.isdigit() and int(w) > 0 and "Invalid" not in (probe.stderr or ""):
        return path
    if Path(path).suffix.lower() not in (".heic", ".heif"):
        raise ValueError("couldn't read the photo")
    if shutil.which("sips"):
        out = work / "still.jpg"
        subprocess.run(["sips", "-s", "format", "jpeg", path, "--out", str(out)], capture_output=True, check=True)
        return str(out)
    raise ValueError("this computer can't read HEIC photos: save them as JPEG first")


def as_clip(path: str) -> str:
    """The still clip for a photo (made once; the same photo, unchanged,
    gives the same file). Its time is the photo's own, so it sorts into the
    day where it was taken."""
    st = os.stat(path)
    key = f"{os.path.realpath(path)}|{st.st_size}|{st.st_mtime_ns}|{VERSION}|{PHOTO_S}"
    d = _cache() / hashlib.sha1(key.encode()).hexdigest()[:12]
    out = d / (Path(path).stem + ".mp4")
    if out.exists():
        return str(out)
    d.mkdir(parents=True, exist_ok=True)
    src = _readable(path, d)
    when = dt.datetime.fromtimestamp(st.st_mtime, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000000Z")
    tmp = d / "making.mp4"
    side = f"'trunc(min(1,{LONG_SIDE}/max(iw,ih))*iw/2)*2':'trunc(min(1,{LONG_SIDE}/max(iw,ih))*ih/2)*2'"
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-t", f"{PHOTO_S}", "-i", src,
                        "-f", "lavfi", "-t", f"{PHOTO_S}", "-i", "anullsrc=r=48000:cl=stereo",
                        "-vf", f"scale={side}:flags=lanczos,setsar=1,format=yuv420p",
                        "-c:v", "libx264", "-preset", "medium", "-tune", "stillimage", "-crf", "16",
                        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
                        "-c:a", "aac", "-b:a", "64k", "-shortest", "-movflags", "+faststart",
                        "-metadata", f"creation_time={when}", str(tmp)], capture_output=True, text=True, timeout=300)
    if p.returncode != 0 or not tmp.exists():
        raise ValueError(f"couldn't read the photo: {(p.stderr or '').strip().splitlines()[-1:] or ['unknown']}")
    tmp.rename(out)
    (d / "photo.json").write_text(json.dumps({"name": Path(path).name}))
    for f in d.glob("still.jpg"):
        f.unlink()
    return str(out)


def origin(clip_path: str) -> dict:
    """For a still clip made here: the photo's own name (what Media shows)
    and that it is a photo. Nothing for any other clip."""
    f = Path(clip_path).parent / "photo.json"
    if not f.exists():
        return {}
    try:
        return {"name": str(json.loads(f.read_text())["name"]), "photo": True}
    except (OSError, ValueError, KeyError):
        return {}
