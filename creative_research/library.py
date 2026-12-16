"""The creative library: versioned, with a review queue between research and use.

    library/library.json      the current version (what retrieval reads)
    library/versions/vNNNN.json   every version as it was
    library/changes.jsonl     one line per version: what was added, changed, removed, and why

Research never writes to the library directly. An analysis turns into
*proposals* in the review queue (in the research folder): a new pattern,
or more support for one that exists. A person accepts or rejects each;
accepting makes a new version. So nothing a model said changes what the
editor is told to do until someone has looked at it.

Confidence is never invented. A pattern from the seed has none. One
supported by analysed references says how many references by how many
different creators showed it (`support`) and its `confidence_basis` says
exactly that; no number is derived from it.
"""

from __future__ import annotations

import copy
import json
import time
from pathlib import Path

from . import config, seed
from .schema import KINDS

FIELDS = ("name", "trigger", "goal", "operations", "avoid_when", "requires", "requires_any", "helps", "intents",
          "platforms", "signals", "status", "kind")


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


class Library:
    def __init__(self, root: Path | None = None):
        self.root = root or config.LIBRARY_DIR
        self.path = self.root / "library.json"
        d = config.read_json(self.path, None)
        self.version: int = d["version"] if d else 0
        self.patterns: dict[str, dict] = d["patterns"] if d else {}

    # ---- versions ---------------------------------------------------------
    def init(self) -> int:
        """Version 1 from the seed. Refuses when a library is already there."""
        if self.version:
            raise ValueError("the library already exists")
        return self.commit({p["id"]: copy.deepcopy(p) for p in seed.PATTERNS}, "The starting library: editorial priors.")

    def commit(self, patterns: dict[str, dict], note: str) -> int:
        """Make `patterns` the next version and record what changed."""
        change = diff(self.patterns, patterns)
        if self.version and not any(change[k] for k in ("added", "removed", "changed")):
            return self.version
        self.version += 1
        self.patterns = patterns
        doc = {"version": self.version, "updated": _today(), "patterns": dict(sorted(patterns.items()))}
        config.write_json(self.path, doc)
        config.write_json(self.root / "versions" / f"v{self.version:04d}.json", doc)
        with (self.root / "changes.jsonl").open("a") as f:
            f.write(json.dumps({"version": self.version, "at": _today(), "note": note, **change}, sort_keys=True) + "\n")
        return self.version

    def at(self, version: int) -> dict[str, dict]:
        return config.read_json(self.root / "versions" / f"v{version:04d}.json", {"patterns": {}})["patterns"]

    def changes(self) -> list[dict]:
        p = self.root / "changes.jsonl"
        return [json.loads(line) for line in p.read_text().splitlines() if line.strip()] if p.exists() else []

    def active(self) -> list[dict]:
        return [p for p in self.patterns.values() if p.get("status") == "active"]


def diff(old: dict[str, dict], new: dict[str, dict]) -> dict:
    """What differs between two versions, by pattern id and by field."""
    changed = {}
    for k in sorted(set(old) & set(new)):
        f = [x for x in FIELDS if old[k].get(x) != new[k].get(x)]
        if old[k].get("support") != new[k].get("support"):
            f.append("support")
        if f:
            changed[k] = f
    return {"added": sorted(set(new) - set(old)), "removed": sorted(set(old) - set(new)), "changed": changed}


# ---- from analyses to proposals --------------------------------------------

def _support(pid: str, analyses: list[dict], creators: dict[str, str]) -> dict:
    refs = sorted({a["reference"] for a in analyses if any(p["pattern"] == pid for p in a.get("patterns", []))})
    # A reference whose creator is unknown counts as its own creator: never merged into one.
    who = {creators.get(r) or r for r in refs}
    return {"references": len(refs), "creators": len(who), "reference_ids": refs}


