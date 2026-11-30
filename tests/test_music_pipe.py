"""The free music pipe delivers (2026-10-26, the user: "right now there is
no music"): four things, no network touched.

1. ccMixter as a second catalogue: only CC BY / BY-SA finished tracks of a
   usable length get through, instrumentals first, occasion songs out; a
   search is cached, a failed one is never cached as "no songs"; the bed
   pools both catalogues and a catalogue that fails contributes nothing.
2. Prefetch covers every pace, the shoot's first.
3. The song pack renders on first run, in the background, all 24.
4. A song dropped in from YouTube's Audio Library: kept with its licence,
   under the video as one undoable turn, found again after a restart; on
   the standard licence the Share box's buttons say YouTube only, on
   Creative Commons the credit line is written.

    python tests/test_music_pipe.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import wave
from pathlib import Path

import numpy as np

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-pipe-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TMP = Path(os.environ["VIBECUT_CACHE"]) / "fixtures"
TMP.mkdir(parents=True, exist_ok=True)
failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def row(uid: int, name: str, lic_url: str | None, systags: str, ccud: str, ps: str, usertags: str = "happy,guitar",
        nsfw: bool = False) -> dict:
    r = {"upload_id": uid, "upload_name": name, "user_name": "someone",
         "upload_extra": {"usertags": usertags, "ccud": ccud, "systags": systags, "nsfw": nsfw, "bpm": 120},
         "license_name": "Attribution (3.0)", "file_page_url": f"https://ccmixter.org/files/someone/{uid}",
         "files": [{"file_format_info": {"media-type": "audio", "ps": ps}, "download_url": f"https://ccmixter.org/content/someone/{uid}.mp3"}]}
    if lic_url:
        r["license_url"] = lic_url
    return r


def track(path: Path, seconds: float, bpm: float, sr: int = 16000) -> Path:
    t = np.arange(int(seconds * sr)) / sr
    x = 0.05 * np.sin(2 * np.pi * 220 * t)
    x[t >= seconds / 3] *= 6
    for b in np.arange(0, seconds, 60.0 / bpm):
        i = int(b * sr)
        x[i:i + 40] += 0.5
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return path


def main() -> int:
    from cutgrammar import ccmixter as ccm, music as mu, songpack as sp
    from web.backend import bed, share, ytlib

    print("ccMixter: what gets through")
    rows = [row(1, "Open Road", "http://creativecommons.org/licenses/by/3.0/", "attribution,audio,mp3", "media,remix", "3:10"),
            row(2, "Night Bus", "http://creativecommons.org/licenses/by-nc/3.0/", "noncommercial,audio", "media", "3:10"),
            row(3, "Loop", "http://creativecommons.org/licenses/by/3.0/", "attribution,audio", "sample,remix", "3:10"),
            row(4, "Blink", "http://creativecommons.org/licenses/by/3.0/", "attribution,audio", "media", "0:20"),
            row(5, "Happy Birthday Jam", "http://creativecommons.org/licenses/by/3.0/", "attribution,audio", "media", "2:30"),
            row(6, "Quiet Hill", None, "attribution,sharealike,audio,mp3", "media", "2:40", "calm,instrumental,piano"),
            row(7, "Late", "http://creativecommons.org/licenses/by/3.0/", "attribution,audio", "media", "2:00", nsfw=True),
            row(8, "Sung", "http://creativecommons.org/licenses/by/3.0/", "attribution,audio", "media", "2:00", "pop,vocals,male_vocals")]
    got = ccm.parse(rows)
    ids = [r["id"] for r in got]
    check("CC BY and BY-SA finished tracks of a usable length; NC, samples, short, occasion and nsfw out",
          set(ids) == {"ccm1", "ccm6", "ccm8"}, str(ids))
    check("the licence from the link, else from the site's tags", {r["id"]: r["license"] for r in got} == {"ccm1": "by", "ccm6": "by-sa", "ccm8": "by"},
          str({r["id"]: r["license"] for r in got}))
    check("a track with words goes after the instrumentals", ids[-1] == "ccm8", str(ids))
    rec = next(r for r in got if r["id"] == "ccm1")
    from cutgrammar import openverse as ov
    c = ov.credit(rec)
    check("the credit line names the work, the maker, the licence and the page",
          "“Open Road” by someone (CC BY 3.0)" in c and "ccmixter.org/files" in c, c)
    check("length read from m:ss", rec["duration"] == 190.0, str(rec["duration"]))

    print("ccMixter: a search is cached, a failed one never as empty")
    calls = {"n": 0}

    def boom(params, timeout=20.0):
        calls["n"] += 1
        raise OSError("offline")
    real_get = ccm._get
    ccm._get = boom
    check("offline, nothing cached: an empty answer, no file written", ccm.search("upbeat") == [] and not list((ccm.cache_dir() / "search").glob("*.json")))
    ccm._get = lambda params, timeout=20.0: rows
    first = ccm.search("upbeat")
    ccm._get = boom
    check("an answer is cached and used while offline", [r["id"] for r in first] == ids and [r["id"] for r in ccm.search("upbeat")] == ids)
    ccm._get = real_get

    print("the bed pools both catalogues")
    a = mu.Track(path="/ov/a.mp3", duration=200, bpm=100, energy=np.linspace(0, 1, 200, dtype=np.float32), title="a")
    b = mu.Track(path="/ccm/b.mp3", duration=200, bpm=100, energy=np.linspace(0, 1, 200, dtype=np.float32), title="b")
    real_ov, real_cc = ov.OpenverseSource.list, ccm.CcmixterSource.list
    ov.OpenverseSource.list = lambda self: [a]
    ccm.CcmixterSource.list = lambda self: [b, b]
    pool = bed.online("balanced")
    check("both catalogues, each track once", [t.path for t in pool] == ["/ov/a.mp3", "/ccm/b.mp3"], str([t.path for t in pool]))

    def raise_(self):
        raise OSError("blocked")
    ov.OpenverseSource.list = raise_
    check("one catalogue failing leaves the other's tracks", [t.path for t in bed.online("fast")] == ["/ccm/b.mp3"])
    pool, src = bed.candidates("fast", None)
    check("…and the pack is not touched while one answers", src == bed.ONLINE and pool[0].path == "/ccm/b.mp3", src)

    print("prefetch covers every pace, the shoot's first")
    seen: list[str] = []
    real_online = bed.online
    bed.online = lambda pace, progress=None: seen.append(pace) or []
    bed.prefetch("calm")
    for _ in range(100):
        if not bed.warming():
            break
        time.sleep(0.05)
    check("calm first, then the other two, one thread", seen == ["calm", "fast", "balanced"], str(seen))
    bed.online = real_online
    ov.OpenverseSource.list, ccm.CcmixterSource.list = real_ov, real_cc

    print("the song pack renders on first run")
    sp.LENGTH_S = 12.0      # short renders here; the app renders the full length
    check("nothing rendered yet", sp.ready() == 0, str(sp.ready()))
    t0 = time.time()
    sp.warm()
    sp.warm()     # a second call while one runs returns at once
    for _ in range(1200):
        if not sp._WARM["running"] and sp.ready() == len(sp.SONGS):
            break
        time.sleep(0.1)
    check("all 24 songs rendered in the background, their features cached",
          sp.ready() == len(sp.SONGS) and all((sp.cache_dir() / p / mu.LocalFolderSource.CACHE_NAME).exists() for p in sp.PACES),
          f"{sp.ready()} in {time.time() - t0:.1f}s")
    pack = sp.PackSource("calm").list()
    check("the bed's fallback reads them without rendering again", len(pack) == 8, str(len(pack)))   # 12 s renders: no tempo read on some

    print("YouTube's Audio Library: a dropped song")
    check("the library names its files Title - Artist", ytlib.parse_name("Sunny Days - Jason Farnham.mp3") == ("Sunny Days", "Jason Farnham")
          and ytlib.parse_name("loop.wav") == ("loop", ""))
    std = ytlib.record("Sunny Days", "Jason Farnham", "standard", "abc")
    cc = ytlib.record("Sunny Days", "Jason Farnham", "cc-by", "abd")
    check("standard = YouTube only, no credit; CC BY = a credit line, anywhere",
          ytlib.yt_only(std) and ytlib.credit(std) is None and not ytlib.yt_only(cc)
          and "Creative Commons Attribution 4.0" in (ytlib.credit(cc) or "") and "Jason Farnham" in (ytlib.credit(cc) or ""),
          str(ytlib.credit(cc)))
    try:
        ytlib.record("x", "y", "cc0", "z")
        check("an unknown licence is refused", False)
    except ValueError:
        check("an unknown licence is refused", True)
    plats = share.youtube_only(share.targets(1080, 1920, 30.0))
    check("the Share box: YouTube stays, TikTok and Instagram say YouTube only",
          next(p for p in plats if p["id"] == "youtube")["ok"] and all(not p["ok"] and "YouTube only" in p["why"] for p in plats if p["id"] != "youtube"),
          json.dumps([(p["id"], p["ok"]) for p in plats]))

    api()
    print()
    print("all passed" if not failures else f"{len(failures)} failed: {failures}")
    return 1 if failures else 0


def api() -> None:
    print("through the API")
    from fastapi.testclient import TestClient
    from tests.test_projects import clip, wait
    from web.backend import app as backend, bed, musiclib, ytlib

    cols = ["0xff8a1e", "0x1ec8ff", "0x8aff1e", "0xff1e8a"]
    clips_ = [clip(TMP / f"mp-{i}.mp4", 7 + i % 2, cols[i], "0x202830", "'120+30*t'", f"2026-09-20T{8 + 2 * i:02d}:00:00")
              for i in range(4)]
    long = track(TMP / "Open Fields - Someone.wav", 90.0, 120.0)
    short = track(TMP / "Blink - Someone.wav", 8.0, 120.0)
    real_bed = bed.candidates
    bed.candidates = lambda pace, own, progress=None: ([], "nothing")
    try:
        with TestClient(backend.app) as c:
            c.post("/api/projects", json={"name": "Library day"})
            wait(c, c.post("/api/import", json={"paths": clips_}).json())
            c.post("/api/project/brief", json={"message": "a day out", "style": {"length": "short"}, "said": "short"})
            c.post("/api/cut/approve", json={})
            c.post("/api/chat", json={"message": "a day out", "style": {"length": "short", "pace": "quick", "opening": "hook"}})
            s = c.post("/api/ops", json={"ops": [{"op": "choose_option", "option": "time"}], "label": "pick"}).json()
            check("a story with no music", s["board"] and not s.get("music"), str(s.get("music")))
            n_turns = len(s["turns"])

            def drop(path: Path, licence: str, title: str = "", creator: str = ""):
                return c.post("/api/music/library", content=path.read_bytes(),
                              headers={"x-relpath": path.name, "x-title": title, "x-creator": creator, "x-licence": licence})

            r = drop(long, "standard")
            check("a standard-licence song lands as one turn", r.status_code == 200, r.text[:200])
            s = r.json()
            m = s["music"]
            check("under the video, named from the file, YouTube only, no credit",
                  m and m["title"] == "Someone — Open Fields" and m["yt_only"] and m["credit"] is None
                  and backend.SESSION.board["music"]["track"] == m["id"] and len(s["turns"]) == n_turns + 1
                  and s["turns"][-1]["text"] == backend.SONG_TEXT + m["title"], json.dumps({k: m.get(k) for k in ("title", "yt_only", "credit")}))
            check("the cuts went onto its beat", s["timeline"].get("grid") and abs(s["timeline"]["grid"]["bpm"] - 120) < 1,
                  str(s["timeline"].get("grid")))
            check("the reply says what the licence means", "YouTube only" in s["turns"][-1]["reply"], s["turns"][-1]["reply"])
            o = c.get("/api/music/options").json()
            check("the Music panel: this song first and playing, the library counted",
                  o["songs"] and o["songs"][0]["in_use"] and o["library"]["tracks"] == 1, json.dumps(o.get("library")))
            kept = [f for f in ytlib.cache_dir().iterdir() if f.suffix == ".wav"]
            check("the file is kept under the cache with its licence sidecar", len(kept) == 1 and kept[0].with_suffix(".json").exists()
                  and json.loads(kept[0].with_suffix(".json").read_text())["yt_only"])
            tid = m["id"]
            musiclib.STATE["tracks"] = [t for t in musiclib.STATE["tracks"] if t.id != tid]
            musiclib._MISSING.discard(tid)
            again = musiclib.find(tid)
            check("found again after a restart, dressed", again is not None and again.title == "Someone — Open Fields"
                  and (again.meta.get("licence") or {}).get("source") == ytlib.SOURCE)
            ev = backend.PROJECT["p"].events[-1]
            check("a song_swap event says it came from the library", ev["kind"] == "song_swap" and ev.get("how") == "library" and ev["licence"] == "standard")

            r = drop(short, "cc-by", "Blink", "Someone Else")
            s = r.json()
            m2 = s["music"]
            check("a Creative Commons song: the credit line written, the title as typed",
                  r.status_code == 200 and m2["title"] == "Someone Else — Blink" and not m2["yt_only"]
                  and "Creative Commons Attribution 4.0" in (m2["credit"] or "") and "Someone Else" in m2["credit"], json.dumps(m2))
            check("too short for the video: under it from its start, the cuts where they were",
                  backend.SESSION.board["music"]["in"] == 0.0 and "shorter than the video" in s["turns"][-1]["reply"], s["turns"][-1]["reply"])
            s = c.post(f"/api/turns/{s['turns'][-1]['id']}/toggle", json={}).json()
            check("Undo brings the first song back", s["music"] and s["music"]["id"] == tid)

            r = c.post("/api/music/library", content=b"", headers={"x-relpath": "x.mp3", "x-licence": "standard"})
            check("an empty file is refused", r.status_code == 400, r.text[:100])
            r = c.post("/api/music/library", content=b"abc", headers={"x-relpath": "x.txt", "x-licence": "standard"})
            check("not a song file: refused", r.status_code == 400, r.text[:100])
    finally:
        bed.candidates = real_bed


if __name__ == "__main__":
    sys.exit(main())
