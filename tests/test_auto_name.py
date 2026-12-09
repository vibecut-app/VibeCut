"""A new video names itself from its clips: the days they were filmed.

sarah (2026-10-06): asking for a name before anything happens is one more
decision. So a video starts as "New video" and, once its clips are read, is
called e.g. "Sep 22" ("just day for now"). Checks that the name moves with
the footage (another day, a different name; several days, a range), that
it's the camera's own day, and that a name the creator gives is never
overwritten.

    python tests/test_auto_name.py
"""

from __future__ import annotations

import os
import re
import sys
import tempfile

os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-autoname-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from web.backend import projects as pj  # noqa: E402


def clip(when: str | None) -> dict:
    return {"capture_time": when}


def main() -> int:
    failures = []

    def check(name: str, cond: bool, got: str = "") -> None:
        print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
        if not cond:
            failures.append(name)

    day = [clip("2026-09-22T08:35:00-0400"), clip("2026-09-22T12:10:00-0400"), clip("2026-09-22T19:00:00-0400")]
    check("one day", pj.auto_name(day) == "Sep 22", pj.auto_name(day))
    check("the camera's own day, not UTC", pj.auto_name([clip("2026-09-22T23:30:00-0400")]) == "Sep 22")
    check("another day, another name", pj.auto_name([clip("2026-09-23T09:00:00-0400")]) == "Sep 23")
    got = pj.auto_name(day + [clip("2026-09-24T10:00:00-0400")])
    check("several days: a range", got == "Sep 22–24", got)
    got = pj.auto_name([clip("2026-09-30T10:00:00-0400"), clip("2026-10-02T10:00:00-0400")])
    check("across a month", got == "Sep 30 – Oct 2", got)
    check("nothing to read: still a New video", pj.auto_name([clip(None)]) == "New video")

    pr = pj.create("")
    check("created without a name: Project N, named by VibeCut", bool(re.fullmatch(r"Project \d+", pr.name)) and pr.auto_name, pr.name)
    nxt = pj.create("")
    check("the next one is numbered one higher", nxt.name == f"Project {int(pr.name.split()[1]) + 1}", nxt.name)
    old = pj.create("")
    old.name = "Sep 22"
    pj.save(old)
    pj.number_unnamed()
    check("a video named by its dates before becomes Project N", re.fullmatch(r"Project \d+", pj.load(old.id).name) is not None, pj.load(old.id).name)
    mine = pj.create("Tokyo weekend")
    check("a name given is the creator's", mine.name == "Tokyo weekend" and not mine.auto_name)
    pj.number_unnamed()
    check("the renumbering leaves a typed name alone", pj.load(mine.id).name == "Tokyo weekend")
    check("and survives a reload", not pj.load(mine.id).auto_name and pj.load(pr.id).auto_name)

    print(f"\n{'all passed' if not failures else f'{len(failures)} failed'}")
    return 1 if failures else 0


def test_auto_name() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
