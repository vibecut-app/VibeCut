"""The whole Google Fonts library for captions (sarah, 2026-12-11: "is there a
font library?", then "The whole library").

About 2,000 families, every one under a licence that lets it be shipped and
drawn into a video (OFL 1.1, Apache 2.0, the Ubuntu Font Licence). Nothing
is bundled: the list is read once a week, and a font's files are fetched the
first time something draws with it, then kept on this Mac.

- **The list**: Fontsource's API (`api.fontsource.org/v1/fonts?type=google`,
  free, no key; it hosts every Google font as files, with the licence),
  ranked by Google Fonts' own popularity and trending numbers
  (`fonts.google.com/metadata/fonts`, read when it answers; alphabetical
  when not). Icon fonts are left out.
- **A font**: its Fontsource record (`/v1/fonts/<id>`): one weight (400 when
  it has it, else the nearest) and one style (upright when it has it), and
  every subset's file with its unicode range, so the browser fetches only
  the pieces a caption's letters need (a Chinese font comes in ~100 pieces).
- **A file**: fetched from Fontsource's CDN once into
  `$VIBECUT_CACHE/fonts/files/<id>/`, with the licence beside it, and served
  to the browser from there (preview and export draw with the same file).

Only the font's name leaves the Mac. A caption's typeface is `gf:<id>`
(overlays.py accepts it beside the bundled faces).
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

LIST_URL = "https://api.fontsource.org/v1/fonts?type=google"
FONT_URL = "https://api.fontsource.org/v1/fonts/"
RANK_URL = "https://fonts.google.com/metadata/fonts"
AGENT = "VibeCut/0.1 (open-source video editor)"
LICENCES = {"OFL-1.1", "Apache-2.0", "UFL-1.0"}
WEEK = 7 * 24 * 3600
PREFIX = "gf:"
ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")
FILE = re.compile(r"^[A-Za-z0-9\[\]_-]{1,80}\.woff2$")
CATEGORIES = ("sans-serif", "serif", "display", "handwriting", "monospace")   # + "chinese" in search
_lock = threading.Lock()


class FontError(Exception):
    pass


def _dir() -> Path:
    from .indexer import CACHE
    return CACHE / "fonts"


def _get(url: str, timeout: float = 30.0) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def catalog() -> list[dict]:
    """Every family, most popular first. Read from the cache when younger
    than a week; a failed refresh keeps the old list."""
    path = _dir() / "catalog.json"
    with _lock:
        try:
            old = json.loads(path.read_text())
        except (OSError, ValueError):
            old = None
        if old and time.time() - old.get("at", 0) < WEEK:
            return old["fonts"]
        try:
            rows = json.loads(_get(LIST_URL))
        except Exception as e:  # noqa: BLE001 -- offline: the old list, else say so
            if old:
                return old["fonts"]
            raise FontError("The font library needs the internet once, to read its list.") from e
        rank: dict[str, dict] = {}
        try:
            raw = _get(RANK_URL, timeout=45).decode("utf-8", "replace")
            raw = raw[raw.index("{"):]
            for f in json.loads(raw).get("familyMetadataList", []):
                rank[f["family"]] = {"popularity": f.get("popularity"), "trending": f.get("trending"),
                                     "added": f.get("dateAdded")}
        except Exception:   # noqa: BLE001 -- no ranking: alphabetical
            pass
        fonts = []
        for r in rows:
            if r.get("license") not in LICENCES or r.get("category") not in CATEGORIES:
                continue
            k = rank.get(r["family"], {})
            fonts.append({"id": r["id"], "family": r["family"], "category": r["category"],
                          "weights": r.get("weights") or [400], "styles": r.get("styles") or ["normal"],
                          "subsets": r.get("subsets") or [], "license": r["license"],
                          "popularity": k.get("popularity") or 99999, "trending": k.get("trending") or 99999,
                          "added": k.get("added") or r.get("lastModified") or ""})
        fonts.sort(key=lambda f: (f["popularity"], f["family"]))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"at": time.time(), "fonts": fonts}))
        return fonts


SORTS = ("popular", "trending", "new", "name")
CJK_TAGS = {"JP", "SC", "TC", "KR", "HK"}


def _other_script(f: dict) -> bool:
    """A family for another script (no Latin letters, or a Noto for one
    script): it crowds the trending list and draws no English caption."""
    if "latin" not in f["subsets"] and not ({"chinese-simplified", "chinese-traditional"} & set(f["subsets"])):
        return True
    words = f["family"].split()
    return (words[0] == "Noto" and len(words) > 2 and words[-1] not in CJK_TAGS
            and words[-1] not in ("Display", "Mono", "Text"))


def search(q: str = "", category: str | None = None, sort: str = "popular", offset: int = 0,
           limit: int = 48) -> dict:
    fonts = catalog()
    q = (q or "").strip().lower()
    if q:
        fonts = [f for f in fonts if q in f["family"].lower()]
    elif category != "chinese":
        fonts = [f for f in fonts if not _other_script(f)]   # browsing: fonts for Latin letters
    if category in CATEGORIES:
        fonts = [f for f in fonts if f["category"] == category]
    elif category == "chinese":
        fonts = [f for f in fonts if {"chinese-simplified", "chinese-traditional", "chinese-hongkong"} & set(f["subsets"])]
    if sort == "trending":
        fonts = sorted(fonts, key=lambda f: f["trending"])
    elif sort == "new":
        fonts = sorted(fonts, key=lambda f: f["added"], reverse=True)
    elif sort == "name":
        fonts = sorted(fonts, key=lambda f: f["family"].lower())
    page = fonts[max(0, offset): max(0, offset) + max(1, min(limit, 120))]
    return {"total": len(fonts), "offset": offset,
            "fonts": [{"id": PREFIX + f["id"], "family": f["family"], "category": f["category"],
                       "cjk": not ({"latin"} & set(f["subsets"]))} for f in page]}


def _record(fid: str) -> dict:
    """Fontsource's record for one family, cached a week."""
    if not ID.match(fid):
        raise FontError("no such font")
    path = _dir() / "meta" / f"{fid}.json"
    try:
        rec = json.loads(path.read_text())
        if time.time() - rec.get("_at", 0) < WEEK:
            return rec
    except (OSError, ValueError):
        rec = None
    try:
        new = json.loads(_get(FONT_URL + urllib.parse.quote(fid)))
    except Exception as e:  # noqa: BLE001
        if rec:
            return rec
        raise FontError("Couldn't reach the font library.") from e
    if new.get("license") not in LICENCES:
        raise FontError("That font's licence doesn't allow it in a video.")
    new["_at"] = time.time()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(new))
    return new


