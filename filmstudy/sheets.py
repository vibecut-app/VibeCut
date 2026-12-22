"""Contact sheets: the film's own frames laid out for a person to look at.

The measurements say *that* something happens at a cut; only the frames
show what. A sheet puts the frames either side of a cut in a row, each
labelled with its frame number and time, so a claim like "the push-in
carries on through the cut" can be checked by eye.

This is the one place the film is opened a second time, and only for
pictures (the study's numbers all come from read.load). The sheets are
frames of someone else's film: they are written to the private study
folder and never into the repository.

No drawtext in every ffmpeg build and no imaging library here, so the
labels are drawn from a small bitmap font and the sheet is handed to
ffmpeg as raw pixels to be saved.
"""

from __future__ import annotations

import subprocess

import numpy as np

THUMB_W = 320
PAD = 6
LABEL_H = 14
BG = 18

# 3x5 glyphs, enough for frame numbers, times and short tags
_G = {
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111",
    "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001001001001",
    "8": "111101111101111", "9": "111101111001111", ".": "000000000000010", ":": "000010000010000",
    "-": "000000111000000", "+": "000010111010000", " ": "000000000000000", "s": "000011100001110",
    "f": "011100110100100", "|": "010010010010010", ">": "100010001010100", "<": "001010100010001",
    "x": "000101010101000", "a": "000011101101011", "b": "100110101101110", "c": "000011100100011",
    "d": "001011101101011", "e": "000111111100011", "h": "100110101101101", "i": "010000010010010",
    "l": "110010010010111", "m": "000101111101101", "n": "000110101101101", "o": "000010101101010",
    "p": "000110101110100", "r": "000011100100100", "t": "100111100100011", "u": "000101101101011",
    "w": "000101101111101", "z": "000111001010111", "k": "100101110110101", "g": "000011101011110",
    "y": "000101101011110", "v": "000101101101010", "q": "000011101011001", "j": "001000001101010",
    "#": "101111101111101", "/": "001001010100100", "%": "101001010100101", "=": "000111000111000",
    "(": "010100100100010", ")": "010001001001010", ",": "000000000010100", "_": "000000000000111",
}


def text(img: np.ndarray, x: int, y: int, s: str, colour=(235, 235, 235), scale: int = 2) -> None:
    """Draw s with its top-left at (x, y). Clipped at the edges."""
    for ch in s.lower():
        g = _G.get(ch, _G[" "])
        for r in range(5):
            for c in range(3):
                if g[r * 3 + c] == "1":
                    y0, x0 = y + r * scale, x + c * scale
                    img[max(y0, 0):y0 + scale, max(x0, 0):x0 + scale] = colour
        x += 4 * scale


def grab(path: str, frames: list[int], rate: str, width: int = THUMB_W) -> dict[int, np.ndarray]:
    """The numbered frames of the film at `width` pixels across, in one pass.

    Frame numbers are on the same grid read.load() uses (the fps filter at
    the file's stated rate from its zero), so frame 812 here is frame 812 of
    the study."""
    want = sorted(set(int(f) for f in frames if f >= 0))
    if not want:
        return {}
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height", "-of", "csv=p=0", path], capture_output=True, text=True)
    w, h = (int(x) for x in probe.stdout.strip().split(",")[:2])
    tw = width
    th = max(2, int(round(width * h / w / 2)) * 2)
    out: dict[int, np.ndarray] = {}
    # select's expression has a length limit; go in runs
    for a in range(0, len(want), 80):
        part = want[a:a + 80]
        expr = "+".join(f"eq(n\\,{f})" for f in part)
        p = subprocess.run([
            "ffmpeg", "-v", "error", "-reinit_filter", "0", "-i", path,
            "-vf", f"fps={rate}:start_time=0,select='{expr}',scale={tw}:{th}:flags=area",
            "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
        if p.returncode != 0 and not p.stdout:
            raise RuntimeError(f"ffmpeg failed: {p.stderr.decode()[:300]}")
        stride = tw * th * 3
        got = np.frombuffer(p.stdout[: (len(p.stdout) // stride) * stride], dtype=np.uint8).reshape(-1, th, tw, 3)
        for f, img in zip(part, got):
            out[f] = img
    return out


def save(img: np.ndarray, path: str, quality: int = 4) -> None:
    h, w = img.shape[:2]
    if h % 2 or w % 2:
        img = np.pad(img, ((0, h % 2), (0, w % 2), (0, 0)), constant_values=BG)
        h, w = img.shape[:2]
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                        "-i", "-", "-frames:v", "1", "-q:v", str(quality), path],
                       input=np.ascontiguousarray(img).tobytes(), capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg failed writing {path}: {p.stderr.decode()[:300]}")


def sheet(rows: list[dict], pics: dict[int, np.ndarray], fps: float, title: str = "") -> np.ndarray:
    """rows: [{label, frames: [frame numbers], mark: frame number a cut lands on (optional)}].

    Each row is one line of thumbnails under its label. A red bar is drawn
    before each frame a cut lands on (`mark`: one frame number or several)."""
    if not pics:
        raise ValueError("no pictures")
    th, tw = next(iter(pics.values())).shape[:2]
    cols = max(len(r["frames"]) for r in rows)
    row_h = th + LABEL_H + PAD + (LABEL_H if any(r.get("label") for r in rows) else 0)
    head = LABEL_H + PAD if title else 0
    W = PAD + cols * (tw + PAD)
    H = head + PAD + len(rows) * row_h
    img = np.full((H, W, 3), BG, dtype=np.uint8)
    if title:
        text(img, PAD, PAD // 2, title, (255, 210, 120))
    y = head + PAD
    for r in rows:
        if r.get("label"):
            text(img, PAD, y, r["label"], (150, 200, 255))
            y0 = y + LABEL_H
        else:
            y0 = y
        for k, f in enumerate(r["frames"]):
            x = PAD + k * (tw + PAD)
            pic = pics.get(f)
            if pic is not None:
                img[y0:y0 + th, x:x + tw] = pic
            text(img, x, y0 + th + 2, f"{f} {f / fps:.2f}s")
            marks = r.get("mark")
            marks = marks if isinstance(marks, (set, list, tuple)) else ([] if marks is None else [marks])
            if f in marks and k > 0:
                img[y0:y0 + th, x - PAD + 1:x - 1] = (230, 60, 60)
        y += row_h
    return img


def overview(path: str, rate: str, fps: float, a: int, b: int, step: int, cols: int = 12,
             width: int = 160) -> np.ndarray:
    """Every `step`-th frame of [a, b) in reading order: a look at a stretch."""
    idx = list(range(a, b, step))
    pics = grab(path, idx, rate, width)
    rows = [{"frames": idx[i:i + cols]} for i in range(0, len(idx), cols)]
    return sheet(rows, pics, fps)
