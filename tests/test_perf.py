"""Doing the same work once must not change an answer.

- The memo: the same key gives back what was made, another key makes again,
  `VIBECUT_PERF=0` makes every time.
- The session: a new turn played onto the board as it stands, the latest
  turn undone and brought back, each against a session that replays its
  whole log every time (the control). And when what a replay reads besides
  the log changes (the stamp), the whole log is replayed again.
- A clip's reading follows its content: the same file under another path
  takes the first reading over (no decode); a different file doesn't.

    python tests/test_perf.py
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="vibecut-perf-"))
os.environ.setdefault("VIBECUT_CACHE", str(TMP / "cache"))
os.environ.setdefault("VIBECUT_EXPORTS", str(TMP / "out"))
os.environ.setdefault("VIBECUT_BED", "0")
os.environ["VIBECUT_PERF"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def clip(path: Path, dur: float, colour: str) -> str:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=320x180:r=30:d={dur}",
                    "-f", "lavfi", "-i", f"sine=f=330:d={dur}:r=16000", "-vf", f"drawbox=c={colour}:t=fill:w=120:h=60",
                    "-c:v", "libx264", "-g", "30", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)
    return str(path)


def main() -> int:
    from web.backend import board as bd, indexer, perf

    print("the memo")
    made: list[int] = []
    m = perf.Memo("test", 2)

    def make(v):
        return lambda: (made.append(v), {"v": v})[1]
    a = m.get("a", make(1))
    check("the same key gives back what was made, without making again", m.get("a", make(1)) is a and made == [1], str(made))
    check("another key makes again", m.get("b", make(2))["v"] == 2 and made == [1, 2])
    m.get("c", make(3))
    m.get("a", make(4))
    check("the oldest is let go when it is full", made == [1, 2, 3, 4], str(made))
    os.environ["VIBECUT_PERF"] = "0"
    m.get("a", make(5)), m.get("a", make(5))
    check("switched off: made every time", made[-2:] == [5, 5], str(made))
    os.environ["VIBECUT_PERF"] = "1"
    check("equal content has one name, different content another",
          perf.digest({"a": 1, "b": {2, 3}}) == perf.digest({"b": {3, 2}, "a": 1}) != perf.digest({"a": 1, "b": {2, 4}}))

    print("the session, against one that replays its whole log")
    shots = {f"c{i}:0": bd.CatShot(id=f"c{i}:0", clip_id=f"c{i}", clip_name=f"c{i}", start=0.0, end=4.0, thumb="", labels={})
             for i in range(5)} if hasattr(bd, "CatShot") else None
    cat = bd.Catalog(shots=shots) if shots else None
    if cat is None:
        # build the catalogue the way the app does, from clip records
        recs = [{"id": f"c{i}", "name": f"c{i}.mov", "duration": 4.0, "capture_time": f"2026-09-20T08:0{i}:00",
                 "shots": [{"index": 0, "start": 0.0, "end": 4.0, "thumb": "shot000.jpg", "labels": [], "quality": 0.5,
                            "best_t": 1.0, "hist": [1 / 64] * 64, "activity": 5.0, "embedding": []}]} for i in range(5)]
        cat = bd.Catalog.from_clips(recs)
    ids = list(cat.shots)
    snap = {"option": "made", "name": "v", "structure": "s",
            "beats": [{"id": "m1", "title": "One", "detail": "", "shots": [{"id": i, "start": 0.0, "end": 3.0} for i in ids[:3]]},
                      {"id": "m2", "title": "Two", "detail": "", "shots": [{"id": i, "start": 0.0, "end": 3.0} for i in ids[3:]]}]}
    props = lambda d: None     # noqa: E731 -- no proposals: the board comes from a snapshot
    stamp = {"v": 1}
    fast, slow = bd.Session(), bd.Session()
    fast.stamp = lambda: ((stamp["v"],), ())
    plays = {"fast": 0, "slow": 0}
    for name, s in (("fast", fast), ("slow", slow)):
        orig = s._play

        def counted(*a, _o=orig, _n=name, **k):
            plays[_n] += 1
            return _o(*a, **k)
        s._play = counted

    def both(fn):
        fn(fast), fn(slow)

    def same(what: str) -> None:
        check(what, json.dumps(fast.board, sort_keys=True) == json.dumps(slow.board, sort_keys=True)
              and [(t.id, t.undone, t.skipped, t.lines) for t in fast.turns] == [(t.id, t.undone, t.skipped, t.lines) for t in slow.turns])

    turn = lambda ops: {"kind": "edit", "text": "t", "ops": copy.deepcopy(ops)}     # noqa: E731
    both(lambda s: s.add(turn([{"op": "choose_option", "option": "made", "snapshot": snap}]), cat, props))
    same("a video is made: the same board")
    both(lambda s: s.add(turn([{"op": "set_shot", "shot": ids[1], "mute": True}]), cat, props))
    both(lambda s: s.add(turn([{"op": "drop_shot", "shot": ids[2]}]), cat, props))
    both(lambda s: s.add(turn([{"op": "drop_shot", "shot": "nope"}]), cat, props))
    same("three edits, one of them refused: the same board and the same lines")
    check("…and each new turn was played once, not the whole log again", plays["fast"] == 4 and plays["slow"] == 1 + 2 + 3 + 4, str(plays))
    last = fast.turns[-2].id
    both(lambda s: s.toggle(fast.turns[-1].id, cat, props))
    both(lambda s: s.toggle(last, cat, props))
    same("the two latest turns undone")
    check("…by going back, with nothing played", plays["fast"] == 4, str(plays))
    check("control: the dropped shot is back", any(e["id"] == ids[2] for b in fast.board["beats"] for e in b["shots"]))
    both(lambda s: s.toggle(last, cat, props))
    same("the latest brought back")
    check("…by playing that one turn", plays["fast"] == 5, str(plays))
    both(lambda s: s.toggle(fast.turns[1].id, cat, props))
    same("an earlier turn undone with a live one after it: replayed, the same board")
    check("control: that one did replay the log", plays["fast"] > 6, str(plays))
    before = plays["fast"]
    stamp["v"] = 2          # the footage or the rough cut changed under the session
    both(lambda s: s.add(turn([{"op": "set_shot", "shot": ids[0], "mute": True}]), cat, props))
    same("after the footage changed: the same board")
    check("…and the whole log was replayed, not only the new turn", plays["fast"] - before == len([t for t in fast.turns if not t.undone]), str(plays))
    plain = bd.Session()
    plain.add(turn([{"op": "choose_option", "option": "made", "snapshot": snap}]), cat, props)
    n0 = len(plain._before)
    check("no stamp (a scratch session): nothing is assumed", plain._same(cat, props) is False and n0 == 1)

    print("a clip's reading follows what is in it")
    a = clip(TMP / "a.mp4", 4, "red")
    b = clip(TMP / "b.mp4", 4, "blue")
    (TMP / "again").mkdir()
    a2 = str(TMP / "again" / "renamed.mp4")
    shutil.copyfile(a, a2)
    ra = indexer.index_clip(a)
    ra2 = indexer.index_clip(a2)
    rb = indexer.index_clip(b)
    check("the same file under another path has another id", ra2["id"] != ra["id"])
    check("…and takes the first reading over", ra2.get("reused_from") == ra["id"] and ra2["shots"] == ra["shots"]
          and ra2["signals"] == ra["signals"], str(ra2.get("reused_from")))
    check("…with its own path and name", ra2["path"] == a2 and ra2["name"] == "renamed.mp4")
    d1, d2 = indexer.clip_dir(ra["id"]), indexer.clip_dir(ra2["id"])
    files = [s["thumb"] for s in ra["shots"]] + ra["samples"]["files"] + ["tones.npy"]
    check("…and its pictures", all((d2 / f).read_bytes() == (d1 / f).read_bytes() for f in files), str(len(files)))
    check("control: a different file is read for itself", "reused_from" not in rb and rb["id"] not in (ra["id"], ra2["id"]))
    check("control: content names differ for different files and agree for copies",
          indexer.content_key(a) == indexer.content_key(a2) != indexer.content_key(b))
    got = indexer.load_indexed(ra2["id"])
    check("it opens from the cache like any clip", got is not None and got["id"] == ra2["id"])
    shutil.rmtree(d1)
    a3 = str(TMP / "again" / "third.mp4")
    shutil.copyfile(a, a3)
    ra3 = indexer.index_clip(a3)
    check("the first reading cleared: read again, not taken from nothing", "reused_from" not in ra3 and len(ra3["shots"]) == len(ra["shots"]))
    os.environ["VIBECUT_PERF"] = "0"
    a4 = str(TMP / "again" / "fourth.mp4")
    shutil.copyfile(a, a4)
    check("switched off: read for itself", "reused_from" not in indexer.index_clip(a4))

    # A clip read before can answer before the import has finished asking.
    # That once froze the import for good (GitHub, 2027-01-01).
    import threading
    from concurrent.futures import Future

    class Ready:
        def submit(self, _fn, path):
            f: Future = Future()
            f.set_result({"path": path})
            return f
    real, got_ = indexer.pool, []
    indexer.pool = lambda: Ready()
    t = threading.Thread(target=lambda: got_.append(indexer._reading(a4).result()), daemon=True)
    t.start()
    t.join(5)
    indexer.pool = real
    check("a reading that is done at once doesn't freeze the import", got_ == [{"path": a4}] and not t.is_alive())
    check("…and isn't kept as one under way", a4 not in indexer._inflight)
    os.environ["VIBECUT_PERF"] = "1"

    print("frames the export won't show are dropped before the picture is worked on")
    from web.backend import export
    fast60 = TMP / "sixty.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=60:d=3",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(fast60)], check=True)
    size = {"w": 360, "h": 640}

    def frames(chain: str, n: int) -> list[str]:
        out = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(fast60), "-vf", chain, "-frames:v", str(n),
                              "-f", "framemd5", "-"], capture_output=True, text=True, check=True).stdout
        return [l.split(",")[-1].strip() for l in out.splitlines() if l and not l.startswith("#")]
    for name, retime, fit, n in (
            ("a plain shot", "setpts=PTS-STARTPTS,", export._fit(size), 60),
            ("a shot that fades and fills the frame", "setpts=PTS-STARTPTS,",
             export._fit(size, fades="fade=t=in:st=0:d=0.5:color=black,", fill=True), 60),
            ("a shot at double speed", "setpts=(PTS-STARTPTS)/2.000000,", export._fit(size), 40)):
        late, early = frames(retime + fit, n), frames(retime + f"fps={export.FPS}," + fit, n)
        check(f"{name}: the same frames either way", len(late) == n and late == early, f"{len(late)} frames")
    whole = frames("setpts=PTS-STARTPTS," + export._fit(size).replace(f",fps={export.FPS}", ""), 120)
    check("control: the clip does have twice the frames, and they differ", len(whole) == 120 and whole[:60] != frames("setpts=PTS-STARTPTS," + export._fit(size), 60))
    check("shots are rendered a few at a time, one after another when told to",
          1 <= export.shot_workers() <= 4 and (os.environ.__setitem__("VIBECUT_EXPORT_WORKERS", "1"), export.shot_workers())[1] == 1)
    os.environ.pop("VIBECUT_EXPORT_WORKERS", None)

    print("an export with its shots rendered a few at a time")
    longer = TMP / "long.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=8", "-f", "lavfi", "-i", "sine=f=330:d=8",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(longer)], check=True)
    (TMP / "not-a-video.mp4").write_bytes(b"this is not a video" * 200)
    cl = {"a": {"id": "a", "path": str(longer), "width": 640, "height": 360},
          "gone": {"id": "gone", "path": str(TMP / "not-a-video.mp4"), "width": 640, "height": 360}}

    def shots(n: int, bad: int | None = None) -> list[dict]:
        return [{"key": f"a:{k}", "kind": "shot", "clip_id": "gone" if k == bad else "a", "src_start": 0.5 + 0.5 * k,
                 "src_end": 1.5 + 0.5 * k, "seq_start": float(k), "seq_end": float(k + 1), "n": k + 1} for k in range(n)]

    def run(items: list[dict], workers: str, stop_at: int | None = None) -> export.Job:
        os.environ["VIBECUT_EXPORT_WORKERS"] = workers
        job = export.create(items, cl, f"perf {workers}", None)
        export.start(job, [])
        t0 = time.time()
        while job.stage not in ("done", "error", "cancelled") and time.time() - t0 < 300:
            if stop_at is not None and job.done >= stop_at:
                job.cancel = True
            time.sleep(0.02)
        return job

    def picture(path: str) -> list[str]:
        out = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-an", "-vf", "scale=32:18", "-f", "framemd5", "-"],
                             capture_output=True, text=True).stdout
        return [l for l in out.splitlines() if l and not l.startswith("#")]
    one, many = run(shots(6), "1"), run(shots(6), "3")
    check("both ways finish", one.stage == "done" and many.stage == "done", f"{one.stage} / {many.stage} {many.error}")
    a_, b_ = picture(one.path), picture(many.path)
    check("the same number of frames, in the same order", len(a_) == len(b_) == 180 and many.done == 6, f"{len(a_)} / {len(b_)}")
    import numpy as np

    def small(path: str):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", "scale=32:18", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                             capture_output=True).stdout
        return np.frombuffer(raw, np.uint8).reshape(-1, 18, 32).astype(np.float32)
    x_, y_ = small(one.path), small(many.path)
    worst = float(np.abs(x_ - y_).mean(axis=(1, 2)).max()) if x_.shape == y_.shape else 999.0
    swapped = float(np.abs(x_[:30] - x_[30:60]).mean())
    check("every frame shows what it showed rendered one at a time", worst < 1.0 < swapped, f"worst frame {worst:.2f} apart; two different shots {swapped:.2f}")
    broken = run(shots(6, bad=2), "3")
    check("a shot that can't be rendered is the export's error, said once", broken.stage == "error" and bool(broken.error), f"{broken.stage}: {(broken.error or '')[:60]}")
    stopped = run(shots(12), "3", stop_at=1)
    check("stopped part-way: cancelled, no file", stopped.stage == "cancelled" and not stopped.path, f"{stopped.stage} after {stopped.done} of 12")
    os.environ.pop("VIBECUT_EXPORT_WORKERS", None)

    shutil.rmtree(TMP, ignore_errors=True)
    print("all passed" if not failures else f"{len(failures)} FAILED: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
