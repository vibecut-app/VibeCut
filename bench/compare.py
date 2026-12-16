"""Beat sheet or scene grammar, on any shoot: one command.

The open decision of TASKS item 0. On the London shoot (31 Live Photos) the
scene grammar beats the beat sheet and a plain even cut on both judges; on
sarah's 115-clip shoot (2026-11-10) the beat sheet won. A second real shoot
decides, and only her Mac has them. This runs the same folder three ways,
one after another (bench.e2e takes a lock), in a scratch cache so the app's
own projects and exports are untouched:

    beats   Make as it ships (the beat sheet)
    scenes  VIBECUT_BEATS=0 (the scene grammar)
    even    Make's own shots cut even in filming order (the baseline)

    python -m bench.compare --clips <folder> [--format wide] [--look cozy]

and prints one table: critic (the old taste scorer) and the network, each
against the pros, plus hard fails. Nothing is spent and nothing leaves the
computer; every run renders a file, so a big shoot takes a while.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = (("beats", {}, []), ("scenes", {"VIBECUT_BEATS": "0"}, []), ("even", {}, ["--baseline", "even"]))


def _fails(r):
    """The run's hard fails, or why it has no score, or 'none'."""
    if r.get("hard_fails"):
        return ", ".join(map(str, r["hard_fails"]))
    if "critic" not in r:
        return str(r.get("stage") or "no score")
    return "none"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", required=True)
    ap.add_argument("--format", default="wide")
    ap.add_argument("--look", default="cozy")
    ap.add_argument("--work", default=None, help="scratch folder (default: a new one under the system temp)")
    a = ap.parse_args()
    work = Path(a.work or tempfile.mkdtemp(prefix="vibecut-compare-"))
    env0 = dict(os.environ)
    env0.setdefault("VIBECUT_CACHE", str(work / "cache"))
    env0.setdefault("VIBECUT_EXPORTS", str(work / "out"))
    rows = {}
    for name, extra, args in RUNS:
        print(f"{name}: running (log {work / (name + '.log')})", flush=True)
        with open(work / f"{name}.log", "w") as log:
            r = subprocess.run([sys.executable, "-m", "bench.e2e", "--clips", a.clips, "--format", a.format,
                                "--look", a.look, "--name", f"{a.format}-{name}", "--out", str(work), *args],
                               cwd=ROOT, env={**env0, **extra}, stdout=log, stderr=subprocess.STDOUT)
        try:
            rows[name] = json.loads((work / f"{a.format}-{name}.json").read_text())
        except (OSError, ValueError):
            rows[name] = {"stage": f"no result (exit {r.returncode})"}
    print(f"\n{'':8} {'critic':>8} {'pros above':>11} {'network':>8} {'length s':>9}  hard fails")
    for name, _, _ in RUNS:
        r = rows[name]
        c = r.get("critic") or {}
        n = c.get("net") or {}
        share = c.get("above_share_of_pros")
        print(f"{name:8} {c.get('score', float('nan')):8.2f} "
              f"{(f'{100 * share:.0f}%' if share is not None else '-'):>11} "
              f"{n.get('score', float('nan')):8.2f} {r.get('timeline_s', float('nan')):9.1f}  "
              f"{_fails(r)}")
    (work / "compare.json").write_text(json.dumps({k: {"critic": (v.get("critic") or {}).get("score"),
                                                         "net": ((v.get("critic") or {}).get("net") or {}).get("score"),
                                                         "hard_fails": v.get("hard_fails"), "edit_sig": v.get("edit_sig")}
                                                     for k, v in rows.items()}, indent=1))
    print(f"\nfiles and logs: {work}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
