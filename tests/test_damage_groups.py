"""The taste network's "kind of damage it was never shown" test leaves
opposite damages out together (taste/net.damage_groups).

Round one split words-to-the-top from words-off-the-top (and music off from
music added, a held opening cut from one held longer...) across the groups,
so the held-out half had always been taught in its opposite direction: both
models scored under a coin toss (48% / 40%). That measured the leak, not
whether taste carries to new damage (cycle 6, 2026-12-07).

    python tests/test_damage_groups.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from taste import model as tm  # noqa: E402
from taste import net  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def main() -> int:
    names = sorted(tm.BREAKERS)
    groups = net.damage_groups(names)
    where = {n: g for g, grp in enumerate(groups) for n in grp}
    check("every breaker is left out exactly once", sorted(where) == names and sum(map(len, groups)) == len(names))
    split = [f for f in net.DAMAGE_FAMILIES if len({where[n] for n in f if n in where}) > 1]
    check("opposites are left out together", not split, str(split))
    # the old split (k % 4 over the sorted names), as control: it did separate them
    old = {n: k % net.DAMAGE_GROUPS for k, n in enumerate(names)}
    torn = [f for f in net.DAMAGE_FAMILIES if len({old[n] for n in f}) > 1]
    check("…which the old split didn't (control)", len(torn) >= 3, f"{len(torn)} families torn apart")
    check("a breaker no family names stands alone", any("made_up" in g for g in net.damage_groups(names + ["made_up"])))
    print(f"\n{len(failures)} failure(s)")
    return 1 if failures else 0


def test_damage_groups() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
