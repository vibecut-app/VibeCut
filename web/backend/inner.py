"""Cuts already inside a clip.

Some clips arrive edited: a screen recording of a reel, a montage saved from
another app, a Live Photo exported from a slideshow. The index reads about
one frame a second (media.load_index), so it sees one shot where the file
holds several, and a window laid across them brings the old cuts along: a
0.2-0.5 s flash of another picture in the middle of what should be one held
shot. The montage's own cuts in the middle of a window are its rhythm and
stay (cycle 11: keeping every window inside one piece scored lower on both
judges, a 0.8 s piece in place of the montage's run); the tell is a sliver
of a piece at either end of the window, so the ends move onto the clip's
own cuts.

The hard-cut detector (cutgrammar.shots.detect over media.load) runs once
per clip at full frame rate and 48x27, cached as inner_cuts.json beside the
index, with the frame-rate motion of the same read (`reading`), which
describe.from_board reads a plan with. Only hard cuts: the critic's reader also calls dissolves and jump
cuts, but a phone's exposure settling or a slow zoom reads as those too
(tests/test_inner_cuts.py), and they would chop real footage.

Off by default (VIBECUT_INNER=1 turns it on): see enabled().
"""

from __future__ import annotations

import json
import os

from . import indexer

VERSION = 4       # 3: the frame-rate motion rides with the cuts (cycle 18); 4: the frames kept (cycle 19)
EDGE_S = 0.08     # a piece starts this far after a cut: the cut frame itself can blend [prior]


def enabled() -> bool:
    # off by default: on the London benchmark both judges scored the montage's
    # run with its slivers higher (cycle 11, 2.85 vs 1.83); on to try it
    return os.environ.get("VIBECUT_INNER", "0") == "1"


SHORT = 32       # the kept frames' short side: a wide window on a vertical clip is ~32x18 of it [prior]


def area(frames, w: int, h: int):
    """Frames (n, H, W, 3) averaged down (or spread up) to (n, h, w, 3) by
    area, as ffmpeg's scale does. float32."""
    import numpy as np
    f = frames.astype(np.float32)
    n, H, W, C = f.shape

    def axis(x, size, out, ax):
        edges = np.linspace(0, size, out + 1)
        lo = np.floor(edges[:-1]).astype(int)
        hi = np.maximum(lo + 1, np.ceil(edges[1:]).astype(int))
        cs = np.concatenate([np.zeros_like(np.take(x, [0], axis=ax)), np.cumsum(x, axis=ax)], axis=ax)
        return (np.take(cs, hi, axis=ax) - np.take(cs, lo, axis=ax)) / (hi - lo).reshape(
            [-1 if i == ax else 1 for i in range(x.ndim)])
    return axis(axis(f, H, h, 1), W, w, 2)


def _decode(path: str):
    """Every frame, upright, its short side SHORT px, on the file's own frame
    grid (as media.load reads it)."""
    import numpy as np
    from cutgrammar import media
    info = media.probe(path)
    v = next(s for s in info["streams"] if s.get("codec_type") == "video")
    fps = media._parse_fps(v)
    w, h = int(v.get("width") or 16), int(v.get("height") or 9)
    rot = 0
    for sd in v.get("side_data_list") or []:
        if "rotation" in sd:
            rot = int(float(sd["rotation"])) % 180
    rot = rot or int(float((v.get("tags") or {}).get("rotate") or 0)) % 180
    if rot:
        w, h = h, w
    if w >= h:
        ow, oh = int(round(SHORT * w / h / 2)) * 2, SHORT
    else:
        ow, oh = SHORT, int(round(SHORT * h / w / 2)) * 2
    raw = media._run(["ffmpeg", "-v", "error", "-reinit_filter", "0", "-i", path, "-an", "-f", "rawvideo",
                      "-pix_fmt", "rgb24", "-vf", f"fps={media._rate(v) or f'{fps:.6f}'}:start_time=0,"
                      f"scale={ow}:{oh}:flags=area", "-fps_mode", "passthrough", "-"])
    n = len(raw) // (ow * oh * 3)
    return np.frombuffer(raw[: n * ow * oh * 3], dtype=np.uint8).reshape(n, oh, ow, 3), float(fps or 30.0)


def _cuts_of(f48, fps: float) -> list[float]:
    """shots.detect's rule (histogram distance over an adaptive threshold) on
    48x27 frames."""
    import numpy as np
    from cutgrammar import shots
    if len(f48) < 2:
        return []
    d = shots.hist_distance(shots.histograms(f48))
    med = float(np.median(d))
    mad = float(np.median(np.abs(d - med))) + 1e-9
    thresh = max(med + 6.0 * mad, 0.28)
    gap = max(int(0.4 * fps), 2)
    out, last = [], -gap
    for i in np.flatnonzero(d > thresh):
        i = int(i) + 1
        if i - last >= gap:
            out.append(round(i / fps, 3))
            last = i
    return out


