"""A finished video file, read once: what it shows and how it sounds.

Everything else in cutgrammar measures footage on its way *into* an edit.
This reads what came *out* -- the file a creator is about to post -- and
answers the questions an editor asks of a render before it leaves the
room: is any of it black, does the picture stick, did a cut land on its
frame, is the sound clipped, silent, clicking?

The file is decoded once. The picture comes through one pipe at a small
size (the long side `LONG` pixels) and is reduced as it streams to a few
numbers per frame plus a coarse grey grid; only the frames a caller names
in `keep` are held whole. The sound comes through a second pipe at its own
rate and is reduced the same way, to short windows. So a ten-minute vlog
costs megabytes, not gigabytes, and every rule below reads those small
arrays -- none goes back to the file.

The measures here are general: they need no knowledge of the edit. What
*should* be black or silent (a fade, a gap, a held frame) is the edit's
business; web/backend/shipcheck.py holds those against the plan.

Every limit is a prior.
"""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass, field

import numpy as np

from . import media

LONG = 320        # analysis size: the frame's long side, in pixels
CELL = 10         # grid cells are CELL x CELL analysis pixels (32x18 for 16:9)
SR = 48000
WIN_S = 0.01      # sound windows: level, peak, clipped samples
FINE_S = 0.001    # fine sound windows: the size of a step between samples

# A frame is black when nearly all of it is: a caption drawn over a black
# frame, or a sliver of picture, doesn't make it footage.
BLACK = 20        # a grid cell at or under this (0-255) is black
BLACK_SHARE = 0.9
# Two frames are the same picture when the grid barely moves. An encoder
# repeats a held frame almost exactly; real footage, even on a tripod,
# carries sensor noise and so never quite does.
SAME = 0.12       # mean grid change (0-255) at or under this: the same frame
# A waveform cut off at the top is heard as a crackle. In plain PCM that is
# samples at full scale, several within a hundredth of a second (one stray
# peak is not). A lossy codec hands the same flat top back lower than full
# scale -- AAC returns a top clipped at 1.0 as a plateau near 0.93 -- so a
# plateau counts too: FLAT_RUN samples that barely move, loud, with a steep
# way in or out. The steep edge is what a clipped top has and the crest of
# a clean bass note, which is just as flat, doesn't.
CLIP_AT = 0.985
CLIP_RUN = 3
FLAT = 0.006          # samples closer than this are the same level
FLAT_RUN = 12
FLAT_LOUD = 0.5       # a plateau quieter than this isn't a cut-off top
FLAT_EDGE = (8, 0.1)  # ...and this many samples outside it the wave is at least this far away
# A levelled mix is loud: a crest of bass with a little treble on it sits
# loud and nearly still with a steep way out, and was read as cut off
# (bench 2026-12-07: 56 a minute on a clean, limited song, against 258 on
# the same song clipped). Under FLAT_HIGH a plateau must be truly level
# across its whole run, as a cut top is and a rounded crest isn't. [priors]
FLAT_HIGH = 0.85
FLAT_SPAN = 0.008
# ...and has company: a clipped recording turned down is cut off on crest
# after crest, while a level crest of a clean mix comes alone (bench
# 2026-12-07, cycle 4: one 13-sample crest at -3.6 dB in a short whose mix
# never passed -1.8 dB). Under FLAT_HIGH, a plateau with no other within
# FLAT_NEAR_S is not called cut off. [prior]
FLAT_NEAR_S = 0.25
FLAT_SR = 48000
SILENT_DB = -70.0  # under this a window is digital silence, not a quiet room


