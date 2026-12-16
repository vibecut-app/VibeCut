"""The taste network learns by gradient descent, her marks reach it, the
pretrained eye's numbers ride along, and the review lists what it rates
highest.

1. the gradients the network trains on are the true ones (finite
   differences, with and without dropout);
2. on generated creators it never saw, it puts a real edit over its
   damaged copy, as today's linear model does;
3. her Good / Not good marks become pairs at the admin weight; a later
   "Can't tell" takes a mark back;
4. a damaged copy finds each shot's picture where that shot came from in
   the real edit; pictures change the score, and save / load keeps it;
5. rounds are numbered, say what changed, and read in plain words;
6. the review: the top rated and the nearest the line, never one she has
   answered, the platform's own thumbnail, her mark written down; and the
   same through the app's API (a visitor can't mark);
7. the collector's helpers (the weakest vlog, a search result's kind, the
   day's queries) and the nightly job's launchd file.

No network, no model download, no torch (the eye is stood in for).

    python tests/test_taste_net.py
"""

from __future__ import annotations

import csv
import json
import os
import plistlib
import sys
import tempfile
import time
from pathlib import Path

os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-taste-net-")
os.environ.setdefault("VIBECUT_BED", "0")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import numpy as np  # noqa: E402

import test_taste_model as TM  # noqa: E402  (the generator of edits cut the way good vlogs are)
from taste import collect, net, nightly, review  # noqa: E402
from taste import model as tm  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def _rows(descs: list[dict], who: dict) -> list[dict]:
    return [{"id": d["id"], "group": d["group"], "creator": who[d["id"]], "verdict": "good", "status": "described",
             "title": f"vlog {d['id']}", "url_or_file": f"https://www.youtube.com/watch?v={d['id']:_<11}"[:43]}
            for d in descs]


# --------------------------------------------------------------------------
# 1. the gradients
# --------------------------------------------------------------------------

def gradients() -> None:
    print("gradients")
    rng = np.random.default_rng(3)
    B, L, F, v = 5, 7, 6, 4
    P = rng.normal(size=(B, L, F))
    M = np.ones((B, L), bool)
    M[1, 4:] = False
    M[3, 2:] = False
    V = rng.normal(size=(B, v))
    a, b, w = np.array([0, 2, 4, 1]), np.array([1, 3, 0, 2]), np.array([1.0, 0.5, 2.0, 1.0])
    for drop in (None, (rng.random((B, 2 * 3 + v)) < 0.8) / 0.8):
        p = net.init(F, v, 3, 4, rng)
        p["wl"] = rng.normal(0, 0.3, v)
        s, cache = net.forward(p, P, M, V, drop)
        _, ds = net._pair_loss(s, a, b, w)
        g = net.backward(p, cache, ds)
        worst = 0.0
        for name, x in p.items():
            for idx in list(np.ndindex(x.shape))[:12]:
                old = x[idx]
                x[idx] = old + 1e-6
                up = net._pair_loss(net.forward(p, P, M, V, drop)[0], a, b, w)[0]
                x[idx] = old - 1e-6
                dn = net._pair_loss(net.forward(p, P, M, V, drop)[0], a, b, w)[0]
                x[idx] = old
                worst = max(worst, abs((up - dn) / 2e-6 - g[name][idx]))
        check(f"backward matches finite differences ({'with' if drop is not None else 'no'} dropout)",
              worst < 1e-6, f"worst error {worst:.1e}")


# --------------------------------------------------------------------------
# 2-5. learning, marks, the eye, rounds
# --------------------------------------------------------------------------

def learning() -> tuple[list[dict], dict, net.Data]:
    print("learning")
    descs, who = TM.shoot("short", range(6), per=4)
    rows = _rows(descs, who)
    D = net.gather("short", descs, rows, marks={}, personal={}, eye_folder=Path(tempfile.mkdtemp()))
    check("every real edit is an item, with damaged copies paired under it",
          sum(D.real) == len(descs) and len(D.pairs["broken"]) > 5 * len(descs), f"{D.counts()}")
    cfg = net.settings() | {"folds": 3, "seeds": 1, "epochs": 12}
    t0 = time.time()
    card, kept = net.run_round(D, cfg, quick=False, log=lambda s: None)
    br = card["broken"]
    check("on creators it never saw, a real edit beats its damaged copy most of the time",
          br["net"] > 0.75, f"network {br['net']:.2f}, today's model {br['today']:.2f} ({time.time() - t0:.0f} s)")
    check("…and the baseline it is held against is computed on the same folds", br["today"] is not None)
    check("damage it was never shown is scored too", "unseen_damage" in card)
    j = net.Judge("short", kept["params"], kept["mu"], kept["sd"], kept["base"], kept["max_shots"], pca=kept["pca"])
    real = descs[0]
    worse = [tm.BREAKERS["shuffle_all"](net._tagged(d), tm._rng(9, d["id"], "shuffle_all")) for d in descs]
    hits = np.mean([j.score(d) > j.score(w) for d, w in zip(descs, worse) if w is not None])
    check("the trained judge puts the real edits over their shuffled copies", hits > 0.8, f"{hits:.0%}")
    return descs, who, D


