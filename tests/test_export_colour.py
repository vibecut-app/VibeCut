"""Does an export of clips from unlike cameras show one picture as one colour?

A video file says, beside its pixels, how to read them: the matrix (BT.601 /
BT.709 / BT.2020), the range (16-235 or 0-255), the transfer (SDR, HLG). The
export joins its shots by stream copy, so until 2026-11-30 each shot kept its
own clip's description: a file that changed description at a cut, with a
header naming only the first shot's.

The fixture is ONE picture (nine flat patches) encoded six ways -- BT.709,
BT.601, untagged HD, full range, untagged SD, HLG -- so every shot of the
export should decode to the same colours. Checked:

- the control: the same clips scaled and joined with no conversion (what the
  export did) change description at the cuts and, read by one description,
  put the same patch 15+ (of 255) apart. So the measure can tell.
- the export, plain / with captions (one more encode) / under a look / with
  a dissolve and a gap / reversed and held steady: one description on every
  frame and in the header (BT.709, limited, 8-bit), every patch within 5 of
  the picture in every shot, whether the reader follows the frames or only
  the header.
- an untagged clip is read as the browser preview reads it (BT.709 from 720
  wide or 576 high, BT.601 below), not as ffmpeg would (BT.601 always).
- an HLG shot among SDR ones comes out as the thumbnails show HLG
  (media.to_sdr), not left HLG-coded under an SDR label; the export says so.
- an edit that is all HLG is left as filmed: HLG on every frame, same pixels,
  a shot held steady included (stable.py keeps its clip's description).

Needs ffmpeg; the HLG part needs an HEVC encoder (libx265 or VideoToolbox).
Takes about a minute.

    python tests/test_export_colour.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TMP = Path(tempfile.mkdtemp(prefix="vibecut-colour-"))
os.environ["VIBECUT_EXPORTS"] = str(TMP / "out")
os.environ.setdefault("VIBECUT_CACHE", str(TMP / "cache"))

from cutgrammar import grade, media  # noqa: E402
from web.backend import export  # noqa: E402

# saturated enough that BT.601 read as BT.709 is 20+ off, with a grey, a
# white and a black to catch a range read wrong
PATCH = [(200, 40, 40), (40, 180, 60), (50, 60, 200), (220, 200, 40), (40, 190, 200),
         (190, 60, 190), (128, 128, 128), (235, 235, 235), (20, 20, 20)]
SDR = ("tv", "bt709", "bt709", "bt709")          # range, matrix, primaries, transfer
HLG = ("tv", "bt2020nc", "bt2020", "arib-std-b67")
HLG_META = {"transfer": "arib-std-b67", "primaries": "bt2020"}
NEAR = 5          # 0-255: an encode and a matrix round trip cost 1-2
NEAR_HDR = 8      # the tone map's table adds up to 3 on these patches


def picture(w: int, h: int) -> np.ndarray:
    img = np.zeros((h, w, 3), np.uint8)
    for i, c in enumerate(PATCH):
        img[:, i * w // len(PATCH):(i + 1) * w // len(PATCH)] = c
    return img


def encode(path: Path, w: int, h: int, vf: str, codec: list[str], secs: float = 3.0) -> None:
    """The picture as a clip: `vf` decides which matrix / range its pixels
    are in and what the file says about them."""
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                          "-r", "30", "-i", "-", "-f", "lavfi", "-i", "sine=440:r=48000", "-vf", vf, *codec,
                          "-g", "15", "-c:a", "aac", "-shortest", str(path)], stdin=subprocess.PIPE)
    frame = picture(w, h).tobytes()
    for _ in range(int(secs * 30)):
        p.stdin.write(frame)
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError(f"couldn't make {path.name}")


X264 = ["-c:v", "libx264", "-crf", "12"]
UNSAID = "setparams=colorspace=unknown:color_primaries=unknown:color_trc=unknown:range=unknown"


def sources() -> dict[str, dict]:
    made = {}

    def add(name: str, w: int, h: int, vf: str, codec: list[str] = X264) -> None:
        path = TMP / f"{name}.mp4"
        encode(path, w, h, vf, codec)
        made[name] = {"id": name, "path": str(path), "width": w, "height": h, "duration": 3.0}

    add("hd709", 1280, 720, "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p")
    add("hd601", 1280, 720, "scale=out_color_matrix=smpte170m:out_range=tv,format=yuv420p")
    add("hd_unsaid", 1280, 720, f"scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,{UNSAID}")
    add("hd709full", 1280, 720, "scale=out_color_matrix=bt709:out_range=pc,format=yuv420p")
    add("sd_unsaid", 640, 360, f"scale=out_color_matrix=smpte170m:out_range=tv,format=yuv420p,{UNSAID}")
    return made


def hdr_source(kind: str = "hlg") -> dict | None:
    """The picture as an HLG (or PQ) clip: its patches are then HDR-coded values."""
    encs = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    trc = {"hlg": "arib-std-b67", "pq": "smpte2084"}[kind]
    vf = ("scale=out_color_matrix=bt2020nc:out_range=tv,format={pix},"
          f"setparams=colorspace=bt2020nc:color_primaries=bt2020:color_trc={trc}:range=tv")
    tries = []
    if "libx265" in encs:
        tries.append((vf.format(pix="yuv420p10le"), ["-c:v", "libx265", "-crf", "10", "-tag:v", "hvc1",
                                                     "-x265-params", "log-level=error"]))
    if "hevc_videotoolbox" in encs:
        tries.append((vf.format(pix="p010le"), ["-c:v", "hevc_videotoolbox", "-profile:v", "main10", "-b:v", "20M",
                                                "-tag:v", "hvc1"]))
    path = TMP / f"{kind}.mp4"
    for f, codec in tries:
        try:
            encode(path, 1280, 720, f, codec)
        except (RuntimeError, BrokenPipeError):
            continue
        if export.colour_of(str(path))["hdr"] == kind:
            return {"id": kind, "path": str(path), "width": 1280, "height": 720, "duration": 3.0}
    return None


# --------------------------------------------------------------------------
# reading a file back

def header(path: str) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=pix_fmt,color_range,color_space,color_primaries,color_transfer", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)["streams"][0]


def said(path: str) -> list[tuple]:
    """The description on each frame: (range, matrix, primaries, transfer)."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "frame=color_range,color_space,color_primaries,color_transfer", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    return [(f.get("color_range", "unknown"), f.get("color_space", "unknown"), f.get("color_primaries", "unknown"),
             f.get("color_transfer", "unknown")) for f in json.loads(out)["frames"]]


