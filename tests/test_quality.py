"""The seven questions about a cut (bench/quality.py), and the hard shoots.

Each question gets a pair of cuts of the same footage that differ in one
respect; the answer must fall by what was built in, and the others stay.

    python tests/test_quality.py
"""

from __future__ import annotations

import os
import sys
import tempfile

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-quality-"))
os.environ["ANTHROPIC_API_KEY"] = os.environ["OPENAI_API_KEY"] = ""
os.environ["VIBECUT_AGENT"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def main() -> int:
    from bench import critic_audit as A, hard as H, quality as Q
    rng = np.random.default_rng(1)
    look = rng.normal(size=32)
    look = look / np.linalg.norm(look)
    c = {}
    for stop in range(4):
        for j in range(2):
            k = f"c{stop}{j}"
            c[k] = H.clip(k, stop * 100 + j * 3, rng, place=stop, labels=[f"thing{stop}{j}"], dur=10.0,
                          laugh=[(4, 6)] if k == "c10" else (), voiced=[(2.0, 5.0)] if k == "c20" else (),
                          motion=1.0 if k == "c31" else 25.0)
    c["twin"] = H.clip("twin", 101, rng, place=1, labels=["same"], look=look, dur=10.0)
    c["twin2"] = H.clip("twin2", 102, rng, place=1, labels=["same"], look=look, dur=10.0)
    P = Q.Piece
    good = [P("c00", 1, 4), P("c10", 3, 7), P("c20", 1, 6), P("c30", 2, 5)]
    truth = [([p.clip_id], p.start, p.end) for p in good]
    base = Q.read(good, c, truth)
    check("a sound cut answers all seven with a full mark", all(base[k]["value"] == 1.0 for k in Q.NAMES), Q.line(base))

    def fell(name: str, cut: list, also: tuple = ()) -> dict:
        r = Q.read(cut, c, truth)
        moved = {k for k in Q.NAMES if r[k]["value"] is None or r[k]["value"] < 0.999}
        check(f"{name} falls, and only what goes with it", name in moved and moved <= {name, "fixes", *also}, Q.line(r))
        return r

    r = fell("story", [good[2], good[0], good[1], good[3]])
    check("... two of six pairs are out of order", abs(r["story"]["in_order"] - 4 / 6) < 1e-6 and r["fixes"]["move"] == 1)
    r = fell("feeling", [good[0], P("c10", 0, 3.5), good[2], good[3]], ("selection",))
    check("... the laugh is there to be had and nobody hears it", r["feeling"]["laughs"] == 1 and r["feeling"]["whole"] == 0)
    r = fell("sound", [good[0], good[1], P("c20", 1, 3.5), good[3]])
    check("... the sentence is cut off where it was cut", r["sound"]["cut_off"] == [["c20", 3.5]], str(r["sound"]["cut_off"]))
    r = fell("pacing", [good[0], good[1], good[2], P("c31", 0, 9)], ("selection",))
    check("... nine seconds of nothing: four too many", abs(r["pacing"]["dead_s"] - 4.0) < 1e-6)
    r = Q.read([*good, P("c00", 5, 5.3)], c, truth)
    check("... and a shot too short to see is counted", abs(r["pacing"]["too_short"] - 0.2) < 1e-6)
    r = Q.read([P("twin", 1, 4), P("twin2", 1, 4)], c)
    check("variety: the same view twice, one stop of the two it could show", r["variety"]["again"] == 1 and r["variety"]["value"] == 0.5)
    r = Q.read([good[0], good[1], good[2], P("c31", 6, 8)], c, truth)
    check("selection: three of four clips", abs(r["selection"]["value"] - 0.75) < 1e-6 and r["selection"]["at_random"] < 0.5)
    check("fixes: one to take out, one to put in", (r["fixes"]["delete"], r["fixes"]["add"], r["fixes"]["move"], r["fixes"]["trim"]) == (1, 1, 0, 0))
    r = Q.read([good[0], good[1]], {k: c[k] for k in ("c00", "c11", "c10")} | {"c10": {**c["c10"], "sound": {}}})
    check("nothing heard and no editor's cut: not answered, never a pass", r["feeling"]["value"] is None and r["sound"]["value"] is None
          and r["selection"]["value"] is None and r["fixes"]["value"] is None)

    print("the hard shoots")
    for case in H.CASES:
        a, must = H.shoot(case, 3)
        b, _ = H.shoot(case, 3)
        check(f"{case}: the same seed is the same shoot, every must is in it", list(a) == list(b) and all(i in a for t in must for i in t[0]))

    print("who a judge agrees with")
    from taste import model as tm, teacher as T
    descs, rows = tm._read_descriptions(tm.HERE / "descriptions"), tm._csv_rows()
    who = A.who_made(rows)
    few = set(sorted({who[d["id"]] for d in descs if d.get("group") == "short" and d["id"] in who})[:10])   # ten creators: quick
    descs = [d for d in descs if who.get(d["id"]) in few]
    ok = {r["id"] for r in rows if r.get("verdict") in ("good", "sarah") and r.get("status") != "not a vlog"}
    by = {d["id"]: T.window(d) for d in tm._usable(descs, "short")[0] if d["id"] in ok}
    pace = {i: A.SIMPLE["more shots a minute"](d) for i, d in by.items()}
    pairs = [(a, b) for a in sorted(by) for b in sorted(by) if a < b and who[a] != who[b]]
    pairs = [pairs[k] for k in rng.choice(len(pairs), min(80, len(pairs)), replace=False)]
    A.FOLDS, A.BOOTS = 2, 300
    def judged(first) -> dict:
        lab = [{"better": a if first(a, b) else b, "worse": b if first(a, b) else a, "sure": True} for a, b in pairs]
        return {k: v["all"] for k, v in A.audit(descs, rows, lab, "short")["scores"].items()}
    fast, coin = judged(lambda a, b: pace[a] > pace[b]), judged(lambda a, b: rng.random() < 0.5)
    check("a judge who only counts cuts is found out", fast["more shots a minute"]["right"] == 1.0 and fast["longer shots"]["right"] < 0.3,
          str(fast["more shots a minute"]))
    check("a judge who flips a coin agrees with nobody", all(v["low"] <= 0.5 <= v["high"] for k, v in coin.items()
          if k in ("more shots a minute", "taste model, unseen creators", "fitted on the judge's other answers")),
          str({k: v["right"] for k, v in coin.items()}))
    print(f"\n{len(failures)} failed: {failures}" if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