def marks(descs: list[dict], who: dict) -> None:
    print("her marks")
    rows = _rows(descs, who)
    a, b = descs[0]["id"], descs[5]["id"]
    D = net.gather("short", descs, rows, marks={a: "good", b: "not"}, personal={}, eye_folder=Path(tempfile.mkdtemp()))
    idx = {d["id"]: k for k, d in enumerate(D.items) if D.real[k]}
    ap = D.pairs["admin"]
    w = net.settings()["weight"]["admin"]
    check("her Good over her Not good is one pair, at the admin weight",
          [(x, y) for x, y, _, _ in ap] == [(idx[a], idx[b])] and abs(ap[0][2] - w) < 1e-9, f"{ap}")
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "marks.csv"
        review.mark(a, "good", path=p, queue=Path(t) / "none.json")
        review.mark(b, "not", path=p, queue=Path(t) / "none.json")
        review.mark(a, "skip", path=p, queue=Path(t) / "none.json")
        check("a later Can't tell takes the earlier mark back", net.read_marks(p) == {b: "not"}, f"{net.read_marks(p)}")
        check("…and is still remembered as answered", set(review.seen(p)) == {a, b} and set(review.marks(p)) == {b})


def eyes(descs: list[dict], who: dict) -> None:
    print("the eye")
    real = net._tagged(descs[1])
    n = len(real["shots"])
    vec = np.random.default_rng(1).normal(size=(n, 64))
    rev = dict(real, shots=list(reversed(real["shots"])))
    rows = net.eye_rows(rev, vec)
    check("a copy with its shots moved finds each shot's own picture",
          rows is not None and np.allclose(rows, vec[::-1]))
    check("a picture vector of the wrong length is not used", net.eye_rows(dict(real, _eye=vec[:-1]), None) is None)
    m = net.shot_matrix(real)
    pca = net.eye_fit([vec], 8)
    full = net.with_eye(m, vec, pca)
    none = net.with_eye(m, None, pca)
    check("with the eye, each shot carries its picture's 8 directions and that it has one",
          full.shape == (n, net.S + 9) and np.all(full[:, -1] == 1) and np.all(none[:, -1] == 0)
          and np.isnan(none[:, net.S]).all())

    # a round with pictures: eye vectors that follow the creator's look
    folder = Path(tempfile.mkdtemp())
    rng = np.random.default_rng(5)
    look = {c: rng.normal(size=32) for c in set(who.values())}
    from taste import eye as E
    for d in descs:
        v = np.stack([look[who[d["id"]]] + rng.normal(0, 0.3, 32) for _ in d["shots"]])
        E.save(d["id"], v / np.linalg.norm(v, axis=1, keepdims=True), folder=folder)
    D = net.gather("short", descs, _rows(descs, who), marks={}, personal={}, eye_folder=folder)
    check("the saved pictures are found for every real edit", len(D.eyes) == len(descs), f"{len(D.eyes)} of {len(descs)}")
    cfg = net.settings() | {"folds": 3, "seeds": 1, "epochs": 6, "eye_dims": 4}
    card, kept = net.run_round(D, cfg, quick=True, log=lambda s: None)
    check("a round with pictures runs and keeps the picture directions", kept["pca"] is not None and card["broken"]["net"] > 0.5)
    j = net.Judge("short", kept["params"], kept["mu"], kept["sd"], kept["base"], kept["max_shots"], pca=kept["pca"])
    d = descs[2]
    v = E.load(d["id"], folder)
    with_pic = dict(d, _eye=v.tolist())
    check("a board that carries its pictures scores differently from one without", abs(j.score(with_pic) - j.score(d)) > 1e-9)
    back = net.Judge.from_json(json.loads(json.dumps(j.to_json())))
    check("save / load keeps the scores, pictures included",
          abs(back.score(with_pic) - j.score(with_pic)) < 1e-9 and abs(back.score(d) - j.score(d)) < 1e-9)
    check("the eye's file keeps numbers only", set(np.load(folder / f"{d['id']}.npz").files) == {"vec", "model", "version"})


