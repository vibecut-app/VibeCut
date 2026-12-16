"""VibeCut's song library: 127 real recorded songs, downloaded once.

Why this exists (2026-12-03, sarah: "find some music libraries on github,
how many music options do we have right now", then "build everything"):
a Make chose from what the free catalogues' search answered that day
(Openverse and ccMixter, a few dozen tracks a tempo, thin on vlog beds)
and, when they answered nothing, from 24 songs VibeCut composes itself.
The library is a fixed, measured list of finished songs under licences
that allow use in a video and cutting it to fit:

- FreePD (freepd.com): CC0, written to go under video
- Free Music Archive tracks their artists released as CC0
- Tanner Helland's free-music (CC BY 4.0, credit asked: "music by Tanner
  Helland"); his arrangements of game and film themes are left out, as
  they aren't his to license

The FreePD and FMA files come through the SoundSafari/CC0-1.0-Music mirror
on GitHub, Tanner Helland's from his own repository, each pinned to a
commit so a link can't change under us. Which songs: about 1,000 candidates
(all of FreePD, 700 FMA CC0 tracks at random, all of Tanner Helland's) were
measured with VibeCut's own reader (cutgrammar.music: tempo, a steady beat,
brightness, how filled the sound is) and kept when they have a beat the
cuts can follow, 1-7 minutes, a filled sound, a tempo of 60-140 and a
title that doesn't name horror, battles, a holiday or a joke cue
(the list in songlibrary.json; the script that chose them is described
in NOTICE). Every threshold is a prior; nobody has listened to all 127.

No audio is in the repo. On the creator's computer each song is fetched
once into $VIBECUT_CACHE/music/library/ (about 5 MB each, ~650 MB for all;
a pace's share first), checked against its listed size, measured like any
local folder and kept with its licence record beside it, so the export's
credit line and musiclib.find after a restart read it as the catalogues'
tracks are read. A song that won't download is skipped and tried again
next time. CC0 asks for no credit; the credit line is written anyway, and
NOTICE lists every song.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import urllib.request
from pathlib import Path

from . import music
from .openverse import AGENT, occasion

MANIFEST = Path(__file__).with_name("songlibrary.json")
PACES = ("calm", "balanced", "fast")
NAME = "VibeCut's song library"


def tracks() -> list[dict]:
    """Every listed song, as the licence record openverse.credit reads."""
    return list(json.loads(MANIFEST.read_text())["tracks"])


def for_pace(pace: str | None) -> list[dict]:
    pace = pace if pace in PACES else "balanced"
    return [r for r in tracks() if pace in r.get("paces", [])]


def cache_dir() -> Path:
    root = Path(os.environ.get("VIBECUT_CACHE", str(Path.home() / ".cache" / "vibecut")))
    return root / "music" / "library"


def file_for(rec: dict) -> Path:
    return cache_dir() / f"{rec['id']}.mp3"


def _get(url: str, dest: Path) -> None:
    """urllib first; a Mac Python without certificates falls back to the
    system's curl, which reads the keychain."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": AGENT})
        with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as w:
            shutil.copyfileobj(r, w)
        return
    except Exception:  # noqa: BLE001 -- certificates, a proxy: curl tries next
        dest.unlink(missing_ok=True)
    if not shutil.which("curl"):
        raise OSError("no way to download")
    r = subprocess.run(["curl", "-sfL", "--max-time", "180", "-A", AGENT, "-o", str(dest), url],
                       capture_output=True, timeout=200)
    if r.returncode:
        dest.unlink(missing_ok=True)
        raise OSError(f"curl {r.returncode}")


def fetch(rec: dict) -> Path | None:
    """One song into the cache (once), with its licence sidecar. None when it
    can't be had right now (offline, moved, the wrong size)."""
    f = file_for(rec)
    f.parent.mkdir(parents=True, exist_ok=True)
    if not f.exists():
        part = f.with_suffix(".part")
        try:
            _get(rec["url"], part)
            if rec.get("bytes") and part.stat().st_size != int(rec["bytes"]):
                raise OSError("size differs from the list")
            os.replace(part, f)
        except Exception:  # noqa: BLE001 -- tried again next time
            part.unlink(missing_ok=True)
            return None
    side = f.with_suffix(".json")
    if not side.exists():
        side.write_text(json.dumps(rec))
    return f


def ready() -> int:
    """How many listed songs are on this computer."""
    return sum(1 for r in tracks() if file_for(r).exists())


class LibrarySource(music.TrackSource):
    """The library's songs for one pace, fetched as needed, analysed like a
    local folder (the analysis is cached beside the files)."""

    def __init__(self, pace: str | None, progress=None, fetch_missing: bool = True) -> None:
        self.pace = pace
        self.progress = progress
        self.fetch_missing = fetch_missing

    def list(self) -> list[music.Track]:
        want = for_pace(self.pace)
        have = {str(file_for(r)) for r in want if file_for(r).exists()}
        if self.fetch_missing:
            for r in want:
                if str(file_for(r)) not in have and fetch(r):
                    have.add(str(file_for(r)))
        folder = cache_dir()
        if not have or not folder.is_dir():
            return []
        out = []
        for t in music.LocalFolderSource(str(folder), progress=self.progress).list():
            if t.path in have and dress(t) is not None and not occasion(t.meta["licence"]):
                out.append(t)
        return out


def dress(t: music.Track) -> music.Track | None:
    """A library song with its licence record and a readable title."""
    try:
        rec = json.loads(Path(t.path).with_suffix(".json").read_text())
    except (OSError, ValueError):
        return None
    t.meta = {**t.meta, "licence": rec, "tags": rec.get("tags") or []}
    t.title = rec["title"] if rec["creator"] == "FreePD" else f"{rec['creator']} — {rec['title']}"
    return t


_WARM = {"lock": threading.Lock(), "running": False}


def warm(first: str | None = None) -> None:
    """Fetch the whole library in the background, `first`'s pace first, so a
    Make finds its songs waiting. One run at a time; fire and forget."""
    with _WARM["lock"]:
        if _WARM["running"]:
            return
        _WARM["running"] = True

    def run() -> None:
        try:
            order = [first] if first in PACES else []
            order += [p for p in PACES if p not in order]
            for p in order:
                LibrarySource(p).list()
        except Exception:  # noqa: BLE001 -- offline: the next start tries again
            pass
        finally:
            with _WARM["lock"]:
                _WARM["running"] = False

    threading.Thread(target=run, daemon=True, name="songlibrary-warm").start()


def credits() -> list[str]:
    """One line per song, as NOTICE lists them."""
    from .openverse import credit
    return [credit(r) for r in tracks()]