def decoded(path: str, w: int, h: int, as_one: tuple[str, str] | None = None) -> np.ndarray:
    """Every frame as RGB. Default: as ffmpeg reads the file, following each
    frame's own description. `as_one` (matrix, range): as a reader that takes
    one description for the whole file, the header's, would."""
    vf = (f"scale=in_color_matrix={as_one[0]}:in_range={as_one[1]}," if as_one else "") + "format=rgb24"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def patches(frame: np.ndarray, box: tuple[float, float, float, float] = (0, 0, 1, 1)) -> np.ndarray:
    """Mean colour of the middle of each patch; `box` = where the picture
    sits in the frame (x0, y0, x1, y1 as shares)."""
    H, W = frame.shape[:2]
    x0, y0, x1, y1 = box[0] * W, box[1] * H, box[2] * W, box[3] * H
    out, n = [], len(PATCH)
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        m = (b - a) / 4
        cy, r = (y0 + y1) / 2, (y1 - y0) / 10
        out.append(frame[int(cy - r):int(cy + r), int(a + m):int(b - m)].reshape(-1, 3).mean(0))
    return np.array(out)


def off(got: np.ndarray, want: np.ndarray) -> float:
    return float(np.abs(got - np.asarray(want, float)).max())


# --------------------------------------------------------------------------
# exporting

