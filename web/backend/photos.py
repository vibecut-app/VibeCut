"""Photos in a shoot (sarah, 2026-12-11: "Yes, add photos"; a trip has as
many photos as videos, and the Photo dump and Digicam vibes need them).

A photo is turned once into a still clip: STILL_S seconds of its picture
(upright, as the phone showed it), a silent sound track, and its shooting
time and place written where a phone writes them into a video
(`creation_time`, Apple's zone-aware `creationdate`, ISO 6709 `location`).
Everything after that reads it as any clip -- the index, Vision's labels and
faces, the day's scenes, the place names, the edit, the export -- so there
is one pipeline, not a second one for stills. The clip's record keeps the
original file (`photo`) and its name; the stand-in lives in the cache.

Where a still sits in an edit it gets a slow push in or out (make.ops), the
way a still is shown in a vlog rather than as a frozen frame.

HEIC is read with macOS's own `sips` (the ffmpeg here has no HEIF reader);
JPEG and PNG by ffmpeg anywhere. The time and place come from the photo's
EXIF (read here, numpy-free), else the file's modified time.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

PHOTO_EXT = {".jpg", ".jpeg", ".heic", ".heif", ".png"}
STILL_S = 5.0        # a photo's clip: long enough for a vlog's rest hold and a slow push [prior]
FPS = 30
LONG = 1920          # the stand-in's long side; never enlarged
VERSION = 1


def is_photo(path: str) -> bool:
    return Path(path).suffix.lower() in PHOTO_EXT


def _cache() -> Path:
    from .indexer import CACHE
    return CACHE / "photos"


# --------------------------------------------------------------------------
# EXIF: the few tags a shoot needs (orientation, when, where)
# --------------------------------------------------------------------------

def exif(data: bytes) -> dict:
    """{orientation, taken (naive local str), offset ("+08:00"), lat, lon}
    from a JPEG's APP1 Exif block; {} when there is none."""
    i = 2
    if data[:2] != b"\xff\xd8":
        return {}
    while i + 4 <= len(data) and data[i] == 0xFF:
        marker, size = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
        if marker == 0xE1 and data[i + 4:i + 10] == b"Exif\x00\x00":
            return _tiff(data[i + 10:i + 2 + size])
        if marker in (0xDA, 0xD9):
            break
        i += 2 + size
    return {}


def _tiff(t: bytes) -> dict:
    if len(t) < 8:
        return {}
    e = "<" if t[:2] == b"II" else ">"
    u16 = lambda o: struct.unpack(e + "H", t[o:o + 2])[0]   # noqa: E731
    u32 = lambda o: struct.unpack(e + "I", t[o:o + 4])[0]   # noqa: E731

    def ifd(off: int) -> dict[int, tuple[int, int, int]]:
        out = {}
        if off <= 0 or off + 2 > len(t):
            return out
        for k in range(u16(off)):
            p = off + 2 + 12 * k
            if p + 12 > len(t):
                break
            out[u16(p)] = (u16(p + 2), u32(p + 4), p + 8)
        return out

    def ascii_(ent) -> str:
        typ, n, p = ent
        o = p if n <= 4 else u32(p)
        return t[o:o + n].split(b"\x00")[0].decode("ascii", "replace").strip()

    def rationals(ent) -> list[float]:
        typ, n, p = ent
        o = u32(p)
        out = []
        for k in range(n):
            a, b = u32(o + 8 * k), u32(o + 8 * k + 4)
            out.append(a / b if b else 0.0)
        return out

    out: dict = {}
    try:
        zero = ifd(u32(4))
        if 0x0112 in zero:
            out["orientation"] = u16(zero[0x0112][2])
        if 0x8769 in zero:
            ex = ifd(u32(zero[0x8769][2]))
            if 0x9003 in ex:
                out["taken"] = ascii_(ex[0x9003])
            if 0x9011 in ex:
                out["offset"] = ascii_(ex[0x9011])
        if 0x8825 in zero:
            g = ifd(u32(zero[0x8825][2]))
            if 2 in g and 4 in g:
                lat, lon = rationals(g[2]), rationals(g[4])
                la = lat[0] + lat[1] / 60 + lat[2] / 3600
                lo = lon[0] + lon[1] / 60 + lon[2] / 3600
                if 1 in g and ascii_(g[1]).upper().startswith("S"):
                    la = -la
                if 3 in g and ascii_(g[3]).upper().startswith("W"):
                    lo = -lo
                if la or lo:
                    out["lat"], out["lon"] = round(la, 6), round(lo, 6)
    except (struct.error, IndexError, ValueError):
        pass
    return out


