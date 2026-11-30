"""A mood per part: the video's one look leaned for the whole video, a
part or a shot, and the exported file shows what was asked.

- Each direction moves only what it names: warmth the balance of red and
  blue, light the brightness, punch the contrast and colour; against the
  same pixels left alone.
- The three levels add up and stop at a limit; a part's own lean survives
  a change to the whole video, and a shot's survives a change to its part.
- On the board: a lean on one part reaches that part's shots and no
  other's; a cut keeps a shot's own lean on both halves; each change is
  put in words.
- In the exported file: the same shot exported with and without a lean
  differs by what the formula says, direction by direction.

    python tests/test_moods.py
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

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-moods-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
os.environ.setdefault("VIBECUT_TASTE", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TMP = Path(os.environ["VIBECUT_CACHE"]) / "fixtures"
TMP.mkdir(parents=True, exist_ok=True)
failures: list[str] = []
LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def read(px: np.ndarray) -> dict:
    """Brightness, warmth (red over blue in the greys), contrast and colour of pixels."""
    px = px.reshape(-1, 3)
    luma = px @ LUMA
    grey = (px.max(1) - px.min(1)) < 0.2 * np.maximum(px.max(1), 1e-3)
    g = px[grey & (luma > 0.1) & (luma < 0.9)].mean(0)
    return {"light": float(np.median(luma)), "warm": float(g[0] / g[2]), "contrast": float(luma.std()),
            "colour": float((px.max(1) - px.min(1)).mean())}


def main() -> int:
    from web.backend import board as bd, moods, timeline

    rng = np.random.default_rng(1)
    px = np.concatenate([np.repeat(np.linspace(0.15, 0.85, 500)[:, None], 3, 1), rng.uniform(0.15, 0.85, (400, 3))]).astype(np.float32)
    base = read(px)

    print("each direction moves what it names")
    for axis, key, others in (("warm", "warm", ("light", "contrast")), ("light", "light", ("warm",)), ("punch", "contrast", ("warm",))):
        up, down = read(moods.apply(px, moods.numbers({axis: 2}))), read(moods.apply(px, moods.numbers({axis: -2})))
        one = read(moods.apply(px, moods.numbers({axis: 1})))
        check(f"{axis}: two steps up raises it, two down lowers it, one step is in between",
              down[key] < base[key] < one[key] < up[key], f"{down[key]:.3f} < {base[key]:.3f} < {one[key]:.3f} < {up[key]:.3f}")
        check(f"{axis}: and leaves {' and '.join(others)} about where {'they were' if len(others) > 1 else 'it was'}",
              all(abs(up[o] - base[o]) < 0.035 * max(base[o], 1) for o in others), json.dumps({o: round(up[o] - base[o], 4) for o in others}))
    punch = read(moods.apply(px, moods.numbers({"punch": 2})))
    check("punch is contrast and colour together", punch["colour"] > base["colour"] * 1.1 and punch["contrast"] > base["contrast"] * 1.1)
    check("no lean is no change", moods.numbers({}) is None and moods.numbers({"warm": 0}) is None and moods.apply(px, None) is px and moods.ffmpeg(None) == "")

    print("the levels add up, to a limit")
    check("video + part + shot", moods.add({"warm": 1}, {"warm": 1, "light": -1}, {"punch": 2}) == {"warm": 2, "light": -1, "punch": 2})
    check("three small leans can't stack past the limit", moods.add({"warm": 2}, {"warm": 2}, {"warm": 2}) == {"warm": moods.LIMIT})
    check("opposite leans cancel to nothing", moods.add({"warm": 2}, {"warm": -2}) is None)
    check("one level holds two steps either way, whole steps only", moods.clean({"warm": 9, "light": -0.6, "punch": "x"}) == {"warm": 2, "light": -1})
    check("in words", moods.say({"warm": 2, "punch": -1}) == "warmer and a little softer" and moods.say(None) == "as the look has it")

    print("on the board")
    b0 = {"option": "manual", "name": "x", "structure": "", "beats": [
        {"id": "am", "title": "Morning", "detail": "", "shots": [{"id": "a:0", "start": 0.0, "end": 3.0}, {"id": "b:0", "start": 0.0, "end": 3.0}]},
        {"id": "pm", "title": "Evening", "detail": "", "shots": [{"id": "c:0", "start": 0.0, "end": 3.0}]}]}

    def ap(b, op):
        return bd.apply(b, op, None, None, new_id=lambda: "n")[0]

    def leans(b) -> dict:
        return {it["key"]: it.get("mood") for it in timeline.layout(b)}
    b1 = ap(b0, {"op": "set_mood", "beat": "pm", "warm": 2})
    check("a lean on one part reaches its shots and no other's (the control: the morning)",
          leans(b1)["c:0"] == moods.numbers({"warm": 2}) and leans(b1)["a:0"] is None and leans(b1)["b:0"] is None, json.dumps(leans(b1)))
    b2 = ap(b1, {"op": "set_mood", "all": True, "warm": 1, "light": 1})
    check("the whole video leaned after: the evening keeps its own on top",
          leans(b2)["c:0"] == moods.numbers({"warm": 3, "light": 1}) and leans(b2)["a:0"] == moods.numbers({"warm": 1, "light": 1}))
    b3 = ap(b2, {"op": "set_mood", "shot": "a:0", "punch": -1})
    b4 = ap(b3, {"op": "set_mood", "beat": "am", "light": -1})
    check("a shot's own lean survives a change to its part",
          leans(b4)["a:0"] == moods.numbers({"warm": 1, "light": 0, "punch": -1}) and leans(b4)["b:0"] == moods.numbers({"warm": 1}), json.dumps(leans(b4)["a:0"]))
    b5 = ap(b4, {"op": "set_mood", "all": True})
    check("taking the whole video's lean off leaves the part's and the shot's",
          leans(b5)["c:0"] == moods.numbers({"warm": 2}) and leans(b5)["a:0"] == moods.numbers({"light": -1, "punch": -1}) and "mood" not in b5)
    b6 = ap(b4, {"op": "split", "shot": "a:0", "at": 1.5})
    halves = [it for it in timeline.layout(b6) if it["shot_id"] == "a:0"]
    check("a cut keeps the shot's own lean on both halves", len(halves) == 2 and halves[0].get("mood") == halves[1].get("mood") == leans(b4)["a:0"])
    b7 = ap(b0, {"op": "set_mood", "beat": "am", "mood": "golden"})
    check("a shortcut is a point on the same directions", b7["beats"][0]["mood"] == {"warm": 2})
    for bad, why in (({"op": "set_mood", "beat": "nope", "warm": 1}, "a part that isn't there"), ({"op": "set_mood", "warm": 1}, "no level named"),
                     ({"op": "set_mood", "all": True, "mood": "sepia"}, "a mood that doesn't exist")):
        try:
            ap(b0, bad)
            check(f"refused: {why}", False)
        except bd.OpError:
            check(f"refused: {why}", True)
    check("the original board was never touched", "mood" not in b0 and all("mood" not in bt for bt in b0["beats"]))

    api(moods)
    print()
    print("all passed" if not failures else f"{len(failures)} failed: {failures}")
    return 1 if failures else 0


def frame(path: str, t: float) -> np.ndarray:
    p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", "-vf", "scale=96:54",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    return np.frombuffer(p.stdout[:96 * 54 * 3], dtype=np.uint8).reshape(-1, 3).astype(np.float32) / 255.0


def api(moods) -> None:
    from fastapi.testclient import TestClient
    from tests.test_match import clip
    from tests.test_projects import wait
    from web.backend import app as backend, bed

    paths = [clip(TMP / "one.mp4", "10:00"), clip(TMP / "two.mp4", "15:00", "hue=h=40")]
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
            c.post("/api/projects", json={"name": "Moods"})
            wait(c, c.post("/api/import", json={"paths": paths}).json())
            by = {Path(r["path"]).name: cid for cid, r in backend.CLIPS.items()}
            c.post("/api/project/brief", json={"message": "a day", "style": {"length": "short"}, "said": "short"})
            c.post("/api/cut/approve", json={})
            snap = {"option": "manual", "name": "Moods", "structure": "Two parts.", "beats": [
                {"id": "am", "title": "Morning", "detail": "", "shots": [{"id": f"{by['one.mp4']}:0", "start": 1.0, "end": 4.0}]},
                {"id": "pm", "title": "Evening", "detail": "", "shots": [{"id": f"{by['two.mp4']}:0", "start": 1.0, "end": 4.0}]}]}
            s = c.post("/api/ops", json={"ops": [{"op": "choose_option", "option": "manual", "snapshot": snap}], "label": "by hand"}).json()
            check("two parts, one shot each, no lean", len(s["timeline"]["items"]) == 2 and not any(it.get("mood") for it in s["timeline"]["items"])
                  and s["board"]["mood"] is None)
            plain_file = export(c)

            print("through the app")
            s = c.post("/api/ops", json={"ops": [{"op": "set_mood", "beat": "am", "warm": 2, "punch": 1}], "label": "“Morning” is warmer and a little punchier"}).json()
            it_am, it_pm = s["timeline"]["items"]
            check("one step: the morning's shot carries the lean as numbers, the evening's none",
                  it_am.get("mood") == moods.numbers({"warm": 2, "punch": 1}) and it_pm.get("mood") is None
                  and s["board"]["beats"][0]["mood"] == {"warm": 2, "punch": 1}, json.dumps(it_am.get("mood")))
            check("and it is put in words", any("“Morning” is warmer and a little punchier" in ln.get("text", "") for ln in s["turns"][-1]["lines"]),
                  json.dumps([ln.get("text") for ln in s["turns"][-1]["lines"]]))
            leaned_file = export(c)
            if plain_file and leaned_file:
                want = read(moods.apply(frame(plain_file, 1.5), it_am["mood"]))
                got, was = read(frame(leaned_file, 1.5)), read(frame(plain_file, 1.5))
                check("in the exported file the morning is warmer and has more contrast than without the lean",
                      got["warm"] > was["warm"] * 1.08 and got["contrast"] > was["contrast"] * 1.01 and got["colour"] > was["colour"] * 1.08, json.dumps({"was": was, "got": got}))
                check("…by what the formula says (the export draws the same one)",
                      abs(got["warm"] - want["warm"]) < 0.03 and abs(got["light"] - want["light"]) < 0.02 and abs(got["contrast"] - want["contrast"]) < 0.015,
                      json.dumps({"formula": want, "file": got}))
                e0, e1 = read(frame(plain_file, 4.5)), read(frame(leaned_file, 4.5))
                check("the evening is untouched in the file too", abs(e1["warm"] - e0["warm"]) < 0.01 and abs(e1["light"] - e0["light"]) < 0.01)
            else:
                check("both exports finished", False)
            tid = s["turns"][-1]["id"]
            s = c.post(f"/api/turns/{tid}/toggle", json={}).json()
            check("Undo takes the lean back", not any(it.get("mood") for it in s["timeline"]["items"]))
    finally:
        bed.candidates = real


if __name__ == "__main__":
    sys.exit(main())
