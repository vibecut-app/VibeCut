"""Run every test script, the way CI runs them.

    python tests/run_all.py [-j 4] [name ...]

Each `tests/test_*.py` runs on its own (they are scripts, not a framework),
in parallel, with a time limit. A test that needs something this machine
doesn't have is skipped by name, with the reason, and only when that thing is
really missing: on her Mac everything runs. Known failures are run and
reported but don't fail the suite; each names why, so the list shrinks
instead of being forgotten. Exit code 1 = a test failed that wasn't expected
to.
"""

from __future__ import annotations

import argparse
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT_S = 1200


def _ffmpeg_major() -> int:
    try:
        out = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return 0
    m = re.search(r"ffmpeg version n?(\d+)", out)
    return int(m.group(1)) if m else 99    # a git build: take it as new


MAC = platform.system() == "Darwin"
SWIFT = MAC and shutil.which("swiftc") is not None   # AppKit: swiftc alone (GitHub's Ubuntu has it) isn't enough
SAY = shutil.which("say") is not None
FFMPEG7 = _ffmpeg_major() >= 7

# name: (runs here?, why it is skipped otherwise)
NEEDS = {
    "test_frontdoor": (SWIFT, "draws captions with the Mac's AppKit helper (macOS + swiftc)"),
    "test_remix": (SWIFT, "draws captions with the Mac's AppKit helper (macOS + swiftc)"),
    "test_voiceover_app": (SAY, "makes its narration with the Mac's `say`"),
    "test_voiceover_record": (SAY, "makes its take with the Mac's `say`"),
    "test_habits": (MAC, "needs Vision's labels on the clips"),
    "test_techniques": (MAC, "needs the Mac's sound and face readings"),
    "test_export_colour": (FFMPEG7, "colour readings measured on ffmpeg 7+ (ffmpeg 6 converts untagged SD as BT.709)"),
    "test_media_joined": (FFMPEG7, "its control is ffmpeg 7's frame count at a colour change"),
    "test_media_tags": (FFMPEG7, "its control is ffmpeg 7's frame count at a colour change"),
    "test_adjust": (FFMPEG7, "reads exported colour back to within 1 of 255, measured on ffmpeg 7+"),
    "test_moods": (FFMPEG7, "reads exported colour back to the formula, measured on ffmpeg 7+"),
    "test_recap2026": (FFMPEG7, "its mirror tracking sits on its limit (6 patches needed, 6 found on ffmpeg 9); "
                                "ffmpeg 6 encodes the test clips a little differently and it finds 5"),
}
# run, reported, not counted against the suite
KNOWN = {
    "test_dna": "'the cut, the look and the music are all there' failed on main before 2026-12-06",
}


def run_one(path: Path) -> tuple[str, str, float, str]:
    name = path.stem
    ok, why = NEEDS.get(name, (True, ""))
    if not ok:
        return name, "skip", 0.0, why
    t0 = time.time()
    env = {**os.environ, "VIBECUT_BED": os.environ.get("VIBECUT_BED", "0")}
    try:
        r = subprocess.run([sys.executable, str(path)], cwd=ROOT, env=env, capture_output=True, text=True,
                           timeout=TIMEOUT_S)
        code, out = r.returncode, (r.stdout + r.stderr)
    except subprocess.TimeoutExpired as e:
        code, out = -1, f"timed out after {TIMEOUT_S} s\n{(e.stdout or b'')[-2000:]!r}"
    status = "pass" if code == 0 else "known" if name in KNOWN else "FAIL"
    tail = "\n".join(l for l in out.splitlines() if "FAIL" in l or "Error" in l)[-1500:] if code else ""
    return name, status, time.time() - t0, tail or (KNOWN.get(name, "") if code else "")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", help="only these tests (test_x or x)")
    ap.add_argument("-j", type=int, default=max(1, min(8, (os.cpu_count() or 2))))
    a = ap.parse_args()
    paths = sorted((ROOT / "tests").glob("test_*.py"))
    if a.names:
        want = {n if n.startswith("test_") else f"test_{n}" for n in a.names}
        paths = [p for p in paths if p.stem in want]
    t0 = time.time()
    with ThreadPoolExecutor(a.j) as ex:
        rows = list(ex.map(run_one, paths))
    for name, status, s, why in sorted(rows, key=lambda r: (r[1] != "FAIL", r[1] != "known", r[1], r[0])):
        if status != "pass":
            print(f"{status:5} {name} ({s:.0f} s): {why}")
    count = {k: sum(r[1] == k for r in rows) for k in ("pass", "FAIL", "known", "skip")}
    print(f"\n{count['pass']} passed, {count['FAIL']} failed, {count['known']} known failures, "
          f"{count['skip']} skipped here, in {time.time() - t0:.0f} s")
    return 1 if count["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
