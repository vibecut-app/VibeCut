"""The critic sets a file against the pros read the same way (cycle 13).

A file read here has only the motion reading (no Vision, no sound
classifier); the pros were read on the Mac with everything. Their grammar of
talk / faces / b-roll and their story beats were read against a different
grammar, so the critic named readings as far off that weren't. Now the
pros are read with only the readings the file has.

- like_for_like keeps only the file's readings and leaves the pro as it was.
- A pro read like for like against itself is at the pros' middle more
  often than read in full: the comparison moves, as it should.

    python tests/test_critic_level.py
"""

from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def main() -> int:
    from bench import critic
    from taste import model as tm

    pro = {"have": ["faces", "motion", "sound", "roles"], "shots": []}
    same = critic.like_for_like(pro, {"have": ["motion"]})
    check("only the file's readings", same["have"] == ["motion"], str(same["have"]))
    check("the pro is left as it was", pro["have"] == ["faces", "motion", "sound", "roles"])

    m = tm.load("long", personal=False)
    ps = critic.pros("long")
    if m is None or len(ps) < 8:
        print("  SKIP  no long model or pros here")
    else:
        full = [m.features(d)["grammar_kind"] for d in ps]
        lvl = [m.features(critic.like_for_like(d, {"have": ["motion"]}))["grammar_kind"] for d in ps]
        # one pro read with motion only, against the pros read in full vs like for like
        x = lvl[0]
        off_full = abs(x - np.nanmedian(full[1:])) / (np.nanpercentile(full[1:], 75) - np.nanpercentile(full[1:], 25))
        off_lvl = abs(x - np.nanmedian(lvl[1:])) / (np.nanpercentile(lvl[1:], 75) - np.nanpercentile(lvl[1:], 25))
        check("a pro read like ours sits nearer the pros read the same way", off_lvl < off_full,
              f"{off_lvl:.2f} vs {off_full:.2f} spreads")
    print()
    if failures:
        print(f"{len(failures)} failed: {failures}")
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
