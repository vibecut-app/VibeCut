"""A rendered plan saved as an ordinary VibeCut project, in a library of its own.

    python -m recap2026.project --plan OUT/draft.plan.json --media DIR --out OUT

It is written to OUT/app-library, never to the library the app normally uses.
What the app's timeline can hold goes over: every shot's source seconds, its
speed, where its 9:16 window sits, the music, the look, the title. What it
can't hold is listed in OUT/manual.txt, and stays in the plan file.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path


def left_out(plan: dict) -> list[str]:
    """What the app's timeline has no way to say about this plan."""
    out = []
    for s in plan["shots"]:
        t = f"{s['at'] / 30:.2f} s, {s['id']}"
        if s.get("portal"):
            out.append(f"{t}: the next shot inside the tracked window and the push through it. In the app this is a plain cut.")
        if s.get("map"):
            out.append(f"{t}: the speed change inside the shot. In the app it plays at its average speed.")
        if (s.get("sound") or {}).get("ride"):
            out.append(f"{t}: the fade of the shot's own sound as the music returns.")
    for x in plan.get("titles", []):
        out.append(f"{x['at'] / 30:.2f} s: \"{x['text']}\" stands behind the skyline in the render. In the app it lies on top.")
    out.append("The app reads its own 48 kHz mix: the shots' own sound sits at one level under the music, not levelled shot by shot.")
    if plan.get("loop"):
        out.append("Nothing in the app holds the last and first shots together. Moving either one breaks the loop.")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="recap2026.project", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", type=Path, required=True)
    ap.add_argument("--media", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--music", type=Path, default=Path(__file__).resolve().parent / "VibeCut-2026.wav")
    a = ap.parse_args(argv)
    plan = json.loads(a.plan.read_text())
    out = a.out.resolve()
    lib = out / "app-library"
    lib.mkdir(parents=True, exist_ok=True)
    # before the app is imported: it reads where its library is once
    os.environ.update(VIBECUT_CACHE=str(lib), VIBECUT_BED="0", OPENAI_API_KEY="", ANTHROPIC_API_KEY="", SUPABASE_URL="", SUPABASE_ANON_KEY="")
    from .__main__ import gather
    from .plan import source_frames
    from web.backend import app as A, indexer, musiclib

    files = {p.stem: p for p in gather(a.media.resolve())}
    names = list(dict.fromkeys(s["clip"] for s in plan["shots"]))
    gone = [n for n in names if n not in files]
    if gone:
        raise SystemExit("not in the folder: " + ", ".join(gone))
    A.api_project_create(A.ProjectReq(name="2026"))
    pid = A.PROJECT["p"].id
    job = A.api_import(A.ImportReq(paths=[str(files[n]) for n in names]))
    while indexer.JOBS[job["id"]].public()["stage"] not in ("done", "error"):
        time.sleep(0.3)
    by = {Path(c["path"]).stem: c for c in A.CLIPS.values()}
    short = [n for n in names if n not in by]
    if short:
        raise SystemExit("the app couldn't read: " + ", ".join(short))
    music = out / "app-music"            # beside the library: the app doesn't take a folder inside it as the creator's
    music.mkdir(exist_ok=True)
    shutil.copy2(a.music, music / a.music.name)
    musiclib.set_folder(str(music))
    while musiclib.STATE["status"] == "indexing":
        time.sleep(0.2)
    if not musiclib.STATE["tracks"]:
        raise SystemExit("the app couldn't read the music")
    track = musiclib.STATE["tracks"][0]

    # The rough cut's approval is a person's, so it isn't given here: the project waits at that step.
    cat = A.CATALOG["cat"]
    beats, sets = [], []
    for k, s in enumerate(plan["shots"]):
        c = by[s["clip"]]
        f = source_frames(s)
        fps = plan["fps"]
        # the clip's own frame rate, from the plan's own two readings of the same frame
        rate = (s["src"] + s["step"] * (s["frames"] - 1) + 1) / s["src_seconds"][1] if not s.get("map") else (f[-1] + 1) / s["src_seconds"][1]
        a0, b0 = f[0] / rate, (f[-1] + (s["step"] if not s.get("map") else 1)) / rate
        mine = [x for x in cat.shots.values() if x.clip_id == c["id"]]
        sh = min(mine, key=lambda x: max(0.0, x.start - a0) + max(0.0, a0 - x.end))
        key = f"{sh.id}~r{k}"
        speed = round((b0 - a0) / (s["frames"] / fps), 4)
        beats.append({"id": f"r{k}", "title": s["id"], "detail": s.get("why", ""), "shots": [{"id": sh.id, "key": key, "start": round(a0, 4), "end": round(b0, 4)}]})
        op = {"op": "set_shot", "shot": key, "fill": True, "aim": [s["anchor"], 0.5]}
        if abs(speed - 1) > 0.005:
            op["speed"] = speed
        if (s.get("sound") or {}).get("level") != "heard":
            op["gain"] = 0.25
        sets.append(op)
    board = {"option": "made", "name": "2026", "structure": "The rendered cut, as a project", "beats": beats}
    ops = [{"op": "choose_option", "option": "made", "snapshot": board}, *sets,
           {"op": "set_music", "track": track.id, "in": 0.0, "gain": 1.0, "original": 1.0, "fade_out": 0.0}]
    if plan.get("look") and plan["look"] != "none":
        ops.insert(1, {"op": "set_look", "look": plan["look"]})
    for t in plan.get("titles", []):
        ops.append({"op": "add_overlay", "kind": "title", "text": t["text"], "start": t["at"] / plan["fps"], "dur": t["frames"] / plan["fps"]})
    A.api_format(A.FormatReq(format="short"))
    A.api_ops(A.OpsReq(ops=ops, label="The 2026 recap, as rendered"))
    A._save()
    turn = A.SESSION.turns[-1]
    b = A.SESSION.board
    total = sum(A.bd.seq_dur(e) for bt in b["beats"] for e in bt["shots"])
    (out / "manual.txt").write_text("What the app's timeline can't hold, so it lives only in the plan file and the render:\n\n" + "\n".join("- " + x for x in left_out(plan)) + "\n")
    print(f"project {pid}: {sum(len(x['shots']) for x in b['beats'])} shots, {total:.2f} s, music {bool(b.get('music'))}, in {lib}")
    for x in turn.skipped or []:
        print("  not taken over:", x)
    A._close_project()
    from web.backend import projects
    projects.set_open(pid)
    return 0


if __name__ == "__main__":
    sys.exit(main())
