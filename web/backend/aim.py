"""Where to aim a crop: at the people in the shot, not at its middle.

A version in the other frame (share.py's "vertical version too") crops
every shot filmed the other way up: a wide shot keeps about a third of its
width in a vertical frame. Kept to the middle, someone standing left of
centre -- the rule-of-thirds framing most people film by -- loses half
their face, the clearest amateur tell a reframe can make. An editor
reframing by hand moves the window onto the person; this does the same,
once per shot (a window that follows every frame reads as a robot
camera), from the face boxes Vision already finds on the index's samples.

- **Who**: the faces in the shot that aren't background (`COMPANION` of the
  largest, as vision.face_track counts people). Two people who fit in the
  window together are kept together; when they don't, the larger one --
  the person nearest the camera -- is kept whole.
- **When**: only the samples inside the seconds the shot uses. A shot
  where faces are seen on fewer than `MIN_SEEN` of them keeps the middle
  (a passer-by is no subject).
- **Where**: the median of those samples, so a turn of the head doesn't
  swing the window. Across the frame the face is centred; up and down
  (a wide version of a vertical shot) it sits at `HEAD_AT` of the height,
  leaving headroom above it as a framed shot would.

With no face to keep (2026-11-29, sarah: "now it's just randomly cut in
the middle and not so pretty"), the window still isn't left in the middle:

- **Someone seen from behind** (walking away, looking out): Vision's body
  box (`bodies`, a separate helper) gives where they are; the window keeps
  their head and shoulders, the head `BACK_HEAD_AT` down, never their knees
  with the head cut off.
- **Nobody in it**: the window goes where the picture has something to look
  at -- edges and colour, summed along the cropped side (`from_detail`) --
  not on plain sky or floor; it only moves off the middle when that holds
  clearly more (`DETAIL_GAIN`), and leans to the middle (`DETAIL_PULL`).

`place` is the one entry: faces first, then bodies, then detail.

Boxes are read from the index's sample JPEGs (never the original file) and
cached beside them as `faceboxes.json`; on a machine without Vision there
are none and every crop keeps the middle, which the export says.
"""

from __future__ import annotations

import json
import subprocess
from statistics import median

import numpy as np

from . import vision
from .indexer import clip_dir

MIN_SEEN = 0.3     # share of a shot's samples with a face before it has a subject [prior]
HEAD_AT = 0.4      # a face's centre this far down a cropped frame [prior: upper third + headroom]
COMPANION = vision.COMPANION


def _cache(cid: str):
    return clip_dir(cid) / "faceboxes.json"


def boxes(clips: list[dict]) -> dict[str, list[list[list[float]]]]:
    """{clip id: face boxes per sample}, read once per clip and cached.
    Clips Vision can't read here (or with no samples) are left out."""
    out, need = {}, []
    for c in clips:
        cid, files = c.get("id"), (c.get("samples") or {}).get("files")
        if not cid or not files:
            continue
        try:
            got = json.loads(_cache(cid).read_text())
            if len(got) == len(files):
                out[cid] = got
                continue
        except (OSError, ValueError):
            pass
        need.append(c)
    if need:
        paths = {c["id"]: [str(clip_dir(c["id"]) / f) for f in c["samples"]["files"]] for c in need}
        found = vision.faces([p for ps in paths.values() for p in ps])
        if found:
            for cid, ps in paths.items():
                out[cid] = [found.get(p, []) for p in ps]
                try:
                    _cache(cid).write_text(json.dumps(out[cid]))
                except OSError:
                    pass
    return out


def subject(faces: list[list[float]], window: tuple[float, float]) -> tuple[float, float] | None:
    """The point to keep on one sample, top-left origin (Vision's boxes are
    bottom-left): the people together if they fit in `window` (the crop's
    width and height as a share of the picture), else the largest face."""
    if not faces:
        return None
    big = max(faces, key=lambda b: b[2] * b[3])
    keep = [b for b in faces if b[2] * b[3] >= COMPANION * big[2] * big[3]]
    left, right = min(b[0] for b in keep), max(b[0] + b[2] for b in keep)
    top, bottom = min(1 - (b[1] + b[3]) for b in keep), max(1 - b[1] for b in keep)
    if right - left > window[0] or bottom - top > window[1]:
        keep = [big]
        left, right, top, bottom = big[0], big[0] + big[2], 1 - (big[1] + big[3]), 1 - big[1]
    return (left + right) / 2, (top + bottom) / 2


