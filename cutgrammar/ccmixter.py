"""ccMixter as a second free music source, beside Openverse.

Why this exists (2026-10-26, the user: "right now there is no music"):
the bed had one place to look online. Openverse's commercial slice is thin
(one-word moods only, a page or two each), and when it answers with little
that fits the edit, the pack steps in and the creator hears VibeCut's own
songs again. ccMixter (ccmixter.org) is a small, old, well-tagged catalogue
of finished tracks under Creative Commons, with a free query API that needs
no key; its "media" uploads are mixes made to go under video. Openverse
indexes some of it, but through its own search, which drops the tags the
pick scores on.

Same rules as openverse.py: only licences that allow commercial use and
cutting the track into another work (CC BY, CC BY-SA; ccMixter has no
CC0); the credit line the licence asks for is kept on the track so the
export writes it out; a search is cached a week; a failed search is never
cached as "no songs"; occasion songs are dropped. Downloads and features
live under the cache dir and are analysed like a local folder.

The API: GET https://ccmixter.org/api/query?f=json&tags=<word>&lic=<…>
&limit=<n>&sort=rank. One request per mood word. Not documented beyond a
page on the site; the fields read here were seen in its answers on
2026-10-26 (`license_url`, `files[].download_url`, `upload_extra.usertags`
/ `systags` / `ccud` / `bpm`, `file_format_info.ps` for the length).
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from . import music
from .openverse import AGENT, MAX_TRACK_S, MIN_TRACK_S, SEARCH_TTL_S, occasion

API = "https://ccmixter.org/api/query"
LIMIT = 15                       # rows asked per mood: a first pick, not a crawl
USABLE = {"by": "by", "by-sa": "by-sa"}


def cache_dir() -> Path:
    # a hosted copy keeps the free catalogues' downloads once for everyone (VIBECUT_SHARED_CACHE):
    # they are openly licensed songs, not anyone's own files
    root = Path(os.environ.get("VIBECUT_SHARED_CACHE") or os.environ.get("VIBECUT_CACHE", str(Path.home() / ".cache" / "vibecut")))
    return root / "music" / "ccmixter"


def _get(params: dict, timeout: float = 20.0) -> list[dict]:
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data if isinstance(data, list) else []


def _licence(row: dict) -> str | None:
    """CC BY / BY-SA from the licence link, else from the site's own tags;
    anything non-commercial, no-derivatives, sampling or unknown is None."""
    url = (row.get("license_url") or "").lower()
    m = re.search(r"/licenses/([a-z-]+)/", url)
    if m:
        return USABLE.get(m.group(1))
    tags = (row.get("upload_extra") or {}).get("systags") or ""
    words = set(tags.split(","))
    if "attribution" in words and not words & {"noncommercial", "nonc", "sampling", "sampling+", "noderivs"}:
        return "by-sa" if "sharealike" in words else "by"
    return None


def _seconds(row: dict) -> float:
    for f in row.get("files") or []:
        ps = ((f.get("file_format_info") or {}).get("ps") or "").strip()
        m = re.match(r"^(\d+):(\d\d)$", ps)
        if m:
            return int(m.group(1)) * 60 + int(m.group(2))
    return 0.0


def _audio(row: dict) -> dict | None:
    for f in row.get("files") or []:
        info = f.get("file_format_info") or {}
        if info.get("media-type") == "audio" and f.get("download_url"):
            return f
    return None


def parse(rows: list[dict]) -> list[dict]:
    """API rows -> the licence record openverse.credit / songs.tags_of read."""
    out = []
    for r in rows:
        lic = _licence(r)
        f = _audio(r)
        extra = r.get("upload_extra") or {}
        if lic is None or f is None or extra.get("nsfw"):
            continue
        ccud = set((extra.get("ccud") or "").split(","))
        if "media" not in ccud:          # a sample or a stem, not a finished track
            continue
        dur = _seconds(r)
        if not (MIN_TRACK_S <= dur <= MAX_TRACK_S):
            continue
        tags = [t for t in (extra.get("usertags") or "").split(",") if t]
        ver = re.search(r"\((\d\.\d)\)", r.get("license_name") or "")
        rec = {
            "id": f"ccm{r['upload_id']}", "title": r.get("upload_name") or "", "creator": r.get("user_name") or "",
            "license": lic, "license_version": ver.group(1) if ver else "3.0",
            "source": "ccmixter", "duration": round(dur, 2), "url": f["download_url"],
            "page": r.get("file_page_url") or f"https://ccmixter.org/files/{r.get('user_name')}/{r['upload_id']}",
            "tags": tags[:12], "genres": [], "bpm": extra.get("bpm"),
        }
        if occasion(rec):
            continue
        out.append(rec)
    # a track with words under a vlog fights its own talking; keep them, after the instrumentals
    out.sort(key=lambda x: ("instrumental" not in x["tags"] and "vocals" in " ".join(x["tags"])))
    return out


def search(query: str) -> list[dict]:
    """One mood word -> usable records (cached on disk a week). A failed
    search returns the old answer if any, never an empty one to cache."""
    d = cache_dir() / "search"
    d.mkdir(parents=True, exist_ok=True)
    key = re.sub(r"[^a-z0-9]+", "_", query.lower())[:60]
    f = d / f"{key}.json"
    if f.exists() and time.time() - f.stat().st_mtime < SEARCH_TTL_S:
        cached = json.loads(f.read_text())
        if cached:
            return cached
    try:
        rows = _get({"f": "json", "tags": query, "lic": "open", "limit": LIMIT, "sort": "rank"})
    except Exception:  # noqa: BLE001 -- offline or rate-limited: the old answer, else nothing
        try:
            return json.loads(f.read_text())
        except (OSError, ValueError):
            return []
    out = parse(rows)
    f.write_text(json.dumps(out))
    return out


def fetch(rec: dict) -> Path | None:
    """Download one track into the cache (once), with its licence sidecar."""
    d = cache_dir() / "tracks"
    d.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", rec["title"])[:40].strip("_") or "track"
    f = d / f"{slug}_{rec['id']}.mp3"
    if not f.exists():
        try:
            req = urllib.request.Request(rec["url"], headers={"User-Agent": AGENT})
            with urllib.request.urlopen(req, timeout=90) as r, open(f.with_suffix(".part"), "wb") as w:
                w.write(r.read())
            os.replace(f.with_suffix(".part"), f)
        except Exception:  # noqa: BLE001
            f.with_suffix(".part").unlink(missing_ok=True)
            return None
    side = f.with_suffix(".json")
    if not side.exists():
        side.write_text(json.dumps(rec))
    return f


class CcmixterSource(music.TrackSource):
    """Tracks found for a set of mood words, analysed like a local folder."""

    def __init__(self, queries: list[str], per_query: int = 6, progress=None) -> None:
        self.queries = queries
        self.per_query = per_query
        self.progress = progress
        self.records: dict[str, dict] = {}

    def list(self) -> list[music.Track]:
        picked: dict[str, dict] = {}
        for q in self.queries:
            for rec in search(q)[: self.per_query]:
                picked.setdefault(rec["id"], rec)
        for rec in picked.values():
            f = fetch(rec)
            if f:
                self.records[str(f)] = rec
        folder = cache_dir() / "tracks"
        if not folder.exists():
            return []
        out = []
        for t in music.LocalFolderSource(str(folder), progress=self.progress).list():
            if dress(t, self.records.get(t.path)) is not None and not occasion(t.meta["licence"]):
                out.append(t)
        return out


def dress(t: music.Track, rec: dict | None = None) -> music.Track | None:
    """A fetched track with its licence record and the catalogue's title."""
    rec = rec or _sidecar(t.path)
    if rec is None:
        return None
    t.meta = {**t.meta, "licence": rec, "tags": rec.get("tags") or []}
    t.title = f"{rec['creator']} — {rec['title']}"
    return t


def _sidecar(path: str) -> dict | None:
    try:
        return json.loads(Path(path).with_suffix(".json").read_text())
    except (OSError, ValueError):
        return None