def propose(lib: Library, analyses: list[dict], creators: dict[str, str] | None = None, cfg: dict | None = None) -> list[dict]:
    """Proposals for the review queue from every analysis so far.

    A pattern an analysis reports under an id the library has -> "support":
    the count of references and creators that showed it. A new id -> "new",
    and it is marked `recurring` once it was seen in at least
    `recurring_min_references` references by `recurring_min_creators`
    creators: one video's habit is not yet a pattern.
    """
    job = (cfg or config.load())["job"]
    creators = creators or {}
    seen: dict[str, list[dict]] = {}
    for a in analyses:
        for p in a.get("patterns", []):
            seen.setdefault(p["pattern"], []).append({**p, "reference": a["reference"], "provider": a.get("provider"),
                                                      "model": a.get("model"), "analysed_at": a.get("analysed_at")})
    out = []
    for pid, rows in sorted(seen.items()):
        sup = _support(pid, analyses, creators)
        prov = [{"source": "analysis", "reference": r["reference"], "provider": r["provider"], "model": r["model"],
                 "analysed_at": r["analysed_at"], "at": r.get("at", []), "basis": r.get("basis")} for r in rows]
        if pid in lib.patterns:
            if sup == lib.patterns[pid].get("support"):
                continue
            out.append({"id": f"support:{pid}", "type": "support", "pattern": pid, "support": sup, "provenance": prov,
                        "says": f"{sup['references']} analysed reference(s) by {sup['creators']} creator(s) show it"})
            continue
        first = rows[0]
        recurring = (sup["references"] >= job["recurring_min_references"] and sup["creators"] >= job["recurring_min_creators"])
        out.append({"id": f"new:{pid}", "type": "new", "pattern": pid, "recurring": recurring, "support": sup,
                    "provenance": prov, "draft": {
                        "id": pid, "kind": first["kind"] if first["kind"] in KINDS else "editing_pattern",
                        "name": pid.replace("_", " ").capitalize(), "trigger": first["trigger"], "goal": first["goal"],
                        "operations": first["operations"], "avoid_when": first["avoid_when"],
                        "requires": [], "requires_any": [], "helps": first.get("needs", []), "intents": [],
                        "platforms": [], "signals": [], "vibecut": {"techniques": [], "direction": None}},
                    "says": ("seen in several references by different creators" if recurring else
                             "seen in one reference or one creator so far: a candidate, not yet a pattern")})
    return out


def accept(lib: Library, proposals: list[dict], ids: list[str], note: str = "") -> int:
    """Take the named proposals into a new library version. Everything else stays in the queue."""
    new = copy.deepcopy(lib.patterns)
    took = []
    for pr in proposals:
        if pr["id"] not in ids:
            continue
        sup, n = pr["support"], pr["support"]
        basis = (f"seen in {n['references']} analysed reference(s) by {n['creators']} creator(s); "
                 "a model's reading, reviewed by a person; not a measured rate")
        if pr["type"] == "support":
            p = new[pr["pattern"]]
            p["support"], p["confidence_basis"] = sup, basis
            p["provenance"] = [x for x in p["provenance"] if x.get("source") != "analysis"] + pr["provenance"]
        else:
            new[pr["pattern"]] = {**pr["draft"], "confidence": None, "confidence_basis": basis, "support": sup,
                                  "provenance": pr["provenance"], "restrictions": seed.RESTRICTION,
                                  "status": "active" if pr.get("recurring") else "candidate"}
        took.append(pr["id"])
    if not took:
        return lib.version
    return lib.commit(new, note or f"Accepted from review: {', '.join(took)}")


class Queue:
    """Proposals waiting for a person, in the research folder (never in the repo)."""

    def __init__(self, cfg: dict | None = None):
        self.path = config.data_dir(cfg) / "review-queue.json"
        d = config.read_json(self.path, {"open": [], "rejected": []})
        self.open, self.rejected = d["open"], d["rejected"]

    def put(self, proposals: list[dict]) -> int:
        """Replace the open list with the latest proposals, minus what was rejected before."""
        self.open = [p for p in proposals if p["id"] not in self.rejected]
        self.save()
        return len(self.open)

    def reject(self, ids: list[str]) -> None:
        self.rejected = sorted(set(self.rejected) | set(ids))
        self.open = [p for p in self.open if p["id"] not in ids]
        self.save()

    def done(self, ids: list[str]) -> None:
        self.open = [p for p in self.open if p["id"] not in ids]
        self.save()

    def save(self) -> None:
        config.write_json(self.path, {"open": self.open, "rejected": self.rejected})
