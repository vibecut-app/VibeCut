"""The research CLI.

    python -m creative_research status
    python -m creative_research discover [--dry-run] [--category ID ...] [--topic T] [--creator CHANNEL_ID]
                                         [--after DATE] [--before DATE] [--duration short|medium|long]
                                         [--lang xx] [--order viewCount|date|relevance ...]
    python -m creative_research candidates [--refresh | --purge]
    python -m creative_research add <link-or-file> [--rights "who allowed it, for what"] [--category ID]
    python -m creative_research estimate [--n N]
    python -m creative_research run --cap USD [--n N] [--no-discover]
    python -m creative_research measure <authorized local file> --rights "..."
    python -m creative_research assess <reference id>
    python -m creative_research review [list | accept ID ... | reject ID ...]
    python -m creative_research library [init | show | changes | diff A B | gaps]
    python -m creative_research retrieve --intent "..." --footage "a, b, c" [--platform P] [--duration S] [--top-k K]

Nothing is spent without `--cap`. Keys are read from the environment
(YOUTUBE_API_KEY, GEMINI_API_KEY) and never shown.
"""

from __future__ import annotations

import argparse
import json
import sys

from . import config, gaps, gemini, job, local, rubric, youtube
from .budget import Ledger
from .categories import CATEGORIES
from .library import Library, Queue, accept, diff
from .retrieve import retrieve_editing_patterns
from .sources import Manifest, reference


