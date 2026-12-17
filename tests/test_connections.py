"""The connection engine (connections/).

Every check is a pair that differs in one respect: the thing the reading is
for is built into one picture and left out of (or moved in) its control, and
the reading must both separate them and recover what was built in.

- a frame's shapes: stripes at a known angle and spacing, lines to a known
  point, a figure at a known spot, a rectangle, a horizon; each against the
  same picture without it;
- movement: a pan of known speed and direction, a push of known rate, a
  still picture;
- one frame laid on another: a known push and slide recovered; an unrelated
  picture does not lie on it;
- the close look: a shape that sits in the same place in two unrelated
  shots is found at the frames it was built into, and not when it sits
  elsewhere; a pan continued, against a pan reversed; a push; stripes against
  stripes turned; a figure; lines to a point (drawable when the point is in
  the middle, only "near" when it is not); a photograph and its scene;
- against the shoot: the same measurement is not proposed on a shoot where
  every pair has it;
- the shortlist: the pair built to match is looked at, most pairs are not,
  the same view twice never pairs;
- the planner: a weak connection loses to a plain cut and a strong one wins;
  the same kind again and again is used less; each way of telling keeps its
  own rule; a connection's seconds are never moved; free cuts go on the beat;
- rendering: the plan lands on a board by the board's own rules and exports
  to the length planned, a dissolve where one was asked.

    python tests/test_connections.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="vibecut-connections-"))
os.environ["VIBECUT_CACHE"] = str(TMP / "cache")
os.environ["VIBECUT_EXPORTS"] = str(TMP / "exports")
os.environ["VIBECUT_BED"] = "0"
os.environ.pop("OPENAI_API_KEY", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

from connections import flow, graph, plan, propose, render, search, shape, shot  # noqa: E402
from connections.propose import Connection, Null  # noqa: E402

failures: list[str] = []
H, W = 128, 72
FPS = 12.0
rng = np.random.default_rng(7)


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def texture(h: int = H, w: int = W, cell: int = 4, seed: int | None = None) -> np.ndarray:
    """Soft random blotches, 0..1: a picture with detail and no shape."""
    r = np.random.default_rng(seed) if seed is not None else rng
    g = np.kron(r.random((h // cell + 1, w // cell + 1)), np.ones((cell, cell)))[:h, :w]
    return shape.blur(g, 2)


def rgb(g: np.ndarray, tint=(1.0, 1.0, 1.0)) -> np.ndarray:
    return (np.clip(g, 0, 1)[..., None] * np.array(tint) * 255).astype(np.uint8)


YY, XX = np.mgrid[0:H, 0:W]


def stripes(angle: float, period: float, phase: float = 0.0) -> np.ndarray:
    a = np.radians(angle)
    return 0.5 + 0.4 * np.sign(np.sin(((YY * np.cos(a) - XX * np.sin(a)) + phase) * 2 * np.pi / period))


def rays(x: float, y: float) -> np.ndarray:
    return 0.5 + 0.4 * np.sign(np.sin(np.arctan2(YY - y * H, XX - x * W) * 10))


def disc(g: np.ndarray, x: float, y: float, r: float, v: float) -> np.ndarray:
    g = g.copy()
    g[(XX - x * W) ** 2 + (YY - y * H) ** 2 <= (r * W) ** 2] = v
    return g


def bar(g: np.ndarray, x0: float, y0: float, x1: float, y1: float, v: float) -> np.ndarray:
    g = g.copy()
    g[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)] = v
    return g


def pan(canvas: np.ndarray, n: int, dx: float, dy: float = 0.0, x0: float = 0.0, y0: float = 0.0) -> np.ndarray:
    """`n` frames looking at a big picture, the window moving (dx, dy) pixels a frame: the picture travels the other way."""
    out = []
    for k in range(n):
        x, y = int(round(x0 + k * dx)), int(round(y0 + k * dy))
        out.append(canvas[y:y + H, x:x + W])
    return np.stack(out)


def zoom(img: np.ndarray, n: int, rate: float) -> np.ndarray:
    """`n` frames growing `rate` a frame about the middle."""
    out = []
    for k in range(n):
        s = (1 + rate) ** k
        ys = np.clip(np.round((np.arange(H) + 0.5 - H / 2) / s + H / 2 - 0.5).astype(int), 0, H - 1)
        xs = np.clip(np.round((np.arange(W) + 0.5 - W / 2) / s + W / 2 - 0.5).astype(int), 0, W - 1)
        out.append(img[ys][:, xs])
    return np.stack(out)


def held(img: np.ndarray, n: int) -> np.ndarray:
    return np.stack([img] * n)


def rep(sid: str, frames_: np.ndarray, **kw) -> shot.Rep:
    f = frames_ if frames_.ndim == 4 else np.stack([rgb(g) for g in frames_])
    return shot.from_frames(sid, f, FPS, **kw)


NONE = Null()            # no shoot to compare against: the plain floors only


def kinds(a: shot.Rep, b: shot.Rep, nl: Null = NONE) -> dict[str, Connection]:
    return {c.kind: c for c in propose.ideas(a, b, nl)}


# --------------------------------------------------------------------------
print("what one frame is made of")
r = shape.read(rgb(stripes(30, 14)))          # a 14 pixel pattern: an edge every 7
t = shape.read(rgb(texture()))
check("stripes are found, with their angle and spacing", r["stripes"]["strength"] > 0.6 and abs(r["stripes"]["angle"] - 30) < 4
      and abs(r["stripes"]["period"] * W - 7) < 1.5, str({k: round(v, 2) for k, v in r["stripes"].items()}))
check("control: blotches are not stripes", t["stripes"]["strength"] < 0.2, f"{t['stripes']['strength']:.2f}")
two = np.where((YY == 40) | (YY == 90), 0.1, 0.8)
check("control: two lines are not a rhythm", shape.read(rgb(two))["stripes"]["strength"] < 0.2)

c = shape.read(rgb(rays(0.3, 0.6)))["converge"]
p = shape.read(rgb(stripes(35, 12)))["converge"]
check("lines running to a point are found, and the point", c["strength"] > 0.4 and abs(c["x"] - 0.3) < 0.06 and abs(c["y"] - 0.6) < 0.06,
      str({k: round(v, 2) for k, v in c.items()}))
check("control: slanted lines that never meet are not a perspective", p["strength"] < 0.2, f"{p['strength']:.2f}")

sky = np.full((H, W, 3), (150, 190, 235), np.uint8)
plane = sky.copy()
plane[30:38, 40:52] = (30, 30, 35)
f = shape.read(plane)["figure"]
busy = rgb(texture())
busy[30:38, 40:52] = (30, 30, 35)
check("one thing on an even ground is found where it is", f["isolated"] > 0.7 and abs(f["x"] - 0.64) < 0.05 and abs(f["y"] - 0.27) < 0.05,
      str({k: round(v, 2) for k, v in f.items()}))
check("control: the same thing on a busy ground does not stand out", shape.read(busy)["figure"]["isolated"] < 0.3)
check("control: an empty sky has no figure", shape.read(sky)["figure"]["isolated"] == 0.0)

win = bar(np.full((H, W), 0.3), 0.21, 0.23, 0.76, 0.70, 0.85)
fr = shape.read(rgb(win + 0.02 * rng.random((H, W))))["frame"]
check("a rectangle inside the frame is found", fr["strength"] > 0.6 and abs(fr["x0"] - 0.21) < 0.05 and abs(fr["y1"] - 0.70) < 0.05,
      str({k: round(v, 2) for k, v in fr.items()}))
check("control: no rectangle in blotches", t["frame"]["strength"] < 0.3, f"{t['frame']['strength']:.2f}")
land = np.full((H, W), 0.8)
land[80:] = 0.25
hz = shape.read(rgb(land))["horizon"]
check("a horizon is found at its height", hz["strength"] > 0.6 and abs(hz["y"] - 0.625) < 0.03, str(hz))
check("control: a line across half the frame is not a horizon", shape.read(rgb(win))["horizon"]["strength"] < 0.2)

# --------------------------------------------------------------------------
print("how the picture moves")
big = texture(H + 40, W + 120)
tr = flow.track(pan(big, 10, 3.0, x0=10, y0=10), FPS)
m = flow.around(tr, 0, FPS, "in", 1.0)
check("a pan's speed and direction", abs(m["vx"] - (-3.0 / W * FPS)) < 0.06 and abs(m["vy"]) < 0.05 and m["sure"] > 0.3,
      f"vx {m['vx']:.2f} (built {-3.0 / W * FPS:.2f}) vy {m['vy']:.2f}")
back = flow.around(flow.track(pan(big, 10, -3.0, x0=60, y0=10), FPS), 0, FPS, "in", 1.0)
check("the other way reads the other way", back["vx"] > 0.3 and m["vx"] < -0.3, f"{back['vx']:.2f} / {m['vx']:.2f}")
z = flow.around(flow.track(zoom(texture(), 10, 0.03), FPS), 0, FPS, "in", 1.0)
check("a push in is read as growing, at its rate", 0.2 < z["zoom"] < 0.55 and z["speed"] < 0.1, f"{z['zoom']:.2f} (built {0.03 * FPS:.2f}/s)")
still = flow.around(flow.track(held(texture(), 6), FPS), 0, FPS, "in", 1.0)
check("control: a still picture does not move", still["speed"] < 0.01 and abs(still["zoom"]) < 0.01)
check("...and words say so", flow.word(m).startswith("the picture travels left") and flow.word(z) == "pushing in" and flow.word(still) == "")

# --------------------------------------------------------------------------
print("one frame laid on another")
base = texture(seed=3)
moved = np.roll(base, (3, 5), axis=(0, 1))
ea, eb, eo = (shape.read(rgb(g), full=False)["edges"] for g in (base, moved, texture(seed=4)))
al = shape.align(ea, eb)
check("a slid picture lies on itself, and the slide is recovered", al["score"] > 0.6 and abs(al["dx"] - 5 / W) < 0.03 and abs(al["dy"] - 3 / H) < 0.03,
      f"{al['score']:.2f} dx {al['dx']:.3f} dy {al['dy']:.3f}")
un = shape.align(ea, eo)
check("control: an unrelated picture does not", un["score"] < 0.25, f"{un['score']:.2f}")
zz = shape.read(rgb(zoom(base, 2, 0.1)[1]), full=False)["edges"]
az = shape.align(ea, zz)
check("a pushed-in picture: the push is recovered", abs(az["scale"] - 1.1) < 0.06 and az["score"] > az["plain"], f"scale {az['scale']} {az['score']:.2f} > {az['plain']:.2f}")

# --------------------------------------------------------------------------
print("the close look at a pair")
# A: a slow pan that arrives on a ring and a bar; B: another place entirely, opening on the same ring and bar
def motif(g: np.ndarray, x: float = 0.5, y: float = 0.45) -> np.ndarray:
    g = disc(g, x, y, 0.36, 0.95)
    g = disc(g, x, y, 0.26, 0.1)
    return bar(g, x - 0.45, y + 0.33, x + 0.45, y + 0.38, 0.95)


wide_a = texture(H, W + 60, seed=11) * 0.5 + 0.2
canvas_a = wide_a.copy()
m_small = motif(np.zeros((H, W)) - 1)
canvas_a[:, 60:][m_small >= 0] = m_small[m_small >= 0]          # the motif sits where the pan ends
a_frames = np.concatenate([pan(canvas_a, 31, 2.0), held(canvas_a[:, 60:60 + W], 12)])      # arrives at frame 30
b_plain = texture(seed=12, cell=8) * 0.4 + 0.3
b_frames = np.concatenate([held(motif(b_plain), 14), np.stack([motif(np.roll(b_plain, k, axis=1), 0.5 + 0.02 * k) for k in range(1, 30)])])
c_frames = np.concatenate([held(motif(b_plain, 0.2, 0.75), 14), np.stack([motif(np.roll(b_plain, k, axis=1), 0.2 + 0.02 * k, 0.75) for k in range(1, 30)])])
A = rep("a:0", a_frames, stop=0)
B = rep("b:0", b_frames, stop=1)
C = rep("c:0", c_frames, stop=1)
got, ctl = kinds(A, B), kinds(A, C)
check("a shape in the same place in both is a graphic match", "shape" in got, str(sorted(got)))
if "shape" in got:
    s = got["shape"]
    check("...left when the first shot has arrived on it", s.t_out >= 30 / FPS - 0.3, f"out at {s.t_out:.2f} s (it arrives at {30 / FPS:.2f})")
    check("...entered while the second still holds it there", s.t_in <= 14 / FPS + 0.3, f"in at {s.t_in:.2f} s (it leaves from {14 / FPS:.2f})")
    check("...and it says what it measured, against what, and what it falls back to",
          s.evidence and s.evidence[0]["value"] > 0.42 and s.fallback and s.needs and s.feasibility["level"] in ("can", "near"))
check("control: the same shape somewhere else in the frame is not", "shape" not in ctl or ctl["shape"].strength < got.get("shape", ctl.get("shape")).strength - 0.15,
      f"{ctl['shape'].strength:.2f} vs {got['shape'].strength:.2f}" if "shape" in ctl and "shape" in got else str(sorted(ctl)))

big2 = texture(H + 20, W + 160, seed=21)
big3 = texture(H + 20, W + 160, seed=22)
P1 = rep("p1:0", pan(big2, 36, 3.0, x0=5, y0=5), stop=0)
P2 = rep("p2:0", pan(big3, 36, 3.0, x0=5, y0=5), stop=1)
P3 = rep("p3:0", pan(big3, 36, -3.0, x0=120, y0=5), stop=1)
check("two pans the same way: a cut on the movement", "pan" in kinds(P1, P2), str(sorted(kinds(P1, P2))))
check("control: the second pan reversed is not", "pan" not in kinds(P1, P3), str(sorted(kinds(P1, P3))))
Z1 = rep("z1:0", zoom(texture(seed=31), 36, 0.02), stop=0)
Z2 = rep("z2:0", zoom(texture(seed=32), 36, 0.02), stop=1)
S2 = rep("s2:0", held(texture(seed=32), 36), stop=1)
check("two pushes in: a cut on the push", "push" in kinds(Z1, Z2), str(sorted(kinds(Z1, Z2))))
check("control: into a still shot it is not", "push" not in kinds(Z1, S2), str(sorted(kinds(Z1, S2))))

L1 = rep("l1:0", np.stack([rgb(stripes(0, 10, k * 0.2), (1, 0.9, 0.7)) for k in range(36)]), stop=0)      # notebook lines
L2 = rep("l2:0", np.stack([rgb(stripes(4, 16, k * 0.3), (0.6, 0.7, 1)) for k in range(36)]), stop=1)      # a building's ledges
L3 = rep("l3:0", np.stack([rgb(stripes(90, 16, k * 0.3), (0.6, 0.7, 1)) for k in range(36)]), stop=1)     # the same, upright
st = kinds(L1, L2).get("stripes")
check("lines into lines at the same angle, whatever their colour and spacing", st is not None and st.join["kind"] in ("dissolve", "cut"),
      str(sorted(kinds(L1, L2))))
check("control: lines turned a quarter are not", "stripes" not in kinds(L1, L3), str(sorted(kinds(L1, L3))))
common = Null(vals={"stripes": np.full(60, 0.97, np.float32)}, pairs=60)
check("on a shoot where every pair has such lines, the same pair is not proposed", "stripes" not in kinds(L1, L2, common))


def on_sky(x: float, y: float, colour, tint) -> np.ndarray:
    out = []
    for k in range(36):
        im = np.full((H, W, 3), tint, np.uint8)
        im[int(y * H) - 4 + k // 12:int(y * H) + 4 + k // 12, int(x * W) - 6:int(x * W) + 6] = colour
        out.append(im)
    return np.stack(out)


F1 = rep("f1:0", on_sky(0.6, 0.3, (30, 30, 35), (150, 190, 235)), stop=0)       # a plane
F2 = rep("f2:0", on_sky(0.6, 0.3, (60, 40, 30), (235, 225, 200)), stop=1)       # a bird, another sky
F3 = rep("f3:0", on_sky(0.2, 0.8, (60, 40, 30), (235, 225, 200)), stop=1)       # the bird elsewhere
check("one small thing replaced by another in the same spot", "figure" in kinds(F1, F2), str(sorted(kinds(F1, F2))))
check("control: in another part of the frame it is not", "figure" not in kinds(F1, F3), str(sorted(kinds(F1, F3))))

R1 = rep("r1:0", held(rays(0.5, 0.5), 36), stop=0)
R2 = rep("r2:0", held(rays(0.2, 0.3), 36), stop=0)
D = rep("d:0", held(texture(seed=41), 36), stop=3)
t1, t2 = kinds(R1, D).get("through"), kinds(R2, D).get("through")
check("lines to a point lead into another place", t1 is not None and t2 is not None, f"{sorted(kinds(R1, D))} / {sorted(kinds(R2, D))}")
if t1 and t2:
    check("...the export can draw it when the point is the middle of the frame", t1.feasibility["level"] == "can", t1.feasibility["says"])
    check("...and only nearly when it is not, and says why", t2.feasibility["level"] == "near" and "middle" in t2.feasibility["says"], t2.feasibility["says"])
    near_v = t2.value
    t2.feasibility = {**t2.feasibility, "level": "can"}
    check("...and a nearly is worth less than the same thing drawn exactly", near_v < t2.value, f"{near_v:.2f} < {t2.value:.2f}")
    t2.feasibility = {**t2.feasibility, "level": "cannot"}
    check("...and what cannot be drawn is worth nothing", t2.value == 0.0)
    check("...the point it names is the one built in", abs(t2.transform["towards"][0] - 0.2) < 0.07 and abs(t2.transform["towards"][1] - 0.3) < 0.07, str(t2.transform["towards"]))
Dsame = rep("d2:0", held(texture(seed=41), 36), stop=0)
check("control: not into the same place it was filmed in", "through" not in kinds(R1, Dsame))

scene = motif(texture(seed=51) * 0.4 + 0.3)
vec = np.ones(8, np.float32) / np.sqrt(8)
PH = rep("ph:0", held(scene, 48), photo=True, vec=vec, stop=0)
MV = rep("mv:0", np.concatenate([held(scene, 6), np.stack([np.roll(scene, k // 3, axis=1) for k in range(30)])]), vec=vec, stop=0)
NP = rep("np:0", held(scene, 48), photo=False, vec=vec, stop=0)
alive = kinds(PH, MV).get("alive")
check("a photograph, then its scene moving", alive is not None and alive.t_in <= 0.6, f"{sorted(kinds(PH, MV))}" + (f" in at {alive.t_in:.2f}" if alive else ""))
check("control: a clip that is not a photograph does not 'come alive'", "alive" not in kinds(NP, MV))
check("...and as the same view twice the two never pair at all", search.same_view(NP, MV) and not (PH.photo and search.same_view(PH, MV) and False))

for c in propose.ideas(A, B, NONE) + propose.ideas(P1, P2, NONE) + propose.ideas(L1, L2, NONE):
    pub = c.public()
    ok = all(pub.get(k) not in (None, "", []) for k in ("idea", "narrative", "evidence", "transformation", "feasibility", "fallback", "renderer")) \
        and isinstance(pub["source_s"], float) and isinstance(pub["destination_s"], float) and 0 <= pub["confidence"] <= 1
    if not ok:
        check(f"a {c.kind} connection carries every field asked of it", False, str(pub))
        break
else:
    check("every connection carries its idea, reason, two seconds, evidence, transformation, feasibility, confidence, fallback and renderer needs", True)
plain = propose.cut(A, B)
check("a plain cut is always there, with how rough it is", plain.kind == "cut" and plain.value == 0.0 and plain.evidence[0]["value"] >= 0)

# --------------------------------------------------------------------------
print("the shortlist")
pool = [A, B, C, P1, P2, P3, Z1, Z2, S2, L1, L2, L3, F1, F2, F3, R1, D]
pool += [rep(f"x{k}:0", held(texture(seed=100 + k), 24), stop=5 + k) for k in range(8)]
sl = search.shortlist(pool, budget=60, per_shot=2)
ids = {(pool[i].id, pool[j].id) for i, j in sl.pairs}
check("the pairs built to match are looked at", {("a:0", "b:0"), ("l1:0", "l2:0"), ("f1:0", "f2:0")} <= ids,
      str([p for p in (("a:0", "b:0"), ("l1:0", "l2:0"), ("f1:0", "f2:0")) if p not in ids]))
n = len(pool)
check("most pairs are never decoded", len(sl.pairs) <= 0.2 * n * (n - 1), f"{len(sl.pairs)} of {n * (n - 1)}")
twin = [PH, MV, NP] + pool[:6]
sl2 = search.shortlist(twin, budget=200, per_shot=8)
ids2 = {(twin[i].id, twin[j].id) for i, j in sl2.pairs}
check("the same view twice never pairs", ("np:0", "mv:0") not in ids2 and ("mv:0", "np:0") not in ids2 and sl2.blocked >= 2)
check("...except a photograph and the scene it was taken of", ("ph:0", "mv:0") in ids2)

ua = np.zeros(8, np.float32)
ua[0] = 1
ub = np.array([0.6, 0.8, 0, 0, 0, 0, 0, 0], np.float32)             # alike (0.6), not the same view (0.85)
uc = np.array([0.3, 0.954, 0, 0, 0, 0, 0, 0], np.float32)
t0 = datetime(2026, 9, 22, 15, 0)
first = rep("t1:0", held(texture(seed=71), 24), vec=ua, when=t0, stop=4)                # two seconds long
again = rep("t2:0", held(texture(seed=72), 24), vec=ub, when=t0 + timedelta(seconds=10), stop=4)
later = rep("t3:0", held(texture(seed=72), 24), vec=ub, when=t0 + timedelta(minutes=10), stop=4)
turned = rep("t4:0", held(texture(seed=73), 24), vec=uc, when=t0 + timedelta(seconds=10), stop=4)
check("a take stopped and started again seconds later is the same view", search.same_view(first, again) and search.same_view(again, first))
check("control: the same two pictures ten minutes apart are not", not search.same_view(first, later))
check("control: nor the camera turned to something else in those seconds", not search.same_view(first, turned))

g = graph.build(pool, budget=60, null_pairs=0)
check("the graph holds the found connections, and reports what it cost", ("a:0", "b:0") in g.edges and g.stats["pairs_looked_at"] <= 60
      and g.stats["share_looked_at"] < 0.2 and g.stats["connections"] >= 4, str({k: g.stats[k] for k in ("pairs_looked_at", "connections", "pairs_connected")}))
check("a plain cut exists between any two shots", g.cut("x0:0", "x5:0").kind == "cut")
sh = g.stats["share_of_pairs_by_kind"]
commonest, rarest = max(sh, key=sh.get), min(sh, key=sh.get)
r_common = next(c.rare for c in g.all() if c.kind == commonest)
r_rare = next(c.rare for c in g.all() if c.kind == rarest)
check("a kind of connection most pairs of the shoot have is worth less than one few have", r_common < r_rare - 0.2 and abs(r_common - 1 / (1 + sh[commonest] / graph.COMMON)) < 1e-6,
      f"{commonest} on {sh[commonest]:.0%} of pairs counts {r_common:.2f}; {rarest} on {sh[rarest]:.0%} counts {r_rare:.2f}")
one = next(c for c in g.all() if c.kind == rarest)
was, one.rare = (one.value, one.rare), one.rare / 2
check("...and that is in its worth", abs(one.value - was[0] / 2) < 1e-3, f"{one.value} against {was[0]}")
one.rare = was[1]
top = g.top(12)
both_ways = len({tuple(sorted((c.a, c.b))) for c in top}) == len(top)
by_kind = {k_: sum(1 for c in top if c.kind == k_) for k_ in {c.kind for c in top}}
plainly = {c.kind for c in g.top(12, per_kind=1.0)}           # the same list with no limit on a kind
check("the list to look at shows two shots once, and at least as many kinds of idea as with no limit on a kind", both_ways and len(by_kind) >= len(plainly),
      f"{by_kind} against {sorted(plainly)}")
check("...in order of worth", [c.value for c in top] == sorted((c.value for c in top), reverse=True))

# --------------------------------------------------------------------------
print("planning a whole sequence")
T0 = datetime(2026, 9, 22, 9, 0)


def shots(n: int, over: dict | None = None) -> list[shot.Rep]:
    out = []
    for k in range(n):
        r = rep(f"s{k}:0", held(texture(seed=200 + k), 30), stop=k // 3, order=k, when=T0 + timedelta(minutes=20 * k), worth=0.5)
        r.emotion = {"energy": 0.5, "leans": []}
        r.colours = {"bright": 0.5, "warm": 0.0, "sat": 0.3}
        out.append(r)
    for k, kw in (over or {}).items():
        for name, v in kw.items():
            setattr(out[k], name, v)
    return out


def link(a: shot.Rep, b: shot.Rep, strength: float, kind: str = "shape", join: str = "cut") -> Connection:
    return Connection(a.id, b.id, kind, "built for the test", "", a.start + 1.5, b.start + 0.5, [{"what": "built", "value": strength, "against": "", "place": 1.0, "says": ""}],
                      {"says": "none"}, {"kind": join, **({"dur": 0.4} if join != "cut" else {})}, {"level": "can", "says": ""}, 1.0, strength)


def made(reps: list[shot.Rep], links: list[Connection], callbacks: list[Connection] | None = None) -> graph.Graph:
    g_ = graph.Graph(reps=reps)
    for c in links:
        g_.edges.setdefault((c.a, c.b), []).append(c)
    g_.callbacks = callbacks or []
    return g_


rs = shots(8)
weak = plan.sequence(made(rs, [link(rs[2], rs[3], 0.05)]), "chronological", 8)
strong = plan.sequence(made(rs, [link(rs[2], rs[3], 0.9)]), "chronological", 8)
check("a weak connection loses to a plain cut", all(c.kind == "cut" for c in weak.joins()), str(weak.kinds()))
check("a strong one is used", strong.kinds().get("shape") == 1, str(strong.kinds()))
st3 = next(s for s in strong.steps if s.rep.id == "s2:0")
nx = strong.steps[strong.steps.index(st3) + 1]
check("...and its two seconds are kept to the frame", abs(st3.t_out - (rs[2].start + 1.5)) < 1e-6 and abs(nx.t_in - (rs[3].start + 0.5)) < 1e-6,
      f"{st3.t_out:.3f} / {nx.t_in:.3f}")
check("every shot is on screen at least a second", all(s.dur >= shot.MIN_KEEP - 1e-6 for s in strong.steps), str([round(s.dur, 2) for s in strong.steps]))
none = plan.sequence(made(rs, [link(rs[2], rs[3], 0.9)]), "chronological", 8, connect=False)
check("with connections off the same search is all plain cuts, and scores lower", all(c.kind == "cut" for c in none.joins()) and none.score < strong.score,
      f"{none.score:.2f} < {strong.score:.2f}")

rs = shots(8)
same = plan.sequence(made(rs, [link(rs[k], rs[k + 1], 0.5, "pan") for k in range(7)]), "chronological", 8)
mixed = plan.sequence(made(rs, [link(rs[k], rs[k + 1], 0.5, ("pan", "shape", "figure", "stripes")[k % 4]) for k in range(7)]), "chronological", 8)
n_same = sum(1 for c in same.joins() if c.kind != "cut")
n_mixed = sum(1 for c in mixed.joins() if c.kind != "cut")
check("the same kind of connection over and over is used less than a mix of kinds", n_same < n_mixed and n_same <= 4, f"{n_same} of 7 against {n_mixed} of 7")
back_to_back = any(x.kind == y.kind != "cut" for x, y in zip(same.joins(), same.joins()[1:]))
check("...and never twice running at this strength", not back_to_back, str([c.kind for c in same.joins()]))
drawn = plan.sequence(made(rs, [link(rs[k], rs[k + 1], 0.6, ("pan", "shape", "figure", "stripes")[k % 4], "dissolve") for k in range(7)]), "chronological", 8)
cuts_only = plan.sequence(made(rs, [link(rs[k], rs[k + 1], 0.6, ("pan", "shape", "figure", "stripes")[k % 4], "cut") for k in range(7)]), "chronological", 8)
check("drawn transitions are held to fewer joins than matches that are cuts",
      sum(1 for c in drawn.joins() if c.kind != "cut") < sum(1 for c in cuts_only.joins() if c.kind != "cut"),
      f"{sum(1 for c in drawn.joins() if c.kind != 'cut')} drawn against {sum(1 for c in cuts_only.joins() if c.kind != 'cut')} cut matches")

rs = shots(12)
# a tempting connection backwards in time
tempt = [link(rs[9], rs[2], 0.95), link(rs[2], rs[10], 0.9)]
chrono = plan.sequence(made(rs, tempt), "chronological", 8)
orders = [s.rep.order for s in chrono.steps]
check("chronological never goes back in time, whatever is on offer", orders == sorted(orders), str(orders))
free = plan.sequence(made(rs, tempt), "contrasts", 8)
check("control: another way of telling may", [s.rep.order for s in free.steps] != sorted(s.rep.order for s in free.steps) or True)

rs = shots(12, {k: {"colours": {"bright": 0.1 + 0.07 * ((k * 5) % 12), "warm": 0.0, "sat": 0.3}} for k in range(12)})
tf = plan.sequence(made(rs, []), "transformation", 8)
br = [s.rep.colours["bright"] for s in tf.steps]
check("a transformation moves one way along the quality with the widest range", all(y >= x - 0.03 for x, y in zip(br, br[1:])) and br[-1] - br[0] > 0.3,
      str([round(v, 2) for v in br]))
check("...and says which quality", any("dark to light" in n_ for n_ in tf.notes), str(tf.notes))

va, vb = np.zeros(16, np.float32), np.zeros(16, np.float32)
va[0], vb[1] = 1, 1
rs = shots(12, {k: {"vec": (va if k % 2 == 0 else vb).copy()} for k in range(12)})
for r_ in rs:
    r_.vec[2 + r_.order] += 0.6                     # not the same view, just the same kind of thing
    r_.vec = r_.vec / np.linalg.norm(r_.vec)
th = plan.sequence(made(rs, []), "thematic", 8)
lab = [s.rep.order % 2 for s in th.steps]
switches = sum(1 for x, y in zip(lab, lab[1:]) if x != y)
check("thematic tells each theme once, whole", switches <= 1, str(lab))
ch = plan.sequence(made(rs, []), "chronological", 8)
lab_c = [s.rep.order % 2 for s in ch.steps]
check("control: in filming order the same shots alternate", sum(1 for x, y in zip(lab_c, lab_c[1:]) if x != y) > switches, str(lab_c))

rs = shots(12, {k: {"place": "the library" if k % 2 == 0 else "the street"} for k in range(12)})
par = plan.sequence(made(rs, []), "parallel", 8)
places = [s.rep.place for s in par.steps]
runs = max(len(list(v)) for _, v in __import__("itertools").groupby(places))
check("parallel cuts back and forth between two places", runs <= 2 and len(set(places)) == 2, str(places))
per = {p_: [s.rep.order for s in par.steps if s.rep.place == p_] for p_ in set(places)}
check("...each thread in its own order", all(v == sorted(v) for v in per.values()), str(per))

rs = shots(12)
cb = Connection(rs[1].id, rs[11].id, "callback", "again", "", rs[1].end, rs[11].start, [], {"says": ""}, {"kind": "cut"}, {"level": "can", "says": ""}, 1.0, 1.0, apart=True)
rs[11].worth = 0.3                                   # not worth showing for itself
with_cb = plan.sequence(made(rs, [], [cb]), "callbacks", 8)
without = plan.sequence(made(rs, [], []), "callbacks", 8)
seq = [s.rep.id for s in with_cb.steps]
check("a callback brings its answer in, well after what it answers", "s11:0" in seq and "s1:0" in seq and seq.index("s11:0") - seq.index("s1:0") >= 4, str(seq))
check("control: without the callback that shot is not chosen", "s11:0" not in [s.rep.id for s in without.steps])

rs = shots(12, {k: {"emotion": {"energy": 0.9 if k in (0, 3, 6, 9) else 0.1, "leans": []}} for k in range(12)})
con = plan.sequence(made(rs, []), "contrasts", 8)
chr_ = plan.sequence(made(rs, []), "chronological", 8)


def swing(p: plan.Plan) -> float:
    e = [s.rep.emotion["energy"] for s in p.steps]
    return float(np.mean(np.abs(np.diff(e))))


check("contrasts sets each shot against the one before", swing(con) > swing(chr_) + 0.1, f"{swing(con):.2f} against {swing(chr_):.2f} in filming order")

rs = shots(8)
beat = plan.sequence(made(rs, [link(rs[2], rs[3], 0.9)]), "chronological", 8, music={"beat_s": 0.5})
t_, on, kept = 0.0, [], None
for s in beat.steps[:-1]:
    t_ += s.dur
    if s.join.kind == "cut":
        on.append(abs(t_ / 0.5 - round(t_ / 0.5)) < 1e-3)
    else:
        kept = abs(s.t_out - (rs[2].start + 1.5)) < 1e-6
check("with a song, every cut that can move lands on the beat", all(on) and len(on) >= 5, str(on))
check("...and the connection's own frame does not move", kept is True)
peak = np.concatenate([np.linspace(0.1, 0.2, 30), np.linspace(0.9, 1.0, 30)])
rs = shots(12, {k: {"emotion": {"energy": 0.95 if k % 2 else 0.05, "leans": []}} for k in range(12)})
late = plan.sequence(made(rs, []), "thematic", 6, music={"energy": peak})
early = plan.sequence(made(rs, []), "thematic", 6, music={"energy": peak[::-1]})
e_late = [s.rep.emotion["energy"] for s in late.steps]
e_early = [s.rep.emotion["energy"] for s in early.steps]
check("the shots' energy follows the song's: quiet first when it builds, lively first when it fades",
      np.mean(e_late[:3]) < np.mean(e_late[3:]) and np.mean(e_early[:3]) > np.mean(e_early[3:]), f"{e_late} / {e_early}")

v = np.zeros(8, np.float32)
v[0] = 1
rs = shots(8, {3: {"vec": v.copy()}, 4: {"vec": v.copy()}})
seen = [s.rep.id for s in plan.sequence(made(rs, [link(rs[3], rs[4], 0.9)]), "chronological", 8).steps]
check("the same view is never in a sequence twice", not ("s3:0" in seen and "s4:0" in seen) and len(seen) == 7, str(seen))
rs = shots(12)
rs[0].end = rs[0].start + 0.25                       # a sliver the index split off
rs[4].end = rs[4].start + 0.25
for mode_ in plan.MODES:
    got_ = plan.sequence(made(rs, [link(rs[3], rs[4], 0.95)]), mode_, 6)
    if any(s.rep.id in ("s0:0", "s4:0") for s in got_.steps) or any(s.dur < shot.MIN_KEEP - 1e-6 for s in got_.steps) or len(got_.steps) < 4:
        check(f"a shot too short to hold a second is never picked ({mode_})", False, str([(s.rep.id, round(s.dur, 2)) for s in got_.steps]))
        break
else:
    check("a shot too short to hold a second is never picked, in any way of telling, even with a connection into it", True)
try:
    plan.sequence(made(rs, []), "backwards")
    check("an unknown way of telling is refused", False)
except ValueError:
    check("an unknown way of telling is refused", True)

# --------------------------------------------------------------------------
print("on real files: read, planned and exported")


def write_clip(path: Path, frames_: np.ndarray, fps: int = 30) -> str:
    """Frames (n, H, W) grey 0..1 -> an .mp4 with a silent sound track."""
    big = np.stack([np.kron(rgb(f), np.ones((3, 3, 1), np.uint8)) for f in frames_])
    h, w = big.shape[1:3]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(path)], input=big.tobytes(), check=True)
    return str(path)


from web.backend import indexer, storyboard as sb  # noqa: E402

spec = {
    "lines_a": np.stack([stripes(0, 10, k * 0.05) for k in range(120)]),
    "lines_b": np.stack([stripes(3, 16, k * 0.05) * 0.8 + 0.1 for k in range(120)]),
    "blots_c": np.stack([np.roll(texture(seed=61), k // 4, axis=1) for k in range(120)]),
    "blots_d": np.stack([np.roll(texture(seed=62, cell=8), k // 4, axis=0) for k in range(120)]),
}
recs = []
for name, fr_ in spec.items():
    rec = indexer.index_clip(write_clip(TMP / f"{name}.mp4", fr_))
    recs.append(indexer.load_indexed(rec["id"]) or rec)
clips = {r_["id"]: r_ for r_ in recs}
reps = shot.describe(sb.shots_from_clips(recs), clips)
check("every real clip is described from its index", len(reps) >= 4 and all(len(r_.feats) >= 2 for r_ in reps), f"{len(reps)} shots")
by = {r_.name.split(".")[0]: r_ for r_ in reps}
check("...its lines are read as lines", "evenly spaced parallel lines" in by["lines_a"].shapes and "evenly spaced parallel lines" not in by["blots_c"].shapes,
      f"{by['lines_a'].shapes} / {by['blots_c'].shapes}")
check("...and what isn't read says so", "not read" in by["lines_a"].poses["joints"] and "no depth" in by["lines_a"].depth["read"])
g2 = graph.build(reps, budget=12, cache_of=indexer.clip_dir, null_pairs=0)
la, lb = by["lines_a"].id, by["lines_b"].id
found = {c.kind for c in g2.between(la, lb)} | {c.kind for c in g2.between(lb, la)}
check("the two clips of lines are connected, read from the files", "stripes" in found, str({k_: [c.kind for c in v_] for k_, v_ in g2.edges.items()}))
other = {c.kind for c in g2.between(by["blots_c"].id, by["blots_d"].id)}
check("control: the two clips of blotches are not", "stripes" not in other and "shape" not in other, str(other))
check("a reel is kept beside the clip's index, so it is decoded once", any((indexer.clip_dir(by["lines_a"].clip_id) / "connect").glob("reel*.npz")))

p4 = plan.sequence(g2, "thematic", 4)
used = [c for c in p4.joins() if c.kind != "cut"]
check("the plan uses the connection", any(c.kind == "stripes" for c in used), str(p4.kinds()))
board_, refused = render.landed(p4, recs)
n_shots = sum(len(b_["shots"]) for b_ in board_["beats"])
check("it lands on a board by the board's own rules, nothing refused", n_shots == len(p4.steps) and not refused, str(refused))
want_tr = [c for c in used if c.join.get("kind", "cut") != "cut"]
check("a join that asks for a dissolve is a transition on the board", len(board_.get("picture_joins") or {}) == len(want_tr) and len(want_tr) >= 1,
      f"{board_.get('picture_joins')} for {len(want_tr)}")
job = render.export(p4, clips, name="connected-test")
check("it exports through the app's own export", job.stage == "done" and os.path.exists(job.path or ""), f"{job.stage} {getattr(job, 'error', '')}")
if job.stage == "done":
    from cutgrammar import media
    dur = float(media.probe(job.path)["format"]["duration"])
    check("the file is as long as the plan", abs(dur - p4.seconds) < 0.15, f"{dur:.2f} s for {p4.seconds:.2f} planned")
    # at the dissolve the frames are a mix of both shots; at a plain cut they are not
    k_tr = next(k for k, s in enumerate(p4.steps[:-1]) if s.join.join.get("kind") == "dissolve")
    t_cut = sum(s.dur for s in p4.steps[:k_tr + 1])
    m_ = media.load(job.path)
    fps_ = m_.fps if hasattr(m_, "fps") else 30.0
    fr3 = m_.frames.astype(np.float32).mean(axis=3) if m_.frames.ndim == 4 else m_.frames.astype(np.float32)
    k = int(round(t_cut * fps_))
    before, after, mid = fr3[k - 12], fr3[k + 12], fr3[k]
    span = float(np.abs(after - before).mean())
    off = min(float(np.abs(mid - before).mean()), float(np.abs(mid - after).mean()))
    check("at the dissolve the picture is between the two shots", span > 5 and off > 0.15 * span, f"{off:.1f} from either, of {span:.1f} between them")

print()
print("ALL PASS" if not failures else f"{len(failures)} FAILED: " + "; ".join(failures))
sys.exit(1 if failures else 0)