def timeline(clips: dict, plan: list[tuple[str, dict]]) -> list[dict]:
    """2 s of each named clip, in order (a "gap" is 1 s of nothing)."""
    items, t = [], 0.0
    for n, (name, extra) in enumerate(plan):
        if name == "gap":
            items.append({"kind": "gap", "n": n + 1, "key": f"gap{n}", "seq_start": t, "seq_end": t + 1.0})
            t += 1.0
            continue
        items.append({"kind": "shot", "n": n + 1, "key": f"{name}{n}", "clip_id": name, "beat_id": extra.pop("beat", "b1"),
                      "src_start": 0.5, "src_end": 2.5, "seq_start": t, "seq_end": t + 2.0, **extra})
        t += 2.0
    return items


WORDS = (250, 90, 160)     # a caption colour BT.601 and BT.709 disagree about by 20


def words_png(w: int, h: int) -> bytes:
    """A caption layer: clear, but for a strip of one colour along the top."""
    import struct
    import zlib
    img = np.zeros((h, w, 4), np.uint8)
    img[: h // 10] = (*WORDS, 255)
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(h))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 1)) + chunk(b"IEND", b""))


def render(items: list[dict], clips: dict, style: dict | None = None, captions: bool = False):
    job = export.create(items, clips, "colour", None, style=style, want="wide")
    schedule = []
    if captions:
        export.save_frame(job, 0, words_png(job.size["w"], job.size["h"]))
        schedule = [{"frame": 0, "start": 0.0, "end": job.total}]
    export.start(job, schedule)
    while job.stage not in ("done", "error", "cancelled"):
        time.sleep(0.1)
    if job.stage != "done":
        raise RuntimeError(job.error or job.stage)
    return job


