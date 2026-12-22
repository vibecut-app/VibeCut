"""python -m filmstudy <command>

    run <slug> [--file path] [--limit seconds] [--no-sheets]   study a film
    view <slug> [--port 8799]                                 open its viewer on this machine
    fetch <slug>                                              download a film into the private folder (yt-dlp)
    taxonomy                                                  write the technique list
    list                                                      the reference films and what is on this machine

Films live in the private study folder ($VIBECUT_REFERENCE_DIR, else
out/reference-films in the checkout), one folder a film:
<slug>/source/film.mp4. Nothing there is ever committed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import report, study
from .films import FILMS

NOTES = study.REPO / "design" / "research" / "reference-films"


def film_file(slug: str) -> Path | None:
    src = study.root() / slug / "source"
    for name in ("film.mp4", "first_minute.mp4"):
        if (src / name).exists():
            return src / name
    return None


def notes_for(slug: str) -> list[dict]:
    p = NOTES / slug / "notes.json"
    return json.loads(p.read_text()) if p.exists() else []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="filmstudy")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("slug"); r.add_argument("--file"); r.add_argument("--limit", type=float)
    r.add_argument("--no-sheets", action="store_true"); r.add_argument("--whole", type=float,
                                                                      help="the film's full length in seconds, when only part is on disk")
    v = sub.add_parser("view"); v.add_argument("slug"); v.add_argument("--port", type=int, default=8799)
    f = sub.add_parser("fetch"); f.add_argument("slug")
    sub.add_parser("taxonomy"); sub.add_parser("list")
    a = ap.parse_args(argv)

    if a.cmd == "list":
        for slug, f in FILMS.items():
            p = film_file(slug)
            print(f"{slug:24} {f['title']:28} {'on this machine: ' + p.name if p else 'MISSING'}")
        return 0
    if a.cmd == "fetch":
        # A person runs this, for a film they may watch; it is kept for study
        # only, in the private folder, and never reaches the repository.
        import subprocess
        if a.slug not in FILMS:
            print(f"Unknown film {a.slug}; see `python -m filmstudy list`.", file=sys.stderr)
            return 2
        src = study.root() / a.slug / "source"
        src.mkdir(parents=True, exist_ok=True)
        for link in FILMS[a.slug]["links"]:
            # $VIBECUT_YTDLP names a newer yt-dlp than the system's; small
            # pieces, because a film asked for in one go was refused part-way
            r = subprocess.run([os.environ.get("VIBECUT_YTDLP", "yt-dlp"), "--no-playlist", "--restrict-filenames",
                                "--http-chunk-size", "5M", "-f",
                                "bv*[height<=1080][vcodec^=avc1]+ba[ext=m4a]/b[ext=mp4]/b", "--merge-output-format", "mp4",
                                "-o", str(src / "film.%(ext)s"), link])
            if r.returncode == 0 and (src / "film.mp4").exists():
                print(src / "film.mp4")
                return 0
        print(f"Could not fetch {a.slug}. Put the film at {src / 'film.mp4'} by hand.", file=sys.stderr)
        return 1
    if a.cmd == "taxonomy":
        NOTES.mkdir(parents=True, exist_ok=True)
        (NOTES / "taxonomy.md").write_text(report.taxonomy())
        print(NOTES / "taxonomy.md")
        return 0
    if a.cmd == "view":
        from . import viewer
        viewer.serve(study.root() / a.slug, a.port)
        return 0
    path = a.file or film_file(a.slug)
    if not path:
        print(f"No film for {a.slug} in {study.root() / a.slug / 'source'}; pass --file.", file=sys.stderr)
        return 2
    s = study.run(a.slug, str(path), limit_s=a.limit, notes=notes_for(a.slug))
    if a.whole:
        s["film"]["whole_seconds"] = a.whole
        s["_whole"] = a.whole
    where = study.write(s, str(path), a.slug, with_sheets=not a.no_sheets)
    L = s["rhythm"]["lengths"]
    print(f"{L['shots']} shots, median {L['median_s']} s; took {s['seconds_taken']} s")
    print(where)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
