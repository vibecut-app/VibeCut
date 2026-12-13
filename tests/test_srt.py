"""Captions saved as a subtitle file (.srt): the times the video shows them,
the lines as drawn, nothing for a video without captions.

    python tests/test_srt.py
"""
from __future__ import annotations

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-srt-"))

from web.backend import board as bd  # noqa: E402
from web.backend import overlays as ov  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def shot(cid: str) -> dict:
    return {"id": cid, "name": f"{cid}.MOV", "capture_time": None, "gps": None, "path": "", "duration": 6.0,
            "shots": [{"index": 0, "start": 0.0, "end": 6.0, "thumb": "shot000.jpg", "best_t": 3.0,
                       "quality": 0.6, "aesthetic": None, "utility": False, "labels": [["x", 0.8]],
                       "faces": 0, "face_area": 0.0, "embedding": [1.0] + [0.0] * 7}]}


def main() -> int:
    cat = bd.Catalog.from_clips([shot("A"), shot("B")])
    option = {"key": "o", "name": "Two", "summary": "", "beats": [{"title": "All", "detail": "", "shots": [
        {"id": "A:0", "start": 1.0, "end": 3.0}, {"id": "B:0", "start": 1.0, "end": 4.0}]}]}
    mk = lambda d: {"options": [option]}  # noqa: E731
    s = bd.Session()
    s.add({"kind": "chat", "text": "go", "ops": [], "direction": {"text": "go"}}, cat, mk)
    s.add({"kind": "direct", "text": "pick", "ops": [{"op": "choose_option", "option": "o"}]}, cat, mk)

    print("no captions")
    check("nothing to save", ov.srt(s.board) == "")

    s.add({"kind": "direct", "text": "words", "ops": [
        {"op": "add_overlay", "kind": "caption", "text": "first day out", "sub": "Brooklyn", "start": 0.5, "dur": 1.2},
        {"op": "add_overlay", "kind": "caption", "text": "coffee 😌", "start": 3.0, "dur": 5.0},
    ]}, cat, mk)
    out = ov.srt(s.board)
    print(out)
    blocks = out.strip().split("\n\n")
    check("two numbered blocks in time order", len(blocks) == 2 and blocks[0].startswith("1\n") and blocks[1].startswith("2\n"),
          repr(out))
    check("the first at its seconds, place name above its line",
          blocks[0].split("\n")[1:] == ["00:00:00,500 --> 00:00:01,700", "Brooklyn", "first day out"], repr(blocks[0]))
    check("the last cut where the video ends (5 s), emoji kept",
          blocks[1].split("\n")[1:] == ["00:00:03,000 --> 00:00:05,000", "coffee 😌"], repr(blocks[1]))

    print("moves with the picture")
    s.add({"kind": "direct", "text": "move", "ops": [{"op": "move_shot", "shot": "B:0", "before": "A:0"}]}, cat, mk)
    times = [b.split("\n")[1] for b in ov.srt(s.board).strip().split("\n\n")]
    check("each caption keeps to its shot after a move, and the file follows",
          times == ["00:00:01,000 --> 00:00:05,000", "00:00:03,500 --> 00:00:04,700"], str(times))

    print("a subtitle file brought in as captions (/api/captions/srt)")
    from fastapi.testclient import TestClient
    from web.backend import app as AP
    from web.backend import projects as pj
    s2 = bd.Session()
    s2.add({"kind": "chat", "text": "go", "ops": [], "direction": {"text": "go"}}, cat, mk)
    s2.add({"kind": "direct", "text": "pick", "ops": [{"op": "choose_option", "option": "o"}]}, cat, mk)
    AP.SESSION, AP.CATALOG["cat"], AP._make_proposals = s2, cat, mk
    AP._session = lambda: {"turns": len(AP.SESSION.turns)}
    AP._save = lambda: None
    AP.PROJECT["p"] = pj.Project(id="srt", name="Srt")
    c = TestClient(AP.app)
    n = len(s2.turns)
    srt_in = out + "\n3\n00:00:09,000 --> 00:00:10,000\nafter the end\n"
    r = c.post("/api/captions/srt", json={"text": srt_in, "name": "trip.srt"})
    t = s2.turns[-1]
    check("one turn, two captions, the line past the end left out and said",
          r.status_code == 200 and len(s2.turns) == n + 1 and "2 captions from trip.srt" in t.text and "1 line after" in t.reply,
          f"{r.status_code} {t.text} | {t.reply}")
    back = [(o["start"], o["shown_end"], o["text"]) for o in ov.resolve(s2.board)]
    check("each at its time, as long as it was", back == [(0.5, 1.7, "Brooklyn first day out"), (3.0, 5.0, "coffee 😌")], str(back))
    r = c.post("/api/captions/srt", json={"text": "just some words", "name": "notes.txt"})
    check("words with no times are refused, nothing changes", r.status_code == 400 and len(s2.turns) == n + 1, r.text)

    print()
    if failures:
        print(f"{len(failures)} failed: {', '.join(failures)}")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
