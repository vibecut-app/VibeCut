"""Does the check of the rendered file find what was put there, and nothing else?

A check that fires on a broken file proves nothing; it has to stay quiet on
the same edit exported right. So one small edit is really exported (five
shots, a gap, a dip to black, a still shot, a shot that is black as filmed,
a caption), and that file must come back clean. Then, one fault at a time,
either the file is damaged while the edit stays the same, or the edit is
exported again with one thing wrong, and each fault must be found at its
second with the size that was built in:

  the picture   a black hole, a flash of black at a cut, a stuck picture,
                every cut two frames late, the wrong size, the wrong length
  the sound     a mix past full scale, a file clipped after the mix,
                a dropout, a quieter file, music over a voice, a hole and
                a click at a cut
  the words     a caption past the edge, in the apps' margin, too quick to
                read, two on top of each other
  missing       a caption, the music, a voiceover the edit has and the file lacks

Needs ffmpeg. Takes about two minutes.

    python tests/test_shipcheck.py
"""

from __future__ import annotations

import os
import struct
import subprocess
import sys
import tempfile
import time
import wave
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TMP = Path(tempfile.mkdtemp(prefix="vibecut-shipcheck-"))
os.environ.setdefault("VIBECUT_EXPORTS", str(TMP / "out"))
os.environ.setdefault("VIBECUT_CACHE", str(TMP / "cache"))

from cutgrammar import rendered  # noqa: E402
from web.backend import export, recent, shipcheck  # noqa: E402

FPS, SR = 30, 48000


def ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-nostdin", *args], check=True)


def png(path: Path, w: int, h: int, box: tuple[float, float, float, float]) -> None:
    """A caption stand-in: a white block with a dark edge at `box` (shares
    of the frame), clipped to the frame as a canvas would clip it."""
    img = np.zeros((h, w, 4), np.uint8)
    x0, y0 = int(box[0] * w), int(box[1] * h)
    x1, y1 = min(w, int((box[0] + box[2]) * w)), min(h, int((box[1] + box[3]) * h))
    img[y0:y1, x0:x1] = (20, 20, 20, 255)
    e = max(4, h // 90)
    img[y0 + e:y1 - e, x0 + e:(x1 - e if x1 < w else w)] = (255, 255, 255, 255)
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 1)) + chunk(b"IEND", b""))


def write_wav(path: Path, x: np.ndarray) -> None:
    x = np.atleast_2d(x.T).T if x.ndim == 1 else x
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def sound_of(path: str) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-vn", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<f4").reshape(-1, 2).copy()