# A crop that keeps a face's centre can still cut the face: a close selfie in
# a wide frame is taller than the third of the picture a wide window shows,
# and its hair and chin go (the side-by-side of 2026-10-26: foreheads cut at
# 1:07, a face sliced at the edge at 56.7 s). So the whole face is checked,
# with room for the hair above and the chin below. [priors]
HAIR = 0.4           # above a face box, this much of its height is still the head
CHIN = 0.15          # ...and below it
CUT_TOL = 0.04       # a head may lose this much of its height to the crop before it reads as cut
CUT_SHARE = 0.34     # cut on this share of the samples with a face in them = the crop cuts the face


def cuts_face(it: dict, clip: dict, faces: list[list[list[float]]] | None, window: tuple[float, float],
              at: tuple[float, float] | None) -> bool:
    """Whether the crop -- `window` (width, height shares of the picture) put
    where export._fit puts it for `at` (else the middle) -- cuts off a head:
    the main faces' boxes (a companion as big as COMPANION of the largest
    counts), grown by HAIR and CHIN, must sit inside it on most samples."""
    if not faces:
        return False
    times = (clip.get("samples") or {}).get("times") or []
    a, b = float(it.get("src_start", 0)), float(it.get("src_end", 0))
    inside = [i for i, t in enumerate(times) if a <= t <= b and i < len(faces) and faces[i]]
    if not inside:
        return False
    wx, wy = window
    px, py = at or (0.5, 0.5)
    left = min(max(px - wx / 2, 0.0), max(0.0, 1 - wx))
    top = min(max(py - HEAD_AT * wy, 0.0), max(0.0, 1 - wy))
    cut = 0
    for i in inside:
        big = max(faces[i], key=lambda f: f[2] * f[3])
        for f in (f for f in faces[i] if f[2] * f[3] >= COMPANION * big[2] * big[3]):
            x0, x1 = f[0], f[0] + f[2]
            y0, y1 = 1 - (f[1] + f[3]) - HAIR * f[3], 1 - f[1] + CHIN * f[3]
            lost = (max(0.0, top - y0) + max(0.0, y1 - (top + wy))) / max(f[3], 1e-6)
            lost_x = (max(0.0, left - x0) + max(0.0, x1 - (left + wx))) / max(f[2], 1e-6)
            if lost > CUT_TOL or lost_x > CUT_TOL:
                cut += 1
                break
    return cut >= CUT_SHARE * len(inside)


def turned(p: tuple[float, float], rotate: int, mirror: bool) -> tuple[float, float]:
    """A point in the filmed picture, after the shot's mirror and quarter
    turns as export._shot applies them (hflip, then transpose)."""
    x, y = p
    if mirror:
        x = 1 - x
    r = int(rotate or 0) % 360
    if r == 90:          # transpose=1: a quarter turn clockwise
        x, y = 1 - y, x
    elif r == 180:
        x, y = 1 - x, 1 - y
    elif r == 270:       # transpose=2: counter-clockwise
        x, y = y, 1 - x
    return x, y