@dataclass
class Rendered:
    path: str
    w: int                  # display size (rotation and pixel shape applied)
    h: int
    fps: float              # the rate the file declares
    n: int                  # frames actually decoded
    video_s: float          # the picture's length as the container gives it
    aw: int                 # analysis size
    ah: int
    luma: np.ndarray        # (n,) mean brightness 0-255
    dark: np.ndarray        # (n,) share of grid cells that are black
    grid: np.ndarray        # (n, gh, gw) uint8 grey
    kept: dict = field(default_factory=dict)   # frame index -> (ah, aw, 3) uint8
    has_audio: bool = False
    audio_s: float = 0.0
    rms: np.ndarray | None = None      # (m,) level per WIN_S window, linear
    peak: np.ndarray | None = None     # (m,) largest sample per window
    hot: np.ndarray | None = None      # (m,) samples in cut-off tops per window
    step: np.ndarray | None = None     # (k,) largest jump between samples per FINE_S window
    lufs: float | None = None          # integrated loudness (EBU R128)
    true_peak: float | None = None     # dBFS

    @property
    def change(self) -> np.ndarray:
        """(n,) how much each frame's grid differs from the one before; 0 for the first."""
        if getattr(self, "_change", None) is None:
            d = np.zeros(self.n, np.float32)
            if self.n > 1:
                g = self.grid.astype(np.int16)
                d[1:] = np.abs(g[1:] - g[:-1]).mean(axis=(1, 2))
            self._change = d
        return self._change


def analysis_size(w: int, h: int) -> tuple[int, int]:
    """The small frame: long side LONG, both sides whole cells."""
    s = LONG / max(w, h, 1)
    return max(CELL, int(round(w * s / CELL)) * CELL), max(CELL, int(round(h * s / CELL)) * CELL)


def display_size(stream: dict) -> tuple[int, int]:
    """Width and height as a player shows them: turned, and with
    non-square pixels stretched out."""
    w, h = int(stream.get("width", 0)), int(stream.get("height", 0))
    sar = media._fraction(str(stream.get("sample_aspect_ratio", "1:1")).replace(":", "/")) or 1.0
    if abs(sar - 1.0) > 1e-3:
        w = int(round(w * sar))
    if media._rotation(stream) in (90, 270):
        w, h = h, w
    return w, h


