"""A time-of-day line is only written for a stop filmed at that time.

Bench of 2026-12-06: a short's part held a 3 am New York street, a noon
London museum and an 8 pm walk, and read "night time" over all three.
`make.stop_hour` gives an hour only when every shot of the stop shares it,
on one day; the control is the same stop with all three shots at night.

    python tests/test_stop_hour.py
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("VIBECUT_BED", "0")

from web.backend import make  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def pick(when):
    return SimpleNamespace(shot=SimpleNamespace(when=when))


mixed = [pick(datetime(2026, 11, 25, 2, 58)), pick(datetime(2026, 11, 26, 12, 9)), pick(datetime(2026, 11, 23, 20, 32))]
night = [pick(datetime(2026, 11, 25, 21, 0)), pick(datetime(2026, 11, 25, 21, 40)), pick(datetime(2026, 11, 25, 22, 5))]
two_days = [pick(datetime(2026, 11, 25, 21, 0)), pick(datetime(2026, 11, 26, 21, 10))]
check("a stop of three days and three hours has no hour", make.stop_hour(mixed) == "", repr(make.stop_hour(mixed)))
check("control: the same stop all filmed one night says night", make.stop_hour(night) == "night", repr(make.stop_hour(night)))
check("the same hour on two days has no hour", make.stop_hour(two_days) == "")
check("no times known: no hour", make.stop_hour([pick(None)]) == "")
print()
print("ALL PASS" if not failures else f"{len(failures)} FAILED: {failures}")
raise SystemExit(1 if failures else 0)