def aim(it: dict, clip: dict, faces: list[list[list[float]]], window: tuple[float, float]) -> tuple[float, float] | None:
    """Where the crop of this shot centres, as a share of its (turned)
    picture, or None to keep the middle. `window` is in the turned picture;
    faces are found before the turn, so it's turned back for `subject`."""
    times = (clip.get("samples") or {}).get("times") or []
    a, b = float(it.get("src_start", 0)), float(it.get("src_end", 0))
    inside = [i for i, t in enumerate(times) if a <= t <= b and i < len(faces)]
    if not inside:   # a shot shorter than the sample spacing: its nearest sample
        if not times or not faces:
            return None
        mid = (a + b) / 2
        inside = [min(range(min(len(times), len(faces))), key=lambda i: abs(times[i] - mid))]
    quarter = int(it.get("rotate") or 0) % 180 == 90
    win = (window[1], window[0]) if quarter else window
    seen = [p for p in (subject(faces[i], win) for i in inside) if p]
    if not seen or len(seen) < MIN_SEEN * len(inside):
        return None
    x, y = turned((median(p[0] for p in seen), median(p[1] for p in seen)), int(it.get("rotate") or 0), bool(it.get("mirror")))
    return round(x, 4), round(y, 4)


# --- no face to keep: someone from behind, else the detail -----------------
# 2026-11-29: on her London Live Photos turned wide, a walk filmed from
# behind lost the head (the middle of a vertical picture is the hips) and a
# street with nobody in it showed half sky. [priors, set on those six clips]
BACK_HEAD_AT = 0.30   # a head seen from behind sits this far down the window: head and shoulders in
BODY_HEAD = 0.08      # the head's centre, this far down a standing person's box
MIN_BODY = 0.15       # a person shorter than this share of the picture is scenery, not the subject
DETAIL_GAIN = 0.06    # the detail window must hold this much more (relative) than the middle to move
DETAIL_PULL = 0.15    # lean towards the middle, per share of the room moved
DETAIL_N = 5          # samples read per shot
FLAT = 4.0            # mean edge + colour (0..255 a pixel step) under which a picture is plain: nothing to aim at


def _body_cache(cid: str):
    return clip_dir(cid) / "bodyboxes.json"


def bodies(clips: list[dict]) -> dict[str, list[list[list[float]]]]:
    """{clip id: body boxes per sample}, read once per clip and cached like faces."""
    out, need = {}, []
    for c in clips:
        cid, files = c.get("id"), (c.get("samples") or {}).get("files")
        if not cid or not files:
            continue
        try:
            got = json.loads(_body_cache(cid).read_text())
            if len(got) == len(files):
                out[cid] = got
                continue
        except (OSError, ValueError):
            pass
        need.append(c)
    if need:
        paths = {c["id"]: [str(clip_dir(c["id"]) / f) for f in c["samples"]["files"]] for c in need}
        found = vision.bodies([p for ps in paths.values() for p in ps])
        if found:
            for cid, ps in paths.items():
                out[cid] = [found.get(p, []) for p in ps]
                try:
                    _body_cache(cid).write_text(json.dumps(out[cid]))
                except OSError:
                    pass
    return out


def _inside(it: dict, clip: dict, n: int) -> list[int]:
    times = (clip.get("samples") or {}).get("times") or []
    a, b = float(it.get("src_start", 0)), float(it.get("src_end", 0))
    got = [i for i, t in enumerate(times) if a <= t <= b and i < n]
    if not got and times and n:
        mid = (a + b) / 2
        got = [min(range(min(len(times), n)), key=lambda i: abs(times[i] - mid))]
    return got


def _point(top: float, left: float, window: tuple[float, float]) -> tuple[float, float]:
    """A window's top-left (shares) as the point export._fit centres on."""
    return round(left + window[0] / 2, 4), round(top + HEAD_AT * window[1], 4)


def from_bodies(it: dict, clip: dict, boxes: list[list[list[float]]] | None,
                window: tuple[float, float]) -> tuple[float, float] | None:
    """The window on the person seen most, head and shoulders in: the largest
    body on each sample inside the shot, median of where its head is."""
    if not boxes or int(it.get("rotate") or 0) % 360:
        return None
    inside = _inside(it, clip, len(boxes))
    heads = []
    for i in inside:
        big = [b for b in boxes[i] if b[3] >= MIN_BODY]
        if big:
            b = max(big, key=lambda b: b[2] * b[3])
            top = 1 - (b[1] + b[3])
            heads.append((b[0] + b[2] / 2, top + BODY_HEAD * b[3], top))
    if not heads or len(heads) < MIN_SEEN * len(inside):
        return None
    x, head, top = (median(h[k] for h in heads) for k in range(3))
    wx, wy = window
    win_top = min(head - BACK_HEAD_AT * wy, top - 0.02)    # never above the window: the head stays whole
    if it.get("mirror"):
        x = 1 - x
    return _point(win_top, x - wx / 2, window)


