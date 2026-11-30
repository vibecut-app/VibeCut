"""Templates: a video the creator loves, followed shot for shot with their clips.

sarah, 2026-11-29/30: she sent a 14 s montage (about 35 shots, flashes of a
tenth of a second on the song's quick hits, holds through its gaps, some
pictures framed over a scene that keeps playing behind) and asked for "a
template folder in VibeCut ... allowed to learn", this one as Template 1.

A template is not a vibe (vibes.py) or a reel's habits (remix.py), which
keep only the averages. It keeps the video's own timeline:

- **cuts**: where the picture changes, each moved onto the nearest hit of
  its song (an onset of the sound) -- in the template the cuts *are* the
  hits, the recording's own timing is a frame or two off;
- **layout** of every stretch: the whole frame, a picture over a scene that
  keeps playing (`inset`), or a picture on a plain light page (`page`);
- **its song**, kept beside the record only when the creator says it may be
  used (`allowed`) -- sarah confirmed Template 1's song is free to use.

Its frames are never kept: only those numbers, and the song.

Following one (`fill`, `render`): the creator's clips go into the slots --
people into the held slots and the framed pictures, everything else into
the flashes, each in the order it was filmed, never the same clip twice in a
row; every crop is aimed (aim.place: faces, people from behind, detail); a
framed picture sits over the clip of the stretch before it, still playing on
from where it was. Rendered server-side like a Remix, saved with the
project's exports.

All thresholds are priors from that one template.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

import numpy as np

from . import aim, export
from .indexer import CACHE

HOME = CACHE / "templates"
SEED = Path(__file__).resolve().parents[2] / "templates"   # numbers learnt in the repo, no song

# --- learning ---------------------------------------------------------------
RATE = 60            # frames a second read from the template (its flashes are 6-8 frames at 60)
SMALL = (64, 36)     # the picture each frame is compared at
CUT_HIST = 0.35      # brightness-histogram change (L1, 0..2) that reads as a cut, not movement [prior:
                     # Template 1's 33 cuts sit at 0.39-1.06, movement inside its shots at <= 0.27]
MIN_GAP_S = 0.08     # two cuts closer than this are one
SNAP_S = 0.08        # a cut this near a hit of the song goes onto it
RING = 0.12          # the outer share of the picture read as the "scene behind"
RING_KEEP = 20.0     # the sides change less than this (0..255) across a cut, and under ...
RING_SHARE = 0.5     # ... this share of the middle's change, while ...
CENTRE_JUMP = 28.0   # ... the middle changes more than this: a picture landed on a running scene
PAGE_LEVEL = 200.0   # most of the sides this bright ...
PAGE_SHARE = 0.6     # ... (this share) is a plain page behind a picture

# --- following --------------------------------------------------------------
APART = 6            # slots between two uses of the same clip
HELD_S = 0.5         # a slot this long or longer is held: it gets the people first
INSET_H = 0.86       # a framed picture's height, share of the frame
INSET_W = 0.6        # ... and at most this share of its width
INSET_X = 0.55       # its centre across the frame (Template 1's sit right of centre)
PAGE = "0xF4F1EC"    # the page behind a picture: warm off-white
FPS = 30


def _ff(args: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True, **kw)


def _frames(path: str, rate: int = RATE) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={rate},scale={SMALL[0]}:{SMALL[1]}",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, SMALL[1], SMALL[0]).astype(np.float32)


def picture_area(fr: np.ndarray) -> tuple[slice, slice]:
    """Where the video is: a screen recording has black bars round it."""
    peak = fr.max(axis=0)
    rows = np.where(peak.max(axis=1) > 24)[0]
    cols = np.where(peak.max(axis=0) > 24)[0]
    if not len(rows) or not len(cols):
        return slice(None), slice(None)
    return slice(rows[0], rows[-1] + 1), slice(cols[0], cols[-1] + 1)


def _hist(a: np.ndarray) -> np.ndarray:
    return np.histogram(a, bins=32, range=(0, 255))[0] / a.size


def cut_times(fr: np.ndarray, rate: int = RATE) -> list[float]:
    """Where the picture changes as a whole, not where something moves in it."""
    d = np.array([np.abs(_hist(fr[i]) - _hist(fr[i - 1])).sum() for i in range(1, len(fr))])
    out: list[float] = []
    for i, v in enumerate(d):
        if v <= CUT_HIST:
            continue
        t = (i + 1) / rate
        if out and t - out[-1] < MIN_GAP_S:
            continue
        out.append(t)
    return out


def onsets(path: str, sr: int = 22050) -> list[float]:
    """The song's hits: peaks of spectral flux standing out of the track."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    hop, n = 256, 1024
    if len(x) < n * 2:
        return []
    fr = np.lib.stride_tricks.sliding_window_view(x, n)[::hop] * np.hanning(n)
    s = np.log1p(10 * np.abs(np.fft.rfft(fr, axis=1)))
    flux = np.concatenate([[0.0], np.maximum(0, np.diff(s, axis=0)).sum(1)])
    thr = flux.mean() + 1.5 * flux.std()
    # a frame's time is its window's middle: a hit is heard when it reaches it
    return [round((i * hop + n / 2) / sr, 4) for i in range(1, len(flux) - 1)
            if flux[i] > thr and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1]]


