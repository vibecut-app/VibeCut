"""Where a clip was filmed, in words: "Shibuya", "Golden Gate Park".

A describing caption reads better with the place in it, and phones record
GPS with every clip. The coordinates are turned into a name by Apple's
geocoder on this Mac (place/vibeplace.swift): only the coordinates go to
Apple's free location service, nothing of the footage, no key, no cost.

Coordinates are rounded to ~100 m before asking, so a whole afternoon in one
neighbourhood is one request, and every answer is cached in the cache folder.
Off macOS, offline, or for clips with no GPS, there is no place -- and a
caption simply leaves the place out.

Venues (2026-10-26; the user: a restaurant's name should just appear, so
nobody has to type it): the same helper's `--poi` mode asks Apple Maps for
the named places around a point (restaurants, cafes, parks, museums...).
A venue goes on screen only when the picture agrees with it -- food on
screen and a restaurant here -- and only when it's the one place of its kind
near enough to be sure of; two restaurants side by side name neither, and
the caption keeps the neighbourhood as before. Good is the bar, not
complete: a missed name costs nothing, a wrong one is an amateur tell.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

SRC = Path(__file__).parent / "place" / "vibeplace.swift"
ROUND = 3            # decimal places: ~100 m, one neighbourhood
_lock = threading.Lock()
_binary: Path | None = None
_failed: str | None = None


def _cache_file() -> Path:
    from .indexer import CACHE
    return CACHE / "places.json"


def ensure_built() -> Path | None:
    global _binary, _failed
    with _lock:
        if _binary or _failed:
            return _binary
        if sys.platform != "darwin" or not shutil.which("swiftc"):
            _failed = "not on macOS with swiftc"
            return None
        from .indexer import CACHE
        h = hashlib.sha1(SRC.read_bytes()).hexdigest()[:10]
        target = CACHE / "bin" / f"vibeplace-{h}"
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_suffix(".tmp")
            p = subprocess.run(["swiftc", "-O", str(SRC), "-o", str(tmp)], capture_output=True, text=True)
            if p.returncode != 0:
                _failed = p.stderr[-400:]
                print(f"[places] build failed, captions go without places:\n{_failed}")
                return None
            os.replace(tmp, target)
        _binary = target
        return _binary


def key(gps) -> str | None:
    if not gps or len(gps) != 2:
        return None
    return f"{round(float(gps[0]), ROUND)},{round(float(gps[1]), ROUND)}"


def short_name(r: dict | None) -> str | None:
    """The name a creator would put on screen: a named place, else the
    neighbourhood, else the city. Never a street address."""
    if not r:
        return None
    for k in ("place", "area", "city"):
        v = (r.get(k) or "").strip()
        if v:
            return v
    return None


def steady_name(gps, found: dict | None) -> str | None:
    """short_name for the point, but only a name the points around it agree
    with. The geocoder answers a rounded point (~100 m) with the nearest
    named place, so a single cell can name a building she only passed (a
    hospital among a campus's cells). Of the point's cell and its eight
    neighbours that were looked up, the name must be the one most of them
    give; else the one most of them give when that is more than half; else
    None."""
    k = key(gps)
    if not k or not found:
        return None
    own = short_name(found.get(k))
    try:
        disk = json.loads(_cache_file().read_text())
    except (OSError, ValueError):
        disk = {}
    lat, lon = (float(x) for x in k.split(","))
    step = 10 ** -ROUND
    names = []
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            kk = f"{round(lat + i * step, ROUND)},{round(lon + j * step, ROUND)}"
            r = found.get(kk) or disk.get(kk)
            n = short_name(r) if isinstance(r, dict) else None
            if n:
                names.append(n)
    if len(names) <= 1:
        return own                       # nothing around it was looked up: take it as it is
    top, n_top = max(((n, names.count(n)) for n in set(names)), key=lambda x: (x[1], x[0] == own))
    if own and names.count(own) >= n_top:
        return own
    return top if n_top > len(names) / 2 else None


def lookup(gps_list: list, ask=None) -> dict[str, dict]:
    """{rounded "lat,lon": answer} for every coordinate, asking only for new ones.
    `ask(keys) -> [answers]` stands in for the helper (tests)."""
    keys = sorted({k for k in (key(g) for g in gps_list) if k})
    path = _cache_file()
    try:
        cache = json.loads(path.read_text())
    except (OSError, ValueError):
        cache = {}
    todo = [k for k in keys if k not in cache]
    if todo:
        if ask is None:
            binary = ensure_built()
            if binary is not None:
                def ask(ks: list[str]) -> list[dict]:
                    p = subprocess.run([str(binary), *ks], capture_output=True, text=True, timeout=30 + 2 * len(ks))
                    out = []
                    for line in p.stdout.splitlines():
                        try:
                            out.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass
                    return out
        if ask is not None:
            try:
                for r in ask(todo):
                    if r.get("at") in todo and not r.get("error"):
                        cache[r["at"]] = r
            except (OSError, subprocess.SubprocessError):
                pass
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(cache))
            except OSError:
                pass
    return {k: cache[k] for k in keys if k in cache}


def cached(gps_list: list) -> dict[str, dict]:
    """What the geocoder already answered for these coordinates; never asks
    (for a request that must not wait on the helper)."""
    try:
        cache = json.loads(_cache_file().read_text())
    except (OSError, ValueError):
        return {}
    keys = {k for k in (key(g) for g in gps_list) if k}
    return {k: cache[k] for k in keys if k in cache}


def name_at(gps, found: dict[str, dict]) -> str | None:
    return short_name(found.get(key(gps) or ""))


# ---- venues: the place itself, when the picture agrees ------------------

POI_ROUND = 4          # ~10 m: a venue, not a neighbourhood
POI_PREFIX = "poi:"    # venues ride in the same `found` dict as the geocoder's answers, under this key
RADIUS_M = 60.0        # a phone's GPS indoors is off by tens of metres [prior]
AMBIG_M = 15.0         # two matching venues this close in distance: can't tell which, name neither [prior]
MIN_LABEL = 0.3        # a label weaker than this doesn't vouch for a venue (daylog.MIN_LABEL)

# What the picture must show for a kind of venue to be named. Vision's label
# names on the left, Apple Maps' point-of-interest categories on the right
# (MKPointOfInterestCategory raw values without the "MKPOICategory" prefix).
# Deliberately narrow: a campus, a station or a street is the geocoder's job
# and already on screen; this is for the places one goes *into*. [prior]
VENUE_KINDS: dict[str, tuple[set[str], set[str]]] = {
    "eat": ({"food", "plate", "tableware", "utensil", "cutlery", "bowl", "cup", "drink", "beverage", "drinking_glass",
             "restaurant", "coffee", "espresso", "latte", "tea", "dessert", "cake", "ice_cream", "bread", "pastry",
             "noodle", "ramen", "sushi", "pizza", "burger", "breakfast", "menu", "cocktail", "wine", "beer", "bar",
             "straw_drinking"},
            {"Restaurant", "Cafe", "Bakery", "Brewery", "Winery", "Distillery", "Nightlife", "FoodMarket"}),
    "park": ({"park", "grass", "lawn", "garden", "flower", "foliage", "shrub", "tree", "meadow", "beach", "picnic"},
             {"Park", "NationalPark", "Beach", "Campground"}),
    "see": ({"art", "painting", "sculpture", "statue", "exhibit", "museum", "gallery", "monument", "castle", "palace"},
            {"Museum", "Planetarium", "Landmark", "NationalMonument", "Castle", "Fortress"}),
    "read": ({"book", "library", "bookshelf", "bookcase"}, {"Library"}),
    "train": ({"gym", "dumbbell", "treadmill", "weights", "exercise_equipment", "yoga"}, {"FitnessCenter"}),
    "shop": ({"store", "shopping", "market", "mall", "shelf", "merchandise", "price_tag"}, {"Store", "FoodMarket"}),
    "fun": ({"zoo", "aquarium", "amusement_park", "roller_coaster", "stadium", "stage", "concert", "theater",
             "theatre", "cinema", "bowling"},
            {"Zoo", "Aquarium", "AmusementPark", "Stadium", "Theater", "MovieTheater", "MusicVenue", "Bowling"}),
}
_CAT_KIND = {c: k for k, (_, cats) in VENUE_KINDS.items() for c in cats}
VENUE_LABELS = {l for labels, _ in VENUE_KINDS.values() for l in labels}


def poi_key(gps) -> str | None:
    if not gps or len(gps) != 2:
        return None
    return f"{POI_PREFIX}{round(float(gps[0]), POI_ROUND)},{round(float(gps[1]), POI_ROUND)}"


def kinds_of(labels: dict | None) -> set[str]:
    """Which kinds of venue the picture vouches for."""
    got = {k for k, v in (labels or {}).items() if float(v) >= MIN_LABEL}
    return {kind for kind, (ls, _) in VENUE_KINDS.items() if got & ls}


def _cat(p: dict) -> str:
    return str(p.get("cat") or "").removeprefix("MKPOICategory")


def pois(gps_list: list, ask=None) -> dict[str, dict]:
    """{poi key: {"pois": [{name, cat, m}, ...]}} for every coordinate, asking
    the helper (`--poi`) only for new ones; cached beside places.json.
    `ask(keys) -> [answers]` stands in for the helper (tests)."""
    keys = sorted({k for k in (poi_key(g) for g in gps_list) if k})
    path = _cache_file().with_name("venues.json")
    try:
        cache = json.loads(path.read_text())
    except (OSError, ValueError):
        cache = {}
    todo = [k for k in keys if k not in cache]
    if todo:
        if ask is None:
            binary = ensure_built()
            if binary is not None:
                def ask(ks: list[str]) -> list[dict]:
                    p = subprocess.run([str(binary), "--poi", *(k.removeprefix(POI_PREFIX) for k in ks)],
                                       capture_output=True, text=True, timeout=30 + 3 * len(ks))
                    out = []
                    for line in p.stdout.splitlines():
                        try:
                            r = json.loads(line)
                            r["at"] = POI_PREFIX + r.get("at", "")
                            out.append(r)
                        except (json.JSONDecodeError, TypeError):
                            pass
                    return out
        if ask is not None:
            try:
                for r in ask(todo):
                    if r.get("at") in todo and not r.get("error"):
                        cache[r["at"]] = {"pois": r.get("pois") or []}
            except (OSError, subprocess.SubprocessError):
                pass
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(cache))
            except OSError:
                pass
    return {k: cache[k] for k in keys if k in cache}


def venue_at(gps, labels: dict | None, found: dict | None) -> str | None:
    """The venue to name for a shot, or None: the nearest place within
    RADIUS_M whose kind the picture vouches for, unless another of a vouched
    kind is within AMBIG_M of it in distance (then no one can tell which,
    and the neighbourhood stays)."""
    if not found or not gps:
        return None
    kinds = kinds_of(labels)
    if not kinds:
        return None
    rows = (found.get(poi_key(gps) or "") or {}).get("pois") or []
    near = sorted((p for p in rows if _CAT_KIND.get(_cat(p)) in kinds and float(p.get("m", 1e9)) <= RADIUS_M
                   and str(p.get("name") or "").strip()), key=lambda p: float(p["m"]))
    if not near:
        return None
    if len(near) > 1 and float(near[1]["m"]) - float(near[0]["m"]) < AMBIG_M and near[1]["name"] != near[0]["name"]:
        return None
    return str(near[0]["name"]).strip()


def with_venues(found: dict | None, shots, ask=None) -> dict:
    """`found` (the geocoder's answers) plus the venues around every shot
    whose picture vouches for a kind of venue -- only those, so a walk
    through town costs no requests. Shots: anything with `.gps` and `.labels`."""
    want = [s.gps for s in shots if getattr(s, "gps", None) and kinds_of(getattr(s, "labels", None))]
    out = dict(found or {})
    if want:
        out.update(pois(want, ask=ask))
    return out
