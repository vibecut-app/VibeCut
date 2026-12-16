"""The research job: discover, skip what is known, analyse, propose. One run, safe to repeat.

    discover   new candidates through the YouTube Data API (if a key is there)
    choose     the founders' references first, then a spread across categories,
               never a reference already studied
    price      the whole pilot at its worst, against the cap, before any call
    analyse    each reference; one that can't be opened is recorded with the
               reason and the run goes on; the cap stops the run, not a crash
    propose    patterns the analyses show, into the review queue
    report     what happened, what it cost, what waits for a person

It never touches the library: accepting a proposal is a person's step
(`review accept`), and it makes a new version. It never reads or writes a
creator's project or cache. To schedule it later, run
`python -m creative_research run --cap <usd>` from cron or a scheduled
task: each run picks up where the last stopped.
"""

from __future__ import annotations

import time

from . import config, gemini, local, youtube
from .budget import Ledger, OverCap
from .library import Library, Queue, propose
from .sources import Manifest, reference


def founders() -> list[dict]:
    return config.read_json(config.LIBRARY_DIR / "founders.json", {"references": []})["references"]


def load_analyses(cfg: dict) -> list[dict]:
    d = config.data_dir(cfg) / "analyses"
    return [config.read_json(p, {}) for p in sorted(d.glob("*.json"))] if d.exists() else []


def choose(manifest: Manifest, candidates: dict[str, dict], n: int) -> list[dict]:
    """Up to `n` references not yet studied: what people supplied first, then one per category in turn."""
    out = [r for r in manifest.refs.values() if r.get("ok") and r["supplied_by"] != "discovery" and not manifest.studied(r["id"])]
    by_cat: dict[str, list[dict]] = {}
    for c in candidates.values():
        if c["analysable"] and not manifest.studied(c["id"]) and c["id"] not in {r["id"] for r in out}:
            by_cat.setdefault(c.get("category") or "topic", []).append(c)
    creators = set()
    while len(out) < n and any(by_cat.values()):
        for cat in sorted(by_cat):
            while by_cat[cat]:
                c = by_cat[cat].pop(0)
                if c["channel_id"] in creators:
                    continue       # one video per creator in a pilot
                creators.add(c["channel_id"])
                ref = reference(c["url"], supplied_by="discovery", category=c.get("category"))
                ref["duration_s"] = c["duration_s"]
                out.append(manifest.add(ref))
                break
            if len(out) >= n:
                break
    return out[:n]


def price(cfg: dict, refs: list[dict], durations: dict[str, float]) -> dict:
    """What analysing these would cost: expected, and the worst the cap is held to."""
    rows = []
    for r in refs:
        d = r.get("duration_s") or durations.get(r["id"])
        rows.append({"id": r["id"], "duration_s": d, "duration_known": d is not None,
                     "usd": gemini.estimate_reference(cfg, d), "worst_usd": gemini.estimate_reference(cfg, d, worst=True)})
    return {"references": rows, "usd": round(sum(x["usd"] for x in rows), 2),
            "worst_usd": round(sum(x["worst_usd"] for x in rows), 2), "model": cfg["gemini"]["model"],
            "note": "a reference whose length isn't known is priced at the longest allowed"}


def run(cfg: dict, cap_usd: float = 0.0, n: int | None = None, discover: bool = True, sources: list[str] | None = None,
        yt_client=None, provider=None, library: Library | None = None, log=print) -> dict:
    t0 = time.time()
    manifest, cands, lib = Manifest(cfg=cfg), youtube.Candidates(cfg), library or Library()
    report: dict = {"started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "library_version": lib.version,
                    "discovery": None, "analysed": [], "unavailable": [], "stopped": None}
    for f in founders():
        manifest.add(reference(f["url"], supplied_by=f.get("supplied_by", "founder")))
    for s in sources or []:
        manifest.add(reference(s))

    # ---- discover ----------------------------------------------------------
    removed = cands.purge()
    if discover:
        client = yt_client or youtube.Client(cfg)
        if not client.key:
            report["discovery"] = {"skipped": "no YOUTUBE_API_KEY in the environment"}
            log("discovery skipped: no YOUTUBE_API_KEY")
        else:
            known = set(manifest.refs) | set(cands.rows)
            cfg_left = {**cfg, "youtube": {**cfg["youtube"], "max_candidates": max(0, cfg["youtube"]["max_candidates"] - len(cands.rows))}}
            client.yt = cfg_left["youtube"]
            got = youtube.discover(client, youtube.plan(cfg), known=known, log=log)
            new = cands.add(got["candidates"])
            report["discovery"] = {"new": new, "total": len(cands.rows), "expired_removed": removed,
                                   "skipped": got["skipped"], "failures": got["failures"], "quota": got["quota"]}
    cands.save()

    # ---- choose, price, analyse ----------------------------------------------
    n = n if n is not None else cfg["pilot"]["videos"]
    ledger = Ledger(cap_usd, cfg=cfg)
    provider = provider or gemini.Provider(cfg, ledger)
    todo = choose(manifest, cands.rows, n)
    durations = {k: c["duration_s"] for k, c in cands.rows.items()}
    report["price"] = price(cfg, todo, durations)
    why = provider.ready() if hasattr(provider, "ready") else None
    if why:
        report["stopped"] = f"analysis not run: {why}"
        log(report["stopped"])
        todo = []
    out_dir = config.data_dir(cfg) / "analyses"
    for ref in todo:
        try:
            a = provider.analyse(ref, ref.get("duration_s") or durations.get(ref["id"]))
        except OverCap as e:
            report["stopped"] = f"spending cap: {e}"
            log(report["stopped"])
            break
        except gemini.Unavailable as e:
            manifest.note(ref["id"], ok=False, reason=str(e), provider=getattr(provider, "name", "?"))
            report["unavailable"].append({"id": ref["id"], "reason": str(e)})
            log(f"{ref['id']}: unavailable ({e}); going on")
            continue
        if ref["kind"] == "local_authorized":
            try:
                m = local.measure(ref)
                a["findings"] += m["findings"]
                a["limits"] += m.get("limits", [])
                a["measured_locally"] = True
            except Exception as e:      # the measuring engine is optional; its absence is said, not fatal
                a["limits"].append(f"local measurement not run: {e}")
        config.write_json(out_dir / (ref["id"].replace(":", "_") + ".json"), a)
        manifest.note(ref["id"], ok=True, provider=a["provider"], model=a["model"], passes=a["passes"],
                      findings=len(a["findings"]), patterns=len(a["patterns"]))
        report["analysed"].append(ref["id"])
        log(f"{ref['id']}: {len(a['findings'])} findings, {len(a['patterns'])} patterns")
    manifest.save()

    # ---- propose ------------------------------------------------------------
    creators = {k: c["channel_id"] for k, c in cands.rows.items()}
    queue = Queue(cfg)
    report["review_queue"] = queue.put(propose(lib, load_analyses(cfg), creators, cfg))
    report["spent_usd"] = round(ledger.spent, 4)
    report["cap_usd"] = cap_usd
    report["seconds"] = round(time.time() - t0, 1)
    config.write_json(config.data_dir(cfg) / "runs" / (report["started"].replace(":", "") + ".json"), report)
    return report
