"""Work that is asked for again and again with the same inputs, done once.

Why this exists (the profile of 2026-12-14, `design/eval/perf_bench.py`):
every read of the session rebuilt the story proposals (a k-means over the
shoot), replayed the turn log to find the board before the latest turn and
worked out each caption's colour against the footage behind it, although
none of their inputs had changed. On 14 real clips that was 0.4 s a read
and 0.7 s for the smallest edit, with the app's one lock held.

Nothing here changes an answer. A `Memo` hands back what the same function
returned for the same inputs, and the inputs are named exactly:

- by *content* (`digest`: the JSON of small things -- a direction, a board's
  ops, the timeline's items), or
- by *identity* (`ident`) for the big things that are replaced, never edited
  in place, when they change -- the catalogue, a clip's record and its
  readings. An identity is only safe while the object lives, so the memo
  keeps the object itself beside the answer (`pin`): its address can't be
  handed to something else while the entry is there.

`VIBECUT_PERF=0` turns every memo off (each call computes, as before); the
benchmark uses that to time the same code both ways. `stats()` says how
often each was asked and how often it had the answer.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from collections import OrderedDict

import numpy as np


def on() -> bool:
    return os.environ.get("VIBECUT_PERF", "1") != "0"


def _plain(o):
    if isinstance(o, (set, frozenset)):
        return sorted(o, key=repr)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, bytes):
        return hashlib.sha1(o).hexdigest()
    if hasattr(o, "__dict__"):
        return vars(o)
    return repr(o)


def digest(*things) -> str:
    """A name for some small content: equal content, equal name."""
    raw = json.dumps(things, sort_keys=True, default=_plain, separators=(",", ":"))
    return hashlib.sha1(raw.encode()).hexdigest()


def ident(*objs) -> tuple:
    """A name for objects that are replaced when they change. Pass the same
    objects as `pin` so the name stays theirs."""
    return tuple(id(o) for o in objs)


class Memo:
    def __init__(self, name: str, size: int = 16) -> None:
        self.name, self.size = name, size
        self._d: OrderedDict = OrderedDict()
        self._lock = threading.Lock()
        self.hits = self.misses = 0
        MEMOS[name] = self

    def get(self, key, make, pin=()):
        """`make()` for a key not seen (or with the memos off), else its answer
        as returned before. What comes back is shared: read it, don't edit it."""
        if not on():
            return make()
        with self._lock:
            if key in self._d:
                self._d.move_to_end(key)
                self.hits += 1
                return self._d[key][0]
        val = make()                      # outside the lock: a slow make never holds up another key
        with self._lock:
            self.misses += 1
            self._d[key] = (val, pin)
            self._d.move_to_end(key)
            while len(self._d) > self.size:
                self._d.popitem(last=False)
        return val

    def clear(self) -> None:
        with self._lock:
            self._d.clear()


MEMOS: dict[str, Memo] = {}


def stats() -> dict:
    return {"on": on(), "memos": {n: {"hits": m.hits, "misses": m.misses, "kept": len(m._d)} for n, m in MEMOS.items()}}


def clear() -> None:
    for m in MEMOS.values():
        m.clear()
