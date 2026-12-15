"""What AI may cost on a hosted copy: a cap per person and a cap for everyone, held before a call.

On the creator's own Mac the rule is hers: the AI switch, and every edit
shows its price first (oai.py). On a hosted copy someone else's key pays
for people who can't see the bill, so two hard limits sit under that rule:

- `VIBECUT_AI_USER_USD`  -- what one person's AI may cost in all (default $0.50)
- `VIBECUT_AI_TOTAL_USD` -- what everyone's AI together may cost (default $5)

They are enforced where a request leaves for the model (`oai.ask_json`),
not in the endpoints, so no feature can forget them: before the call the
most it could cost is *held* against both ledgers under a file lock; if
either has no room the call is never made. After it, the hold is replaced
by what the reply's usage says it cost -- also when the answer failed.

Two ledgers, plain JSON: the person's (`$VIBECUT_CACHE/spend.json`) and the
shared one (`$VIBECUT_LEDGER`, written by every worker under the same lock).
The costs kept on each project (`Project.events`, `_ai_spent`) stay what the
app shows per video; these ledgers are only the totals the caps are held to,
so deleting a project never gives its spending back.

Off the hosted copy `hold` always succeeds and nothing is written.
"""

from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

from . import hosted

try:
    import fcntl
except ImportError:     # not POSIX: no hosted copy runs there
    fcntl = None        # type: ignore[assignment]


class OverBudget(Exception):
    """Said to the person as it is."""


def user_cap() -> float:
    return hosted._num("VIBECUT_AI_USER_USD", 0.50)


def total_cap() -> float:
    return hosted._num("VIBECUT_AI_TOTAL_USD", 5.00)


def ai_allowed() -> bool:
    """On a hosted copy AI is off unless the owner turned it on for the
    deployment (`VIBECUT_HOSTED_AI=1`): the team's rule is that public copies
    run with AI off, so a key being present is not enough."""
    return (not hosted.on()) or os.environ.get("VIBECUT_HOSTED_AI") == "1"


def _user_file() -> Path:
    return Path(os.environ.get("VIBECUT_CACHE", "~/.cache/vibecut")).expanduser() / "spend.json"


def _total_file() -> Path | None:
    v = os.environ.get("VIBECUT_LEDGER")
    return Path(v) if v else None


@contextmanager
def _locked(path: Path):
    """The ledger at `path`, read under an exclusive lock and written back on the way out."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+") as fh:
        if fcntl:
            fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            fh.seek(0)
            try:
                data = json.loads(fh.read() or "{}")
            except ValueError:
                data = {}
            data.setdefault("spent", 0.0)
            data.setdefault("held", 0.0)
            data.setdefault("calls", 0)
            yield data
            fh.seek(0)
            fh.truncate()
            fh.write(json.dumps(data))
            fh.flush()
        finally:
            if fcntl:
                fcntl.flock(fh, fcntl.LOCK_UN)


def _ledgers() -> list[tuple[Path, float, str]]:
    out = [(_user_file(), user_cap(), "user")]
    if _total_file():
        out.append((_total_file(), total_cap(), "total"))
    return out


def hold(most: float) -> float:
    """Set `most` dollars aside for a call about to be made, or raise
    OverBudget and change nothing. -> what was held (pass it to `settle`)."""
    if not hosted.on():
        return 0.0
    if not ai_allowed():
        raise OverBudget("AI is switched off for the hosted beta.")
    most = max(0.0, float(most))
    taken: list[Path] = []
    for path, cap, who in _ledgers():
        with _locked(path) as d:
            if d["spent"] + d["held"] + most > cap + 1e-9:
                for p in taken:     # give back what the earlier ledger set aside
                    with _locked(p) as e:
                        e["held"] = max(0.0, e["held"] - most)
                left = max(0.0, cap - d["spent"] - d["held"])
                if who == "user":
                    raise OverBudget(f"You've reached the AI allowance for the beta (${cap:.2f} a person; "
                                     f"${left:.2f} is left, and this would need up to ${most:.2f}). "
                                     "Everything that doesn't use AI still works.")
                raise OverBudget("The beta's shared AI allowance is used up for now, so AI is paused for everyone. "
                                 "Everything that doesn't use AI still works.")
            d["held"] += most
        taken.append(path)
    return most


def settle(held: float, cost: float) -> None:
    """The call is over: the hold comes off and what it really cost goes on."""
    if not hosted.on():
        return
    for path, _cap, _who in _ledgers():
        with _locked(path) as d:
            d["held"] = max(0.0, d["held"] - float(held))
            d["spent"] = round(d["spent"] + max(0.0, float(cost)), 6)
            d["calls"] += 1
            d["at"] = time.time()


def state() -> dict:
    """For the app to show: what this person has left, and whether AI is on for the deployment."""
    if not hosted.on():
        return {"hosted": False}
    out = {"hosted": True, "allowed": ai_allowed(), "user_cap": user_cap()}
    for path, cap, who in _ledgers():
        try:
            d = json.loads(path.read_text() or "{}")
        except (OSError, ValueError):
            d = {}
        spent = float(d.get("spent") or 0.0)
        out[f"{who}_spent"] = round(spent, 4)
        out[f"{who}_left"] = round(max(0.0, cap - spent - float(d.get("held") or 0.0)), 4)
    return out