def show(x) -> None:
    print(json.dumps(x, indent=1, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="creative_research", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    d = sub.add_parser("discover")
    d.add_argument("--dry-run", action="store_true")
    d.add_argument("--category", nargs="*", choices=list(CATEGORIES))
    for a in ("topic", "creator", "after", "before", "lang"):
        d.add_argument("--" + a)
    d.add_argument("--duration", choices=["short", "medium", "long"])
    d.add_argument("--order", nargs="*", choices=["viewCount", "date", "relevance", "rating"])
    c = sub.add_parser("candidates")
    c.add_argument("--refresh", action="store_true")
    c.add_argument("--purge", action="store_true")
    a = sub.add_parser("add")
    a.add_argument("source")
    a.add_argument("--rights", default="")
    a.add_argument("--category", choices=list(CATEGORIES))
    e = sub.add_parser("estimate")
    e.add_argument("--n", type=int)
    r = sub.add_parser("run")
    r.add_argument("--cap", type=float, default=0.0)
    r.add_argument("--n", type=int)
    r.add_argument("--no-discover", action="store_true")
    m = sub.add_parser("measure")
    m.add_argument("path")
    m.add_argument("--rights", required=True)
    s = sub.add_parser("assess")
    s.add_argument("id")
    v = sub.add_parser("review")
    v.add_argument("action", nargs="?", default="list", choices=["list", "accept", "reject"])
    v.add_argument("ids", nargs="*")
    lb = sub.add_parser("library")
    lb.add_argument("action", nargs="?", default="show", choices=["init", "show", "changes", "diff", "gaps"])
    lb.add_argument("versions", nargs="*", type=int)
    q = sub.add_parser("retrieve")
    q.add_argument("--intent", required=True)
    q.add_argument("--footage", default="")
    q.add_argument("--platform")
    q.add_argument("--duration", type=float)
    q.add_argument("--top-k", type=int, default=5)
    q.add_argument("--prefer", nargs="*")
    q.add_argument("--avoid", nargs="*")
    args = ap.parse_args(argv)
    cfg = config.load(args.config)

    if args.cmd == "status":
        lib, man, cands = Library(), Manifest(cfg=cfg), youtube.Candidates(cfg)
        show({"keys": {"YOUTUBE_API_KEY": bool(config.key("YOUTUBE_API_KEY")), "GEMINI_API_KEY": bool(config.key("GEMINI_API_KEY"))},
              "research_folder": str(config.data_dir(cfg)), "library_version": lib.version, "patterns": len(lib.patterns),
              "references": len(man.refs), "studied": sum(man.studied(k) for k in man.refs),
              "candidates": len(cands.rows), "candidates_past_30_days": len(cands.stale()),
              "analyses": len(job.load_analyses(cfg)), "review_queue": len(Queue(cfg).open),
              "spent_usd": Ledger(0, cfg=cfg).spent, "model": cfg["gemini"]["model"]})
    elif args.cmd == "discover":
        searches = youtube.plan(cfg, args.category, args.topic, args.creator, args.order, args.after, args.before,
                                args.duration, args.lang)
        if args.dry_run or not config.key("YOUTUBE_API_KEY"):
            show({"would_search": searches, "searches": len(searches),
                  "of_daily_allowance": cfg["youtube"]["searches_per_day"],
                  "note": None if args.dry_run else "no YOUTUBE_API_KEY in the environment: nothing was searched"})
            return 0 if args.dry_run else 2
        man, cands = Manifest(cfg=cfg), youtube.Candidates(cfg)
        got = youtube.discover(youtube.Client(cfg), searches, known=set(man.refs) | set(cands.rows), log=print)
        new = cands.add(got["candidates"])
        cands.save()
        show({"new": new, "total": len(cands.rows), "skipped": got["skipped"], "failures": got["failures"],
              "quota": got["quota"], "source": youtube.SOURCE, "terms": "https://www.youtube.com/t/terms"})
    elif args.cmd == "candidates":
        cands = youtube.Candidates(cfg)
        if args.purge:
            print(f"removed {cands.purge()} kept past {cfg['youtube']['store_days']} days")
            cands.save()
        elif args.refresh:
            show(cands.refresh(youtube.Client(cfg)))
            cands.save()
        else:
            print(f"Source: {youtube.SOURCE} · YouTube Terms of Service: https://www.youtube.com/t/terms")
            for r in cands.rows.values():
                print(f"{r['category'] or '-':18} {r['duration_s'] or 0:6.0f}s  {r['url']}  {r['channel']} · {r['title']}")
    elif args.cmd == "add":
        man = Manifest(cfg=cfg)
        ref = man.add(reference(args.source, rights=args.rights, category=args.category))
        man.save()
        show({k: ref[k] for k in ("id", "kind", "ok", "unavailable") if k in ref})
    elif args.cmd == "estimate":
        man, cands = Manifest(cfg=cfg), youtube.Candidates(cfg)
        for f in job.founders():
            man.add(reference(f["url"], supplied_by="founder"))
        todo = job.choose(man, cands.rows, args.n or cfg["pilot"]["videos"])
        show(job.price(cfg, todo, {k: c["duration_s"] for k, c in cands.rows.items()}))
    elif args.cmd == "run":
        show(job.run(cfg, cap_usd=args.cap, n=args.n, discover=not args.no_discover))
    elif args.cmd == "measure":
        show(local.measure(reference(args.path, rights=args.rights)))
    elif args.cmd == "assess":
        found = [x for x in job.load_analyses(cfg) if x.get("reference") == args.id]
        if not found:
            print("no analysis of that reference yet", file=sys.stderr)
            return 2
        show(rubric.assess(found[-1]))
    elif args.cmd == "review":
        queue, lib = Queue(cfg), Library()
        if args.action == "accept":
            v = accept(lib, queue.open, args.ids)
            queue.done(args.ids)
            print(f"library is now version {v}")
        elif args.action == "reject":
            queue.reject(args.ids)
        else:
            for p in queue.open:
                print(f"{p['id']:50} {p['says']}")
            print(f"{len(queue.open)} waiting")
    elif args.cmd == "library":
        lib = Library()
        if args.action == "init":
            print(f"library version {lib.init()}: {len(lib.patterns)} patterns")
        elif args.action == "changes":
            show(lib.changes())
        elif args.action == "diff":
            show(diff(lib.at(args.versions[0]), lib.at(args.versions[1])))
        elif args.action == "gaps":
            show(gaps.report(list(lib.patterns.values())))
        else:
            for p in lib.patterns.values():
                print(f"{p['kind']:18} {p['id']:36} refs {p['support']['references']}  {p['name']}")
            print(f"version {lib.version}, {len(lib.patterns)} patterns")
    elif args.cmd == "retrieve":
        prefs = {"prefer": args.prefer or [], "avoid": args.avoid or []}
        show(retrieve_editing_patterns(args.intent, args.footage, args.platform, args.duration, prefs, args.top_k))
    return 0


if __name__ == "__main__":
    sys.exit(main())
