"""Apple's on-device readers, for the two things numpy can't say.

What is this sound (a train, a crowd, the score)? Where does the eye go in
this frame? Both come from the Mac's own frameworks through two small
Swift helpers (hear/filmsound.swift, hear/filmeye.swift). Nothing leaves
the machine. Elsewhere, or if a helper won't build, the study carries on
and marks those readings as not made -- never as empty.

These are a different kind of evidence from the measurements: a model's
opinion, with its own mistakes (it hears a "zipper" in a guitar), so they
are stored under their own names and never folded into a measured number.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

SRC = Path(__file__).parent / "hear"


def _bin_dir() -> Path:
    d = Path(os.environ.get("VIBECUT_STUDY_BIN") or Path(tempfile.gettempdir()) / "vibecut-filmstudy-bin")
    d.mkdir(parents=True, exist_ok=True)
    return d


def build(name: str) -> Path | None:
    """The helper's binary, compiled on first use. None when it can't be."""
    if sys.platform != "darwin" or not shutil.which("swiftc"):
        return None
    src = SRC / f"{name}.swift"
    target = _bin_dir() / f"{name}-{hashlib.sha1(src.read_bytes()).hexdigest()[:10]}"
    if not target.exists():
        p = subprocess.run(["swiftc", "-O", str(src), "-o", str(target) + ".tmp"], capture_output=True, text=True)
        if p.returncode != 0:
            print(f"[filmstudy] {name} didn't build: {p.stderr[-300:]}")
            return None
        os.replace(str(target) + ".tmp", target)
    return target


def sounds(path: str) -> list[dict] | None:
    """[{t, d, top: [{name, p}]}] for about every half second, or None."""
    exe = build("filmsound")
    if exe is None:
        return None
    with tempfile.TemporaryDirectory() as d:
        wav = os.path.join(d, "a.wav")
        p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar", "16000", wav],
                           capture_output=True)
        if p.returncode or not os.path.exists(wav):
            return None
        p = subprocess.run([str(exe), wav], capture_output=True, text=True)
    try:
        r = json.loads(p.stdout.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        return None
    return r.get("windows") or None


def _bmp(img: np.ndarray, path: str) -> None:
    """An uncompressed 24-bit BMP: the simplest picture file ImageIO reads."""
    h, w = img.shape[:2]
    pad = (4 - (w * 3) % 4) % 4
    rows = img[::-1, :, ::-1]                       # bottom-up, BGR
    body = b"".join(r.tobytes() + b"\x00" * pad for r in rows)
    head = struct.pack("<2sIHHI", b"BM", 54 + len(body), 0, 0, 54)
    info = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 24, 0, len(body), 2835, 2835, 0, 0)
    with open(path, "wb") as f:
        f.write(head + info + body)


def eyes(pics: dict[int, np.ndarray]) -> dict[int, dict] | None:
    """Where attention sits in each picture: {frame: {x, y, spread, peak, boxes}}."""
    exe = build("filmeye")
    if exe is None or not pics:
        return None
    out: dict[int, dict] = {}
    keys = sorted(pics)
    with tempfile.TemporaryDirectory() as d:
        for a in range(0, len(keys), 200):
            part = keys[a:a + 200]
            paths = []
            for f in part:
                p = os.path.join(d, f"{f}.bmp")
                _bmp(pics[f], p)
                paths.append(p)
            r = subprocess.run([str(exe), *paths], capture_output=True, text=True)
            for line in r.stdout.splitlines():
                try:
                    o = json.loads(line)
                except json.JSONDecodeError:
                    continue
                f = int(Path(o["path"]).stem)
                if o.get("x") is not None:
                    out[f] = {k: o[k] for k in ("x", "y", "spread", "peak", "boxes")}
            for p in paths:
                os.remove(p)
    return out


def named(windows: list[dict] | None, a: float, b: float, top: int = 3) -> list[dict]:
    """What the classifier heard between a and b seconds: the names with the
    highest mean confidence over the windows centred there."""
    if not windows:
        return []
    acc: dict[str, list[float]] = {}
    n = 0
    for w in windows:
        c = w["t"] + w["d"] / 2
        if a <= c < b:
            n += 1
            for h in w["top"]:
                acc.setdefault(h["name"], []).append(h["p"])
    if not n:
        return []
    rows = sorted(((sum(v) / n, k) for k, v in acc.items()), reverse=True)[:top]
    return [{"name": k, "p": round(p, 2)} for p, k in rows]


def music_share(windows: list[dict] | None, a: float, b: float) -> float | None:
    """Mean confidence that music is playing between a and b, or None."""
    if not windows:
        return None
    vals = []
    for w in windows:
        c = w["t"] + w["d"] / 2
        if a <= c < b:
            vals.append(max([h["p"] for h in w["top"] if h["name"] == "music"], default=0.0))
    return round(sum(vals) / len(vals), 3) if vals else None
