"""VibeCut's song library: the list is sound, songs arrive once, Make uses them.

1. The list: every song has a licence that allows a video (CC0 or CC BY),
   a link pinned to a commit, a size to check against, a pace; no
   occasion songs, no game or film themes arranged by someone else; every
   song is credited in NOTICE.
2. A song is fetched once, checked against its size (a wrong size is not
   kept), with its licence beside it; offline is simply "not yet".
3. The songs on this computer are offered for their pace, with the credit
   line their licence asks for, and found again by id after a restart.
4. The bed pools the library with the free catalogues; either alone is
   used; the composed pack only when both are empty.

No network: the downloads are stood in for.

    python tests/test_songlibrary.py
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-lib-"))
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cutgrammar import ccmixter as ccm  # noqa: E402
from cutgrammar import openverse as ov  # noqa: E402
from cutgrammar import songlibrary as L  # noqa: E402
from web.backend import bed, musiclib  # noqa: E402

failures: list[str] = []
ROOT = Path(__file__).resolve().parent.parent


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def clicks(path: Path, bpm: float, seconds: float = 90.0) -> None:
    """A steady pulse with a tone under it, as an mp3 (ffmpeg)."""
    beat = 60.0 / bpm
    expr = f"0.6*exp(-40*mod(t\\,{beat:.6f}))*sin(2*PI*880*t)+0.2*sin(2*PI*220*t)"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc={expr}:s=44100:d={seconds}",
                    "-ac", "1", "-b:a", "96k", str(path)], check=True)


def main() -> int:
    print("the list")
    tr = L.tracks()
    ids = [r["id"] for r in tr]
    check("127 songs", len(tr) == 127, str(len(tr)))
    check("each id once", len(ids) == len(set(ids)))
    check("licences allow a video: CC0 or CC BY", all(r["license"] in ("cc0", "by") for r in tr))
    check("Tanner Helland's are CC BY 4.0, the others CC0",
          all((r["license"], r["license_version"]) == (("by", "4.0") if r["source"] == "tannerhelland" else ("cc0", "1.0"))
              for r in tr))
    check("every link is pinned to a commit",
          all(re.search(r"raw\.githubusercontent\.com/[^/]+/[^/]+/[0-9a-f]{40}/", r["url"]) for r in tr))
    check("every song has a size to check and a pace",
          all(int(r["bytes"]) > 100_000 and r["paces"] and set(r["paces"]) <= set(L.PACES) for r in tr))
    check("each pace has a few dozen", all(len(L.for_pace(p)) >= 30 for p in L.PACES),
          str({p: len(L.for_pace(p)) for p in L.PACES}))
    check("no occasion songs", not any(ov.occasion(r) for r in tr))
    covers = ("Aerith", "Eragon", "Castlevania", "Final Fantasy", "Carol of the Bells", "DragonFyre", "Tiberian")
    check("no themes arranged from someone else's game or film",
          not any(c.lower() in r["title"].lower() for r in tr for c in covers))
    notice = (ROOT / "NOTICE").read_text()
    missing = [r["title"] for r in tr if f"“{r['title']}” by {r['creator']}" not in notice]
    check("NOTICE credits every song", not missing, str(missing[:3]))
    check("Tanner Helland credited as his licence asks",
          "Music by Tanner Helland" in notice and "Creative\n  Commons Attribution 4.0" in notice.replace("Creative Commons", "Creative\n  Commons"))

    print("a song arrives once, checked")
    real_get = L._get
    rec = dict(tr[0])
    calls = []

    def fake_get(url, dest, size=int(rec["bytes"])):
        calls.append(url)
        Path(dest).write_bytes(b"\0" * size)
    L._get = fake_get
    try:
        f = L.fetch(rec)
        check("fetched into the library folder", f is not None and f.exists() and f.stat().st_size == rec["bytes"])
        check("...with its licence beside it", json.loads(f.with_suffix(".json").read_text())["license"] == rec["license"])
        L.fetch(rec)
        check("...and only once", len(calls) == 1)
        f.unlink()
        f.with_suffix(".json").unlink()
        L._get = lambda url, dest: Path(dest).write_bytes(b"\0" * 10)
        check("a wrong size is not kept", L.fetch(rec) is None and not L.file_for(rec).exists()
              and not L.file_for(rec).with_suffix(".part").exists())

        def offline(url, dest):
            raise OSError("offline")
        L._get = offline
        check("offline is 'not yet', nothing left behind", L.fetch(rec) is None and not any(L.cache_dir().glob("*.part")))
    finally:
        L._get = real_get

    print("songs on this computer are offered, credited, found again")
    tmp = Path(tempfile.mkdtemp(prefix="vibecut-libsrc-"))
    calm, fast = tmp / "calm.mp3", tmp / "fast.mp3"
    clicks(calm, 80.0)
    clicks(fast, 128.0)
    fake = [dict(tr[0], id="fpd-test-calm", title="Test Calm", paces=["calm"], bytes=calm.stat().st_size),
            dict(next(r for r in tr if r["source"] == "tannerhelland"), id="th-test-fast", title="Test Fast",
                 paces=["fast", "balanced"], bytes=fast.stat().st_size)]
    real_tracks = L.tracks
    L.tracks = lambda: [dict(r) for r in fake]
    src = {"fpd-test-calm": calm, "th-test-fast": fast}
    L._get = lambda url, dest: Path(dest).write_bytes(src[next(r["id"] for r in fake if r["url"] == url and r["id"] in src)].read_bytes())
    try:
        # the two fake records share their real songs' urls: give each its own
        fake[0]["url"] += "#calm"
        fake[1]["url"] += "#fast"
        nothing = L.LibrarySource("fast", fetch_missing=False).list()
        check("nothing offered before it has arrived (a Make never downloads)", nothing == [])
        for r in fake:
            L.fetch(r)
        check("ready counts what arrived", L.ready() == 2)
        got = {p: [t.title for t in L.LibrarySource(p, fetch_missing=False).list()] for p in L.PACES}
        check("each song offered for its pace", got == {"calm": ["Test Calm"], "balanced": ["Tanner Helland — Test Fast"],
                                                        "fast": ["Tanner Helland — Test Fast"]}, str(got))
        t = L.LibrarySource("fast", fetch_missing=False).list()[0]
        check("measured like any track (a steady 128)", t.bpm is not None and abs(t.bpm - 128) < 2, str(t.bpm))
        line = ov.credit(t.meta["licence"])
        check("the credit line names him and the licence", "Tanner Helland" in line and "CC BY 4.0" in line, line)
        musiclib._MISSING.clear()
        musiclib.STATE["tracks"] = []
        again = musiclib.find(t.id)
        check("found again by id after a restart", again is not None and again.title == t.title)

        print("the bed pools the library with the catalogues")
        real_online, real_fallback = bed.online, bed.fallback
        try:
            bed.online = lambda pace, progress=None, found=None: []
            pool, where = bed.candidates("fast", None)
            check("catalogues empty: the library alone", where == bed.LIBRARY and [x.title for x in pool] == [t.title], where)
            other = t.__class__(path="/ov/x.mp3", duration=200, bpm=120, energy=t.energy, title="x")
            bed.online = lambda pace, progress=None, found=None: [other]
            pool, where = bed.candidates("fast", None)
            check("both: pooled", where == bed.BOTH and {x.title for x in pool} == {"x", t.title}, where)
            L.tracks = lambda: []
            pool, where = bed.candidates("fast", None)
            check("catalogues alone, as before", where == bed.ONLINE and [x.title for x in pool] == ["x"], where)
            bed.online = lambda pace, progress=None, found=None: []
            bed.fallback = lambda pace, progress=None: ["pack"]
            pool, where = bed.candidates("fast", None)
            check("neither: the composed pack", where == bed.PACK and pool == ["pack"], where)
            pool, where = bed.candidates("fast", [other])
            check("the creator's own folder still comes first", where == "your music folder")
        finally:
            bed.online, bed.fallback = real_online, real_fallback
    finally:
        L.tracks = real_tracks
        L._get = real_get
    _ = ccm   # imported so a broken catalogue import fails here too

    print()
    print("all checks passed" if not failures else f"{len(failures)} failed: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
