"""A venue's name on screen without anyone typing it (2026-10-26).

The geocoder names a neighbourhood or a campus; it never says which
restaurant. Apple Maps' points of interest around a shot do -- but a wrong
name is an amateur tell, so one goes on only when the picture agrees with
its kind and it's the one place of that kind near enough to be sure of.
Each fixture differs from its control in one respect:

- food on screen vs nothing of the kind at the same spot: named vs the
  neighbourhood as before;
- one restaurant vs two side by side (within AMBIG_M of each other):
  named vs neither (the same restaurant listed twice still counts as one);
- within RADIUS_M vs just outside it;
- a park's kind from grass and trees; a landmark with no category never;
- lookups are asked only for shots whose picture vouches for a venue;
- on the day's lines the venue is named once, above the stop's line, and the
  neighbourhood returns where the day goes back to it.

    python tests/test_venues.py            (offline, a stand-in for the helper)
    VIBECUT_LIVE_POI=1 python tests/test_venues.py   (also asks Apple Maps once)
"""

from __future__ import annotations

import os
import sys
import tempfile
from datetime import datetime
from types import SimpleNamespace

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-venues-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


CAMPUS = (40.8075, -73.9626)
DINER = (40.8057, -73.9657)
LAWN = (40.7812, -73.9665)
FOOD = {"plate": 0.8, "tableware": 0.7, "people": 0.9}
NOTHING = {"people": 0.9, "structure": 0.6, "clothing": 0.4}


def poi(name, cat, m):
    return {"name": name, "cat": f"MKPOICategory{cat}" if cat else None, "m": m}


def found_with(pois_by_gps: dict) -> dict:
    from web.backend import places
    out = {places.key(CAMPUS): {"place": "Columbia University", "city": "New York"},
           places.key(DINER): {"area": "Morningside Heights", "city": "New York"},
           places.key(LAWN): {"area": "Central Park", "city": "New York"}}
    for g, rows in pois_by_gps.items():
        out[places.poi_key(g)] = {"pois": rows}
    return out


def pick(sid, hour, gps, labels):
    shot = SimpleNamespace(id=sid, start=0.0, end=3.0, clip_id=sid, clip_name=sid, when=datetime(2026, 9, 22, hour, 10),
                           gps=gps, labels=labels, activity=10.0, score=0.5, vec=None)
    from web.backend import select as sel
    return sel.Pick(shot, "hero", 0.0, 3.0, 0.5, "", 0)


