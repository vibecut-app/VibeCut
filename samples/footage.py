"""Sample footage: from the manifest to files the app can read.

`samples/manifest.json` lists every clip of every sample set with where it
came from, who made it, its licence and the sha256 of the file as it was
downloaded. No footage is in the repo. This script turns the manifest into
the set's folder on the machine that serves the app:

    python samples/footage.py check            # the manifest against the rules below; downloads nothing
    python samples/footage.py build [SET …]    # download, verify, cut and convert each clip
    python samples/footage.py credits          # the credit lines the licences ask for
    python samples/footage.py sheet [SET …]    # a contact sheet of each built set

Then `python -m web.backend.sample prepare` (sample.py) indexes the set and
makes its first cut with the real pipeline.

Why a build step and not a plain download: the open sources (Wikimedia
Commons) serve WebM / Ogg, and VibeCut reads .mp4 / .mov. So each original
is fetched from its recorded link, checked against its recorded sha256
(a file that differs is refused: nothing is shown on trust), then cut to
the seconds the set uses and written as H.264 .mp4, at most 1920 on its
long side, carrying the time of day the manifest gives it (`filmed`), so the
shoot reads as one day in order. Converting a CC0 / CC BY clip is allowed by
those licences; the credit lines stay with the set (`credits`).

Where the files go: `$VIBECUT_SAMPLE_DIR/<set>/`, else
`$VIBECUT_CACHE/samples/<set>/` (the folder sample.py reads). Originals are
kept beside them in `_orig/` so a rebuild downloads nothing.

Standard library + ffmpeg only.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "manifest.json"
# A clip ships only under a licence that plainly allows handing the raw file on,
# commercially, changed or not. Share-alike, non-commercial, no-derivatives and
# the stock sites' own licences (no standalone redistribution) are out.
ALLOWED = ("CC0-1.0", "Public domain", "CC-BY-4.0", "CC-BY-3.0", "CC-BY-2.0", "Team-owned")
NEEDS_CREDIT = ("CC-BY-4.0", "CC-BY-3.0", "CC-BY-2.0")
LONG_SIDE = 1920
UA = "VibeCut-sample-fetch/1.0"
REQUIRED = ("name", "source", "origin_url", "origin_sha256", "creator", "licence", "licence_url",
            "permitted", "attribution_required", "downloaded", "width", "height", "duration",
            "orientation", "approved")


def root() -> Path:
    cache = Path(os.environ.get("VIBECUT_CACHE", "~/.cache/vibecut")).expanduser()
    return Path(os.environ.get("VIBECUT_SAMPLE_DIR") or (cache / "samples")).expanduser()


def manifest(path: Path = MANIFEST) -> dict:
    return json.loads(path.read_text())


def problems(s: dict) -> list[str]:
    """Why a set may not ship as written."""
    out = []
    if not s.get("id") or not s.get("name"):
        out.append("the set needs an id and a name")
    files = s.get("files") or []
    if not files:
        out.append("the set lists no files")
    seen = set()
    for f in files:
        n = f.get("name") or "?"
        if os.path.basename(n) != n or Path(n).suffix.lower() != ".mp4":
            out.append(f"{n}: the built file must be a plain .mp4 name")
        if n in seen:
            out.append(f"{n}: listed twice")
        seen.add(n)
        for k in REQUIRED:
            if f.get(k) in (None, ""):
                out.append(f"{n}: `{k}` isn't written down")
        if f.get("licence") not in ALLOWED:
            out.append(f"{n}: licence {f.get('licence')!r} doesn't clearly allow shipping the clip")
        if f.get("licence") in NEEDS_CREDIT and not f.get("credit"):
            out.append(f"{n}: its licence asks for a credit and none is written")
        if f.get("approved") is not True:
            out.append(f"{n}: not approved for the beta (leave it out of the set)")
        t = f.get("trim")
        if t is not None and not (isinstance(t, list) and len(t) == 2 and 0 <= t[0] < t[1]):
            out.append(f"{n}: trim must be [in, out] seconds")
    return out


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def credits(s: dict) -> list[str]:
    """One line per clip that asks for one, and a line naming the rest."""
    out = []
    for f in s.get("files") or []:
        if f.get("licence") in NEEDS_CREDIT:
            out.append(f"{f['credit']} ({f['licence']}, {f['source']})")
    free = sorted({f["creator"] for f in s.get("files") or [] if f.get("licence") not in NEEDS_CREDIT and f.get("creator")})
    if free:
        out.append("Public-domain / CC0 clips by " + ", ".join(free) + ", via Wikimedia Commons.")
    return out


def _download(url: str, dest: Path) -> None:
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=180) as r, open(tmp, "wb") as fh:
        shutil.copyfileobj(r, fh)
    os.replace(tmp, dest)


def _has_audio(path: Path) -> bool:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return bool(r.stdout.strip())


def convert(src: Path, dest: Path, f: dict) -> None:
    """The seconds the set uses, as H.264 .mp4 VibeCut reads, stamped with its time of day."""
    cmd = ["ffmpeg", "-v", "error", "-y"]
    t = f.get("trim")
    if t:
        cmd += ["-ss", f"{t[0]:.3f}", "-to", f"{t[1]:.3f}"]
    cmd += ["-i", str(src)]
    audio = _has_audio(src)
    if not audio:
        # a clip filmed without sound still gets a (silent) track: every reader downstream expects one
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest"]
    scale = (f"scale='if(gt(iw,ih),min({LONG_SIDE},iw),-2)':'if(gt(iw,ih),-2,min({LONG_SIDE},ih))',"
             "scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p")
    cmd += ["-map", "0:v:0", "-map", "0:a:0" if audio else "1:a:0", "-vf", scale,
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart+use_metadata_tags"]
    if f.get("filmed"):
        # as a phone writes it: the generic time in UTC, and Apple's own with its zone, which
        # is the one VibeCut reads the hour of the day from (media.capture_time)
        when = datetime.fromisoformat(f["filmed"])
        cmd += ["-metadata", "creation_time=" + when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000000Z"),
                "-metadata", "com.apple.quicktime.creationdate=" + when.strftime("%Y-%m-%dT%H:%M:%S%z")]
    if f.get("location"):
        # ISO 6709, e.g. "+40.7308-073.9973/": only where the clip really was filmed there
        cmd += ["-metadata", f"location={f['location']}", "-metadata", f"com.apple.quicktime.location.ISO6709={f['location']}"]
    tmp = dest.with_name(dest.stem + ".part.mp4")
    subprocess.run(cmd + [str(tmp)], check=True)
    os.replace(tmp, dest)


def build(s: dict, say=print, force: bool = False) -> dict:
    bad = problems(s)
    if bad:
        raise SystemExit(f"{s.get('id')}: not built:\n  " + "\n  ".join(bad))
    d = root() / s["id"]
    orig = d / "_orig"
    orig.mkdir(parents=True, exist_ok=True)
    made = kept = 0
    for f in s["files"]:
        dest = d / f["name"]
        if dest.is_file() and not force:
            kept += 1
            continue
        src = orig / (Path(f["name"]).stem + Path(f["origin_url"].split("?")[0]).suffix.lower())
        if not src.is_file():
            say(f"  {f['name']} ← {f['origin_url']}")
            _download(f["origin_url"], src)
        if sha256(src) != f["origin_sha256"]:
            src.unlink()
            raise SystemExit(f"{f['name']}: the download isn't the file the manifest recorded (sha256 differs); nothing was kept")
        convert(src, dest, f)
        made += 1
    write_local()
    return {"set": s["id"], "folder": str(d), "made": made, "kept": kept}


def write_local(data: dict | None = None) -> Path:
    """The manifest beside the files, as sample.py reads it first: every built
    clip with the sha256 of the file that is really there (an encode isn't
    byte-identical from one ffmpeg to the next, so the repo's copy can't carry it)."""
    data = data if data is not None else (manifest() if MANIFEST.exists() else {"sets": []})
    for s in data.get("sets") or []:
        for f in s.get("files") or []:
            p = root() / s["id"] / f["name"]
            if p.is_file():
                f["sha256"] = sha256(p)
    out = root() / "manifest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1))
    return out


def sheet(s: dict) -> Path:
    """Three frames of every built clip, in the set's order, one row a clip."""
    d = root() / s["id"]
    rows = []
    tmp = d / "_sheet"
    tmp.mkdir(parents=True, exist_ok=True)
    for i, f in enumerate(s["files"]):
        p = d / f["name"]
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                   capture_output=True, text=True, check=True).stdout.strip())
        row = tmp / f"row{i:02d}.jpg"
        ins: list[str] = []
        for k in (0.1, 0.5, 0.9):
            ins += ["-ss", f"{dur * k:.2f}", "-i", str(p)]
        vf = ";".join(f"[{j}:v]scale=240:240:force_original_aspect_ratio=decrease,pad=240:240:(ow-iw)/2:(oh-ih)/2[v{j}]" for j in range(3))
        subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", vf + ";[v0][v1][v2]hstack=3", "-frames:v", "1", str(row)], check=True)
        rows.append(row)
    out = d / "contact_sheet.jpg"
    cols = 2 if len(rows) > 8 else 1
    per = -(-len(rows) // cols)
    ins = [x for r in rows for x in ("-i", str(r))]
    stacks = []
    for c in range(cols):
        part = list(range(c * per, min(len(rows), (c + 1) * per)))
        pad = per - len(part)
        lab = "".join(f"[{j}:v]" for j in part)
        stacks.append(f"{lab}vstack={len(part)}" + (f",pad=iw:ih+{pad * 240}" if pad else "") + f"[c{c}]" if len(part) > 1
                      else f"[{part[0]}:v]pad=iw:ih+{pad * 240}[c{c}]")
    fc = ";".join(stacks) + (";[c0][c1]hstack=2" if cols == 2 else ";[c0]null")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", fc, "-frames:v", "1", str(out)], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    what = args.pop(0) if args else "check"
    sets = [s for s in manifest().get("sets") or [] if not args or s.get("id") in args]
    if what == "check":
        bad = 0
        for s in sets:
            p = problems(s)
            bad += len(p)
            secs = sum((f["trim"][1] - f["trim"][0]) if f.get("trim") else f.get("duration", 0) for f in s.get("files") or [])
            print(f"{s.get('id')}: {len(s.get('files') or [])} clips, {secs:.0f} s" + ("" if not p else "\n  " + "\n  ".join(p)))
        return 1 if bad else 0
    if what == "build":
        for s in sets:
            print(json.dumps(build(s, force="--force" in args)))
        return 0
    if what == "credits":
        for s in sets:
            print(f"{s['name']}:")
            for line in credits(s):
                print("  " + line)
        return 0
    if what == "sheet":
        for s in sets:
            print(sheet(s))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
