"""The picker's lines hold for the shoot it is given, not only for a Mac's.

Bench of 2026-12-06 (31 of her London Live Photos, no Vision on the
machine): a 60 s short came out 10 s. Two lines set on Mac shoots threw the
day away: the fixed score floor (most of a shoot without Vision's labels
scores under it) and the 0.78 "same picture" line, which on colour
histograms (the vector a shot has without Vision) called half of the day's
distinct moments repeats. Each check against a control that differs in one
respect:

- a shoot that scores low keeps its upper three quarters; a shoot that
  scores like a Mac shoot keeps the fixed floor (control);
- two histogram shots at cosine 0.85 are different moments; the same
  cosine between two picture embeddings is a repeat (control);
- two histogram shots at 0.98 (seconds apart, same view) are a repeat.

    python tests/test_picker_floor.py
"""

from __future__ import annotations

import os
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from web.backend import select as sel  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def pair(dim: int, cos: float) -> tuple:
    """Two unit vectors of `dim` at cosine `cos`."""
    a = np.zeros(dim, np.float32)
    b = np.zeros(dim, np.float32)
    a[0] = 1.0
    b[0], b[1] = cos, np.sqrt(1 - cos * cos)
    return SimpleNamespace(vec=a), SimpleNamespace(vec=b)


def main() -> int:
    print("the score floor")
    low = list(np.linspace(0.34, 0.58, 28))          # the bench shoot's spread without Vision
    f = sel.floor_of(low)
    kept = sum(x >= f for x in low)
    check("a shoot that scores low keeps its upper three quarters", 20 <= kept <= 22 and f < sel.SCORE_FLOOR,
          f"floor {f:.3f}, kept {kept} of 28 (the fixed floor kept {sum(x >= sel.SCORE_FLOOR for x in low)})")
    high = list(np.linspace(0.5, 0.9, 28))
    check("control: a shoot that scores like a Mac shoot keeps the fixed floor", sel.floor_of(high) == sel.SCORE_FLOOR,
          f"{sel.floor_of(high):.3f}")
    check("a small shoot keeps the fixed floor", sel.floor_of(low[:7]) == sel.SCORE_FLOOR)
    check("a shoot of THIN_SHOTS or fewer moments has no floor (every moment it can give)",
          all(x >= sel.floor_of(low[:4]) for x in low[:4]) and sel.floor_of(high[:4]) == sel.SCORE_FLOOR,
          f"{sel.floor_of(low[:4]):.3f}")

    print("the same-picture line")
    a, b = pair(sel.HIST_DIM, 0.85)
    check("two histogram shots at cosine 0.85 are different moments", sel._novel(b, [a]) >= sel.novelty_min(b),
          f"novel {sel._novel(b, [a]):.2f} vs line {sel.novelty_min(b):.2f}")
    a2, b2 = pair(512, 0.85)
    check("control: two picture embeddings at 0.85 are a repeat", sel._novel(b2, [a2]) < sel.novelty_min(b2),
          f"novel {sel._novel(b2, [a2]):.2f} vs line {sel.novelty_min(b2):.2f}")
    a3, b3 = pair(sel.HIST_DIM, 0.98)
    check("two histogram shots at 0.98 are a repeat", sel._novel(b3, [a3]) < sel.novelty_min(b3))
    check("the dedupe line for a histogram is at least the embedding's", sel.same_line(b, sel.DUP_SIM) >= sel.DUP_SIM
          and sel.same_line(b2, sel.DUP_SIM) == sel.DUP_SIM)

    print()
    print("ALL PASS" if not failures else f"{len(failures)} FAILED: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
