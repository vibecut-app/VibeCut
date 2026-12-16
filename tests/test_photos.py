"""Photos become still clips with their own time, place and orientation
(web/backend/photos.py). A JPEG is built with a known EXIF block; the clip
made from it must carry that time and place as a phone's video would, and
stand upright. Controls: the same picture with no EXIF, and unrotated."""

import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _exif(orientation=1, taken="2026:11:02 12:34:56", offset="-05:00", lat=40.8075, lon=-73.9626) -> bytes:
    """A little-endian TIFF with IFD0 (orientation, ExifIFD, GPS), ExifIFD (time, offset), GPS IFD."""
    def rat(x):
        d = int(x); m = int((x - d) * 60); s = round(((x - d) * 60 - m) * 60 * 10000)
        return struct.pack("<IIIIII", d, 1, m, 1, s, 10000)
    t0, off_ = (taken + "\x00").encode(), (offset + "\x00").encode()
    ifd0_off = 8
    ifd0 = 2 + 3 * 12 + 4
    exif_off = ifd0_off + ifd0
    exif_ifd = 2 + 2 * 12 + 4
    gps_off = exif_off + exif_ifd
    gps_ifd = 2 + 4 * 12 + 4
    data_off = gps_off + gps_ifd
    t_off, o_off, la_off = data_off, data_off + len(t0), data_off + len(t0) + len(off_)
    lo_off = la_off + 24
    b = b"II*\x00" + struct.pack("<I", ifd0_off)
    b += struct.pack("<H", 3)
    b += struct.pack("<HHIHH", 0x0112, 3, 1, orientation, 0)
    b += struct.pack("<HHII", 0x8769, 4, 1, exif_off)
    b += struct.pack("<HHII", 0x8825, 4, 1, gps_off) + struct.pack("<I", 0)
    b += struct.pack("<H", 2)
    b += struct.pack("<HHII", 0x9003, 2, len(t0), t_off)
    b += struct.pack("<HHII", 0x9011, 2, len(off_), o_off) + struct.pack("<I", 0)
    b += struct.pack("<H", 4)
    b += struct.pack("<HHI", 1, 2, 2) + (b"S" if lat < 0 else b"N") + b"\x00\x00\x00"
    b += struct.pack("<HHII", 2, 5, 3, la_off)
    b += struct.pack("<HHI", 3, 2, 2) + (b"W" if lon < 0 else b"E") + b"\x00\x00\x00"
    b += struct.pack("<HHII", 4, 5, 3, lo_off) + struct.pack("<I", 0)
    b += t0 + off_ + rat(abs(lat)) + rat(abs(lon))
    return b


def _jpeg(path: str, w: int, h: int, exif: bytes | None) -> None:
    raw = path + ".raw.jpg"
    # left half white, right half black: which way up it stands is measurable
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=black:s={w}x{h}", "-vf",
                    f"drawbox=x=0:y=0:w={w // 2}:h={h}:color=white:t=fill", "-frames:v", "1", raw], check=True)
    data = Path(raw).read_bytes()
    if exif:
        app1 = b"Exif\x00\x00" + exif
        data = data[:2] + b"\xff\xe1" + struct.pack(">H", len(app1) + 2) + app1 + data[2:]
    Path(path).write_bytes(data)


def main() -> None:
    td = tempfile.mkdtemp(prefix="vc-photos-")
    os.environ["VIBECUT_CACHE"] = os.path.join(td, "cache")
    from web.backend import photos
    from cutgrammar import media

    # 1. the EXIF reader against the numbers built in
    _jpeg(f"{td}/a.jpg", 800, 600, _exif())
    e = photos.exif(Path(f"{td}/a.jpg").read_bytes())
    assert e["taken"] == "2026:11:02 12:34:56" and e["offset"] == "-05:00", e
    assert abs(e["lat"] - 40.8075) < 1e-4 and abs(e["lon"] + 73.9626) < 1e-4, e
    assert photos.exif(b"\xff\xd8\xff\xd9") == {}

    # 2. the clip carries the time and place where a video's are read
    m = media.load_index(photos.stand_in(f"{td}/a.jpg"), audio=True)
    assert abs(m.duration - photos.STILL_S) < 0.1, m.duration
    assert m.capture_time.startswith("2026-11-02T12:34:56-0500"), m.capture_time
    assert m.gps and abs(m.gps[0] - 40.8075) < 1e-3 and abs(m.gps[1] + 73.9626) < 1e-3, m.gps
    # control: no EXIF -> no place, time from the file
    _jpeg(f"{td}/b.jpg", 800, 600, None)
    mb = media.load_index(photos.stand_in(f"{td}/b.jpg"), audio=True)
    assert mb.gps is None and mb.capture_time

    # 3. orientation 6 (the phone held upright): the 800x600 picture stands 600x800, white on top
    _jpeg(f"{td}/c.jpg", 800, 600, _exif(orientation=6))
    mc = media.load_index(photos.stand_in(f"{td}/c.jpg"), audio=True)
    assert (mc.width, mc.height) == (600, 800), (mc.width, mc.height)
    f = mc.preview[0].astype(float).mean(axis=2)
    top, bottom = f[: f.shape[0] // 2].mean(), f[f.shape[0] // 2:].mean()
    assert top > 200 and bottom < 50, (top, bottom)      # transpose=1 turns the left (white) half to the top
    # control: orientation 1 keeps it wide, white on the left
    assert (m.width, m.height) == (800, 600)
    print("ok: photos")


if __name__ == "__main__":
    main()