def reading(clip: dict) -> dict | None:
    """The clip read once at its full frame rate: every frame kept small and
    upright (`frames`, short side SHORT, in inner_frames.npz), the cuts inside
    it, and how much the picture changes into each frame at 48x27
    (features.motion's measure). {"fps", "cuts", "motion", "frames"}; None
    when it can't be read. Cached per clip beside the index.

    The plan is read from these as the file's reader sees the rendered
    file (describe.from_video): the index's one-a-second reading ranked 31
    London shots in no relation to it (cycle 18), and the file shows a
    vertical clip shot wide as a third of its height, zoomed, where cuts and
    movement read larger than across the whole clip (cycle 19)."""
    import numpy as np
    cid, path = clip.get("id"), clip.get("path")
    if not cid or not path or not os.path.exists(path):
        return None
    d = indexer.clip_dir(cid)
    f, fz = d / "inner_cuts.json", d / "inner_frames.npz"
    try:
        j = json.loads(f.read_text())
        if j.get("v") == VERSION:
            fr = np.load(fz)["frames"]
            return {"fps": float(j["fps"]), "cuts": [float(t) for t in j["cuts"]], "motion": j["motion"], "frames": fr}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        from cutgrammar import features
        fr, fps = _decode(path)
        f48 = np.clip(np.round(area(fr, 48, 27)), 0, 255).astype(np.uint8)
        y = features.luma(f48)
        mo = np.concatenate([[0.0], np.abs(np.diff(y, axis=0)).mean(axis=(1, 2))]) if len(y) else np.zeros(0)
        out = {"fps": fps, "cuts": _cuts_of(f48, fps), "motion": [round(float(x), 2) for x in mo], "frames": fr}
    except Exception:
        return None
    try:
        d.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(fz, frames=out["frames"])
        f.write_text(json.dumps({"v": VERSION, **{k: v for k, v in out.items() if k != "frames"}}))
    except OSError:
        pass
    return out


def cuts(clip: dict) -> list[float]:
    """Seconds (clip time) of every cut inside the clip; [] when it holds one
    shot or can't be read."""
    r = reading(clip)
    return r["cuts"] if r else []


def fine_enabled() -> bool:
    # the plan read with each clip's frame-rate motion and its own cuts (cycle 18);
    # VIBECUT_FINE=0 = the index's one-a-second reading, as before
    return os.environ.get("VIBECUT_FINE", "1") != "0"


_HELD: dict = {}   # clip id -> reading, for the plan reader (in memory; the disk cache is per clip)


def warm(clips: dict, ids=None) -> int:
    """Read the clips a plan uses (`ids`, else all of `clips`) for
    describe.from_board, which only looks them up (`held`) and never decodes.
    Returns how many have a reading."""
    n = 0
    for cid in (ids if ids is not None else list(clips)):
        if cid not in _HELD and clips.get(cid):
            r = reading(clips[cid])
            if r is not None:
                _HELD[cid] = r
        n += cid in _HELD
    return n


def warm_all(clips: dict, workers: int = 4) -> int:
    """`warm` over every clip a Make may use, a few at a time (each read is
    its own ffmpeg). Read once per clip; later Makes find it on disk."""
    from concurrent.futures import ThreadPoolExecutor
    todo = [cid for cid in clips if cid not in _HELD and clips.get(cid)]
    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        for cid, r in zip(todo, ex.map(lambda c: reading(clips[c]), todo)):
            if r is not None:
                _HELD[cid] = r
    return sum(cid in _HELD for cid in clips)


def held(cid: str) -> dict | None:
    """A reading `warm` already took, else None (nothing is read here)."""
    return _HELD.get(cid) if fine_enabled() else None


def pieces(clip: dict, lo: float, hi: float) -> list[tuple[float, float]]:
    """[lo, hi] split at the clip's own cuts, each piece kept clear of them."""
    ts = [t for t in cuts(clip) if lo < t < hi]
    if not ts:
        return [(lo, hi)]
    edges = [lo, *ts, hi]
    out = []
    for k, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        a2 = a + (EDGE_S if k > 0 else 0.0)
        b2 = b - (EDGE_S if k < len(edges) - 2 else 0.0)
        if b2 > a2:
            out.append((a2, b2))
    return out or [(lo, hi)]


SLIVER_S = 0.5    # less of a piece than this at a window's end reads as a flash, not a shot [prior]


def no_slivers(clip: dict, lo: float, hi: float, a: float, b: float) -> tuple[float, float]:
    """Move a window's ends off slivers: a start with less than SLIVER_S of
    its piece left moves on to the next piece, an end with less than
    SLIVER_S of its piece moves back to the cut before. A window that
    would vanish keeps its longest piece instead."""
    ts = [t for t in cuts(clip) if lo < t < hi]
    if not ts:
        return a, b
    edges = [lo, *ts, hi]
    a2, b2 = a, b
    nxt = next((t for t in edges if t > a + 1e-3), hi)
    if nxt < b and nxt - a < SLIVER_S:
        a2 = nxt + (EDGE_S if nxt < hi else 0.0)
    prv = max((t for t in edges if t < b - 1e-3), default=lo)
    if prv > a2 and b - prv < SLIVER_S:
        b2 = prv - (EDGE_S if prv > lo else 0.0)
    if b2 - a2 < SLIVER_S:
        inside = [(x, y) for x, y in pieces(clip, lo, hi) if y > a and x < b]
        x, y = max(inside or pieces(clip, lo, hi), key=lambda p: min(p[1], b) - max(p[0], a))
        a2, b2 = max(x, min(a, y)), min(y, max(b, x))
        if b2 - a2 < 1e-3:
            a2, b2 = x, y
    return round(a2, 3), round(b2, 3)
