"""Versions of a video: branch it, work on either, compare them, go back.

Each check has a control that differs in one respect:

- a version shares its parent's clip ids and copies no media (the footage
  folder and the index are the same files before and after); her own
  recording in the video's folder gets a second *name*, not a second copy,
  and losing one name leaves the other playing;
- editing the version leaves the Original's record on disk byte for byte
  the same, and the other way round;
- a version made "as it was before this step" replays to that step's
  board, where a plain version has the board of now;
- which one is the main version, and deleting: never the last one, the
  Original only after a clear yes;
- a scene brought across from another version is one turn, and Undo puts
  the edit back exactly;
- the compare summary names the difference that was built in and none
  that wasn't; the same second of the same shot is found in the other
  version;
- an export says which version it came from.

Needs ffmpeg. Takes ~30 s.

    python tests/test_versions.py
"""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-versions-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def same(a, b) -> bool:
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def files_under(root) -> dict[str, tuple[int, int]]:
    out = {}
    for d, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(d, f)
            st = os.stat(p)
            out[p] = (st.st_size, st.st_mtime_ns)
    return out


# ---- the rules, on boards built by hand --------------------------------------

def board(*beats) -> dict:
    return {"option": "manual", "name": "Test", "structure": "", "beats": [
        {"id": bid, "title": title, "detail": "", "shots": [dict(e) for e in shots]} for bid, title, shots in beats]}


def sh(sid: str, a: float, z: float, **more) -> dict:
    return {"id": sid, "start": a, "end": z, **more}