def snap(cuts: list[float], hits: list[float]) -> list[float | None]:
    """Each cut onto the nearest hit not already taken, in order; None where
    a cut would land on the one before it (it is dropped)."""
    out: list[float | None] = []
    prev = 0.0
    for t in cuts:
        near = [h for h in hits if h > prev + MIN_GAP_S and abs(h - t) <= SNAP_S]
        c = min(near, key=lambda h: abs(h - t)) if near else t
        if c <= prev + MIN_GAP_S:
            out.append(None)
            continue
        out.append(round(c, 4))
        prev = c
    return out


def _ring(a: np.ndarray) -> np.ndarray:
    """The left and right edges: a framed picture in a wide video runs nearly
    top to bottom (Template 1's do), so the scene behind shows at the sides."""
    h, w = a.shape
    rw = max(1, int(w * RING))
    m = np.zeros_like(a, bool)
    m[:, :rw], m[:, -rw:] = True, True
    return m


def layouts(fr: np.ndarray, cuts: list[float], rate: int = RATE) -> list[str]:
    """For each stretch between cuts: "full", "inset" or "page"."""
    if not len(fr):
        return []
    ring = _ring(fr[0])
    edges = [0.0] + cuts + [len(fr) / rate]
    out = []
    for i in range(len(edges) - 1):
        a, b = int(edges[i] * rate), max(int(edges[i] * rate) + 1, int(edges[i + 1] * rate))
        mid = fr[min(len(fr) - 1, (a + b) // 2)]
        r = mid[ring]
        if (r >= PAGE_LEVEL).mean() >= PAGE_SHARE:
            out.append("page")
            continue
        if i > 0 and 1 <= a < len(fr):
            before, after = fr[a - 1], fr[a]
            ring_d = np.abs(after[ring] - before[ring]).mean()
            centre_d = np.abs(after[~ring] - before[~ring]).mean()
            if ring_d < RING_KEEP and ring_d < RING_SHARE * centre_d and centre_d > CENTRE_JUMP:
                out.append("inset")
                continue
        out.append("full")
    return out


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "template"


def learn(path: str, name: str, allowed: bool = False, tid: str | None = None) -> dict:
    """Read a template from its video. Its song is kept only when `allowed`."""
    fr = _frames(path)
    rows, cols = picture_area(fr)
    fr = fr[:, rows, cols]
    h, w = fr.shape[1:]
    try:
        d = export._display(path)
        w, h = w * d["w"] / SMALL[0], h * d["h"] / SMALL[1]
    except Exception:
        pass
    duration = len(fr) / RATE
    hits = onsets(path)
    raw = cut_times(fr)
    lay = layouts(fr, raw)              # read at the cuts as filmed ...
    moved = snap(raw, hits)             # ... then the cuts go onto the song's hits
    cuts = [c for c in moved if c is not None]
    lay = [lay[0]] + [l for c, l in zip(moved, lay[1:]) if c is not None]
    tid = tid or _slug(name)
    seed = next((r for r in all_templates() if r["id"] == tid), None)
    rec = {"order": (seed or {}).get("order", 99), "id": tid, "name": name, "version": 1, "learnt": time.strftime("%Y-%m-%d"),
           "aspect": round(w / h, 3), "duration": round(duration, 3), "cuts": cuts, "layouts": lay,
           "hits": hits, "allowed": bool(allowed), "song": None,
           "source": os.path.basename(path)}
    d = HOME / tid
    d.mkdir(parents=True, exist_ok=True)
    if allowed:
        song = d / "song.m4a"
        _ff(["-i", path, "-vn", "-c:a", "aac", "-b:a", "192k", str(song)])
        rec["song"] = str(song)
    (HOME / f"{tid}.json").write_text(json.dumps(rec, indent=1))
    return rec


def all_templates() -> list[dict]:
    """The templates folder: learnt on this computer, then the ones that ship
    with VibeCut (numbers only; their song comes when the video is added)."""
    out: dict[str, dict] = {}
    for d in (SEED, HOME):
        if d.is_dir():
            for f in sorted(d.glob("*.json")):
                try:
                    r = json.loads(f.read_text())
                except (OSError, ValueError):
                    continue
                if r.get("id"):
                    old = out.get(r["id"])
                    out[r["id"]] = r if not old or r.get("song") or not old.get("song") else old
    return sorted(out.values(), key=lambda r: (r.get("order", 99), r["name"]))


def get(tid: str) -> dict | None:
    return next((r for r in all_templates() if r["id"] == tid), None)


def public(r: dict) -> dict:
    slots = slots_of(r)
    return {"id": r["id"], "name": r["name"], "seconds": r["duration"], "shots": len(slots),
            "flashes": sum(1 for s in slots if s["end"] - s["start"] < HELD_S),
            "framed": sum(1 for s in slots if s["layout"] != "full"),
            "frame": "wide" if r.get("aspect", 1.78) >= 1 else "tall",
            "song": bool(r.get("song") and os.path.isfile(r["song"])), "allowed": r.get("allowed", False)}


def slots_of(r: dict) -> list[dict]:
    edges = [0.0] + list(r["cuts"]) + [r["duration"]]
    lay = r.get("layouts") or []
    return [{"n": i, "start": edges[i], "end": edges[i + 1], "layout": lay[i] if i < len(lay) else "full"}
            for i in range(len(edges) - 1) if edges[i + 1] > edges[i]]


# --- following ----------------------------------------------------------------

def _display(c: dict) -> tuple[int, int]:
    try:
        d = export._display(c["path"])
        return int(d["w"]), int(d["h"])
    except Exception:
        return int(c.get("width") or 1920), int(c.get("height") or 1080)


def _people(clips: dict[str, dict]) -> dict[str, float]:
    """Share of each clip's samples with someone's face in it."""
    try:
        boxes = aim.boxes(list(clips.values()))
    except Exception:
        boxes = {}
    return {cid: (sum(1 for s in b if s) / len(b)) if b else 0.0 for cid, b in boxes.items()}


def fill(r: dict, clips: dict[str, dict], people: dict[str, float] | None = None) -> list[dict]:
    """Which clip goes in each slot, and from which second.

    Held slots and framed pictures take the clips with people in them, the
    flashes the rest; each pool is used in the order it was filmed, so the day
    still runs morning to night; a clip comes back (other seconds) only when
    there are more slots than clips, never next to itself."""
    slots = slots_of(r)
    people = _people(clips) if people is None else people
    when = lambda c: (c.get("capture_time") or "", c.get("name") or "", c["id"])   # noqa: E731
    order = sorted(clips.values(), key=when)
    folk = [c["id"] for c in order if people.get(c["id"], 0) >= aim.MIN_SEEN]
    rest = [c["id"] for c in order if c["id"] not in folk]
    # who wants someone in them: framed pictures first, then the longest holds
    rank = sorted(range(len(slots)), key=lambda i: (slots[i]["layout"] == "full",
                                                    -(slots[i]["end"] - slots[i]["start"])))
    wanting = [i for i in rank if slots[i]["layout"] != "full" or slots[i]["end"] - slots[i]["start"] >= HELD_S]
    want_folk = [False] * len(slots)
    # people come back only when there are more slots than clips
    k = len(folk) + max(0, len(slots) - len(clips)) if folk else 0
    for i in wanting[:k]:
        want_folk[i] = True
    nf = sum(want_folk)
    # every clip once before any comes back: people left over join the flashes
    spare = folk[nf:] if len(folk) > nf else []
    others = sorted(rest + spare, key=lambda cid: when(clips[cid]))

    def deal(pool: list[str], n: int) -> list[str]:
        """n clips from the pool in filming order, spread over it; reused only when it runs out."""
        if not pool or n <= 0:
            return []
        if n <= len(pool):
            idx = np.linspace(0, len(pool) - 1, n).round().astype(int)
            return [pool[i] for i in idx]
        # the clips with the most footage come back (other seconds of them)
        longest = sorted(pool, key=lambda cid: -float(clips[cid].get("duration") or 0))
        seq = list(pool)
        while len(seq) < n:
            seq += longest[:n - len(seq)]
        return sorted(seq, key=lambda cid: when(clips[cid]))
    got_f = deal(folk[:nf] if len(folk) > nf else folk, nf)
    got_r = deal(others or folk, len(slots) - nf)
    plan, used = [], {}
    fi = ri = 0
    for s, wf in zip(slots, want_folk):
        if wf:
            cid, fi = got_f[fi], fi + 1
        else:
            cid, ri = got_r[ri], ri + 1
        plan.append({**s, "clip_id": cid})
    # a clip that comes back stays APART slots from its other uses: swap with a
    # slot of the same pool where both places are then clear
    def clear(k: int, cid: str, skip: int) -> bool:
        return all(plan[m]["clip_id"] != cid for m in range(max(0, k - APART), min(len(plan), k + APART + 1))
                   if m not in (k, skip))
    for _ in range(3):
        for i in range(len(plan)):
            if clear(i, plan[i]["clip_id"], i):
                continue
            for j in sorted(range(len(plan)), key=lambda j: abs(j - i)):
                if plan[j]["clip_id"] != plan[i]["clip_id"] and want_folk[j] == want_folk[i] \
                        and clear(j, plan[i]["clip_id"], i) \
                        and clear(i, plan[j]["clip_id"], j):
                    plan[i]["clip_id"], plan[j]["clip_id"] = plan[j]["clip_id"], plan[i]["clip_id"]
                    break
    # seconds: each use of a clip takes a fresh stretch of it, from its middle out
    for p in plan:
        c = clips[p["clip_id"]]
        dur = float(c.get("duration") or 0)
        need = p["end"] - p["start"]
        k = used.get(p["clip_id"], 0)
        used[p["clip_id"]] = k + 1
        room = max(0.0, dur - need - 0.1)
        at = [0.45, 0.15, 0.75, 0.3, 0.6][k % 5]
        p["src_start"] = round(min(room, max(0.0, room * at)), 3)
        p["src_end"] = round(p["src_start"] + need, 3)
    # a framed picture sits over the stretch before it, still playing on
    for i, p in enumerate(plan):
        if p["layout"] == "inset":
            j = i - 1
            while j >= 0 and plan[j]["layout"] != "full":
                j -= 1
            if j >= 0:
                b = plan[j]
                p["bg"] = {"clip_id": b["clip_id"], "src_start": round(b["src_start"] + p["start"] - b["start"], 3)}
            else:
                p["layout"] = "page"
    return plan


def size_of(r: dict) -> tuple[int, int]:
    return (1920, 1080) if r.get("aspect", 1.78) >= 1 else (1080, 1920)


def _aimed(p: dict, c: dict, size: tuple[int, int], faces, body) -> str:
    """Cover the frame, the window on the shot's subject (aim.place)."""
    W, H = size
    w, h = _display(c)
    a, A = w / h, W / H
    window = (1.0, a / A) if a < A else (A / a, 1.0)
    it = {"src_start": p["src_start"], "src_end": p["src_end"]}
    try:
        pt = aim.place(it, c, (faces or {}).get(c["id"]), (body or {}).get(c["id"]), window)
    except Exception:
        pt = None
    x, y = pt if pt else (0.5, 0.5)
    ya = aim.HEAD_AT if pt else 0.5
    return (f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=bicubic,"
            f"crop={W}:{H}:'clip({x:.4f}*iw-{W / 2:.1f},0,iw-{W})':'clip({y:.4f}*ih-{H * ya:.1f},0,ih-{H})',"
            f"setsar=1,fps={FPS}")


def _framed(size: tuple[int, int]) -> str:
    W, H = size
    return (f"scale={int(W * INSET_W)}:{int(H * INSET_H)}:force_original_aspect_ratio=decrease:flags=bicubic,"
            f"scale=trunc(iw/2)*2:trunc(ih/2)*2,setsar=1,fps={FPS}")


def render(r: dict, plan: list[dict], clips: dict[str, dict], out: str,
           progress=lambda f: None) -> dict:
    size = size_of(r)
    W, H = size
    try:
        faces = aim.boxes(list(clips.values()))
    except Exception:
        faces = {}
    try:
        body = aim.bodies(list(clips.values()))
    except Exception:
        body = {}
    work = Path(tempfile.mkdtemp(prefix="vibecut-template-"))
    parts = []
    for i, p in enumerate(plan):
        n = round(p["end"] * FPS) - round(p["start"] * FPS)
        if n <= 0:
            continue
        c = clips[p["clip_id"]]
        seg = work / f"s{i:03d}.mp4"
        enc = ["-an", "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
               "-pix_fmt", "yuv420p", "-r", str(FPS), str(seg)]
        src = ["-ss", f"{p['src_start']:.3f}", "-i", c["path"]]
        if p["layout"] == "inset" and p.get("bg"):
            b = clips[p["bg"]["clip_id"]]
            bp = {"src_start": p["bg"]["src_start"], "src_end": p["bg"]["src_start"] + p["end"] - p["start"]}
            fc = (f"[0:v]{_aimed(bp, b, size, faces, body)}[b];[1:v]{_framed(size)}[f];"
                  f"[b][f]overlay=x='W*{INSET_X}-w/2':y='(H-h)/2'")
            _ff(["-ss", f"{bp['src_start']:.3f}", "-i", b["path"], *src, "-filter_complex", fc, *enc])
        elif p["layout"] in ("page", "inset"):
            vf = f"{_framed(size)},pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color={PAGE}"
            _ff([*src, "-vf", vf, *enc])
        else:
            _ff([*src, "-vf", _aimed(p, c, size, faces, body), *enc])
        parts.append(seg)
        progress((i + 1) / len(plan))
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{s}'\n" for s in parts))
    total = round(r["duration"] * FPS) / FPS
    song = r.get("song") if r.get("song") and os.path.isfile(r["song"]) else None
    if song:
        _ff(["-f", "concat", "-safe", "0", "-i", str(lst), "-i", song, "-filter_complex",
             f"[1:a]atrim=0:{total:.3f},afade=t=out:st={max(0, total - 0.6):.3f}:d=0.6,loudnorm=I=-14:TP=-1.5[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-crf", "19", "-preset", "medium", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{total:.3f}", out])
    else:
        _ff(["-f", "concat", "-safe", "0", "-i", str(lst), "-c:v", "libx264", "-crf", "19", "-preset", "medium",
             "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-t", f"{total:.3f}", out])
    for s in parts:
        s.unlink(missing_ok=True)
    return {"path": out, "seconds": total, "shots": len(parts), "song": bool(song),
            "framed": sum(1 for p in plan if p["layout"] != "full"), "size": {"w": W, "h": H}}


# --- jobs ----------------------------------------------------------------------

class Job:
    def __init__(self, tid: str, name: str):
        self.id = uuid.uuid4().hex[:10]
        self.template = tid
        self.name = name
        self.stage = "filling"
        self.done = 0.0
        self.error: str | None = None
        self.result: dict | None = None
        self.started = time.time()

    def public(self) -> dict:
        return {"id": self.id, "template": self.template, "stage": self.stage, "done": round(self.done, 2),
                "error": self.error, "result": self.result, "elapsed": round(time.time() - self.started, 1)}


JOBS: dict[str, Job] = {}


def start(tid: str, clips: dict[str, dict], name: str, on_done=None) -> Job:
    r = get(tid)
    if not r:
        raise ValueError("no such template")
    if not clips:
        raise ValueError("Drop your clips in first — the template is filled with them.")
    job = Job(tid, name)
    JOBS[job.id] = job

    def run() -> None:
        try:
            plan = fill(r, clips)
            job.stage = "rendering"
            out_dir = Path(os.environ.get("VIBECUT_EXPORTS", "~/Movies/VibeCut")).expanduser()
            out_dir.mkdir(parents=True, exist_ok=True)
            out = out_dir / f"{export._safe_name(name)} · {r['name']} {time.strftime('%H%M%S')}.mp4"
            res = render(r, plan, clips, str(out), progress=lambda f: setattr(job, "done", f))
            res["template"] = r["name"]
            res["plan"] = [{k: p[k] for k in ("start", "end", "layout", "clip_id", "src_start")} for p in plan]
            job.result = res
            job.stage = "done"
            job.done = 1.0
            if on_done:
                on_done(job)
        except Exception as e:  # noqa: BLE001 -- said on the job, never raised into a request
            job.error = str(e) or e.__class__.__name__
            job.stage = "error"

    threading.Thread(target=run, daemon=True).start()
    return job


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m web.backend.templates",
                                 description="Learn a template from a video, or list the templates folder.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("learn")
    a.add_argument("video")
    a.add_argument("--name", required=True)
    a.add_argument("--id")
    a.add_argument("--allowed", action="store_true", help="its song may be used in your videos")
    sub.add_parser("list")
    args = ap.parse_args(argv)
    if args.cmd == "learn":
        r = learn(args.video, args.name, args.allowed, args.id)
        print(json.dumps(public(r), indent=1))
    else:
        for r in all_templates():
            print(json.dumps(public(r)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
