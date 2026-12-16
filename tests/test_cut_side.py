"""A stray frame at a cut vs a pan that ends in motion blur (rendered.cut_side).

The wide benchmark of 2026-12-06 was told "a stray frame at the cut from
shot 11 to 12": the outgoing shot was a whip pan, its last frames like
neither the shot's settled picture nor the next shot. Same cut, three ways:
clean (control), a pan flowing into the cut (no stray frame), one foreign
frame just before the cut (a stray frame).

    python tests/test_cut_side.py
"""

from __future__ import annotations

import os
import sys
from types import SimpleNamespace

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from cutgrammar import rendered as rd  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def clip(grid: np.ndarray) -> SimpleNamespace:
    return SimpleNamespace(grid=grid.astype(np.uint8), n=len(grid))


def main() -> int:
    rng = np.random.default_rng(3)
    a = rng.integers(20, 120, (18, 32))
    b = rng.integers(140, 240, (18, 32))
    c = np.where((np.indices((18, 32)).sum(0) % 2) == 0, 0, 255)   # like neither a nor b
    f = 20
    clean = np.array([a] * f + [b] * 20)
    got = rd.cut_side(clip(clean), f)
    check("a clean cut: nothing odd (control)", not got["odd"] and not got["early"] and not got["late"], str(got))

    # the last five frames of the outgoing shot slide toward another picture, each a step on
    pan = clean.copy()
    for i, w in enumerate((0.35, 0.55, 0.7, 0.85, 1.0)):
        pan[f - 5 + i] = (1 - w) * a + w * c
    got = rd.cut_side(clip(pan), f)
    check("a pan flowing into the cut is not a stray frame", not got["odd"], str(got))

    stray = clean.copy()
    stray[f - 1] = c
    got = rd.cut_side(clip(stray), f)
    check("one foreign frame before the cut is", got["odd"] == [f - 1], str(got))
    print(f"\n{len(failures)} failure(s)")
    return 1 if failures else 0


def test_cut_side() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