def rules() -> None:
    from web.backend import board as bd
    from web.backend import versions as vs
    print("the same moment in another version")
    a = board(("t1", "Morning", [sh("c1:0", 0, 4), sh("c2:0", 10, 14)]), ("t2", "Lunch", [sh("c3:0", 0, 6)]),
              ("t3", "Night", [sh("c4:0", 2, 5)]))
    # the other version: the morning's first shot is gone, lunch is trimmed to its second half and plays at 2x
    b = board(("t1", "Morning", [sh("c2:0", 10, 14)]), ("t2", "Lunch", [sh("c3:0", 3, 6, speed=2.0)]),
              ("t3", "Night", [sh("c4:1", 9, 12)]))
    m = vs.moment(a, b, 6.0)       # 2 s into c2:0 (source second 12)
    check("the same seconds of the same shot, where it sits in the other edit", m["how"] == "moment" and abs(m["t"] - 2.0) < 1e-6, str(m))
    m = vs.moment(a, b, 12.0)      # 4 s into lunch = source second 4, which the other shows 0.5 s into its 2x shot
    check("… through a trim and a speed change", m["how"] == "moment" and abs(m["t"] - 4.5) < 1e-6, str(m))
    m = vs.moment(a, b, 9.0)       # source second 1 of lunch: trimmed away there
    check("a second the other version trimmed away: that shot, at its nearest end", m["how"] == "shot" and abs(m["t"] - 4.0) < 1e-6, str(m))
    m = vs.moment(a, b, 15.0)      # c4:0 isn't there; another shot of clip c4 is
    check("a shot that isn't there: another shot of the same clip", m["how"] == "clip" and 5.5 - 1e-6 <= m["t"] <= 8.5, str(m))
    m = vs.moment(a, b, 1.0)       # c1 is nowhere in b: the same scene, as far through
    check("a clip that isn't there: the same scene, as far through it", m["how"] == "scene" and abs(m["t"] - 0.5) < 1e-6, str(m))
    c = board(("x1", "Other", [sh("c9:0", 0, 10)]))
    m = vs.moment(a, c, 8.5)       # half way through a's 17 s
    check("nothing shared: the same share of the way through", m["how"] == "share" and abs(m["t"] - 5.0) < 1e-6, str(m))
    check("control: a version against itself stays where it is",
          all(abs(vs.moment(a, a, t)["t"] - t) < 1e-6 and vs.moment(a, a, t)["how"] == "moment" for t in (0.0, 3.3, 9.9, 15.2)))

    print("what differs, in plain words")
    fa = vs.facts(a, {"style": {"format": "tall"}})
    check("control: an edit against its own copy differs in nothing",
          vs.differences(fa, vs.facts(copy.deepcopy(a), {"style": {"format": "tall"}}), "Original", "Copy") == [])
    one = copy.deepcopy(a)
    one["look"] = "cinematic"
    d = vs.differences(fa, vs.facts(one, {"style": {"format": "tall"}}), "Original", "Moody")
    check("a look set in one is the only thing said", [x["what"] for x in d] == ["look"] and "Moody" in d[0]["text"], json.dumps(d))
    two = copy.deepcopy(a)
    two["music"] = {"track": "abc"}
    two["overlays"] = [{"id": "o1", "kind": "caption", "text": "hi"}]
    d = vs.differences(fa, vs.facts(two, {"style": {"format": "wide"}}), "Original", "Wide", song_name=lambda s: "Slow Tide")
    check("music, captions and the frame, each named once and nothing else",
          [x["what"] for x in d] == ["music", "captions", "frame"] and "Only Wide has music" in d[0]["text"], json.dumps(d))
    d = vs.differences(fa, vs.facts(b, {"style": {"format": "tall"}}), "Original", "Short")
    whats = [x["what"] for x in d]
    check("a shorter cut with another opening: length and opening, the scene count left alone (still three)",
          whats == ["seconds", "opening"] and "shorter" in d[0]["text"] and "0:08" in d[0]["text"] and "0:17" in d[0]["text"], json.dumps(d))

    print("a scene across, on the board")
    from web.backend import storyboard as sb
    import numpy as np

    def shot(sid: str) -> sb.Shot:
        cid, _, idx = sid.partition(":")
        return sb.Shot(id=sid, clip_id=cid, clip_name=cid + ".mp4", index=int(idx), start=0.0, end=20.0, thumb="t.jpg",
                       quality=0.5, aesthetic=None, utility=False, when=None, gps=None, labels={}, faces=0, face_area=0.0,
                       activity=10.0, vec=np.zeros(4))
    cat = bd.Catalog({s: shot(s) for s in ("c1:0", "c2:0", "c3:0", "c4:0", "c4:1")}, {})
    here = board(("t1", "Morning", [sh("c1:0", 0, 4), sh("c2:0", 10, 14)]), ("t2", "Lunch", [sh("c3:0", 0, 6), sh("c4:1", 0, 3)]))
    there = board(("t1", "Morning", [sh("c2:0", 11, 13, speed=2.0)]),
                  ("t3", "On the way", [sh("c4:0", 2, 5), sh("c3:0", 4, 5, key="c3:0~x")]),
                  ("t2", "Lunch", [sh("c3:0", 0, 6), sh("c4:1", 0, 3)]))
    op = vs.scene_op(there, "t1", here, cat, "Short")
    got, _ = bd.apply(here, op, cat, None, new_id=lambda: "n1")
    check("a scene both have is replaced in place, with its trims and settings",
          op.get("replace") == "t1" and got["beats"][0]["shots"] == there["beats"][0]["shots"] and got["beats"][1] == here["beats"][1],
          json.dumps(got["beats"][0]))
    check("… and the edit it came from is untouched", there["beats"][0]["shots"] == [sh("c2:0", 11, 13, speed=2.0)]
          and here["beats"][0]["shots"][0]["id"] == "c1:0")
    op = vs.scene_op(there, "t3", here, cat, "Short")
    got, _ = bd.apply(here, op, cat, None, new_id=lambda: "n1")
    check("a scene only the other has goes in where it sits there: after the part before it",
          "replace" not in op and [x["id"] for x in got["beats"]] == ["t1", "t3", "t2"], str([x["id"] for x in got["beats"]]))
    flat = [e for x in got["beats"] for e in x["shots"]]
    over = [e for e in flat if e["id"] == "c3:0" and min(e["end"], 5) - max(e["start"], 4) > 0.02]
    check("… and the seconds it brings never play twice: this edit's own shot over them goes, its neighbour stays",
          len(over) == 1 and bd.key(over[0]) == "c3:0~x" and [e["id"] for e in got["beats"][2]["shots"]] == ["c4:1"], json.dumps(flat))
    small = bd.Catalog({s: shot(s) for s in ("c1:0", "c2:0", "c3:0")}, {})
    try:
        vs.scene_op(there, "t3", here, small, "Short")
        refused = False
    except vs.VersionError:
        refused = True
    check("a scene whose clip this version doesn't have is refused, where the same scene with the clip came across", refused)