def with_picture(src: str, name: str, vf: str, frames: int | None = None, complex_: bool = False) -> str:
    """The same file with its picture damaged; the sound untouched."""
    out = str(TMP / f"{name}.mp4")
    ff("-i", src, *(["-filter_complex", vf, "-map", "[v]", "-map", "0:a"] if complex_ else ["-vf", vf]),
       *(["-frames:v", str(frames)] if frames else []), "-fps_mode", "passthrough",
       "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "copy", out)
    return out


def with_sound(src: str, name: str, x: np.ndarray) -> str:
    """The same file with its sound replaced; the picture untouched."""
    w = TMP / f"{name}.wav"
    write_wav(w, x)
    out = str(TMP / f"{name}.mp4")
    ff("-i", src, "-i", str(w), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", out)
    return out


def run(job, schedule) -> None:
    export.start(job, schedule)
    while job.stage not in ("done", "error"):
        time.sleep(0.1)
    if job.stage != "done":
        raise RuntimeError(job.error)


def main() -> int:
    failures: list[str] = []

    def check(name: str, cond: bool, got: str) -> None:
        print(f"  {'PASS' if cond else 'FAIL'}  {name}: {got}")
        if not cond:
            failures.append(name)

    def of(rep: dict, key: str) -> list[dict]:
        return [n for n in rep["notes"] if n["check"] == key]

    def said(rep: dict) -> str:
        return "; ".join(f"{n['at']} {n['check']}={n['value']}{n['unit'] and ' ' + n['unit']}" for n in rep["notes"]) or "nothing"

    # ---- footage: three that move and look different, one still, one black
    a, b, c, d = (TMP / f"{x}.mp4" for x in "abcd")
    ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=8", "-f", "lavfi", "-i", "sine=f=440:d=8", "-af", "volume=3",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(a))
    ff("-f", "lavfi", "-i", "mandelbrot=s=640x360:r=30", "-f", "lavfi", "-i", "sine=f=660:d=6", "-af", "volume=3", "-t", "6",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(b))
    ff("-f", "lavfi", "-i", "color=c=0x30a050:s=640x360:r=30:d=4", "-f", "lavfi", "-i", "sine=f=330:d=4", "-af", "volume=3",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(c))
    ff("-f", "lavfi", "-i", "color=c=black:s=640x360:r=30:d=4", "-f", "lavfi", "-i", "sine=f=220:d=4", "-af", "volume=3",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(d))
    clips = {k: {"id": k, "path": str(p), "width": 640, "height": 360, "duration": dur, "fps": 30}
             for k, p, dur in (("a", a, 8.0), ("b", b, 6.0), ("c", c, 4.0), ("d", d, 4.0))}

    def edit(**over) -> list[dict]:
        """a | b || dip || c (still) | a | gap | d (black as filmed): 9 s, 270 frames."""
        rows = [("a:0", "a", 2.0, 4.0, "p1"), ("b:0", "b", 1.0, 3.0, "p1"), ("c:0", "c", 0.5, 2.0, "p2"),
                ("a:1", "a", 5.0, 6.5, "p2"), (None, None, 0, 0.5, "p2"), ("d:0", "d", 1.0, 2.5, "p2")]
        items, t, n = [], 0.0, 0
        for key, cid, s, e, beat in rows:
            if cid:
                n += 1
            it = {"key": key or "gap", "kind": "shot" if cid else "gap", "clip_id": cid, "src_start": s, "src_end": e,
                  "seq_start": t, "seq_end": t + (e - s), "n": n if cid else None, "beat_id": beat}
            it.update(over.get(key or "gap", {}))
            items.append(it)
            t += e - s
        return items

    style = {"name": "test", "transitions": {"between": "dip_black", "within": "cut", "dur": 0.4}}
    CAP = (0.3, 0.72, 0.4, 0.1)
    cap = {"id": "c1", "what": "words", "kind": "caption", "text": "walk to class", "start": 0.5, "end": 3.5, "box": list(CAP)}
    SAFE = {"l": 0.07, "r": 0.07, "t": 0.08, "b": 0.09}

    # ---- the edit, exported right ------------------------------------------
    print("\nThe same edit, exported right")
    job = export.create(edit(), clips, "Ship check", None, style=style)
    W, H = job.size["w"], job.size["h"]
    png(TMP / "cap.png", W, H, CAP)
    export.save_frame(job, 0, (TMP / "cap.png").read_bytes())
    shipcheck.expect(job, [cap], {}, SAFE)
    t0 = time.time()
    run(job, [{"frame": 0, "start": 0.5, "end": 3.5}])
    clean = job.path
    t1 = time.time()
    rep = shipcheck.check(job)
    took = time.time() - t1
    check("nothing is reported on the clean file", not rep["notes"], said(rep))
    check("the picture, the sound and the words were all really checked",
          {"frame_size", "length", "black", "frozen", "repeat", "cut_frame", "clipping", "silence", "loudness", "join_sound",
           "missing_words", "words_frame", "words_read"} <= {x["key"] for x in rep["checked"]},
          ", ".join(x["key"] for x in rep["checked"]))
    check("a still shot and a shot that is black as filmed are the clip's own, said so",
          any("clip's own" in x["label"] for x in rep["checked"]), next((x["label"] for x in rep["checked"] if x["key"] == "black"), ""))
    check("no repair is offered for a clean file", not rep["repair"]["can"], str(rep["repair"]))
    check("the check costs a fraction of the export", took < max(3.0, (t1 - t0)), f"export {t1 - t0:.1f} s, check {took:.1f} s")
    print("    " + " · ".join(x["label"] for x in rep["checked"]))
    if rep["unchecked"]:
        print("    not checked: " + " · ".join(x["label"] for x in rep["unchecked"]))

    # the first real export this check was run on had a cut one frame early: a
    # shot whose trim starts between two frames of its clip was rendered a
    # frame short (export._seek). The same kind of edit must now be clean.
    rows = [("a", 1.24, 2.74), ("b", 56 / 30, 56 / 30 + 1.5), ("a", 4.01, 5.51), ("b", 38 / 30 + 2, 38 / 30 + 3.5)]
    grid, t = [], 0.0
    for k, (cid, s0, e0) in enumerate(rows):
        grid.append({"key": f"{cid}:g{k}", "kind": "shot", "clip_id": cid, "src_start": s0, "src_end": e0,
                     "seq_start": t, "seq_end": t + 1.5, "n": k + 1, "beat_id": "p1"})
        t += 1.5
    gj = export.create(grid, clips, "Ship check off grid", None)
    run(gj, [])
    rep = shipcheck.check(gj)
    check("shots trimmed between two frames of their clip: every cut on its frame, the length exact",
          not rep["notes"] and rep["measured"]["frames"] == 180 and {"cut_frame", "length"} <= {x["key"] for x in rep["checked"]},
          said(rep) + f" | {rep['measured']['frames']} frames")

    # the same seconds of one clip shown twice (a teaser glimpse) are the edit's own
    twice = [{"key": "a:t", "kind": "shot", "clip_id": "a", "src_start": 2.0, "src_end": 3.5, "seq_start": 0.0, "seq_end": 1.5,
              "n": 1, "beat_id": "p1"},
             {"key": "b:t", "kind": "shot", "clip_id": "b", "src_start": 1.0, "src_end": 2.5, "seq_start": 1.5, "seq_end": 3.0,
              "n": 2, "beat_id": "p1"},
             {"key": "a:u", "kind": "shot", "clip_id": "a", "src_start": 2.0, "src_end": 3.5, "seq_start": 3.0, "seq_end": 4.5,
              "n": 3, "beat_id": "p1"}]
    tj = export.create(twice, clips, "Ship check twice", None)
    run(tj, [])
    rep = shipcheck.check(tj)
    check("the same seconds of one clip shown twice by the edit are not the file's fault", not of(rep, "repeat"), said(rep))

    # a night shot: a bright spot, a dim stretch, the rest black (65% of it dark).
    # Graded darker it is still the clip's own night; painted black it is not
    # (cycle 8: 1 s of black over a night shot was excused as the clip's own).
    e = TMP / "e.mp4"
    ff("-f", "lavfi", "-i", "color=c=black:s=640x360:r=30:d=4", "-f", "lavfi", "-i", "sine=f=250:d=4", "-af", "volume=3",
       "-vf", "drawbox=x=0:y=0:w=64:h=360:c=white:t=fill,drawbox=x=64:y=0:w=160:h=360:c=0x3c3c3c:t=fill",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(e))
    clips["e"] = {"id": "e", "path": str(e), "width": 640, "height": 360, "duration": 4.0, "fps": 30}
    night = [{"key": "a:n", "kind": "shot", "clip_id": "a", "src_start": 1.0, "src_end": 2.5, "seq_start": 0.0, "seq_end": 1.5,
              "n": 1, "beat_id": "p1"},
             {"key": "e:n", "kind": "shot", "clip_id": "e", "src_start": 0.5, "src_end": 3.0, "seq_start": 1.5, "seq_end": 4.0,
              "n": 2, "beat_id": "p1"}]
    nj = export.create(night, clips, "Ship check night", None)
    run(nj, [])
    graded = with_picture(nj.path, "night-graded", "lutyuv=y=val*0.3:enable='gte(n,45)'")
    rep = shipcheck.check(nj, graded)
    check("a night shot graded much darker is its own night, not a black hole", not of(rep, "black"), said(rep))
    painted = with_picture(nj.path, "night-painted", "drawbox=c=black:t=fill:enable='between(n,75,104)'")
    rep = shipcheck.check(nj, painted)
    n = of(rep, "black")
    check("...but 1 s painted black over it is found", len(n) == 1 and abs(n[0]["t"] - 2.5) < 0.04, said(rep))

    # ---- the picture --------------------------------------------------------
    print("\nThe picture: the file damaged, the edit the same")
    f = with_picture(clean, "hole", "drawbox=c=black:t=fill:enable='between(n,30,44)'")
    rep = shipcheck.check(job, f)
    n = of(rep, "black")
    check("a black hole of 15 frames at 1.0 s is found, with its length", len(n) == 1 and abs(n[0]["t"] - 1.0) < 0.04
          and abs(n[0]["value"] - 0.5) < 0.04 and n[0]["verdict"] == "bad", said(rep))
    check("...and it is the file's fault, so exporting again is offered", bool(n) and n[0]["whose"] == "file" and rep["repair"]["can"],
          f"{n[0]['whose'] if n else None}, repair {rep['repair']['can']}")
    check("...and nothing else is reported", len(rep["notes"]) == 1, said(rep))
    print("    " + " ".join(n[0]["lines"]) if n else "")

    f = with_picture(clean, "flash", "drawbox=c=black:t=fill:enable='between(n,60,61)'")
    rep = shipcheck.check(job, f)
    n = of(rep, "black")
    check("two black frames at the cut at 2.0 s read as a flash of black at that cut",
          len(n) == 1 and abs(n[0]["t"] - 2.0) < 0.04 and abs(n[0]["value"] - 2 / 30) < 0.01 and "flash" in n[0]["title"].lower()
          and "cut" in n[0]["lines"][0], said(rep) + (" | " + n[0]["lines"][0] if n else ""))
    check("...and the cut itself is not also blamed", not of(rep, "cut_frame"), said(rep))

    f = with_picture(clean, "stuck", "[0:v]split[m][s];[s]trim=start_frame=75:end_frame=76,loop=loop=-1:size=1:start=0,"
                     "setpts=N/30/TB[fr];[m][fr]overlay=enable='between(n,76,90)':eof_action=pass[v]", frames=270, complex_=True)
    rep = shipcheck.check(job, f)
    n = of(rep, "frozen")
    check("a picture stuck for 15 frames at 2.5 s is found, with its length", len(n) == 1 and abs(n[0]["t"] - 76 / 30) < 0.04
          and abs(n[0]["value"] - 0.5) < 0.04, said(rep))
    check("...while the still shot beside it (still in the clip too) is not", len(rep["notes"]) == 1, said(rep))

    f = with_picture(clean, "repeat", "[0:v]split[m][c];[c]trim=start_frame=10:end_frame=40,setpts=PTS-STARTPTS+70/30/TB[r];"
                     "[m][r]overlay=enable='between(n,70,99)'[v]", frames=270, complex_=True)
    rep = shipcheck.check(job, f)
    n = of(rep, "repeat")
    check("a second of the first shot pasted over the second shot (another clip) is found there", len(n) == 1
          and abs(n[0]["t"] - 70 / 30) < 0.15 and abs(n[0]["value"] - 1.0) < 0.15, said(rep))

    # the same clip twice in the edit (a:0 and a:1): a stretch of the first
    # pasted over the second is still the file's fault, since the edit takes
    # other seconds of that clip there (cycle 37: taken as the edit's own)
    f = with_picture(clean, "repeat-same", "[0:v]split[m][c];[c]trim=start_frame=10:end_frame=40,setpts=PTS-STARTPTS+170/30/TB[r];"
                     "[m][r]overlay=enable='between(n,170,199)'[v]", frames=270, complex_=True)
    rep = shipcheck.check(job, f)
    n = of(rep, "repeat")
    check("a second of a clip pasted over a later shot of the same clip, other seconds, is found there", len(n) == 1
          and abs(n[0]["t"] - 170 / 30) < 0.15 and "other seconds" in n[0]["lines"][0], said(rep))

    f = with_picture(clean, "late", "tpad=start_mode=clone:start=2,trim=end_frame=270,setpts=N/30/TB")
    rep = shipcheck.check(job, f)
    n = of(rep, "cut_frame")
    check("every plain cut two frames late is found, as two frames", len(n) >= 2 and all(x["value"] == 2 for x in n)
          and abs(n[0]["t"] - 2.0) < 0.04, said(rep))

    f = with_picture(clean, "small", "scale=1280:720")
    rep = shipcheck.check(job, f)
    n = of(rep, "frame_size")
    check("the wrong size is found, with both sizes said", len(n) == 1 and "1280×720" in n[0]["lines"][0]
          and "1920×1080" in n[0]["lines"][0] and len(rep["notes"]) == 1, said(rep) + (" | " + n[0]["lines"][0] if n else ""))
    f = with_picture(clean, "tall", "scale=608:1080,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1")
    n = of(shipcheck.check(job, f), "frame_size")
    check("a file the other way up is said to play on its side", len(n) == 1 and "on its side" in n[0]["lines"][0],
          n[0]["lines"][0] if n else "nothing")

    f = str(TMP / "short.mp4")
    ff("-i", clean, "-frames:v", "258", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-c:a", "copy", "-t", "8.6", f)
    rep = shipcheck.check(job, f)
    n = of(rep, "length")
    check("twelve frames missing from the end are found, counted", len(n) == 1 and n[0]["value"] == -12, said(rep))

    # ---- the sound ----------------------------------------------------------
    print("\nThe sound")
    x = sound_of(clean)
    y = x.copy()
    y[int(1.0 * SR):int(1.5 * SR)] = 0
    rep = shipcheck.check(job, with_sound(clean, "dropout", y))
    n = of(rep, "silence")
    check("half a second of silence at 1.0 s, where the mix has sound, is found", len(n) == 1 and abs(n[0]["t"] - 1.0) < 0.05
          and abs(n[0]["value"] - 0.5) < 0.06 and n[0]["whose"] == "file", said(rep))
    check("...while the gap's own silence and the dip's are not", len(of(rep, "silence")) == 1 and len(rep["notes"]) == 1, said(rep))

    rep = shipcheck.check(job, with_sound(clean, "quiet", x * 10 ** (-6 / 20)))
    n = of(rep, "loudness")
    check("a file 6 dB quieter than the mix that went into it is found, as 6", len(n) == 1 and abs(n[0]["value"] + 6.0) < 0.5, said(rep))

    y = x.copy()
    i, j = int(1.0 * SR), int(1.4 * SR)
    y[i:j] = np.clip(y[i:j] * 6, -1, 1)
    rep = shipcheck.check(job, with_sound(clean, "clipped", y))
    n = of(rep, "clipping")
    check("sound cut off flat for 0.4 s at 1.0 s is found in the file itself", len(n) == 1 and abs(n[0]["t"] - 1.0) < 0.05
          and n[0]["value"] > shipcheck.CLIP_MANY and "400 ms" in n[0]["lines"][0], said(rep) + (" | " + n[0]["lines"][0] if n else ""))

    cut = 2.0   # a | b, a plain cut with sound on both sides
    y = x.copy()
    y[int((cut - 0.04) * SR):int((cut + 0.04) * SR)] = 0
    rep = shipcheck.check(job, with_sound(clean, "hole_at_cut", y))
    n = of(rep, "join_sound")
    check("an 80 ms hole at the cut at 2.0 s is found, as about 80 ms", len(n) == 1 and abs(n[0]["t"] - cut) < 0.02
          and 60 <= n[0]["value"] <= 100 and "hole" in n[0]["title"].lower(), said(rep))

    y = x.copy()
    k = int(cut * SR)
    tail = np.exp(-np.arange(len(y) - k) / (0.002 * SR))[:, None]
    y[k:] += 0.3 * tail
    rep = shipcheck.check(job, with_sound(clean, "click_at_cut", y))
    n = of(rep, "join_sound")
    check("a 0.3 step at the cut is found as a click of about that size", len(n) == 1 and "click" in n[0]["title"].lower()
          and 0.15 <= n[0]["value"] <= 0.4, said(rep))

    # a mix that runs past full scale: the same edit, one shot turned up
    hot = export.create(edit(**{"b:0": {"gain": 6.0}}), clips, "Ship check hot", None, style=style)
    export.save_frame(hot, 0, (TMP / "cap.png").read_bytes())
    shipcheck.expect(hot, [cap], {}, SAFE)
    run(hot, [{"frame": 0, "start": 0.5, "end": 3.5}])
    rep = shipcheck.check(hot)
    n = of(rep, "clipping")
    amp = float(np.abs(sound_of(str(b))[SR:3 * SR]).max())
    built = 20 * np.log10(amp * 6.0)
    check(f"a shot turned up until the mix is {built:.1f} dB past full scale is found, by that much",
          len(n) == 1 and abs(n[0]["value"] - built) < 0.3 and abs(n[0]["t"] - 2.0) < 0.05 and n[0]["whose"] == "edit",
          said(rep) + (" | " + n[0]["lines"][0] if n else ""))
    check("...as the edit's doing: it says what helps and offers no re-export", bool(n) and bool(n[0]["helps"]) and not rep["repair"]["can"],
          f"{n[0]['helps'] if n else None}")

    # music under a voice: the same edit twice, the music 15 dB louder the second time
    t = np.arange(12 * SR) / SR
    song = 0.4 * np.sin(2 * np.pi * 110 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 2 * t))
    write_wav(TMP / "song.wav", song)
    voice = 0.25 * np.sin(2 * np.pi * 300 * t[:3 * SR]) * (np.sin(2 * np.pi * 3 * t[:3 * SR]) > -0.5)
    write_wav(TMP / "voice.wav", voice)
    strip = {"clip_id": None, "src": [0.0, 3.0], "at": 5.0, "speed": 1.0, "gain": 1.0, "fades": (0.0, 0.0),
             "path": str(TMP / "voice.wav"), "duck": 0.35}
    margins = []
    for gain in (0.35, 0.35 * 10 ** (15 / 20)):
        mj = export.create(edit(**{k: {"mute": True} for k in ("a:0", "b:0", "c:0", "a:1", "d:0")}), clips, "Ship check voice",
                           str(TMP / "song.wav"), style=style, mix={"gain": gain, "in": 0.0}, sound={"strips": [strip], "off": [], "voice": []})
        run(mj, [])
        rep = shipcheck.check(mj)
        talk = mj.ship["talk"]
        margins.append(talk[0]["voice_db"] - talk[0]["music_db"] if talk else None)
        n = of(rep, "music_over_voice")
        if gain == 0.35:
            check("music ducked under a voice is fine", not n and any(x["key"] == "music_over_voice" for x in rep["checked"]), said(rep))
            check("...and the voiceover and the music are found in the mix",
                  {"missing_music", "missing_sound"} <= {x["key"] for x in rep["checked"]}, ", ".join(x["key"] for x in rep["checked"]))
        else:
            check("the same music 15 dB louder is found drowning the voice, at the voice", len(n) == 1 and abs(n[0]["t"] - 5.0) < 0.05
                  and n[0]["whose"] == "edit", said(rep) + (" | " + n[0]["lines"][0] if n else ""))
    check("...and the margin moved by the 15 dB that was built in", None not in margins and abs((margins[0] - margins[1]) - 15.0) < 0.5,
          f"{margins[0]:.1f} dB → {margins[1]:.1f} dB")

    # ---- the words ----------------------------------------------------------
    print("\nThe words")
    OFF = (0.8, 0.72, 0.4, 0.1)        # half of it past the right edge
    wj = export.create(edit(), clips, "Ship check words", None, style=style)
    png(TMP / "off.png", W, H, OFF)
    export.save_frame(wj, 0, (TMP / "off.png").read_bytes())
    shipcheck.expect(wj, [{**cap, "box": list(OFF)}], {}, SAFE)
    run(wj, [{"frame": 0, "start": 0.5, "end": 3.5}])
    rep = shipcheck.check(wj)
    n = of(rep, "words_frame")
    check("a caption drawn half past the right edge is found, as half", len(n) == 1 and abs(n[0]["value"] - 0.5) < 0.02
          and "right" in n[0]["lines"][0] and n[0]["verdict"] == "bad" and n[0]["whose"] == "edit", said(rep))
    check("...and what is left of it is still found in the file (no second note)", len(rep["notes"]) == 1, said(rep))
    check("...and no re-export is offered: the edit put it there", not rep["repair"]["can"], str(rep["repair"]["can"]))

    # the rest are the edit's own plan held against the same clean file
    def planned(drawn: list[dict]) -> dict:
        shipcheck.expect(job, drawn, {}, SAFE)
        try:
            return shipcheck.check(job)
        finally:
            shipcheck.expect(job, [cap], {}, SAFE)

    rep = planned([{**cap, "box": [0.3, 0.89, 0.4, 0.08]}])
    n = of(rep, "words_safe")
    check("a caption 6% into the bottom margin is found, as 6%", len(n) == 1 and abs(n[0]["value"] - 0.06) < 0.005
          and n[0]["verdict"] == "warn", said(rep))
    rep = planned([{**cap, "text": "we walked all the way across campus before the first class even started", "start": 3.0, "end": 3.5}])
    n = of(rep, "words_read")
    check("a long line on screen for half a second is found too quick to read", len(n) == 1 and n[0]["value"] < 0.6
          and "0.5 s" in n[0]["lines"][0], said(rep) + (" | " + n[0]["lines"][0] if n else ""))
    rep = planned([cap, {**cap, "id": "c2", "text": "second line", "box": [0.5, 0.72, 0.4, 0.1], "start": 1.0, "end": 2.0}])
    n = of(rep, "words_overlap")
    check("two captions sharing half their space for a second are found, as half", len(n) == 1 and abs(n[0]["value"] - 0.5) < 0.02
          and abs(n[0]["t"] - 1.0) < 0.01, said(rep))

    # a graphic put on at the very end lasts a frame: the edit's to change, not the file's to export again
    art = {"id": "g1", "what": "art", "kind": "asset", "name": "Marker arrow", "text": "", "box": None}
    last = {**art, "start": 9.0 - 1 / 30, "end": 9.0}
    tail = export.create(edit(), clips, "Ship check tail", None, style=style)
    export.save_frame(tail, 0, (TMP / "cap.png").read_bytes())
    shipcheck.expect(tail, [cap, last], {}, SAFE)
    run(tail, [{"frame": 0, "start": 0.5, "end": 3.5}])
    rep = shipcheck.check(tail)
    n = of(rep, "words_brief")
    check("a graphic one frame before the end is named, and said to be too close to the end",
          len(n) == 1 and "“Marker arrow”" in n[0]["title"] and "close to the end" in n[0]["title"]
          and "1 frame after" in n[0]["lines"][0] and abs(n[0]["value"] - 1 / 30) < 0.002, said(rep) + (" | " + n[0]["title"] if n else ""))
    check("...and exporting again isn't offered for it", not rep["repair"]["can"] and not of(rep, "missing_words")
          and n and n[0]["whose"] == "edit", str(rep["repair"]))
    check("...while the caption beside it is still counted as found", any(x["key"] == "missing_words" and x["label"].startswith("1 of the 2")
          for x in rep["checked"]), ", ".join(x["label"] for x in rep["checked"] if x["key"] == "missing_words"))
    shipcheck.expect(tail, [cap, {**art, "start": 7.0, "end": 9.0}], {}, SAFE)
    tail.ship["looks"] = shipcheck._looks(tail)[0]
    rep = shipcheck.check(tail)
    n = of(rep, "missing_words")
    check("the same graphic given two seconds and not drawn is the file's fault, by its name", len(n) == 1 and not of(rep, "words_brief")
          and n[0]["title"] == "The graphic “Marker arrow” isn't in the file" and rep["repair"]["can"], said(rep) + (" | " + n[0]["title"] if n else ""))
    shipcheck.expect(tail, [cap, {**art, "start": 5.0, "end": 5.1}], {}, SAFE)
    tail.ship["looks"] = shipcheck._looks(tail)[0]
    n = of(shipcheck.check(tail), "words_brief")
    check("three frames in the middle is too brief, not too close to the end", len(n) == 1 and "too briefly" in n[0]["title"]
          and "3 frames" in n[0]["lines"][0], n[0]["title"] if n else "nothing")

    # ---- missing ------------------------------------------------------------
    print("\nWhat the edit has and the file lacks")
    bare = export.create(edit(), clips, "Ship check bare", None, style=style)
    run(bare, [])
    rep = shipcheck.check(job, bare.path)      # the edit with a caption, a file without it
    n = of(rep, "missing_words")
    check("a caption the edit has and the file lacks is found, by its words", len(n) == 1 and "walk to class" in n[0]["title"]
          and n[0]["whose"] == "file" and rep["repair"]["can"], said(rep) + (" | " + n[0]["title"] if n else ""))
    (TMP / "broken.wav").write_bytes(b"not a sound file")
    (TMP / "take.wav").write_bytes(b"not a sound file either")
    gone = {**strip, "path": str(TMP / "take.wav")}
    xj = export.create(edit(), clips, "Ship check gone", str(TMP / "broken.wav"), style=style, mix={"gain": 0.35, "in": 0.0},
                       sound={"strips": [gone], "off": [], "voice": []})
    shipcheck.expect(xj, [{**cap, "id": "c9", "text": "never drawn", "start": 6.0, "end": 7.0, "box": [0.1, 0.1, 0.2, 0.1]}], {}, SAFE)
    run(xj, [])
    rep = shipcheck.check(xj)
    check("music that never reached the mix is found", len(of(rep, "missing_music")) == 1, said(rep))
    n = of(rep, "missing_sound")
    check("a voiceover whose file can't be read is found, at its place", len(n) == 1 and abs(n[0]["t"] - 5.0) < 0.01 and "take.wav" in n[0]["lines"][0], said(rep))
    n = of(rep, "missing_words")
    check("a caption no frame was drawn for is found, at its time", len(n) == 1 and "never drawn" in n[0]["title"] and abs(n[0]["t"] - 6.0) < 0.01, said(rep))

    # ---- what can't be checked is said, never passed -------------------------
    print("\nNot checked is said")
    old = recent.revive({"job": "old", "path": clean, "size": {"w": W, "h": H}, "seconds": 9.0, "overlays": 1}, [], clips)
    rep = shipcheck.check(old)
    keys = {x["key"] for x in rep["unchecked"]}
    check("an export from an earlier sitting lists what needs the plan as not checked",
          {"frozen", "cut_frame", "silence", "join_sound", "words"} <= keys, ", ".join(sorted(keys)))
    n = of(rep, "black")
    check("...and its black frames are a question, not a verdict", bool(n) and all(x["verdict"] == "warn" and x["whose"] == "unknown" for x in n)
          and not rep["repair"]["can"], said(rep))
    check("...while size and length are still checked from the file", {"frame_size", "length"} <= {x["key"] for x in rep["checked"]},
          ", ".join(x["key"] for x in rep["checked"]))

    # ---- the measures on their own (cutgrammar/rendered.py) ------------------
    print("\nThe reader")
    r = rendered.read(clean, {0})
    check("the file is read once into small arrays", r.n == 270 and r.grid.shape == (270, 18, 32) and r.kept[0].shape == (180, 320, 3)
          and r.rms is not None and abs(len(r.rms) - 900) <= 2, f"{r.n} frames, grid {r.grid.shape}, {len(r.rms)} sound windows")

    # ---- the record and the second look --------------------------------------
    print("\nThe record")
    c1 = shipcheck.Check(job="x")
    c1.report = shipcheck.check(job, str(TMP / "hole.mp4"))
    ev = shipcheck.event(job, c1, 0)
    check("a check is a ship_check event with each note's number", ev["kind"] == "ship_check" and ev["repair"]
          and ev["notes"] and ev["notes"][0]["check"] == "black" and ev["notes"][0]["value"] == c1.report["notes"][0]["value"],
          str({k: ev[k] for k in ("verdict", "notes", "repair")}))
    again = shipcheck._again(c1.report, shipcheck.check(job))
    check("exported again and clean: said as fixed", again["fixed"] and "doesn't have" in again["line"], again["line"])
    again = shipcheck._again(c1.report, c1.report)
    check("exported again and still there: said, with nothing changed", not again["fixed"] and "nothing in your edit" in again["line"], again["line"])

    print(f"\n{'ALL PASS' if not failures else str(len(failures)) + ' FAILED: ' + ', '.join(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
