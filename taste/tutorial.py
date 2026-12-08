"""How editors cut a clip, read from screen recordings of them editing.

sarah, 2026-11-24: "vibecut needs to learn and imitate how humans edit,
instead of looking at a video and then generating a product lookalike",
then, of the "edit my vlog with me" videos: "isnt there tutorials on
youtube and xiaohongshu" and "build 1".

A finished vlog shows what an editor kept. A screen recording of them
editing it also shows, in the editor's preview window, the raw clips
playing before they were cut. Matching each shot of the finished vlog
back to where its footage played in that window (taste.pairs) gives, for
every clip they looked at, the seconds they kept and the seconds around
them they left out, and which clips they looked at and dropped. That is
the decision Make takes for every phone clip, and a finished vlog alone
can't show it.

Reading one recording (`read_video`):

1. Study: the recording at 2 fps, grey, 192 px wide. A viewer is where a
   picture changes all at once inside a frame that stays put (`playing`,
   `windows`, `refine`): a host talking changes their outline, a cut to
   another scene the whole screen, a scrolling timeline strip a band too
   wide, a mouse a speck. A source and a program viewer side by side are
   two. Each viewer's screen is the editor's screen as it looks while it
   plays; frames where that has changed (the host on camera, the finished
   vlog full screen, another app) are "away" from it (`layout`).
2. Read: every viewer at 10 fps, 48 x 27, in one decode, cut into
   playbacks. A playback is a run of steady change with no cut, no pause
   and no time away from the editor.
3. Final: the finished vlog. That is the posted vlog when the list or the
   tutorial's description links one. Otherwise it is whichever stretch
   away from the editor the playbacks explain best: the "here's the
   finished video" at the end or the start, with the host's talk around it
   trimmed off. Failing that, it is one of the longest runs of the
   timeline playing through in one viewer (carried across a shot too
   short or too still to read as play). It must explain MIN_COVER of its
   seconds. When none does, the record says why, from the stretch the
   preview showed most of (`how_seen`, `why`): its pictures never showed in
   the preview, showed there only roughly, showed while it stood still,
   or played in runs the matcher couldn't follow.
4. Match: each shot of the finished vlog is found in the playback that
   showed the most of its clip around it, so the clip's left-out seconds
   are seen. The recording's own speed-up (editing shown at 4x) comes
   from the matches, and a shot the editor sped up or slowed is marked.
5. Looks: every other playback is placed on a kept clip's own clock, so
   each clip carries every time it played and which seconds it showed:
   played on its own (a look at the clip), or straight on from the shot
   before it across a cut (the timeline played through, the editor
   watching the edit back). A playback no kept clip explains is a clip
   looked at and left out; a second look at one joins it.

Record (taste/tutorials/<id>.json, on sarah's Mac; *.json stays out of
git): numbers only. It holds where the preview sits, each clip played
(its seconds on the clip's own clock), every look at it, the windows
kept, the once-a-second movement / subject / edge as Make's index reads
a clip, the clips played and never kept, and when everything played. No
frame, word or sound is kept.

`show` draws the records as a replay (taste/replay.py): the clips light
up as the editor played them, the parts kept fly into the finished vlog
in its order, and Make's rule's window sits dashed beside the editor's.

Learning (`train`): every kept window is a choice among the other
windows of the same length in the same clip. It is ranked with a
conditional logit on what Make knows about a clip at Make time
(movement, subject and edge around the cut in, the cut out and inside),
and tested leave-one-creator-out against select.window's rule, the
clip's middle and chance. Where in the clip a window sits is never read,
nor how far it is from the rule's (which knows where the clip starts): a
playback starts and stops where the editor clicked, so its ends say more
about the editor's hand than about the clip.

    python -m taste.tutorial read <recording> [--final <posted vlog>]
    python -m taste.tutorial train
    python -m taste.tutorial show [<id> ...]

Every constant is a prior.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import pairs as P

HERE = Path(__file__).parent
OUT = HERE / "tutorials"
LIST = HERE / "data" / "tutorials.csv"
MODEL = HERE / "model" / "tutorials.json"
REPORT = HERE / "model" / "tutorials-report.md"
VERSION = 4            # 2: every look at a clip; 3: viewers found by what plays in them (2026-11-29);
                       # 4: the timeline played through across short and still shots, each viewer on its own,
                       # a still shot with something moving in it is play, and why a finished vlog wasn't
                       # found (2026-12-01)

# --- reading a recording ----------------------------------------------------
STUDY_FPS = 2.0
STUDY_W = 192
READ_FPS = 10.0
CHANGE = 16           # grey levels: a pixel that moved this much changed
BLOCK = 4             # study pixels per side of a block, when looking for a picture changing all at once
DENSE = 0.3           # a block changed when this share of its pixels did
FILL = 0.85           # changed blocks filling this much of their rectangle: a picture changing there
WHOLE = 0.6           # ...unless they're this much of the screen: a cut to another scene
RING = 2              # blocks around the rectangle that must stay put: the viewer's frame
QUIET = 0.2           # ...all but this share of them
INSIDE = 0.8          # a rectangle this much inside another is a part of it
MIN_VOTES = 8         # a window where a picture played in fewer frame pairs than this (4 s) isn't one
SECOND = 0.05         # another window counts with this share of the first's frames (a vlog shown with bars around it is busy)
MAX_WINDOWS = 3       # a source viewer, a program viewer, and one more
EDGE_FREQ = 0.35      # the picture's edge: rows and columns changing this share as often as its middle
STATIC = 0.15         # a pixel differing from the editor's usual screen in under this share of its frames stays put
MIN_STILL = 0.1       # a layout where less than this of the screen around the window stays put: no layout
AWAY = 0.25           # a frame where this share of what stays put has changed is away from that layout
MIN_AREA = 0.03       # a preview smaller than this share of the screen isn't one
ASPECT = (0.3, 3.5)
HOLD_D = 1.0          # grey levels between frames: below this the preview isn't moving
HOLD_S = 0.5          # ...for this long: paused
CURSOR = 0.01         # ...not counting the most-changed share of the preview: a mouse moving over it
MOVE_D = 4            # grey levels: a pixel changing this much between frames moved...
MOVE_SHARE = 0.03     # ...and this share of the preview moving is play, however still the rest: a hand, a
                      # flame, a passer-by in a still shot (a paused frame changes nowhere but under the mouse)
CUT_SIM = 0.45        # two frames less alike than this: a cut
PLAY_MIN_S = 1.0      # a playback shorter than this is a click, not a look
FINAL_MIN_S = 20.0    # a finished vlog shown in the recording lasts at least this
CHAIN_MIN = 3         # ...and the timeline playing it through crosses at least this many cuts
GAP_S = 3.0           # a gap this short between two playbacks that opens on a cut doesn't end the timeline
                      # playing through: a shot too short (under PLAY_MIN_S) or too still (read as paused) to
                      # count as play. A pause by the editor opens on the picture it paused on, not a cut
MAX_TIMELINE = 6      # the longest runs of the timeline playing through tried as the finished vlog
MIN_COVER = 0.3       # share of the finished vlog's seconds the playbacks must explain
SPAN_MIN_S = 10.0     # ...counted from its first shot found to its last, at least this long
EDGE_TRIM_S = 0.25    # the first and last moments of a stretch away may be a transition
SPEED_OFF = 0.25      # a shot whose speed is this far off the recording's own was sped up / slowed in the edit
DROP_MIN_S = 2.0      # a playback shorter than this (clip time) says little about a dropped clip
SAME = 0.9            # pictures this alike are the same moment (a clip seen twice)
MAX_S = 3600.0        # only the first hour of a recording is read
# speeds tried when a shot is matched (taste.pairs: playback seconds per vlog second, the clip's own first):
# the editing in a recording is often shown 2-8x, and an editor may shuttle through a clip at 2x
SPEEDS = (1.0, 0.5, 0.25, 2.0, 1 / 3, 0.2, 0.125, 0.4, 0.8, 1.25, 1.5, 3.0, 4.0)

# --- why a finished vlog wasn't found (numbers in the record and the log) ---
SEEN_STEP_S = 1.0     # a stretch is checked a picture a second...
SEEN_MAX = 600        # ...at most this many, spread over it
STILL_EVERY = 2       # the preview's pictures outside playbacks (paused, between plays), every this many read frames
NEAR = 0.65           # pictures this alike may be the same moment graded or framed differently
NEVER = 0.2           # a stretch with under this share of its pictures in the preview never showed there

# --- learning ---------------------------------------------------------------
STEP = 0.1
HIT = 0.3             # candidates nearer the editor's own than this aren't compared (cuts.HIT)
MIN_W = 0.5
ROOM = (1.5, 1.0)     # a window learnt from has this much of the clip before and after it, so every
                      # reading around it exists (movement starts a second in): one at a playback's
                      # edge would be told from the others by what's missing, not by what's there
MIN_CANDS = 5
MIN_CREATORS = 8
MIN_DECISIONS = 200
L2 = 1.0
BOOT = 2000
EDGE_S = 0.6          # select.EDGE_S
LEAD_IN = 0.5         # select.LEAD_IN

NAMES = ("pre_motion", "in_motion", "out_motion", "post_motion", "in_subject", "out_subject",
         "in_edge", "out_edge", "held_motion", "held_subject", "peak")
SAY = {"pre_motion": "movement just before the cut in", "in_motion": "movement just after the cut in",
       "out_motion": "movement just before the cut out", "post_motion": "movement just after the cut out",
       "in_subject": "a clear subject at the cut in", "out_subject": "a clear subject at the cut out",
       "in_edge": "the subject near the frame's edge at the cut in",
       "out_edge": "the subject near the frame's edge at the cut out",
       "held_motion": "movement inside the kept part", "held_subject": "a clear subject inside the kept part",
       "peak": "the clip's liveliest second inside the kept part"}


def _r(x, nd: int = 3):
    return None if x is None else round(float(x), nd)


@dataclass
class Clip:
    """Frames at a steady rate, as pairs.align and pairs.source read them."""
    frames: np.ndarray
    fps: float

    @property
    def n_frames(self) -> int:
        return len(self.frames)

    @property
    def duration(self) -> float:
        return len(self.frames) / self.fps


# --------------------------------------------------------------------------
# decoding
# --------------------------------------------------------------------------

def probe(path: str) -> tuple[int, int, float]:
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", path], capture_output=True, text=True)
    d = json.loads(p.stdout or "{}")
    st = (d.get("streams") or [{}])[0]
    return int(st.get("width") or 0), int(st.get("height") or 0), float((d.get("format") or {}).get("duration") or 0)


def _decode(path: str, vf: str, w: int, h: int, rgb: bool = False, t0: float = 0.0,
            dur: float | None = None) -> np.ndarray:
    cmd = ["ffmpeg", "-v", "error", "-nostdin"]
    if t0 > 0:
        cmd += ["-ss", f"{t0:.3f}"]
    cmd += ["-i", path]
    if dur is not None:
        cmd += ["-t", f"{dur:.3f}"]
    ch = 3 if rgb else 1
    cmd += ["-an", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24" if rgb else "gray", "-"]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors="replace")[-400:])
    n = len(p.stdout) // (w * h * ch)
    a = np.frombuffer(p.stdout[: n * w * h * ch], np.uint8)
    return a.reshape(n, h, w, 3) if rgb else a.reshape(n, h, w)


def _even(x: float) -> int:
    return max(2, int(round(x)) // 2 * 2)


def study(path: str, size: tuple[int, int], limit_s: float | None = None) -> np.ndarray:
    """The whole screen at STUDY_FPS, grey, STUDY_W wide."""
    w0, h0 = size
    w, h = STUDY_W, _even(STUDY_W * h0 / max(1, w0))
    return _decode(path, f"fps={STUDY_FPS},scale={w}:{h}:flags=area", w, h, dur=limit_s)


def read_region(path: str, box: tuple[int, int, int, int] | None, t0: float = 0.0,
                dur: float | None = None) -> np.ndarray:
    """A rectangle of the screen (source pixels; None = all of it) at
    READ_FPS, squashed to 48 x 27 like every other frame VibeCut reads."""
    crop = f"crop={box[2]}:{box[3]}:{box[0]}:{box[1]}," if box else ""
    return _decode(path, f"fps={READ_FPS},{crop}scale=48:27:flags=area", 48, 27, rgb=True, t0=t0, dur=dur)


def read_regions(path: str, boxes: list[tuple[int, int, int, int]], dur: float | None = None) -> list[np.ndarray]:
    """Several rectangles of the screen at once, one decode of the recording
    (an hour of 4K is slow to decode, and a recording may have two viewers)."""
    if len(boxes) == 1:
        return [read_region(path, boxes[0], 0.0, dur)]
    n = len(boxes)
    vf = f"fps={READ_FPS},split={n}" + "".join(f"[s{i}]" for i in range(n)) + ";"
    vf += ";".join(f"[s{i}]crop={b[2]}:{b[3]}:{b[0]}:{b[1]},scale=48:27:flags=area[o{i}]" for i, b in enumerate(boxes))
    vf += ";" + "".join(f"[o{i}]" for i in range(n)) + f"hstack=inputs={n}"
    a = _decode(path, vf, 48 * n, 27, rgb=True, dur=dur)
    return [np.ascontiguousarray(a[:, :, 48 * i:48 * (i + 1)]) for i in range(n)]


# --------------------------------------------------------------------------
# the editor's screen and its preview window
# --------------------------------------------------------------------------

def _chunks(n: int, size: int = 256):
    for i in range(0, n, size):
        yield slice(i, min(n, i + size))


def _longest(mask: np.ndarray) -> tuple[int, int] | None:
    """The longest run of True as (start, end exclusive)."""
    runs = _runs(mask)
    return max(runs, key=lambda r: r[1] - r[0]) if runs else None


def _dense_rect(B: np.ndarray, min_blocks: int) -> tuple[int, int, int, int] | None:
    """The rectangle (x0, y0, x1, y1 exclusive, in blocks) that one frame
    pair's changed blocks fill: a picture playing there. A cursor, a
    playhead line or a person moving against a still room changes a
    scatter or an outline, which fills no rectangle; a cut to another
    scene changes the whole screen."""
    tot = int(B.sum())
    if tot < min_blocks or tot > WHOLE * B.size:
        return None
    r = B.sum(axis=1)
    rows = _longest(r >= 0.5 * r.max())
    if rows is None:
        return None
    c = B[rows[0]:rows[1]].sum(axis=0)
    cols = _longest(c >= 0.5 * (rows[1] - rows[0]))
    if cols is None:
        return None
    r = B[:, cols[0]:cols[1]].sum(axis=1)
    rows = _longest(r >= 0.5 * (cols[1] - cols[0]))
    if rows is None:
        return None
    (y0, y1), (x0, x1) = rows, cols
    sub = B[y0:y1, x0:x1]
    if sub.size < min_blocks or sub.mean() < FILL or not ASPECT[0] <= (x1 - x0) / (y1 - y0) <= ASPECT[1]:
        return None
    return x0, y0, x1, y1


def playing(g: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Every frame pair where a picture changed inside a still frame: a
    rectangle of the screen changed all at once (a cut, a moving camera)
    while a ring around it stayed put. A person talking to the camera
    changes their outline, not a rectangle; a cut to another scene changes
    the whole screen. -> (boxes (m, 4) as x0, y0, x1, y1 in study pixels,
    exclusive; the first frame of each pair)."""
    n, h, w = g.shape
    hb, wb = h // BLOCK, w // BLOCK
    need = max(4, int(math.ceil(MIN_AREA * hb * wb)))
    boxes, at = [], []
    for c in _chunks(max(0, n - 1)):
        i = np.arange(c.start, c.stop)
        a = g[i, :hb * BLOCK, :wb * BLOCK].astype(np.int16)
        b = g[i + 1, :hb * BLOCK, :wb * BLOCK].astype(np.int16)
        B = (np.abs(b - a) > CHANGE).reshape(len(i), hb, BLOCK, wb, BLOCK).mean(axis=(2, 4)) >= DENSE
        for k in range(len(i)):
            box = _dense_rect(B[k], need)
            if box is None:
                continue
            x0, y0, x1, y1 = box
            ring = np.zeros((hb, wb), bool)
            ring[max(0, y0 - RING):y1 + RING, max(0, x0 - RING):x1 + RING] = True
            ring[y0:y1, x0:x1] = False
            if ring.any() and B[k][ring].mean() < QUIET:
                boxes.append([v * BLOCK for v in box])
                at.append(int(i[k]))
    return np.array(boxes, np.float64).reshape(-1, 4), np.array(at, int)


