"""A clip that already holds cuts (inner.py, cycle 11): its cuts are found,
a clip whose light changes without a cut gives none, and a window never
starts or ends on a sliver of one of its pieces.

Run: python tests/test_inner_cuts.py
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TMP = tempfile.mkdtemp(prefix="vc-inner-")
os.environ["VIBECUT_CACHE"] = TMP
os.environ.setdefault("VIBECUT_CUTS", "0")
os.environ["VIBECUT_INNER"] = "1"

import numpy as np  # noqa: E402

from web.backend import inner, select as sel, storyboard as sb  # noqa: E402

fails = []


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        fails.append(what)


def ff(args, out):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *args, out], check=True)
    return out


# a montage: two different pictures, each moving, cut at 2.0 s
mont = ff(["-f", "lavfi", "-i", "testsrc=size=320x180:rate=30:duration=2",
           "-f", "lavfi", "-i", "mandelbrot=size=320x180:rate=30",
           "-filter_complex", "[1]trim=duration=2,setpts=PTS-STARTPTS[b];[0][b]concat=n=2:v=1[v]",
           "-map", "[v]", "-c:v", "libx264", "-pix_fmt", "yuv420p"], os.path.join(TMP, "montage.mp4"))
# the control: one picture whose light rises over the same 4 s (a lamp coming on, a cloud)
# (a slowly pushed-in picture; testsrc's counter and a plain gradient trip the detector
# on their own, real phone footage with the same ramp doesn't)
lamp = ff(["-f", "lavfi", "-i", "smptehdbars=s=320x180:r=30:d=4",
           "-vf", "zoompan=z='1+0.002*on':d=1:s=320x180,eq=brightness='-0.3+0.15*t':eval=frame", "-c:v", "libx264", "-pix_fmt", "yuv420p"],
          os.path.join(TMP, "lamp.mp4"))

cm = {"id": "mont", "path": mont}
cl = {"id": "lamp", "path": lamp}
c_m = inner.cuts(cm)
c_l = inner.cuts(cl)
check(len(c_m) == 1 and abs(c_m[0] - 2.0) < 0.1, f"the montage's cut is found at 2.0 s ({c_m})")
check(c_l == [], f"a light change is no cut ({c_l})")
check((Path(TMP) / "clips" / "mont" / "inner_cuts.json").exists(), "cached beside the index")

ps = inner.pieces(cm, 0.0, 4.0)
check(len(ps) == 2 and ps[0][1] < 2.0 < ps[1][0], f"two pieces either side of the cut ({ps})")


def shot(cid):
    return sb.Shot(id=f"{cid}#0", clip_id=cid, clip_name=cid, index=0, start=0.0, end=4.0, thumb="",
                   quality=0.5, aesthetic=None, utility=False, when=None, gps=None, labels={}, faces=0,
                   face_area=0.0, activity=20.0, vec=np.zeros(4, dtype=np.float32))


clips = {"mont": cm, "lamp": cl}
SL = inner.SLIVER_S
for want in (0.8, 1.0, 1.5, 2.2, 3.0):
    a, b, short = sel.window(clips, shot("mont"), want)
    ok = not (a < 2.0 < b) or (2.0 - a >= SL - 1e-3 and b - 2.0 >= SL - 1e-3)
    check(ok and b - a >= SL - 1e-3, f"a {want} s window on the montage has no sliver at either end ({a}-{b})")
# a window the rule would end 0.2 s past the cut moves back onto it
a, b = inner.no_slivers(cm, 0.0, 4.0, 0.6, 2.2)
check(b <= 2.0 and a == 0.6, f"an end 0.2 s into the next piece comes back to the cut ({a}-{b})")
a, b = inner.no_slivers(cm, 0.0, 4.0, 1.8, 3.4)
check(a >= 2.0 and b == 3.4, f"a start 0.2 s before the cut moves on to it ({a}-{b})")
a, b = inner.no_slivers(cm, 0.0, 4.0, 1.0, 3.0)
check((a, b) == (1.0, 3.0), f"a window with a second either side keeps the montage's cut inside ({a}-{b})")
a, b, short = sel.window(clips, shot("lamp"), 3.0)
check(b - a >= 2.99 and not short, f"the lamp clip's window is as long as asked ({a}-{b})")
os.environ["VIBECUT_INNER"] = "0"
check(inner.enabled() is False, "VIBECUT_INNER=0 turns it off")

print(f"\n{len(fails)} failed" if fails else "\nall passed")
sys.exit(1 if fails else 0)