def main() -> int:
    from web.backend import make, places, select as sel

    print("the picture must agree")
    one = found_with({DINER: [poi("Le Monde", "Restaurant", 15.5), poi("Bon French Cleaners", "Laundry", 21.1)]})
    check("food on screen at a restaurant: its name", places.venue_at(DINER, FOOD, one) == "Le Monde", str(places.venue_at(DINER, FOOD, one)))
    check("control, nothing of the kind on screen at the same spot: no venue", places.venue_at(DINER, NOTHING, one) is None)
    check("...so the stop keeps its neighbourhood", make.stop_places(sel.Plan(hook=[], sessions=[[pick("a", 12, DINER, NOTHING)]], titles=[""]), one) == ["Morningside Heights"])
    check("a landmark with no category never counts, whatever is on screen",
          places.venue_at(CAMPUS, FOOD, found_with({CAMPUS: [poi("The Sundial", None, 25.0)]})) is None)

    print("one of its kind vs two side by side")
    two = found_with({DINER: [poi("Le Monde", "Restaurant", 15.5), poi("Community Food & Juice", "Restaurant", 25.7)]})
    check("two restaurants within AMBIG_M of each other: neither is named", places.venue_at(DINER, FOOD, two) is None)
    apart = found_with({DINER: [poi("Le Monde", "Restaurant", 15.5), poi("Community Food & Juice", "Restaurant", 15.5 + places.AMBIG_M + 1)]})
    check("control, the second clearly farther: the nearest is named", places.venue_at(DINER, FOOD, apart) == "Le Monde")
    twice = found_with({DINER: [poi("Le Monde", "Restaurant", 15.5), poi("Le Monde", "Restaurant", 20.9), poi("DIG INN", "Restaurant", 31.5)]})
    check("the same restaurant listed twice is one restaurant", places.venue_at(DINER, FOOD, twice) == "Le Monde")
    other_kind = found_with({DINER: [poi("Le Monde", "Restaurant", 15.5), poi("Flowers by Valli", "Store", 18.3)]})
    check("a shop next door is no rival to a restaurant (the picture says food)", places.venue_at(DINER, FOOD, other_kind) == "Le Monde")

    print("near enough")
    far = found_with({CAMPUS: [poi("Joe Coffee Company", "Cafe", places.RADIUS_M + 14)]})
    check("a cafe past RADIUS_M isn't the one the cup was filmed in", places.venue_at(CAMPUS, {"cup": 0.6}, far) is None)
    near = found_with({CAMPUS: [poi("Joe Coffee Company", "Cafe", places.RADIUS_M - 1)]})
    check("control, inside RADIUS_M: named", places.venue_at(CAMPUS, {"cup": 0.6}, near) == "Joe Coffee Company")

    print("kinds")
    park = found_with({LAWN: [poi("Sheep Meadow", "Park", 30.0), poi("Le Pain Quotidien", "Restaurant", 40.0)]})
    check("grass and trees vouch for a park, not the restaurant beside it", places.venue_at(LAWN, {"grass": 0.7, "tree": 0.5}, park) == "Sheep Meadow")
    check("kinds_of reads labels at MIN_LABEL or above only", places.kinds_of({"plate": places.MIN_LABEL - 0.01}) == set() and places.kinds_of({"plate": places.MIN_LABEL}) == {"eat"})

    print("asked only where the picture vouches")
    asked: list[list[str]] = []
    def ask(keys):
        asked.append(list(keys))
        return [{"at": k, "pois": [poi("Le Monde", "Restaurant", 12.0)]} for k in keys]
    shots = [SimpleNamespace(gps=DINER, labels=FOOD), SimpleNamespace(gps=CAMPUS, labels=NOTHING), SimpleNamespace(gps=None, labels=FOOD)]
    merged = places.with_venues({places.key(CAMPUS): {"place": "Columbia University"}}, shots, ask=ask)
    check("one request, for the food shot's spot only", asked == [[places.poi_key(DINER)]], str(asked))
    check("the geocoder's answers stay in the dict beside the venues",
          merged.get(places.key(CAMPUS)) == {"place": "Columbia University"} and places.poi_key(DINER) in merged)
    asked.clear()
    places.with_venues({}, shots, ask=ask)
    check("control, asked again: the answer is cached, no request", asked == [], str(asked))

    print("on the day's lines")
    plan = sel.Plan(hook=[], sessions=[[pick("a", 9, CAMPUS, NOTHING)], [pick("b", 12, DINER, FOOD)], [pick("c", 15, CAMPUS, NOTHING)]], titles=[""] * 3)
    lines = make.plain_lines(plan, one)
    heads = [l.split(make.PLACE_SEP)[0] if make.PLACE_SEP in l else (l if l in ("Columbia University", "Le Monde") else None) for l in lines]
    check("campus, the restaurant, back to campus: each named where the day arrives there",
          heads == ["Columbia University", "Le Monde", "Columbia University"], str(lines))
    check("the restaurant's line still says what's happening under its name", lines[1].split(make.PLACE_SEP)[-1] == "lunch", str(lines[1]))

    if os.environ.get("VIBECUT_LIVE_POI") == "1":
        print("live: Apple Maps around Times Square (a spot no stand-in above cached; coordinates only leave the Mac)")
        live = (40.7580, -73.9855)
        got = places.pois([live])
        rows = (got.get(places.poi_key(live)) or {}).get("pois") or []
        check("the helper answers with many named places and their categories", sum(1 for r in rows if r.get("cat")) >= 5, f"{len(rows)} places")

    print()
    print("FAILED: " + ", ".join(failures) if failures else "all passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
