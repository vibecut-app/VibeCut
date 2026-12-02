"""The read-only tools a live assistant would use: do they tell the truth and change nothing?

A future Live Director must not get its own project state or its own editing
engine: it reads the edit through the same functions the app does and writes
through the same turn log. Two of those reads had no way in from outside:

- GET /api/range?a=&b=: what lies under a stretch (timeline.under) with the
  edit's version, the locked scenes under it and her voice over it;
- POST /api/ops/preview: what a list of ops would do, on a copy -- the lines
  a turn would show, what would be skipped and why, the locked scenes in the
  way -- with nothing logged.

Checked against the real thing: the same ops sent to /api/ops then do what
the preview said, and the preview itself moved nothing.

    python tests/test_live_tools.py
"""

from __future__ import annotations

import copy
import json
import os
import sys
import tempfile

if __name__ == "__main__":
    os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-live-tools-")
os.environ["VIBECUT_EXPORTS"] = os.path.join(os.environ["VIBECUT_CACHE"], "out")
os.environ.setdefault("VIBECUT_BED", "0")
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import HTTPException  # noqa: E402

from tests.test_board import CLIPS, PROPOSALS, session  # noqa: E402
from web.backend import app as A  # noqa: E402
from web.backend import projects as pj  # noqa: E402
from web.backend import timeline as tl  # noqa: E402

failures: list[str] = []
MK = lambda d: PROPOSALS  # noqa: E731


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def refused(fn) -> HTTPException | None:
    try:
        fn()
    except HTTPException as e:
        return e
    return None


def main() -> int:
    s, cat = session()
    A.SESSION, A.CATALOG["cat"] = s, cat
    A.CLIPS.clear()
    A.CLIPS.update({c["id"]: c for c in CLIPS})
    A._make_proposals = MK
    A._session = lambda: {}
    A._save = lambda: None
    A.WORKFLOW.state = "story"
    A.PROJECT["p"] = pj.Project(id="live-tools", name="Live tools")
    s.add({"kind": "direct", "text": "dress", "ops": [{"op": "add_voice", "voice": "0123456789ab", "at": 40.0, "dur": 6.0},
                                                      {"op": "lock_scene", "beat": "t3", "on": True, "keep": ["cuts", "type"]}]}, cat, MK)
    start, n, rev = copy.deepcopy(s.board), len(s.turns), A._version()["rev"]

    print("what is under a stretch")
    r = A.api_range_read(38.0, 90.0)
    check("the same mapping the chat is given, with the state of the edit it was read on",
          r["pieces"] == tl.under(s.board, 38.0, 90.0)["pieces"] and r["version"]["rev"] == rev and [b["title"] for b in r["beats"]] == ["Market", "Temple"])
    check("the locked scene under it, and what its lock holds", r["locked"] == [{"id": "t3", "title": "Temple", "holds": ["cuts", "type"]}], json.dumps(r["locked"]))
    check("her voice over it, as one record", [(v["kind"], v["at"], v["scene"]["title"]) for v in r["narration"]] == [("recorded", 40.0, "Market")])
    r2 = A.api_range_read(0.0, 12.0)
    check("control, a stretch of the opening: no lock, no voice", r2["locked"] == [] and r2["narration"] == [] and [b["title"] for b in r2["beats"]] == ["Morning"])
    check("reading changed nothing", s.board == start and len(s.turns) == n and A._version()["rev"] == rev)

    print("what ops would do, before they are done")
    ops = [{"op": "drop_shot", "shot": "hotel0000001:0"}, {"op": "trim", "shot": "temple000001:0", "edge": "out", "to": 6.0},
           {"op": "set_shot", "shot": "temple000001:1", "effect": "glow"}]
    p = A.api_ops_preview(A.PreviewReq(ops=copy.deepcopy(ops)))
    check("it says what would change, in the words a turn uses", any("Removed a shot" in l["text"] for l in p["lines"]), json.dumps(p["lines"]))
    check("what would be skipped and why, and the locked scene in the way", len(p["skipped"]) == 1 and "Temple" in p["skipped"][0] and p["locked"] == ["Temple"],
          json.dumps(p["skipped"]))
    check("what it would leave behind (her voice stays where it is)", any("Your voice stayed where it was" in l["text"] for l in p["lines"]))
    check("how long the video is now and would be", p["seconds"] == [156.0, 144.0], str(p["seconds"]))
    check("and nothing was logged or changed", s.board == start and len(s.turns) == n and A._version()["rev"] == rev)
    asked = A.api_ops(A.OpsReq(ops=copy.deepcopy(ops), label="the same ops, by hand"))
    check("sent by hand, the app asks about the scene the preview named, and nothing lands until she says yes",
          asked.get("locked_ask") == p["locked"] and s.board == start and len(s.turns) == n, json.dumps(asked.get("locked_ask")))
    t = s.add({"kind": "chat", "text": "the same ops, as an AI's turn", "ops": copy.deepcopy(ops)}, cat, MK)
    check("the same ops applied do what the preview said: same lines, same skip",
          [l["text"] for l in t.lines] == [l["text"] for l in p["lines"]] and t.skipped == p["skipped"] and abs(tl.layout(s.board)[-1]["seq_end"] - 144.0) < 1e-6,
          json.dumps([l["text"] for l in t.lines]))
    e = refused(lambda: A.api_ops_preview(A.PreviewReq(ops=ops, version=rev)))
    check("a preview asked for an older state of the edit is refused, not worked out on the new one", e is not None and e.status_code == 409, e and e.detail)
    look = [{"op": "set_look", "look": "hype"}]
    s.add({"kind": "direct", "text": "lock all of it", "ops": [{"op": "lock_scene", "beat": "t2", "on": True}]}, cat, MK)
    mine, its = A.api_ops_preview(A.PreviewReq(ops=look)), A.api_ops_preview(A.PreviewReq(ops=look, ai=True))
    check("judged as an AI's turn, a new look over a fully locked scene would be skipped; as her own hand it would land",
          not mine["skipped"] and mine["changes"] and len(its["skipped"]) == 1 and "whole video" in its["skipped"][0] and not its["changes"],
          json.dumps([mine["skipped"], its["skipped"]]))

    print()
    print(f"{len(failures)} failed: {failures}" if failures else "all passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
