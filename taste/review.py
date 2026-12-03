"""Her review of what the taste network rates highest.

sarah, 2026-12-03: "once in a while it asks me (admin) which videos they
scored as high to be actually good, so there's some human judgement in the
aesthetics". After each training round the network scores every vlog the
collector described that she hasn't marked yet; the TOP_N it rates highest
go to her, plus UNSURE_N it is least sure about (nearest the line between
the pros' videos and the rest), which teach it most. She marks each Good or
Not good (or Can't tell); the marks become pairs the network learns
from with extra weight (net-settings.json, weight.admin), and the round's
scorecard says how often it agrees with her on creators it never saw.
Her marks (taste/review/marks.csv) stay on her Mac, like the eye's numbers.

Nothing of the video is stored: the queue holds its link and the address of
the platform's own thumbnail, which her browser loads from YouTube.

    python -m taste.review build      # the queue, from the latest networks
    python -m taste.review show
    python -m taste.review mark L081 good      # or: not, skip
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
from pathlib import Path

import numpy as np

from . import model as tm

HERE = Path(__file__).parent
QUEUE = HERE / "review" / "queue.json"
MARKS = HERE / "review" / "marks.csv"   # hers, kept on this computer (.gitignore)
FIELDS = ["id", "mark", "at", "shown_as", "score", "group", "round"]
TOP_N = 8
UNSURE_N = 2


def youtube_id(url: str) -> str | None:
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/embed/)([A-Za-z0-9_-]{11})", url or "")
    return m.group(1) if m else None


def thumb(url: str) -> str | None:
    """The platform's own still for a link (loaded by her browser from it)."""
    vid = youtube_id(url)
    return f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg" if vid else None


VERDICTS = ("good", "not", "skip")


def seen(path: Path | None = None) -> dict[str, dict]:
    """Her latest answer per video id, a skip included (not shown again)."""
    out: dict[str, dict] = {}
    try:
        with Path(path or MARKS).open(newline="") as f:
            for r in csv.DictReader(f):
                if r.get("id") and r.get("mark") in VERDICTS:
                    out[r["id"]] = r
    except OSError:
        pass
    return out


def marks(path: Path | None = None) -> dict[str, dict]:
    """Her latest mark per video id, good or not: what the network learns from."""
    return {k: r for k, r in seen(path).items() if r["mark"] != "skip"}


def mark(vid: str, verdict: str, path: Path | None = None, queue: Path | None = None) -> dict:
    """Keep her answer: "good", "not", or "skip" (can't tell: never shown
    again, never learnt from). A later answer replaces an earlier one.
    -> the row written."""
    if verdict not in VERDICTS:
        raise ValueError("a mark is good, not or skip")
    shown = {}
    try:
        shown = {x["id"]: x for x in json.loads(Path(queue or QUEUE).read_text()).get("items") or []}
    except (OSError, ValueError):
        pass
    item = shown.get(vid) or {}
    row = {"id": vid, "mark": verdict, "at": time.strftime("%Y-%m-%d %H:%M"), "shown_as": item.get("why", ""),
           "score": item.get("score", ""), "group": item.get("group", ""), "round": item.get("round", "")}
    path = Path(path or MARKS)
    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)
    return row


def _scorer(group: str):
    """The latest network, else today's taste model: (score_many, which, round)."""
    from . import net
    j = net.load(group)
    if j is not None:
        past = net.rounds(group)
        return j.score_many, "network", (past[-1]["round"] if past else None)
    m = tm.load(group, personal=False)
    if m is not None:
        return (lambda ds: np.array([m.score(d) for d in ds])), "taste model", None
    return None, None, None


def build(queue: Path | None = None, top_n: int = TOP_N, unsure_n: int = UNSURE_N, marks_path: Path | None = None) -> dict:
    """The queue: per group the top_n highest rated vlogs she hasn't marked,
    and the unsure_n nearest the line between the pros and the rest."""
    descs = tm._read_descriptions(tm.DESCRIPTIONS)
    rows = {r["id"]: r for r in tm._csv_rows()}
    done = seen(marks_path)
    items = []
    for group in tm.GROUPS:
        score_many, which, rnd = _scorer(group)
        if score_many is None:
            continue
        pool = [d for d in descs if (rows.get(d["id"]) or {}).get("group", d.get("group")) == group
                and (rows.get(d["id"]) or {}).get("status") != "not a vlog" and d.get("shots")]
        if not pool:
            continue
        sc = np.asarray(score_many(pool), float)
        verdict = [(rows.get(d["id"]) or {}).get("verdict") for d in pool]
        pros = sc[[v in ("good", "sarah") for v in verdict]]
        rest = sc[[v in ("ordinary", "small") for v in verdict]]
        line = (float(np.median(pros)) + float(np.median(rest))) / 2 if len(pros) and len(rest) \
            else float(np.quantile(pros, 0.25)) if len(pros) else float(np.median(sc))
        open_ = [k for k, d in enumerate(pool) if d["id"] not in done]
        top = sorted(open_, key=lambda k: -sc[k])[:top_n]
        unsure = [k for k in sorted(open_, key=lambda k: abs(sc[k] - line)) if k not in top][:unsure_n]
        ranks = {k: r for r, k in enumerate(np.argsort(-sc))}
        for k, why in [(k, "top") for k in top] + [(k, "unsure") for k in unsure]:
            d, r = pool[k], rows.get(pool[k]["id"]) or {}
            url = r.get("url_or_file") or ""
            items.append({"id": d["id"], "group": group, "title": r.get("title") or d["id"],
                          "creator": r.get("creator") or "", "url": url if url.startswith("http") else None,
                          "thumb": thumb(url), "score": round(float(sc[k]), 3),
                          "rank": int(ranks[k]) + 1, "of": len(pool), "why": why,
                          "set_says": r.get("verdict") or "", "judge": which, "round": rnd})
    out = {"kind": "vibecut-taste-review", "built": time.strftime("%Y-%m-%d %H:%M"), "items": items,
           "marked": len(marks(marks_path))}
    queue = Path(queue or QUEUE)
    queue.parent.mkdir(parents=True, exist_ok=True)
    queue.write_text(json.dumps(out, indent=1))
    return out


def load(queue: Path | None = None, marks_path: Path | None = None) -> dict:
    """The queue as built, minus what she has marked since."""
    try:
        q = json.loads(Path(queue or QUEUE).read_text())
    except (OSError, ValueError):
        return {"items": [], "marked": len(marks(marks_path)), "built": None}
    done = seen(marks_path)
    q["items"] = [x for x in q.get("items") or [] if x["id"] not in done]
    q["marked"] = len(marks(marks_path))
    return q


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m taste.review")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    sub.add_parser("show")
    m = sub.add_parser("mark")
    m.add_argument("id")
    m.add_argument("verdict", choices=list(VERDICTS))
    a = ap.parse_args(argv)
    if a.cmd == "mark":
        print(mark(a.id, a.verdict))
        return 0
    q = build() if a.cmd == "build" else load()
    for x in q["items"]:
        print(f"{x['id']} [{x['why']}] {x['score']:+.2f} #{x['rank']}/{x['of']}  {x['creator']}: {x['title'][:60]}  {x['url'] or ''}")
    print(f"{len(q['items'])} to mark; {q['marked']} marked so far")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
