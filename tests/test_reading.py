"""A clip read over time (web/backend/reading.py).

Each fixture differs from its control in one respect, and the reader must
both separate them and recover the seconds that were built in:

- a sentence said from 4.2 s gives a talk moment that holds the whole
  sentence with a breath either side; the same clip with nothing said
  gives none;
- laughter at 6-7 s gives a laugh moment that starts before the laugh (what
  led to it); none without;
- a stretch of movement from 3 to 6 s gives an action from just before it
  starts to just after it settles; a still clip gives a hold instead;
- an in or out point asked for inside a run of sound is moved into the
  nearest pause; with no pause in reach it stays;
- a sharp sound in the quiet is found at its second; an even level has none;
- the filmstrip shows more frames of the busy half of a clip than of the
  still half; an even clip is spread evenly.

    python tests/test_reading.py
"""

from __future__ import annotations

import os
import sys
import tempfile

os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-reading-")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402

import fake_shoot as fs  # noqa: E402
from web.backend import reading  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def kinds(ms):
    return [m["kind"] for m in ms]


print("a sentence is a moment, whole")
said = fs.sentence("ok this is the best coffee here", 4.2)          # 4.2 .. 6.3
voice = [0.0] * 4 + [0.9] * 3 + [0.0] * 3
talk = reading.moments(fs.clip("talk", words=said, voice=voice), listen=False)
quiet = reading.moments(fs.clip("quiet"), listen=False)
t = [m for m in talk if m["kind"] == "talk"]
check("the clip with a sentence has a talk moment", len(t) == 1, str(kinds(talk)))
check("the clip with nothing said has none", "talk" not in kinds(quiet), str(kinds(quiet)))
if t:
    check("it starts before the first word, within a second", 3.2 <= t[0]["t0"] <= 4.2, f"{t[0]['t0']}")
    check("it ends after the last word, within a second", 6.3 <= t[0]["t1"] <= 7.3, f"{t[0]['t1']}")
    check("its line carries the words", "best coffee" in t[0]["what"], t[0]["what"])
ev = [e for e in reading.events(fs.clip("talk2", words=said, voice=voice), listen=False) if e["kind"] == "says"]
check("the sentence is one event at its seconds", len(ev) == 1 and abs(ev[0]["t0"] - 4.2) < 0.01 and abs(ev[0]["t1"] - 6.3) < 0.01,
      str(ev))

print("a laugh comes with what led to it")
lm = [m for m in reading.moments(fs.clip("laugh", laugh=[0, 0, 0, 0, 0, 0, 0.8, 0, 0, 0]), listen=False) if m["kind"] == "laugh"]
check("laughter at 6-7 s is a laugh moment", len(lm) == 1, str(lm))
check("no laughter, no laugh moment", "laugh" not in kinds(quiet))
if lm:
    check("it starts LEAD_S before the laugh", abs(lm[0]["t0"] - (6.0 - reading.LEAD_S)) < 0.05, f"{lm[0]['t0']}")
    check("it ends after the laugh has gone", 7.0 < lm[0]["t1"] <= 8.0, f"{lm[0]['t1']}")

print("an action runs from its start to where it settles")
moving = reading.moments(fs.clip("moving", motion=[5, 5, 5, 60, 60, 60, 5, 5, 5, 5]), listen=False)
am = [m for m in moving if m["kind"] == "action"]
check("movement from 3 to 6 s is an action", len(am) == 1, str(kinds(moving)))
check("a still clip has no action, and a hold", "action" not in kinds(quiet) and "hold" in kinds(quiet), str(kinds(quiet)))
if am:
    check("in just before it starts", 2.4 <= am[0]["t0"] <= 3.0, f"{am[0]['t0']}")
    check("out just after it settles", 6.0 <= am[0]["t1"] <= 6.7, f"{am[0]['t1']}")

print("a cut point goes to the pause, never into the sound")
lv = np.full(100, -20.0, np.float32)
lv[48:54] = -60.0                                                   # a pause at 4.8 .. 5.4
paused = fs.clip("paused", level=lv)
solid = fs.clip("solid", level=np.full(100, -20.0, np.float32))
got = reading._snap_out(paused, 4.5, 4.0, 5.5)
check("a point at 4.5 s moves into the pause at 4.8-5.4", 4.8 <= got <= 5.4, f"{got}")
check("with no pause in reach it stays where it was", reading._snap_out(solid, 4.5, 4.0, 5.5) == 4.5)
check("the pause is found at its seconds", [(round(a, 1), round(b, 1)) for a, b in reading.pauses(paused, 0.3)] == [(4.8, 5.4)],
      str(reading.pauses(paused, 0.3)))

print("a sharp sound is found at its second")
lv = np.full(100, -50.0, np.float32)
lv[62:64] = -12.0
check("a clink at 6.2 s", reading.accents(fs.clip("clink", level=lv)) == [6.2], str(reading.accents(fs.clip("clink2", level=lv))))
check("an even level has none", reading.accents(solid) == [])

print("the filmstrip looks where the picture changes")
busy = fs.clip("busy", seconds=40, motion=[2.0] * 20 + [70.0, 5.0] * 10)
even = fs.clip("even", seconds=40, motion=[10.0] * 40)
kb = reading.strip_times(busy, 12)
ke = reading.strip_times(even, 12)
late = sum(1 for k in kb if k >= 20)
check("more frames from the busy half than the still half", late > len(kb) - late, f"{len(kb) - late} still, {late} busy")
check("an even clip is not weighted to one half", abs(sum(1 for k in ke if k >= 20) - sum(1 for k in ke if k < 20)) <= 4,
      str(ke))
check("the first and last frames are always shown", kb[0] == 0 and kb[-1] == 39 and ke[0] == 0 and ke[-1] == 39)
check("never more than asked", len(kb) <= 12 and len(ke) <= 12, f"{len(kb)}, {len(ke)}")

print()
print("ALL PASS" if not failures else f"{len(failures)} FAILED: " + "; ".join(failures))
sys.exit(1 if failures else 0)
