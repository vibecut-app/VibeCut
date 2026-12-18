"""The film study's measurements, each against a control.

Every check builds two things that differ in one respect and asks the
measurement to tell them apart and to recover the size that was built in.
No reference film is needed: the pictures and sounds are made here.

    .venv/bin/python tests/test_filmstudy.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cutgrammar import flow  # noqa: E402
from filmstudy import cuts, lines, motifs, read, rhythm, techniques  # noqa: E402
from filmstudy import sound as snd_mod  # noqa: E402

H, W = 106, 256
FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("  ok   " if ok else "  FAIL ") + name + (f"  ({detail})" if detail else ""))
    if not ok:
        FAILED.append(name)


def texture(seed: int, size: int = 700, detail: float = 0.03) -> np.ndarray:
    """A large field of blobs: something a camera can move over. `detail` is
    how fine they are (0.03 = soft shapes 30 px across, 0.12 = fine grain)."""
    rng = np.random.default_rng(seed)
    f = np.fft.rfft2(rng.standard_normal((size, size)))
    ky = np.fft.fftfreq(size)[:, None]; kx = np.fft.rfftfreq(size)[None, :]
    f *= np.exp(-(kx ** 2 + ky ** 2) / (2 * detail ** 2))
    img = np.fft.irfft2(f, (size, size))
    img = (img - img.min()) / (img.max() - img.min())
    return (img * 255).astype(np.float32)


def view(tex: np.ndarray, cx: float, cy: float, scale: float = 1.0, angle: float = 0.0) -> np.ndarray:
    """What a camera centred on (cx, cy) sees; scale > 1 = pushed in."""
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    x = (xs - W / 2) / scale; y = (ys - H / 2) / scale
    c, s = np.cos(angle), np.sin(angle)
    u = np.clip(c * x - s * y + cx, 0, tex.shape[1] - 2); v = np.clip(s * x + c * y + cy, 0, tex.shape[0] - 2)
    u0, v0 = u.astype(int), v.astype(int)
    fu, fv = u - u0, v - v0
    return (tex[v0, u0] * (1 - fu) * (1 - fv) + tex[v0, u0 + 1] * fu * (1 - fv)
            + tex[v0 + 1, u0] * (1 - fu) * fv + tex[v0 + 1, u0 + 1] * fu * fv)


def clip(tex, n, dx=0.0, dy=0.0, zoom=0.0, cx=350.0, cy=350.0) -> np.ndarray:
    return np.stack([view(tex, cx + dx * i, cy + dy * i, (1 + zoom) ** i) for i in range(n)]).astype(np.uint8)


def rgb(grey: np.ndarray, tint=(1.0, 1.0, 1.0)) -> np.ndarray:
    return np.clip(np.stack([grey * t for t in tint], axis=-1), 0, 255).astype(np.uint8)


def test_flow() -> None:
    print("camera movement")
    t = texture(1, detail=0.12)
    still = flow.measure(clip(t, 8))
    pan = flow.measure(clip(t, 8, dx=3.0))            # the camera moves right: the picture moves left
    push = flow.measure(clip(t, 8, zoom=0.02))
    pull = flow.measure(clip(t, 8, zoom=-0.02))
    check("a locked-off camera reads as still", abs(np.median(still.tx[1:])) < 0.1 and abs(np.median(still.zoom[1:])) < 0.002)
    check("a 3 px pan is measured as 3 px", abs(abs(np.median(pan.tx[1:])) - 3.0) < 0.25, f"{np.median(pan.tx[1:]):.2f}")
    check("...and not as a zoom", abs(np.median(pan.zoom[1:])) < 0.004)
    check("a 2% push-in is measured as +2%", abs(np.median(push.zoom[1:]) - 0.02) < 0.004, f"{np.median(push.zoom[1:]):.4f}")
    check("a pull-out has the other sign", np.median(pull.zoom[1:]) < -0.012, f"{np.median(pull.zoom[1:]):.4f}")
    # a known limit, pinned so it is not forgotten: on soft footage with no fine
    # detail the push is still seen as a push, but its rate is read low
    soft = flow.measure(clip(texture(1), 8, zoom=0.02))
    check("on soft footage a push keeps its sign (its rate reads low)", 0.004 < np.median(soft.zoom[1:]) < 0.02, f"{np.median(soft.zoom[1:]):.4f}")
    words_pan = flow.camera(pan, 1, 8, 24.0)["words"]
    words_push = flow.camera(push, 1, 8, 24.0)["words"]
    check("the pan is named by its direction", "moves right" in words_pan, str(words_pan))
    check("the push is named a push", "pushes in" in words_push, str(words_push))


def film_of(parts: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    grey = np.concatenate(parts)
    return np.repeat(grey[..., None], 3, axis=-1), grey


def found(frames: np.ndarray, grey: np.ndarray):
    fl = flow.measure(grey)
    r = cuts.read(frames, grey, fl)
    shots, strobes = cuts.detect(r, grey, 24.0)
    return [s.start for s in shots[1:]], strobes, r, shots


def test_cuts() -> None:
    print("cuts")
    a, b = texture(2), texture(3)
    frames, grey = film_of([clip(a, 30, dx=1.0), clip(b, 30, dx=-1.0)])
    c, st, _, _ = found(frames, grey)
    check("a hard cut is found on its frame", c == [30], str(c))
    frames, grey = film_of([clip(a, 60, dx=9.0, cx=60.0)])
    c, st, _, _ = found(frames, grey)
    check("a fast pan is not a cut", c == [], str(c))
    frames, grey = film_of([clip(a, 40, zoom=0.03)])
    c, st, _, _ = found(frames, grey)
    check("a fast push-in is not a cut", c == [], str(c))
    # the same shot with two frames of another picture dropped in: a flicker, not two cuts
    base = clip(a, 40)
    flick = base.copy(); flick[20:22] = clip(b, 2)
    frames, grey = film_of([flick])
    c, st, _, _ = found(frames, grey)
    check("a two-frame flicker is a strobe, not two cuts", c == [] and len(st) == 1 and st[0]["start"] == 20, f"{c} {st}")
    frames, grey = film_of([base])
    c, st, _, _ = found(frames, grey)
    check("...and the shot without it has neither", c == [] and st == [])
    # twelve frames, each another picture in another colour, between two ordinary shots
    tints = [(1, .5, .3), (.3, .6, 1), (.9, .9, .2), (.4, 1, .5), (1, .3, .8), (.5, .5, 1)] * 2
    stills = np.concatenate([rgb(clip(texture(20 + k), 1).astype(np.float32), tints[k]) for k in range(12)])
    frames = np.concatenate([rgb(clip(a, 30).astype(np.float32)), stills, rgb(clip(b, 30).astype(np.float32))])
    grey = frames.astype(np.float32).mean(axis=-1).astype(np.uint8)
    c, st, _, _ = found(frames, grey)
    check("a barrage of single frames is one passage, not twelve shots",
          len(c) == 2 and c[0] == 30 and 40 <= c[1] <= 42 and len(st) == 1 and st[0]["kind"] == "stills", f"{c} {st}")
    # known limit, not pinned: single frames that share one palette are caught
    # less surely (the colour step is what marks each as new)
    # two pictures built alike (the same big shapes, other detail, another tint):
    # across the cut they stay 0.5 to 0.8 alike, far above what a cut is asked to
    # fall to, and the only sign is that it happens once in footage that holds
    big = texture(30, detail=0.012)
    pa = 0.6 * big + 0.4 * texture(31, detail=0.1); pb = 0.6 * big + 0.4 * texture(32, detail=0.1)
    one = rgb(clip(pa, 30, dx=0.5).astype(np.float32), (1.0, 0.85, 0.7))
    two = rgb(clip(pb, 30, dx=0.5).astype(np.float32), (0.7, 0.85, 1.0))
    frames = np.concatenate([one, two]); grey = frames.astype(np.float32).mean(axis=-1).astype(np.uint8)
    c, st, r, shots = found(frames, grey)
    check("a cut between two pictures built alike is found", c == [30] and shots[1].cut_in.get("why") == "break",
          f"{c} likeness {r.same[30]:.2f} colour {r.colour[30]:.2f}")
    check("...although the two stay alike across it", r.same[30] > cuts.CUT_SAME, f"{r.same[30]:.2f}")
    frames = np.concatenate([one, rgb(clip(pa, 30, dx=0.5, cx=365.0).astype(np.float32), (1.0, 0.85, 0.7))])
    grey = frames.astype(np.float32).mean(axis=-1).astype(np.uint8)
    c, st, _, _ = found(frames, grey)
    check("...and the same shot running on has no cut", c == [], str(c))
    # the same change every three frames is an animation stepping, not ten cuts
    steps = []
    for k in range(10):
        pk = 0.6 * big + 0.4 * texture(40 + k, detail=0.1)
        steps.append(np.repeat(rgb(clip(pk, 1).astype(np.float32), (1.0, 0.85, 0.7) if k % 2 else (0.7, 0.85, 1.0)), 3, axis=0))
    frames = np.concatenate(steps); grey = frames.astype(np.float32).mean(axis=-1).astype(np.uint8)
    c, st, r, _ = found(frames, grey)
    check("...and stop motion that steps as far each time has none", c == [] and not cuts.isolated(r).any(), str(c))
    # a join made through a cover: four soft frames between two shots are one join
    sa, sb, sc = texture(50, detail=0.12), texture(51, detail=0.12), texture(52, detail=0.12)
    rng = np.random.default_rng(5)
    cover = np.stack([np.clip(v + rng.normal(0, 1.0, (H, W)), 0, 255) for v in (60.0, 150.0, 90.0, 180.0)]).astype(np.uint8)
    frames, grey = film_of([clip(sa, 30, dx=1.0), cover, clip(sb, 30, dx=1.0)])
    c, st, _, shots = found(frames, grey)
    check("two shots joined through four soft frames are one join", len(c) == 1 and 30 <= c[0] <= 34
          and shots[1].cut_in.get("kind") == "pass" and shots[0].cover_out + shots[1].cover_in == 4,
          f"{c} {shots[1].cut_in if len(shots) > 1 else ''}")
    frames, grey = film_of([clip(sa, 30, dx=1.0), clip(sc, 4, dx=1.0), clip(sb, 30, dx=1.0)])
    c, st, _, shots = found(frames, grey)
    check("...and four sharp frames of a third picture between them are a shot", c == [30, 34]
          and all(s.cut_in.get("kind") == "cut" for s in shots[1:]), f"{c} {st}")


def test_time_kinds() -> None:
    print("kinds of time")
    t = texture(4)
    live = clip(t, 36, dx=1.0)
    held = np.repeat(clip(t, 12, dx=3.0), 3, axis=0)            # each picture held three frames
    frozen = np.repeat(clip(t, 1), 36, axis=0)
    for name, g, want in (("live", live, "live"), ("held in threes", held, "stop motion"), ("one frame", frozen, "still")):
        frames = np.repeat(g[..., None], 3, axis=-1)
        fl = flow.measure(g)
        r = cuts.read(frames, g, fl)
        tex = cuts.texture(r, cuts.Shot(0, 0, len(g), 24.0, {}))
        check(f"footage {name} reads as {want}", tex["kind"] == want, f"{tex['kind']}, held {tex['held']}")


def clicks(times: np.ndarray, dur: float, sr: int = read.SR, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = rng.standard_normal(int(dur * sr)).astype(np.float32) * 0.002
    burst = (rng.standard_normal(int(0.02 * sr)) * np.exp(-np.arange(int(0.02 * sr)) / (0.004 * sr))).astype(np.float32)
    for t in times:
        i = int(t * sr)
        if i + len(burst) < len(x):
            x[i:i + len(burst)] += burst
    return x


def test_sound() -> None:
    print("sound")
    beat = np.arange(0.5, 29.5, 0.5)                              # 120 BPM
    s = snd_mod.measure(clicks(beat, 30.0), read.SR)
    check("120 BPM clicks are heard as 120", s is not None and s.bpm is not None and abs(s.bpm - 120) < 2, f"{s.bpm}")
    on = np.array([o["t"] for o in s.onsets])
    off = np.array([on[np.argmin(np.abs(on - t))] - t for t in beat])
    check("every click is found as a hit", np.mean(np.abs(off) < 0.03) > 0.95, f"{np.mean(np.abs(off) < 0.03):.2f}")
    check("the last click is timed as well as the first (no drift)", abs(np.median(off[-8:]) - np.median(off[:8])) < 0.006,
          f"{np.median(off[:8]) * 1000:.0f} ms then {np.median(off[-8:]) * 1000:.0f} ms")
    rng = np.random.default_rng(1)
    loose = snd_mod.measure(clicks(np.sort(rng.uniform(0.5, 29.5, 58)), 30.0), read.SR)
    check("clicks at random are less of a pulse", loose is not None and max(p["clarity"] for p in loose.pulse) < max(p["clarity"] for p in s.pulse))


def test_rhythm() -> None:
    print("cuts against sound")
    dur = 60.0
    rng = np.random.default_rng(2)
    hits = np.sort(rng.uniform(1, 59, 110))
    on_hits = np.sort(rng.choice(hits, 40, replace=False))
    off = np.sort(rng.uniform(1, 59, 40))
    a = rhythm.against_chance(on_hits, hits, dur)
    b = rhythm.against_chance(off, hits, dur)
    check("cuts placed on hits beat chance", a["p"] < 0.01 and a["share"] > 0.9, str(a))
    check("cuts placed anywhere do not", b["p"] > 0.05, str(b))
    env = np.zeros(int(dur / 0.01)); env[(hits / 0.01).astype(int)] = 1.0
    early = rhythm.lag_profile(on_hits - 0.08, env, 0.01)
    check("cuts 80 ms ahead of the hits are found 80 ms ahead", abs(early["lag_s"] - 0.08) <= 0.011 and early["p"] < 0.01, str({k: early[k] for k in ("lag_s", "p")}))
    none = rhythm.lag_profile(off, env, 0.01)
    check("...and unrelated cuts have no such distance", none["p"] > 0.05, str(none["p"]))
    beats = np.arange(0, 60, 0.5); sup = np.ones(len(beats))
    on_beat = rng.choice(beats[2:-2], 40, replace=False) + rng.normal(0, 0.015, 40)
    ph = rhythm.beat_phase(np.sort(on_beat), beats, sup)
    ph0 = rhythm.beat_phase(off, beats, sup)
    check("cuts on the beat bunch at the beat", ph["beat"]["bunching"] > 0.8 and abs(ph["beat"]["offset_s"]) < 0.02, str(ph["beat"]))
    check("cuts anywhere do not bunch", ph0["beat"]["p"] > 0.05, str(ph0["beat"]))
    kinds = ["stepped"] * 6 + ["live"] * 14 + ["stepped"] * 5 + ["live"] * 15
    mixed = ["stepped" if i % 4 == 0 else "live" for i in range(40)]
    check("stepped shots in passages are seen as passages", rhythm.clustering(kinds)["p_fewer"] < 0.01)
    check("stepped shots spread evenly are not", rhythm.clustering(mixed)["p_fewer"] > 0.2)


def road(vx: float, vy: float, seed: int = 0) -> np.ndarray:
    """Lines running to one point, as a road or a corridor does."""
    img = np.full((H, W), 60.0, np.float32)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    px, py = vx * W, vy * H
    ang = np.arctan2(ys - py, xs - px)
    for k, a in enumerate(np.linspace(0.25, np.pi - 0.25, 9)):
        img[np.abs(np.angle(np.exp(1j * (ang - a)))) < 0.03] = 220.0
    return img + np.random.default_rng(seed).standard_normal((H, W)).astype(np.float32) * 2


def test_composition() -> None:
    print("composition")
    v = lines.vanishing(road(0.5, 0.2))
    check("lines that meet are found to meet where they do", v is not None and abs(v["x"] - 0.5) < 0.04 and abs(v["y"] - 0.2) < 0.08, str(v))
    stripes = np.tile((np.arange(W) // 12 % 2 * 200.0).astype(np.float32), (H, 1))
    check("parallel stripes meet nowhere", lines.vanishing(stripes) is None)
    blob = np.zeros((H, W), np.float32); blob[30:76, 90:166] = 220.0
    inverse = 255.0 - blob
    other = np.zeros((H, W), np.float32); other[5:25, 5:60] = 220.0; other[80:100, 190:250] = 220.0
    m_same = lines.layout_match(blob, inverse); m_diff = lines.layout_match(blob, other)
    check("a shape and its negative match as outlines", m_same["edge"] > 0.8 and m_same["light"] < -0.8, str(m_same))
    check("two different shapes do not", m_diff["edge"] < 0.3, str(m_diff))
    check("a centred shape is symmetrical, an off-centre one is not", lines.symmetry(blob) > 0.9 > 0.5 > lines.symmetry(np.roll(blob, 70, axis=1)))


def test_motifs() -> None:
    print("motifs")
    grey = np.full((H, W), 90.0, np.float32)
    red = rgb(grey); red[30:70, 100:160] = (220, 30, 30)
    blue = rgb(grey); blue[30:70, 100:160] = (30, 40, 220)
    plain = rgb(grey)
    a_red, a_blue = motifs.accent(red), motifs.accent(blue)
    check("a red patch is the frame's accent", a_red is not None and a_red["name"] in ("red", "rose", "orange"), str(a_red))
    check("a grey frame has none", motifs.accent(plain) is None)
    check("red and blue are different accents", a_blue is not None and a_blue["hue"] != a_red["hue"])
    hues = {"r": a_red, "b": a_blue, "n": None}
    grouped = [hues[c] for c in "nnrrrrrrnnbnbnnnbbbbbbnnnnrnnb"]
    spread = [hues[c] for c in "rnbnnrnbnnrnnbnrnnbnnrnbnnrnnb"]
    g, s = motifs.threads(grouped), motifs.threads(spread)
    check("a colour held through a run of shots is a thread", len(g["threads"]) >= 2 and g["p"] < 0.05, str(g))
    check("the same colours scattered are not", len(s["threads"]) == 0, str(s))


def test_names() -> None:
    print("techniques")
    base = {"flow_conf": 0.9, "stepped_side": False, "speed": {"out": 0.5, "in": 0.5},
            "zoom": {"out": 0.0, "in": 0.0}, "shape": {"light": 0.0, "edge": 0.0},
            "light": {"out": 100, "in": 100, "colour": 0.6}, "symmetry": {"out": 0.0, "in": 0.0},
            "vanishing": {"out": None, "in": None, "apart": None}, "sharp": {"out": 1.0, "in": 1.0}}
    live = {"kind": "live"}
    def ids(**over):
        return {t["id"] for t in techniques.name_cut({**base, **over}, over.pop("tex_out", live) if False else live, live)}
    check("movement the same way is carried", "movement_carried" in ids(direction={"cos": 0.95, "speed_ratio": 1.0}))
    check("movement the other way is reversed", "movement_reversed" in ids(direction={"cos": -0.95, "speed_ratio": 1.0}))
    check("movement at right angles is neither", not ids(direction={"cos": 0.0, "speed_ratio": 1.0}) & {"movement_carried", "movement_reversed"})
    check("two pushes in are one move", "push_carried" in ids(direction=None, zoom={"out": 0.4, "in": 0.5}))
    check("a push in against a pull out is not", "push_carried" not in ids(direction=None, zoom={"out": 0.4, "in": -0.5}))
    same = ids(direction=None, shape={"light": 0.2, "edge": 0.6}, light={"out": 100, "in": 100, "colour": 0.1})
    rhyme = ids(direction=None, shape={"light": 0.2, "edge": 0.6}, light={"out": 100, "in": 100, "colour": 0.7})
    check("matching outlines in the same colours is the same subject again", "same_subject" in same and "graphic_match" not in same)
    check("matching outlines in other colours is a graphic match", "graphic_match" in rhyme and "same_subject" not in rhyme)
    stepped = {t["id"] for t in techniques.name_cut({**base, "direction": None}, {"kind": "stepped"}, live)}
    check("stepped into live is a change of time", "texture_switch" in stepped)
    for k, t in techniques.TAXONOMY.items():
        if not all(t.get(f) for f in ("name", "what", "why", "test", "needs")):
            check(f"{k} says what it is, why it works and what it rests on", False)
    check("every technique says what it is, why it works and what it rests on", True)


def test_whole_study() -> None:
    """A small film written to disk and studied end to end: four shots, cuts
    on clicks. The study must find the cuts on their frames, hear that they
    sit on hits, and write itself as JSON."""
    print("a whole study")
    if subprocess.run(["which", "ffmpeg"], capture_output=True).returncode:
        print("  skipped: no ffmpeg"); return
    from filmstudy import report, study
    fps = 24
    parts = [clip(texture(10), 30, dx=1.5), clip(texture(11), 30, dx=1.5), clip(texture(12), 24, zoom=0.01), clip(texture(13), 36)]
    tints = [(1, 0.9, 0.8), (0.7, 0.9, 1), (1, 1, 1), (0.8, 1, 0.8)]
    frames = np.concatenate([rgb(p.astype(np.float32), t) for p, t in zip(parts, tints)])
    cut_frames = [30, 60, 84]
    with tempfile.TemporaryDirectory() as d:
        os.environ["VIBECUT_STUDY_BIN"] = os.environ.get("VIBECUT_STUDY_BIN", str(Path(d) / "bin"))
        wav = Path(d) / "a.raw"; mp4 = Path(d) / "film.mp4"
        clicks(np.array([f / fps for f in cut_frames] + [0.4, 2.0, 4.2]), len(frames) / fps).astype("<f4").tofile(wav)
        p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                            "-i", "-", "-f", "f32le", "-ar", str(read.SR), "-ac", "1", "-i", str(wav),
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "12", "-c:a", "aac", "-shortest", str(mp4)],
                           input=frames.tobytes(), capture_output=True)
        if p.returncode:
            print("  skipped: ffmpeg could not write the film:", p.stderr.decode()[:200]); return
        s = study.run("test-film", str(mp4), verbose=False)
    got = [c["frame"] for c in s["cuts"]]
    check("the three cuts are found on their frames", got == cut_frames, str(got))
    check("the push-in shot is read as a push", "pushes in" in s["shots"][2]["camera"]["words"], str(s["shots"][2]["camera"]["words"]))
    offs = [abs(c["sound"]["onset"]) for c in s["cuts"] if c.get("sound") and c["sound"].get("onset") is not None]
    check("each cut is heard to sit on a hit", len(offs) == 3 and max(offs) < 0.06, str(offs))
    check("the first cut carries its movement", any(t["id"] == "movement_carried" for t in s["cuts"][0]["techniques"]), str(s["cuts"][0]["direction"]))
    check("the study says what it read", s["film"]["read"]["frames"] == len(frames) and s["film"]["read"]["sound"] is True)
    text = json.dumps(study.reference(s))
    check("the reference is plain JSON without per-frame curves", "_curves" not in text and len(text) > 1000)
    md = report.breakdown(s)
    check("the breakdown names every shot", all(f"| {i} |" in md for i in range(4)))


if __name__ == "__main__":
    for t in (test_flow, test_cuts, test_time_kinds, test_sound, test_rhythm, test_composition, test_motifs, test_names, test_whole_study):
        t()
    print()
    if FAILED:
        print(f"{len(FAILED)} FAILED:", *FAILED, sep="\n  ")
        sys.exit(1)
    print("all passed")