def _pick(rec: dict) -> tuple[str, str]:
    """(weight, style) to draw with: 400 upright when it has it, else nearest."""
    variants = rec.get("variants") or {}
    weights = sorted(int(w) for w in variants)
    if not weights:
        raise FontError("That font has no files.")
    w = min(weights, key=lambda x: (abs(x - 400), x))
    styles = variants[str(w)]
    return str(w), ("normal" if "normal" in styles else next(iter(styles)))


def meta(tid: str) -> dict:
    """What the browser needs to draw `gf:<id>`: its name, category and one
    face per subset (file + unicode range)."""
    fid = tid[len(PREFIX):] if tid.startswith(PREFIX) else tid
    rec = _record(fid)
    w, st = _pick(rec)
    ranges = rec.get("unicodeRange") or {}
    faces = []
    for subset, urls in (rec["variants"][w][st] or {}).items():
        if (urls.get("url") or {}).get("woff2"):
            faces.append({"file": f"{subset}-{w}-{st}.woff2", "range": ranges.get(subset)})
    # latin first: most captions need only it
    faces.sort(key=lambda f: (not f["file"].startswith("latin-"), f["file"]))
    return {"id": PREFIX + fid, "family": rec["family"], "category": rec.get("category") or "sans-serif",
            "weight": int(w), "style": st, "license": rec.get("license"), "faces": faces}


def file(tid: str, name: str) -> Path:
    """The font file, fetched once from Fontsource's CDN."""
    fid = tid[len(PREFIX):] if tid.startswith(PREFIX) else tid
    if not ID.match(fid) or not FILE.match(name):
        raise FontError("no such font file")
    out = _dir() / "files" / fid / name
    if out.exists():
        return out
    rec = _record(fid)
    m = re.match(r"^(.+)-(\d+)-(normal|italic)\.woff2$", name)
    if not m:
        raise FontError("no such font file")
    subset, w, st = m.groups()
    url = (((rec.get("variants") or {}).get(w) or {}).get(st) or {}).get(subset, {}).get("url", {}).get("woff2")
    if not url or not url.startswith("https://cdn.jsdelivr.net/fontsource/"):
        raise FontError("no such font file")
    try:
        data = _get(url, timeout=60)
    except Exception as e:  # noqa: BLE001
        raise FontError("Couldn't fetch the font.") from e
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_suffix(".part")
    part.write_bytes(data)
    part.rename(out)
    lic = out.parent / "LICENCE.json"
    if not lic.exists():
        lic.write_text(json.dumps({"family": rec.get("family"), "license": rec.get("license"),
                                   "source": rec.get("source") or "https://github.com/google/fonts"}))
    return out


def valid(tid: object) -> bool:
    """A library typeface id overlays.py may keep (`gf:<id>`)."""
    return isinstance(tid, str) and tid.startswith(PREFIX) and bool(ID.match(tid[len(PREFIX):]))
