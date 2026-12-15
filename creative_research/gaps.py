"""Which library patterns VibeCut can carry out today, and which it can't.

Read-only against the editor's own capability registry
(web/backend/techniques.py: each technique `can` / `near` / `cannot`).
Nothing there is changed. A pattern names the techniques it rests on;
its status is the weakest of them. A pattern that names none is a matter
of *judgement* (how long to hold a shot, what a caption says): no single
operation does it, so whether VibeCut "has" it depends on the planner,
and it is reported as such rather than guessed.
"""

from __future__ import annotations

ORDER = {"can": 0, "near": 1, "cannot": 2, "unknown": 3}


def capabilities() -> dict[str, dict]:
    """The registry, or {} when it can't be imported (the engine still works without it)."""
    try:
        from web.backend import techniques as t
        return {k: t.capability(k) for k in t.LIBRARY}
    except Exception:
        return {}


def status(pattern: dict, caps: dict[str, dict] | None = None) -> dict:
    caps = capabilities() if caps is None else caps
    tech = pattern["vibecut"]["techniques"]
    out = {"direction": pattern["vibecut"].get("direction"), "techniques": []}
    if not tech:
        return {**out, "capability": "judgement",
                "note": "a planning rule, not one operation: whether it happens depends on the cut plan"}
    worst = "can"
    for t in tech:
        c = caps.get(t)
        does = c["does"] if c else "unknown"
        row = {"id": t, "does": does}
        if c:
            row["name"] = c["name"]
            if c.get("ops"):
                row["ops"] = c["ops"]
            if does != "can":
                row["missing"] = c.get("missing") or c.get("instead")
        out["techniques"].append(row)
        worst = max(worst, does, key=ORDER.get)
    out["capability"] = worst
    return out


def report(patterns: list[dict]) -> dict:
    """The library against the registry: what can be done, what is close, what is missing."""
    caps = capabilities()
    groups: dict[str, list[dict]] = {"can": [], "near": [], "cannot": [], "judgement": [], "unknown": []}
    for p in patterns:
        if p["kind"] == "anti_pattern":
            continue
        s = status(p, caps)
        groups[s["capability"]].append({"id": p["id"], "kind": p["kind"], "name": p["name"],
                                        "blocked_by": [t for t in s["techniques"] if t["does"] != "can"]})
    return {"registry": "web/backend/techniques.py" if caps else None, "counts": {k: len(v) for k, v in groups.items()},
            **groups}
