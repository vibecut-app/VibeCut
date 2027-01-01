"""One caption colour for the whole video, and a shadow that follows what's behind it.

Fixtures differ in one respect at a time: the band under a caption bright
or dark, the top of the frame bright or dark, the background calm or busy.
The words' colour must never change; they get the deeper soft shadow only
where they would blend in.

    python tests/test_ink.py
"""

from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from web.backend import ink  # noqa: E402

PLAIN = {"color": "#ffffff", "accent": "#b9d9eb", "captions": "bottom", "backing": "shadow"}
H, W = ink.GRID_H, ink.GRID_W


def frame(top, bottom, n=4) -> np.ndarray:
    g = np.zeros((n, H, W, 3), dtype=np.uint8)
    g[:, : H // 2] = top
    g[:, H // 2:] = bottom
    return g


def run(clips: dict[str, np.ndarray], o: dict, style=PLAIN) -> dict:
    layout, t = [], 0.0
    for cid in clips:
        layout.append({"kind": "shot", "clip_id": cid, "src_start": 0.0, "src_end": 4.0,
                       "seq_start": t, "seq_end": t + 4.0})
        t += 4.0
    times = {cid: [0.0, 1.0, 2.0, 3.0] for cid in clips}
    return ink.inks([o], style, layout, clips, times)[0]


def cap(start=0.5, end=3.5, sub=""):
    return {"id": "o1", "kind": "caption", "text": "8:35 am", "sub": sub, "pos": "bottom",
            "start": start, "end": end, "shown_end": end}


def main() -> int:
    failures = []

    def check(name: str, cond: bool, got: str = "") -> None:
        print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
        if not cond:
            failures.append(name)

    blue_sky, pavement = (90, 140, 210), (40, 44, 52)
    white_wall = (236, 236, 232)

    dark = run({"a": frame(blue_sky, pavement)}, cap())
    check("white over dark pavement: nothing added", dark == cap(), str(dark))
    bright = run({"a": frame(blue_sky, white_wall)}, cap())
    check("white over a white wall: the deeper soft shadow", bright.get("halo") == ink.HALO, str(bright))
    check("…and only that: the colour stays the video's one colour", set(bright) - set(cap()) == {"halo"}, str(bright))

    flipped = run({"a": frame(white_wall, pavement)}, cap())
    check("only what's under the words counts: a bright top doesn't change a bottom caption", "halo" not in flipped)
    second = run({"a": frame(blue_sky, pavement), "b": frame(blue_sky, white_wall)}, cap(5.0, 7.5))
    first = run({"a": frame(blue_sky, pavement), "b": frame(blue_sky, white_wall)}, cap(0.5, 3.5))
    check("only the shot the caption is on counts", "halo" in second and "halo" not in first)

    busy = np.zeros((4, H, W, 3), dtype=np.uint8)
    busy[:, :, ::2] = 250
    busy[:, :, 1::2] = 10
    halo = run({"a": busy}, cap())
    check("a frame both black and white under the words: a halo", "halo" in halo, str(halo))

    split = np.zeros((4, H, W, 3), dtype=np.uint8)
    split[:] = white_wall
    split[:, 12:, 14:20] = (12, 12, 14)   # black trousers in the middle of the band
    sp = run({"a": split}, cap())
    check("pale wall with black trousers under the words: still white, on the deeper shadow", sp.get("halo") == ink.HALO and "ink" not in sp, str(sp))
    # a colour picked by hand is kept as picked; a glow carries it where it blends in
    mine = {**PLAIN, "text_color": "#ffd84d"}
    kept = run({"a": frame(blue_sky, pavement)}, cap(), mine)
    check("picked yellow over dark pavement: kept, nothing added", "halo" not in kept, str(kept))
    wall = run({"a": frame(white_wall, white_wall)}, cap(), mine)
    check("picked yellow over a white wall: still yellow, with a dark glow", "ink" not in wall and wall.get("halo") == ink.HALO, str(wall))
    black = run({"a": frame(blue_sky, pavement)}, cap(), {**PLAIN, "text_color": "#141414"})
    check("picked black over dark pavement: a light glow", black.get("halo") == ink.HALO_LIGHT, str(black))
    boxed = run({"a": frame(blue_sky, white_wall)}, cap(), style={**PLAIN, "backing": "box"})
    check("words on a box are left alone", "halo" not in boxed)
    check("no tones (not indexed yet): nothing changes", ink.inks([cap()], PLAIN, [], {}, {}) == [cap()])

    big = np.zeros((2, 216, 384, 3), dtype=np.uint8)
    big[:, 108:] = 200
    g = ink.grid(big)
    check("the grid is a block mean, 32x18", g.shape == (2, H, W, 3) and g[0, 0, 0, 0] == 0 and g[0, -1, -1, 0] == 200)

    print(f"\n{'all passed' if not failures else f'{len(failures)} failed'}")
    return 1 if failures else 0


def test_ink() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