def main() -> int:
    failures = []

    def check(name: str, cond: bool, got: str = "") -> None:
        print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
        if not cond:
            failures.append(name)

    clips = sources()
    names = list(clips)
    want = np.array(PATCH, float)
    W, H = 1920, 1080

    def shots_of(path: str, plan_names: list[str], as_one=None, box=(0, 0, 1, 1)) -> np.ndarray:
        fr = decoded(path, W, H, as_one)
        return np.array([patches(fr[k * 60 + 30], box) for k in range(len(plan_names))])

    # ---- how an untagged clip is read
    print("an untagged clip is read as the preview reads it")
    for name, space, rng in (("hd709", "bt709", "tv"), ("hd601", "smpte170m", "tv"), ("hd_unsaid", "bt709", "tv"),
                             ("hd709full", "bt709", "pc"), ("sd_unsaid", "smpte170m", "tv")):
        c = export.colour_of(clips[name]["path"])
        same = {"bt470bg": "smpte170m"}     # two names for BT.601's matrix
        check(f"{name} is taken as {space} {rng}", (same.get(c["space"], c["space"]), c["range"]) == (space, rng),
              f"{c['space']} {c['range']}")
    check("only the untagged ones are told to ffmpeg",
          [bool(export.colour_of(clips[n]["path"])["assume"]) for n in names] == [False, False, True, False, True])
    for (w, h), space in (((720, 480), "bt709"), ((640, 480), "smpte170m"), ((360, 640), "bt709"), ((400, 500), "smpte170m")):
        p = TMP / f"u{w}x{h}.mp4"
        encode(p, w, h, f"format=yuv420p,{UNSAID}", X264, secs=0.2)
        check(f"untagged {w}x{h} is {space}", export.colour_of(str(p))["space"] == space)

    # ---- control: what the export did (scale each clip, keep its own tags, join by copy)
    print("\ncontrol: the same clips joined with no conversion")
    parts = []
    for n in names:
        seg = TMP / f"ctl-{n}.mov"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.5", "-i", clips[n]["path"], "-an", "-frames:v", "60",
                        "-vf", f"scale={W}:{H}:flags=bicubic,setsar=1,fps=30,format=yuv420p",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", str(seg)], check=True)
        parts.append(seg)
    (TMP / "ctl.ffconcat").write_text("ffconcat version 1.0\n" + "".join(f"file '{p.name}'\n" for p in parts))
    ctl = str(TMP / "ctl.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(TMP / "ctl.ffconcat"),
                    "-c", "copy", ctl], check=True)
    kinds = set(said(ctl))
    check("the control changes description inside the file", len(kinds) > 1, f"{len(kinds)} descriptions")
    one = shots_of(ctl, names, as_one=("bt709", "tv"))
    spread = float((one.max(0) - one.min(0)).max())
    check("read by one description, the control puts a patch 15+ apart", spread >= 15, f"{spread:.0f} of 255")
    check("... and its BT.601 shot is 15+ from the picture", off(one[1], want) >= 15, f"{off(one[1], want):.0f}")

    # ---- the export
    def hold(label: str, path: str, plan_names: list[str], wants: list[np.ndarray] | None = None,
             near: float = NEAR, desc: tuple = SDR, box=(0, 0, 1, 1)) -> None:
        h = header(path)
        check(f"{label}: the header says {desc[1]} {desc[0]}, 8-bit 4:2:0",
              (h.get("color_range"), h.get("color_space"), h.get("color_primaries"), h.get("color_transfer")) == desc
              and h.get("pix_fmt") == "yuv420p", json.dumps(h))
        per = set(said(path))
        check(f"{label}: one description on every frame", per == {desc}, str(sorted(per)))
        for how, as_one in (("frame by frame", None), ("by the header alone", (desc[1], desc[0]))):
            got = shots_of(path, plan_names, as_one, box)
            wanted = wants or [want] * len(plan_names)
            worst = max(off(got[k], wanted[k]) for k in range(len(plan_names)))
            check(f"{label}: every shot is the picture, read {how}", worst <= near,
                  f"worst {worst:.1f} of 255 ({', '.join(f'{n} {off(got[k], wanted[k]):.0f}' for k, n in enumerate(plan_names))})")

    print("\nthe export: five clips, one picture")
    plain = render(timeline(clips, [(n, {}) for n in names]), clips)
    hold("plain", plain.path, names)
    check("no shot is called HDR", not any("HDR" in n for n in plain.notes), str(plain.notes))

    print("\nwith captions (the whole file encoded once more)")
    capped = render(timeline(clips, [(n, {}) for n in names]), clips, captions=True).path
    hold("captions", capped, names)
    for how, as_one in (("frame by frame", None), ("by the header alone", ("bt709", "tv"))):
        fr = decoded(capped, W, H, as_one)
        strip = np.array([fr[k * 60 + 30, 20:80, 200:1700].reshape(-1, 3).mean(0) for k in range(len(names))])
        check(f"captions: the words keep their colour over every shot, read {how}", off(strip, WORDS) <= NEAR,
              f"worst {off(strip, WORDS):.1f} from {WORDS}")

    print("\nunder a look (an identity table: the grade must see the same pixels)")
    g = np.linspace(0, 1, 17, dtype=np.float32)
    grade.write_cube(np.stack(np.meshgrid(g, g, g, indexing="ij"), -1), str(TMP / "identity.cube"))
    look = {"name": "identity", "look": {"lut": str(TMP / "identity.cube")}}
    hold("look", render(timeline(clips, [(n, {}) for n in names]), clips, style=look).path, names)

    print("\na dissolve between unlike clips, a dip, and a gap")
    plan = [("hd601", {"beat": "b1"}), ("hd709full", {"beat": "b2"}), ("sd_unsaid", {"beat": "b2"})]
    items = timeline(clips, plan)
    items.append({"kind": "gap", "n": 9, "key": "gap", "seq_start": 6.0, "seq_end": 7.0})
    joined = render(items, clips, style={"name": "joins", "transitions": {"between": "dissolve", "within": "dip_black",
                                                                          "dur": 0.4}})
    per = set(said(joined.path))
    check("joins: one description on every frame, the gap's too", per == {SDR}, str(sorted(per)))
    fr = decoded(joined.path, W, H)
    mid = patches(fr[60])       # the middle of the dissolve: two readings of one picture, blended
    check("joins: the middle of the dissolve is still the picture", off(mid, want) <= NEAR, f"{off(mid, want):.1f}")
    check("joins: the gap is black", float(fr[195].mean()) < 2, f"{fr[195].mean():.1f}")

    print("\nbackwards, held steady, blurred behind, sped up, held")
    fx = [("hd601", {"reverse": True}), ("sd_unsaid", {"stabilize": 0.5}), ("hd709full", {"backdrop": "blur"}),
          ("hd601", {"freeze": True}), ("hd_unsaid", {"mirror": True, "fill": True})]
    worked = render(timeline(clips, fx), clips)
    per = set(said(worked.path))
    check("fixes: one description on every frame", per == {SDR}, str(sorted(per)))
    got = decoded(worked.path, W, H)
    for k, (name, how) in enumerate(fx):
        p = patches(got[k * 60 + 30])
        w_ = want[::-1] if how.get("mirror") else want
        check(f"fixes: {name} {sorted(how)} is the picture", off(p, w_) <= NEAR, f"{off(p, w_):.1f}")

    # ---- HDR
    hlg = hdr_source("hlg")
    if hlg is None:
        print("\nHDR: not checked (no HEVC encoder here to make an HLG clip)")
    else:
        print("\nan HLG shot among SDR ones")
        mixed = {**clips, "hlg": hlg}
        tone = media.to_sdr(np.array(PATCH, np.uint8)[None], HLG_META)[0].astype(float)
        check("the thumbnails' mapping moves these patches (so the check can tell)", off(tone, want) >= 20,
              f"{off(tone, want):.0f}")
        for label, order in (("SDR first", ["hd709", "hlg", "hd601"]), ("HLG first", ["hlg", "hd709"])):
            for caps in (False, True):
                job = render(timeline(mixed, [(n, {}) for n in order]), mixed, captions=caps)
                hold(f"{label}{', captions' if caps else ''}", job.path, order,
                     wants=[tone if n == "hlg" else want for n in order], near=NEAR_HDR)
                check(f"{label}{', captions' if caps else ''}: the export says one shot was HDR",
                      any("1 shot filmed in HDR" in n for n in job.notes), str(job.notes))
        job = render(timeline(mixed, [("hlg", {"reverse": True}), ("hlg", {"stabilize": 0.5}), ("hd709", {})]), mixed)
        got = shots_of(job.path, ["hlg", "hlg", "hd709"])
        check("an HLG shot backwards is mapped the same", off(got[0], tone) <= NEAR_HDR, f"{off(got[0], tone):.1f}")
        check("an HLG shot held steady is mapped the same", off(got[1], tone) <= NEAR_HDR, f"{off(got[1], tone):.1f}")
        check("... on one description", set(said(job.path)) == {SDR})

        pq = hdr_source("pq")
        if pq is not None:
            both = {**mixed, "pq": pq}
            pq_tone = media.to_sdr(np.array(PATCH, np.uint8)[None], {"transfer": "smpte2084", "primaries": "bt2020"})[0]
            job = render(timeline(both, [("pq", {}), ("hlg", {})]), both)
            got = shots_of(job.path, ["pq", "hlg"])
            check("HLG next to PQ is not one kind of HDR: both are mapped", set(said(job.path)) == {SDR}
                  and off(got[1], tone) <= NEAR_HDR, f"hlg {off(got[1], tone):.1f}")
            check("a PQ shot is mapped as its thumbnail is", off(got[0], pq_tone.astype(float)) <= NEAR_HDR,
                  f"{off(got[0], pq_tone.astype(float)):.1f}")

        print("\nan edit that is all HLG is left as filmed")
        only = {"hlg": hlg}
        job = render(timeline(only, [("hlg", {}), ("hlg", {"stabilize": 0.5})]), only, captions=True)
        hold("all HLG", job.path, ["hlg", "hlg"], desc=HLG)
        check("all HLG: nothing said about HDR", not job.notes, str(job.notes))

    print(f"\n{'all passed' if not failures else f'{len(failures)} failed: ' + '; '.join(failures)}")
    return 1 if failures else 0


def test_export_colour() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
