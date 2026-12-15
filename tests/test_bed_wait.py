"""A Make never waits forever on music (beta QA, 2026-12-14).

bed.candidates gives the online catalogues a limited wait; a search that
stalls hands over to the built-in songs, a quick one is used as before.
Mocked: nothing here touches the network.

    python tests/test_bed_wait.py
"""
from __future__ import annotations

import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("VIBECUT_BED", "0")

from web.backend import bed  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def main() -> int:
    real_online, real_fallback, real_wait = bed.online, bed.fallback, bed.ONLINE_WAIT_S
    release = threading.Event()
    seen: list[tuple[int, int]] = []
    try:
        bed.ONLINE_WAIT_S = 0.5
        bed.fallback = lambda pace, progress=None: ["pack-song"]

        def stalled(pace, progress=None, found=None):
            release.wait(20)          # a download that never comes back
            if progress:
                progress(9, 9)        # ...and reports after the Make has moved on
            return ["late-online-song"]

        bed.online = stalled
        t = time.time()
        pool, source = bed.candidates("calm", None, lambda d, n: seen.append((d, n)))
        took = time.time() - t
        check("a stalled catalogue hands over to the built-in songs", pool == ["pack-song"] and source == bed.PACK, f"{pool} from {source}")
        check("...within the wait, not when the download gives up", took < 5, f"{took:.2f}s (wait 0.5s, stall 20s)")
        release.set()
        time.sleep(0.3)
        check("the late fetch no longer moves this Make's progress", (9, 9) not in seen, str(seen))

        bed.online = lambda pace, progress=None, found=None: ["online-song"]
        pool, source = bed.candidates("calm", None)
        check("a quick catalogue is used as before", pool == ["online-song"] and source == bed.ONLINE, f"{pool} from {source}")

        def broken(pace, progress=None, found=None):
            raise OSError("offline")
        bed.online = broken
        pool, source = bed.candidates("calm", None)
        check("a catalogue that fails outright still gets the built-in songs", pool == ["pack-song"] and source == bed.PACK, f"{pool} from {source}")

        # one catalogue has songs, the other never comes back: the songs in hand are used,
        # after a short grace, not the built-in ones and not the whole wait
        def half(pace, progress=None, found=None):
            found.append("first-catalogue-song")
            threading.Event().wait(8)     # the second catalogue never comes back in time
            return ["first-catalogue-song", "second-catalogue-song"]

        real_grace = bed.ONLINE_GRACE_S
        bed.online, bed.ONLINE_WAIT_S, bed.ONLINE_GRACE_S = half, 10.0, 0.4
        t = time.time()
        pool, source = bed.candidates("calm", None)
        took = time.time() - t
        bed.ONLINE_WAIT_S, bed.ONLINE_GRACE_S = 0.5, real_grace
        check("one catalogue's songs are used when the other stalls", pool == ["first-catalogue-song"] and source == bed.ONLINE, f"{pool} from {source}")
        check("...after the short grace, not the whole wait", took < 3.0, f"{took:.1f} s")

        pool, source = bed.candidates("calm", ["mine"])
        check("the creator's own folder is never made to wait", pool == ["mine"] and source == "your music folder", source)
    finally:
        release.set()
        bed.online, bed.fallback, bed.ONLINE_WAIT_S = real_online, real_fallback, real_wait
    print("\nFAILED: " + ", ".join(failures) if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
