"""What the creator changes by hand survives the whole-video fixes.

The "Not quite right?" buttons under a made video (quick.py) and the length
slider (brief.length_ops) re-cut the whole video by rule. Before this, one
tap on "Too slow" re-trimmed a shot she had just trimmed herself, "Less
text" took off a caption she had just retyped, and "Try another direction"
replaced the whole cut, her changes with it, without a word.

Each check is a pair that differs in one respect: the same video and the
same tap, once with her hand on a shot (or caption) and once without.

- **Too slow** tightens every other shot, but the one she trimmed keeps her
  seconds, and the reply says it was left alone. Without her trim, the same
  shot is tightened.
- **Less text** keeps the caption she retyped and takes others.
- **Try another direction** over hand changes asks first (no turn); with her
  yes it replaces the cut; with no hand changes it doesn't ask.
- **The length slider** shortens around her shot.
- **It survives reopening**: the turn remembers it was made by hand.
- **Undo** of her own change makes the shot fair game again.

    python tests/test_hand_edits.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import time

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-hand-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ["VIBECUT_BED"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def made(c, **picks) -> dict:
    job = c.post("/api/make", json=picks).json()
    for _ in range(4500):
        if job["stage"] in ("done", "error"):
            break
        time.sleep(0.2)
        job = c.get(f"/api/make/{job['id']}").json()
    return job


def seconds(s: dict) -> dict[str, tuple[float, float]]:
    return {i["key"]: (round(i["src_start"], 3), round(i["src_end"], 3)) for i in s["timeline"]["items"]}


def main() -> int:
    from fastapi.testclient import TestClient
    from tests.test_director import SRCS, TMP, WHEN, clip
    from web.backend import app as backend
    from web.backend import board as bd

    paths = [clip(TMP / f"hand-{i}.mp4", 8 + i % 3, SRCS[i], WHEN[i]) for i in range(8)]

    with TestClient(backend.app) as c:
        c.post("/api/projects", json={"name": ""})
        job = c.post("/api/import", json={"paths": paths}).json()
        while job["stage"] not in ("done", "error"):
            time.sleep(0.3)
            job = c.get(f"/api/jobs/{job['id']}").json()
        for rec in backend.CLIPS.values():   # drawn frames stand in for footage (as test_beta does)
            for sh in rec.get("shots", []):
                sh["utility"] = False
        backend._refresh_catalog()
        job = made(c, format="wide", music=False)
        check("a video was made", job["stage"] == "done", job.get("error") or "")
        base = c.get("/api/session").json()
        items = base["timeline"]["items"]
        long = [i for i in items if i["src_end"] - i["src_start"] > 2.5]
        check("it has shots long enough to tighten", len(long) >= 2, str(len(long)))
        mine = long[0]["key"]
        a, b = long[0]["src_start"], long[0]["src_end"]
        cut_to = round(a + (b - a) * 0.9, 3)

        def undo_last():
            """Undo the newest turn that is still live (as the Undo button does)."""
            t = [t for t in c.get("/api/session").json()["turns"] if not t.get("undone")][-1]
            c.post(f"/api/turns/{t['id']}/toggle")

        print("too slow")
        # control: no hand on the shot
        r = c.post("/api/quick", json={"action": "too_slow"}).json()
        ctrl = seconds(r)
        check("control: without her trim, that shot is tightened", ctrl[mine] != (round(a, 3), round(b, 3)), f"{(a, b)} -> {ctrl[mine]}")
        undo_last()
        # her trim, then the same tap
        c.post("/api/ops", json={"ops": [{"op": "trim", "shot": mine, "edge": "out", "to": cut_to}], "label": "Trimmed shot 1"})
        hers = seconds(c.get("/api/session").json())[mine]
        r = c.post("/api/quick", json={"action": "too_slow"}).json()
        got = seconds(r)
        others = [k for k in got if k != mine and k in ctrl]
        check("with her trim, that shot keeps exactly her seconds", got[mine] == hers, f"{hers} -> {got[mine]}")
        check("...while the others are still tightened as in the control", all(got[k] == ctrl[k] for k in others),
              str([(k, got[k], ctrl[k]) for k in others if got[k] != ctrl[k]]))
        check("...and the reply says what was left alone", "you changed by hand stayed" in r["quick"]["said"], r["quick"]["said"])
        undo_last()

        print("undo of her own change")
        undo_last()                                    # her trim undone: the shot is the machine's again
        r = c.post("/api/quick", json={"action": "too_slow"}).json()
        check("once her trim is undone, the shot is tightened again", seconds(r)[mine] == ctrl[mine], str(seconds(r)[mine]))
        undo_last()

        print("less text")
        ovs = [o for o in c.get("/api/session").json()["overlays"]["items"] if o.get("kind") in ("caption", "part")]
        if len(ovs) < 2:   # a short made video may carry one line; add two by hand-free ops through a machine turn
            for t in (1.0, 3.0):
                backend.SESSION.add({"kind": "direct", "text": "lines", "ops": [{"op": "add_overlay", "kind": "caption", "text": f"line {t}", "start": t}]},
                                    backend.CATALOG["cat"], backend._make_proposals)
            ovs = [o for o in c.get("/api/session").json()["overlays"]["items"] if o.get("kind") in ("caption", "part")]
        n0 = len(ovs)
        r = c.post("/api/quick", json={"action": "less_text"}).json()
        gone_ctrl = {o["id"] for o in ovs} - {o["id"] for o in r["overlays"]["items"]}
        undo_last()
        target = sorted(gone_ctrl)[0] if gone_ctrl else ovs[-1]["id"]
        c.post("/api/ops", json={"ops": [{"op": "edit_overlay", "overlay": target, "text": "my own words"}], "label": "Caption words"})
        r = c.post("/api/quick", json={"action": "less_text"}).json()
        left = {o["id"] for o in r["overlays"]["items"]}
        check("control: the tap takes that caption off when it isn't hers", target in gone_ctrl, f"{n0} lines, gone {sorted(gone_ctrl)}")
        check("the caption she retyped stays", target in left, r["quick"]["said"])
        undo_last(); undo_last()

        print("try another direction")
        before = c.get("/api/session").json()
        r = c.post("/api/quick", json={"action": "direction"}).json()
        n_plain = len(r["turns"])
        asked_plain = bool(r["quick"].get("confirm"))
        if r["quick"]["changed"]:
            undo_last()
        c.post("/api/ops", json={"ops": [{"op": "trim", "shot": mine, "edge": "out", "to": cut_to}], "label": "Trimmed shot 1"})
        s1 = c.get("/api/session").json()
        r = c.post("/api/quick", json={"action": "direction"}).json()
        check("control: with no hand changes it doesn't ask", not asked_plain and n_plain == len(before["turns"]) + 1)
        check("over her changes it asks first and changes nothing", r["quick"].get("confirm") is True and not r["quick"]["changed"]
              and len(r["turns"]) == len(s1["turns"]) and seconds(r) == seconds(s1), r["quick"]["said"])
        check("...naming what would go", "1 shot" in r["quick"]["said"] and "changed by hand" in r["quick"]["said"], r["quick"]["said"])
        r = c.post("/api/quick", json={"action": "direction", "sure": True}).json()
        check("with her yes it is another story, one turn", r["quick"]["changed"] and len(r["turns"]) == len(s1["turns"]) + 1, r["quick"]["said"])
        undo_last()

        print("the length slider")
        s2 = c.get("/api/session").json()
        total = s2["timeline"]["total"]
        r = c.post("/api/length", json={"seconds": max(6.0, total * 0.45)})
        got = c.get("/api/session").json()
        check("the slider made it shorter", got["timeline"]["total"] < total - 1, f"{total:.1f} -> {got['timeline']['total']:.1f} ({r.status_code})")
        check("...and her shot is still in, as she cut it", seconds(got).get(mine) == seconds(s2).get(mine), str(seconds(got).get(mine)))
        undo_last()

        print("reopening")
        pid = c.get("/api/projects").json()["open"]
        c.post("/api/projects/close")
        c.post(f"/api/projects/{pid}/open")
        hand = [t for t in backend.SESSION.turns if t.hand and not t.undone]
        check("after reopening, her turn still counts as hers", len(hand) >= 1 and mine.split("~")[0] in bd.hand_touched(backend.SESSION.turns)[0],
              str([(t.text, t.hand) for t in backend.SESSION.turns]))
        check("...and machine turns never do", not any(t.hand for t in backend.SESSION.turns if t.text.startswith("Made your video")))

        print("a transition she set")
        keys = [i["key"] for i in c.get("/api/session").json()["timeline"]["items"]]
        hs = bd.hand_touched(backend.SESSION.turns)[0]
        free = [k for k in keys if bd.shot_of_key(k) not in hs]
        mk = free[0]
        other = next(k for k in free if bd.shot_of_key(k) != bd.shot_of_key(mk))
        c.post("/api/ops", json={"ops": [{"op": "set_transition", "shot": mk, "kind": "flash"}], "label": "Flash"})
        backend.SESSION.add({"kind": "direct", "text": "machine flash", "ops": [{"op": "set_transition", "shot": other, "kind": "flash"}]},
                            backend.CATALOG["cat"], backend._make_proposals)
        rq = c.post("/api/quick", json={"action": "too_chaotic"}).json()
        joins = backend.SESSION.board.get("picture_joins") or {}
        check("control: a flash the app set goes back to a cut", (joins.get(other) or {}).get("kind") != "flash", str(joins.get(other)))
        check("her own flash stays", (joins.get(mk) or {}).get("kind") == "flash", str(joins.get(mk)))

        print("copies and a new cut")
        check("a copy's key names its shot", bd.shot_of_key("ab12:3.2") == "ab12:3" and bd.shot_of_key("ab12:3~1500") == "ab12:3"
              and bd.shot_of_key("ab12:3#200") == "ab12:3")
        check("before a new cut her trim counts", mine.split("~")[0] in bd.hand_touched(backend.SESSION.turns)[0])
        job = made(c, format="wide", music=False)
        check("after a new Make her old trim no longer counts", not bd.hand_touched(backend.SESSION.turns)[0], job.get("stage", ""))
        r = c.post("/api/quick", json={"action": "direction"}).json()
        check("...so another direction doesn't ask", not r["quick"].get("confirm"), r["quick"]["said"])

    print(f"\n{len(failures)} failed" if failures else "\nall passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
