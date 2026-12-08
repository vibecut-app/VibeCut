"""The song chooser learnt from pros' vlogs (taste/musicfit.py).

As every rule here, it has to *move* with what was built in:

1. Made-up pros whose footage chose their song (quick shots, quick songs;
   outdoors, bright songs): tested on creators it never saw, the model
   finds their songs far above chance and above the tempo rule, and is
   trusted. The same vlogs with the songs shuffled between them: the model
   is at chance and not trusted.
2. Reading a vlog's music: only the seconds with music and no voice count;
   the tempo comes from the longest run; too little music says nothing.
3. In Make: a trusted model leans the song that fits; an untrusted one,
   and no creator swaps yet, lean nothing; the creator's own swaps teach
   the personal layer only from MIN_PICKS on.
4. A plan's footage reads the same numbers a pro's description does.

    python tests/test_musicfit.py
"""

from __future__ import annotations

import math
import os
import random
import sys
import tempfile
from pathlib import Path

import numpy as np

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-fit-"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cutgrammar import music as mu  # noqa: E402
from taste import musicfit as mf  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def pros(n_creators: int = 12, per: int = 6, linked: bool = True, seed: int = 1) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for c in range(n_creators):
        for k in range(per):
            shot = math.exp(rng.uniform(math.log(0.8), math.log(6)))
            outdoor = rng.random()
            f = {"shot_s": shot, "motion": rng.uniform(5, 40), "voice": rng.uniform(0, 0.6),
                 "face": rng.uniform(0, 0.8), "laugh": rng.uniform(0, 0.05), "outdoor": outdoor,
                 "short": float(rng.random() < 0.4)}
            bpm = 134 - 20 * math.log(shot) + rng.gauss(0, 4)
            bright = 2 ** (10 + 1.5 * outdoor + rng.gauss(0, 0.15))
            m = {"bpm": bpm, "bright": bright, "filled": rng.uniform(0.8, 1.0), "swell": rng.uniform(0.15, 0.35)}
            out.append({"id": f"C{c}V{k}", "creator": f"c{c}", "group": "long", "f": f, "m": m})
    if not linked:
        ms = [v["m"] for v in out]
        rng.shuffle(ms)
        for v, m in zip(out, ms):
            v["m"] = m
    return out


class T:
    def __init__(self, id, bpm, bright, energy=None):
        self.id, self.bpm, self.path, self.title = id, bpm, f"/nowhere/{id}.mp3", id
        self.meta = {"bright": bright}
        self.energy = energy if energy is not None else np.linspace(0.2, 1, 120, dtype=np.float32)