def _when(meta: dict, path: str) -> tuple[str, str]:
    """(creation_time in UTC, Apple's zone-aware creationdate)."""
    taken, off = meta.get("taken"), meta.get("offset")
    local = None
    if taken:
        try:
            local = datetime.strptime(taken[:19], "%Y:%m:%d %H:%M:%S")
        except ValueError:
            local = None
    tz = None
    if off and len(off) >= 6 and off[0] in "+-":
        try:
            h, m = int(off[1:3]), int(off[4:6])
            tz = timezone((1 if off[0] == "+" else -1) * timedelta(hours=h, minutes=m))
        except ValueError:
            tz = None
    if local is None:
        aware = datetime.fromtimestamp(os.path.getmtime(path)).astimezone()
    else:
        aware = local.replace(tzinfo=tz) if tz else local.astimezone()   # no offset: this Mac's zone
    utc = aware.astimezone(timezone.utc)
    return utc.strftime("%Y-%m-%dT%H:%M:%S.000000Z"), aware.strftime("%Y-%m-%dT%H:%M:%S%z")


def _iso6709(lat: float, lon: float) -> str:
    return f"{lat:+08.4f}{lon:+09.4f}/"


# --------------------------------------------------------------------------
# the stand-in clip
# --------------------------------------------------------------------------

def _size(path: str) -> tuple[int, int]:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height", "-of", "json", path], capture_output=True, text=True, timeout=60)
    s = (json.loads(r.stdout or "{}").get("streams") or [{}])[0]
    return int(s.get("width") or 0), int(s.get("height") or 0)


def _readable(path: str, tmp: Path) -> str:
    """A file ffmpeg can read: HEIC through sips (macOS), else the photo itself."""
    if Path(path).suffix.lower() in (".heic", ".heif"):
        if not shutil.which("sips"):
            raise RuntimeError("HEIC photos need macOS to be read; export them as JPEG")
        out = tmp / "photo.jpg"
        r = subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "95", path, "--out", str(out)],
                           capture_output=True, text=True, timeout=120)
        if r.returncode != 0 or not out.exists():
            raise RuntimeError(f"couldn't read the photo: {(r.stderr or r.stdout).strip()[:200]}")
        return str(out)
    return path


# EXIF orientation -> the filters that stand the picture up (mirrored ones included)
TURN = {2: "hflip", 3: "hflip,vflip", 4: "vflip", 5: "transpose=0", 6: "transpose=1",
        7: "transpose=3", 8: "transpose=2"}


def stand_in(path: str) -> str:
    """The still clip for this photo (made once, cached by the file's path,
    size and modified time). Returns its path."""
    st = os.stat(path)
    key = hashlib.sha1(f"{os.path.realpath(path)}|{st.st_size}|{st.st_mtime_ns}|{VERSION}".encode()).hexdigest()[:16]
    out = _cache() / f"{key}.mov"
    if out.exists():
        return str(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="vc-photo-") as td:
        src = _readable(path, Path(td))
        try:
            with open(src, "rb") as fh:
                meta = exif(fh.read(1 << 20))
        except OSError:
            meta = {}
        w, h = _size(src)
        if not w or not h:
            raise RuntimeError("couldn't read the photo's size")
        turn = TURN.get(int(meta.get("orientation") or 1))
        if turn and "transpose" in turn:
            w, h = h, w
        k = min(1.0, LONG / max(w, h))
        tw, th = max(2, int(w * k) // 2 * 2), max(2, int(h * k) // 2 * 2)
        # ffmpeg stands the picture up itself from the EXIF orientation (and drops the
        # tag, which turned it a second time when we did it by hand); the size is set after
        vf = f"scale={tw}:{th}:flags=lanczos,setsar=1,format=yuv420p"
        made, apple = _when(meta, path)
        tags = ["-metadata", f"creation_time={made}", "-metadata", f"com.apple.quicktime.creationdate={apple}"]
        if "lat" in meta:
            loc = _iso6709(meta["lat"], meta["lon"])
            tags += ["-metadata", f"location={loc}", "-metadata", f"com.apple.quicktime.location.ISO6709={loc}"]
        part = out.with_suffix(".part.mov")
        cmd = ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", src,
               "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{STILL_S}", "-vf", vf,
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-tune", "stillimage", "-g", str(FPS),
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
               "-c:a", "aac", "-b:a", "64k", "-shortest", "-movflags", "use_metadata_tags", *tags, str(part)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if r.returncode != 0 or not part.exists():
            part.unlink(missing_ok=True)
            raise RuntimeError(f"couldn't make the photo's clip: {r.stderr.strip()[:200]}")
        part.rename(out)
    return str(out)
