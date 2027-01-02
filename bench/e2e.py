"""End-to-end benchmark: raw clips -> Make -> export -> checks on the file.

The one question this answers is the protocol's Gate C: can VibeCut, on its
own, turn a folder of raw clips into a complete rendered video, and is that
file technically sound? Everything is measured on the rendered file, never
taken from what the edit says it did:

- the app's own check of the file (shipcheck.py: black frames, stuck
  picture, cuts on their frame, length, clipping, silence, loudness, voice
  over music, holes and clicks at cuts)
- independently here, from the file alone with ffmpeg: length against the
  timeline, integrated loudness and true peak (ebur128), black stretches
  (blackdetect), frozen stretches (freezedetect), silent stretches
  (silencedetect)
- the music: the chosen song's own samples, as the mixer places them,
  correlated with the file's sound over every 2 s window; "music heard" is
  the share of the video where the song is measurably in the file
- cuts against the song's beat grid (edit seconds)
- the same clip shown twice (same source seconds)

Run (headless, no browser, so captions drawn by the browser are not in the
file and are reported as left out):

    python -m bench.e2e --clips <folder> --format wide --look cozy --name london-wide --out bench/results

Writes <out>/<name>.json and keeps the rendered file beside it.
"""

from __future__ import annotations

import argparse
from hashlib import md5
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def ff_measure(path: str) -> dict:
    """Loudness, true peak, black, frozen and silent stretches, from the file."""
    out: dict = {}
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vf",
                        "blackdetect=d=0.25:pix_th=0.08,freezedetect=n=0.002:d=1.0",
                        "-af", "ebur128=peak=true,silencedetect=n=-50dB:d=0.75", "-f", "null", "-"],
                       capture_output=True, text=True)
    err = r.stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    out["lufs"] = float(m[-1]) if m else None
    m = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", err)
    out["true_peak_db"] = float(m[-1]) if m and m[-1] != "-inf" else None
    out["black"] = [[float(a), float(b)] for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err)]
    fs = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", err)]
    fe = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", err)]
    out["frozen"] = [[a, b] for a, b in zip(fs, fe + [None] * (len(fs) - len(fe)))]
    ss = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    se = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    out["silent"] = [[a, b] for a, b in zip(ss, se + [None] * (len(ss) - len(se)))]
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration,width,height,nb_frames",
                        "-of", "json", path], capture_output=True, text=True)
    st = json.loads(p.stdout or "{}").get("streams", [])
    v = next((s for s in st if s["codec_type"] == "video"), {})
    a = next((s for s in st if s["codec_type"] == "audio"), {})
    out["video_s"] = float(v.get("duration") or 0)
    out["audio_s"] = float(a.get("duration") or 0)
    out["size"] = [v.get("width"), v.get("height")]
    return out


OUT_GAIN = 0.1   # a dip this deep is the music stepping out, not ducking under sound


