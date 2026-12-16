"""Match my clips: a shot is moved toward the rest of its own scene, by
what was measured, only on her yes, and the exported file shows it.

Pairs that differ in one respect:

- one shot of four made darker by a known amount: it alone is proposed,
  brightened, and its reading moves the built-in share of the way back;
  the same four with nothing changed: nothing is proposed;
- one shot given a colour cast: its channel gain undoes that share of the
  cast; a shot with no grey in it has its colour left alone, and says so;
- a dark evening scene beside a bright morning one: neither is touched
  ("between parts nothing changes");
- half strength moves half as far; zero moves nothing;
- through the app: looking changes nothing; her yes is one turn; the
  exported file's dark shot is closer to the others than the same export
  without the match, by what the proposal said; Undo and "take it off"
  bring the footage back as filmed.

    python tests/test_match.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-match-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
os.environ.setdefault("VIBECUT_TASTE", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TMP = Path(os.environ["VIBECUT_CACHE"]) / "fixtures"
TMP.mkdir(parents=True, exist_ok=True)
failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def scene_pixels(seed: int = 0) -> np.ndarray:
    """A picture with a grey ramp (so its white can be read) and some colour."""
    rng = np.random.default_rng(seed)
    ramp = np.repeat(np.linspace(0.18, 0.82, 600)[:, None], 3, 1)
    colour = rng.uniform(0.15, 0.85, (300, 3))
    return np.concatenate([ramp, colour]).astype(np.float32)


def item(key: str, beat: str, n: int, at: float = 0.0) -> dict:
    return {"key": key, "kind": "shot", "shot_id": key, "clip_id": key.split(":")[0], "src_start": 0.0, "src_end": 3.0,
            "seq_start": at, "seq_end": at + 3.0, "beat_id": beat, "beat_title": beat.title(), "n": n}


def main() -> int:
    from web.backend import match

    base = scene_pixels()
    dark = base ** 1.6                                   # one shot filmed darker
    cast = np.clip(base * np.array([1.0, 1.0, 1.14], dtype=np.float32), 0, 1)     # one with bluer whites
    its = [item("a:0", "morning", 1, 0), item("b:0", "morning", 2, 3), item("c:0", "morning", 3, 6), item("d:0", "morning", 4, 9)]

    print("one shot darker than its scene")
    px = {"a:0": base, "b:0": dark, "c:0": base, "d:0": base}
    p = match.propose(its, {}, pixels=px)
    rows = {r["key"]: r for r in p["shots"]}
    check("only the dark one is proposed; the other three already match", set(rows) == {"b:0"} and p["same"] == 3, json.dumps({"rows": list(rows), "same": p["same"]}))
    r = rows["b:0"]
    moved = (r["after"]["m"] - r["before"]["m"]) / (r["target"]["m"] - r["before"]["m"])
    check("it is brightened, and its colour left alone", r["tone"]["p"] < 1 and r["tone"]["r"] == 1 and r["tone"]["b"] == 1, json.dumps(r["tone"]))
    check("its reading moves the built-in share of the way to its scene (0.7, inside the half-stop limit)",
          0.5 <= moved <= 0.8, f"{moved:.2f} of the way: {r['before']['m']:.3f} -> {r['after']['m']:.3f}, scene {r['target']['m']:.3f}")
    check("it says which way and by about how much", "darker" in r["why"].lower() and "stop" in r["why"], r["why"])
    check("the scene's spread shrinks", p["scenes"][0]["spread"][1] < 0.6 * p["scenes"][0]["spread"][0], json.dumps(p["scenes"]))
    same = match.propose(its, {}, pixels={k: base for k in px})
    check("control: four shots of the same light, nothing proposed", same["shots"] == [] and same["same"] == 4)

    print("one shot with a colour cast")
    p = match.propose(its, {}, pixels={"a:0": base, "b:0": cast, "c:0": base, "d:0": base})
    r = next(iter(p["shots"]), None)
    back = (r["before"]["bg"] - r["after"]["bg"]) / (r["before"]["bg"] - r["target"]["bg"]) if r else 0
    check("its blue is brought down, its brightness left alone", r is not None and r["key"] == "b:0" and r["tone"]["b"] < 1 and r["tone"]["p"] == 1 and r["tone"]["r"] == 1,
          json.dumps(r and r["tone"]))
    check("by the built-in share of the cast", 0.55 <= back <= 0.85, f"{back:.2f}")
    green = np.clip(np.random.default_rng(3).uniform(0.2, 0.5, (900, 3)) * np.array([0.5, 1.6, 0.4]), 0, 1).astype(np.float32)
    p = match.propose(its, {}, pixels={"a:0": base, "b:0": green ** 1.7, "c:0": base, "d:0": base})
    r = next((x for x in p["shots"] if x["key"] == "b:0"), None)
    check("a shot with no grey in it: only its brightness moves, and it says its colour wasn't read",
          r is not None and r["tone"]["r"] == 1 and r["tone"]["b"] == 1 and r["tone"]["p"] != 1 and r["cast_read"] is False, json.dumps(r and r["tone"]))

    print("between parts nothing changes")
    night = base ** 3.0
    two = its[:3] + [item("n:0", "night", 4, 9), item("m:0", "night", 5, 12), item("s:0", "alone", 6, 15)]
    p = match.propose(two, {}, pixels={"a:0": base, "b:0": base, "c:0": base, "n:0": night, "m:0": night, "s:0": base ** 2})
    check("a dark evening beside a bright morning: neither is touched", p["shots"] == [] and p["same"] == 5, json.dumps([r["key"] for r in p["shots"]]))
    check("a shot alone in its part has nothing to be matched to", p["alone"] == 1)

    print("how far")
    px = {"a:0": base, "b:0": dark, "c:0": base, "d:0": base}
    full, half, zero = (match.propose(its, {}, s, pixels=px) for s in (1.0, 0.5, 0.0))
    f, h = full["shots"][0], half["shots"][0]
    ratio = (h["after"]["m"] - h["before"]["m"]) / (f["after"]["m"] - f["before"]["m"])
    check("half strength moves about half as far; zero moves nothing", 0.4 <= ratio <= 0.65 and zero["shots"] == [], f"{ratio:.2f}")

    print("the transfer")
    check("a tone that changes nothing is no tone; a wild one is held to the limits",
          match.clean({"p": 1.001, "r": 1.0, "b": 0.999}) is None and match.clean({"p": 0.2, "r": 3, "b": 0.1}) == {"p": match.P_RANGE[0], "r": match.GAIN_RANGE[1], "b": match.GAIN_RANGE[0]}
          and match.clean("x") is None)
    t = {"p": 0.8, "r": 1.05, "b": 0.95}
    out = match.apply(np.array([[0.25, 0.25, 0.25]], dtype=np.float32), t)[0]
    check("out = gain * in ** p, per channel", np.allclose(out, [1.05 * 0.25 ** 0.8, 0.25 ** 0.8, 0.95 * 0.25 ** 0.8], atol=1e-5), str(out))
    check("the export's filter carries the same numbers, and none for a shot as filmed",
          "lutrgb" in match.ffmpeg(t) and "0.8000" in match.ffmpeg(t) and "1.0500" in match.ffmpeg(t) and match.ffmpeg(None) == "")

    api(match)
    print()
    print("all passed" if not failures else f"{len(failures)} failed: {failures}")
    return 1 if failures else 0


def clip(path: Path, when: str, vf: str = "") -> str:
    """Colour bars (they have greys), 6 s, optionally darkened or given a cast."""
    chain = ",".join(x for x in ["format=yuv420p", vf] if x)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "smptehdbars=size=640x360:rate=30",
                    "-f", "lavfi", "-i", "anoisesrc=d=6:c=pink:r=16000:a=0.02:seed=7", "-t", "6", "-vf", chain,
                    "-metadata", f"creation_time=2026-09-20T{when}:00", "-c:v", "libx264", "-preset", "ultrafast", "-g", "15",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)
    return str(path)


def frame(path: str, t: float) -> np.ndarray:
    p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", "-vf", "scale=48:27",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    return np.frombuffer(p.stdout[:48 * 27 * 3], dtype=np.uint8).reshape(-1, 3).astype(np.float32) / 255.0


def api(match) -> None:
    from fastapi.testclient import TestClient
    from tests.test_projects import wait
    from web.backend import app as backend, bed

    # half an hour apart: clips that look alike and were filmed within minutes are folded into one by the repeat check
    paths = [clip(TMP / "plain-1.mp4", "10:00"), clip(TMP / "dark.mp4", "10:30", "eq=gamma=0.62"),
             clip(TMP / "cast.mp4", "11:00", "colorchannelmixer=bb=0.9")]     # whites a tenth short of blue: a phone's different white
    real = bed.candidates
    bed.candidates = lambda pace, own, progress=None: ([], "nothing")

    def export(c) -> str | None:
        jid = c.post("/api/export", json={"music": False}).json()["id"]
        c.post(f"/api/export/{jid}/start", json={"schedule": []})
        for _ in range(900):
            job = c.get(f"/api/export/{jid}").json()
            if job["stage"] in ("done", "error", "cancelled"):
                break
            time.sleep(0.2)
        return job["path"] if job["stage"] == "done" else None

    try:
        with TestClient(backend.app) as c:
            c.post("/api/projects", json={"name": "Bars"})
            wait(c, c.post("/api/import", json={"paths": paths}).json())
            by = {Path(r["path"]).name: cid for cid, r in backend.CLIPS.items()}
            c.post("/api/project/brief", json={"message": "a morning", "style": {"length": "short"}, "said": "short"})
            c.post("/api/cut/approve", json={})
            # the three shots as one part, put there by hand
            order = ["plain-1.mp4", "dark.mp4", "cast.mp4"]
            snap = {"option": "manual", "name": "Bars", "structure": "Three shots of one morning.",
                    "beats": [{"id": "m1", "title": "Morning", "detail": "", "shots": [{"id": f"{by[n]}:0", "start": 1.0, "end": 4.0} for n in order]}]}
            r = c.post("/api/ops", json={"ops": [{"op": "choose_option", "option": "manual", "snapshot": snap}], "label": "by hand"})
            s = r.json()
            shots = [it for it in s.get("timeline", {}).get("items", []) if it["kind"] == "shot"]
            check("three shots in one part", r.status_code == 200 and len(shots) == 3 and len({it["beat_id"] for it in shots}) == 1, r.text[:160])
            key = {n: f"{by[n]}:0" for n in order}

            def mids() -> dict:      # read when a file is made: where each shot is in the edit then
                return {it["key"]: (it["seq_start"] + it["seq_end"]) / 2 for it in c.get("/api/session").json()["timeline"]["items"] if it["kind"] == "shot"}

            print("looking changes nothing")
            v0, n0 = s["version"], len(s["turns"])
            p = c.post("/api/match/preview", json={}).json()
            rows = {r["key"]: r for r in p["shots"]}
            s1 = c.get("/api/session").json()
            check("the dark clip and the one with a cast are proposed, the plain one not",
                  set(rows) == {key["dark.mp4"], key["cast.mp4"]} and p["same"] == 1, json.dumps({"rows": [(r["n"], r["why"]) for r in p["shots"]], "same": p["same"]}))
            check("…from the footage's own readings: brightened; warmer whites cooled",
                  rows[key["dark.mp4"]]["tone"]["p"] < 1 and rows[key["cast.mp4"]]["tone"]["b"] > 1, json.dumps([r["tone"] for r in p["shots"]]))
            check("nothing moved: same version, no step, no shot carries a tone", s1["version"] == v0 and len(s1["turns"]) == n0
                  and not any(it.get("tone") for it in s1["timeline"]["items"]) and p["matched"] == 0)
            mid0 = mids()
            before_file = export(c)
            check("an export as filmed, for comparison", bool(before_file) and len(mid0) == 3)

            print("her yes")
            s2 = c.post("/api/match", json={}).json()
            toned = {it["key"]: it["tone"] for it in s2["timeline"]["items"] if it.get("tone")}
            check("one step, carrying exactly what was shown", len(s2["turns"]) == n0 + 1 and s2["turns"][-1]["text"] == backend.MATCH_TEXT
                  and toned == {k: r["tone"] for k, r in rows.items()}, json.dumps(toned))
            check("the step says what it did and what it left alone", "Matched 2 shots" in s2["turns"][-1]["reply"] and "between parts" in s2["turns"][-1]["reply"],
                  s2["turns"][-1]["reply"])
            said = [ln.get("text", "") for ln in s2["turns"][-1]["lines"]]
            check("and each shot's change is put in words (the Undo line reads from these)",
                  any("brightened" in x for x in said) and any("whites evened" in x for x in said), json.dumps(said))
            ev = backend.PROJECT["p"].events[-1]
            check("kept with its readings, to set the limits from later", ev["kind"] == "match" and ev["shots"] == 2 and len(ev["rows"]) == 2 and "before" in ev["rows"][0])
            mid1 = mids()
            after_file = export(c)
            if before_file and after_file:
                def m(path: str, name: str) -> dict:
                    return match.stats(frame(path, (mid0 if path == before_file else mid1)[key[name]]))
                gap0 = m(before_file, "plain-1.mp4")["m"] - m(before_file, "dark.mp4")["m"]
                gap1 = m(after_file, "plain-1.mp4")["m"] - m(after_file, "dark.mp4")["m"]
                check("in the exported file the dark shot is closer to the others than without the match",
                      gap0 > 0.05 and gap1 < 0.65 * gap0, f"{gap0:.3f} -> {gap1:.3f}")
                want = match.stats(match.apply(frame(before_file, mid0[key["dark.mp4"]]), toned[key["dark.mp4"]]))["m"]
                got = m(after_file, "dark.mp4")["m"]
                check("…by what the transfer says (the export draws the same formula)", abs(got - want) < 0.03, f"exported {got:.3f}, formula {want:.3f}")
                c0 = m(before_file, "cast.mp4")["bg"] - m(before_file, "plain-1.mp4")["bg"]
                c1 = m(after_file, "cast.mp4")["bg"] - m(after_file, "plain-1.mp4")["bg"]
                check("and the cast is smaller", abs(c1) < 0.75 * abs(c0), f"{c0:.3f} -> {c1:.3f}")
                check("the plain shot is untouched", abs(m(after_file, "plain-1.mp4")["m"] - m(before_file, "plain-1.mp4")["m"]) < 0.01)
            else:
                check("the export with the match finishes", False)

            print("hers to take back")
            s3 = c.post("/api/ops", json={"ops": [{"op": "set_shot", "shot": key["cast.mp4"], "tone": None}], "label": "off this shot"}).json()
            left = [it["key"] for it in s3["timeline"]["items"] if it.get("tone")]
            check("off one shot: that shot is as filmed, the other stays matched", left == [key["dark.mp4"]], json.dumps(left))
            s4 = c.post("/api/match/clear").json()
            check("take it all off: one step, nothing matched", not any(it.get("tone") for it in s4["timeline"]["items"]) and s4["turns"][-1]["text"] == "Took the match off")
            check("nothing left to take off", c.post("/api/match/clear").status_code == 409)
            c.post("/api/match", json={})
            tid = c.get("/api/session").json()["turns"][-1]["id"]
            s5 = c.post(f"/api/turns/{tid}/toggle", json={}).json()
            check("Undo takes the whole match back", not any(it.get("tone") for it in s5["timeline"]["items"]))
            c.post(f"/api/turns/{tid}/toggle", json={})
            s6 = c.post("/api/ops", json={"ops": [{"op": "split", "shot": key["dark.mp4"], "at": 2.5}], "label": "cut"}).json()
            halves = [it for it in s6["timeline"]["items"] if it["kind"] == "shot" and it["shot_id"] == key["dark.mp4"]]
            check("a matched shot cut in two: both halves keep the match", len(halves) == 2 and all(it.get("tone") == toned[key["dark.mp4"]] for it in halves),
                  json.dumps([it.get("tone") for it in halves]))
    finally:
        bed.candidates = real


if __name__ == "__main__":
    sys.exit(main())
