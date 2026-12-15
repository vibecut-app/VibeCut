"""A creative asset on the board (graphics.py piece "asset"): added, edited
and removed by the same ops as any graphic animation, its parameters held to
the registry, and never carrying words nobody gave it.

Each check has a control: the same op with one thing different.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from web.backend import creative, graphics as gx   # noqa: E402

FAILED: list[str] = []


def ok(what: str, cond: bool, got=None) -> None:
    print(("  ok   " if cond else "  FAIL ") + what + ("" if cond else f"  [{got!r}]"))
    if not cond:
        FAILED.append(what)


def board() -> dict:
    return {"beats": [{"id": "b1", "title": "Morning", "shots": [{"id": "s1", "start": 0.0, "end": 4.0}, {"id": "s2", "start": 1.0, "end": 5.0}]},
                      {"id": "b2", "title": "Coffee", "shots": [{"id": "s3", "start": 0.0, "end": 6.0}]}]}


CAT = type("Cat", (), {"shots": {}})()   # a catalogue that knows no clip: no time, no place
n = iter(range(1000))
new_id = lambda: f"{next(n):03d}"   # noqa: E731


def add(b: dict, **op) -> dict:
    gx.apply(b, {"op": "add_graphic", "piece": "asset", **op}, new_id)
    return b["graphics"][-1]


def refused(fn) -> str | None:
    try:
        fn()
    except gx.GraphicError as e:
        return str(e)
    return None


print("an asset goes on like any graphic")
b = board()
g = add(b, asset="genz.arrow", start=5.0, params={"text": "this one!!", "point": {"x": 0.3, "y": 0.4}})
ok("it is on the board with its asset and its parameters", g["piece"] == "asset" and g["asset"] == "genz.arrow" and g["params"]["text"] == "this one!!", g)
ok("it hangs off the shot under the moment asked for", g["anchor"] == {"to": "shot", "id": "s2"} and abs(g["at"] - 1.0) < 1e-6, g)
ok("it lasts as long as the registry says", g["dur"] == creative.get("genz.arrow")["life_s"], g["dur"])
ok("a length that is asked for is kept (control)", add(board(), asset="genz.arrow", start=0, dur=1.5)["dur"] == 1.5)
ok("every parameter of the asset is there, held to its schema", set(g["params"]) == {q["key"] for q in creative.get("genz.arrow")["params"]}, g["params"])
r = gx.public(b, CAT)["items"]
ok("it is resolved to seconds of the edit for the browser", len(r) == 1 and r[0]["start"] == 5.0 and r[0]["asset"] == "genz.arrow", r)

print("it never says what nobody gave it")
g = add(board(), asset="nyc.masthead", start=0)
sample = creative.get("nyc.masthead")["params"]
ok("a title nobody supplied is empty, not the gallery's sample", g["params"]["title"] == "" and g["params"]["kicker"] == "", g["params"])
ok("the look still takes its default (control)", g["params"]["colour"] == next(q["default"] for q in sample if q["key"] == "colour"))
ok("a film border's edge print is decoration and keeps its own", add(board(), asset="film.border", start=0)["params"]["stock"] != "")
g = add(board(), asset="nyc.masthead", start=0, params={"title": "Sunday"})
ok("a title that is supplied is kept (control)", g["params"]["title"] == "Sunday")

print("what it can't draw is corrected or refused")
ok("an asset that doesn't exist is refused", bool(refused(lambda: add(board(), asset="nyc.billboard", start=0))))
ok("no asset named is refused", bool(refused(lambda: add(board(), start=0))))
ok("parameters on another piece are refused", bool(refused(lambda: gx.apply(board(), {"op": "add_graphic", "piece": "pin", "start": 0, "params": {"text": "x"}}, new_id))))
g = add(board(), asset="kr.note", start=0, params={"text": "latte", "point": {"x": 4, "y": -1}, "colour": "neon", "nonsense": 1})
ok("a point outside the frame is brought inside", 0 <= g["params"]["point"]["x"] <= 1 and 0 <= g["params"]["point"]["y"] <= 1, g["params"]["point"])
ok("a colour from another collection falls back", g["params"]["colour"] in creative.collection_of("kr.note")["colours"], g["params"]["colour"])
ok("an unknown parameter is dropped", "nonsense" not in g["params"])

print("edited and removed by the same ops")
b = board()
g = add(b, asset="kr.note", start=0, params={"text": "latte", "sub": "the usual"})
before = copy.deepcopy(b)
gx.apply(b, {"op": "edit_graphic", "graphic": g["id"], "params": {"text": "oat latte"}}, new_id)
g2 = b["graphics"][0]
ok("one parameter changes", g2["params"]["text"] == "oat latte")
ok("the others stay as they were", g2["params"]["sub"] == "the usual" and g2["params"]["point"] == before["graphics"][0]["params"]["point"], g2["params"])
lines = gx.describe(before, b)
ok("the turn says what changed, by the asset's name", len(lines) == 1 and "leader-line note" in lines[0]["text"] and "settings" in lines[0]["text"], lines)
ok("adding it is said by its name", "leader-line note" in gx.describe(board(), before)[0]["text"], gx.describe(board(), before))
gx.apply(b, {"op": "drop_graphic", "graphic": g["id"]}, new_id)
ok("it is gone", not b.get("graphics"))
b = board()
add(b, asset="genz.scribble", start=5.0)
b["beats"][0]["shots"].pop()
gx.prune(b)
ok("it goes with the shot it was on", not b.get("graphics"))

print("beside a motion design: each keeps its own parameters")
b = board()
a = add(b, asset="kr.note", start=0, params={"text": "latte"})
gx.apply(b, {"op": "add_graphic", "piece": "motion", "design": "margin", "start": 5.0, "params": {"words": "a slow one"}}, new_id)
m = b["graphics"][1]
ok("both are on the video", [g["piece"] for g in b["graphics"]] == ["asset", "motion"], b["graphics"])
ok("the design has its composition, the asset has none", bool(m.get("comp")) and "comp" not in b["graphics"][0])
before = copy.deepcopy(b)
gx.apply(b, {"op": "edit_graphic", "graphic": m["id"], "params": {"words": "a quick one"}}, new_id)
lines = gx.describe(before, b)
ok("the design's words change and the asset is untouched", b["graphics"][1]["params"]["words"] == "a quick one" and b["graphics"][0] == before["graphics"][0])
ok("said once, by the design's name", len(lines) == 1 and "margin note" in lines[0]["text"] and "words" in lines[0]["text"] and "settings" not in lines[0]["text"], lines)
before = copy.deepcopy(b)
gx.apply(b, {"op": "edit_graphic", "graphic": a["id"], "params": {"text": "oat latte"}}, new_id)
ok("the asset's words change and the design is untouched (control)", b["graphics"][0]["params"]["text"] == "oat latte" and b["graphics"][1] == before["graphics"][1])
gx.apply(b, {"op": "edit_graphic", "graphic": a["id"], "off": True}, new_id)
ok("an asset can be switched off and keeps its words", b["graphics"][0]["off"] is True and b["graphics"][0]["params"]["text"] == "oat latte")
ok("an asset has no design to swap", bool(refused(lambda: gx.apply(b, {"op": "edit_graphic", "graphic": a["id"], "design": "margin"}, new_id))))

print("put on by hand, it starts from what the edit knows")
w = gx.asset_words("nyc.location", board(), CAT, 9.0, "Project 3")
ok("the location card takes the part's number and name", w["number"] == "02" and w["place"] == "Coffee", w)
w0 = gx.asset_words("nyc.location", board(), CAT, 1.0, "Project 3")
ok("another moment, another part (control)", w0["number"] == "01" and w0["place"] == "Morning", w0)
ok("no recording time, no time shown", w["line"] == "" and gx.asset_words("diary.timestamp", board(), CAT, 1.0, "x") == {"date": "", "time": ""})
ok("marker words are hers to write", gx.asset_words("genz.arrow", board(), CAT, 1.0, "x") == {})

print()
print("ALL PASS" if not FAILED else f"{len(FAILED)} FAILED: " + "; ".join(FAILED))
sys.exit(1 if FAILED else 0)