def rounds(D: net.Data) -> None:
    print("rounds")
    folder = Path(tempfile.mkdtemp())
    cfg = net.settings()
    card1 = {"broken": {"net": 0.8, "today": 0.82, "linear_all": 0.81, "pairs": 100, "low": 0.75, "high": 0.85}}
    card2 = {"broken": {"net": 0.86, "today": 0.82, "linear_all": 0.81, "pairs": 120, "low": 0.8, "high": 0.9},
             "admin": {"net": 0.7, "today": 0.5, "linear_all": 0.55, "pairs": 10}}
    net.write_round("short", card1, D, cfg, False, folder=folder)
    rec = net.write_round("short", card2, D, cfg, False, folder=folder)
    check("rounds are numbered and say what changed", rec["round"] == 2 and rec["change"] == {"broken": 0.06}, f"{rec.get('change')}")
    md = (folder / "short-latest.md").read_text()
    check("the scorecard reads in plain words, her marks included",
          "round 2" in md and "+6 points" in md and net.TASK_SAYS["admin"] in md, md.splitlines()[0])
    check("the ledger lists both", [r["round"] for r in net.rounds("short", folder)] == [1, 2])


# --------------------------------------------------------------------------
# 6. the review
# --------------------------------------------------------------------------

def _stand_in(descs, rows, scores):
    """review.build over these descriptions and rows, scored by `scores`."""
    saved = (tm._read_descriptions, tm._csv_rows, review._scorer)
    tm._read_descriptions = lambda folder=None: [dict(d) for d in descs]
    tm._csv_rows = lambda: [dict(r) for r in rows]
    review._scorer = lambda g: ((lambda ds: np.array([scores[d["id"]] for d in ds])), "network", 4) if g == "short" else (None, None, None)
    return saved


def _restore(saved):
    tm._read_descriptions, tm._csv_rows, review._scorer = saved


def reviewing(descs: list[dict], who: dict) -> None:
    print("the review")
    rows = _rows(descs, who)
    for r in rows[-4:]:
        r["verdict"] = "ordinary"
    rows[0]["status"] = "not a vlog"
    scores = {d["id"]: float(k) for k, d in enumerate(descs)}        # the last ones rate highest
    saved = _stand_in(descs, rows, scores)
    try:
        with tempfile.TemporaryDirectory() as t:
            q, m = Path(t) / "queue.json", Path(t) / "marks.csv"
            top_id = descs[-1]["id"]
            review.mark(top_id, "good", path=m, queue=q)
            out = review.build(queue=q, top_n=3, unsure_n=2, marks_path=m)
            items = out["items"]
            tops = [x["id"] for x in items if x["why"] == "top"]
            want = [d["id"] for d in descs[::-1] if d["id"] != top_id][:3]
            check("the top rated it hasn't asked about, highest first", tops == want, f"{tops} vs {want}")
            check("a video she already answered isn't asked again", top_id not in {x["id"] for x in items})
            check("a video called not a vlog is never listed", descs[0]["id"] not in {x["id"] for x in items})
            unsure = [x for x in items if x["why"] == "unsure"]
            pros = [scores[d["id"]] for d, r in zip(descs, rows) if r["verdict"] == "good" and r["status"] != "not a vlog"]
            rest = [scores[d["id"]] for d, r in zip(descs, rows) if r["verdict"] == "ordinary"]
            line = (np.median(pros) + np.median(rest)) / 2
            near = sorted((d["id"] for d in descs[1:] if d["id"] not in tops and d["id"] != top_id),
                          key=lambda i: abs(scores[i] - line))[:2]
            check("two more from the line between the pros and the rest", sorted(x["id"] for x in unsure) == sorted(near),
                  f"{[x['id'] for x in unsure]} vs {near} (line {line:.1f})")
            x = items[0]
            check("each shows the platform's own thumbnail and link, nothing of the video",
                  x["thumb"].startswith("https://i.ytimg.com/vi/") and x["url"].startswith("https://www.youtube.com/")
                  and x["rank"] >= 1 and x["of"] == len(descs) - 1)
            row = review.mark(x["id"], "not", path=m, queue=q)
            check("her mark is written down with what it was shown as", row["shown_as"] == "top" and row["round"] == 4)
            left = review.load(queue=q, marks_path=m)
            check("…and leaves the list", x["id"] not in {i["id"] for i in left["items"]} and left["marked"] == 2)
            try:
                review.mark(x["id"], "maybe", path=m, queue=q)
                check("a mark is good, not or skip", False)
            except ValueError:
                check("a mark is good, not or skip", True)
    finally:
        _restore(saved)


