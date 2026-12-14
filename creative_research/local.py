"""Exact measurement of an authorized local file, on this machine, free.

A model watching one frame a second cannot count quick cuts. For a file
someone with the rights handed over, every frame is read once (through
cutgrammar's own decoder and cut detector; nothing of theirs is changed)
and the shot lengths come back as measurements, marked `by:
local_measurement`, the one case a number is kept as `observed`.

Only numbers leave this module: no frame, no sound, no words.
"""

from __future__ import annotations

import statistics


def _mmss(t: float) -> str:
    return f"{int(t) // 60:02d}:{int(t) % 60:02d}"


def measure(ref: dict, limit_s: float | None = None) -> dict:
    """Shot lengths and cut rate of a local authorized reference, as findings."""
    if ref.get("kind") != "local_authorized" or not ref.get("ok"):
        raise ValueError("local measurement is only for an authorized local file")
    from cutgrammar import media, shots as sh   # read-only use of the measuring engine
    m = media.load(ref["path"], limit_s=limit_s)
    found = sh.detect(m)
    durs = [s.duration for s in found]
    if not durs or m.duration <= 0:
        return {"findings": [], "shots": []}
    q = statistics.quantiles(durs, n=10) if len(durs) >= 10 else None
    opening = [s.duration for s in found if s.start_t < 15.0]

    def f(statement: str, value: float, unit: str, at=None) -> dict:
        return {"level": "micro", "aspect": "shot_duration", "statement": statement, "basis": "observed",
                "at": at or ["00:00"], "measure": {"value": round(value, 3), "unit": unit}, "by": "local_measurement"}

    out = [f("Median shot length over the measured stretch, from every frame.", statistics.median(durs), "s"),
           f("Cuts per minute over the measured stretch.", (len(durs) - 1) / m.duration * 60, "per_min"),
           f("Share of shots shorter than one second.", sum(d < 1.0 for d in durs) / len(durs), "share"),
           f("Median shot length in the first fifteen seconds.", statistics.median(opening), "s")]
    if q:
        out.append(f("Shot length the shortest tenth of shots stay under.", q[0], "s"))
        out.append(f("Shot length the longest tenth of shots exceed.", q[-1], "s"))
    longest = max(found, key=lambda s: s.duration)
    out.append(f("The longest held shot.", longest.duration, "s", [_mmss(longest.start_t)]))
    return {"findings": out, "measured_s": round(m.duration, 2),
            "shots": [[round(s.start_t, 3), round(s.end_t, 3)] for s in found],
            "limits": ["Hard cuts only: dissolves and fades are not detected as cuts."]}
