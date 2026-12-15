"""What a reference is, and whether it may be analysed.

A reference is a public YouTube video (analysed by its URL, never
downloaded), or a local file someone with the rights handed over. An
Instagram Reel is only ever the second kind: there is no public-URL
analysis for it, so a Reel link alone is recorded as "needs an authorized
file" and nothing is fetched.

The provenance manifest (`manifest.json` in the research folder, and the
founder-provided part in `library/manifest.json`) keeps, per reference:
where it came from, who supplied it, on what basis it may be analysed,
what was done to it and when, and what its analysis may be used for.
"""

from __future__ import annotations

import hashlib
import re
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import config

YT_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}

# What an analysis of each kind of source may be used for. Never the
# source's own pictures, sound, words or sequence: only general technique.
USE = {
    "youtube_public": "General editing technique only, from analysis of the public URL. No copy of the video is "
                      "made or kept. Not for model training. Never reproduce its sequence, words, music or graphics.",
    "local_authorized": "As the rights holder allowed (see `rights`). General editing technique only unless they "
                        "said otherwise. The file stays where it is; it is never committed or redistributed.",
}


def youtube_id(url: str) -> str | None:
    """The video id in a YouTube link (watch, youtu.be, shorts, embed, live), else None."""
    u = urlparse(url.strip() if "://" in url else "https://" + url.strip())
    host = u.netloc.lower().removeprefix("www.").removeprefix("m.")
    vid = None
    if host == "youtu.be":
        vid = u.path.strip("/").split("/")[0]
    elif host in ("youtube.com", "music.youtube.com", "youtube-nocookie.com"):
        parts = [p for p in u.path.split("/") if p]
        if parts[:1] == ["watch"]:
            vid = (parse_qs(u.query).get("v") or [""])[0]
        elif len(parts) >= 2 and parts[0] in ("shorts", "embed", "live", "v"):
            vid = parts[1]
    return vid if vid and YT_ID.match(vid) else None


def is_short_link(url: str) -> bool:
    return "/shorts/" in url


def reference(source: str, supplied_by: str = "user", rights: str = "", category: str | None = None) -> dict:
    """A reference record from a link or a path. `ok` False carries the reason in `unavailable`."""
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    base = {"supplied_by": supplied_by, "added_at": now, "category": category, "analyses": [], "unavailable": None}
    vid = youtube_id(source)
    if vid:
        return {**base, "id": "yt:" + vid, "kind": "youtube_public", "video_id": vid,
                "url": "https://www.youtube.com/watch?v=" + vid, "short_form": is_short_link(source) or None,
                "basis": "public YouTube URL, analysed in place", "use": USE["youtube_public"], "ok": True}
    low = source.lower()
    if "instagram.com" in low or "tiktok.com" in low:
        rid = "link:" + hashlib.sha256(source.encode()).hexdigest()[:12]
        return {**base, "id": rid, "kind": "link_unsupported", "url": source, "ok": False,
                "unavailable": "no permitted way to analyse this link; supply the creator's own file with their "
                               "permission (local reference) or media through an authorized API"}
    p = Path(source).expanduser()
    if p.suffix.lower() in VIDEO_EXT:
        if not p.is_file():
            return {**base, "id": "file:" + p.name, "kind": "local_authorized", "path": str(p), "ok": False,
                    "unavailable": "file not found"}
        if not rights.strip():
            return {**base, "id": "file:" + p.name, "kind": "local_authorized", "path": str(p), "ok": False,
                    "unavailable": "no rights statement: say who allowed this file to be analysed, and for what"}
        return {**base, "id": "file:" + _digest(p), "kind": "local_authorized", "path": str(p), "rights": rights,
                "basis": "local file supplied with a rights statement", "use": USE["local_authorized"], "ok": True}
    return {**base, "id": "unknown:" + hashlib.sha256(source.encode()).hexdigest()[:12], "kind": "unknown",
            "url": source, "ok": False, "unavailable": "not a YouTube link or a video file"}


def _digest(p: Path) -> str:
    """Identity of a local file without reading all of it: size and its first and last megabyte."""
    h = hashlib.sha256()
    size = p.stat().st_size
    with p.open("rb") as f:
        h.update(f.read(1 << 20))
        if size > (2 << 20):
            f.seek(size - (1 << 20))
            h.update(f.read(1 << 20))
    h.update(str(size).encode())
    return h.hexdigest()[:16]


class Manifest:
    """Every reference the engine has been shown, studied or refused, with why."""

    def __init__(self, path: Path | None = None, cfg: dict | None = None):
        self.path = path or config.data_dir(cfg) / "manifest.json"
        self.refs: dict[str, dict] = config.read_json(self.path, {"references": {}})["references"]

    def add(self, ref: dict) -> dict:
        """Add once: a reference already known keeps its record (and its analyses)."""
        if ref["id"] in self.refs:
            return self.refs[ref["id"]]
        self.refs[ref["id"]] = ref
        return ref

    def studied(self, rid: str) -> bool:
        return any(a.get("ok") for a in self.refs.get(rid, {}).get("analyses", []))

    def note(self, rid: str, **what) -> None:
        """One line of what was done to a reference (an analysis, a failure, a refresh)."""
        what.setdefault("at", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        self.refs[rid].setdefault("analyses", []).append(what)
        if not what.get("ok") and what.get("reason"):
            self.refs[rid]["unavailable"] = what["reason"]
        elif what.get("ok"):
            self.refs[rid]["unavailable"] = None

    def save(self) -> None:
        config.write_json(self.path, {"references": self.refs})
