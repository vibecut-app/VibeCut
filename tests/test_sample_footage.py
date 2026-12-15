"""The sample footage: the manifest's rules, and the build that turns an
open-licence original into a clip VibeCut reads.

Each rule is shown to discriminate: the same set passes as written and fails
with exactly one thing wrong. The build is checked on a clip made here (no
network): refused when its sha256 differs, cut to its seconds, readable as
.mp4 with sound and its time of day.

    .venv/bin/python tests/test_sample_footage.py
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "samples"))
sys.path.insert(0, str(REPO))
os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vc-footage-test-"))   # before the backend is imported

import footage  # noqa: E402

FAILS: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("ok   " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


GOOD = {
    "id": "t", "name": "T", "files": [{
        "name": "01-a.mp4", "source": "https://commons.wikimedia.org/wiki/File:A.webm",
        "origin_url": "https://upload.wikimedia.org/a.webm", "origin_sha256": "0" * 64, "creator": "Someone",
        "licence": "CC-BY-4.0", "licence_url": "https://creativecommons.org/licenses/by/4.0", "credit": "Someone",
        "permitted": "any use with credit", "attribution_required": True, "downloaded": "2026-12-14",
        "width": 1080, "height": 1920, "duration": 9.0, "orientation": "portrait", "approved": True, "trim": [1.0, 3.0],
    }],
}


def broken(**change) -> list[str]:
    s = copy.deepcopy(GOOD)
    for k, v in change.items():
        if v is None:
            s["files"][0].pop(k, None)
        else:
            s["files"][0][k] = v
    return footage.problems(s)


def rules() -> None:
    check("a complete clip under CC BY with its credit passes", footage.problems(GOOD) == [])
    check("share-alike is refused", any("licence" in p for p in broken(licence="CC-BY-SA-4.0")))
    check("a stock site's own licence is refused", any("licence" in p for p in broken(licence="Pexels License")))
    check("CC BY without a credit is refused", any("credit" in p for p in broken(credit=None)))
    check("CC0 needs no credit", broken(licence="CC0-1.0", credit=None) == [])
    check("no source page is refused", any("source" in p for p in broken(source=None)))
    check("no recorded hash is refused", any("origin_sha256" in p for p in broken(origin_sha256=None)))
    check("an unapproved clip is refused", any("approved" in p for p in broken(approved=False)))
    check("a backwards trim is refused", any("trim" in p for p in broken(trim=[3.0, 1.0])))
    check("a path instead of a file name is refused", any("plain" in p for p in broken(name="../x.mp4")))
    check("a CC BY clip is credited by name with its page",
          any("Someone" in line and "File:A.webm" in line for line in footage.credits(GOOD)))


def the_manifest() -> None:
    if not footage.MANIFEST.exists():
        check("samples/manifest.json exists", False)
        return
    data = footage.manifest()
    sets = data.get("sets") or []
    check("the manifest lists at least one set", len(sets) >= 1)
    check("day-in-my-life comes first", bool(sets) and sets[0].get("id") == "day-in-my-life")
    for s in sets:
        p = footage.problems(s)
        check(f"{s.get('id')}: every clip may ship", p == [], "; ".join(p[:3]))
        hashes = [f.get("origin_sha256") for f in s.get("files") or []]
        check(f"{s.get('id')}: no original is used twice", len(hashes) == len(set(hashes)))
        times = [f.get("filmed") for f in s.get("files") or []]
        check(f"{s.get('id')}: clips carry their time of day, in order", all(times) and times == sorted(times))
        # what the app's own loader (sample.py, the activation branch) asks of a set
        ok = all(f.get("source") and f.get("licence") in ("CC0-1.0", "Public domain", "CC-BY-4.0", "CC-BY-3.0", "CC-BY-2.0", "Team-owned")
                 and (f.get("credit") or not f["licence"].startswith("CC-BY")) for f in s.get("files") or [])
        check(f"{s.get('id')}: readable by sample.py's rules", ok)
        try:
            from web.backend import sample
            got = sample.problems(s)
            check(f"{s.get('id')}: sample.problems() agrees", got == [], "; ".join(got[:3]))
            short, full = sample.credits(s), sample.full_credits(s)
            names = {f["creator"] for f in s["files"]}
            check(f"{s.get('id')}: Home's credit names every creator once, briefly",
                  names <= set(short) and len(" · ".join(short)) < 320, str(len(" · ".join(short))))
            check(f"{s.get('id')}: the full credits give every CC BY clip its title, licence and page",
                  all(any(f["credit"] in line and f["licence"] in line and f["source"] in line for line in full)
                      for f in s["files"] if f["attribution_required"]))
        except ImportError:
            pass


def the_build() -> None:
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        os.environ["VIBECUT_SAMPLE_DIR"] = str(td / "out")
        src = td / "orig.mkv"       # stands in for a Commons original: not .mp4, no sound, odd size
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=2561x1441:r=30:d=6",
                        "-c:v", "mpeg4", "-q:v", "5", str(src)], check=True)
        f = {**GOOD["files"][0], "origin_url": src.as_uri(), "origin_sha256": footage.sha256(src),
             "filmed": "2026-09-14T08:10:00-04:00"}
        s = {"id": "t", "name": "T", "files": [f]}
        got = footage.build(s, say=lambda *_: None)
        out = td / "out" / "t" / "01-a.mp4"
        check("the clip is built", got["made"] == 1 and out.is_file())
        probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(out)],
                                          capture_output=True, text=True, check=True).stdout)
        v = next(x for x in probe["streams"] if x["codec_type"] == "video")
        a = [x for x in probe["streams"] if x["codec_type"] == "audio"]
        dur = float(probe["format"]["duration"])
        check("cut to the two seconds asked for", abs(dur - 2.0) < 0.15, f"{dur}")
        check("H.264, at most 1920 on its long side, even sizes",
              v["codec_name"] == "h264" and max(v["width"], v["height"]) == 1920 and v["width"] % 2 == 0 and v["height"] % 2 == 0,
              f"{v['width']}x{v['height']}")
        check("a silent original still gets a sound track", len(a) == 1)
        tags = probe["format"].get("tags") or {}
        check("it carries its time of day, with its zone",
              tags.get("com.apple.quicktime.creationdate") == "2026-09-14T08:10:00-0400" and "T12:10:00" in tags.get("creation_time", ""),
              str(tags))
        from cutgrammar import media
        check("VibeCut reads it as 8:10 in the morning", "T08:10" in (media.load_index(str(out), audio=True).capture_time or ""))
        local = json.loads(footage.write_local({"sets": [copy.deepcopy(s)]}).read_text())
        check("the manifest beside the files records the built file's sha256",
              local["sets"][0]["files"][0].get("sha256") == footage.sha256(out))
        again = footage.build(s, say=lambda *_: None)
        check("a second build keeps what is there", again["made"] == 0 and again["kept"] == 1)
        # control: the same clip with a different recorded hash is refused and nothing is kept
        out.unlink()
        bad = {"id": "t", "name": "T", "files": [{**f, "origin_sha256": "f" * 64}]}
        try:
            footage.build(bad, say=lambda *_: None)
            refused = False
        except SystemExit:
            refused = True
        check("a download that isn't the recorded file is refused", refused and not out.exists())


if __name__ == "__main__":
    rules()
    the_manifest()
    the_build()
    print(f"\n{len(FAILS)} failed" if FAILS else "\nall passed")
    sys.exit(1 if FAILS else 0)
