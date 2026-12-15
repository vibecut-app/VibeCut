"""Scratch: measure public reference videos with the repo's own readers.

    .venv/bin/python design/research/references/measure_refs.py <workdir> <out.json>

<workdir>/<id>/v.mp4 (whole) or v.mp4.part (only the start arrived) are
downloaded beforehand, outside the repo. Numbers and technique names only
are written: no frames, no sound, no titles, no words read off the screen.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from cutgrammar import media, shots as shots_mod, style          # noqa: E402
from taste import describe                                        # noqa: E402
from web.backend import sound, techniques, vision                 # noqa: E402

LIMIT_S = 300.0
VOICE_ON = 0.45     # signals.VOICE_HI: a second counts as voiced
MUSIC_ON = 0.5      # describe.MUSIC_ON
LAUGH_ON = 0.3      # techniques.LAUGH
QUICK_S = 1.0
ACCURATE = {"_dLebr6lcoA"}   # Vision's accurate reader is ~10x slower: only where the captions are not Latin script

VIDEOS = [  # id, kind, founder
    ("edUaLEaKk8s", None, True),
    ("_dLebr6lcoA", None, True),
    ("n7-R7cCDbg8", None, True),
    ("xntz2BlTA7Y", None, False),
    ("faC4p0SH7I4", None, False),
    ("nD-xgKCM0P0", None, False),
]


def r(x, nd=3):
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else round(float(x), nd)


def clean(src: Path, out: Path) -> float:
    """A file whose download stopped part-way says it is as long as the whole
    video: copy what decodes into a fresh container, minus its last second."""
    tmp = out.with_name("all.mp4")
    subprocess.run(["ffmpeg", "-v", "quiet", "-y", "-err_detect", "ignore_err", "-i", str(src), "-c", "copy", str(tmp)])
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(tmp)],
                             capture_output=True, text=True).stdout.strip() or 0)
    subprocess.run(["ffmpeg", "-v", "quiet", "-y", "-i", str(tmp), "-t", f"{max(1.0, d - 1.5):.2f}",
                    "-c:v", "libx264", "-crf", "20", "-c:a", "aac", str(out)])
    tmp.unlink(missing_ok=True)
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                                capture_output=True, text=True).stdout.strip() or 0)


def runs_true(mask) -> list[tuple[int, int]]:
    out, a = [], None
    for i, v in enumerate(list(mask) + [False]):
        if v and a is None:
            a = i
        elif not v and a is not None:
            out.append((a, i))
            a = None
    return out


def measure(vid: str, kind, founder: bool, d: Path) -> dict:
    whole = (d / "v.mp4").exists()
    path = d / "v.mp4"
    nm: dict[str, str] = {}
    if not whole:
        path = d / "clean.mp4"
        clean(d / "v.mp4.part", path)
    full_s = None
    try:
        full_s = float((d / "meta.txt").read_text().split("|")[1])
    except Exception:  # noqa: BLE001
        pass
    m = media.load(str(path), limit_s=LIMIT_S)
    dur = float(m.duration)
    n_sec = int(math.ceil(dur))

    # capture what describe's Mac readers see, so nothing is read twice
    cap: dict = {}

    def read_sound(snd, binary, p, limit_s, n):
        with tempfile.TemporaryDirectory() as td:
            wav = str(Path(td) / "a.wav")
            head = ["-t", f"{limit_s:.3f}"] if limit_s else []
            q = subprocess.run(["ffmpeg", "-v", "error", "-y", *head, "-i", p, "-vn", "-ac", "1", "-ar", "16000", wav],
                               capture_output=True)
            if q.returncode:
                return None
            ws = snd._classify(binary, wav)
        if ws is None:
            return None
        cap["sound"] = {k: snd.per_second(ws, n, k) for k in ("voice", "music", "singing", "laughter")} if ws else None
        return {k: snd.per_second(ws, n, k) for k in ("voice", "music", "laughter")}

    def read_words(vis, paths, log):
        acc = vid in ACCURATE
        cap["reader"] = "accurate (reads CJK)" if acc else "fast (Latin script only)"
        got = vis.text(paths, accurate=True) if acc else vis.text(paths)
        failed = set()
        if isinstance(got, tuple):
            got, failed = got[0], set(got[1] or ())
        got = got or {}
        samples = [{"t": i / describe.FRAME_FPS, "items": None if (p in failed or p not in got) else got[p]}
                   for i, p in enumerate(paths)]
        unread = sum(s["items"] is None for s in samples)
        cap["unread"] = (unread, len(samples))
        if not samples or unread > describe.MISSING_WORDS * len(samples):
            return None
        cap["events"] = [{"t": s["t"], "items": s["items"] or []} for s in samples]
        return describe.word_events(samples)

    describe._read_sound, describe._read_words = read_sound, read_words
    desc, extra = describe.from_video(str(path), id=vid, limit_s=LIMIT_S, loaded=m, log=lambda *_: None)
    if extra.get("frames_dir"):
        shutil.rmtree(extra["frames_dir"], ignore_errors=True)
    have = set(desc["have"])
    sh = desc["shots"]
    joins = desc["joins"]
    ended = whole and not desc["cutoff"]      # the video's real end is inside what was read

    # --- shots ---------------------------------------------------------
    ds = np.array([s["d"] for s in sh], dtype=float)
    if not ended and len(ds) > 1:
        ds_stat = ds[:-1]                      # the last shot was cut off by the limit, not by the editor
    else:
        ds_stat = ds
    quick = ds_stat < QUICK_S
    qr = [b - a for a, b in runs_true(quick)]
    thirds = []
    for k in range(3):
        a, b = dur * k / 3, dur * (k + 1) / 3
        sel = [s["d"] for s in sh[: len(ds_stat)] if a <= s["t"] + s["d"] / 2 < b]
        thirds.append(r(np.median(sel), 2) if sel else None)
    shots = {"n": int(len(ds_stat)), "median_s": r(np.median(ds_stat), 2),
             **{f"p{p}_s": r(np.percentile(ds_stat, p), 2) for p in (10, 25, 75, 90)},
             "max_s": r(ds_stat.max(), 2), "cv": r(ds_stat.std() / ds_stat.mean(), 2),
             "share_under_1s": r(quick.mean()), "share_over_5s": r((ds_stat > 5).mean()),
             "by_third_median_s": thirds, "longest_run_of_quick_shots": int(max(qr)) if qr else 0,
             "bursts": int(sum(x >= 3 for x in qr))}

    # --- sound -----------------------------------------------------------
    per = cap.get("sound")
    events = cap.get("events")
    if per:
        v = np.array(per["voice"]) >= VOICE_ON
        mu = np.array(per["music"]) >= MUSIC_ON
        la = np.array(per["laughter"]) >= LAUGH_ON
        first = int(np.flatnonzero(mu)[0]) if mu.any() else None
        gaps = sum((b - a) >= 2 for a, b in runs_true(~mu[first:])) if first is not None else None
        snd = {"voice_share": r(v.mean()), "music_share": r(mu.mean()),
               "music_under_voice_share": r((v & mu).sum() / v.sum()) if v.any() else None,
               "voice_without_music_share": r((v & ~mu).mean()),
               "laughter_s": int(la.sum()), "music_enters_s": first, "music_gaps": gaps,
               "silence_share": r((~v & ~mu).mean()),
               "singing_share": r((np.array(per["singing"]) >= VOICE_ON).mean())}
        v3, m3 = bool(v[:3].any()), bool(mu[:3].any())
        vend = bool(v[-5:].any()) if ended else None
    else:
        nm["sound"] = "the on-device sound classifier gave no reading" if m.has_audio else "no sound track"
        snd = {k: None for k in ("voice_share", "music_share", "music_under_voice_share", "voice_without_music_share",
                                 "laughter_s", "music_enters_s", "music_gaps", "silence_share", "singing_share")}
        v3 = m3 = vend = None

    # --- words on screen (numbers only; the words themselves are dropped) --
    ts = style.text_style(events, dur) if events else None
    if ts is None:
        un = cap.get("unread")
        nm["text"] = (f"words on screen not read ({un[0]} of {un[1]} frames unread)" if un else "Vision's text reader gave nothing")
        text = {"share": None, "band": None, "hold_s": None, "caps": None, "size": None}
        t3 = None
    else:
        text = {"share": ts["share"], "band": ts["band"], "hold_s": ts["hold_s"],
                "caps": (ts["upper"] > 0.8) if ts.get("upper") is not None else None, "upper_share": ts.get("upper"),
                "size": ts.get("size"), "reader": cap.get("reader"), "first_s": ts.get("first_s"), "cards": ts.get("cards"),
                "words_per_card": ts.get("words_per_card"), "bands": ts.get("bands")}
        t3 = any(e["t"] < 3 and any(i.get("conf", 1) >= style.TEXT_MIN_CONF and i.get("text", "").strip() for i in e["items"])
                 for e in events)

    # --- opening / ending (style.py) --------------------------------------
    det = shots_mod.detect(m)
    trans = style.transitions(m, det)
    bounds = [j["t"] for j in joins]
    op = style.opening(m, bounds)
    opening = {"first_cut_s": op["first_cut_s"], "shots_in_first_5s": int(sum(s["t"] < 5 for s in sh)),
               "voice_in_first_3s": v3, "music_in_first_3s": m3, "text_in_first_3s": t3,
               "motion_first_2s_vs_rest": op["motion_ratio"]}
    if ended:
        en = style.ending(m, bounds, trans)
        ending = {"last_shot_s": en["last_s"], "fade_out": bool(en["fade_out"]), "voice_in_last_5s": vend,
                  "motion_last_2s_vs_rest": en["motion_ratio"]}
    else:
        ending = {"last_shot_s": None, "fade_out": None, "voice_in_last_5s": None}
        nm["ending"] = "the end of the video is outside what was read"

    # --- talk ------------------------------------------------------------
    if {"sound", "faces"} <= have:
        talk_d = [s["d"] for s in sh[: len(ds_stat)] if techniques._is_talk(s)]
        broll_d = [s["d"] for s in sh[: len(ds_stat)] if not techniques._is_talk(s)]
        talk = {"median_talk_shot_s": r(np.median(talk_d), 2) if talk_d else None,
                "median_broll_shot_s": r(np.median(broll_d), 2) if broll_d else None,
                "talk_shots": len(talk_d), "broll_shots": len(broll_d),
                "face_on_screen_share": r(sum(s["d"] for s in sh if (s.get("face") or 0) >= techniques.ON_FACE) / dur)}
    else:
        talk = {"median_talk_shot_s": None, "median_broll_shot_s": None}
        nm["talk"] = "needs the sound and the faces read"
    talk["jump_cuts"] = int(sum(j["kind"] == "jump" for j in joins))

    # --- transitions -----------------------------------------------------
    nj = max(len(joins), 1)
    kinds: dict[str, int] = {}
    for j in joins:
        kinds[j["kind"]] = kinds.get(j["kind"], 0) + 1
    transitions = {"n": len(joins),
                   "cut_share": r(sum(kinds.get(k, 0) for k in ("cut", "jump")) / nj) if joins else None,
                   "dissolve_share": r(kinds.get("dissolve", 0) / nj) if joins else None,
                   "other": {k: r(n / nj) for k, n in kinds.items() if k not in ("cut", "jump", "dissolve")}}

    tr = techniques.read(desc)
    found = [{"id": f["id"], "n": f["n"], "confidence": "sure" if f["sure"] else "likely", "agree": f["agree"]}
             for f in tr["found"]]
    nm["motion.punch_ins"] = "techniques.py's punch-in rule agreed with editors 51% of the time (TRIED), so it isn't used"
    for x in tr["not_read"]:
        if x["id"] in techniques.AGREE:
            nm[f"technique.{x['id']}"] = x["why"]
    if not whole:
        nm["rest_of_video"] = ("YouTube refused the download (HTTP 403) after the first few MB; only the opening "
                               f"{dur:.0f} s that arrived was read, so every share is of the opening only")
    elif desc["cutoff"]:
        nm["rest_of_video"] = f"only the first {LIMIT_S:.0f} s were read"
    music = desc.get("music") or {}
    return {"id": vid, "url": ("https://www.youtube.com/shorts/" if (full_s or 999) <= 60 and desc["vertical"] else
                               "https://www.youtube.com/watch?v=") + vid,
            "kind": kind, "founder": founder, "accessible": True, "partial": not whole,
            "duration_s": full_s, "seconds_analysed": r(dur, 1), "frame": "tall" if desc["vertical"] else "wide",
            "read_at": f"{m.width}x{m.height}", "readings": sorted(have),
            "shots": shots, "opening": opening, "sound": snd, "talk": talk, "text": text,
            "transitions": transitions, "motion": {"punch_ins": None, "mean_motion": r(np.mean([s["motion"] for s in sh if s["motion"] is not None]), 2)},
            "music": {"bpm": music.get("bpm"), "cuts_on_beat": music.get("beat")},
            "lufs": desc.get("lufs"),
            "ending": ending, "techniques": found, "not_measured": nm}


def main() -> None:
    work, out = Path(sys.argv[1]), Path(sys.argv[2])
    res = json.loads(out.read_text()) if out.exists() else {}
    for vid, kind, founder in VIDEOS:
        if vid in res:
            continue
        d = work / vid
        if not ((d / "v.mp4").exists() or (d / "v.mp4.part").exists()):
            continue
        print("measuring", vid, flush=True)
        try:
            res[vid] = measure(vid, kind, founder, d)
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            res[vid] = {"id": vid, "error": str(e)[:300]}
        out.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
