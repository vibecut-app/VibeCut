"""A song from YouTube's Audio Library, dropped in by the creator.

Why this exists (2026-10-26, the user: "how can we fetch those from tiktok
and youtube capcut"): the platforms' own libraries can't be fetched --
TikTok's, Instagram's and CapCut's are licensed inside their apps only,
and YouTube's Audio Library has no API (design/research/01, section 5).
What a creator *can* do is open YouTube's library, download a song, and
drop the file here. This module is that: one click to the library, a drop
target, and the licence said truthfully.

YouTube's library has two kinds of song, and the file doesn't say which:

- **Standard licence** ("free to use"): YouTube's own terms, which cover
  videos on YouTube. The song goes under the video and the Share box says,
  for TikTok and Instagram, that this song is for YouTube only.
- **Creative Commons** (CC BY 4.0): usable anywhere with a credit. The
  credit line YouTube asks for is written out like any other catalogue's,
  added to the words the creator posts with.

The creator picks which when dropping the file (the library page shows it
in the Licence column). Nothing is fetched from YouTube by VibeCut; the
file arrives by the creator's hand. The track is kept under the cache with
a licence sidecar in the same shape openverse.py uses, so the credit, the
Music panel and a restart all read it the same way.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

from cutgrammar import music as mu

LIBRARY_URL = "https://www.youtube.com/audiolibrary"
SOURCE = "youtube-audio-library"
AUDIO_EXT = {".mp3", ".m4a", ".wav", ".aac", ".flac", ".ogg", ".aiff", ".aif"}
LICENCES = ("standard", "cc-by")
YT_ONLY = ("This song is from YouTube's Audio Library on its standard licence, which covers YouTube only. "
           "For TikTok or Instagram pick another song, or a Creative Commons one from the library.")


def cache_dir() -> Path:
    root = Path(os.environ.get("VIBECUT_CACHE", str(Path.home() / ".cache" / "vibecut")))
    return root / "music" / "ytlib"


def parse_name(filename: str) -> tuple[str, str]:
    """The library names its downloads "Song Title - Artist.mp3". Returns
    (title, artist); the artist is "" when the name has no " - "."""
    stem = Path(filename).stem.strip()
    if " - " in stem:
        title, artist = stem.split(" - ", 1)
        return title.strip(), artist.strip()
    return stem, ""


def record(title: str, creator: str, licence: str, digest: str) -> dict:
    """The licence record, in the shape openverse.parse gives, so songs.tags_of
    and the Music panel read it; `yt_only` is what the Share box checks."""
    if licence not in LICENCES:
        raise ValueError("licence: standard or cc-by")
    return {"id": f"yt{digest}", "title": title, "creator": creator,
            "license": "by" if licence == "cc-by" else "yt-standard",
            "license_version": "4.0" if licence == "cc-by" else "", "source": SOURCE,
            "duration": None, "url": None, "page": LIBRARY_URL, "tags": [], "genres": [],
            "yt_only": licence == "standard"}


def save(data: bytes, filename: str, title: str, creator: str, licence: str) -> tuple[Path, dict]:
    """Keep the dropped file under the cache (once per content) with its
    licence sidecar. Returns (path, record)."""
    ext = Path(filename).suffix.lower()
    if ext not in AUDIO_EXT:
        raise ValueError("a song file: .mp3, .m4a, .wav, .flac, .ogg or .aiff")
    if not data:
        raise ValueError("the file is empty")
    digest = hashlib.sha1(data).hexdigest()[:10]
    d = cache_dir()
    d.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", title or Path(filename).stem)[:40].strip("_") or "song"
    f = d / f"{slug}_{digest}{ext}"
    if not f.exists():
        part = f.with_suffix(f.suffix + ".part")
        part.write_bytes(data)
        os.replace(part, f)
    rec = record(title or Path(filename).stem, creator, licence, digest)
    f.with_suffix(".json").write_text(json.dumps(rec))
    return f, rec


def dress(t: mu.Track, rec: dict | None = None) -> mu.Track | None:
    """A kept track with its licence record and the library's title; None
    when the sidecar is gone."""
    rec = rec or _sidecar(t.path)
    if rec is None:
        return None
    t.meta = {**t.meta, "licence": rec}
    t.title = f"{rec['creator']} — {rec['title']}" if rec.get("creator") else rec["title"]
    return t


def _sidecar(path: str) -> dict | None:
    try:
        return json.loads(Path(path).with_suffix(".json").read_text())
    except (OSError, ValueError):
        return None


def is_library(rec: dict | None) -> bool:
    return bool(rec) and rec.get("source") == SOURCE


def yt_only(rec: dict | None) -> bool:
    """True for a song on the library's standard licence: YouTube only."""
    return is_library(rec) and bool(rec.get("yt_only"))


def credit(rec: dict) -> str | None:
    """The line YouTube's library asks for on a Creative Commons song; a
    standard-licence song asks for none (and may only go to YouTube)."""
    if not is_library(rec) or rec.get("yt_only"):
        return None
    who = f" by {rec['creator']}" if rec.get("creator") else ""
    return (f"“{rec['title']}”{who} is licensed under a Creative Commons Attribution 4.0 licence. "
            f"https://creativecommons.org/licenses/by/4.0/ — from YouTube's Audio Library")


def public() -> dict:
    """For the Music panel: where the library is, and how many songs were dropped in."""
    d = cache_dir()
    n = sum(1 for f in d.iterdir() if f.suffix.lower() in AUDIO_EXT) if d.is_dir() else 0
    return {"url": LIBRARY_URL, "tracks": n}
