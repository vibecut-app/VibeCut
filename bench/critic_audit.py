"""Does the critic agree with a judge who never saw how it was trained?

    python -m bench.critic_audit --labels taste/teacher/pairs.jsonl [--out audit.json]

The taste model learnt to tell a pro's real cut from a damaged copy of it.
Nothing in that says it can tell a better real cut from a worse one, which is
what `bench.critic` and Make use it for. This asks that question directly, on
pairs of two *real* vlogs a separate judge compared (taste/teacher_pairs.py:
each pair asked both ways round, the label kept only when both answers agree).

Fair on purpose:
  * the model scoring a pair never saw either creator (creators in FOLDS
    folds; the folds of both sides are left out of the fit),
  * it reads the same stretch the judge was shown (`teacher.window`),
  * simple rules of one reading each stand beside it, and so does a scorer
    fitted on the judge's own answers about other creators -- the ceiling
    these readings have,
  * the interval resamples creators, not pairs: a creator's vlogs are not
    independent.

The labels hold a judge's answers about creators' videos, so they stay on
the Mac that made them; only the numbers this prints are for the repo.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from taste import model as tm
from taste import teacher as T
from taste import teacher_pairs as TP

FOLDS = 5
BOOTS = 2000
PRIOR_L2 = 10.0      # the judge-trained scorer: strong, there are few labels [prior]

# One reading each, the direction decided beforehand from what editors say,
# never from these labels.
SIMPLE = {
    "more shots a minute": lambda d: len(d["shots"]) / max(1e-6, sum(s["d"] for s in d["shots"])),
    "longer shots": lambda d: float(np.median([s["d"] for s in d["shots"]])),
    "more varied shot lengths": lambda d: float(np.std(np.log([max(0.05, s["d"]) for s in d["shots"]]))),
    "more kinds of picture": lambda d: len({x for s in d["shots"] for x in (s.get("labels") or [])[:3]}) / max(1, len(d["shots"])),
    "less talk": lambda d: -_mean(d, "voice"),
    "more face": lambda d: _mean(d, "face"),
    "prettier pictures": lambda d: _mean(d, "aesthetic"),
    "more laughter": lambda d: _mean(d, "laugh"),
}


def _mean(d: dict, key: str) -> float:
    v = [(float(s[key]), float(s["d"])) for s in d["shots"] if tm._num(s.get(key))]
    return sum(a * b for a, b in v) / sum(b for _, b in v) if v else 0.0


def who_made(rows: list[dict]) -> dict[str, str]:
    return {r["id"]: (r["creator"] or r["id"]).strip().casefold() for r in rows}


class Fitted:
    """The taste model's own fit (grammars, damaged copies, pair scorer)
    without its report: what `model.train` keeps, on the edits given."""

    def __init__(self, reals: list[dict], who: dict[str, str], seed: int = 0, only=None, l2: float = tm.L2):
        folds = sorted({who[d["id"]] for d in reals})
        self.g = tm.learn_grammars(reals)
        held = {f: tm.learn_grammars([d for d in reals if who[d["id"]] != f]) for f in folds}
        tm._centre(self.g, held, reals, who)
        xr, xb, ri, a = [], [], [], []
        per = Counter(who[d["id"]] for d in reals)
        for i, d in enumerate(reals):
            f = who[d["id"]]
            xr.append(tm.features_of(d, held[f]))
            for name, br in tm.BREAKERS.items():
                b = br(d, tm._rng(seed, d["id"], name)) if only is None or name in only else None
                if b is not None:
                    xb.append(tm.features_of(b, held[f]))
                    ri.append(i)
                    a.append(1.0 / per[f])
        xr, xb = tm._matrix(xr), tm._matrix(xb)
        self.centre, self.scale = tm._centres(xr)
        er, eb = tm._expand(xr, self.centre, self.scale), tm._expand(xb, self.centre, self.scale)
        self.mean, self.std = tm._standardise(np.vstack([er, eb]))
        a = np.array(a) * len(a) / sum(a)
        self.w = tm._fit_pairs(self.z(xr)[ri] - self.z(xb), a, l2)

    def z(self, X: np.ndarray) -> np.ndarray:
        return tm._zs(tm._expand(X, self.centre, self.scale), self.mean, self.std)

    def read(self, d: dict) -> np.ndarray:
        return self.z(tm._matrix([tm.features_of(d, self.g)]))[0]


def folds_of(creators: set[str], n: int = FOLDS, seed: int = 0) -> dict[str, int]:
    names = sorted(creators)
    order = np.random.default_rng(seed).permutation(len(names))
    return {names[k]: i % n for i, k in enumerate(order)}


def boot(hit: np.ndarray, left: list[str], right: list[str], n: int = BOOTS, seed: int = 0) -> tuple[float, float]:
    """A 90% interval for the share right, creators drawn with replacement."""
    names = sorted(set(left) | set(right))
    at = {c: i for i, c in enumerate(names)}
    i, j = np.array([at[c] for c in left]), np.array([at[c] for c in right])
    rng, out = np.random.default_rng(seed), []
    for _ in range(n):
        m = np.bincount(rng.integers(0, len(names), len(names)), minlength=len(names))
        w = np.where(i == j, m[i], m[i] * m[j]).astype(float)
        if w.sum() > 0:
            out.append(float((w * hit).sum() / w.sum()))
    return tuple(round(float(x), 3) for x in np.quantile(out, [0.05, 0.95]))


def audit(descs: list[dict], rows: list[dict], labels: list[dict], group: str, seed: int = 0) -> dict:
    """`labels`: [{better, worse, sure}] about `group`'s vlogs."""
    who = who_made(rows)
    good = {r["id"] for r in rows if r.get("verdict") in ("good", "sarah") and r.get("status") != "not a vlog"}
    reals = [d for d in tm._usable(descs, group)[0] if d["id"] in good]
    by = {d["id"]: d for d in reals}
    labels = [x for x in labels if x["better"] in by and x["worse"] in by]
    fold = folds_of({who[i] for i in by}, seed=seed)
    wins = {i: T.window(d) for i, d in by.items()}
    fits: dict = {}
    m_model, m_whole, m_judge = [], [], []
    for x in labels:
        out = frozenset(fold[who[x[k]]] for k in ("better", "worse"))
        if out not in fits:
            f = Fitted([d for d in reals if fold[who[d["id"]]] not in out], who, seed)
            z = {i: f.read(d) for i, d in wins.items()}
            whole = {i: f.read(by[i]) for i in by}
            tr = [y for y in labels if not {fold[who[y["better"]]], fold[who[y["worse"]]]} & out]
            u = tm._fit_pairs(np.array([z[y["better"]] - z[y["worse"]] for y in tr]).reshape(len(tr), len(f.w)),
                              np.ones(len(tr)), PRIOR_L2)
            fits[out] = (f.w, z, whole, u)
        w, z, whole, u = fits[out]
        m_model.append(float((z[x["better"]] - z[x["worse"]]) @ w))
        m_whole.append(float((whole[x["better"]] - whole[x["worse"]]) @ w))
        m_judge.append(float((z[x["better"]] - z[x["worse"]]) @ u))
    margins = {"taste model, unseen creators": m_model, "taste model, the whole vlog": m_whole,
               "fitted on the judge's other answers": m_judge}
    for name, fn in SIMPLE.items():
        v = {i: fn(d) for i, d in wins.items()}
        margins[name] = [v[x["better"]] - v[x["worse"]] for x in labels]
    pop = {r["id"]: float(r["likes"]) / float(r["views"]) for r in rows
           if (r.get("likes") or "").isdigit() and (r.get("views") or "").isdigit() and int(r["views"])}
    margins["more likes per view"] = [pop[x["better"]] - pop[x["worse"]] if x["better"] in pop and x["worse"] in pop
                                      else math.nan for x in labels]
    out_rows = {}
    for name, m in margins.items():
        m = np.array(m, float)
        for part, keep in (("all", np.ones(len(m), bool)), ("sure", np.array([x["sure"] for x in labels], bool))):
            k = keep & np.isfinite(m)
            if k.sum() < 10:
                continue
            h = np.where(m[k] > tm.TIE, 1.0, np.where(m[k] < -tm.TIE, 0.0, 0.5))
            sub = [x for x, y in zip(labels, k) if y]
            lo, hi = boot(h, [who[x["better"]] for x in sub], [who[x["worse"]] for x in sub])
            out_rows.setdefault(name, {})[part] = {"right": round(float(h.mean()), 3), "low": lo, "high": hi, "n": int(k.sum())}
    return {"group": group, "pairs": len(labels), "creators": len({who[x[k]] for x in labels for k in ("better", "worse")}),
            "scores": out_rows}


