"""Sound waves on the timeline (iMovie, CapCut and Premiere all draw them):
how loud each shot's own sound, each sound strip, each recorded take and the
music are, moment by moment, laid out in edit time so the timeline can draw
them where they play.

Read from the same decoded copy the mixer plays (`audiomix.decode`), never
the video file again per request: one pass over a file makes its loudness
per `SRC_RATE`-th of a second, cached as a small .npy beside the mixer's
audio, and every request after that only slices it. A shot at 2x shows two
source seconds per second of edit; one played backwards shows them
backwards; a held frame has no sound and gets none.

The numbers are the peak of each slice, 0-255 on a linear scale. The
timeline decides how to draw them (it scales by the shot's volume and draws
a muted one flat)."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from . import audiomix

PER_S = 50       # slices per second of edit time: a frame and a half each at 30 fps
SRC_RATE = 200   # slices per second of source, cached per file
MAX_S = 1800     # a lane longer than this is cut off (half an hour of edit)

DIR = audiomix.AUDIO_CACHE


def of_file(path: str | None) -> np.ndarray | None:
    """Peak level per 1/SRC_RATE s of the file's sound (float32 0..1), or None
    when it has none or can't be read."""
    if not path or not Path(path).is_file():
        return None
    try:
        key = audiomix._file_key(path)
    except OSError:
        return None
    DIR.mkdir(parents=True, exist_ok=True)
    cached = DIR / f"p{key}.npy"
    if cached.exists():
        try:
            return np.load(cached)
        except (OSError, ValueError):
            cached.unlink(missing_ok=True)
    snd = audiomix.decode(path)
    if snd is None or not len(snd):
        return None
    hop = audiomix.SR // SRC_RATE
    n = len(snd) // hop
    out = np.zeros(n, np.float32)
    # a few seconds at a time: the decoded copy is memory-mapped, keep it so
    step = hop * SRC_RATE * 10
    for a in range(0, n * hop, step):
        b = min(n * hop, a + step)
        block = np.abs(np.asarray(snd[a:b], np.float32)).max(axis=1)
        out[a // hop:b // hop] = block.reshape(-1, hop).max(axis=1)
    np.save(cached, out)
    return out


def slice_of(pk: np.ndarray | None, a: float, b: float, n: int, reverse: bool = False) -> list[int]:
    """Source seconds [a, b) of a file's peaks squeezed or stretched into n
    slices of edit time, 0-255. Past the file's end: silence."""
    if n <= 0:
        return []
    if pk is None or b <= a:
        return [0] * n
    edges = a + (b - a) * np.arange(n + 1) / n
    i = np.clip(np.floor(edges * SRC_RATE).astype(int), 0, len(pk))
    out = np.zeros(n, np.float32)
    for k in range(n):
        lo, hi = i[k], max(i[k] + 1, i[k + 1])
        if lo < len(pk):
            out[k] = pk[lo:min(hi, len(pk))].max()
    if reverse:
        out = out[::-1]
    return [int(v) for v in np.clip(np.round(out * 255), 0, 255)]


def _n(seconds: float) -> int:
    return max(1, int(math.ceil(min(seconds, MAX_S) * PER_S)))


def lanes(board: dict | None, items: list[dict], clips: dict, music_path: str | None) -> dict:
    """Every lane's waves in edit time, keyed as the timeline keys them:
    shots by their board key, sound strips and recorded takes by id, the
    music from the start of the edit for as long as the edit runs."""
    files: dict[str, np.ndarray | None] = {}

    def pk(path: str | None) -> np.ndarray | None:
        if not path:
            return None
        if path not in files:
            files[path] = of_file(path)
        return files[path]

    shots = {}
    for it in items:
        if it.get("kind") != "shot":
            continue
        seq = float(it["seq_end"]) - float(it["seq_start"])
        if it.get("freeze"):
            shots[it["key"]] = [0] * _n(seq)
            continue
        path = (clips.get(it.get("clip_id")) or {}).get("path")
        shots[it["key"]] = slice_of(pk(path), float(it["src_start"]), float(it["src_end"]), _n(seq),
                                    reverse=bool(it.get("reverse")))
    snd = (board or {}).get("sound") or {}
    strips = {}
    for x in snd.get("strips") or []:
        path = x.get("path") or ((clips.get(x["shot"].split(":")[0]) or {}).get("path") if x.get("shot") else None)
        dur = (float(x["end"]) - float(x["start"])) / float(x.get("speed") or 1.0)
        strips[x["id"]] = slice_of(pk(path), float(x["start"]), float(x["end"]), _n(dur))
    voice = {}
    if snd.get("voice"):
        from . import mic
        for x in snd["voice"]:
            try:
                path = str(mic.path_of(x["file"]))
            except mic.MicError:
                path = None
            voice[x["id"]] = slice_of(pk(path), float(x.get("skip") or 0.0), float(x.get("skip") or 0.0) + float(x["dur"]), _n(float(x["dur"])))
    total = max([float(it["seq_end"]) for it in items] or [0.0])
    music = None
    if music_path and total > 0:
        start = float(((board or {}).get("music") or {}).get("in") or 0.0)
        music = slice_of(pk(music_path), start, start + total, _n(total))
    return {"per_s": PER_S, "shots": shots, "strips": strips, "voice": voice, "music": music}
