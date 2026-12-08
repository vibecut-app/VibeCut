"""The collector on its own, every night, on sarah's Mac.

sarah, 2026-12-03: a model "that actively searches ... and then learns",
with metrics that improve. One run:

    1. search YouTube for new vlogs (taste.collect.search: new creators to
       learn from, small accounts' vlogs as the amateur side)
    2. list each new creator's best and weakest vlogs (discover)
    3. download, measure, describe, let the eye read them, delete
       (numbers only stay), at most MAX_HOURS of it
    4. the eye over vlogs described before it was installed, EYE_A_RUN a night
    5. a training round of the taste network (taste.net), scored on
       creators it never saw, written to taste/rounds/
    6. the review queue for her (taste.review): what it now rates highest

Everything is free: her own internet and her Mac's processor, no AI call.
The log of each run is taste/nightly/<date>.log.

    .venv/bin/python -m taste.nightly run           # one run now
    .venv/bin/python -m taste.nightly install       # every night at 02:30 (launchd)
    .venv/bin/python -m taste.nightly uninstall
    .venv/bin/python -m taste.nightly status

Installing writes ~/Library/LaunchAgents/com.vibecut.taste.nightly.plist and
loads it. A Mac asleep at that time runs it when it wakes; the run keeps the
Mac awake while it works (caffeinate), and a second run never starts while
one is going.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).parent
REPO = HERE.parent
LOGS = HERE / "nightly"
LOCK = LOGS / "running.lock"
LABEL = "com.vibecut.taste.nightly"
PLIST = Path("~/Library/LaunchAgents").expanduser() / f"{LABEL}.plist"
AT = (2, 30)            # hour, minute
MAX_HOURS = 5.0         # past this, no new download starts
EYE_A_RUN = 40          # described vlogs the eye catches up on a night


class Log:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.f = path.open("a")

    def __call__(self, s: str) -> None:
        line = f"{time.strftime('%H:%M:%S')} {s}"
        print(line, flush=True)
        self.f.write(line + "\n")
        self.f.flush()


def _locked() -> bool:
    try:
        pid = int(LOCK.read_text().strip())
    except (OSError, ValueError):
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def run(log=None, search: bool = True) -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    log = log or Log(LOGS / f"{time.strftime('%Y-%m-%d')}.log")
    if _locked():
        log("another run is going; this one stops")
        return 1
    LOCK.write_text(str(os.getpid()))
    awake = None
    if sys.platform == "darwin":
        awake = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
    t0 = time.time()
    try:
        from . import collect, eye
        if eye.missing() is None:
            collect.EYE = eye.Eye()
        else:
            log(f"the eye is off: {eye.missing()}")
        steps = [("sync", lambda: collect.sync(log))]
        if search:
            steps.append(("search", lambda: collect.search(log)))
        steps += [("discover", lambda: collect.discover(log)),
                  ("weaker vlogs", lambda: collect.ordinary_backfill(log)),
                  ("measure and describe", lambda: _measure(collect, log, t0)),
                  ("describe what's left", lambda: _left(collect, log, t0)),
                  ("the eye's backlog", lambda: collect.eyes_all(log, limit=EYE_A_RUN)
                   if collect.EYE is not None and _time_left(t0) else None),
                  ("train", lambda: _train(log)),
                  ("review queue", lambda: _review(log))]
        for name, step in steps:
            log(f"-- {name}")
            try:
                step()
            except SystemExit:
                raise
            except Exception as e:   # one step failing never loses the others
                log(f"{name} failed: {type(e).__name__}: {e}")
                log(traceback.format_exc(limit=3))
        log(f"done in {(time.time() - t0) / 60:.0f} min")
        return 0
    finally:
        try:
            LOCK.unlink()
        except OSError:
            pass
        if awake is not None:
            awake.terminate()


def _time_left(t0: float) -> bool:
    return time.time() - t0 < MAX_HOURS * 3600


def _measure(collect, log, t0: float) -> None:
    """collect.measure_all with describe on, stopping new downloads at MAX_HOURS."""
    off = collect._struck()
    for group, path in collect.GROUPS.items():
        head, rows = collect._rows(path)
        for row in rows:
            if not _time_left(t0):
                log("out of time for new downloads tonight")
                return
            if collect._off(row, off):
                continue
            if row.get("status") == "listed" and row.get("verdict") in ("good", "ordinary", "small") \
                    and row.get("url_or_file"):
                collect.measure_one(row, log, describe=True)
                collect._save(path, head, rows)


def _left(collect, log, t0: float) -> None:
    off = collect._struck()
    for group, path in collect.GROUPS.items():
        for row in collect._rows(path)[1]:
            if not _time_left(t0):
                return
            if row.get("status") == "measured" and row.get("url_or_file") and not collect._off(row, off) \
                    and collect._needs(row, None):
                collect._fetch_and_describe(row, log, None)


def _train(log) -> None:
    from . import net
    for g in ("long", "short"):
        net.train_group(g, log=log)


def _review(log) -> None:
    from . import review
    q = review.build()
    log(f"review queue: {len(q.get('items') or [])} videos for her to mark")


def plist(python: str, repo: Path, at=AT) -> str:
    out = LOGS / "launchd.log"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>{LABEL}</string>
  <key>ProgramArguments</key>
  <array><string>{python}</string><string>-m</string><string>taste.nightly</string><string>run</string></array>
  <key>WorkingDirectory</key><string>{repo}</string>
  <key>StartCalendarInterval</key>
  <dict><key>Hour</key><integer>{at[0]}</integer><key>Minute</key><integer>{at[1]}</integer></dict>
  <key>StandardOutPath</key><string>{out}</string>
  <key>StandardErrorPath</key><string>{out}</string>
  <key>EnvironmentVariables</key>
  <dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string></dict>
</dict>
</plist>
"""


def install(at=AT) -> int:
    if sys.platform != "darwin":
        print("The nightly run is installed on the Mac only.")
        return 1
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    PLIST.write_text(plist(sys.executable, REPO, at))
    subprocess.run(["launchctl", "unload", str(PLIST)], capture_output=True)
    r = subprocess.run(["launchctl", "load", "-w", str(PLIST)], capture_output=True, text=True)
    if r.returncode:
        print(f"launchctl didn't load it: {r.stderr.strip()}")
        return 1
    print(f"Installed: every night at {at[0]:02d}:{at[1]:02d}; logs in {LOGS}.")
    return 0


def uninstall() -> int:
    if PLIST.exists():
        subprocess.run(["launchctl", "unload", "-w", str(PLIST)], capture_output=True)
        PLIST.unlink()
        print("Removed: no more nightly runs.")
    else:
        print("It wasn't installed.")
    return 0


def status() -> int:
    print(f"installed: {'yes' if PLIST.exists() else 'no'}; running now: {'yes' if _locked() else 'no'}")
    logs = sorted(LOGS.glob("20*.log"))
    if logs:
        print(f"last run's log: {logs[-1]}")
        print("".join(logs[-1].read_text().splitlines(keepends=True)[-8:]))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m taste.nightly")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--no-search", action="store_true")
    sub.add_parser("install")
    sub.add_parser("uninstall")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        return run(search=not a.no_search)
    return {"install": install, "uninstall": uninstall, "status": status}[a.cmd]()


if __name__ == "__main__":
    raise SystemExit(main())
