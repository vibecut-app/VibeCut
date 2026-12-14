"""Creative assets: the registry, and how an editing agent picks from it.

The assets themselves are drawn in the browser (web/frontend/src/creative/
assetDraw.ts: five collections, each one visual identity; ten assets to
begin with). What each is, what it takes, when an editor would reach for it
and when not is one JSON file beside that code, `registry.json`. This module
is the only reader of it on the Python side, and the documented way in for
whoever selects (design/specs/creative-assets.md):

    catalogue()            the registry as it is
    select(moment, ...)    which assets fit a moment of an edit, best first,
                           each with why, and which were left out and why
    check(id, params, ..)  an asset's parameters held to its schema
    place(id, params, ..)  one validated placement: the record an edit keeps
    for_model(...)         the same catalogue as a paragraph for a prompt

Nothing here chooses for a creator, draws anything or calls a model: it
answers "what could go here, and what must not". The rules it applies are
the registry's own words (`moments`, `needs`, `incompatible_with`,
`aspects`), so a new asset is selectable the moment it is registered.

    python -m web.backend.creative list
    python -m web.backend.creative select detail --collection genz --have point steady_shot
    python -m web.backend.creative check kr.note '{"text": "Oat Latte", "point": {"x": 2, "y": 0.5}}'
"""

from __future__ import annotations

import copy
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

REGISTRY = Path(__file__).resolve().parent.parent / "frontend" / "src" / "creative" / "registry.json"
VERSION = 1
COST_ORDER = ("held", "stepped", "every_frame")     # cheapest to draw first
DIGITS = re.compile(r"[^0-9 :'.\-]")


class AssetError(ValueError):
    """An asset that doesn't exist, or a placement that can't be made."""


@lru_cache(maxsize=1)
def _load() -> dict:
    reg = json.loads(REGISTRY.read_text())
    if reg.get("version") != VERSION:
        raise AssetError(f"the registry is version {reg.get('version')}; this reader knows version {VERSION}")
    return reg


def catalogue() -> dict:
    """The whole registry (a copy: change it freely)."""
    return copy.deepcopy(_load())


def collections() -> list[dict]:
    return catalogue()["collections"]


def assets(collection: str | None = None) -> list[dict]:
    return [a for a in catalogue()["assets"] if collection in (None, a["collection"])]


def get(asset_id: str) -> dict:
    for a in _load()["assets"]:
        if a["id"] == asset_id:
            return copy.deepcopy(a)
    raise AssetError(f"there is no asset called {asset_id!r}")


def collection_of(asset_id: str) -> dict:
    cid = get(asset_id)["collection"]
    return next(copy.deepcopy(c) for c in _load()["collections"] if c["id"] == cid)


# --------------------------------------------------------------------------
# parameters
# --------------------------------------------------------------------------

def _point(v):
    if not isinstance(v, dict):
        return None
    try:
        x, y = float(v["x"]), float(v["y"])
    except (KeyError, TypeError, ValueError):
        return None
    if x != x or y != y:
        return None
    return {"x": round(min(1.0, max(0.0, x)), 4), "y": round(min(1.0, max(0.0, y)), 4)}