def through_api(descs: list[dict], who: dict) -> None:
    print("through the API")
    from fastapi.testclient import TestClient
    from web.backend import app as backend
    tmp = Path(tempfile.mkdtemp())
    old = (review.QUEUE, review.MARKS, net.MARKS, net.ROUNDS)
    review.QUEUE, review.MARKS = tmp / "queue.json", tmp / "marks.csv"
    net.MARKS, net.ROUNDS = review.MARKS, tmp / "rounds"
    rows = _rows(descs, who)
    saved = _stand_in(descs, rows, {d["id"]: float(k) for k, d in enumerate(descs)})
    try:
        with TestClient(backend.app) as c:
            r = c.get("/api/taste/review").json()
            check("before a build there is nothing to look at", r["items"] == [] and r["marked"] == 0)
            r = c.post("/api/taste/review/build")
            print("   ", r.status_code, r.text[:300]) if r.status_code != 200 else None
            r = r.json()
            check("a build lists them", len(r["items"]) == review.TOP_N + review.UNSURE_N, f"{len(r['items'])}")
            vid = r["items"][0]["id"]
            r2 = c.post("/api/taste/review/mark", json={"id": vid, "mark": "good"}).json()
            check("Good is kept and the video leaves the list",
                  r2["marked"] == 1 and vid not in {x["id"] for x in r2["items"]} and net.read_marks() == {vid: "good"})
            bad = c.post("/api/taste/review/mark", json={"id": "nope", "mark": "good"})
            check("a video that was never shown can't be marked", bad.status_code == 404)
            vis = c.post("/api/taste/review/mark", json={"id": r2["items"][0]["id"], "mark": "not"},
                         headers={"x-vibecut-visitor": "1"})
            check("a visitor may look but not mark", vis.status_code == 401 and len(net.read_marks()) == 1)
            check("until she has marked a few, there's no agreement to show", r2["agreement"] == {"long": None, "short": None})
    finally:
        _restore(saved)
        review.QUEUE, review.MARKS, net.MARKS, net.ROUNDS = old


# --------------------------------------------------------------------------
# 7. the collector's helpers and the nightly job
# --------------------------------------------------------------------------

def collector() -> None:
    print("the collector")
    v = lambda i, views, likes: {"webpage_url": f"u{i}", "view_count": views, "like_count": likes}  # noqa: E731
    vids = [v(0, 1000, 50), v(1, 900, 9), v(2, 50, 0.5), v(3, 1200, 30), v(4, 800, 40)]
    w = collect.weakest(vids, [vids[0]])
    check("the weakest is the fewest likes per view among the watched ones, never a pick",
          w is not None and w["webpage_url"] == "u1", f"{w and w['webpage_url']}")
    check("…and none from fewer than three", collect.weakest(vids[:2], []) is None)
    base = {"title": "a day in my life vlog", "duration": 600, "extractor_key": "Youtube"}
    check("a big channel's vlog is a creator to learn from", collect.classify(base | {"channel_follower_count": 250_000}) == "pro")
    check("a small channel's vlog is an amateur's", collect.classify(base | {"channel_follower_count": 800}) == "small")
    check("the middle, or no follower count, is neither",
          collect.classify(base | {"channel_follower_count": 40_000}) is None and collect.classify(base) is None)
    seen = set()
    for day in range(len(collect.QUERIES)):
        seen.update(collect.queries_for(day))
    check("every query comes round in turn", seen == set(collect.QUERIES) and collect.queries_for(3) != collect.queries_for(4))


def nightly_job() -> None:
    print("the nightly job")
    x = plistlib.loads(nightly.plist("/v/bin/python", Path("/r")).encode())
    check("launchd runs the collector's night at 02:30 from the repo",
          x["Label"] == nightly.LABEL and x["StartCalendarInterval"] == {"Hour": 2, "Minute": 30}
          and x["ProgramArguments"] == ["/v/bin/python", "-m", "taste.nightly", "run"] and x["WorkingDirectory"] == "/r")
    old = nightly.LOCK
    try:
        nightly.LOCK = Path(tempfile.mkdtemp()) / "running.lock"
        check("no lock, no run going", not nightly._locked())
        nightly.LOCK.write_text(str(os.getpid()))
        check("a lock held by a live process stops a second run", nightly._locked())
        nightly.LOCK.write_text("999999999")
        check("a lock left by a run that died doesn't", not nightly._locked())
    finally:
        nightly.LOCK = old


def main() -> int:
    t0 = time.time()
    gradients()
    descs, who, D = learning()
    marks(descs, who)
    eyes(descs, who)
    rounds(D)
    reviewing(descs, who)
    through_api(descs, who)
    collector()
    nightly_job()
    print(f"\n{time.time() - t0:.1f} s")
    if failures:
        print(f"{len(failures)} failed: " + "; ".join(failures))
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