def main() -> int:
    print("it learns what was built in, and only that")
    linked = pros()
    rep = mf.evaluate(linked)
    check("finds the pros' songs far above chance", rep["model"] > 0.8, str(rep))
    check("...and above the tempo rule, on creators it never saw", rep["gain_low"] > 0, str(rep["gain_low"]))
    check("trusted", mf.wins(rep))
    shuffled = mf.evaluate(pros(linked=False))
    check("songs shuffled between vlogs: about chance", 0.35 < shuffled["model"] < 0.65, str(shuffled["model"]))
    check("...and not trusted", not mf.wins(shuffled))
    check("too few creators is never trusted", not mf.wins(mf.evaluate(pros(n_creators=4))))

    print("reading a vlog's music")
    sr = 16000
    n = 60
    t = np.arange(n * sr) / sr
    beat = 0.5    # 120 BPM
    audio = (0.6 * np.exp(-40 * np.mod(t, beat)) * np.sin(2 * np.pi * 880 * t) + 0.1 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    music = [0.9] * n
    voice = [0.0] * 40 + [0.9] * 20          # the last 20 s are talk over the music
    rec = mf.read_video("x", id="V1", group="long", creator="c", per={"music": music, "voice": voice}, audio=audio)
    check("only music without a voice counts", rec["music_s"] == 40, str(rec["music_s"]))
    check("its tempo read on the longest run", rec["music"]["bpm"] and abs(rec["music"]["bpm"] - 120) < 3,
          str(rec["music"]))
    check("brightness and fill read", rec["music"]["bright"] and rec["music"]["filled"] is not None)
    rec = mf.read_video("x", id="V2", group="long", creator="c", per={"music": [0.9] * 10 + [0.0] * 50, "voice": [0.0] * n},
                        audio=audio)
    check("too little music says nothing", "music" not in rec and rec["music_s"] == 10)
    check("no classifier, no reading", "music" not in mf.read_video("x", id="V3", group="long", creator="c",
                                                                    per={}, audio=audio))

    print("in Make")
    model = mf.fit(linked)
    model["trusted"] = True
    quick = {"shot_s": 0.9, "motion": 30, "voice": 0.1, "face": 0.3, "laugh": 0.0, "outdoor": 0.9, "short": 1.0}
    slow = dict(quick, shot_s=5.5, outdoor=0.1)
    fast_bright, slow_warm = T("a", 145, 2 ** 11.4), T("b", 82, 2 ** 10.1)
    pool = [fast_bright, slow_warm]
    none_yet = {"v": mf.VERSION, "w": [0.0] * len(model["w"]), "picks": 0}
    lean = mf.lean(quick, pool, model=model, own=none_yet)
    check("quick outdoor footage leans the quick bright song", lean(fast_bright) > lean(slow_warm),
          f"{lean(fast_bright):.3f} vs {lean(slow_warm):.3f}")
    lean = mf.lean(slow, pool, model=model, own=none_yet)
    check("held indoor footage leans the slow warm one", lean(slow_warm) > lean(fast_bright))
    check("never more than it may add", max(abs(lean(x)) for x in pool) <= mf.MODEL_W + 1e-9)
    untrusted = dict(model, trusted=False)
    check("an untrusted model and no swaps lean nothing", mf.lean(quick, pool, model=untrusted, own=none_yet) is None)

    path = Path(os.environ["VIBECUT_CACHE"]) / "music-fit.json"
    for k in range(mf.MIN_PICKS):
        if k == mf.MIN_PICKS - 1:
            check("before enough swaps, the creator's layer waits",
                  mf.lean(quick, pool, model=untrusted, own=mf.mine()) is None)
        mf.learn_pick(quick, slow_warm, pool, path=path)
    own = mf.mine()
    check("each swap is kept", own["picks"] == mf.MIN_PICKS, str(own["picks"]))
    lean = mf.lean(quick, pool, model=untrusted, own=own)
    check("after her swaps, what she picked leans ahead under the same footage",
          lean is not None and lean(slow_warm) > lean(fast_bright))
    check("...by at most MINE_W", max(abs(lean(x)) for x in pool) <= mf.MINE_W + 1e-9)
    check("no footage, nothing learnt", mf.learn_pick(None, slow_warm, pool, path=path) is False)

    print("a plan's footage, read as a pro's description is")
    from web.backend import select as sel, storyboard as sb

    def pick(cid, a, b):
        base = {k: None for k in sb.Shot.__dataclass_fields__}
        base.update(id=f"{cid}:0", clip_id=cid)
        return sel.Pick(shot=sb.Shot(**base), role="filler", start=a, end=b, score=0.5, why="")
    p1, p2 = pick("c1", 0, 2), pick("c2", 1, 5)
    plan = sel.Plan(hook=[], sessions=[[p1, p2]], titles=[])
    clips = {"c1": {"signals": {"motion": [10, 10, 10]}, "sound": {"voice": [1, 1, 1], "laughter": [0, 0, 0]},
                    "faces": [[1, 0], [1, 0], [1, 0]]},
             "c2": {"signals": {"motion": [30] * 6}, "sound": {"voice": [0] * 6, "laughter": [0] * 6},
                    "faces": [[0, 0]] * 6}}
    f = mf.footage_of(plan, clips, short=False)
    check("median shot held", f["shot_s"] == 3.0, str(f))
    check("motion, voice and face weighted by how long each is on screen",
          abs(f["motion"] - (10 * 2 + 30 * 4) / 6) < 0.01 and abs(f["voice"] - 2 / 6) < 0.01 and abs(f["face"] - 2 / 6) < 0.01,
          str(f))
    _ = mu

    print()
    print("all checks passed" if not failures else f"{len(failures)} failed: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
