"""The spending cap: no paid call is made that could take the ledger past it.

Every model call is reserved at its *worst* price before it is sent and
settled at what the reply says it used (or at the estimate, marked so,
when the reply doesn't say). The ledger outlives a run, so the cap holds
across runs until someone resets it. A key being present is not a yes:
`allow()` is False until a cap was passed in by the person running it.
"""

from __future__ import annotations

import time
from pathlib import Path

from . import config


class OverCap(Exception):
    pass


class Ledger:
    def __init__(self, cap_usd: float, path: Path | None = None, cfg: dict | None = None):
        self.cap = float(cap_usd)
        self.path = path or config.data_dir(cfg) / "spend.json"
        self.rows: list[dict] = config.read_json(self.path, {"rows": []})["rows"]

    @property
    def spent(self) -> float:
        return round(sum(r["usd"] for r in self.rows), 6)

    @property
    def left(self) -> float:
        return max(0.0, self.cap - self.spent)

    def allow(self, worst_usd: float) -> bool:
        return self.cap > 0 and self.spent + worst_usd <= self.cap + 1e-9

    def reserve(self, worst_usd: float, what: str) -> None:
        if not self.allow(worst_usd):
            raise OverCap(f"{what}: could cost ${worst_usd:.2f}, ${self.left:.2f} left of the ${self.cap:.2f} cap")

    def settle(self, usd: float, what: str, basis: str, **more) -> None:
        self.rows.append({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "usd": round(float(usd), 6),
                          "what": what, "basis": basis, **more})
        config.write_json(self.path, {"rows": self.rows})