def music_heard(path: str, spec: dict | None, total_s: float) -> dict:
    """How much of the video the chosen song is measurably in the file: the
    song as the mixer places it (audiomix.extend from its in-point) against
    the file's sound, normalised correlation per 2 s window. A window counts
    when r >= 0.3 (a mix where the music sits at 0.35 under the clips' own
    sound and is ducked still clears that; an unrelated song doesn't)."""
    from web.backend import audiomix
    if not spec or not spec.get("path"):
        return {"song": None, "heard_share": 0.0}
    sr = 8000
    def pcm(p: str) -> np.ndarray:
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                           capture_output=True)
        return np.frombuffer(r.stdout, np.float32)
    mix = pcm(path)
    track = audiomix.decode(spec["path"])
    if track is None or not mix.size:
        return {"song": spec["path"], "heard_share": 0.0}
    n = int(round(total_s * audiomix.SR))
    placed = audiomix.extend(track, int(round(float(spec.get("in") or 0) * audiomix.SR)), n, spec.get("grid")).mean(axis=1)
    placed = placed[::audiomix.SR // sr][:len(mix)]
    w = 2 * sr
    rs = []
    for i in range(0, min(len(mix), len(placed)) - w, w):
        a, b = mix[i:i + w], placed[i:i + w]
        if np.std(b) < 1e-4:
            rs.append(0.0)
            continue
        # allow a few ms of offset (AAC priming, the mixer's micro-fades)
        best = 0.0
        for lag in range(-40, 41, 4):
            bb = np.roll(b, lag)
            best = max(best, float(np.corrcoef(a, bb)[0, 1]) if np.std(a) > 1e-5 else 0.0)
        rs.append(best)
    rs = np.asarray(rs)
    # where the edit steps the music out on purpose (vlog.talk_out: under someone
    # talking to the lens it dips to TALK_OUT 0.05), not hearing it is the plan, not
    # a fault: a window more than half inside such a dip isn't counted (cycle 21: the
    # same talking shot falling across one more 2 s window failed the gate)
    meant = np.ones(rs.size, bool)
    for a, b, g in spec.get("duck") or []:
        if float(g) > OUT_GAIN:
            continue
        for j in range(rs.size):
            lo, hi = 2.0 * j, 2.0 * j + 2.0
            if max(0.0, min(hi, float(b)) - max(lo, float(a))) > 1.0:
                meant[j] = False
    return {"song": os.path.basename(spec["path"]), "heard_share": round(float((rs >= 0.3).mean()), 3) if rs.size else 0.0,
            "meant_share": round(float(meant.mean()), 3) if rs.size else 0.0,
            "heard_where_meant": round(float((rs[meant] >= 0.3).mean()), 3) if meant.any() else 1.0,
            "median_r": round(float(np.median(rs)), 3) if rs.size else 0.0,
            "last_window_r": round(float(rs[-1]), 3) if rs.size else 0.0}


def on_beat(cuts: list[float], grid: dict | None, in_s: float) -> dict:
    """Each cut's distance to the song's nearest beat, in edit time."""
    if not grid or not cuts:
        return {"cuts": len(cuts), "median_ms": None}
    period = 60.0 / float(grid["bpm"])
    ph = (float(grid["phase"]) - in_s) % period
    d = [abs(((c - ph) / period - round((c - ph) / period)) * period) for c in cuts]
    h = [abs(((c - ph) / (period / 2) - round((c - ph) / (period / 2))) * period / 2) for c in cuts]
    # a half-time song is cut on its eighths (remix.rank_from doubles its tempo), so both are reported
    return {"cuts": len(cuts), "median_ms": round(1000 * float(np.median(d)), 1),
            "within_40ms": round(float(np.mean([x <= 0.04 for x in d])), 3),
            "half_beat_median_ms": round(1000 * float(np.median(h)), 1),
            "half_beat_within_40ms": round(float(np.mean([x <= 0.04 for x in h])), 3)}


BASELINES = ("even", "song")
BASE_SEED = 7


def baseline_board(backend, kind: str) -> tuple[dict | None, str]:
    """Make's board turned into a plain baseline, for Make to beat.
    even: Make's own shots, every one the same length, in the order they were
    filmed, one part, no words (what a person with a timeline and no
    craft would do). song: Make's cut exactly, under another song from
    the same pool, at a random point. Seeded, so a rerun is the same."""
    import copy
    import random
    from web.backend import timeline
    b = copy.deepcopy(backend.SESSION.board)
    rng = random.Random(BASE_SEED)
    if kind == "even":
        items = [it for it in timeline.layout(b) if it["kind"] == "shot"]
        total = max(it["seq_end"] for it in items)
        each = total / len(items)
        entries = [e for beat in b["beats"] for e in beat["shots"] if not e.get("teaser")]

        def when(e):
            cid = str(e["id"]).split(":")[0]
            rec = backend.CLIPS.get(cid) or {}
            return (str(rec.get("capture_time") or ""), cid, float(e.get("start") or 0))
        entries.sort(key=when)
        each = total / len(entries)
        out = []
        for e in entries:
            cid = str(e["id"]).split(":")[0]
            dur = float((backend.CLIPS.get(cid) or {}).get("duration") or 0)
            mid = (float(e["start"]) + float(e["end"])) / 2
            a = max(0.0, min(mid - each / 2, dur - each)) if dur else mid - each / 2
            keep = {k: v for k, v in e.items() if k in ("id", "key", "fill", "aim", "backdrop", "rotate", "mirror")}
            out.append({**keep, "start": round(a, 3), "end": round(a + min(each, dur or each), 3)})
        b["beats"] = [{"id": "even", "title": "The day", "detail": "", "shots": out}]
        b["overlays"] = []
        b["graphics"] = []
        for k in ("picture_joins", "joins"):
            b.pop(k, None)
        m = b.get("music") or {}
        m.pop("duck", None)
        return b, f"{len(out)} shots of {each:.2f} s in filming order"
    if kind == "song":
        from web.backend import bed
        m = b.get("music")
        if not m:
            return None, "Make put no music under it"
        total = max(it["seq_end"] for it in timeline.layout(b) if it["kind"] == "shot")
        pool, _ = bed.candidates("steady", None)
        pool = sorted((t for t in pool if t.id != m.get("track") and t.duration >= total + 5), key=lambda t: t.id)
        if not pool:
            return None, "no other song long enough"
        t = rng.choice(pool)
        m["track"] = t.id
        m["in"] = round(rng.uniform(0, t.duration - total - 2), 2)
        m.pop("grid", None)
        return b, f"{t.title} from {m['in']:.1f} s"
    return None, f"unknown baseline {kind}"


def run(clips: list[str], fmt: str, look: str, name: str, out: Path, music: bool = True, ui: bool = False,
        plan_only: bool = False, baseline: str | None = None) -> dict:
    os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-bench-"))
    os.environ.setdefault("VIBECUT_EXPORTS", str(out / "files"))
    from fastapi.testclient import TestClient
    from web.backend import app as backend
    from web.backend import export as ex, timeline

    t0 = time.time()
    row: dict = {"name": name, "format": fmt, "look": look, "clips": len(clips), "stage": "start"}
    with TestClient(backend.app) as c:
        c.post("/api/projects", json={"name": name})
        job = c.post("/api/import", json={"paths": clips}).json()
        for _ in range(7200):
            if job.get("stage") in ("done", "error"):
                break
            time.sleep(0.5)
            job = c.get(f"/api/jobs/{job['id']}").json()
        row["import_stage"] = job.get("stage")
        row["index_s"] = round(time.time() - t0, 1)
        t1 = time.time()
        mk = c.post("/api/make", json={"format": fmt, "look": look, "music": music}).json()
        for _ in range(7200):
            if mk.get("stage") in ("done", "error"):
                break
            time.sleep(0.5)
            mk = c.get(f"/api/make/{mk['id']}").json()
        row["make_s"] = round(time.time() - t1, 1)
        row["make_stage"] = mk.get("stage")
        row["make_reply"] = mk.get("reply") or mk.get("error") or mk.get("why")
        if mk.get("stage") != "done":
            row["stage"] = "make failed"
            return row
        if baseline:
            # the same footage edited plainly, for Make to beat (cycle 9)
            snap, why = baseline_board(backend, baseline)
            if snap is None:
                row["stage"] = f"baseline failed: {why}"
                return row
            r_ = c.post("/api/ops", json={"ops": [{"op": "choose_option", "option": "manual", "snapshot": snap}],
                                          "label": f"baseline {baseline}"})
            if r_.status_code != 200 or backend.SESSION.board is None:
                row["stage"] = f"baseline failed: {r_.text[:200]}"
                return row
            row["baseline"] = {"kind": baseline, "why": why}
        b = backend.SESSION.board
        items = [it for it in timeline.layout(b) if it["kind"] == "shot"]
        row["timeline_s"] = round(max((it["seq_end"] for it in items), default=0.0), 3)
        row["shots"] = len(items)
        # the edit itself, to tell whether two runs on the same clips made the same video
        row["edit_sig"] = md5(json.dumps([(it["clip_id"], round(float(it["src_start"]), 2), round(float(it["src_end"]), 2))
                                          for it in items]).encode()).hexdigest()[:12]
        # the order, to see what two plans did differently: filming position of each clip,
        # its scene, how long it's held
        when = sorted(backend.CLIPS, key=lambda cid: ((backend.CLIPS[cid] or {}).get("capture_time") or "", cid))
        pos = {cid: i for i, cid in enumerate(when)}
        row["sequence"] = [[pos.get(it["clip_id"], -1), it.get("beat_id"),
                            round(float(it["seq_end"]) - float(it["seq_start"]), 2)] for it in items]
        row["overlays"] = len(b.get("overlays") or [])
        # a "coming up" glimpse previews a later shot: its seconds again when the clip has
        # none to spare (make.teaser), as pros' previews do. Counted apart, not a fault.
        from web.backend.board import TEASER_BEAT
        key = lambda it: (it["clip_id"], round(float(it["src_start"]), 1))  # noqa: E731
        tease = [it for it in items if it.get("beat_id") == TEASER_BEAT]
        body = [it for it in items if it.get("beat_id") != TEASER_BEAT]
        seen: dict = {}
        twice = 0
        for it in body:
            twice += key(it) in seen
            seen[key(it)] = 1
        row["same_seconds_twice"] = twice
        row["teaser_seconds_again"] = sum(key(it) in seen for it in tease)
        clip_paths = {cid: (backend.CLIPS.get(cid) or {}).get("path") for cid in {it["clip_id"] for it in items}}
        digests = {}
        for cid, p in clip_paths.items():
            if p and os.path.exists(p):
                with open(p, "rb") as f:
                    digests.setdefault(md5(f.read(1 << 20)).hexdigest(), []).append(cid)
        row["identical_files_used"] = sum(len(v) - 1 for v in digests.values())
        m = b.get("music") or {}
        t = backend._track()
        spec = ex.music_spec(t.path if t else None, backend.intent.mix(b) or {})
        row["music"] = {"track": t.title if t else None, "bpm": t.bpm if t else None,
                        "duration": round(t.duration, 1) if t else None, "in": m.get("in"),
                        "looped": bool(t and (t.duration - float(m.get("in") or 0)) < row["timeline_s"])}
        cuts = [float(it["seq_start"]) for it in items[1:]]
        row["cuts_on_beat"] = on_beat(cuts, m.get("grid"), float(m.get("in") or 0))
        # a vlog changes scene on the music's phrases and cuts inside a scene where
        # the action ends (vlog.phrase), so scene changes are the ones held to the beat
        scene = [float(z["seq_start"]) for a_, z in zip(items, items[1:]) if a_.get("beat_id") != z.get("beat_id")]
        row["scene_changes_on_beat"] = on_beat(scene, m.get("grid"), float(m.get("in") or 0))
        row["transitions"] = joins_row(timeline.layout(b), dict(backend.CLIPS), backend._style(b))
        # the plan as Make's taste pick and the editor pass read it, to set beside the file (cycle 18)
        try:
            from taste import describe as ds_
            from web.backend import board as bd_
            board_desc = ds_.from_board(b, dict(backend.CLIPS), bd_.Catalog.from_clips(list(backend.CLIPS.values())),
                                        fmt, track=t)
        except Exception as e:  # noqa: BLE001 -- a reading, never the result
            print(f"board reading: {e!r}", file=sys.stderr)
            board_desc = None
        if plan_only:
            row["stage"] = "planned"
            return row

        t2 = time.time()
        if ui:
            # the creator's path: the real app in a browser draws the captions and graphics
            pid = getattr(backend.PROJECT["p"], "id", None)
            row["export_ui"], job, st = ui_export(pid)
            row["export_s"] = round(time.time() - t2, 1)
            if not job or job.get("stage") != "done":
                row["stage"] = "export failed"
                row["export_error"] = (job or {}).get("error") or row["export_ui"]
                return row
            row["file"] = job["path"]
            rep = st.get("report") or {}
            row["shipcheck"] = {"verdict": rep.get("verdict"), "headline": rep.get("headline"),
                                "notes": [{"at": n.get("at"), "check": n.get("check"), "level": n.get("level") or n.get("verdict"),
                                           "title": n.get("title"), "lines": n.get("lines")} for n in rep.get("notes", [])],
                                "unchecked": [u.get("label") for u in rep.get("unchecked", [])]}
            return finish(row, music, spec, fmt, t0, board_desc)
        job = c.post("/api/export", json={"music": music}).json()
        job = c.post(f"/api/export/{job['id']}/start", json={
            "schedule": [], "drawn": [], "left": {"words": row["overlays"], "art": len(b.get("graphics") or []), "music": False},
            "safe": {"l": 0.07, "r": 0.07, "t": 0.08, "b": 0.09}}).json()
        for _ in range(14400):
            if job["stage"] in ("done", "error"):
                break
            time.sleep(0.5)
            job = c.get(f"/api/export/{job['id']}").json()
        row["export_s"] = round(time.time() - t2, 1)
        if job["stage"] != "done":
            row["stage"] = "export failed"
            row["export_error"] = job.get("error")
            return row
        row["file"] = job["path"]
        st = c.post(f"/api/export/{job['id']}/check", json={}).json()
        for _ in range(2400):
            if st.get("stage") != "checking":
                break
            time.sleep(0.5)
            st = c.get(f"/api/export/{job['id']}/check").json()
        rep = st.get("report") or {}
        row["shipcheck"] = {"verdict": rep.get("verdict"), "headline": rep.get("headline"),
                            "notes": [{"at": n.get("at"), "check": n.get("check"), "level": n.get("level") or n.get("verdict"),
                                       "title": n.get("title"), "lines": n.get("lines")} for n in rep.get("notes", [])],
                            "unchecked": [u.get("label") for u in rep.get("unchecked", [])]}
    return finish(row, music, spec, fmt, t0, board_desc)


def joins_row(layout: list[dict], clips: dict, style: dict | None) -> dict:
    """What the export will draw at each join: blends, fades, and blends that
    fall back to a cut, each with the footage it lacked (frames)."""
    from web.backend import export as ex
    from web.backend.transitions import BLENDS
    sp = ex.spans(layout)
    per, said = ex.plan_transitions(sp, clips, style)
    pol = (style or {}).get("transitions") or {}
    out = {"policy": {k: pol.get(k) for k in ("between", "within", "dur")}, "blends": 0, "fades": 0,
           "fell_back": [], "notes": said}
    for k in range(len(sp) - 1):
        a, b_ = sp[k], sp[k + 1]
        if per[k]["blend"]:
            out["blends"] += 1
        elif per[k]["fade_out"] or per[k + 1]["fade_in"]:
            out["fades"] += 1
        else:
            kind = pol.get("between") if a.get("beat_id") != b_.get("beat_id") else pol.get("within")
            pick = (pol.get("at") or {}).get(a.get("key") or "")
            kind = pick["kind"] if pick else kind
            if kind in BLENDS and a["kind"] == "shot" and b_["kind"] == "shot":
                ca, cb = clips.get(a["clip_id"]) or {}, clips.get(b_["clip_id"]) or {}
                out["fell_back"].append({"at": round(a["seq_end"], 2), "kind": kind,
                                         "tail_room_f": round((float(ca.get("duration") or 0) - a["src_end"]) * ex.FPS, 1),
                                         "head_room_f": round(b_["src_start"] * ex.FPS, 1),
                                         "speed": [a.get("speed"), b_.get("speed")]})
    return out


def ui_export(pid: str) -> tuple[dict, dict | None, dict]:
    """Export through the app in a browser (bench/export_ui.cjs) against a
    server on the same cache, then the check of the file on that server."""
    import json as _json
    import socket
    import subprocess
    import urllib.request
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0))
        port = sk.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "web.backend.app:app", "--port", str(port)],
                           cwd=str(ROOT), env=dict(os.environ), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def get(path: str, body: dict | None = None) -> dict:
        req = urllib.request.Request(base + path, data=None if body is None else _json.dumps(body).encode(),
                                     headers={"content-type": "application/json"}, method="GET" if body is None else "POST")
        with urllib.request.urlopen(req, timeout=60) as r:
            return _json.loads(r.read())
    try:
        for _ in range(120):
            try:
                get("/api/projects")
                break
            except Exception:  # noqa: BLE001 -- not up yet
                time.sleep(0.5)
        npm_root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()
        r = subprocess.run(["node", str(ROOT / "bench" / "export_ui.cjs"), base, pid], capture_output=True, text=True,
                           env={**os.environ, "NODE_PATH": npm_root}, timeout=3600)
        line = (r.stdout.strip().splitlines() or ["{}"])[-1]
        extra = _json.loads(line) if line.startswith("{") else {"error": (r.stderr or r.stdout)[-500:]}
        jid = extra.get("job")
        if not jid:
            return extra, None, {}
        job = get(f"/api/export/{jid}")
        st = get(f"/api/export/{jid}/check", {})
        for _ in range(2400):
            if st.get("stage") != "checking":
                break
            time.sleep(0.5)
            st = get(f"/api/export/{jid}/check")
        return extra, job, st
    finally:
        srv.terminate()
        srv.wait(timeout=30)


