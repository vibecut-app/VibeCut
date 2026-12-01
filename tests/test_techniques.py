"""The technique library: honest about what VibeCut can do, right about what a
reel does, and placed by the creator's own shots.

1. **The library can't promise what isn't there.** Every operation a
   technique names is one the board has; every "cannot" names what is
   missing; the list the AI is given offers none of them.
2. **The rules' agreement with editors is what the code says it is.** The
   numbers in `techniques.AGREE` are recomputed from the 101 breakdowns;
   every rule in use is at or over `LIKELY`, every dropped one under it.
3. **Each reading rule moves with the thing it reads.** Two descriptions
   that differ in one respect: the technique is found in one, at the
   seconds and the count built in, and not in the other. A reading the
   description lacks makes a technique "not read", never "not there".
4. **A real video.** A file with a quick opening, read by the describer:
   the opening is found; the same file without it, not.
5. **Carried over by her shots, through the app.** A reel that lets the
   voice run on over the next picture: on an edit where someone talks to
   the camera it is placed at the end of each talking shot (those seconds,
   not the reel's), as one turn that Undo takes back; on an edit where
   nobody talks it says so and changes nothing. The music stepping out is
   placed under the talk and nowhere without music. A technique VibeCut
   can't do is refused with what is missing.

    python tests/test_techniques.py
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-tech-"))
os.environ.setdefault("VIBECUT_EXPORTS", os.path.join(os.environ["VIBECUT_CACHE"], "out"))
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def shot(t: float, d: float, **kw) -> dict:
    base = {"t": t, "d": d, "motion": 1.0, "motion_in": 1.0, "motion_out": 1.0, "face": 0.0, "facing": None, "people": 0,
            "voice": 0.0, "music": 0.8, "laugh": 0.0, "labels": [], "same": False, "speed": 1.0, "role": None}
    return {**base, **kw}


def desc(shots: list[dict], kinds: list[str] | None = None, have=("motion", "faces", "sound", "words", "music")) -> dict:
    joins = [{"t": s["t"], "kind": (kinds[k] if kinds else "cut"), "dur": 0.0} for k, s in enumerate(shots[1:])]
    return {"v": 1, "duration": shots[-1]["t"] + shots[-1]["d"], "have": list(have), "shots": shots, "joins": joins,
            "words": [], "music": {"on": 0.8}}


def run(n: int, d: float = 3.0, **kw) -> list[dict]:
    return [shot(k * d, d, **kw) for k in range(n)]


def library() -> None:
    from web.backend import board, techniques as T
    print("\nThe library")
    known = set(board.OPS) | set(getattr(board, "SOUND_OPS", ())) | {"add_graphic", "freeze_frame", "set_shot", "choose_option",
                                                                    "move_shot", "add_overlay", "overlay_style"}
    real = set()
    src = Path(board.__file__).read_text()
    for t in T.LIBRARY.values():
        for op in t["ops"]:
            if f'"{op}"' in src:
                real.add(op)
    named = {op for t in T.LIBRARY.values() for op in t["ops"]}
    check("every operation a technique names is one the board carries out", named <= known and named <= real,
          ", ".join(sorted(named - real)) or f"{len(named)} operations, all in board.py")
    can = [t for t in T.LIBRARY.values() if t["does"] == T.CAN]
    check("every technique it can do says how, with at least one operation", all(t["how"] and t["ops"] for t in can), f"{len(can)} of {len(T.LIBRARY)}")
    check("every technique it can't do names what is missing, and no operation",
          all(t["missing"] and not t["ops"] for t in T.LIBRARY.values() if t["does"] == T.CANNOT),
          ", ".join(t["name"] for t in T.LIBRARY.values() if t["does"] == T.CANNOT))
    check("every technique it comes close to says what it does instead", all(t["instead"] for t in T.LIBRARY.values() if t["does"] == T.NEAR))
    said = T.for_model()
    offer, never = said.split("Techniques VibeCut cannot do")
    check("the AI is told to offer none of what it can't do", all(t["name"] not in offer.split("only come close to")[0]
          for t in T.LIBRARY.values() if t["does"] != T.CAN) and "Split screen" in never and "never offer or promise" in never)
    ctx = T.contexts()
    check("where editors use a technique is read from their breakdowns", ctx["punch_in"]["roles"][0][0] == "talk"
          and ctx["teaser_open"]["roles"][0][0] == "hook" and ctx["keep_the_laughs"]["roles"][0][0] == "reaction",
          f"punch in: {ctx['punch_in']['words']} teaser: {ctx['teaser_open']['words']}")


def agreement() -> None:
    from web.backend import techniques as T
    print("\nThe rules against 101 editors' breakdowns")
    rows = {r["id"]: r for r in T.agreement()}
    for tid, r in rows.items():
        print(f"    {T.LIBRARY[tid]['name']:<24} named in {r['named']:>3}, found in {r['found']:>3}: recall {r['recall']}, "
              f"precision {r['precision']}, balanced {r['balanced']}")
    check("the agreement in the code is the agreement measured", all(abs(rows[t]["balanced"] - a) <= 0.02 for t, a in T.AGREE.items()),
          ", ".join(f"{t} {rows[t]['balanced']} (says {a})" for t, a in T.AGREE.items() if abs(rows[t]["balanced"] - a) > 0.02) or "all within 0.02")
    check("every rule in use agrees with editors at least 65% of the time", all(a >= T.LIKELY for a in T.AGREE.values()))
    check("the rules that were dropped scored under that, and are said as not read", all(a < T.LIKELY for a in T.TRIED.values())
          and all(t in {x["id"] for x in T.read(desc(run(6)))["not_read"]} for t in T.TRIED))


def reading() -> None:
    from web.backend import techniques as T
    print("\nReading a description")

    def found(d: dict) -> dict:
        return {f["id"]: f for f in T.read(d)["found"]}

    plain = run(12)
    base = found(desc(plain))
    check("an edit of plain cuts with music under it: plain cuts, and nothing else", set(base) == {"straight_cuts"}, ", ".join(base))

    f = found(desc(run(12), ["cut", "jump", "cut", "jump", "jump", "cut", "cut", "jump", "cut", "cut", "cut"]))
    check("four jump cuts are found, as four, at their seconds", "jump_cuts" in f and f["jump_cuts"]["n"] == 4
          and [a["t"] for a in f["jump_cuts"]["at"]] == [6.0, 12.0, 15.0, 24.0] and f["jump_cuts"]["sure"], str(f.get("jump_cuts", {}).get("at"))[:90])
    check("one jump cut in twelve is not a habit", "jump_cuts" not in found(desc(run(12), ["jump"] + ["cut"] * 10)))
    f = found(desc(run(12), ["dissolve"] * 4 + ["cut"] * 7))
    check("with dissolves at a third of its cuts, plain cuts are not its style", "straight_cuts" not in f, ", ".join(f))

    sh = run(12)
    for k in (5, 6):
        sh[k]["music"] = 0.1
    f = found(desc(sh))
    check("music out for 6 s and back is found once, at 15 s for 6 s", "music_drop_out" in f and f["music_drop_out"]["n"] == 1
          and f["music_drop_out"]["at"][0]["t"] == 15.0 and f["music_drop_out"]["at"][0]["d"] == 6.0, str(f.get("music_drop_out"))[:120])
    sh = run(12)
    sh[5]["music"] = 0.1
    check("music out for 3 s is too short to be the music stepping out", "music_drop_out" not in found(desc(sh)))
    sh = run(12)
    for k in range(5, 12):
        sh[k]["music"] = 0.1
    check("music that leaves and never comes back is an ending, not a drop-out", "music_drop_out" not in found(desc(sh)))

    sh = run(12)
    sh[3].update(voice=0.9, face=0.3, facing=1.0)
    for k in (4, 5):
        sh[k].update(voice=0.9, face=0.0)
    f = found(desc(sh))
    check("her voice over the two shots after she speaks: say it then show it, at those shots",
          "talk_then_show" in f and f["talk_then_show"]["at"][0]["shots"] == [5, 6] and "sound_across_cut" in f
          and f["sound_across_cut"]["n"] == 2, str(f.get("talk_then_show"))[:120])
    sh2 = copy.deepcopy(sh)
    for k in (4, 5):
        sh2[k]["voice"] = 0.0
    f = found(desc(sh2))
    check("the same shots with no voice over them: neither is found", "talk_then_show" not in f and "sound_across_cut" not in f, ", ".join(f))

    sh = [shot(k * 1.0, 1.0) for k in range(5)] + [shot(5 + k * 4.0, 4.0) for k in range(8)]
    f = found(desc(sh))
    check("five quick shots before it settles: a teaser, the first five shots", "teaser_open" in f
          and f["teaser_open"]["at"][0]["shots"] == [1, 2, 3, 4, 5] and not f["teaser_open"]["sure"], str(f.get("teaser_open"))[:120])
    sh = run(12)
    sh[7]["laugh"] = 0.6
    f = found(desc(sh))
    check("a laugh heard in one shot is found there", "keep_the_laughs" in f and f["keep_the_laughs"]["at"][0]["t"] == 21.0)

    r = T.read(desc(sh, have=("motion",)))
    unread = {x["id"]: x["why"] for x in r["not_read"]}
    check("with the sound not read, the sound techniques are not read, never absent",
          {"music_drop_out", "keep_the_laughs", "sound_across_cut", "talk_then_show"} <= set(unread)
          and "Mac" in unread["music_drop_out"] and "keep_the_laughs" not in {f["id"] for f in r["found"]}, unread.get("music_drop_out", ""))
    check("what the rules can't see at all is said so, with why", "split_screen" in unread and "small frames" in unread["split_screen"]
          and "coin toss" in unread["signpost_cards"], unread.get("signpost_cards", ""))


def real_video() -> None:
    from taste import describe
    from web.backend import techniques as T
    print("\nA real video, read by the describer")
    d = Path(tempfile.mkdtemp(prefix="vibecut-tech-reel-"))

    def piece(name: str, src: str, secs: float) -> str:
        p = str(d / f"{name}.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"{src}=s=320x180:r=30", "-t", f"{secs}",
                        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", p], check=True)
        return p

    srcs = ["testsrc2", "mandelbrot", "smptebars", "rgbtestsrc", "yuvtestsrc", "testsrc", "pal75bars", "smptehdbars"]
    quick = [piece(f"q{k}", srcs[k], 0.8) for k in range(5)]
    long = [piece(f"l{k}", srcs[(k + 5) % 8], 4.0) for k in range(7)]

    def join(name: str, parts: list[str]) -> str:
        lst = d / f"{name}.txt"
        lst.write_text("".join(f"file '{p}'\n" for p in parts))
        out = str(d / f"{name}.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", out], check=True)
        return out

    got = {}
    for name, parts in (("teaser", quick + long), ("plain", long + long)):
        ds, _ = describe.from_video(join(name, parts), mac=False, log=lambda *_: None)
        got[name] = (ds, T.read(ds))
    ds, r = got["teaser"]
    f = {x["id"]: x for x in r["found"]}
    check("a reel that opens on five quick shots: the teaser is found at its start (the opening, give or take a shot)", "teaser_open" in f
          and f["teaser_open"]["at"][0]["t"] == 0.0 and 3.0 <= f["teaser_open"]["at"][0]["d"] <= 6.5,
          f"{len(ds['shots'])} shots; {f.get('teaser_open', {}).get('at')}")
    check("the same shots without the quick opening: no teaser", "teaser_open" not in {x["id"] for x in got["plain"][1]["found"]})
    check("its plain cuts are found; with no Mac readers, the sound techniques are not read",
          "straight_cuts" in f and "music_drop_out" in {x["id"] for x in r["not_read"]}, ", ".join(f))


def through_api() -> None:
    from fastapi.testclient import TestClient
    from tests.test_projects import TMP as PTMP, clip, wait
    from web.backend import app as backend
    from web.backend import reference, techniques as T
    print("\nCarried over to her own edit, through the app")
    paths = [clip(PTMP / f"tq-{k}.mp4", 6, col, "0x2a3440", "'200+40*sin(t)'", f"2026-09-20T{9 + 3 * k:02d}:10:00")
             for k, col in enumerate(("0xff8a1e", "0x1ec8ff", "0x7ae04f", "0xe04fd0"))]
    rid = "7ec0a1b2c3d4"
    rd = reference.ref_dir(rid)
    rd.mkdir(parents=True, exist_ok=True)
    (rd / "meta.json").write_text(json.dumps({"rid": rid, "title": "Sunday reset", "path": "/nowhere.mp4", "duration": 36.0, "learnt_at": time.time()}))
    (rd / "style.json").write_text(json.dumps({"version": 2, "duration": 36.0}))
    with TestClient(backend.app) as c:
        check("the library is served with what each can and can't do", (lib := c.get("/api/techniques").json())
              and {t["does"] for t in lib["techniques"]} == {"can", "near", "cannot"}
              and next(t for t in lib["techniques"] if t["id"] == "split_screen")["missing"].startswith("more than one picture"))
        check("a reel learnt before this is unread, not empty", c.get(f"/api/references/{rid}/techniques").json()["state"] == "unread")
        # the reel, in the shape the describer gives: her voice over the next picture, the music out under talk, a split screen we can't read
        sh = run(12)
        sh[3].update(voice=0.9, face=0.3, facing=1.0, music=0.1)
        sh[4].update(voice=0.9, face=0.0, music=0.1)
        sh[5].update(voice=0.9, face=0.0)
        (rd / "description.json").write_text(json.dumps(desc(sh)))

        c.post("/api/projects", json={"name": "Techniques"})
        wait(c, c.post("/api/import", json={"paths": paths}).json())
        c.post("/api/brief/auto", json={"format": "wide", "look": "clean"})
        c.post("/api/cut/approve", json={})
        s = c.get("/api/session").json()
        s = c.post("/api/chat", json={"message": s["brief"]["message"], "style": s["brief"]["style"]}).json()
        s = c.post("/api/ops", json={"ops": [{"op": "choose_option", "option": s["proposals"]["options"][0]["key"]}], "label": "pick"}).json()
        # between two parts the sound carries anyway; put the first two shots in one part, where a cut is a hard cut
        first = [it for it in s["timeline"]["items"] if it["kind"] == "shot"]
        if first[0]["beat_id"] != first[1]["beat_id"]:
            s = c.post("/api/ops", json={"ops": [{"op": "merge_beats", "beat": first[0]["beat_id"]}], "label": "one part"}).json()
        items = [it for it in s["timeline"]["items"] if it["kind"] == "shot"]
        check("an edit of several shots to work on", len(items) >= 3, f"{len(items)} shots")

        got = c.get(f"/api/references/{rid}/techniques").json()
        rows = {x["id"]: x for x in got["rows"]}
        check("the reel's techniques come back with what VibeCut can do about each",
              {"sound_across_cut", "talk_then_show", "straight_cuts"} <= set(rows) and rows["sound_across_cut"]["does"] == "can"
              and rows["sound_across_cut"]["where"], ", ".join(rows))
        check("on an edit where nobody talks to the camera it says so, and has nowhere to put it",
              not rows["sound_across_cut"]["can_place"] and "Nobody talks" in rows["sound_across_cut"]["why"], rows["sound_across_cut"]["why"])
        r = c.post(f"/api/references/{rid}/techniques/apply", json={"ids": ["sound_across_cut"]})
        check("...and applying it there is refused with that reason, the edit unchanged", r.status_code == 409 and "Nobody talks" in r.json()["detail"]
              and len(c.get("/api/session").json()["turns"]) == len(s["turns"]), r.text[:120])

        # the same edit, but in the second clip of it someone talks to the camera (its index readings say so)
        talker = items[0]
        with backend.LOCK:
            cl = backend.CLIPS[talker["clip_id"]]
            n = int(cl.get("duration") or 6) + 1
            cl["sound"] = {"voice": [0.9] * n, "music": [0.0] * n, "laughter": [0.0] * n}
            cl["faces"] = [[0.3, 0.0, 1, 1.0]] * n
            for it in items:
                if it["clip_id"] != talker["clip_id"]:
                    o = backend.CLIPS[it["clip_id"]]
                    m = int(o.get("duration") or 6) + 1
                    o["sound"] = {"voice": [0.0] * m, "music": [0.0] * m, "laughter": [0.0] * m}
                    o["faces"] = [[0.0, 0.0, 0, -1]] * m
        got = c.get(f"/api/references/{rid}/techniques").json()
        row = {x["id"]: x for x in got["rows"]}["sound_across_cut"]
        ends = [round(it["seq_end"], 2) for it in items if it["clip_id"] == talker["clip_id"] and it is not items[-1]]
        check("with someone talking in one clip, the place is the end of her shot in this edit, not the reel's 12 s",
              row["can_place"] and row["places"] and all(any(abs(p - e) < 0.05 for e in ends) for p in row["places"]) and 12.0 not in row["places"],
              f"places {row['places']}, her shots end at {ends}")
        before = c.get("/api/session").json()
        after = c.post(f"/api/references/{rid}/techniques/apply", json={"ids": ["sound_across_cut", "split_screen"]}).json()
        def carried(sess: dict) -> list[str]:
            return [j["after"] for j in sess["mix"]["joins"] if j["sound"] == "carry_out" and j["set"]]
        check("applying it is one turn that carries her sound over that cut", len(after["turns"]) == len(before["turns"]) + 1
              and carried(after) == [talker["key"]] and not carried(before) and "sound across the cut" in after["turns"][-1]["reply"].lower(),
              f"{carried(after)} | {after['turns'][-1]['reply']}")
        again = {x["id"]: x for x in c.get(f"/api/references/{rid}/techniques").json()["rows"]}["sound_across_cut"]
        check("asked again, there is nothing left to place", not again["can_place"], again.get("why") or "")
        undone = c.post(f"/api/turns/{after['turns'][-1]['id']}/toggle").json()
        check("Undo takes it back", not carried(undone), str(carried(undone)))
        r = c.post(f"/api/references/{rid}/techniques/apply", json={"ids": ["split_screen"]})
        check("a technique VibeCut can't do is refused with what is missing", r.status_code == 409 and "more than one picture" in r.json()["detail"], r.text[:140])
        check("a made-up technique is refused", c.post(f"/api/references/{rid}/techniques/apply", json={"ids": ["sparkle_wipe"]}).status_code == 400)

        # the music stepping out: placed under her talk when there is music, nowhere when there isn't
        with backend.LOCK:
            b = copy.deepcopy(backend.SESSION.board)
            v = T.view(b, backend.CLIPS, backend.CATALOG["cat"], "wide")
            none = T.place("music_drop_out", b, v, backend.CLIPS)
            b["music"] = {"track": "song-1", "in": 0.0, "gain": 0.5, "duck": []}
            some = T.place("music_drop_out", b, v, backend.CLIPS)
        talk = [(it["seq_start"], it["seq_end"]) for it in items if it["clip_id"] == talker["clip_id"]]
        ducks = (some["ops"][0]["duck"] if some["ops"] else [])
        check("with no music under the edit, the music stepping out has nowhere to go, said so", not none["ops"] and "no music" in none["why"], none["why"])
        check("with music, it steps out under her talk and only there", len(ducks) >= 1
              and all(any(a - 0.5 <= d[0] and d[1] <= z + 0.5 for a, z in talk) for d in ducks) and all(d[2] == T.TALK_OUT for d in ducks),
              f"ducks {ducks}, she talks {talk}")

    print(f"\n{'ALL PASS' if not failures else str(len(failures)) + ' FAILED: ' + ', '.join(failures)}")


def main() -> int:
    library()
    agreement()
    reading()
    real_video()
    through_api()
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
