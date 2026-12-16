"""Does the tutorial reader find what an editor kept of each clip (taste/tutorial.py)?

A made-up screen recording of someone editing, built with ffmpeg the way
the "edit my vlog with me" videos look: a host talking first (here a
moving gradient), then the editor's screen -- a toolbar, a media panel, a
face cam in the corner, a timeline strip that scrolls sideways under a
fixed playhead the whole time -- and in its preview window five raw clips
played one after another with pauses between, the recording sped up 2x;
then the timeline played through; then the finished vlog full screen.
The finished vlog keeps two stretches of clip A, one of B, one of C sped
up 2x in the edit, and one of E; clip D was played and dropped.

The reader must find the preview window (not the face cam, not the
scrolling strip), the recording's speed, each kept stretch in its clip's
own seconds, the sped-up shot as sped up, and D as played and dropped.
Every look at a clip must land on its own clock: A once whole on its own,
then twice in the timeline playing through, at the parts kept. The
vlog's order against the order the clips were first played: three cuts
in that order, the last one back to A, and A coming back. With the
finished vlog posted separately it must find the same. Then a recording
like the real ones (sarah's first run, 2026-11-29: the host on camera was
taken for the preview): the host talking most of the time, a source
viewer and a program viewer side by side, a mouse wandering over them,
the clips filmed flat and the vlog graded, the host's outro running
straight into the finished vlog. The reader must find the source viewer,
leave the host out of the finished vlog, and read the same cuts. Then one
with the vlog neither shown nor posted: the timeline played through at 1x
after the editing at 2x is all there is, with a nearly still clip, a shot
too short to read as play and a still title card in it; the reader must
follow it across them. A posted vlog whose clips never played must not be
matched, and the record must say its pictures never showed. The replay page
must draw each clip in the order it was played and each shot from its
clip. Then the learner: on made-up records where editors cut in as the
camera settles, it must beat Make's rule on creators it never saw, and
Make must ask it only once it's trusted.

    python tests/test_tutorial.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from taste import tutorial as T  # noqa: E402

failures: list[str] = []
FPS = 30
W, H = 960, 540


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def _ff(args: list[str]) -> None:
    p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *args], capture_output=True, timeout=300)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.decode()[-800:])


# raw clips: a moving test pattern, and pans across detailed stills (like a walk past a wall)
STILLS = {"C": "mandelbrot=s=1920x1080", "D": "sierpinski=s=1920x1080:type=carpet",
          "E": "mandelbrot=s=1920x1080:start_x=-0.7436438870:start_y=0.1318259042:start_scale=0.02"}
LENGTH = {"A": 14.0, "B": 12.0, "C": 14.0, "D": 8.0, "E": 12.0}
PAN = {"C": ("200+t*70", "100+t*25"), "D": ("900-t*60", "400-t*30"), "E": ("100+t*80", "500-t*20")}
# the finished vlog: (clip, in, out, speed in the edit)
EDIT = [("A", 2.0, 6.0, 1.0), ("B", 3.0, 8.0, 1.0), ("C", 1.0, 7.0, 2.0), ("E", 2.0, 9.0, 1.0), ("A", 9.0, 13.0, 1.0)]
REC_SPEED = 2.0            # the editing part of the recording is shown at 2x


def raw(d: Path) -> dict[str, str]:
    files = {}
    for k, n in LENGTH.items():
        out = str(d / f"{k}.mp4")
        if k == "A":
            src = ["-f", "lavfi", "-i", f"testsrc2=size=480x270:rate={FPS}"]
            vf = "format=yuv420p"
        elif k == "B":
            src = ["-f", "lavfi", "-i", f"testsrc=size=480x270:rate={FPS}"]
            vf = "format=yuv420p"
        else:
            still = str(d / f"{k}.png")
            _ff(["-f", "lavfi", "-i", STILLS[k], "-frames:v", "1", still])
            x, y = PAN[k]
            src = ["-loop", "1", "-framerate", str(FPS), "-i", still]
            vf = f"crop=480:270:x='{x}':y='{y}',format=yuv420p"
        _ff([*src, "-t", f"{n}", "-vf", vf, "-r", str(FPS), "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", out])
        files[k] = out
    return files


def finished(d: Path, files: dict[str, str]) -> str:
    """The editor's finished vlog at 1x, 480 x 270."""
    out = str(d / "final.mp4")
    ins, parts = [], []
    for i, (c, a, b, sp) in enumerate(EDIT):
        ins += ["-i", files[c]]
        parts.append(f"[{i}:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{sp},fps={FPS},setsar=1,format=yuv420p[v{i}]")
    fc = ";".join(parts) + ";" + "".join(f"[v{i}]" for i in range(len(EDIT))) + f"concat=n={len(EDIT)}:v=1:a=0[v]"
    _ff([*ins, "-filter_complex", fc, "-map", "[v]", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", out])
    return out


def preview(d: Path, files: dict[str, str]) -> tuple[str, float]:
    """What the preview window shows, already sped up REC_SPEED: a held
    first frame, each raw clip whole with a pause after it, then the
    timeline played through and a pause."""
    out = str(d / "preview.mp4")
    ins, parts, n = [], [], 0
    order = ["A", "B", "C", "D", "E"]
    for i, c in enumerate(order):
        ins += ["-i", files[c]]
        lead = ":start_mode=clone:start_duration=2" if i == 0 else ""
        parts.append(f"[{i}:v]setpts=PTS/{REC_SPEED},fps={FPS},tpad=stop_mode=clone:stop_duration=1.5{lead},"
                     f"setsar=1,format=yuv420p[p{n}]")
        n += 1
    for j, (c, a, b, sp) in enumerate(EDIT):
        ins += ["-i", files[c]]
        k = len(order) + j
        tail = ",tpad=stop_mode=clone:stop_duration=2" if j == len(EDIT) - 1 else ""
        parts.append(f"[{k}:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{sp * REC_SPEED},fps={FPS}{tail},"
                     f"setsar=1,format=yuv420p[p{n}]")
        n += 1
    fc = ";".join(parts) + ";" + "".join(f"[p{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[v]"
    _ff([*ins, "-filter_complex", fc, "-map", "[v]", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", out])
    dur = sum(LENGTH[c] / REC_SPEED + 1.5 for c in order) + 2 + sum((b - a) / (sp * REC_SPEED) for _, a, b, sp in EDIT) + 2
    return out, dur


MON = (440, 40, 480, 270)
HOST_SEED = 7          # a phase in the host's colour wash


def recording(d: Path, files: dict[str, str], with_final: bool, name: str,
              prev: tuple[str, float] | None = None) -> str:
    prev, pdur = prev or preview(d, files)
    strip = str(d / "strip.png")
    if not (d / "strip.png").exists():
        _ff(["-f", "lavfi", "-i", "cellauto=s=3000x50:rule=90:scroll=0:start_full=1:seed=7", "-frames:v", "1", strip])
    ui = (f"color=c=0x1e1e1e:s={W}x{H}:r={FPS}:d={pdur},"
          "drawbox=x=0:y=0:w=960:h=28:color=0x2c2c2c:t=fill,"
          "drawbox=x=20:y=40:w=390:h=270:color=0x303030:t=fill,"
          "drawbox=x=36:y=56:w=110:h=62:color=0x5a5048:t=fill,drawbox=x=160:y=56:w=110:h=62:color=0x48505a:t=fill,"
          "drawbox=x=284:y=56:w=110:h=62:color=0x505a48:t=fill,drawbox=x=36:y=132:w=110:h=62:color=0x605858:t=fill,"
          "drawbox=x=0:y=330:w=960:h=210:color=0x262626:t=fill,"
          "drawbox=x=0:y=436:w=760:h=30:color=0x3a4a5a:t=fill")
    # a slow colour wash, drawn small and scaled up; ffmpeg 6's `gradients` gave a
    # different picture on every run even with a seed (cycle 15: the test failed
    # on some runs only)
    host = (f"nullsrc=s=96x54:r={FPS}:d=20,format=gbrp,"
            f"geq=r='128+70*sin(X/40+T*0.12+{HOST_SEED})':g='128+70*sin(Y/30+T*0.09)':b='128+70*cos((X+Y)/60+T*0.1)',"
            f"scale={W}:{H},format=yuv420p")
    fc = (f"{ui}[ui];[0:v]setsar=1[mon];[ui][mon]overlay=x={MON[0]}:y={MON[1]}:shortest=1[s1];"
          f"[1:v]setsar=1[strip];[s1][strip]overlay=x='-mod(t*120\\,1500)':y=370:shortest=1[s2];"
          f"[s2]drawbox=x=480:y=356:w=2:h=110:color=white:t=fill[s3];"
          f"color=c=0x556677:s=160x90:r={FPS}:d={pdur}[cam];color=c=0xd8a888:s=34x40:r={FPS}:d={pdur}[face];"
          f"[cam][face]overlay=x='60+18*sin(t*2)':y='22+8*cos(t*3)'[camf];"
          f"[s3][camf]overlay=x=790:y=440,fps={FPS},format=yuv420p[ed];{host}[host]")
    segs = "[host][ed]"
    n = 2
    ins = ["-i", prev, "-loop", "1", "-framerate", str(FPS), "-t", f"{pdur:.2f}", "-i", strip]
    if with_final:
        ins += ["-i", finished(d, files)]
        fc += f";[2:v]scale={W}:{H},setsar=1,fps={FPS},format=yuv420p[fin]"
        segs += "[fin]"
        n = 3
    fc += f";{segs}concat=n={n}:v=1:a=0[v]"
    out = str(d / name)
    _ff([*ins, "-filter_complex", fc, "-map", "[v]", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", out])
    return out


def kept_of(rec: dict) -> dict[str, list]:
    """The reader's clips named by which raw clip they are (by length and order)."""
    names = {}
    order = [c for c in ["A", "B", "C", "D", "E"]]
    t = 20.0 + 2.0     # host, then the held first frame
    starts = {}
    for c in order:
        starts[c] = t
        t += LENGTH[c] / REC_SPEED + 1.5
    for cl in rec.get("clips") or []:
        c = min(starts, key=lambda k: abs(starts[k] - cl["t0"]))
        names[c] = cl
    return names


def reader(rec: dict, label: str) -> None:
    pv = rec.get("preview") or [0, 0, 0, 0]
    want = [MON[0] / W, MON[1] / H, MON[2] / W, MON[3] / H]
    check(f"{label}: the preview window, not the face cam or the strip",
          all(abs(a - b) <= 0.03 for a, b in zip(pv, want)), f"{pv} vs {[round(x, 3) for x in want]}")
    check(f"{label}: the recording's speed", abs(rec.get("rate", 0) - 1 / REC_SPEED) <= 0.03, str(rec.get("rate")))
    names = kept_of(rec)
    for c, a, b, sp in EDIT:
        cl = names.get(c)
        got = None
        if cl:
            got = min(cl["kept"], key=lambda k: abs(k["in"] - a))
        # the recording's edge may clip the finished vlog's first cut in and last cut out: marked, not trusted
        edge = got is not None and got.get("cut_off")
        ok_in = got is not None and (abs(got["in"] - a) <= 0.3 or (edge and 0 <= got["in"] - a <= 0.6))
        ok_out = got is not None and (abs(got["out"] - b) <= 0.3 or (edge and 0 <= b - got["out"] <= 0.6))
        check(f"{label}: clip {c} {a:g}-{b:g} s kept, in the clip's own seconds", ok_in and ok_out,
              "" if got is None else f"{got['in']}-{got['out']} of {cl['length']} s" + (" (cut off)" if edge else ""))
        if got is not None:
            check(f"{label}: clip {c} {a:g}-{b:g} s {'sped up' if sp != 1 else 'at its own speed'}",
                  got["steady"] == (sp == 1.0), f"x{got['speed']}")
    for c in ("A", "C"):
        cl = names.get(c)
        check(f"{label}: clip {c}'s length", bool(cl) and abs(cl["length"] - LENGTH[c]) <= 0.5,
              "" if not cl else str(cl["length"]))
    drop = rec.get("dropped") or []
    d_ok = len(drop) == 1 and abs(drop[0]["length"] - LENGTH["D"]) <= 0.6
    check(f"{label}: clip D played and dropped, once", d_ok, str([(x["t0"], x["length"]) for x in drop]))
    cl = names.get("A")
    g = (cl or {}).get("grid") or {}
    check(f"{label}: once-a-second readings over the clip", len(g.get("subject") or []) == int(LENGTH["A"])
          and g["motion"][0] is None and all(v is not None for v in g["motion"][1:]),
          str(len(g.get("subject") or [])))
    # every look at a clip, on its own clock
    shown = lambda ls: str([(l["in"], l["out"], "timeline" if l["timeline"] else "own") for l in ls])
    lk = (cl or {}).get("looks") or []
    own = [x for x in lk if not x["timeline"]]
    tl = [x for x in lk if x["timeline"]]
    check(f"{label}: clip A played once on its own, whole",
          len(own) == 1 and own[0]["in"] == 0 and abs(own[0]["out"] - LENGTH["A"]) <= 0.5, shown(lk))
    near = lambda ls, a, b: any(abs(x["in"] - a) <= 0.4 and abs(x["out"] - b) <= 0.4 for x in ls)
    check(f"{label}: clip A twice more as the timeline played through, at the parts kept",
          len(tl) == 2 and near(tl, 2.0, 6.0) and near(tl, 9.0, 13.0), shown(lk))
    for c, a, b, sp in EDIT[1:4]:
        ls = (names.get(c) or {}).get("looks") or []
        check(f"{label}: clip {c} on its own, then {a:g}-{b:g} s in the timeline",
              sum(not x["timeline"] for x in ls) == 1 and near([x for x in ls if x["timeline"]], a, b), shown(ls))
    dl = (drop[0] if drop else {}).get("looks") or []
    check(f"{label}: clip D looked at once, on its own", len(dl) == 1 and not dl[0]["timeline"], shown(dl))
    o = T.order_of(rec)
    check(f"{label}: three cuts in the order the clips were played, the last back to A",
          o["in_order"] == [True, True, True, False] and o["returns"] == 1 and o["opens_late"] is False, str(o))
    replay_page(rec, label)


def replay_page(rec: dict, label: str) -> None:
    from taste import replay
    s = replay.session(rec) or {}
    cl = s.get("clips") or []
    check(f"{label}: replay draws every clip in the order played, D left out",
          [c["kept"] for c in cl] == [True, True, True, False, True], str([(c["n"], c["kept"]) for c in cl]))
    check(f"{label}: replay's vlog lane takes each shot from its clip",
          [x["clip"] for x in s.get("shots") or []] == [1, 2, 3, 5, 1], str([x["clip"] for x in s.get("shots") or []]))
    wins = [w for c in cl for w in c["windows"]]
    check(f"{label}: replay has Make's rule's window beside each kept part",
          len(wins) == len(EDIT) and all(w["rule"] and abs((w["rule"][1] - w["rule"][0]) - (w["out"] - w["in"])) < 0.05
                                         for w in wins), str([w["rule"] for w in wins]))
    page = replay.page([rec])
    check(f"{label}: replay page carries its numbers and a name", "<title>How Editors Cut</title>" in page
          and page.startswith("<!doctype html>") and '"read_s"' in page and "</script" not in page.split(
              'id="data" type="application/json">')[1].split("</script>")[0], "")
    node = subprocess.run(["which", "node"], capture_output=True, text=True).stdout.strip()
    if node:
        js = page.split("<script>")[-1].split("</script>")[0]
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
            f.write(js)
        r = subprocess.run([node, "--check", f.name], capture_output=True, text=True)
        os.unlink(f.name)
        check(f"{label}: replay page's script parses", r.returncode == 0, r.stderr[-300:])


# --------------------------------------------------------------------------
# the timeline played through, a shot too short and a title card too still to read as play
# --------------------------------------------------------------------------

# (clip, in, out, speed in the edit), or a flash / a still title card of so many seconds
TIMELINE = [("A", 2.0, 6.0, 1.0), ("B", 3.0, 8.0, 1.0), ("flash", 0.6), ("C", 1.0, 7.0, 2.0), ("card", 1.5),
            ("E", 2.0, 9.0, 1.0), ("A", 9.0, 13.0, 1.0)]


def preview_tl(d: Path, files: dict[str, str]) -> tuple[str, float]:
    """The preview: each raw clip whole with a pause after it, sped up
    REC_SPEED as the editing is, then the timeline played through at the
    recording's own speed (TIMELINE) and a pause. No finished vlog is shown
    or posted: the timeline is all there is."""
    out = str(d / "previewtl.mp4")
    ins, parts, n = [], [], 0
    for i, c in enumerate("ABCDE"):
        ins += ["-i", files[c]]
        lead = ":start_mode=clone:start_duration=2" if i == 0 else ""
        parts.append(f"[{len(ins) // 2 - 1}:v]setpts=PTS/{REC_SPEED},fps={FPS},tpad=stop_mode=clone:"
                     f"stop_duration=1.5{lead},setsar=1,format=yuv420p[p{n}]")
        n += 1
    for j, item in enumerate(TIMELINE):
        tail = ",tpad=stop_mode=clone:stop_duration=2" if j == len(TIMELINE) - 1 else ""
        if item[0] == "flash":
            parts.append(f"color=c=0xc04040:s=480x270:r={FPS}:d={item[1]},setsar=1,format=yuv420p[p{n}]")
        elif item[0] == "card":
            parts.append(f"color=c=0x202030:s=480x270:r={FPS}:d={item[1]},"
                         f"drawbox=x=140:y=110:w=200:h=50:color=0xe0e0e0:t=fill,setsar=1,format=yuv420p[p{n}]")
        else:
            c, a, b, sp = item
            ins += ["-i", files[c]]
            parts.append(f"[{len(ins) // 2 - 1}:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{sp},fps={FPS}{tail},"
                         f"setsar=1,format=yuv420p[p{n}]")
        n += 1
    fc = ";".join(parts) + ";" + "".join(f"[p{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[v]"
    _ff([*ins, "-filter_complex", fc, "-map", "[v]", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "14", out])
    dur = 2 + sum(LENGTH[c] / REC_SPEED + 1.5 for c in "ABCDE") + sum(
        x[1] if len(x) == 2 else (x[2] - x[1]) / x[3] for x in TIMELINE) + 2
    return out, dur


def timeline_only(rec: dict) -> None:
    label = "timeline only"
    fin = rec.get("final") or {}
    tl_at = 20 + 2 + sum(LENGTH[c] / REC_SPEED + 1.5 for c in "ABCDE")
    check(f"{label}: the finished vlog is the timeline played through, across the flash and the title card",
          fin.get("source") == "timeline" and abs(fin.get("t0", 0) - tl_at) <= 1.0 and fin.get("cover", 0) >= 0.8,
          str(fin or rec.get("error")))
    check(f"{label}: the editing's speed against the timeline's", abs(rec.get("rate", 0) - 1 / REC_SPEED) <= 0.03,
          str(rec.get("rate")))
    names = dict(zip("ABCE", rec.get("clips") or []))
    for c, a, b, sp in [x for x in TIMELINE if len(x) == 4]:
        cl = names.get(c)
        got = min(cl["kept"], key=lambda k: abs(k["in"] - a)) if cl else None
        ok = got is not None and abs(got["in"] - a) <= 0.3 and abs(got["out"] - b) <= 0.3
        check(f"{label}: clip {c} {a:g}-{b:g} s kept", ok, "" if got is None else f"{got['in']}-{got['out']}")
    drop = rec.get("dropped") or []
    check(f"{label}: clip D played and dropped, once", len(drop) == 1 and abs(drop[0]["length"] - LENGTH["D"]) <= 0.6,
          str([(x["t0"], x["length"]) for x in drop]))
    t = (rec.get("tried") or [{}])[0]
    check(f"{label}: the record says how much of each stretch the preview showed",
          t.get("source") == "timeline" and t.get("played", 0) >= 0.8 and t.get("preview", 0) >= t.get("played", 0),
          str(rec.get("tried")))


def chain_rules() -> None:
    """The timeline playing through, from playbacks alone."""
    # viewer 0 plays the timeline through while viewer 1 starts and stops beside it
    pbs = [(0, 50), (20, 40), (50, 90), (60, 80), (90, 130)]
    view = [0, 1, 0, 1, 0]
    c = T._chains(pbs, view)
    check("chains: a viewer's run isn't broken by another viewer playing at the same time",
          [0, 2, 4] in c and [1] in c and [3] in c, str(c))
    check("chains: each viewer's own run counts as the timeline", T._back_to_back(pbs, view) == {0, 2, 4}, "")
    # a gap that opens on a cut (a flash, a title card) carries the run; one that opens on a pause doesn't
    pbs = [(0, 50), (56, 90), (110, 150)]
    cut = {0: True, 1: False}
    c = T._chains(pbs, [0, 0, 0], lambda p, i: cut[p])
    check("chains: across a gap that opens on a cut, not one that opens on a pause", c == [[0, 1], [2]], str(c))
    check("chains: no gap is bridged without being asked", T._chains(pbs, [0, 0, 0]) == [[0], [1], [2]], "")


def readout() -> None:
    """How much of a stretch the preview showed, and why it wasn't the finished vlog."""
    rng = np.random.default_rng(1)
    unit = lambda x: (x / np.linalg.norm(x, axis=-1, keepdims=True)).astype(np.float32)
    pics, other = unit(rng.normal(size=(40, 336))), unit(rng.normal(size=(20, 336)))
    bank = np.stack([pics] * 3, axis=1)
    none = np.zeros((0, 3, 336), np.float32)
    s1, s2 = T.how_seen(pics[:20], bank, none), T.how_seen(pics[:20], none, bank)
    s3 = T.how_seen(other, bank, bank)
    s4 = T.how_seen(unit(pics[:20] + other), none, bank)       # the same moments, graded or reframed (0.71 alike)
    check("readout: pictures played", s1 == {"played": 1.0, "preview": 1.0, "near": 1.0}, str(s1))
    check("readout: pictures shown only while the preview stood still", s2["played"] == 0 and s2["preview"] == 1, str(s2))
    check("readout: pictures never shown", s3 == {"played": 0.0, "preview": 0.0, "near": 0.0}, str(s3))
    check("readout: pictures shown only roughly", s4["preview"] == 0 and s4["near"] == 1, str(s4))
    row = lambda **k: {"played": 0.0, "preview": 0.0, "near": 0.0, "found": 0.0, **k}
    cases = [([], "no_stretch"), ([row()], "never_shown"), ([row(near=0.7, preview=0.1)], "looks_different"),
             ([row(preview=0.9, near=0.9, played=0.1)], "shown_still"),
             ([row(), row(preview=0.9, near=0.9, played=0.8, found=0.1)], "not_followed")]
    got = [T.why(t)[0] for t, _ in cases]
    check("readout: why, from the stretch the preview showed most of", got == [w for _, w in cases], str(got))
    h = T.habits([{"error": "the finished vlog wasn't found in the playbacks", "why": "never_shown"},
                  {"error": "no preview window found"}, {"error": "the finished vlog wasn't found in the playbacks",
                                                         "why": "never_shown"}])
    check("readout: the report counts the recordings not read, by why",
          h["not_read"] == {"never_shown": 2, "no_preview": 1}, str(h["not_read"]))


# --------------------------------------------------------------------------
# a recording like the real ones: a host on camera most of the time, two viewers
# --------------------------------------------------------------------------

DW, DH = 854, 480
SV, PV = (200, 30, 288, 162), (510, 30, 288, 162)     # source viewer (the raw clips), program viewer (the edit)
LOG = "eq=contrast=0.62:saturation=0.45:brightness=0.06"   # raw clips filmed flat...
GRADE = "eq=contrast=1.12:saturation=1.25"                  # ...graded in the edit


def viewers(d: Path, files: dict[str, str]) -> tuple[str, str, float, float]:
    """The source viewer playing each raw clip whole with a pause after it
    (flat, as filmed), the program viewer holding the edit's first frame,
    then playing the edit through (graded), both sped up REC_SPEED."""
    ins, parts = [], []
    raw_s = 2.0
    order = ["A", "B", "C", "D", "E"]
    for i, c in enumerate(order):
        ins += ["-i", files[c]]
        lead = ":start_mode=clone:start_duration=2" if i == 0 else ""
        parts.append(f"[{i}:v]setpts=PTS/{REC_SPEED},fps={FPS},{LOG},tpad=stop_mode=clone:stop_duration=1.5{lead},"
                     f"scale={SV[2]}:{SV[3]},setsar=1,format=yuv420p[s{i}]")
        raw_s += LENGTH[c] / REC_SPEED + 1.5
    tl_s = sum((b - a) / (sp * REC_SPEED) for _, a, b, sp in EDIT) + 2.0
    parts[-1] = parts[-1].replace("stop_duration=1.5", f"stop_duration={1.5 + tl_s:.3f}")
    fc = ";".join(parts) + ";" + "".join(f"[s{i}]" for i in range(len(order))) + f"concat=n={len(order)}:v=1:a=0[v]"
    src = str(d / "srcview.mp4")
    _ff([*ins, "-filter_complex", fc, "-map", "[v]", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", src])
    prog = str(d / "progview.mp4")
    _ff(["-i", str(d / "final.mp4"), "-vf", f"setpts=PTS/{REC_SPEED},fps={FPS},{GRADE},tpad=start_mode=clone:"
         f"start_duration={raw_s:.3f}:stop_mode=clone:stop_duration=2,scale={PV[2]}:{PV[3]},setsar=1,format=yuv420p",
         "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", prog])
    return src, prog, raw_s, raw_s + tl_s


def host(d: Path, dur: float, name: str) -> str:
    """Someone talking to the camera in a room: their outline moves, the room doesn't."""
    out = str(d / name)
    fc = (f"color=c=0x5d4c3e:s={DW}x{DH}:r={FPS}:d={dur},drawbox=x=40:y=60:w=200:h=300:color=0x3b2f26:t=fill,"
          f"drawbox=x=600:y=80:w=180:h=40:color=0x8a7a5a:t=fill,drawbox=x=600:y=160:w=180:h=40:color=0x7a6a4a:t=fill[bg];"
          f"color=c=0x2a3550:s=190x170:r={FPS}:d={dur}[torso];color=c=0xd9a98a:s=80x100:r={FPS}:d={dur}[head];"
          f"color=c=0x6a3030:s=26x8:r={FPS}:d={dur}[mouth];"
          f"[bg][torso]overlay=x='332+14*sin(t*1.7)':y='310+5*sin(t*2.3)'[b1];"
          f"[b1][head]overlay=x='387+16*sin(t*1.7)+6*sin(t*5)':y='205+6*sin(t*2.3)+3*sin(t*7)'[b2];"
          f"[b2][mouth]overlay=x='414+16*sin(t*1.7)':y='275+4*abs(sin(t*9))',format=yuv420p")
    _ff(["-filter_complex", fc, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", out])
    return out


def editor(d: Path, src: str, prog: str, dur: float, t_tl: float) -> str:
    """An editor's screen around the two viewers: media pool, inspector that
    flickers, a timeline whose playhead moves once the edit plays, a mouse
    wandering over everything (the viewers too)."""
    out = str(d / "editing.mp4")
    ui = (f"color=c=0x1c1c1f:s={DW}x{DH}:r={FPS}:d={dur},"
          "drawbox=x=0:y=0:w=854:h=22:color=0x2b2b30:t=fill,"
          "drawbox=x=8:y=30:w=182:h=200:color=0x26262a:t=fill,"
          "drawbox=x=16:y=40:w=78:h=44:color=0x5a5048:t=fill,drawbox=x=102:y=40:w=78:h=44:color=0x48505a:t=fill,"
          "drawbox=x=16:y=92:w=78:h=44:color=0x505a48:t=fill,drawbox=x=102:y=92:w=78:h=44:color=0x605858:t=fill,"
          "drawbox=x=16:y=144:w=78:h=44:color=0x584860:t=fill,"
          "drawbox=x=196:y=26:w=296:h=200:color=0x141416:t=fill,drawbox=x=506:y=26:w=296:h=200:color=0x141416:t=fill,"
          "drawbox=x=808:y=30:w=42:h=200:color=0x26262a:t=fill,"
          "drawbox=x=0:y=236:w=854:h=24:color=0x2b2b30:t=fill,"
          "drawbox=x=0:y=262:w=854:h=218:color=0x202024:t=fill,"
          "drawbox=x=100:y=300:w=120:h=34:color=0x3a5a7a:t=fill,drawbox=x=220:y=300:w=150:h=34:color=0x3a6a5a:t=fill,"
          "drawbox=x=370:y=300:w=90:h=34:color=0x6a5a3a:t=fill,drawbox=x=460:y=300:w=175:h=34:color=0x5a3a6a:t=fill,"
          "drawbox=x=635:y=300:w=100:h=34:color=0x3a5a7a:t=fill,drawbox=x=100:y=345:w=635:h=22:color=0x2f4a3a:t=fill")
    fc = (f"{ui}[ui];[0:v]setsar=1[sv];[1:v]setsar=1[pv];[ui][sv]overlay=x={SV[0]}:y={SV[1]}:shortest=1[u1];"
          f"[u1][pv]overlay=x={PV[0]}:y={PV[1]}[u2];"
          f"color=c=white:s=2x210:r={FPS}:d={dur}[ph];"
          f"[u2][ph]overlay=x='if(gte(t,{t_tl:.3f}),min(735,100+(t-{t_tl:.3f})*55),100)':y=264[u3];"
          f"color=c=0xe8e8e8:s=10x14:r={FPS}:d={dur}[cur];"
          f"[u3][cur]overlay=x='420+380*sin(t*0.9)':y='240+200*sin(t*1.3)'[u4];"
          f"color=c=0x9ab0d0:s=36x8:r={FPS}:d={dur}[ins];"
          f"[u4][ins]overlay=x=812:y='60+40*mod(floor(t/3),3)',format=yuv420p")
    _ff(["-i", src, "-i", prog, "-filter_complex", fc, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", out])
    return out


def davinci(d: Path, files: dict[str, str]) -> tuple[str, float, float]:
    """The host for 30 s, the editor's screen up to clip D, the host again
    for 20 s, the rest of the editing, the host for 15 s, then the graded
    vlog full screen. -> (path, when the finished vlog starts, when D played)."""
    src, prog, raw_s, end_s = viewers(d, files)
    ed = editor(d, src, prog, end_s + 2.0, raw_s)
    split = 2.0 + sum(LENGTH[c] / REC_SPEED + 1.5 for c in ("A", "B", "C"))
    h1, h2, h3 = host(d, 30, "h1.mp4"), host(d, 20, "h2.mp4"), host(d, 15, "h3.mp4")
    fc = (f"[0:v]setsar=1[a];[1:v]trim=0:{split:.3f},setpts=PTS-STARTPTS,setsar=1[b];[2:v]setsar=1[c];"
          f"[3:v]trim={split:.3f},setpts=PTS-STARTPTS,setsar=1[e];[4:v]setsar=1[f];"
          f"[5:v]{GRADE},scale={DW}:{DH},setsar=1,fps={FPS},format=yuv420p[g];"
          f"[a][b][c][e][f][g]concat=n=6:v=1:a=0,format=yuv420p[v]")
    out = str(d / "davinci.mp4")
    _ff(["-i", h1, "-i", ed, "-i", h2, "-i", ed, "-i", h3, "-i", str(d / "final.mp4"), "-filter_complex", fc,
         "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", out])
    return out, 30 + 20 + 15 + end_s + 2.0, 30 + 20 + split


def two_viewers(rec: dict, final_at: float, d_at: float) -> None:
    label = "two viewers"
    want = [SV[0] / DW, SV[1] / DH, SV[2] / DW, SV[3] / DH]
    pv = rec.get("preview") or [0, 0, 0, 0]
    check(f"{label}: both viewers, not the host on camera", len(rec.get("previews") or []) == 2,
          str(rec.get("previews") or rec.get("error")))
    check(f"{label}: the preview is the source viewer the raw clips played in",
          all(abs(a - b) <= 0.03 for a, b in zip(pv, want)), f"{pv} vs {[round(x, 3) for x in want]}")
    fin = rec.get("final") or {}
    check(f"{label}: the finished vlog shown at the end, the host before it left out",
          fin.get("source") == "shown" and abs(fin.get("t0", 0) - final_at) <= 1.0 and fin.get("cover", 0) >= 0.9,
          str(fin or rec.get("error")))
    check(f"{label}: the recording's speed", abs(rec.get("rate", 0) - 1 / REC_SPEED) <= 0.03, str(rec.get("rate")))
    clips = rec.get("clips") or []
    names = dict(zip("ABCE", clips))
    for c, a, b, sp in EDIT:
        cl = names.get(c)
        got = min(cl["kept"], key=lambda k: abs(k["in"] - a)) if cl else None
        edge = got is not None and got.get("cut_off")
        # flat clips against a graded vlog: a sped-up pan is placed within 0.4 s
        ok = got is not None and abs(got["in"] - a) <= 0.4 and (abs(got["out"] - b) <= 0.4 or (edge and 0 <= b - got["out"] <= 0.6))
        check(f"{label}: clip {c} {a:g}-{b:g} s kept, through the grade", ok,
              "" if got is None else f"{got['in']}-{got['out']} of {cl['length']} s" + (" (cut off)" if edge else ""))
    drop = rec.get("dropped") or []
    check(f"{label}: clip D played and dropped, once, after the host's second talk",
          len(drop) == 1 and abs(drop[0]["length"] - LENGTH["D"]) <= 0.6 and abs(drop[0]["t0"] - d_at) <= 1.0,
          str([(x["t0"], x["length"]) for x in drop]))
    tl = [x for x in ((names.get("A") or {}).get("looks") or []) if x["timeline"]]
    near = lambda ls, a, b: any(abs(x["in"] - a) <= 0.4 and abs(x["out"] - b) <= 0.4 for x in ls)
    check(f"{label}: the edit played back in the program viewer lands on clip A's clock",
          len(tl) == 2 and near(tl, 2.0, 6.0) and near(tl, 9.0, 13.0),
          str([(x["in"], x["out"]) for x in tl]))
    o = T.order_of(rec) if clips else {}
    check(f"{label}: three cuts in the order the clips were played, the last back to A",
          o.get("in_order") == [True, True, True, False] and o.get("returns") == 1, str(o))


# --------------------------------------------------------------------------
# the learner, on made-up records
# --------------------------------------------------------------------------

def made_record(rng: np.random.Generator, creator: str, n_clips: int, how: str = "settle") -> dict:
    """Clips with random movement and subject. `settle`: each editor's
    window starts just after the camera settles (a calm stretch after a
    swing). `random`: the window sits anywhere, whatever the clip shows.
    `start`: it always starts where the playback did (an editor who
    scrubbed to the part they wanted, then pressed play). `preroll`: it
    starts just past ROOM, the first place a window can be learnt from (an
    editor who pressed play a beat early)."""
    clips = []
    for _ in range(n_clips):
        L = float(rng.integers(8, 16))
        n = int(L)
        mot = rng.uniform(5, 30, n)
        sub = rng.uniform(0.2, 0.8, n)
        edge = rng.uniform(0, 0.5, n)
        w = float(rng.integers(2, 4))
        k = int(rng.integers(2, n - int(w) - 1))
        if how == "settle":
            mot[k - 1] = 60.0                      # a swing...
            mot[k: k + int(w)] = rng.uniform(1, 4, int(w))   # ...then it settles: the editor cuts in here
            a = float(k) + 0.05
        elif how == "random":
            a = float(rng.uniform(0, L - w))
        elif how == "preroll":
            a = T.ROOM[0] + float(rng.uniform(0, 0.2))
        else:
            a = 0.0
        grid = {"motion": [None] + [round(float(x), 2) for x in mot[1:]], "subject": sub.round(3).tolist(),
                "edge": edge.round(3).tolist()}
        clips.append({"length": L, "kept": [{"in": a, "out": a + w, "steady": True}], "grid": grid})
    return {"v": T.VERSION, "id": creator, "creator": creator, "clips": clips, "dropped": []}


def learner() -> None:
    rng = np.random.default_rng(3)
    recs = [made_record(rng, f"creator{i}", 30) for i in range(10)]
    rep = T.evaluate(recs)
    r = rep.get("rank") or {}
    print(f"  ranks: {r}, gain {rep.get('gain')} ({rep.get('gain_low')}..{rep.get('gain_high')})")
    check("learner: finds 'cut in as the camera settles' on unseen creators, past the rule",
          r.get("model", 0) > max(r.get("rule", 1), r.get("middle", 1)) + 0.1 and T.wins(rep))
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d) / "recs"
        for x in recs:
            T.save(x, folder / f"{x['id']}.json")
        mp = Path(d) / "m.json"
        model = T.train(folder, mp, Path(d) / "r.md", log=lambda s: None)
        check("learner: trusted once it wins", bool(model and model["trusted"]))
        # Make: a clip whose camera settles at 6 s; the rule would take the busy second at 2
        mot = [None, 10, 70, 10, 8, 60, 2, 2, 2, 9, 8, 10]
        clip = {"signals": {"motion": [0.0] + mot[1:], "subject": [0.5] * 12, "edge": [0.1] * 12}}
        a = T.place(clip, 0.0, 12.0, 3.0, 0.6, 12.0, model=model)
        check("Make: the window starts as the camera settles", a is not None and 5.5 <= a <= 6.6, str(a))
        untrusted = dict(model, trusted=False)
        check("Make: an untrusted scorer leaves the rule alone",
              T.place(clip, 0.0, 12.0, 3.0, 0.6, 12.0, model=untrusted) is None)
        # select.window asks it, and VIBECUT_CUTS=0 keeps the rule
        from web.backend import select
        from web.backend import storyboard as sb
        old = T.MODEL
        T.MODEL = mp
        T._cache.clear()
        try:
            from datetime import datetime
            s = sb.Shot(id="c1:0", clip_id="c1", clip_name="IMG_1.MOV", index=0, start=0.0, end=12.0, thumb="",
                        quality=0.8, aesthetic=None, utility=False, when=datetime(2026, 11, 1, 12), gps=None,
                        labels={}, faces=0, face_area=0.0, activity=5.0, vec=np.zeros(4, dtype=np.float32))
            clips = {"c1": clip}
            got = select.window(clips, s, 3.0)
            check("Make: select.window takes the editors' window", 5.5 <= got[0] <= 6.6, str(got))
            os.environ["VIBECUT_CUTS"] = "0"
            rule = select.window(clips, s, 3.0)
            check("Make: VIBECUT_CUTS=0 keeps the rule's window", not 5.5 <= rule[0] <= 6.6, str(rule))
        finally:
            os.environ.pop("VIBECUT_CUTS", None)
            T.MODEL = old
            T._cache.clear()
    # windows that say nothing about the clip: never trusted, whatever the rules score
    say = {"random": "at random", "start": "where playback started", "preroll": "a beat after playback started"}
    for how in ("random", "start", "preroll"):
        rep0 = T.evaluate([made_record(rng, f"{how}{i}", 40, how) for i in range(20)])
        r0 = rep0.get("rank") or {}
        check(f"learner: windows placed {say[how]} teach nothing, and aren't trusted",
              (not r0 or abs(r0.get("model", 0) - 0.5) < 0.03) and not T.wins(rep0),
              f"{rep0.get('choices')} choices, {r0}, gain {rep0.get('gain')} ({rep0.get('gain_low')}..)")
    recs2 = [made_record(rng, f"r{i}", 3) for i in range(3)]
    rep2 = T.evaluate(recs2)
    check("learner: too few creators is never trusted", not T.wins(rep2), str(rep2.get("creators")))


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        files = raw(d)
        print("a recording with the finished vlog at its end")
        path = recording(d, files, True, "rec.mp4")
        rec = T.read_video(path, id="T900", creator="someone", log=lambda s: print("   ", s))
        check("the finished vlog is the one shown at the end",
              (rec.get("final") or {}).get("source") == "shown" and (rec.get("final") or {}).get("t0", 0) > 50,
              str(rec.get("final") or rec.get("error")))
        reader(rec, "shown")
        print("a recording without it, the vlog posted on its own")
        path2 = recording(d, files, False, "rec2.mp4")
        rec2 = T.read_video(path2, id="T901", creator="someone", final_path=str(d / "final.mp4"),
                            log=lambda s: print("   ", s))
        check("the finished vlog is the posted one", (rec2.get("final") or {}).get("source") == "posted",
              str(rec2.get("final") or rec2.get("error")))
        reader(rec2, "posted")
        print("a recording like the real ones: a host on camera most of the time, two viewers, a graded vlog")
        path4, final_at, d_at = davinci(d, files)
        rec4 = T.read_video(path4, id="T903", creator="someone", log=lambda s: print("   ", s))
        two_viewers(rec4, final_at, d_at)
        print("the timeline played through is all there is, a flash and a title card in it")
        path5 = recording(d, files, False, "rec5.mp4", prev=preview_tl(d, files))
        rec5 = T.read_video(path5, id="T904", creator="someone", log=lambda s: print("   ", s))
        timeline_only(rec5)
        print("a posted vlog whose clips never played in the preview")
        other = str(d / "other.mp4")
        _ff(["-f", "lavfi", "-i", f"life=s=480x270:mold=10:r={FPS}:ratio=0.1:seed=3:death_color=#203040:"
             "life_color=#c0a060", "-f", "lavfi", "-i", f"cellauto=s=480x270:rule=110:r={FPS}:seed=3",
             "-f", "lavfi", "-i", f"life=s=480x270:r={FPS}:ratio=0.3:seed=5:death_color=#402020:life_color=#80d0f0",
             "-filter_complex",
             "[0:v]trim=0:8,setpts=PTS-STARTPTS,format=yuv420p[a];[1:v]trim=0:8,setpts=PTS-STARTPTS,format=yuv420p[b];"
             "[2:v]trim=0:8,setpts=PTS-STARTPTS,format=yuv420p[c];[a][b][c]concat=n=3:v=1:a=0[v]",
             "-map", "[v]", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", other])
        rec6 = T.read_video(path2, id="T905", creator="someone", final_path=other, log=lambda s: print("   ", s))
        check("a vlog never played: not matched, and the record says its pictures never showed",
              "error" in rec6 and rec6.get("why") == "never_shown" and not rec6.get("clips"),
              f"{rec6.get('why')} {rec6.get('tried')}")
        print("a video that isn't a screen recording")
        rec3 = T.read_video(files["A"], id="T902", creator="someone", log=lambda s: None)
        check("no editor's screen, no record of moves", "error" in rec3 and not rec3.get("clips"), rec3.get("error", ""))
    print("the finished vlog a description links")
    from taste.collect import final_link
    desc = ("Gear: https://amzn.to/x\nMy last video https://www.youtube.com/watch?v=aaaaaaaaaaa is about cameras\n"
            "Watch the final vlog here: https://youtu.be/1zbjKdgYW4c\n")
    check("a 'final vlog' line's link, not the gear or another video",
          final_link(desc, "https://www.youtube.com/watch?v=pzj0Ijk_nTk") == "https://youtu.be/1zbjKdgYW4c")
    check("上期's documentary on Bilibili", final_link("上期纪录片 https://www.bilibili.com/video/BV1nNNgztEnV/",
          "https://www.bilibili.com/video/BV14KoYB2EYe/") == "https://www.bilibili.com/video/BV1nNNgztEnV")
    check("never the tutorial itself, and nothing when nothing's named",
          final_link("this vlog https://youtu.be/pzj0Ijk_nTk", "https://www.youtube.com/watch?v=pzj0Ijk_nTk") is None
          and final_link("subscribe https://youtu.be/abcdefghijk", "x") is None)
    print("the timeline's runs, and the readout")
    chain_rules()
    readout()
    print("the learner")
    learner()
    print(f"\n{len(failures)} failed" if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
