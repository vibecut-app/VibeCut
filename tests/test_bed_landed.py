"""The bed says done only once its turn is on the edit.

The pick finishes a moment before the app adds its turn (on_done). A reader
told "done" in that gap saw no music: test_bed failed that way on a loaded
CI runner (2026-12-07). Here on_done is held open: while it runs, the job
reads "looking" to the outside; once it returns, "done".

Run: python tests/test_bed_landed.py
"""
import os
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vc-bedland-")

from web.backend import bed  # noqa: E402
from types import SimpleNamespace  # noqa: E402

fails = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def main():
    t = SimpleNamespace(path="/x/song.m4a", title="song", duration=200.0)
    real = bed.candidates, bed.pick, bed.ops, bed.fingerprint, bed.say
    bed.candidates = lambda pace, own, progress: ([t], "your music folder")
    bed.pick = lambda fp, pool, need, look=None: {"track": pool[0]}
    bed.ops = lambda board, cat, mx, talking: ([{"op": "set_music"}], {"shots": 0})
    bed.fingerprint = lambda board, cat, pace: {"pace": "balanced", "hook_s": 2.0}
    bed.say = lambda mx, report, source, talking: "ok"
    inside, release, seen = threading.Event(), threading.Event(), {}

    def on_done(job):
        inside.set()
        release.wait(30)
        seen["inner"] = job.stage

    try:
        job = bed.start({}, None, "balanced", None, 60.0, set(), on_done)
        inside.wait(30)
        check(job.public()["stage"] == "looking", f"while its turn is being added: {job.public()['stage']}")
        check(seen == {} and job.stage == "done", "on_done itself sees the pick as done")
        release.set()
        for _ in range(300):
            if job.landed:
                break
            threading.Event().wait(0.05)
        check(job.public()["stage"] == "done", f"after: {job.public()['stage']}")
    finally:
        bed.candidates, bed.pick, bed.ops, bed.fingerprint, bed.say = real
    print(f"\n{len(fails)} failure(s)" if fails else "\nall passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
