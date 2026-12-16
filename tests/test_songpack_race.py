"""Two renders of the same built-in song at once both end with the file.

The background warm-up and a Make that falls back to the pack can ask for
the same song together (beta QA, 2026-12-14: the slower one's rename raised
FileNotFoundError and the Make had no music). Control: one render alone.

    python tests/test_songpack_race.py
"""

from __future__ import annotations

import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cutgrammar import songpack  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


song = songpack.SONGS[0]
with tempfile.TemporaryDirectory() as d:
    alone = Path(d) / "alone"
    f = songpack.ensure(song, alone)
    check("control: one render leaves the song", f.exists() and f.stat().st_size > 10_000, str(f.stat().st_size))

    both = Path(d) / "both"
    errs: list[BaseException] = []
    got: list[Path] = []

    def go() -> None:
        try:
            got.append(songpack.ensure(song, both))
        except BaseException as e:  # noqa: BLE001
            errs.append(e)

    ts = [threading.Thread(target=go) for _ in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    check("four at once: none fails", not errs, "; ".join(type(e).__name__ + ": " + str(e)[:80] for e in errs))
    check("four at once: each gets the song", len(got) == 4 and all(p.exists() for p in got))
    check("four at once: the file is whole", abs((both / f.name).stat().st_size - f.stat().st_size) < 2048,
          f"{(both / f.name).stat().st_size} vs {f.stat().st_size}")
    check("four at once: no half-written files are left", not list(both.glob("*.part.m4a")),
          str([p.name for p in both.glob('*.part.m4a')]))

print(f"\n{len(failures)} failed" if failures else "\nall passed")
sys.exit(1 if failures else 0)