def _inter(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ix = np.clip(np.minimum(a[..., 2], b[..., 2]) - np.maximum(a[..., 0], b[..., 0]), 0, None)
    iy = np.clip(np.minimum(a[..., 3], b[..., 3]) - np.maximum(a[..., 1], b[..., 1]), 0, None)
    return ix * iy


def _area(x: np.ndarray) -> np.ndarray:
    return (x[..., 2] - x[..., 0]) * (x[..., 3] - x[..., 1])


def _iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Intersection over union of boxes a (..., 4) and b (..., 4)."""
    i = _inter(a, b)
    return i / np.maximum(_area(a) + _area(b) - i, 1e-9)


def windows(boxes: np.ndarray, at: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    """Where pictures keep changing inside the same frame: the preview
    window, and a second viewer if there is one (a source and a program
    monitor). -> [(box, the frames a picture changed in it)], busiest
    first. A shot with a still sky changes only part of its viewer, so
    a window is the rectangle that the most change fits inside: the
    area of every change within it, over its own area (two viewers side
    by side never score as one rectangle around both)."""
    out: list[tuple[np.ndarray, np.ndarray]] = []
    left = np.ones(len(boxes), bool)
    area = np.maximum(_area(boxes), 1e-9)
    while len(out) < MAX_WINDOWS:
        cand = np.flatnonzero(left)
        if len(cand) < MIN_VOTES:
            break
        sample = cand[:: max(1, len(cand) // 600)]
        inside = _inter(boxes[sample][:, None], boxes[cand][None]) / area[cand][None] >= INSIDE
        score = (inside * (area[cand][None] / area[sample][:, None])).sum(axis=1)
        k = int(np.argmax(score))
        rep, grp = boxes[sample[k]], cand[inside[k]]
        if len(grp) < MIN_VOTES or (out and len(grp) < SECOND * len(out[0][1])):
            break
        left[cand[_inter(rep[None], boxes[cand]) / area[cand] >= 0.5]] = False
        if any(_iou(rep, o[0]) > 0.1 for o in out):
            continue                                       # a part of a window already found
        out.append((rep, np.sort(at[grp])))
    return out


def refine(g: np.ndarray, box: np.ndarray, frames: np.ndarray) -> tuple[int, int, int, int]:
    """The window's edges to the pixel (x, y, w, h): the rows and columns
    around its blocks that change about as often as its middle while it
    plays. The picture inside a viewer stops where the viewer's grey begins."""
    n, h, w = g.shape
    x0, y0, x1, y1 = (int(v) for v in box)
    mx, my = max(2 * BLOCK, (x1 - x0) // 4), max(2 * BLOCK, (y1 - y0) // 4)
    gx0, gy0, gx1, gy1 = max(0, x0 - mx), max(0, y0 - my), min(w, x1 + mx), min(h, y1 + my)
    use = frames[:: max(1, len(frames) // 300)]
    use = use[use + 1 < n]
    freq = np.zeros((gy1 - gy0, gx1 - gx0))
    for c in _chunks(len(use)):
        i = use[c]
        freq += (np.abs(g[i + 1, gy0:gy1, gx0:gx1].astype(np.int16)
                        - g[i, gy0:gy1, gx0:gx1].astype(np.int16)) > CHANGE).sum(axis=0)
    freq /= max(1, len(use))
    ix0, iy0, ix1, iy1 = x0 - gx0, y0 - gy0, x1 - gx0, y1 - gy0
    rm = freq[:, ix0:ix1].mean(axis=1)
    cm = freq[iy0:iy1].mean(axis=0)
    mid_r, mid_c = np.median(rm[iy0:iy1]), np.median(cm[ix0:ix1])
    ry = _longest(rm >= EDGE_FREQ * mid_r)
    cx = _longest(cm >= EDGE_FREQ * mid_c)
    if ry is None or cx is None or (ry[1] - ry[0]) < 0.7 * (y1 - y0) or (cx[1] - cx[0]) < 0.7 * (x1 - x0):
        return x0, y0, x1 - x0, y1 - y0
    return gx0 + cx[0], gy0 + ry[0], cx[1] - cx[0], ry[1] - ry[0]


def layout(g: np.ndarray, box: tuple[int, int, int, int], frames: np.ndarray) -> np.ndarray:
    """Per study frame, away from the screen this window sits in: the
    editor's screen around it, as it looks while the window plays, has
    changed (the host on camera, the finished vlog, a zoom, another app)."""
    n, h, w = g.shape
    x, y, bw, bh = box
    use = frames[:: max(1, len(frames) // 400)]
    usual = np.median(g[use], axis=0).astype(np.int16)
    outside = np.ones((h, w), bool)
    outside[y:y + bh, x:x + bw] = False
    changed = np.zeros((h, w))
    for c in _chunks(len(use)):
        changed += (np.abs(g[use[c]].astype(np.int16) - usual) > CHANGE).sum(axis=0)
    still = outside & (changed / max(1, len(use)) < STATIC)
    away = np.zeros(n, bool)
    if still.sum() < MIN_STILL * outside.sum():
        return away                                       # nothing around it to tell the editor by
    for c in _chunks(n):
        d = np.abs(g[c].astype(np.int16) - usual)[:, still] > CHANGE
        away[c] = d.mean(axis=1) > AWAY
    return away


def _to_source(box, size, study_shape, inset: float = 0.02) -> tuple[int, int, int, int]:
    """A study-pixel box -> source pixels, pulled in a little off its border."""
    (w0, h0), (hs, ws) = size, study_shape
    sx, sy = w0 / ws, h0 / hs
    x, y, w, h = box
    dx, dy = w * inset, h * inset
    cx, cy = _even((x + dx) * sx), _even((y + dy) * sy)
    cw, ch = _even((w - 2 * dx) * sx), _even((h - 2 * dy) * sy)
    return cx, cy, min(cw, w0 - cx), min(ch, h0 - cy)


def picture_box(g: np.ndarray) -> tuple[int, int, int, int] | None:
    """Where the picture is in frames shown full screen: bars (letterbox,
    a vertical video on a wide screen) never change and are dark."""
    if len(g) < 2:
        return None
    sd = g.std(axis=0)
    live = (sd > 4) | (g.mean(axis=0) > 24)
    ys, xs = np.flatnonzero(live.any(axis=1)), np.flatnonzero(live.any(axis=0))
    if not len(ys) or not len(xs):
        return None
    x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]
    if (x1 - x0 + 1) * (y1 - y0 + 1) < 0.2 * g.shape[1] * g.shape[2]:
        return None
    return int(x0), int(y0), int(x1 - x0 + 1), int(y1 - y0 + 1)


# --------------------------------------------------------------------------
# what played in the preview
# --------------------------------------------------------------------------

def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """Runs of True as (start, end exclusive)."""
    d = np.diff(np.r_[0, mask.astype(np.int8), 0])
    return list(zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()))


def away_at(away: np.ndarray, n: int) -> np.ndarray:
    """Study frames' away -> each read frame's (away if either neighbour is)."""
    if not len(away):
        return np.zeros(n, bool)
    r = np.arange(n) * STUDY_FPS / READ_FPS
    lo = np.clip(np.floor(r).astype(int), 0, len(away) - 1)
    hi = np.clip(np.ceil(r).astype(int), 0, len(away) - 1)
    return away[lo] | away[hi]


def playbacks(frames: np.ndarray, away: np.ndarray, fps: float = READ_FPS) -> list[tuple[int, int]]:
    """Runs of the preview playing one clip: no cut, no pause, no time away."""
    n = len(frames)
    if n < 2:
        return []
    g = P._grey(frames)
    d = np.abs(np.diff(g, axis=0)).reshape(n - 1, -1)
    k = d.shape[1] - int(math.ceil(CURSOR * d.shape[1]))
    moving = np.r_[1.0, (d > MOVE_D).mean(axis=1)]
    d = np.r_[np.inf, np.partition(d, k - 1, axis=1)[:, :k].mean(axis=1)]   # a cursor over a paused clip isn't play
    pic = P.pictures(frames)[:, 0]
    sim = np.r_[-1.0, (pic[1:] * pic[:-1]).sum(axis=1)]
    paused = np.zeros(n, bool)
    for a, b in _runs((d < HOLD_D) & (moving < MOVE_SHARE)):
        if b - a >= round(HOLD_S * fps):
            paused[a:b] = True
    use = ~away & ~paused
    out = []
    start = None
    for j in range(n):
        if not use[j]:
            if start is not None:
                out.append((start, j))
            start = None
        elif start is None or sim[j] < CUT_SIM:
            if start is not None:
                out.append((start, j))
            start = j
    if start is not None:
        out.append((start, n))
    return [(a, b) for a, b in out if (b - a) / fps >= PLAY_MIN_S]


def _shots_cuts(frames: np.ndarray, fps: float) -> list[float]:
    """Hard cuts of frames read in the recording (shots.detect)."""
    from cutgrammar import media, shots
    m = media.Media(path="", fps=fps, duration=len(frames) / fps, width=48, height=27, creation_time=None,
                    location=None, frames=frames, audio=np.zeros(0, np.float32))
    return [s.start_t for s in shots.detect(m)[1:]]


def _widest(srcs: list[P.Source]):
    """Of the playbacks explaining a shot, the one that showed the most of
    its clip (playback seconds / its speed); the earliest of equals."""
    def choose(fits):
        return max(fits, key=lambda x: (round(srcs[x[0]].duration / max(x[1][0], 1e-6), 1), -x[0]))
    return choose


def _match(final: Clip, cuts: list[float], srcs: list[P.Source]) -> list[dict]:
    return P.align(final, cuts, srcs, per_source=True, choose=_widest(srcs), speeds=SPEEDS)


# --------------------------------------------------------------------------
# one recording -> its record
# --------------------------------------------------------------------------

def _grid(frames: np.ndarray, rate: float, length: float) -> dict:
    """Once-a-second readings of a clip that played at `rate` recording
    seconds per clip second: movement (against the frame a clip second
    earlier), subject and edge at k + 0.5, as Make's index reads a clip."""
    from cutgrammar import signals
    g = P._grey(frames)
    n = len(frames)
    mot, sub, edg = [], [], []
    for k in range(int(math.floor(length + 1e-9))):
        i = int(round((k + 0.5) * rate * READ_FPS))
        if i >= n:
            break
        j = int(round((k - 0.5) * rate * READ_FPS))
        mot.append(_r(np.abs(g[i] - g[j]).mean()) if k >= 1 and j >= 0 else None)
        s, e = signals.subject_presence(signals._small_grey(frames[i:i + 1], signals.SAL_W)[0])
        sub.append(_r(s))
        edg.append(_r(e))
    return {"motion": mot, "subject": sub, "edge": edg}


def _prev(pbs: list[tuple[int, int]], view: list[int] | None = None, bridge=None) -> list[int | None]:
    """The playback each one runs straight on from in its own viewer, split
    only by a cut (else None): the timeline playing through an edit, not a
    clip played on its own (a clip played alone ends in a pause or a click
    away). Each viewer on its own: a second viewer playing at the same time
    (a program monitor, a face cam taken for one) doesn't break the first's
    run. Two playbacks touching are a cut; `bridge(p, i)` may also join two
    with a short gap between them that opens on a cut (GAP_S)."""
    view = view or [0] * len(pbs)
    prev: list[int | None] = [None] * len(pbs)
    last: dict[int, int] = {}
    for i in sorted(range(len(pbs)), key=lambda i: (pbs[i][0], view[i])):
        p = last.get(view[i])
        if p is not None and (pbs[i][0] == pbs[p][1] or (bridge is not None and bridge(p, i))):
            prev[i] = p
        last[view[i]] = i
    return prev


def _back_to_back(pbs: list[tuple[int, int]], view: list[int] | None = None, bridge=None) -> set[int]:
    """Playbacks that run on from the one before or into the one after in
    the same viewer (_prev): the timeline playing through."""
    out = set()
    for i, p in enumerate(_prev(pbs, view, bridge)):
        if p is not None:
            out |= {p, i}
    return out


def _chains(pbs: list[tuple[int, int]], view: list[int], bridge=None) -> list[list[int]]:
    """Runs of playbacks one after another in one viewer (_prev), each in
    the order played."""
    prev = _prev(pbs, view, bridge)
    out: list[list[int]] = []
    tail: dict[int, list[int]] = {}
    for i in sorted(range(len(pbs)), key=lambda i: (pbs[i][0], view[i])):
        p = prev[i]
        c = tail.pop(p) if p is not None and p in tail else None
        if c is None:
            c = []
            out.append(c)
        c.append(i)
        tail[i] = c
    return out


def best_sim(q: np.ndarray, bank: np.ndarray) -> np.ndarray:
    """Each picture of q (m, d): its likeness to the most alike of a bank
    of pictures (n, scales, d), any scale; -1 with an empty bank."""
    if not len(q) or not len(bank):
        return np.full(len(q), -1.0)
    flat = np.ascontiguousarray(bank.reshape(-1, bank.shape[-1]), dtype=np.float32)
    out = np.empty(len(q))
    for c in _chunks(len(q), 128):
        out[c] = (q[c].astype(np.float32) @ flat.T).max(axis=1)
    return out


def how_seen(q: np.ndarray, played: np.ndarray, still: np.ndarray) -> dict:
    """How much of a stretch the preview showed, from its pictures q (m, d):
    the share found in the playbacks it may be matched against (`played`),
    in the preview at all (`still`: its pictures outside playbacks, paused
    or between plays), and nearly (graded or framed differently)."""
    if not len(q):
        return {"played": 0.0, "preview": 0.0, "near": 0.0}
    bp = best_sim(q, played)
    bv = np.maximum(bp, best_sim(q, still))
    return {"played": _r((bp >= P.SIM_MIN).mean()), "preview": _r((bv >= P.SIM_MIN).mean()),
            "near": _r((bv >= NEAR).mean())}


def why(tried: list[dict]) -> tuple[str, str]:
    """Why no stretch was the finished vlog, from the stretch the preview
    showed the most of: (a code kept in the record, plain words)."""
    if not tried:
        return "no_stretch", ("nothing long enough to be the finished vlog: no stretch away from the editor "
                              f"for {FINAL_MIN_S:.0f} s and no run of the timeline playing through that long")
    b = max(tried, key=lambda t: (t["preview"], t["played"], t["found"]))
    if b["preview"] < NEVER:
        if b["near"] < NEVER:
            return "never_shown", ("its pictures never showed in the preview window: the clips weren't played "
                                   "there, or no stretch is the finished vlog")
        return "looks_different", ("its pictures showed in the preview only roughly: graded, cropped or "
                                   "framed differently there")
    if b["played"] < 0.5 * b["preview"]:
        return "shown_still", ("its pictures showed in the preview mostly while it stood still: paused, or "
                               "still shots read as a pause")
    return "not_followed", ("its pictures played in the preview, but not in runs the matcher could follow: "
                            "skimmed, scrubbed, or at a speed it doesn't try")


def _place(frames: np.ndarray, srcs: list[P.Source]) -> dict | None:
    """One playback as a single shot against these sources: which one it
    shows and where, or None."""
    m = P.align(Clip(frames, READ_FPS), [], srcs, per_source=True, speeds=SPEEDS)
    return m[0] if m and m[0].get("clip") is not None else None


def _pictures(frames: np.ndarray, scales=(1.0,), chunk: int = 2000) -> np.ndarray:
    """pairs.pictures a chunk at a time: an hour of a viewer at once is
    hundreds of megabytes on the way."""
    d = P.GRID[0] * P.GRID[1]
    if not len(frames):
        return np.zeros((0, len(scales), d), np.float32)
    return np.concatenate([P.pictures(frames[c], scales) for c in _chunks(len(frames), chunk)])


def _probe(frames: np.ndarray, fps: float) -> np.ndarray:
    """A stretch's pictures to check, one a SEEN_STEP_S, at most SEEN_MAX."""
    idx = np.arange(0, len(frames), max(1, int(round(SEEN_STEP_S * fps))))
    if len(idx) > SEEN_MAX:
        idx = np.linspace(0, len(frames) - 1, SEEN_MAX).round().astype(int)
    return _pictures(frames[idx])[:, 0]


def _same_as(a: np.ndarray, b: np.ndarray) -> bool:
    """Most of playback a's pictures are found in playback b."""
    if not len(a) or not len(b):
        return False
    return float(((a @ b.T).max(axis=1) >= SAME).mean()) >= 0.5


def _overlapping(pbs: list[tuple[int, int]], t0: float, t1: float) -> set[int]:
    """Playbacks (any viewer) playing at some moment of t0..t1 s: the same
    pictures shown at the same time are no look at a raw clip."""
    a, b = t0 * READ_FPS, t1 * READ_FPS
    return {i for i, (x, y) in enumerate(pbs) if x < b and y > a}


def _candidates(path, size, g, away, frames_of, pbs, view, final_path, log, bridge=None) -> list[dict]:
    """Every stretch that could be the finished vlog: frames, cuts, and the
    playbacks it may not be matched against (its own, and any playing at
    the same time)."""
    out = []
    if final_path:
        from cutgrammar import media
        m = media.load(final_path)
        out.append({"source": "posted", "t0": 0.0, "t1": float(m.duration), "frames": m.frames,
                    "fps": float(m.fps or 30.0), "own": set()})
    for a, b in _runs(away):
        t0, t1 = a / STUDY_FPS + EDGE_TRIM_S, b / STUDY_FPS - EDGE_TRIM_S
        if t1 - t0 < FINAL_MIN_S:
            continue
        box = picture_box(g[a:b])
        if box is None:
            continue
        src = _to_source(box, size, g.shape[1:], inset=0.0)
        out.append({"source": "shown", "t0": t0, "t1": t1, "frames": read_region(path, src, t0, t1 - t0),
                    "fps": READ_FPS, "own": _overlapping(pbs, t0, t1)})
    # the timeline playing through: playbacks one after another in one viewer, split only by cuts
    chains = _chains(pbs, view, bridge)
    span = lambda c: pbs[c[-1]][1] - pbs[c[0]][0]
    long = [c for c in chains if len(c) >= CHAIN_MIN and span(c) / READ_FPS >= FINAL_MIN_S]
    for c in sorted(long, key=span, reverse=True)[:MAX_TIMELINE]:
        k, a, b = view[c[0]], pbs[c[0]][0], pbs[c[-1]][1]
        out.append({"source": "timeline", "t0": a / READ_FPS, "t1": b / READ_FPS, "frames": frames_of(k)[a:b],
                    "fps": READ_FPS, "own": set(c) | _overlapping(pbs, a / READ_FPS, b / READ_FPS)})
    top = max(chains, key=span) if chains else None
    log(f"  {len(out)} stretch{'es' * (len(out) != 1)} that could be the finished vlog"
        + (f" (the longest run of the timeline playing through: {span(top) / READ_FPS:.0f} s, {len(top)} playbacks)"
           if top else ""))
    return out


def read_video(path: str, *, id: str, creator: str, final_path: str | None = None, app: str = "", url: str = "",
               limit_s: float | None = MAX_S, log=print) -> dict:
    """One screen recording (and the posted vlog, if given) -> its record."""
    w0, h0, dur = probe(path)
    rec = {"v": VERSION, "id": id, "creator": creator, "app": app, "duration": _r(dur),
           "read_s": _r(min(dur, limit_s) if limit_s else dur), **({"url": url} if url else {})}
    g = study(path, (w0, h0), limit_s)
    hs, ws = g.shape[1:]
    found = windows(*playing(g))
    if not found:
        rec["error"] = "no preview window found"
        log(f"  {rec['error']}")
        return rec
    boxes = [refine(g, box, frames) for box, frames in found]
    aways = [layout(g, b, frames) for b, (_, frames) in zip(boxes, found)]
    away = np.logical_and.reduce(aways)                     # away from every viewer's screen
    rec["away"] = _r(away.mean())
    rec["previews"] = [[_r(b[0] / ws), _r(b[1] / hs), _r(b[2] / ws), _r(b[3] / hs)] for b in boxes]
    rec["preview"] = rec["previews"][0]
    mons = read_regions(path, [_to_source(b, (w0, h0), (hs, ws)) for b in boxes], limit_s)
    aws = [away_at(aw, len(mon)) for mon, aw in zip(mons, aways)]
    pbs, view = [], []
    for k, (mon, aw) in enumerate(zip(mons, aws)):
        for a, b in playbacks(mon, aw):
            pbs.append((a, b))
            view.append(k)
    order = sorted(range(len(pbs)), key=lambda i: (pbs[i][0], view[i]))
    pbs, view = [pbs[i] for i in order], [view[i] for i in order]
    fr = lambda i: mons[view[i]][pbs[i][0]:pbs[i][1]]
    rec["playbacks"] = [[_r(a / READ_FPS), _r(b / READ_FPS), *([k] if len(mons) > 1 else [])]
                        for (a, b), k in zip(pbs, view)]
    # how the preview was used: how long a play ran, and how much of the time the editor's screen
    # was up the busiest viewer stood still (paused, or between plays)
    lens = [(b - a) / READ_FPS for a, b in pbs]
    inplay = [np.zeros(len(m), bool) for m in mons]
    for (a, b), k in zip(pbs, view):
        inplay[k][a:b] = True
    busiest = int(np.argmax([x.sum() for x in inplay]))
    up = int((~aws[busiest]).sum())
    rec["play"] = {"median_s": _r(np.median(lens)) if lens else None, "longest_s": _r(max(lens)) if lens else None,
                   "still": _r(1 - inplay[busiest].sum() / up) if up else None}
    log(f"  {len(boxes)} viewer{'s' * (len(boxes) != 1)} at {rec['previews']}, {len(pbs)} playbacks"
        + (f" (median {rec['play']['median_s']:.1f} s)" if lens else "")
        + f", {100 * rec['away']:.0f}% of the time away"
        + (f", the preview still {100 * rec['play']['still']:.0f}% of the time on the editor's screen"
           if rec["play"]["still"] is not None else ""))
    if not pbs:
        rec["error"] = "nothing played in the preview"
        return rec
    srcs = [P.source(Clip(fr(i), READ_FPS), str(i)) for i in range(len(pbs))]

    def bridge(p: int, i: int) -> bool:
        """A short gap between playbacks p and i of one viewer that opens on a cut."""
        k, b, a = view[p], pbs[p][1], pbs[i][0]
        if not 0 < a - b <= GAP_S * READ_FPS or b >= len(mons[k]) or aws[k][b:a].any():
            return False
        two = P.pictures(mons[k][[b - 1, b]])[:, 0]
        return float(two[0] @ two[1]) < CUT_SIM

    # what each stretch is checked against: every playback's pictures (whose they are), and the
    # preview's pictures outside playbacks while the editor's screen was up (when)
    played = np.concatenate([s.desc for s in srcs])
    owner = np.concatenate([np.full(len(s.desc), i) for i, s in enumerate(srcs)])
    still_at, still = [], []
    for k, mon in enumerate(mons):
        idx = np.flatnonzero(~aws[k] & ~inplay[k])[::STILL_EVERY]
        still_at.append(idx)
        still.append(_pictures(mon[idx], P.SCALES))

    best, tried = None, []
    for c in _candidates(path, (w0, h0), g, away, lambda k: mons[k], pbs, view, final_path, log, bridge):
        fin = Clip(c["frames"], c["fps"])
        use = [s if int(s.id) not in c["own"] else P.Source(s.id, s.duration, s.times[:0], s.desc[:0])
               for s in srcs]
        shots = _match(fin, _shots_cuts(c["frames"], c["fps"]), use)
        # the host talking before or after the vlog is shown runs on from it, away from the editor
        hit = [k for k, x in enumerate(shots) if x.get("clip") is not None]
        lo, hi = (hit[0], hit[-1]) if hit else (0, len(shots) - 1)
        part = shots[lo:hi + 1]
        span = part[-1]["b"] - part[0]["a"] if part else 0.0
        cov = P.coverage(part) if span >= SPAN_MIN_S else 0.0
        # how much of it the preview showed at all: not in the playbacks it may be matched against,
        # not in its own seconds of the recording (a posted vlog has none)
        mine = (lambda at: np.zeros(len(at), bool)) if c["source"] == "posted" else \
            (lambda at: (at >= c["t0"] * READ_FPS) & (at < c["t1"] * READ_FPS))
        sn = how_seen(_probe(c["frames"], c["fps"]), played[~np.isin(owner, list(c["own"]))],
                  np.concatenate([p[~mine(at)] for at, p in zip(still_at, still)]))
        tried.append({"source": c["source"], "t0": _r(c["t0"], 1), "t1": _r(c["t1"], 1), "shots": len(shots),
                      "found": _r(P.coverage(shots)), "cover": _r(cov), **sn})
        log(f"  {c['source']} {c['t0']:.0f}-{c['t1']:.0f} s: {len(shots)} shots, "
            f"{100 * P.coverage(shots):.0f}% found in the playbacks"
            + (f", {100 * cov:.0f}% of the {span:.0f} s from the first found to the last" if hit else "")
            + f"; its pictures {100 * sn['played']:.0f}% in the playbacks, {100 * sn['preview']:.0f}% in the "
              f"preview at all, {100 * sn['near']:.0f}% nearly")
        if best is None or cov > best[1]:
            best = (c, cov, shots, lo, hi)
    rec["tried"] = tried
    if best is None or best[1] < MIN_COVER:
        code, words = why(tried)
        rec["error"] = "the finished vlog wasn't found in the playbacks"
        rec["why"] = code
        rec["cover"] = _r(best[1]) if best else 0.0
        log(f"  {rec['error']}: {words}")
        return rec
    c, cov, every, lo, hi = best
    off = every[lo]["a"]
    shots = [dict(x, a=_r(x["a"] - off), b=_r(x["b"] - off)) for x in every[lo:hi + 1]]
    rec["final"] = {"source": c["source"], "t0": _r(c["t0"] + off), "t1": _r(c["t0"] + every[hi]["b"]),
                    "cover": _r(cov), "shots": len(shots)}

    # the recording's own speed: playback seconds per clip second, from what most shots agree on
    sp = [s["speed"] for s in shots if s.get("clip") is not None]
    rate = float(np.exp(np.median(np.log(sp))))
    rec["rate"] = _r(rate)
    clips: dict[int, dict] = {}
    for k, s in enumerate(shots):
        if s.get("clip") is None:
            continue
        pi = int(s["clip"])
        a, b = pbs[pi]
        length = (b - a) / READ_FPS / rate
        cl = clips.setdefault(pi, {"playback": pi, "t0": _r(a / READ_FPS), "t1": _r(b / READ_FPS),
                                   "length": _r(length), "kept": [], **({"view": view[pi]} if len(mons) > 1 else {})})
        e = s["speed"] / rate                              # clip seconds per finished-vlog second
        # a finished vlog read off the recording starts and ends where the study's half-second
        # frames say: its first shot's cut in and its last shot's cut out may be lost
        cut = c["source"] == "shown" and (k + lo == 0 or k + lo == len(every) - 1)
        cl["kept"].append({"in": _r(s["src_in"] / rate), "out": _r(s["src_out"] / rate), "shot": k,
                           "at": s["a"], "speed": _r(e, 2), "steady": abs(math.log(e)) <= math.log(1 + SPEED_OFF),
                           "share": s["share"], "sim": s["sim"], **({"cut_off": True} if cut else {})})
    for pi, cl in clips.items():
        cl["kept"].sort(key=lambda x: x["in"])
        cl["grid"] = _grid(fr(pi), rate, cl["length"])

    # every time a clip played, on its own clock: a kept clip's clock is its widest playback
    tl = _back_to_back(pbs, view, bridge)
    order = sorted(clips)
    ksrc = [srcs[pi] for pi in order]

    def look(i, at=None):
        a, b = pbs[i]
        row = {"t0": _r(a / READ_FPS), "t1": _r(b / READ_FPS), "in": None, "out": None, "timeline": i in tl}
        if at is not None:
            row.update({"in": _r(at["src_in"] / rate), "out": _r(at["src_out"] / rate)})
        return row

    for pi, cl in clips.items():
        cl["looks"] = []
    loose = []
    for i, (a, b) in enumerate(pbs):
        if i in clips:
            clips[i]["looks"].append(dict(look(i), **{"in": 0.0, "out": clips[i]["length"]}))
            continue
        at = _place(fr(i), ksrc) if ksrc else None
        if at is None:
            loose.append(i)
        else:
            clips[int(at["clip"])]["looks"].append(look(i, at))

    kept_pics = [srcs[pi].desc[:, 0] for pi in clips]
    sources = {view[pi] for pi in clips}                 # the viewers the kept clips played in
    dropped, seen = [], []
    for i in loose:
        a, b = pbs[i]
        length = (b - a) / READ_FPS / rate
        if i in c["own"]:
            continue                                     # the finished vlog itself
        if view[i] not in sources:
            continue                                     # the edit played back in the other viewer
        pic = srcs[i].desc[:, 0]
        if any(_same_as(pic, k) for k in kept_pics):
            continue                                     # part of a kept clip it couldn't be placed in
        j = next((j for j, s in enumerate(seen) if _same_as(pic, s)), None)
        if j is not None:                                # a clip left out, looked at again
            dropped[j]["looks"].append(look(i, _place(fr(i), [srcs[dropped[j]["playback"]]])))
            continue
        if length < DROP_MIN_S:
            continue
        seen.append(pic)
        dropped.append({"playback": i, "t0": _r(a / READ_FPS), "t1": _r(b / READ_FPS), "length": _r(length),
                        "looks": [dict(look(i), **{"in": 0.0, "out": _r(length)})],
                        "grid": _grid(fr(i), rate, length), **({"view": view[i]} if len(mons) > 1 else {})})
    for x in [*clips.values(), *dropped]:
        x["looks"].sort(key=lambda l: l["t0"])
    rec["clips"] = sorted(clips.values(), key=lambda x: x["t0"])
    rec["dropped"] = dropped
    if len(mons) > 1:                                    # the preview is the viewer the clips played in
        rec["preview"] = rec["previews"][max(sources, key=lambda k: sum(view[pi] == k for pi in clips))]
    rec["shots"] = [{"a": s["a"], "b": s["b"], "playback": None if s.get("clip") is None else int(s["clip"])}
                    for s in shots]
    n_k = sum(len(x["kept"]) for x in rec["clips"])
    log(f"  {len(rec['clips'])} clips kept ({n_k} windows), {len(dropped)} played and dropped, "
        f"recording at {1 / rate:.1f}x")
    return rec


def save(rec: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, separators=(",", ":")))


def load_records(folder: Path | None = None) -> list[dict]:
    folder = folder or OUT
    out = []
    for p in sorted(folder.glob("*.json")) if folder.exists() else []:
        try:
            r = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        if r.get("v") == VERSION:
            out.append(r)
    return out


def needs(row: dict, folder: Path | None = None) -> bool:
    try:
        return json.loads(((folder or OUT) / f"{row['id']}.json").read_text()).get("v") != VERSION
    except (OSError, ValueError):
        return True


# --------------------------------------------------------------------------
# a window of a clip, as either side of the pipeline sees it
# --------------------------------------------------------------------------

@dataclass
class Readings:
    """A clip's once-a-second readings on its own clock: centres k + 0.5,
    movement scaled by the clip's most (as select.busiest does)."""
    lo: float
    hi: float
    t_mot: np.ndarray
    mot: np.ndarray
    t_sub: np.ndarray
    sub: np.ndarray
    edge: np.ndarray


def readings(motion, subject, edge, lo: float, hi: float, base: float = 0.0) -> Readings | None:
    """Second k of the series is the clip moment base + k + 0.5; only the
    seconds inside lo..hi are kept."""
    t_m = np.array([base + k + 0.5 for k, v in enumerate(motion) if v is not None], dtype=np.float64)
    m = np.array([float(v) for v in motion if v is not None], dtype=np.float64)
    n = min(len(subject), len(edge))
    t_s = base + np.arange(n) + 0.5
    s = np.array([0.0 if v is None else float(v) for v in subject[:n]], dtype=np.float64)
    e = np.array([0.0 if v is None else float(v) for v in edge[:n]], dtype=np.float64)
    km, ks = (t_m >= lo) & (t_m <= hi), (t_s >= lo) & (t_s <= hi)
    t_m, m, t_s, s, e = t_m[km], m[km], t_s[ks], s[ks], e[ks]
    if len(t_s) < 1:
        return None
    if len(m):
        m = m / (m.max() + 1e-6)
    return Readings(lo, hi, t_m, m, t_s, s, e)


def _at(t: np.ndarray, x: np.ndarray, at: np.ndarray, inside: bool = False) -> np.ndarray:
    """The series read at `at` between its readings; with `inside`, NaN
    outside the first and last reading (a held end value would say "near
    the clip's start" by itself)."""
    at = np.asarray(at, dtype=np.float64)
    if not len(t):
        return np.full(at.shape, np.nan)
    v = np.interp(at, t, x)
    return np.where((at >= t[0] - 1e-9) & (at <= t[-1] + 1e-9), v, np.nan) if inside else v


def interest(R: Readings) -> tuple[np.ndarray, np.ndarray]:
    """select.busiest's interest (subject + half the movement), per second."""
    mot = _at(R.t_mot, R.mot, R.t_sub) if len(R.t_mot) else np.zeros(len(R.t_sub))
    return R.t_sub, R.sub + 0.5 * mot


def rule_start(R: Readings, w: float) -> float:
    """select.window's rule on these readings: past the clip's first
    EDGE_S, the busiest second in the middle of the window."""
    lo, hi = R.lo, R.hi
    if hi - lo >= w + EDGE_S:
        lo += EDGE_S
    a, b = lo + LEAD_IN * w, hi - (1 - LEAD_IN) * w
    ts, it = interest(R)
    ok = (ts >= a) & (ts <= b)
    t = float(ts[int(np.argmax(np.where(ok, it, -1)))]) if ok.any() else (a + b) / 2
    return float(np.clip(t - LEAD_IN * w, lo, hi - w))


def features(R: Readings, starts: np.ndarray, w: float) -> np.ndarray:
    """(n, len(NAMES)) readings of the windows starting at `starts`; NaN
    where the second around a reading isn't inside the clip."""
    s = np.asarray(starts, dtype=np.float64)
    e = s + w

    def room(at):
        return (at - 0.5 >= R.lo - 1e-9) & (at + 0.5 <= R.hi + 1e-9)

    def mot(at):
        return np.where(room(at), _at(R.t_mot, R.mot, at, inside=True), np.nan)

    def sub(x, at):
        return np.where(room(at), _at(R.t_sub, x, at, inside=True), np.nan)

    def held(t, x):
        inner = np.linspace(0, 1, 9)[None, :] * w + s[:, None]      # (n, 9) moments inside the window
        return _at(t, x, inner.ravel(), inside=True).reshape(inner.shape).mean(axis=1)   # NaN if any is

    held_m, held_s = held(R.t_mot, R.mot), held(R.t_sub, R.sub)
    ts, it = interest(R)
    top = it.max() if len(it) else 0.0
    peak = np.array([(it[(ts >= a) & (ts <= b)].max() if ((ts >= a) & (ts <= b)).any() else 0.0) / (top + 1e-6)
                     for a, b in zip(s, e)])
    cols = [mot(s - 0.5), mot(s + 0.5), mot(e - 0.5), mot(e + 0.5),
            sub(R.sub, s + 0.5), sub(R.sub, e - 0.5), sub(R.edge, s + 0.5), sub(R.edge, e - 0.5),
            held_m, held_s, peak]
    return np.stack(cols, axis=1)


def matrix(R: Readings, starts, w: float, rule: float, keep: int | None = None):
    """(starts, readings, rule score) for one choice. A reading some windows
    lack (no room for it in the clip): with `keep` (the editor's own, when
    learning) those windows are dropped if MIN_CANDS remain with the
    editor's among them -- which windows have room depends on where they
    sit, never on what's there; otherwise, and always in Make, that
    reading is left out for every window (cuts.matrix's rule)."""
    starts = np.asarray(starts, dtype=np.float64)
    X = features(R, starts, w)
    gone = np.isnan(X)
    some = gone.any(axis=0) & ~gone.all(axis=0)
    if keep is not None and some.any():
        need = some & ~gone[keep]                 # readings the editor's own window has
        ok = ~gone[:, need].any(axis=1)
        if ok.sum() >= MIN_CANDS:
            starts, X = starts[ok], X[ok]
    X[:, np.isnan(X).any(axis=0)] = 0.0
    return starts, X, -np.abs(starts - rule)


def choices(rec: dict) -> list[dict]:
    """Every kept window of a clip that had room around it -> a choice
    among the clip's other windows of its length. Windows another kept
    part of the same clip covers aren't counted against it. Not counted: a
    shot the editor sped up or slowed (its length in the clip is a guess),
    one the recording's edge cut off, and one without ROOM around it in
    what played."""
    from .cuts import creator_key
    out = []
    for cl in rec.get("clips") or []:
        L = float(cl["length"])
        g = cl.get("grid") or {}
        R = readings(g.get("motion") or [], g.get("subject") or [], g.get("edge") or [], 0.0, L)
        if R is None:
            continue
        for k in cl["kept"]:
            a, b = float(k["in"]), float(k["out"])
            w = b - a
            if not k.get("steady") or k.get("cut_off") or w < MIN_W or a < ROOM[0] or L - b < ROOM[1]:
                continue
            ts = np.round(np.arange(0.0, L - w + 1e-6, STEP), 3)
            others = [(float(o["in"]), float(o["out"])) for o in cl["kept"] if o is not k]
            ok = np.array([all(min(t + w, ob) - max(t, oa) <= 0.5 * w for oa, ob in others) for t in ts])
            ts = np.r_[a, ts[ok & (np.abs(ts - a) > 1e-6)]]           # the editor's own first
            if (np.abs(ts - a) > HIT + 1e-6).sum() < MIN_CANDS:
                continue
            rule = rule_start(R, w)
            ts, X, rs = matrix(R, ts, w, rule, keep=0)
            middle = -np.abs(ts - (L - w) / 2)
            out.append({"ts": ts, "true": a, "X": X, "rule": rs, "middle": middle, "w": w, "L": L,
                        "creator": creator_key(rec.get("creator") or rec.get("id") or ""), "id": rec.get("id")})
    return out


# --------------------------------------------------------------------------
# the scorer, tested on creators it never saw
# --------------------------------------------------------------------------

def fit(gs: list[dict], l2: float = L2) -> dict:
    from .cuts import _newton
    allx = np.vstack([g["X"] for g in gs])
    mu, sd = allx.mean(axis=0), allx.std(axis=0)
    sd[sd < 1e-9] = 1.0
    data = [((g["X"] - mu) / sd, int(np.argmin(np.abs(g["ts"] - g["true"])))) for g in gs]
    w = _newton(data, l2)
    return {"v": VERSION, "names": list(NAMES), "mean": mu.tolist(), "std": sd.tolist(), "w": w.tolist()}


def score(model: dict, X: np.ndarray) -> np.ndarray:
    return ((X - np.asarray(model["mean"])) / np.asarray(model["std"])) @ np.asarray(model["w"])


WAYS = ("model", "rule", "middle", "chance")


def evaluate(recs: list[dict], seed: int = 0) -> dict:
    from .cuts import rank
    gs = [g for r in recs for g in choices(r)]
    creators = sorted({g["creator"] for g in gs})
    for c in creators:
        train_on = [g for g in gs if g["creator"] != c]
        if not train_on:
            continue
        mdl = fit(train_on)
        for g in gs:
            if g["creator"] == c:
                g["rank"] = {"model": rank(score(mdl, g["X"]), g["ts"], g["true"]),
                             "rule": rank(g["rule"], g["ts"], g["true"]),
                             "middle": rank(g["middle"], g["ts"], g["true"]), "chance": 0.5}
    gs = [g for g in gs if "rank" in g and g["rank"]["model"] is not None]
    out = {"choices": len(gs), "creators": len({g["creator"] for g in gs}), "videos": len(recs)}
    if not gs:
        return out
    out["rank"] = {w: round(float(np.mean([g["rank"][w] for g in gs])), 4) for w in WAYS}
    best = max(("rule", "middle", "chance"), key=lambda w: out["rank"][w])
    by: dict[str, list[float]] = {}
    for g in gs:
        by.setdefault(g["creator"], []).append(g["rank"]["model"] - g["rank"][best])
    names = sorted(by)
    rng = random.Random(seed)
    diffs = []
    for _ in range(BOOT if len(names) > 1 else 0):
        pick = [by[rng.choice(names)] for _ in names]
        diffs.append(sum(map(sum, pick)) / sum(map(len, pick)))
    out["against"] = best
    out["gain"] = round(out["rank"]["model"] - out["rank"][best], 4)
    out["gain_low"] = round(float(np.percentile(diffs, 2.5)), 4) if diffs else None
    out["gain_high"] = round(float(np.percentile(diffs, 97.5)), 4) if diffs else None
    return out


def wins(rep: dict) -> bool:
    """Trusted only when it beats the best of the rule, the middle and
    chance on creators it never saw, the bootstrap's low end above zero,
    over enough creators and choices to mean something. Chance counts: a
    playback starts where the editor clicked, which can make both rules
    look worse than they are on a clip as filmed."""
    return bool(rep.get("choices", 0) >= MIN_DECISIONS and rep.get("creators", 0) >= MIN_CREATORS
                and rep.get("gain_low") is not None and rep["gain_low"] > 0)


def first_look(clip: dict) -> float:
    """When the editor first played a clip on its own (the timeline playing
    through doesn't count, unless that's all there is)."""
    ls = clip.get("looks") or []
    own = [float(l["t0"]) for l in ls if not l.get("timeline")]
    return min(own or [float(l["t0"]) for l in ls] or [float(clip.get("t0") or 0.0)])


def sequence(rec: dict) -> list[int]:
    """The kept clips (by playback) in the finished vlog's order, a clip
    held over a cut counted once."""
    seq = [s["playback"] for s in rec.get("shots") or [] if s.get("playback") is not None]
    return [p for k, p in enumerate(seq) if k == 0 or p != seq[k - 1]]


def rule_window(clip: dict, w: float) -> float | None:
    """Where select.window's rule would start a `w`-second window of this
    clip as it played."""
    L = float(clip["length"])
    g = clip.get("grid") or {}
    R = readings(g.get("motion") or [], g.get("subject") or [], g.get("edge") or [], 0.0, L)
    return None if R is None or L - w < 0 else rule_start(R, w)


def order_of(rec: dict) -> dict:
    """The finished vlog's order against the order the editor first played
    the clips: neighbours kept in that order, the opening taken from the
    second half of what they played, clips used twice apart."""
    first = {cl["playback"]: first_look(cl) for cl in rec.get("clips") or [] if cl.get("playback") is not None}
    seq = [p for p in sequence(rec) if p in first]
    pairs = list(zip(seq, seq[1:]))
    played = sorted(first, key=first.get)
    return {"in_order": [first[x] < first[y] for x, y in pairs],
            "opens_late": (played.index(seq[0]) >= len(played) / 2) if len(played) >= 3 and seq else None,
            "returns": sum(seq.count(p) >= 2 for p in set(seq))}


def habits(recs: list[dict]) -> dict:
    """What the recordings show about editors' hands, whatever the scorer
    makes of it: how much of a clip they keep, and where; how often they
    look at a clip; the order they put the vlog in; how far Make's rule
    would cut in from them."""
    kept_share, kept_s, where, pieces, sped = [], [], [], [], 0
    n_clips = n_drop = 0
    in_order, opens_late, returns, looks, back, rule_off = [], [], 0, [], [], []
    for r in recs:
        n_drop += len(r.get("dropped") or [])
        if r.get("clips"):
            o = order_of(r)
            in_order += o["in_order"]
            returns += o["returns"]
            if o["opens_late"] is not None:
                opens_late.append(o["opens_late"])
            back.append(any(l.get("timeline") for cl in r["clips"] for l in cl.get("looks") or []))
        for cl in r.get("clips") or []:
            n_clips += 1
            L = float(cl["length"])
            ks = cl["kept"]
            pieces.append(len(ks))
            sped += sum(not k.get("steady") for k in ks)
            if cl.get("looks"):
                looks.append(sum(not l.get("timeline") for l in cl["looks"]))
            tot = sum(float(k["out"]) - float(k["in"]) for k in ks)
            if L > 0:
                kept_share.append(min(1.0, tot / L))
            for k in ks:
                w = float(k["out"]) - float(k["in"])
                kept_s.append(w)
                if L - w > 0.5:
                    where.append(float(k["in"]) / (L - w))
                if k.get("steady") and not k.get("cut_off") and w >= MIN_W:
                    t = rule_window(cl, w)
                    if t is not None:
                        rule_off.append(abs(t - float(k["in"])))
    q = lambda xs: [round(float(np.percentile(xs, p)), 3) for p in (25, 50, 75)] if xs else None
    share = lambda xs: round(float(np.mean(xs)), 3) if xs else None
    return {"recordings": len(recs), "read": sum("error" not in r for r in recs), "clips_kept": n_clips,
            "clips_dropped": n_drop, "kept_share": q(kept_share), "kept_s": q(kept_s), "where": q(where),
            "two_or_more": round(float(np.mean([p >= 2 for p in pieces])), 3) if pieces else None,
            "speed_changed": sped, "in_order": share(in_order), "pairs": len(in_order),
            "opens_late": share(opens_late), "returns": returns, "looks": q(looks),
            "looked_again": share([n >= 2 for n in looks]), "watched_back": share(back),
            "rule_off": q(rule_off), "rule_near": share([x <= 0.5 for x in rule_off]), "windows": len(rule_off),
            "not_read": not_read(recs)}


ERRORS = {"no preview window found": "no_preview", "nothing played in the preview": "nothing_played"}
WHY_SAY = {"never_shown": "its pictures never showed in the preview",
           "looks_different": "they showed there only roughly (graded or framed differently)",
           "shown_still": "they showed mostly while the preview stood still",
           "not_followed": "they played, but not in runs the matcher could follow",
           "no_stretch": "nothing long enough to be the finished vlog",
           "no_preview": "no preview window found", "nothing_played": "nothing played in the preview",
           "unread": "the recording couldn't be read"}


def not_read(recs: list[dict]) -> dict[str, int]:
    """Recordings that gave no clips, by why (WHY_SAY), most first."""
    out: dict[str, int] = {}
    for r in recs:
        if "error" in r:
            k = r.get("why") or ERRORS.get(r["error"], "unread")
            out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items(), key=lambda x: -x[1]))


def train(folder: Path | None = None, model_path: Path | None = None, report_path: Path | None = None,
          log=print) -> dict | None:
    folder, model_path, report_path = folder or OUT, model_path or MODEL, report_path or REPORT
    recs = load_records(folder)
    if not recs:
        log(f"no records in {folder}: run `python -m taste.collect --only tutorials` on the Mac first")
        return None
    rep = evaluate(recs)
    gs = [g for r in recs for g in choices(r)]
    model = fit(gs) if gs else {"v": VERSION, "names": list(NAMES)}
    model.update(trained=time.strftime("%Y-%m-%d"), report=rep, habits=habits(recs), trusted=wins(rep))
    model_path.parent.mkdir(parents=True, exist_ok=True)
    model_path.write_text(json.dumps(model, indent=1))
    text = describe_report(model)
    report_path.write_text(text)
    log(text)
    _cache.clear()
    return model


def _pct(x) -> str:
    return "-" if x is None else f"{100 * x:.1f}%"


def describe_report(model: dict) -> str:
    rep, h = model.get("report") or {}, model.get("habits") or {}
    lines = [f"# Where editors cut inside a clip, from {h.get('read', 0)} of {h.get('recordings', 0)} "
             f"screen recordings ({model.get('trained', '')})", ""]
    if h.get("not_read"):
        lines += ["- Gave nothing to learn from: " + "; ".join(f"{n} ({WHY_SAY.get(k, k)})"
                                                         for k, n in h["not_read"].items()) + ".", ""]
    if h.get("clips_kept"):
        ks, kw, wh = h.get("kept_share") or [None] * 3, h.get("kept_s") or [None] * 3, h.get("where") or [None] * 3
        lines += [f"- {h['clips_kept']} clips kept, {h['clips_dropped']} played and dropped.",
                  f"- Of a clip they played, editors kept {_pct(ks[1])} (half the clips between "
                  f"{_pct(ks[0])} and {_pct(ks[2])}); a kept window ran {kw[1]:.1f} s (median).",
                  f"- {_pct(h.get('two_or_more'))} of kept clips gave two windows or more; "
                  f"{h.get('speed_changed', 0)} windows were sped up or slowed.",
                  f"- Where the window started, from 0 (the clip's start) to 1 (its end): median {wh[1]}, "
                  f"quartiles {wh[0]}-{wh[2]}. Only a hint: a playback starts and stops where the editor clicked.",
                  ""]
        lk, ro = h.get("looks") or [None] * 3, h.get("rule_off") or [None] * 3
        lines += ["How they worked:",
                  f"- A kept clip was played on its own {'-' if lk[1] is None else f'{lk[1]:g}'} time(s) (median); "
                  f"{_pct(h.get('looked_again'))} were played on their own twice or more.",
                  f"- {_pct(h.get('watched_back'))} of the recordings show the editor playing the timeline "
                  "through, watching the edit back.",
                  f"- Of {h.get('pairs', 0)} neighbouring shots in the vlogs, {_pct(h.get('in_order'))} come in the "
                  "order the editor first played their clips; the rest were moved.",
                  f"- {_pct(h.get('opens_late'))} of the vlogs open on a clip from the second half of what the "
                  f"editor played; {h.get('returns', 0)} clips come back later in the same vlog.",
                  f"- Make's rule would start its window within 0.5 s of the editor's on {_pct(h.get('rule_near'))} "
                  f"of {h.get('windows', 0)} windows (median {ro[1]} s away).",
                  ""]
    if rep.get("choices"):
        r = rep["rank"]
        lines += [f"On {rep['choices']} choices by {rep['creators']} creators the scorer never saw, how often the "
                  "editor's own window ranks above another more than 0.3 s away (50% = chance):",
                  f"- scorer {_pct(r['model'])}, Make's rule {_pct(r['rule'])}, the clip's middle {_pct(r['middle'])}",
                  f"- against the better of those ({rep['against']}): {100 * rep['gain']:+.1f} points, "
                  f"95% from {100 * (rep.get('gain_low') or 0):+.1f} to {100 * (rep.get('gain_high') or 0):+.1f}",
                  f"- trusted in Make: {'yes' if model.get('trusted') else 'no'} (needs {MIN_CREATORS}+ creators, "
                  f"{MIN_DECISIONS}+ choices and the low end above zero)", ""]
        if model.get("w"):
            w = np.asarray(model["w"])
            order = np.argsort(-np.abs(w))[:4]
            lines.append("Leans: " + "; ".join(f"{SAY[NAMES[i]]} {w[i]:+.2f}" for i in order))
    else:
        lines.append("No window had room around it to learn from yet.")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# Make: where in a clip to take a window
# --------------------------------------------------------------------------

_cache: dict = {}


def load(path: Path | None = None) -> dict | None:
    path = path or MODEL
    try:
        st = path.stat().st_mtime
    except OSError:
        return None
    if _cache.get("at") != (str(path), st):
        try:
            m = json.loads(path.read_text())
        except (OSError, ValueError):
            m = None
        _cache.update(at=(str(path), st), model=m if m and m.get("v") == VERSION and m.get("w") else None)
    return _cache["model"]


def place(rec: dict, start: float, end: float, want: float, lo: float, hi: float, around: float | None = None,
          model: dict | None = None) -> float | None:
    """Where a `want`-second window of the clip shot start..end should
    begin, within lo..hi, as the editors in the recordings would take it
    (their scorer over the clip's index readings), among the windows with
    every reading around them. `around`: the rule's own start, kept on a
    tie. None when the scorer isn't trusted, there's no choice, or the
    clip has no readings."""
    mdl = model if model is not None else load()
    if not mdl or not mdl.get("trusted") or hi - lo < want + STEP - 1e-9:
        return None
    sig = rec.get("signals") or {}
    mo, su, ed = sig.get("motion") or [], sig.get("subject") or [], sig.get("edge") or []
    n = min(len(mo), len(su), len(ed))
    # the index's first second copies the second's movement (nothing a second earlier to
    # compare with); the recordings have none there, and neither does this
    R = readings([None, *mo[1:n]] if n else [], su[:n], ed[:n], float(start), float(end))
    if R is None:
        return None
    return pick(R, want, lo, hi, float(around) if around is not None else rule_start(R, want), mdl)


def pick(R: Readings, want: float, lo: float, hi: float, rule: float, mdl: dict) -> float | None:
    """The scorer's start for a `want`-second window inside lo..hi of these
    readings, the rule's start kept on a tie; None without two windows it
    can read whole."""
    if hi - lo < want + STEP - 1e-9:
        return None
    starts = np.round(np.arange(lo, hi - want + 1e-6, STEP), 3)
    starts = np.unique(np.append(starts, round(float(np.clip(rule, lo, hi - want)), 3)))
    X = features(R, starts, want)
    # only windows it can read whole, as every window it learnt from was (ROOM); a clip
    # too short for one is left to the rule
    whole = ~np.isnan(X[:, ~np.isnan(X).all(axis=0)]).any(axis=1)
    if whole.sum() < 2:
        return None
    starts, X = starts[whole], np.nan_to_num(X[whole])
    sc = score(mdl, X) - 1e-6 * np.abs(starts - rule)              # a tie keeps the rule's choice
    return float(starts[int(np.argmax(sc))])


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m taste.tutorial")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("train", help="test on unseen creators against Make's rule, then fit on all")
    rd = sub.add_parser("read", help="read one screen recording into a record (prints a summary)")
    rd.add_argument("path")
    rd.add_argument("--final", help="the finished vlog, when it's a file of its own")
    rd.add_argument("--id", default="T000")
    rd.add_argument("--creator", default="someone")
    rd.add_argument("--save", action="store_true")
    sh = sub.add_parser("show", help="draw the records as a replay page (taste/tutorials/replay.html)")
    sh.add_argument("ids", nargs="*", help="only these recordings (default: every one read)")
    sh.add_argument("--out", help="where to write the page")
    a = ap.parse_args(argv)
    if a.cmd == "show":
        from . import replay
        recs = [r for r in load_records() if not a.ids or r.get("id") in a.ids]
        if not recs:
            print(f"no records in {OUT}: run `python -m taste.collect --only tutorials` first")
            return
        out = Path(a.out) if a.out else OUT / "replay.html"
        replay.write(recs, out, model=load())
        print(f"{out}  ({len(recs)} recording{'s' * (len(recs) != 1)}; open it in a browser)")
        return
    if a.cmd == "read":
        rec = read_video(a.path, id=a.id, creator=a.creator, final_path=a.final)
        print(f"{len(choices(rec))} choices to learn from")
        if a.save:
            save(rec, OUT / f"{a.id}.json")
        return
    train()


if __name__ == "__main__":
    main()
