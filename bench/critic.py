"""Judge a finished file the way the taste model judges a pro's vlog.

Every other check in the benchmark is technical (length, sound, black
frames, the beat). This one is editorial: the rendered file is read by the
same reader the 87 pro vlogs were read with (taste/describe.from_video,
without the Mac's Vision and sound classifier here), scored by the trained
model for its group, and set against the pros' own scores. It also names
the readings furthest from the pros' middle (the pros read with only the
readings this file has), in the pros' own spread, as
the next thing to look at. It never changes the edit.

    python -m bench.critic <file.mp4> --format wide|tall|short
"""

from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from taste import describe as ds  # noqa: E402
from taste import model as tm  # noqa: E402

FAR = 5   # readings named as furthest from the pros


def pros(group: str) -> list[dict]:
    out = []
    for f in sorted(glob.glob(str(ROOT / "taste" / "descriptions" / "*.json"))):
        d = ds.load(f)
        if d.get("group") == group:
            out.append(d)
    return out


def like_for_like(pro: dict, mine: dict) -> dict:
    """A pro's description with only the readings this file has."""
    have = set(mine.get("have") or [])
    return {**pro, "have": [x for x in (pro.get("have") or []) if x in have]}


def shape(desc: dict) -> dict:
    """A description's plain outline: shots, their lengths, the joins."""
    ls = [float(s.get("d") or 0) for s in desc.get("shots") or []]
    kinds: dict = {}
    for j in desc.get("joins") or []:
        kinds[j.get("kind")] = kinds.get(j.get("kind"), 0) + 1
    return {"shots": len(ls), "seconds": round(sum(ls), 2),
            "median_s": round(float(np.median(ls)), 2) if ls else None,
            "under_1s": sum(x < 1.0 for x in ls), "joins": kinds}


def board_vs_file(model, board: dict, file: dict, top: int = 8) -> dict:
    """The same edit read twice: from its plan (describe.from_board, what Make's
    taste pick and the editor pass score) and from the rendered file (what the
    critic scores). Read like for like (only the readings both have), so what
    differs is how the plan reads, not what the file can't be read for; the
    plan's full reading's score is said beside it (cycle 18, KNOWN_ISSUES 25)."""
    fh = set(file.get("have") or [])
    both = [x for x in (board.get("have") or []) if x in fh]
    plan = {**board, "have": both}
    # words and music are read whatever `have` says: a file read without OCR or
    # the sound classifier has neither, so the plan's are left out too
    if "words" not in fh:
        plan["words"] = file.get("words")
    if "music" not in fh:
        plan["music"] = file.get("music")
    return {"plan_score": round(model.score(board), 2), "plan_score_like_file": round(model.score(plan), 2),
            "file_score": round(model.score(file), 2), "read_with": both,
            "plan": shape(board), "file": shape(file),
            "differs": model.explain(plan, top=top, against=file)}


def judge(path: str, fmt: str, board: dict | None = None) -> dict:
    """`board`: the same edit's describe.from_board, to set its reading beside the file's."""
    group = ds.GROUP_OF_FORMAT.get(fmt, "long")
    model = tm.load(group, personal=False)
    if model is None:
        return {"group": group, "error": "no trained model for this group"}
    desc, _ = ds.from_video(path, group=group, mac=False, log=lambda *a, **k: None)
    score = model.score(desc)
    good = []
    feats = []
    level = []
    for d in pros(group):
        try:
            good.append(model.score(d))
            # the pros read with only what this file was read with (cycle 13): the
            # grammar of talk / faces / b-roll and the story beats are read against a
            # different grammar when a reading is missing, so set against the pros'
            # full readings they looked far off when they weren't
            same = like_for_like(d, desc)
            level.append(model.score(same))
            feats.append(model.features(same))
        except Exception:  # noqa: BLE001 -- a description the model can't read is skipped
            pass
    mine = model.features(desc)
    far = []
    for k, v in mine.items():
        xs = np.array([f[k] for f in feats if k in f and f[k] is not None], float)
        xs = xs[np.isfinite(xs)]
        if len(xs) < 8 or v is None or not np.isfinite(v):
            continue
        mid, spread = float(np.median(xs)), float(np.percentile(xs, 75) - np.percentile(xs, 25))
        if spread <= 1e-9:
            continue
        far.append({"reading": k, "ours": round(float(v), 3), "pros_middle": round(mid, 3),
                    "pros_middle_half": [round(float(np.percentile(xs, 25)), 3), round(float(np.percentile(xs, 75)), 3)],
                    "off": round((float(v) - mid) / spread, 2)})
    far.sort(key=lambda x: -abs(x["off"]))
    # the taste network (taste/net.py), scored the same way, beside it: neither
    # has beaten the other on unseen creators yet (cycle 6), so both are said
    net = None
    try:
        from taste import net as tn
        j = tn.load(group)
        if j is not None:
            mine_n = j.score(desc)
            good_n = [j.score(d) for d in pros(group)]
            net = {"score": round(mine_n, 2), "above_share_of_pros": round(sum(g < mine_n for g in good_n) / len(good_n), 2),
                   "pros": [round(min(good_n), 2), round(float(np.median(good_n)), 2), round(max(good_n), 2)]}
    except Exception as e:  # noqa: BLE001 -- the network is a second opinion; its failure never hides the first
        net = {"error": str(e)[:200]}
    # the model learnt from these very pros, so their own scores flatter them (long vlogs'
    # mean 8.4 seen, 3.1 unseen; bench/critic_audit.py, 2026-12-31). A new cut is a stranger,
    # so it belongs beside the scores each pro got while their creator was left out.
    fresh = sorted((model.report or {}).get("real_scores_loco", {}).values())
    return {"group": group, "score": round(float(score), 2), "net": net,
            "unseen_pros": {"pros": [round(fresh[0], 2), round(float(np.median(fresh)), 2), round(fresh[-1], 2)],
                            "above_share_of_pros": round(sum(g < score for g in fresh) / len(fresh), 2)} if fresh else None,
            "pros": [round(min(good), 2), round(float(np.median(good)), 2), round(max(good), 2)] if good else None,
            "above_share_of_pros": round(sum(g < score for g in good) / len(good), 2) if good else None,
            "n_pros": len(good), "read_without": ["vision", "sound classifier"],
            "like_for_like": {"have": list(desc.get("have") or []),
                              "pros": [round(min(level), 2), round(float(np.median(level)), 2), round(max(level), 2)] if level else None,
                              "above_share_of_pros": round(sum(g < score for g in level) / len(level), 2) if level else None},
            "furthest": far[:FAR],
            **({"board_vs_file": board_vs_file(model, board, desc)} if board is not None else {})}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--format", default="wide")
    a = ap.parse_args()
    print(json.dumps(judge(a.file, a.format), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
