"""Swipes read as the cut they are (style._wipes).

Bench 2026-12-07: a wide export's swipes went unread, the two shots either
side read as one, and the critic's score moved with the transitions, not the
edit. Four files, each differing from the others in one respect:

- two pictures joined by ffmpeg's slideleft (the export's swipe): one join,
  at the swipe's middle, read as a cut;
- the same two pictures joined by a hard cut (control): one cut, same place;
- the same two joined by a dissolve: read as a dissolve, not a swipe;
- one picture panned half its width over 2 s (a camera move, control): no join.
  (A whip, half its width in a second, does read as a join at its end:
  a viewer sees a new picture there too.)

    python tests/test_wipes.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from cutgrammar import media, style  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def ff(*a: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)


def main() -> int:
    d = Path(tempfile.mkdtemp(prefix="vibecut-wipes-"))
    a = "testsrc2=s=320x180:r=30:d=3"
    pat = ("color=c=black:s={w}x180:r=30:d={d},format=rgb24,"
           "geq=r='128+100*sin(X/11)*cos(Y/9)':g='128+90*sin((X+Y)/17)':b='128+100*cos(X/23-Y/13)'")
    b = pat.format(w=320, d=3)
    enc = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-an"]
    files = {}
    for name, how in (("swipe", "xfade=transition=slideleft:duration=0.3:offset=2.7"),
                      ("dissolve", "xfade=transition=fade:duration=0.6:offset=2.4")):
        files[name] = d / f"{name}.mp4"
        ff("-f", "lavfi", "-i", a, "-f", "lavfi", "-i", b, "-filter_complex",
           f"[0:v]format=yuv420p,settb=AVTB[x];[1:v]trim=duration=3,format=yuv420p,settb=AVTB[y];[x][y]{how}",
           *enc, str(files[name]))
    files["cut"] = d / "cut.mp4"
    ff("-f", "lavfi", "-i", a, "-f", "lavfi", "-i", b, "-filter_complex",
       "[0:v]format=yuv420p[x];[1:v]trim=duration=3,format=yuv420p[y];[x][y]concat=n=2:v=1",
       *enc, str(files["cut"]))
    files["pan"] = d / "pan.mp4"
    ff("-f", "lavfi", "-i", pat.format(w=480, d=6), "-vf",
       "crop=320:180:'min(160,t*160/2.0)':0,format=yuv420p", "-t", "6", *enc, str(files["pan"]))

    read = {k: style.transitions(media.load(str(p))) for k, p in files.items()}
    for k, v in read.items():
        print("   ", k, [(x["t"], x["kind"]) for x in v])
    sw, cut = read["swipe"], read["cut"]
    check("a swipe is one join, read as a cut", len(sw) == 1 and sw[0]["kind"] == "cut", str(sw))
    check("…at the swipe's middle (2.85 s)", len(sw) == 1 and abs(sw[0]["t"] - 2.85) <= 0.1, str(sw))
    check("a hard cut of the same pictures is one cut (control)", len(cut) == 1 and cut[0]["kind"] == "cut", str(cut))
    dis = read["dissolve"]
    check("a dissolve stays a dissolve", len(dis) == 1 and dis[0]["kind"] == "dissolve", str(dis))
    check("a camera panning half its width over 2 s is no join (control)", not read["pan"], str(read["pan"]))
    print(f"\n{len(failures)} failure(s)")
    return 1 if failures else 0


def test_wipes() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