def read(path: str, keep: set[int] | None = None) -> Rendered:
    """Decode the file once. `keep`: frame indices to hold whole (at the
    analysis size), for a caller that wants to look at particular moments."""
    info = media.probe(path)
    v = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    if v is None:
        raise ValueError("there's no picture in this file")
    w, h = display_size(v)
    aw, ah = analysis_size(w, h)
    fps = media._fraction(v.get("avg_frame_rate", "")) or media._fraction(v.get("r_frame_rate", "")) or 30.0
    video_s = float(v.get("duration") or info.get("format", {}).get("duration") or 0.0)
    r = Rendered(path=path, w=w, h=h, fps=fps, n=0, video_s=video_s, aw=aw, ah=ah,
                 luma=np.zeros(0, np.float32), dark=np.zeros(0, np.float32),
                 grid=np.zeros((0, ah // CELL, aw // CELL), np.uint8))
    _picture(r, keep or set())
    a = next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)
    if a is not None:
        r.has_audio = True
        _sound(r)
    return r


def _picture(r: Rendered, keep: set[int]) -> None:
    cmd = ["-i", r.path, "-map", "0:v:0", "-vf", f"scale={r.aw}:{r.ah}:flags=area",
           "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    head = ["ffmpeg", "-hide_banner", "-v", "error", "-nostdin"]
    size = r.aw * r.ah * 3
    gh, gw = r.ah // CELL, r.aw // CELL
    luma, dark, grids = [], [], []
    n = 0

    def run(pre: list[str]) -> bool:
        nonlocal n
        p = subprocess.Popen(head + pre + cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert p.stdout is not None
        chunk = max(1, (8 << 20) // size)
        while True:
            raw = p.stdout.read(size * chunk)
            k = len(raw) // size
            if not k:
                break
            fr = np.frombuffer(raw[:k * size], np.uint8).reshape(k, r.ah, r.aw, 3)
            grey = fr @ np.array([0.299, 0.587, 0.114], np.float32)
            g = grey.reshape(k, gh, CELL, gw, CELL).mean(axis=(2, 4))
            luma.append(grey.mean(axis=(1, 2)))
            dark.append((g <= BLACK).mean(axis=(1, 2)))
            grids.append(np.clip(np.rint(g), 0, 255).astype(np.uint8))
            for i in keep:
                if n <= i < n + k:
                    r.kept[i] = fr[i - n].copy()
            n += k
        p.stdout.close()
        p.stderr.close() if p.stderr else None
        return p.wait() == 0

    hw = ["-hwaccel", "videotoolbox"] if sys.platform == "darwin" else []
    if not run(hw) and hw and not n:
        run([])   # a codec the hardware decoder won't take
    r.n = n
    if n:
        r.luma = np.concatenate(luma).astype(np.float32)
        r.dark = np.concatenate(dark).astype(np.float32)
        r.grid = np.concatenate(grids)


def _sound(r: Rendered) -> None:
    """Level, peak, flat tops and sample steps in short windows, and the
    file's loudness from ffmpeg's own R128 meter in the same pass."""
    p = subprocess.Popen(["ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-v", "info", "-i", r.path, "-map", "0:a:0",
                          "-af", f"aresample={SR},aformat=channel_layouts=stereo,ebur128=peak=true:framelog=quiet",
                          "-f", "f32le", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert p.stdout is not None and p.stderr is not None
    err: list[bytes] = []
    import threading
    t = threading.Thread(target=lambda: err.append(p.stderr.read()), daemon=True)
    t.start()
    win, fine = int(SR * WIN_S), int(SR * FINE_S)
    block = SR * 2 * 4            # one second of stereo float
    rms, peak, hot, step = [], [], [], []
    last = 0.0                    # the sample before this second, for the step across the seam
    total = 0
    while True:
        raw = p.stdout.read(block)
        k = len(raw) // 8
        if not k:
            break
        x = np.frombuffer(raw[:k * 8], "<f4").reshape(k, 2)
        total += k
        pad = (-k) % win
        xp = np.pad(x, ((0, pad), (0, 0))) if pad else x
        w = xp.reshape(-1, win, 2)
        rms.append(np.sqrt((w.astype(np.float64) ** 2).mean(axis=(1, 2))))
        peak.append(np.abs(w).max(axis=(1, 2)))
        # cut-off tops: samples at the top of the scale, and plateaus (below)
        n_top = (np.abs(xp) >= CLIP_AT).any(axis=1).reshape(-1, win).sum(axis=1)
        n_top = np.where(n_top >= CLIP_RUN, n_top, 0)
        n_flat = np.zeros(len(xp) // win, np.int64)
        for ch in range(2):
            for a, b in _plateaus(xp[:, ch]):
                n_flat[min(len(n_flat) - 1, a // win)] += b - a
        hot.append(np.maximum(n_top, n_flat))
        mono = xp.mean(axis=1)
        d = np.abs(np.diff(mono, prepend=last))
        last = float(mono[k - 1])
        step.append(d.reshape(-1, fine).max(axis=1))
    p.stdout.close()
    p.wait()
    t.join(timeout=5)
    r.audio_s = total / SR
    if total:
        r.rms = np.concatenate(rms).astype(np.float32)
        r.peak = np.concatenate(peak).astype(np.float32)
        r.hot = np.concatenate(hot).astype(np.int32)
        r.step = np.concatenate(step).astype(np.float32)
    text = (err[0] if err else b"").decode(errors="ignore")
    summary = text.split("Summary:")[-1] if "Summary:" in text else ""
    m = re.search(r"I:\s*(-?[\d.]+|-inf|nan)\s*LUFS", summary)
    if m and m.group(1) not in ("-inf", "nan"):
        r.lufs = float(m.group(1))
    m = re.search(r"Peak:\s*(-?[\d.]+|-inf|nan)\s*dBFS", summary)
    if m and m.group(1) not in ("-inf", "nan"):
        r.true_peak = float(m.group(1))


def _plateaus(x: np.ndarray) -> list[tuple[int, int]]:
    """[a, b) runs of one channel that are cut-off tops (see FLAT above)."""
    if len(x) < FLAT_RUN + 1:
        return []
    still = (np.abs(np.diff(x)) <= FLAT) & (np.abs(x[1:]) >= FLAT_LOUD)
    out = []
    back, far = FLAT_EDGE
    for a, b in _runs(still):
        if b - a + 1 < FLAT_RUN:
            continue
        lvl = float(x[a])
        run = x[a:b + 1]
        if abs(lvl) < FLAT_HIGH and float(run.max() - run.min()) > FLAT_SPAN:
            continue
        before = abs(float(x[a - back]) - lvl) if a >= back else 0.0
        after = abs(float(x[b + back]) - lvl) if b + back < len(x) else 0.0
        if max(before, after) >= far:
            out.append((a, b + 1))
    near = int(FLAT_NEAR_S * FLAT_SR)
    starts = [a for a, _ in out]

    def alone(i: int) -> bool:
        return not any(j != i and abs(starts[j] - starts[i]) <= near for j in range(max(0, i - 1), min(len(out), i + 2)))
    return [r for i, r in enumerate(out) if abs(float(x[r[0]])) >= FLAT_HIGH or not alone(i)]


def db(x: float) -> float:
    return 20.0 * float(np.log10(max(float(x), 1e-9)))


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """[a, b) index ranges where `mask` holds."""
    if not len(mask):
        return []
    m = np.concatenate(([False], mask.astype(bool), [False]))
    edges = np.flatnonzero(m[1:] != m[:-1])
    return [(int(edges[i]), int(edges[i + 1])) for i in range(0, len(edges), 2)]


# --------------------------------------------------------------------------
# the picture
# --------------------------------------------------------------------------

REPEAT_RMS = 2.0       # two frames this close (grid RMS, 0-255) are the same picture: a second
                       # take of the same view, handheld, sits 5-15 apart; the same frames, re-encoded, under 1 [prior]
REPEAT_FLAT = 8.0      # a frame with less spread than this (black, a blank wall) proves nothing [prior]
REPEAT_STEP = 3        # frames compared: every third, so a long video stays cheap


def repeats(r: Rendered, min_frames: int = 15, apart: int = 30) -> list[dict]:
    """Stretches of picture the file shows twice: [{a, b (later
    stretch, frames), src (where it was shown first)}]. Every third frame is
    compared with every earlier one; a run of matches along one diagonal at
    least `min_frames` long, `apart` frames or more after the first showing,
    is one repeat. A still shot matches itself, so the caller drops a pair
    inside one shot of its plan. A viewer sees the same few seconds again as a mistake
    unless the edit meant it (a teaser, a callback), which the caller knows."""
    if r.n < min_frames + apart:
        return []
    idx = np.arange(0, r.n, REPEAT_STEP)
    G = r.grid.reshape(r.n, -1).astype(np.float32)   # every frame
    g = G[idx]                                       # every third, compared with all of them
    flat_all = G.std(axis=1) < REPEAT_FLAT
    flat = flat_all[idx]
    sq_all = (G * G).sum(axis=1)
    sq = sq_all[idx]
    d = G.shape[1]
    need = max(2, min_frames // REPEAT_STEP)
    # offsets in frames: a sample against every earlier frame, so a repeat is
    # found whatever its distance (cycle 37: comparing samples with samples
    # saw only repeats a multiple of three frames apart)
    hits: dict[int, list[int]] = {}           # offset in frames -> later sample indices that match
    for i0 in range(0, len(idx), 256):
        i1 = min(len(idx), i0 + 256)
        dist = (sq[i0:i1, None] + sq_all[None, :] - 2 * g[i0:i1] @ G.T) / d
        ok = np.sqrt(np.maximum(dist, 0)) <= REPEAT_RMS
        for li, j in zip(*np.nonzero(ok)):
            i = i0 + int(li)
            off = int(idx[i]) - int(j)
            if off >= apart and not flat[i] and not flat_all[j]:
                hits.setdefault(off, []).append(i)
    out = []
    for off, rows in hits.items():
        rows.sort()
        a = prev = rows[0]
        for i in rows[1:] + [None]:
            if i is not None and i - prev <= 2:
                prev = i
                continue
            if prev - a + 1 >= need:
                out.append({"a": int(idx[a]), "b": int(idx[prev]) + REPEAT_STEP, "src": int(idx[a]) - off})
            if i is not None:
                a = prev = i
    out.sort(key=lambda x: (x["a"], -(x["b"] - x["a"])))
    keep: list[dict] = []
    for x in out:                              # one repeat, said once
        if not any(x["a"] < y["b"] and y["a"] < x["b"] for y in keep):
            keep.append(x)
    return keep


def black_runs(r: Rendered, min_frames: int = 1) -> list[dict]:
    """Stretches where the picture is black: [{a, b (frames, b exclusive), luma}].
    A viewer reads a black frame mid-video as the video breaking."""
    return [{"a": a, "b": b, "luma": float(r.luma[a:b].mean())}
            for a, b in _runs(r.dark >= BLACK_SHARE) if b - a >= min_frames]


def frozen_runs(r: Rendered, min_frames: int = 8) -> list[dict]:
    """Stretches where the picture doesn't move at all: [{a, b, change}],
    `a` the first repeated frame. A stuck picture under running sound is a
    render fault; a still scene is not, and only the source can tell them
    apart (the caller's job)."""
    out = []
    same = r.change <= SAME
    if len(same):
        same[0] = False
    for a, b in _runs(same):
        if b - a >= min_frames:
            out.append({"a": a, "b": b, "change": float(r.change[a:b].mean())})
    return out


def cut_side(r: Rendered, f: int, reach: int = 4, ref: int = 6) -> dict:
    """Did the cut planned at frame `f` land on it?

    Each frame near the cut is held against the shot before (the frame
    `ref` back) and the shot after (`ref` ahead): it should look like its
    own side. -> {sep, early, late, odd: [frames like neither]}: `late`
    frames after the cut still show the old shot, `early` frames before it
    already show the new one; `sep` is how different the two shots are --
    when they look alike, nothing here can be told and the caller should
    say so, not pass it.
    """
    lo, hi = max(0, f - ref), min(r.n - 1, f + ref - 1)
    if f <= 0 or f >= r.n or lo >= f or hi < f:
        return {"sep": 0.0, "early": 0, "late": 0, "odd": []}
    g = r.grid.astype(np.int16)
    before, after = g[lo], g[hi]
    sep = float(np.abs(after - before).mean())
    early = late = 0
    odd = []
    for j in range(max(lo + 1, f - reach), min(hi, f + reach)):
        db_, da = float(np.abs(g[j] - before).mean()), float(np.abs(g[j] - after).mean())
        if min(db_, da) > 0.6 * sep:
            # like neither side -- but a whip pan or a turn of the phone at a shot's
            # end looks like neither too, and its frames flow into each other. A stray
            # frame is also unlike the frame beside it on its own side (bench
            # 2026-12-06: a pan's last two frames were called stray).
            k = j - 1 if j < f else j + 1
            if float(np.abs(g[j] - g[k]).mean()) > 0.5 * sep:
                odd.append(j)
        elif j < f and da < 0.5 * db_:
            early += 1
        elif j >= f and db_ < 0.5 * da:
            late += 1
    return {"sep": sep, "early": early, "late": late, "odd": odd}


# --------------------------------------------------------------------------
# the sound
# --------------------------------------------------------------------------

def clip_runs(r: Rendered, join_s: float = 0.05) -> list[dict]:
    """Where the sound is cut off at full scale: [{start, end, samples, peak_db}],
    flat tops closer than `join_s` taken as one."""
    if r.hot is None:
        return []
    out: list[dict] = []
    for a, b in _runs(r.hot > 0):
        ev = {"start": a * WIN_S, "end": b * WIN_S, "samples": int(r.hot[a:b].sum()), "peak_db": db(r.peak[a:b].max())}
        if out and ev["start"] - out[-1]["end"] <= join_s:
            out[-1].update(end=ev["end"], samples=out[-1]["samples"] + ev["samples"],
                           peak_db=max(out[-1]["peak_db"], ev["peak_db"]))
        else:
            out.append(ev)
    return out


def silent_runs(r: Rendered, min_s: float = 0.3) -> list[dict]:
    """Stretches of digital silence: [{start, end}]."""
    if r.rms is None:
        return []
    quiet = r.rms <= 10 ** (SILENT_DB / 20)
    return [{"start": a * WIN_S, "end": b * WIN_S} for a, b in _runs(quiet) if (b - a) * WIN_S >= min_s - 1e-9]


def level(r: Rendered, a: float, b: float) -> float | None:
    """The level between two times, in dBFS; None outside the sound."""
    if r.rms is None:
        return None
    i, j = max(0, int(round(a / WIN_S))), min(len(r.rms), int(round(b / WIN_S)))
    if j <= i:
        return None
    return db(float(np.sqrt((r.rms[i:j].astype(np.float64) ** 2).mean())))


def gap_at(r: Rendered, t: float, reach: float = 0.12, near: float = 0.3, drop_db: float = 30.0) -> dict:
    """A hole in the sound at time `t`: the longest stretch within `reach`
    of it that sits `drop_db` under the sound around it. -> {ms, around_db}.
    A join's own micro-fade dips for a few milliseconds; a hole is longer."""
    if r.rms is None:
        return {"ms": 0.0, "around_db": None}
    i = int(round(t / WIN_S))
    k, m = int(round(reach / WIN_S)), int(round(near / WIN_S))
    lo, hi = max(0, i - m), min(len(r.rms), i + m)
    around = np.concatenate((r.rms[lo:max(lo, i - k)], r.rms[min(hi, i + k):hi]))
    if not len(around):
        return {"ms": 0.0, "around_db": None}
    ref = float(np.median(around))
    seg = r.rms[max(0, i - k):min(len(r.rms), i + k)]
    runs = _runs(seg <= ref * 10 ** (-drop_db / 20))
    return {"ms": max((b - a for a, b in runs), default=0) * WIN_S * 1000.0, "around_db": db(ref)}


def click_at(r: Rendered, t: float, reach: float = 0.004, near: float = 0.15, skip: float = 0.012) -> dict:
    """A click at time `t`: the largest jump between two samples within
    `reach` of it, against the jumps in the sound either side.
    -> {step (share of full scale), over_db}. A drum hit on the cut is loud
    for tens of milliseconds, so its neighbours are as jumpy as it is; a
    click is one step and then nothing, which is what `over_db` measures."""
    if r.step is None:
        return {"step": 0.0, "over_db": 0.0}
    i = int(round(t / FINE_S))
    k, m, s = max(1, int(round(reach / FINE_S))), int(round(near / FINE_S)), int(round(skip / FINE_S))
    seg = r.step[max(0, i - k):min(len(r.step), i + k + 1)]
    lo, hi = max(0, i - m), min(len(r.step), i + m)
    around = np.concatenate((r.step[lo:max(lo, i - s)], r.step[min(hi, i + s):hi]))
    if not len(seg) or not len(around):
        return {"step": 0.0, "over_db": 0.0}
    top, ref = float(seg.max()), float(np.percentile(around, 95))
    return {"step": top, "over_db": db(top) - db(max(ref, 1e-6))}