# ---- through the app --------------------------------------------------------

def through_api() -> None:
    from fastapi.testclient import TestClient
    from tests.test_projects import TMP as PTMP, clip, wait
    from web.backend import app as backend
    from web.backend import indexer
    from web.backend import projects as pj
    from web.backend import versions as vs
    print("building fixtures...")
    media = PTMP / "versions-media"
    media.mkdir(parents=True, exist_ok=True)
    paths = [clip(media / "a.mp4", 6, "0xff8a1e", "0x2a3440", "'325+40*sin(t)'", "2026-09-20T08:10:00"),
             clip(media / "b.mp4", 7, "0x1ec8ff", "0x203028", "'120+30*t'", "2026-09-20T11:05:00"),
             clip(media / "c.mp4", 6, "0x9be564", "0x402a34", "'400-35*t'", "2026-09-20T15:30:00"),
             clip(media / "d.mp4", 6, "0xe564c8", "0x283040", "'200+60*sin(2*t)'", "2026-09-20T20:45:00")]

    def ops(c, ops_, label="edit"):
        r = c.post("/api/ops", json={"ops": ops_, "label": label})
        assert r.status_code == 200, r.text
        return r.json()

    def rec_bytes(pid: str) -> bytes:
        return (pj.DIR / f"{pid}.json").read_bytes()

    with TestClient(backend.app) as c:
        orig = c.post("/api/projects", json={"name": "A day out"}).json()["project"]["id"]
        wait(c, c.post("/api/import", json={"paths": paths}).json())
        c.post("/api/brief/auto", json={"format": "short", "look": "clean"})
        c.post("/api/cut/approve", json={})
        s = c.get("/api/session").json()
        s = c.post("/api/chat", json={"message": s["brief"]["message"], "style": s["brief"]["style"]}).json()
        s = ops(c, [{"op": "choose_option", "option": s["proposals"]["options"][0]["key"]}], "pick")
        check("the fixture has a story of several shots", sum(len(b["shots"]) for b in s["board"]["beats"]) >= 3,
              str([len(b["shots"]) for b in s["board"]["beats"]]))
        # a first scene with two shots: cut its shot in two
        e0 = s["board"]["beats"][0]["shots"][0]
        mid = round((e0["start"] + e0["end"]) / 2, 2)
        s = ops(c, [{"op": "split", "shot": e0["key"], "at": mid}], "You cut a shot")
        boards = {t["id"]: None for t in s["turns"]}
        before_retitle = s["board"]
        s = ops(c, [{"op": "retitle_beat", "beat": s["board"]["beats"][0]["id"], "title": "Coffee"}], "You renamed a part")
        retitle = s["turns"][-1]["id"]
        # her own recording in the video's folder, on a strip under the picture
        take = pj.folder(orig) / "voiceover" / "take-001.wav"
        take.parent.mkdir(parents=True, exist_ok=True)
        import subprocess
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=1.5", "-ar", "16000", "-ac", "1",
                        str(take)], check=True)
        s = ops(c, [{"op": "add_audio", "path": str(take), "dur": 1.5, "at": 0.5, "role": "voice"}], "Your voice")
        del boards
        orig_board, orig_turns = s["board"], s["turns"]
        check("the Original is called Original and stands alone",
              s["family"]["name"] == "Original" and s["family"]["original"] and len(s["family"]["versions"]) == 1, json.dumps(s["family"]))
        home = c.get("/api/projects").json()["projects"]
        check("Home: one video, its own family, the main one", len(home) == 1 and home[0]["family"] == orig and home[0]["main"]
              and home[0]["versions"] == 1)

        print("a version shares the clips and copies no media")
        media_before = files_under(media)
        index_before = {p: v for p, v in files_under(indexer.CACHE).items() if os.sep + "projects" + os.sep not in p}
        orig_file = rec_bytes(orig)
        r = c.post("/api/versions", json={"name": "Short"})
        check("made and opened", r.status_code == 200 and backend.PROJECT["p"].id == r.json()["id"] != orig, r.text[:200])
        ver = r.json()["id"]
        s = r.json()["session"]
        v_rec, o_rec = pj.load(ver), pj.load(orig)
        check("the same clip ids, pointing at the same files", v_rec.clips == o_rec.clips and len(v_rec.clips) == 4)
        check("no footage written or copied", files_under(media) == media_before)
        index_after = {p: v for p, v in files_under(indexer.CACHE).items() if os.sep + "projects" + os.sep not in p}
        index_after.pop(str(pj.SETTINGS), None)      # which video is open: the one file that should change
        index_before.pop(str(pj.SETTINGS), None)
        check("no index, thumbnail or cache file written or copied", index_after == index_before,
              str([p for p in set(index_after) | set(index_before) if index_after.get(p) != index_before.get(p)][:4]))
        check("it starts as the same edit: board and history", same(s["board"], orig_board)
              and [(t["id"], t["text"], t["undone"]) for t in s["turns"]] == [(t["id"], t["text"], t["undone"]) for t in orig_turns])
        check("it carries the brief and belongs to the family", same(v_rec.brief, o_rec.brief) and v_rec.family == orig
              and v_rec.version == "Short" and s["family"]["name"] == "Short" and not s["family"]["original"])
        check("making it wrote nothing to the Original", rec_bytes(orig) == orig_file)
        mine = Path(backend.SESSION.board["sound"]["strips"][0]["path"])
        check("her recording: the version's own name for it, in its own folder", mine != take and str(mine).startswith(str(pj.DIR / ver))
              and mine.is_file(), str(mine))
        check("… the same bytes on disk, not a second copy", os.stat(mine).st_ino == os.stat(take).st_ino and os.stat(take).st_nlink == 2,
              f"{os.stat(mine).st_ino} {os.stat(take).st_ino} links {os.stat(take).st_nlink}")
        check("a name already taken is refused; a different one isn't",
              c.post("/api/versions", json={"name": "short"}).status_code == 400 and backend.PROJECT["p"].id == ver)

        print("the two are separate edits")
        last = s["board"]["beats"][-1]["shots"][-1]
        b0 = s["board"]["beats"][0]
        s = ops(c, [{"op": "drop_shot", "shot": b0["shots"][1]["key"]}], "You removed a shot")
        s = ops(c, [{"op": "set_look", "look": "cinematic"}], "You chose the Cinematic look")
        ver_board = s["board"]
        check("the version changed", not same(ver_board, orig_board))
        check("editing the version leaves the Original's record byte for byte the same", rec_bytes(orig) == orig_file)
        ver_file_mid = None
        s = c.post(f"/api/projects/{orig}/open", json={}).json()["session"]
        check("… and its board and history replay to what they were", same(s["board"], orig_board)
              and [(t["id"], t["text"], t["undone"]) for t in s["turns"]] == [(t["id"], t["text"], t["undone"]) for t in orig_turns])
        ver_file_mid = rec_bytes(ver)
        s = ops(c, [{"op": "drop_shot", "shot": last["key"]}], "You removed a shot")
        orig_board2 = s["board"]
        check("the other way round: editing the Original leaves the version's record byte for byte the same",
              rec_bytes(ver) == ver_file_mid and not same(orig_board2, orig_board))
        s = c.post(f"/api/turns/{s['turns'][-1]['id']}/toggle", json={}).json()
        check("(that edit undone again)", same(s["board"], orig_board))

        print("what differs between them")
        r = c.get(f"/api/versions/compare?other={ver}&t=0.5").json()
        whats = sorted(d["what"] for d in r["differences"])
        check("the shot taken out and the look set are named: length and look, nothing else",
              whats == ["look", "seconds"] and not r["same"], json.dumps(r["differences"]))
        check("… in plain words with both names", any("Short is" in d["text"] and "shorter" in d["text"] for d in r["differences"])
              and any("Cinematic" in d["text"] and "Original" in d["text"] for d in r["differences"]))
        check("the same moment is found in the other one", r["moment"]["how"] == "moment" and abs(r["moment"]["t"] - 0.5) < 1e-3, json.dumps(r["moment"]))
        check("comparing changed nothing", rec_bytes(ver) == ver_file_mid)

        print("a version from an earlier step")
        r = c.post("/api/versions", json={"name": "Before the rename", "before": retitle})
        early = r.json()["id"]
        s = r.json()["session"]
        check("it replays to the board as it was before that step", r.status_code == 200 and same(s["board"], before_retitle),
              json.dumps([b["title"] for b in s["board"]["beats"]]))
        check("… where a plain version has the board of now (the part is called Coffee there)",
              s["board"]["beats"][0]["title"] != "Coffee" and orig_board["beats"][0]["title"] == "Coffee")
        check("… and its history stops there", all(t["id"] < retitle for t in s["turns"]) and len(s["turns"]) < len(orig_turns))
        check("a step that isn't there is refused", c.post("/api/versions", json={"name": "Nope", "before": 9999}).status_code == 400)
        r = c.get(f"/api/versions/compare?other={orig}").json()
        check("against the Original it differs in nothing that can be compared (a title isn't one), so nothing is claimed",
              [d["what"] for d in r["differences"]] == [], json.dumps(r["differences"]))

        print("the family")
        fam = c.get("/api/versions").json()
        check("three versions, the Original first", [v["name"] for v in fam["versions"]] == ["Original", "Short", "Before the rename"]
              and fam["versions"][2]["open"] and fam["versions"][0]["main"], json.dumps([(v["name"], v["main"]) for v in fam["versions"]]))
        home = c.get("/api/projects").json()["projects"]
        check("Home: three records of one family, exactly one main", {p["family"] for p in home} == {orig}
              and [p["id"] for p in home if p["main"]] == [orig] and all(p["versions"] == 3 for p in home))
        check("rename a version", [v["name"] for v in c.patch(f"/api/versions/{early}", json={"name": "Earlier"}).json()["versions"]][2] == "Earlier"
              and c.patch(f"/api/versions/{early}", json={"name": "Short"}).status_code == 400)
        c.patch(f"/api/projects/{early}", json={"name": "A day in town"})
        check("the video's own name is one for all its versions", {pj.load(p).name for p in (orig, ver)} == {"A day in town"})
        o_file = rec_bytes(orig)
        fam = c.post(f"/api/versions/{ver}/main").json()
        check("use this one as the main version", [v["name"] for v in fam["versions"] if v["main"]] == ["Short"])
        home = c.get("/api/projects").json()["projects"]
        check("… Home shows that one for the family", [p["id"] for p in home if p["main"]] == [ver])
        check("… and no edit changed for it", same(pj.load(orig).turns, json.loads(o_file)["turns"]))

        print("a scene from another version, as one step")
        c.post(f"/api/projects/{orig}/open", json={})
        s = c.get("/api/session").json()
        b_before, n_turns = s["board"], len(s["turns"])
        ver_file = rec_bytes(ver)
        sc = c.get(f"/api/versions/{ver}/scenes").json()
        first = b_before["beats"][0]["id"]
        row = {x["id"]: x for x in sc["scenes"]}
        check("the scene that differs there can come across; one that is the same here says so",
              row[first]["can"] and row[first]["shots"] == 1 and any(x["same"] and not x["can"] for x in sc["scenes"]), json.dumps(sc["scenes"]))
        r = c.post(f"/api/versions/{ver}/scene", json={"beat": first})
        s = r.json()
        want = next(b for b in ver_board["beats"] if b["id"] == first)
        got = s["board"]["beats"][0]
        check("it is here as it is there", r.status_code == 200 and [(e["id"], e["start"], e["end"]) for e in got["shots"]]
              == [(e["id"], e["start"], e["end"]) for e in want["shots"]], json.dumps(got["shots"])[:200])
        check("the rest of this edit is as it was, the look too", same(s["board"]["beats"][1:], b_before["beats"][1:])
              and s["board"].get("look") == b_before.get("look"))
        check("one step", len(s["turns"]) == n_turns + 1 and "Short" in s["turns"][-1]["text"], s["turns"][-1]["text"])
        s = c.post(f"/api/turns/{s['turns'][-1]['id']}/toggle", json={}).json()
        check("Undo puts the edit back exactly", same(s["board"], b_before))
        check("the version it came from wasn't touched: its record is byte for byte the same", rec_bytes(ver) == ver_file)
        check("a scene of this same version is refused", c.post(f"/api/versions/{orig}/scene", json={"beat": first}).status_code == 400)

        print("an export says which version it is")

        def export_now() -> dict:
            job = c.post("/api/export", json={"music": False}).json()
            job = c.post(f"/api/export/{job['id']}/start", json={"schedule": []}).json()
            for _ in range(600):
                if job["stage"] in ("done", "error"):
                    break
                time.sleep(0.25)
                job = c.get(f"/api/export/{job['id']}").json()
            return job
        j1 = export_now()
        rec1 = backend.PROJECT["p"].exports[-1]
        check("the Original's export says so", j1["stage"] == "done" and rec1["version"] == "Original" and rec1["family"] == orig
              and rec1["project"] == orig, json.dumps({k: rec1.get(k) for k in ("version", "family", "project")}))
        r = c.post("/api/versions", json={"name": "No music"}).json()
        third = r["id"]
        check("a new version starts with no exports of its own; the one it came from keeps its one",
              r["session"]["exports"] == [] and len(pj.load(orig).exports) == 1)
        j2 = export_now()
        rec2 = backend.PROJECT["p"].exports[-1]
        check("the version's export names the version, the family and itself", j2["stage"] == "done" and rec2["version"] == "No music"
              and rec2["family"] == orig and rec2["project"] == third, json.dumps({k: rec2.get(k) for k in ("version", "family", "project")}))
        check("… and its file is told apart by name", "No music" in j2["file"] and "No music" not in j1["file"] and j1["path"] != j2["path"],
              f"{j1['file']} / {j2['file']}")

        print("deleting")
        r = c.delete(f"/api/versions/{third}")
        check("a version goes; the video it was open on moves to the main one",
              r.status_code == 200 and r.json()["open"] == ver and not (pj.DIR / f"{third}.json").exists(), r.text[:160])
        check("… its exported file and the clips stay", os.path.isfile(j2["path"]) and all(os.path.isfile(p) for p in paths))
        check("the Original is not deleted without a clear yes", c.delete(f"/api/versions/{orig}").status_code == 428
              and (pj.DIR / f"{orig}.json").exists())
        r = c.delete(f"/api/versions/{orig}?confirm=true")
        check("… and is with one", r.status_code == 200 and not (pj.DIR / f"{orig}.json").exists()
              and [v["name"] for v in r.json()["versions"]["versions"]] == ["Short", "Earlier"])
        s = c.post(f"/api/projects/{ver}/open", json={}).json()["session"]
        check("the versions made from it stand on their own: the same board as before", same(s["board"], ver_board))
        strips = (backend.SESSION.board.get("sound") or {}).get("strips") or [{}]
        check("… and her recording still plays there, though the Original's folder is no longer anyone's",
              mine.is_file() and strips[0].get("path") == str(mine) and not s["turns"][-1]["skipped"], json.dumps(strips)[:200])
        os.unlink(take)
        check("… even with the Original's own name for it gone (control: that name is gone, this one reads)",
              not take.exists() and mine.is_file() and mine.stat().st_size > 1000)
        c.delete(f"/api/versions/{early}")
        r = c.delete(f"/api/versions/{ver}")
        check("the last version is never deleted this way", r.status_code == 409 and (pj.DIR / f"{ver}.json").exists(), r.text[:160])
        home = c.get("/api/projects").json()["projects"]
        check("Home: one video again, and it is the main one", len(home) == 1 and home[0]["id"] == ver and home[0]["main"]
              and home[0]["version"] == "Short" and not home[0]["original"])
        r = c.delete(f"/api/projects/{ver}?family=true").json()
        check("Home's delete removes the video", r["projects"] == [] and r["open"] is None)
        del vs


def main() -> int:
    rules()
    through_api()
    print()
    if failures:
        print(f"{len(failures)} FAILED:")
        for f in failures:
            print("  -", f)
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