def check(asset_id: str, params: dict | None = None, aspect: str = "tall") -> tuple[dict, list[str]]:
    """An asset's parameters held to its schema -> (the parameters to draw
    with, a note for each thing that had to be changed). Whatever is passed,
    what comes back can be drawn: an unknown key is dropped, words too long
    are cut at a word, a choice that isn't offered falls back to the default,
    a point is brought inside the frame. Raises AssetError only for an asset
    that doesn't exist or a frame shape it doesn't support."""
    a = get(asset_id)
    if aspect not in a["aspects"]:
        raise AssetError(f"{a['name']} isn't made for a {aspect} frame")
    given = dict(params or {})
    out: dict = {}
    notes: list[str] = []
    for q in a["params"]:
        key, kind, default = q["key"], q["type"], q.get("default")
        if key not in given or given[key] is None:
            out[key] = copy.deepcopy(default)
            given.pop(key, None)
            continue
        v = given.pop(key)
        if kind in ("text", "digits"):
            s = re.sub(r"\s+", " ", str(v)).strip()
            if kind == "digits" and DIGITS.search(s):
                s = DIGITS.sub("", s).strip()
                notes.append(f"{q['label']}: only digits, spaces, : ' . and - can be shown")
            most = int(q.get("max") or 80)
            if len(s) > most:
                cut = s[:most + 1].rsplit(" ", 1)[0] if " " in s[:most + 1] else s[:most]
                s = cut[:most].rstrip(" ,.;:-")
                notes.append(f"{q['label']}: cut to {most} characters")
            out[key] = s
        elif kind == "choice":
            if str(v) in q["options"]:
                out[key] = str(v)
            else:
                out[key] = default
                notes.append(f"{q['label']}: {v!r} isn't one of {', '.join(q['options'])}; using {default}")
        elif kind == "bool":
            out[key] = bool(v)
        elif kind == "number":
            try:
                n = float(v)
            except (TypeError, ValueError):
                n = float(default)
                notes.append(f"{q['label']}: not a number; using {default}")
            lo, hi = float(q.get("min", 0.0)), float(q.get("max", 1.0))
            if not lo <= n <= hi:
                notes.append(f"{q['label']}: kept between {lo:g} and {hi:g}")
            out[key] = round(min(hi, max(lo, n)), 4)
        elif kind == "point":
            p = _point(v)
            if p is None:
                out[key] = copy.deepcopy(default)
                notes.append(f"{q['label']}: not a point; using {'none' if default is None else 'the default'}")
            else:
                if p != {"x": v.get("x"), "y": v.get("y")}:
                    try:
                        if not (0 <= float(v["x"]) <= 1 and 0 <= float(v["y"]) <= 1):
                            notes.append(f"{q['label']}: brought inside the frame")
                    except (TypeError, ValueError):
                        pass
                out[key] = p
    for key in given:
        notes.append(f"{key}: not a parameter of {a['name']}; left out")
    return out, notes


# --------------------------------------------------------------------------
# selection
# --------------------------------------------------------------------------

def _clashes(asset: dict, on_screen: list[str]) -> str | None:
    """Which thing already on screen this asset must not share it with."""
    for rule in asset.get("incompatible_with") or []:
        for other in on_screen:
            if rule == other or rule.startswith(other + " ") or rule.startswith(other):
                # "nyc.location within 4 s" names an asset with a condition: still a clash while both are on
                return other
    return None


def select(moment: str, collection: str | None = None, aspect: str = "tall", have: list[str] | tuple = (),
           on_screen: list[str] | tuple = (), cost: str | None = None) -> dict:
    """Assets that fit one moment of an edit -> {"fits": [...], "left_out":
    [...]}. Each fit is {id, name, collection, why, params (the schema),
    life_s, cost}; each left-out one says why, so a director can fix what is
    missing rather than guess.

    `moment`: one of the registry's moments (opening, chapter, arrival,
    detail, person, talk, broll, ending, whole). `collection`: keep the video
    in one voice (strongly recommended: pick one per video). `have`: what is
    known about the moment, from the registry's `needs` vocabulary -- "point"
    (where the subject is in the frame), "steady_shot", "held_frame",
    "capture_time", "creator_words". `on_screen`: ids of assets (or other
    things, as the registry names them) already on at that moment. `cost`:
    the dearest rendering class allowed ("held" < "stepped" < "every_frame").

    Order: the registry's own (within a collection, the first is its
    signature piece), cheaper classes before dearer ones."""
    reg = _load()
    if moment not in reg["moments"]:
        raise AssetError(f"{moment!r} isn't a moment; one of {', '.join(reg['moments'])}")
    if collection is not None and collection not in {c["id"] for c in reg["collections"]}:
        raise AssetError(f"there is no collection called {collection!r}")
    if cost is not None and cost not in COST_ORDER:
        raise AssetError(f"cost is one of {', '.join(COST_ORDER)}")
    have_, on = set(have), list(on_screen)
    fits, left = [], []
    for a in reg["assets"]:
        if collection is not None and a["collection"] != collection:
            continue
        if moment not in a["moments"]:
            continue
        if aspect not in a["aspects"]:
            left.append({"id": a["id"], "why": f"not made for a {aspect} frame"})
            continue
        missing = [n for n in a.get("needs") or [] if n not in have_]
        if missing:
            left.append({"id": a["id"], "why": "needs " + ", ".join(m.replace("_", " ") for m in missing), "needs": missing})
            continue
        clash = _clashes(a, on)
        if clash:
            left.append({"id": a["id"], "why": f"never with {clash}, which is on screen then"})
            continue
        if cost is not None and COST_ORDER.index(a["cost"]["class"]) > COST_ORDER.index(cost):
            left.append({"id": a["id"], "why": f"costs more to draw than allowed ({a['cost']['class'].replace('_', ' ')})"})
            continue
        fits.append({"id": a["id"], "name": a["name"], "collection": a["collection"], "what": a["what"],
                     "why": f"made for {reg['moments'][moment]}: " + a["use_when"][0], "not_when": a["not_when"],
                     "params": copy.deepcopy(a["params"]), "life_s": a["life_s"], "cost": dict(a["cost"])})
    fits.sort(key=lambda f: COST_ORDER.index(f["cost"]["class"]))
    return {"moment": moment, "collection": collection, "aspect": aspect, "fits": fits, "left_out": left}


