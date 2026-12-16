"""Manual editing, iteration 1 of the manual-editor protocol
(docs/editor/): the numbers behind the music's fade handles, multi-select
delete, and copy / cut / paste of shots.

Every check is built into an otherwise identical edit and measured:

- split / trim (the protocol's own examples): a 10 s shot split at 4 s is
  4 + 6 s over the right source seconds, no gap; trimmed 2 s at the start
  and 1 s at the end it is 7 s, and dragging it out again restores it;
- music fades: a constant tone under a 10 s edit with a 2 s fade in and a
  3 s fade out starts at nothing, is full from 2 s, holds in the middle,
  starts down at 7 s and ends at nothing; the same envelope is in the
  exported file; undo / redo; no fade_in on an older board = the 2 s fade
  out every edit always had;
- the Audio tab's /api/music/fades is one turn, held to half the edit;
- several shots deleted at once are one turn, one Undo;
- paste: a copy lands before / after another shot, the original stays; a
  cut moves it; nothing else on the board changes.

    python tests/test_manual_editing.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TMP = Path(tempfile.mkdtemp(prefix="vibecut-manual-"))
os.environ["VIBECUT_CACHE"] = str(TMP / "cache")
os.environ["VIBECUT_EXPORTS"] = str(TMP / "out")
os.environ.setdefault("VIBECUT_BED", "0")

from web.backend import audiomix as am  # noqa: E402
from web.backend import board as bd  # noqa: E402
from web.backend import export  # noqa: E402
from web.backend import timeline  # noqa: E402

SR = am.SR
failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def rms(x: np.ndarray, a: float, b: float) -> float:
    s = x[int(a * SR):int(b * SR), 0]
    return float(np.sqrt((s ** 2).mean())) if len(s) else 0.0


def shot(cid: str, dur: float = 10.0) -> dict:
    return {"id": cid, "name": f"{cid}.MOV", "capture_time": None, "gps": None, "duration": dur,
            "shots": [{"index": 0, "start": 0.0, "end": dur, "thumb": "shot000.jpg", "best_t": dur / 2,
                       "quality": 0.6, "aesthetic": None, "utility": False, "labels": [["x", 0.8]],
                       "faces": 0, "face_area": 0.0, "embedding": [1.0] + [0.0] * 7}]}


def main() -> int:
    A, B, C = TMP / "a.mov", TMP / "b.mov", TMP / "c.mov"
    for p, lum in ((A, 60), (B, 130), (C, 200)):
        # silent pictures: whatever is heard in the mix is the music
        ff("-f", "lavfi", "-i", f"color=c=0x{lum:02x}{lum:02x}{lum:02x}:s=320x180:r=30:d=10",
           "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "10",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(p))
    song = TMP / "tone.wav"   # a constant-amplitude tone, longer than the edit
    ff("-f", "lavfi", "-i", "sine=f=440:d=30:sample_rate=48000", "-ac", "2", str(song))
    clips = {k: {"id": k, "path": str(p), "duration": 10.0, "width": 320, "height": 180}
             for k, p in (("A", A), ("B", B), ("C", C))}
    cat = bd.Catalog.from_clips([shot("A"), shot("B"), shot("C")])
    option = {"key": "o", "name": "One", "summary": "", "beats": [{"title": "All", "detail": "", "shots": [
        {"id": "A:0", "start": 0.0, "end": 10.0}]}]}
    mk = lambda d: {"options": [option]}  # noqa: E731
    s = bd.Session()
    s.add({"kind": "chat", "text": "go", "ops": [], "direction": {"text": "go"}}, cat, mk)
    s.add({"kind": "direct", "text": "pick", "ops": [{"op": "choose_option", "option": "o"}]}, cat, mk)

    def items():
        return timeline.layout(s.board)

    def do(*ops):
        return s.add({"kind": "direct", "text": "t", "ops": list(ops)}, cat, mk)

    def undo(t):
        s.toggle(t.id, cat, mk)

    def spans():
        return [(round(x["seq_start"], 3), round(x["seq_end"], 3), round(x["src_start"], 3), round(x["src_end"], 3))
                for x in items()]

    print("split a 10 s shot at 4 s")
    t = do({"op": "split", "shot": "A:0", "at": 4.0})
    check("4 s then 6 s, over source 0–4 and 4–10, no gap", spans() == [(0, 4, 0, 4), (4, 10, 4, 10)], str(spans()))
    undo(t)
    check("undo: one 10 s shot", spans() == [(0, 10, 0, 10)], str(spans()))
    undo(t)
    check("redo: split again", len(items()) == 2, str(spans()))
    undo(t)

    print("trim 2 s off the start and 1 s off the end")
    t1 = do({"op": "trim", "shot": "A:0", "edge": "in", "to": 2.0})
    t2 = do({"op": "trim", "shot": "A:0", "edge": "out", "to": 9.0})
    check("7 s over source 2–9", spans() == [(0, 7, 2, 9)], str(spans()))
    t3 = do({"op": "trim", "shot": "A:0", "edge": "in", "to": 0.0})
    check("dragging the start back out restores the footage", spans() == [(0, 9, 0, 9)], str(spans()))
    for x in (t3, t2, t1):
        undo(x)
    check("undo: as filmed", spans() == [(0, 10, 0, 10)])

    print("music fades")
    tm = do({"op": "set_music", "track": "t1", "in": 0.0, "gain": 0.5, "original": 1.0})
    old = export.music_spec(str(song), s.board["music"])
    check("an older board: no fade in, the 2 s fade out as always", old["fade_in"] == 0.0 and old["fade_out"] == 2.0, str(old))
    tf = do({"op": "set_music", **s.board["music"], "fade_in": 2.0, "fade_out": 3.0})
    check("the turn says it in words", [ln["text"] for ln in tf.lines] ==
          ["Music fades in over 2s (was 0s)", "Music fades out over 3s (was 2s)"], str(tf.lines))
    spec = export.music_spec(str(song), s.board["music"])
    sp = export.spans(items())
    buf, _ = am.render(sp, clips, music=spec)
    full = rms(buf, 4.0, 6.0)
    check("the middle holds the music's level, flat", full > 0.01 and abs(rms(buf, 3.0, 4.0) / rms(buf, 5.5, 6.5) - 1) < 0.01,
          f"{full:.4f}")
    check("it starts at nothing", rms(buf, 0.0, 0.05) < 0.03 * full, f"{rms(buf, 0, 0.05):.4f}")
    check("halfway through the fade in it is at half", abs(rms(buf, 0.95, 1.05) / full - 0.5) < 0.05,
          f"{rms(buf, 0.95, 1.05) / full:.3f}")
    check("full from 2 s", abs(rms(buf, 2.0, 2.5) / full - 1) < 0.02, f"{rms(buf, 2.0, 2.5) / full:.3f}")
    check("still full just before 7 s", abs(rms(buf, 6.5, 6.95) / full - 1) < 0.02, f"{rms(buf, 6.5, 6.95) / full:.3f}")
    check("down by half at 8.5 s", abs(rms(buf, 8.45, 8.55) / full - 0.5) < 0.05, f"{rms(buf, 8.45, 8.55) / full:.3f}")
    check("it ends at nothing", rms(buf, 9.95, 10.0) < 0.03 * full, f"{rms(buf, 9.95, 10):.4f}")
    env = am.music_fades(10 * SR, {"fade_in": 8, "fade_out": 8})
    check("fades longer than the edit never cross (each held to half)", env.max() <= 1.0 and env[5 * SR] > 0.98,
          f"{env[5 * SR]:.3f}")

    print("…in the exported file")
    job = export.create(items(), clips, "fades", str(song), mix=s.board["music"], want="wide")
    export._run(job)
    check("export finished", job.stage == "done", f"{job.stage} {job.error or ''}")
    if job.stage == "done":
        p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(job.path), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                           capture_output=True, check=True)
        got = np.frombuffer(p.stdout, np.float32).reshape(-1, 2)
        mid = rms(got, 4.0, 6.0)
        check("the file starts silent and rises", rms(got, 0.0, 0.1) < 0.1 * mid and abs(rms(got, 0.95, 1.05) / mid - 0.5) < 0.08,
              f"{rms(got, 0, 0.1) / mid:.3f} / {rms(got, 0.95, 1.05) / mid:.3f}")
        check("…and falls to silence at its end", abs(rms(got, 8.45, 8.55) / mid - 0.5) < 0.08 and rms(got, 9.9, 10.0) < 0.1 * mid,
              f"{rms(got, 8.45, 8.55) / mid:.3f} / {rms(got, 9.9, 10) / mid:.3f}")
    undo(tf)
    check("undo: the fades as they were", export.music_spec(str(song), s.board["music"])["fade_in"] == 0.0)
    undo(tf)
    check("redo: back again", export.music_spec(str(song), s.board["music"])["fade_out"] == 3.0)
    undo(tf)

    print("through the Audio tab (/api/music/fades)")
    from fastapi.testclient import TestClient
    from web.backend import app as AP
    from web.backend import projects as pj
    AP.SESSION = s
    AP.CATALOG["cat"] = cat
    AP._make_proposals = mk
    AP._session = lambda: {"turns": len(AP.SESSION.turns)}
    AP._save = lambda: None
    AP.PROJECT["p"] = pj.Project(id="manual", name="Manual")
    c = TestClient(AP.app)
    n = len(s.turns)
    r = c.post("/api/music/fades", json={"fade_in": 1.5})
    check("one turn, fade in 1.5 s, fade out left alone", r.status_code == 200 and len(s.turns) == n + 1
          and s.board["music"]["fade_in"] == 1.5 and "fade_out" not in s.board["music"], r.text)
    r = c.post("/api/music/fades", json={"fade_out": 30})
    check("held to half the edit (5 s)", r.status_code == 200 and s.board["music"]["fade_out"] == 5.0, str(s.board["music"]))
    print("slide the song under the edit (/api/music/start)")
    from types import SimpleNamespace
    keep_track = AP._track
    AP._track = lambda: SimpleNamespace(duration=30.0, path=str(song), id="t1")
    n = len(s.turns)
    r = c.post("/api/music/start", json={"at": 12.5})
    check("one turn, the song from 12.5 s, the fades kept", r.status_code == 200 and len(s.turns) == n + 1
          and s.board["music"]["in"] == 12.5 and s.board["music"]["fade_in"] == 1.5, str(s.board["music"]))
    check("the mix reads the song from there", export.music_spec(str(song), s.board["music"])["in"] == 12.5,
          str(export.music_spec(str(song), s.board["music"])))
    ts1 = s.turns[-1]
    r = c.post("/api/music/start", json={"at": 99})
    check("never past the song's last second (29 s), and it says the song ends first",
          s.board["music"]["in"] == 29.0 and "ends before" in s.turns[-1].reply, s.turns[-1].reply)
    undo(s.turns[-1]); undo(ts1)
    check("undo: from its start again", float(s.board["music"].get("in") or 0) == 0.0)
    AP._track = keep_track
    undo(s.turns[-3]); undo(s.turns[-4])
    undo(tm)
    r = c.post("/api/music/fades", json={"fade_in": 1})
    check("no music: refused, said why", r.status_code == 409 and "no music" in r.json()["detail"], r.text)

    print("several shots at once, copy / cut / paste")
    t3s = do({"op": "split", "shot": "A:0", "at": 5.0}, {"op": "add_shot", "shot": "B:0", "start": 0, "end": 5},
             {"op": "add_shot", "shot": "C:0", "start": 0, "end": 5})
    keys = [x["key"] for x in items()]
    check("three 5 s shots", len(keys) == 4 and abs(items()[-1]["seq_end"] - 20) < 1e-3, str(spans()))
    keys = keys[:2] + keys[2:]
    a0, a1, b0, c0 = keys
    n = len(s.turns)
    td = do({"op": "drop_shot", "shot": a1}, {"op": "drop_shot", "shot": b0})
    check("deleting two shots is one turn: 10 s left, the rest moved up",
          len(s.turns) == n + 1 and [x["key"] for x in items()] == [a0, c0] and abs(items()[-1]["seq_end"] - 10) < 1e-3,
          str(spans()))
    undo(td)
    check("one Undo brings both back", [x["key"] for x in items()] == keys)
    tp = do({"op": "duplicate_shot", "shot": c0, "before": a0})
    it = items()
    check("paste before the first shot: the copy opens, the original stays last",
          it[0]["shot_id"] == "C:0" and it[-1]["key"] == c0 and len(it) == 5 and it[0]["key"] != c0, str([x["key"] for x in it]))
    check("…the edit longer by exactly the shot", abs(it[-1]["seq_end"] - 25) < 1e-3)
    undo(tp)
    tp = do({"op": "duplicate_shot", "shot": a0, "after": b0})
    check("paste after another shot", [x["shot_id"] for x in items()] == ["A:0", "A:0", "B:0", "A:0", "C:0"],
          str([x["key"] for x in items()]))
    undo(tp)
    tc = do({"op": "move_shot", "shot": c0, "beat": items()[0]["beat_id"], "after": a0})
    check("cut and paste moves it, nothing copied", [x["key"] for x in items()] == [a0, c0, a1, b0], str([x["key"] for x in items()]))
    undo(tc)
    bad = do({"op": "duplicate_shot", "shot": a0, "after": "nope"})
    check("a paste onto a shot that isn't there is refused", bool(bad.skipped) and [x["key"] for x in items()] == keys,
          str(bad.skipped))
    undo(t3s)

    print("markers")
    from web.backend import timeline as tlm
    tk = do({"op": "add_marker", "at": 3.5, "name": "drop"})
    mk_ = s.board.get("markers") or []
    check("M puts a named marker at 3.5 s, one turn, said in words",
          len(mk_) == 1 and mk_[0]["at"] == 3.5 and any("Marker at 0:03.50" in ln["text"] for ln in tk.lines), str(tk.lines))
    built = tlm.build(s.board, {}, None)
    check("…the playhead sticks to it (a snap target, typed marker)",
          any(x["type"] == "marker" and x["t"] == 3.5 for x in built["targets"]) and built["markers"][0]["name"] == "drop")
    tm2 = do({"op": "add_marker", "at": 1.0})
    check("markers are kept in time order", [m["at"] for m in s.board["markers"]] == [1.0, 3.5])
    ts_ = do({"op": "split", "shot": "A:0", "at": 6.0})
    check("cutting a shot leaves the markers where they are", [m["at"] for m in s.board["markers"]] == [1.0, 3.5])
    undo(ts_)
    te = do({"op": "edit_marker", "marker": mk_[0]["id"], "at": 4.0})
    check("dragged to 4 s", [m["at"] for m in s.board["markers"]] == [1.0, 4.0], str(te.lines))
    td_ = do({"op": "drop_marker", "marker": mk_[0]["id"]})
    check("deleted", [m["at"] for m in s.board["markers"]] == [1.0])
    undo(td_); undo(te)
    check("undo brings it back where it was", [m["at"] for m in s.board["markers"]] == [1.0, 3.5])
    undo(tm2); undo(tk)
    check("all undone: no markers on the board", "markers" not in s.board)
    bad = do({"op": "drop_marker", "marker": "nope"})
    check("a marker that isn't there is refused", bool(bad.skipped))

    print("a cut put together by hand: clips onto an empty timeline (Edit it myself)")
    h = bd.Session()
    hand = lambda *ops: h.add({"kind": "direct", "text": "t", "ops": list(ops)}, cat, mk)  # noqa: E731
    t1 = hand({"op": "add_shot", "shot": "A:0"})
    t2 = hand({"op": "add_shot", "shot": "B:0"})
    t3 = hand({"op": "add_shot", "shot": "C:0"})
    order = lambda: [x["key"] for x in timeline.layout(h.board)] if h.board else []  # noqa: E731
    check("three clips, in the order added, nothing skipped",
          order() == ["A:0", "B:0", "C:0"] and not (t1.skipped or t2.skipped or t3.skipped), str(order()))
    check("one part, called Part 1", [b["title"] for b in h.board["beats"]] == ["Part 1"])
    check("no part id written on the op (a replay would look for it)", "beat" not in t1.ops[0])
    h.replay(cat, mk)
    check("replayed from the log: the same cut", order() == ["A:0", "B:0", "C:0"], str(order()))
    h.toggle(t1.id, cat, mk)
    check("undo the first clip: the other two stay", order() == ["B:0", "C:0"], str(order()))
    h.toggle(t1.id, cat, mk)
    check("redo: back in place", order() == ["A:0", "B:0", "C:0"], str(order()))
    two = bd.Session()
    two.add({"kind": "direct", "text": "t", "ops": [{"op": "add_shot", "shot": "C:0"}, {"op": "add_shot", "shot": "A:0"}]}, cat, mk)
    two.replay(cat, mk)
    check("several clips in one turn onto an empty timeline replay the same",
          [x["key"] for x in timeline.layout(two.board)] == ["C:0", "A:0"])

    print("several shots dragged together (one turn of move_shot ops, before the same shot)")
    tb = hand({"op": "move_shot", "shot": "A:0", "before": "C:0", "beat": h.board["beats"][0]["id"]},
              {"op": "move_shot", "shot": "B:0", "before": "C:0", "beat": h.board["beats"][0]["id"]})
    check("the block keeps its own order", order() == ["A:0", "B:0", "C:0"], str(order()))
    tc_ = hand({"op": "move_shot", "shot": "A:0", "beat": h.board["beats"][0]["id"]},
               {"op": "move_shot", "shot": "B:0", "beat": h.board["beats"][0]["id"]})
    check("to the end: C, then A and B in their order", order() == ["C:0", "A:0", "B:0"], str(order()))
    h.toggle(tc_.id, cat, mk)
    check("one undo puts the whole block back", order() == ["A:0", "B:0", "C:0"], str(order()))
    h.toggle(tb.id, cat, mk)

    print()
    if failures:
        print(f"{len(failures)} failed: {', '.join(failures)}")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
