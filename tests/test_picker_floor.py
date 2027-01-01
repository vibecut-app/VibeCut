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
- two histogram shots at 0.98 are a repeat when what is where in the frame
  agrees too, and never by their colours alone (2027-01-01, lookalike.py).

    python tests/test_picker_floor.py
"""

from __future__ import annotations

import os
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from web.backend import lookalike, select as sel  # noqa: E402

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
    return SimpleNamespace(id="a", vec=a, layout=None, when=None), SimpleNamespace(id="b", vec=b, layout=None, when=None)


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
    line = sel.NOVELTY_MIN
    a, b = pair(lookalike.HIST_DIM, 0.85)
    check("two histogram shots at cosine 0.85 are different moments", sel._novel(b, [a]) >= line,
          f"novel {sel._novel(b, [a]):.2f} vs line {line:.2f}")
    a2, b2 = pair(512, 0.85)
    check("control: two picture embeddings at 0.85 are a repeat", sel._novel(b2, [a2]) < line,
          f"novel {sel._novel(b2, [a2]):.2f} vs line {line:.2f}")
    a3, b3 = pair(lookalike.HIST_DIM, 0.98)
    check("two histogram shots at 0.98 with no layout to compare are two moments", sel._novel(b3, [a3]) >= line)
    rng = np.random.default_rng(0)
    a3.layout = rng.normal(0, 20, (18, 32)).astype(np.float32)
    b3.layout = np.roll(a3.layout, 2, axis=1) + rng.normal(0, 4, (18, 32)).astype(np.float32)
    check("the same two with one layout, drifted by a hand, are a repeat", sel._novel(b3, [a3]) < line)
    b3.layout = rng.normal(0, 20, (18, 32)).astype(np.float32)
    check("control: the same colours laid out another way are two moments", sel._novel(b3, [a3]) >= line)

    print()
    print("ALL PASS" if not failures else f"{len(failures)} FAILED: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