def read_labels(path: Path) -> list[dict]:
    a = TP.read_answers(path)
    sure = {x["pair"] for x in TP.labels(a)}
    return [dict(x, sure=x["pair"] in sure) for x in TP.labels(a, sure=T.SURE)]


def say(rep: dict) -> str:
    out = [f"{rep['group']}: {rep['pairs']} pairs of real vlogs, {rep['creators']} creators (0.5 is a coin)"]
    for name, parts in sorted(rep["scores"].items(), key=lambda kv: -kv[1]["all"]["right"]):
        out.append(f"  {name:38s}" + "   ".join(f"{p}: {v['right']:.3f} ({v['low']:.2f}-{v['high']:.2f}, n={v['n']})"
                                                for p, v in parts.items()))
    return "\n".join(out)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--labels", default=str(TP.ANSWERS))
    p.add_argument("--out")
    a = p.parse_args(argv)
    descs, rows, labels = tm._read_descriptions(tm.HERE / "descriptions"), tm._csv_rows(), read_labels(Path(a.labels))
    with ProcessPoolExecutor(2) as pool:
        jobs = [pool.submit(audit, descs, rows, [x for x in labels if x["group"] == g], g) for g in ("long", "short")]
        reps = [j.result() for j in jobs]
    print("\n\n".join(map(say, reps)))
    if a.out:
        Path(a.out).write_text(json.dumps(reps, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
