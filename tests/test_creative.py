"""The creative assets' registry and how an agent selects from it
(web/backend/creative.py, web/frontend/src/creative/registry.json).

Each check has a control that differs in one respect:

- the registry is whole: five collections, at least ten assets, every asset
  with a name, a preview, parameters, where it belongs, where it must not go,
  a rendering cost and frame shapes; every colour choice of an asset is a
  colour of its own collection (one voice per collection);
- selection follows what is known: a detail with a point gets the pointing
  assets, the same detail without one doesn't and says it needs the point;
  an asset is left out when something it must never share the screen with is
  on, and comes back when that thing isn't; a cost limit removes the dearer
  classes only; a collection keeps the answer inside it;
- parameters: clean ones come back unchanged with no notes; too long, an
  unknown choice, a point outside the frame and an unknown key are each
  corrected with a note; whatever goes in, what comes out can be drawn;
- a placement is refused when it can't be read or the frame isn't supported.

    python tests/test_creative.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from web.backend import creative as cr  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{got}]" if got and not cond else ""))
    if not cond:
        failures.append(name)


print("the registry is whole")
reg = cr.catalogue()
cols = {c["id"]: c for c in reg["collections"]}
check("five collections", list(cols) == ["nyc", "kr", "diary", "film", "genz"], str(list(cols)))
check("at least ten assets", len(reg["assets"]) >= 10, str(len(reg["assets"])))
check("every collection has at least two", all(len(cr.assets(c)) >= 2 for c in cols))
need = ("id", "collection", "name", "what", "params", "moments", "use_when", "not_when", "incompatible_with", "cost", "aspects", "life_s")
check("every asset says what the brief asks of it", all(all(a.get(k) not in (None, "", []) or k == "params" for k in need) for a in reg["assets"]),
      str([(a["id"], k) for a in reg["assets"] for k in need if a.get(k) in (None, "", [])]))
check("every asset has a preview that exists", all(
    os.path.isfile(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), a["preview"]["still"])) for a in reg["assets"] if a.get("preview"))
    and all(a.get("preview") for a in reg["assets"]), str([a["id"] for a in reg["assets"] if not a.get("preview")]))
check("every moment an asset names is a moment", all(m in reg["moments"] for a in reg["assets"] for m in a["moments"]))
check("every cost is a known class with a count", all(a["cost"]["class"] in reg["cost"] and a["cost"]["pictures"] > 0 for a in reg["assets"]))
off = [(a["id"], o) for a in reg["assets"] for q in a["params"] if q["key"] == "colour" for o in q["options"] if o not in cols[a["collection"]]["colours"]]
check("an asset's colours are its collection's own", not off, str(off))
check("a default is one of its options", all(q["default"] in q["options"] for a in reg["assets"] for q in a["params"] if q["type"] == "choice"))
held = [a["cost"]["pictures"] / (a["life_s"] * 30) for a in reg["assets"] if a["cost"]["class"] == "held"]
every = [a["cost"]["pictures"] / (a["life_s"] * 30) for a in reg["assets"] if a["cost"]["class"] == "every_frame"]
check("an every-frame asset costs every frame, a held one fewer", all(e >= 0.99 for e in every) and all(h < 0.9 for h in held), f"{held} {every}")

print("selection follows what is known")
with_point = cr.select("detail", have=["point", "steady_shot"])
without = cr.select("detail")
ids = lambda r: [f["id"] for f in r["fits"]]  # noqa: E731
check("a detail with a point gets the pointing assets", {"kr.note", "genz.arrow", "genz.scribble"} <= set(ids(with_point)), str(ids(with_point)))
check("without the point they are left out (control)", not {"kr.note", "genz.arrow", "genz.scribble"} & set(ids(without)), str(ids(without)))
why = {x["id"]: x["why"] for x in without["left_out"]}
check("and it says what is missing", "point" in why.get("kr.note", "") and "point" in why.get("genz.arrow", ""), str(why))
alone = cr.select("opening", collection="nyc")
crowded = cr.select("opening", collection="nyc", on_screen=["film.freeze"])
check("a masthead fits an opening", "nyc.masthead" in ids(alone), str(ids(alone)))
check("but not while something it never shares the screen with is on", "nyc.masthead" not in ids(crowded)
      and any(x["id"] == "nyc.masthead" and "film.freeze" in x["why"] for x in crowded["left_out"]), str(crowded["left_out"]))
any_cost = cr.select("opening", collection="diary", have=["capture_time"])
cheap = cr.select("opening", collection="diary", have=["capture_time"], cost="held")
check("a cost limit removes only the dearer class", "diary.viewfinder" in ids(any_cost) and "diary.viewfinder" not in ids(cheap)
      and "diary.timestamp" in ids(cheap), f"{ids(any_cost)} {ids(cheap)}")
check("a collection keeps the answer inside it", all(f["collection"] == "kr" for f in cr.select("broll", collection="kr")["fits"])
      and len({f["collection"] for f in cr.select("broll")["fits"]}) > 1)
check("the cheapest class comes first", [cr.COST_ORDER.index(f["cost"]["class"]) for f in any_cost["fits"]]
      == sorted(cr.COST_ORDER.index(f["cost"]["class"]) for f in any_cost["fits"]))
try:
    cr.select("lunch")
    check("a moment that isn't one is refused", False)
except cr.AssetError:
    check("a moment that isn't one is refused", True)

print("parameters are held to the schema")
good = {"text": "oat latte", "sub": "the usual", "point": {"x": 0.3, "y": 0.6}, "colour": "sage"}
clean, notes = cr.check("kr.note", good)
check("clean parameters come back as given, no notes (control)", clean == good and not notes, f"{clean} {notes}")
clean, notes = cr.check("kr.note", {**good, "text": "a very long label that no one could read in three seconds on a phone"})
check("words too long are cut at a word and said", len(clean["text"]) <= 32 and not clean["text"].endswith(" ") and len(notes) == 1, f"{clean['text']!r} {notes}")
clean, notes = cr.check("kr.note", {**good, "colour": "hot pink"})
check("a colour from outside the collection falls back and is said", clean["colour"] == "milk" and len(notes) == 1, str(notes))
clean, notes = cr.check("kr.note", {**good, "point": {"x": 2, "y": -1}})
check("a point outside the frame is brought in and said", clean["point"] == {"x": 1.0, "y": 0.0} and len(notes) == 1, f"{clean['point']} {notes}")
clean, notes = cr.check("kr.note", {**good, "glow": True})
check("an unknown key is dropped and said", "glow" not in clean and len(notes) == 1, str(notes))
clean, notes = cr.check("diary.timestamp", {"date": "Dec 14 '26"})
check("a date stamp shows only what a seven-segment display can", clean["date"] == "14 '26" and notes, f"{clean['date']!r}")
clean, notes = cr.check("genz.scribble", {"width": 5})
check("a number is kept inside its range", clean["width"] == 0.8 and notes, str(clean["width"]))
clean, notes = cr.check("nyc.masthead")
check("no parameters at all gives the defaults", clean == {q["key"]: q["default"] for q in cr.get("nyc.masthead")["params"]} and not notes)

print("a placement")
p = cr.place("genz.arrow", {"text": "this one!!", "point": {"x": 0.4, "y": 0.5}}, start=12.5)
check("is the record a renderer draws from", p["asset"] == "genz.arrow" and p["start"] == 12.5 and p["dur"] == cr.get("genz.arrow")["life_s"]
      and p["collection"] == "genz" and p["params"]["colour"] == "marker", str(p))
for name, call in [("a life too short to read", lambda: cr.place("nyc.masthead", dur=0.4)),
                   ("a title left on for minutes", lambda: cr.place("nyc.masthead", dur=120)),
                   ("an asset that doesn't exist", lambda: cr.place("nyc.billboard")),
                   ("a frame shape that isn't one", lambda: cr.place("nyc.masthead", aspect="cinema"))]:
    try:
        call()
        check(f"{name} is refused", False)
    except cr.AssetError:
        check(f"{name} is refused", True)
check("a border may stay on for a long stretch (control)", cr.place("film.border", dur=120)["dur"] == 120)
text = cr.for_model("film")
check("the catalogue as a prompt names the collection's assets and no other's", "film.border" in text and "film.freeze" in text and "genz.arrow" not in text)

print()
print("ALL PASS" if not failures else f"{len(failures)} FAILED: " + "; ".join(failures))
sys.exit(1 if failures else 0)