def finish(row: dict, music: bool, spec, fmt: str, t0: float, board_desc: dict | None = None) -> dict:
    meas = ff_measure(row["file"])
    row["file_measure"] = meas
    row["length_error_s"] = round(meas["video_s"] - row["timeline_s"], 3)
    row["av_gap_s"] = round(abs(meas["video_s"] - meas["audio_s"]), 3)
    row["music_heard"] = music_heard(row["file"], spec, row["timeline_s"]) if music else None
    row["total_s"] = round(time.time() - t0, 1)
    # hard technical failures (the protocol's 8.1): any one rejects the file
    fails = []
    if abs(row["length_error_s"]) > 0.1:
        fails.append(f"length off by {row['length_error_s']} s")
    if row["av_gap_s"] > 0.1:
        fails.append(f"sound and picture differ in length by {row['av_gap_s']} s")
    if any(b_ - a_ > 0.3 for a_, b_ in meas["black"] if a_ > 0.2 and b_ < meas["video_s"] - 0.2):
        fails.append("black frames inside the video")
    if meas["true_peak_db"] is not None and meas["true_peak_db"] > -0.5:
        fails.append(f"true peak {meas['true_peak_db']} dBFS")
    mh = row["music_heard"] or {}
    if music and mh.get("heard_where_meant", mh.get("heard_share", 0)) < 0.8:
        fails.append(f"music heard in only {100 * mh.get('heard_where_meant', mh.get('heard_share', 0)):.0f}% of where it should play")
    if row["same_seconds_twice"] or row["identical_files_used"]:
        fails.append(f"repeated footage ({row['same_seconds_twice']} same seconds, {row['identical_files_used']} identical files)")
    row["hard_fails"] = fails
    # editorial: the file judged as the pros' vlogs were (bench/critic.py)
    try:
        from bench import critic
        row["critic"] = critic.judge(row["file"], fmt, board=board_desc)
    except Exception as e:  # noqa: BLE001 -- the critic must not cost the technical result
        row["critic"] = {"error": str(e)}
    row["stage"] = "done"
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", required=True)
    ap.add_argument("--format", default="wide")
    ap.add_argument("--look", default="cozy")
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", default=str(ROOT / "bench" / "results"))
    ap.add_argument("--no-music", action="store_true")
    ap.add_argument("--ui", action="store_true", help="export through the app in a browser (captions drawn)")
    ap.add_argument("--plan-only", action="store_true", help="stop after Make: the edit and its joins, no export")
    ap.add_argument("--baseline", choices=BASELINES, help="replace Make's edit with a plain one (even cuts / another song)")
    a = ap.parse_args()
    # one run at a time per exports folder: exports are named by the minute, so two runs
    # finishing together wrote one file and both rows measured it (cycle 11)
    import fcntl
    lock_dir = Path(os.environ.get("VIBECUT_EXPORTS") or ROOT / "bench" / "results")
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock = open(lock_dir / ".bench.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print(f"another bench run is using {lock_dir}; wait for it or set VIBECUT_EXPORTS elsewhere")
        return 2
    d = Path(a.clips)
    clips = sorted(str(p) for p in d.iterdir() if p.suffix.lower() in (".mov", ".mp4", ".m4v")) if d.is_dir() else \
        [x.strip() for x in d.read_text().splitlines() if x.strip()]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    row = run(clips, a.format, a.look, a.name, out, music=not a.no_music, ui=a.ui, plan_only=a.plan_only,
              baseline=a.baseline)
    (out / f"{a.name}.json").write_text(json.dumps(row, indent=1, default=str))
    print(json.dumps({k: row.get(k) for k in ("name", "stage", "timeline_s", "shots", "music", "music_heard", "cuts_on_beat",
                                              "scene_changes_on_beat", "length_error_s", "hard_fails", "total_s")}, indent=1, default=str))
    sh = row.get("shipcheck") or {}
    print("shipcheck:", sh.get("verdict"), sh.get("headline"))
    for n in sh.get("notes", []):
        print("  ", n)
    if a.plan_only:
        return 0 if row.get("edit_sig") else 1
    return 0 if row.get("stage") == "done" and not row.get("hard_fails") else 1


if __name__ == "__main__":
    sys.exit(main())