def place(asset_id: str, params: dict | None = None, start: float = 0.0, dur: float | None = None,
          aspect: str = "tall") -> dict:
    """One placement, validated: {asset, collection, params, start, dur,
    notes}. This is the record a renderer draws from -- assetDraw.drawAsset
    (ctx, W, H, asset, params, t - start, dur). A life shorter than a second
    or longer than a minute is refused: the first can't be read, the second
    is a stretch of the video and should be asked for on purpose (film.border
    and diary.timestamp may run as long as wanted: pass `dur`)."""
    a = get(asset_id)
    clean, notes = check(asset_id, params, aspect)
    d = float(a["life_s"] if dur is None else dur)
    whole = "whole" in a["moments"]
    if d < 1.0:
        raise AssetError(f"{a['name']} needs at least a second on screen")
    if d > 60.0 and not whole:
        raise AssetError(f"{a['name']} isn't made to stay on for {d:.0f} s")
    if start < 0:
        raise AssetError("an asset can't start before the video does")
    return {"asset": asset_id, "collection": a["collection"], "params": clean, "start": round(float(start), 3),
            "dur": round(d, 3), "aspect": aspect, "notes": notes}


def for_model(collection: str | None = None) -> str:
    """The catalogue as text for a prompt: each collection's identity, then
    each asset with what it is for, what it takes and when not to use it."""
    reg = _load()
    out = ["Visual assets you may place over the creator's footage. Pick ONE collection for a video and stay in it. "
           "Use few: most shots take none. Words come only from the creator or from facts of the footage."]
    for c in reg["collections"]:
        if collection not in (None, c["id"]):
            continue
        out.append(f"\n{c['name']} ({c['id']}): {c['identity']} Avoid: {'; '.join(c['avoid'])}.")
        for a in reg["assets"]:
            if a["collection"] != c["id"]:
                continue
            ps = ", ".join(f"{q['key']} ({q['type']}" + (f": {' | '.join(q['options'])}" if q.get("options") else "") + ")" for q in a["params"])
            out.append(f"- {a['id']}: {a['what']} For: {', '.join(a['moments'])}. Takes: {ps}. "
                       f"Use when: {'; '.join(a['use_when'])}. Not when: {'; '.join(a['not_when'])}."
                       + (f" Needs: {', '.join(a['needs'])}." if a.get("needs") else ""))
    return "\n".join(out)


def _main(argv: list[str]) -> int:
    if not argv or argv[0] == "list":
        for c in collections():
            print(f"{c['name']}  ({c['id']})")
            for a in assets(c["id"]):
                print(f"  {a['id']:<18} {a['name']:<28} {a['cost']['class']:<12} {', '.join(a['moments'])}")
        return 0
    if argv[0] == "select" and len(argv) > 1:
        col = argv[argv.index("--collection") + 1] if "--collection" in argv else None
        have = argv[argv.index("--have") + 1:] if "--have" in argv else []
        print(json.dumps(select(argv[1], col, have=have), indent=1))
        return 0
    if argv[0] == "check" and len(argv) > 1:
        print(json.dumps(check(argv[1], json.loads(argv[2]) if len(argv) > 2 else None), indent=1))
        return 0
    if argv[0] == "prompt":
        print(for_model(argv[1] if len(argv) > 1 else None))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
