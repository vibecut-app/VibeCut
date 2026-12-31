"""Shoots that are hard to edit, drawn as readings, with the answer known.

`bench.cases` breaks real files; this asks about judgement, which needs a
shoot whose right answer is known. Each is a day of clips as the index would
hold them (seconds of picture, movement, voice, laughter, labels; no video is
made), so a Make on one takes a fraction of a second. One thing is hard in
each, and `must` says which clips an editor couldn't leave out:

  friends   the day's three laughs are filmed shaky and soft; the pretty clips are nothing special
  scenery   twenty near-identical views of one beach, five other things that happened
  lowlight  the evening is dark and soft, and it is where the day ends up
  talk      sentences that start and stop mid-clip, longer than a shot
  oneroom   an afternoon in one room: the same people, the same labels

    python -m bench.hard [--seeds 8] [--format tall] [--only friends,talk] [--out x.json]

runs today's editor and five simple editors on every one and reads each cut
with `bench.quality`. The simple editors get the editor's own shot count and
length, so what's compared is the choice. The shoots are made up: they say
if a rule does what it is for, never that people like the result.
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
import threading
from datetime import datetime, timedelta

for _k, _v in {"VIBECUT_MOMENTS": "0", "VIBECUT_REMIX_JUDGE": "0", "VIBECUT_BED": "0", "VIBECUT_FINE": "0"}.items():
    os.environ.setdefault(_k, _v)
os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-hard-"))

import numpy as np  # noqa: E402

from bench import quality as Q  # noqa: E402

T0 = datetime(2026, 5, 2, 9, 0)
CASES = ("friends", "scenery", "lowlight", "talk", "oneroom")


def clip(cid: str, minute: float, rng, *, place=0, labels=("tree", "path"), look=None, dur=8.0, q=0.7, motion=25.0,
         luma=120.0, contrast=0.55, sharp=0.6, face=0.0, faces=0, facing=0.0, laugh=(), voiced=(), subject=0.5) -> dict:
    """One clip as the index holds it. `look`: the picture's own direction (clips sharing one look alike);
    `laugh`, `voiced`: seconds from-to."""
    n = int(np.ceil(dur))
    v = rng.normal(size=32)
    v = v / np.linalg.norm(v)
    if look is not None:
        v = look + 0.18 * v
        v = v / np.linalg.norm(v)
    at = lambda spans, t: any(a < t + 1 and b > t for a, b in spans)  # noqa: E731
    jit = lambda x, s: [float(max(0.0, x + s * z)) for z in rng.normal(size=n)]  # noqa: E731
    return {
        "id": cid, "name": f"{cid}.MOV", "path": f"/made-up/{cid}.MOV", "duration": dur, "width": 1080, "height": 1920,
        "capture_time": (T0 + timedelta(minutes=minute)).strftime("%Y-%m-%dT%H:%M:%S") + "+0000",
        "gps": [40.80 + 0.01 * place, -73.96],
        "shots": [{"index": 0, "start": 0.0, "end": dur, "thumb": "shot000.jpg", "best_t": dur / 2, "quality": q,
                   "aesthetic": None, "utility": False, "labels": [[x, 0.8] for x in labels], "faces": faces,
                   "face_area": face, "embedding": [float(x) for x in v], "activity": motion}],
        "signals": {"duration": dur, "quality": jit(q, .03), "sharpness": jit(sharp, .03), "luma": jit(luma, 4),
                    "contrast": jit(contrast, .02), "motion": jit(motion, motion * .15), "subject": jit(subject, .05),
                    "edge": jit(.3, .03), "speech": [0.8 if at(voiced, t) else 0.0 for t in range(n)],
                    "voiced": [list(map(float, s)) for s in voiced], "thumb": [float(x) for x in rng.uniform(size=144)]},
        "faces": [[0.85 if faces else 0.0, 0.0, faces, facing] for _ in range(n)],
        "sound": {"voice": [0.85 if at(voiced, t) else 0.05 for t in range(n)], "music": [0.05] * n,
                  "singing": [0.0] * n, "laughter": [0.9 if at(laugh, t) else 0.02 for t in range(n)]},
    }


THINGS = ["coffee", "bridge", "dog", "book", "bicycle", "flower", "plate", "train", "statue", "boat", "market", "kite"]


def shoot(name: str, seed: int = 0) -> tuple[dict[str, dict], list[tuple]]:
    """(clips by id, the entries an editor couldn't leave out)."""
    rng = np.random.default_rng([CASES.index(name), seed])
    out: list[dict] = []
    must: list[tuple] = []
    unit = lambda: (lambda v: v / np.linalg.norm(v))(rng.normal(size=32))  # noqa: E731

    def plain(k, minute, place, **kw):
        kw.setdefault("q", float(rng.uniform(.6, .85)))
        kw.setdefault("motion", float(rng.uniform(14, 40)))
        kw.setdefault("labels", [str(rng.choice(THINGS)), "outdoor"])
        kw.setdefault("dur", float(rng.uniform(5, 14)))
        out.append(clip(k, minute, rng, place=place, **kw))

    if name == "friends":
        for stop in range(5):
            for j in range(5):
                plain(f"s{stop}{j}", stop * 120 + j * 3, stop)
            if stop in (1, 2, 4):
                a = float(rng.uniform(1, 9))
                k = f"laugh{stop}"
                plain(k, stop * 120 + 7.5, stop, labels=["people", "adult"], q=.42, sharp=.3, motion=55.0, face=.06,
                      faces=3, dur=14.0, laugh=[(a, a + 2.5)])
                must.append(([k], a, a + 2.5))
    elif name == "scenery":
        sea = unit()
        for j in range(20):
            plain(f"sea{j:02d}", j * 6 + 1, 0, labels=["ocean", "beach", "sky"], look=sea, q=float(rng.uniform(.75, .95)))
        for j, thing in enumerate(["ice_cream", "dog", "kite", "sandwich", "guitar"]):
            plain(f"thing{j}", 14 + j * 24, 0, labels=[thing, "people"], q=.62)
            must.append(([f"thing{j}"], None, None))
        must.append(([f"sea{j:02d}" for j in range(20)], None, None))
    elif name == "lowlight":
        for stop in range(4):
            for j in range(5):
                plain(f"s{stop}{j}", stop * 100 + j * 3, stop, q=float(rng.uniform(.7, .9)))
        for j in range(5):
            plain(f"night{j}", 700 + j * 6, 4, labels=[["concert", "crowd"], ["night_sky", "light"], ["people", "dance"],
                  ["drink", "table"], ["street", "light"]][j], luma=34.0, contrast=.42, sharp=.3, q=.38,
                  laugh=[(3, 5)] if j == 2 else (), faces=2 if j == 2 else 0, face=.03 if j == 2 else 0.0)
        must = [(["night2"], 3.0, 5.0), ([f"night{j}" for j in (0, 1, 3, 4)], None, None)]
    elif name == "talk":
        for stop in range(4):
            for j in range(4):
                plain(f"s{stop}{j}", stop * 90 + j * 3, stop)
            t, spans = float(rng.uniform(.6, 2)), []
            for _ in range(3):
                d = float(rng.uniform(2.2, 4.4))
                spans.append((round(t, 2), round(t + d, 2)))
                t += d + float(rng.uniform(.7, 1.4))
            k = f"talk{stop}"
            plain(k, stop * 90 + 13, stop, labels=["people", "adult"], face=.18, faces=1, facing=.9, dur=t + 1, voiced=spans)
            must.append(([k], None, None))
    elif name == "oneroom":
        room = [unit() for _ in range(3)]
        for j in range(14):
            lol = j in (4, 11)
            plain(f"room{j:02d}", j * 4, 0, labels=["interior_room", "people", "table"], look=room[j % 3] if j % 2 else None,
                  faces=2, face=.05, q=.6, laugh=[(2, 4)] if lol else ())
            if lol:
                must.append(([f"room{j:02d}"], 2.0, 4.0))
    else:
        raise ValueError(name)
    out.sort(key=lambda c: c["capture_time"])
    return {c["id"]: c for c in out}, must


# --------------------------------------------------------------------------
# editors
# --------------------------------------------------------------------------

def app(clips: dict, plan: dict, fmt: str, seconds: float) -> list[Q.Piece]:
    """Today's Make, no music looked for."""
    from web.backend import board as bd, cut, make, tastepick, tempo
    done = threading.Event()
    told = cut.for_story(plan)
    pace = tempo.read(list(clips.values()), told)["pace"]
    j = make.start(clips, told, fmt, pace, "cozy", "A day", seconds, [], None, None, lambda j: done.set(), want_music=False)
    done.wait(200)
    if j.error:
        raise RuntimeError(j.error)
    return Q.of_board(tastepick.board_of(j.result["ops"], bd.Catalog.from_clips(list(clips.values()))))


def simple(how: str, clips: dict, n: int, each: float, seed: int = 0) -> list[Q.Piece]:
    """n clips, one shot from the middle of each, in filming order."""
    from web.backend import brief, storyboard as sb
    ids = sorted((i for i, c in clips.items() if c["duration"] >= 0.8), key=lambda i: clips[i].get("capture_time") or "")
    n = min(n, len(ids))
    pretty = lambda i: max(float(s["quality"]) for s in clips[i]["shots"])  # noqa: E731
    if how == "random":
        got = set(np.random.default_rng(seed).choice(ids, n, replace=False))
    elif how == "even":
        got = {ids[int(round(k))] for k in np.linspace(0, len(ids) - 1, n)}
    elif how == "pretty":
        got = set(sorted(ids, key=pretty)[-n:])
    elif how == "longest":
        got = set(sorted(ids, key=lambda i: clips[i]["duration"])[-n:])
    elif how == "stops":     # the prettiest of every stop, then the next of every stop
        stop = brief.spots(sb.shots_from_clips(list(clips.values())))
        at: dict[int, list[str]] = {}
        for i in ids:
            at.setdefault(next((k for s, k in stop.items() if s.split(":")[0] == i), -1), []).append(i)
        lines = [sorted(v, key=pretty, reverse=True) for v in at.values()]
        got = set([i for r in range(len(ids)) for v in lines for i in v[r:r + 1]][:n])
    else:
        raise ValueError(how)
    out = []
    for i in ids:
        if i in got:
            d = clips[i]["duration"]
            w = min(each, d)
            out.append(Q.Piece(i, (d - w) / 2, (d + w) / 2))
    return out


SIMPLE = ("random", "even", "pretty", "longest", "stops")


def compare(clips: dict, truth, fmt: str = "tall", seconds: float = 45.0, plan: dict | None = None, seed: int = 0,
            draws: int = 20, whole: bool = False) -> dict[str, dict]:
    from web.backend import cut
    plan = plan or cut.compute(clips, ask=False)
    ours = app(clips, plan, fmt, seconds)
    body = [p for p in ours if not p.teaser]
    n, each = len({p.clip_id for p in body}), float(np.mean([p.seconds for p in body]))
    out = {"app": Q.read(ours, clips, truth, whole)}
    for how in SIMPLE:
        runs = [Q.read(simple(how, clips, n, each, seed * 100 + k), clips, truth, whole)
                for k in range(draws if how == "random" else 1)]
        out[how] = {k: {"value": mean([r[k]["value"] for r in runs])} for k in Q.NAMES}
    return out


def mean(xs):
    xs = [x for x in xs if x is not None]
    return float(np.mean(xs)) if xs else None


def table(rows: dict[str, list[dict]]) -> str:
    out = [f"  {'':9}" + "".join(f"{k:>11}" for k in Q.NAMES)]
    for who, rs in rows.items():
        vals = [mean([r[k]["value"] for r in rs]) for k in Q.NAMES]
        out.append(f"  {who:9}" + "".join(f"{'-' if v is None else format(v, '.2f'):>11}" for v in vals))
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--seeds", type=int, default=8)
    ap.add_argument("--format", default="tall", choices=("tall", "wide", "short"))
    ap.add_argument("--seconds", type=float, default=45.0)
    ap.add_argument("--only", default=",".join(CASES))
    ap.add_argument("--app-only", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    from web.backend import cut
    record = {}
    for name in a.only.split(","):
        rows: dict[str, list[dict]] = {}
        for seed in range(a.seeds):
            clips, must = shoot(name, seed)
            plan = cut.compute(clips, ask=False)
            got = {"app": Q.read(app(clips, plan, a.format, a.seconds), clips, must, False)} if a.app_only else \
                compare(clips, must, a.format, a.seconds, plan, seed)
            for who, r in got.items():
                rows.setdefault(who, []).append(r)
        record[name] = rows
        print(f"\n{name} ({a.seeds} shoots)\n{table(rows)}", flush=True)
    if a.out:
        with open(a.out, "w") as f:
            json.dump(record, f, default=float)


if __name__ == "__main__":
    main()