def _picture(path: str, w: int, h: int) -> np.ndarray | None:
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h}:flags=area",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    if p.returncode != 0 or len(p.stdout) < w * h * 3:
        return None
    return np.frombuffer(p.stdout[: w * h * 3], np.uint8).reshape(h, w, 3).astype(np.float32)


def interest(img: np.ndarray) -> np.ndarray:
    """Something to look at, per pixel: edges plus colour. Plain sky, a wall
    or the floor score low; a face, a shop front, leaves score high."""
    g = img.mean(axis=2)
    e = np.abs(np.diff(g, axis=0, append=g[-1:])) + np.abs(np.diff(g, axis=1, append=g[:, -1:]))
    sat = img.max(axis=2) - img.min(axis=2)
    return e + 0.5 * sat


def best_window(profile: np.ndarray, share: float) -> float | None:
    """Where (start, as a share of the side) a window `share` long holds the
    most of `profile`, or None when the middle is as good."""
    n = len(profile)
    win = max(1, int(round(share * n)))
    if win >= n:
        return None
    cum = np.concatenate([[0.0], np.cumsum(profile)])
    mass = (cum[win:] - cum[:-win]) / max(cum[-1], 1e-9)
    room = n - win
    pos = np.arange(room + 1)
    mid = room / 2
    score = mass - DETAIL_PULL * np.abs(pos - mid) / max(room, 1) * mass.max()
    k = int(np.argmax(score))
    middle = mass[int(round(mid))]
    if mass[k] < middle * (1 + DETAIL_GAIN):
        return None
    return k / n


def from_detail(it: dict, clip: dict, window: tuple[float, float]) -> tuple[float, float] | None:
    """The window where the picture has the most to look at, over a few
    samples inside the shot (the index's JPEGs, read small)."""
    files = (clip.get("samples") or {}).get("files") or []
    if not files or int(it.get("rotate") or 0) % 360:
        return None
    w0, h0 = clip.get("width") or 0, clip.get("height") or 0
    if not (w0 and h0):
        return None
    k = 96 / max(w0, h0)
    w, h = max(8, int(w0 * k) // 2 * 2), max(8, int(h0 * k) // 2 * 2)
    inside = _inside(it, clip, len(files))
    if len(inside) > DETAIL_N:
        inside = [inside[int(j * len(inside) / DETAIL_N)] for j in range(DETAIL_N)]
    wx, wy = window
    vertical = wy < 1 - 1e-3
    starts = []
    for i in inside:
        img = _picture(str(clip_dir(clip["id"]) / files[i]), w, h)
        if img is None:
            continue
        m = interest(img)
        if m.mean() < FLAT:
            starts.append(None)
            continue
        at = best_window(m.sum(axis=1) if vertical else m.sum(axis=0), wy if vertical else wx)
        starts.append(at)
    if not starts or sum(s is None for s in starts) > len(starts) / 2:
        return None
    s = median(x for x in starts if x is not None)
    if vertical:
        return _point(s, 0.5 - wx / 2, window)
    if it.get("mirror"):
        s = 1 - wx - s
    return _point(0.5 - wy / 2, s, window)


def place(it: dict, clip: dict, faces: list[list[list[float]]] | None,
          body: list[list[list[float]]] | None, window: tuple[float, float]) -> tuple[float, float] | None:
    """Where the crop of this shot centres: on its faces, else on someone
    seen from behind, else on what there is to look at; None = the middle."""
    return ((aim(it, clip, faces, window) if faces else None)
            or from_bodies(it, clip, body, window)
            or from_detail(it, clip, window))
