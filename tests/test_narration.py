"""Her voice on the video, read as one thing: does every voice look the same whichever way it came in?

Three ways put the creator's voice on an edit: recorded over the video
(`add_voice`, kept under `sound.voice`), brought or spoken take by take
(`add_audio`, a strip with `role: voice`), and said to the Director and
approved (the same kind of strip). narration.assets reads them as one list.

Checked here, each against a control:

- one record per voice with its file, the seconds of the file it plays, its
  place in the edit and the scene under it; a sound that isn't her voice
  (a shot's own sound taken off) is not in the list;
- which way each came in: said by the op for new strips, told by where the
  file lives for ones saved before that;
- one way to change any of them: edit_audio / drop_audio by the record's id,
  Undo and Redo, whichever list holds it;
- private stays private: what was said to the Director is never on the
  board; approving copies the recording into the project's narration folder
  and the board names only the copy; forgetting an answer deletes the private
  recording and the copy unless the video is still playing it.

    python tests/test_narration.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":
    os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-narration-")
os.environ["VIBECUT_EXPORTS"] = os.path.join(os.environ["VIBECUT_CACHE"], "out")
os.environ.setdefault("VIBECUT_BED", "0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_board import PROPOSALS, session  # noqa: E402
from web.backend import board as bd  # noqa: E402
from web.backend import narration  # noqa: E402

TMP = Path(os.environ["VIBECUT_CACHE"]) / "fixtures"
failures: list[str] = []
MK = lambda d: PROPOSALS  # noqa: E731


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def wav(path: Path, dur: float) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f=220:d={dur}", "-ac", "1", "-ar", "16000", str(path)], check=True)
    return str(path)


def main() -> int:
    s, cat = session()       # 13 shots of 12 s: Morning 0-36, Market 36-84, Temple 84-120, Dinner 120-156
    proj = TMP / "project"
    brought = wav(TMP / "uploads" / "my narration.wav", 8.0)
    held = wav(proj / "voiceover" / "take-001-ab12cd.wav", 5.0)
    said = wav(proj / "director" / "said-64127a8b.wav", 4.0)

    print("three ways in, one list")
    s.add({"kind": "direct", "text": "voices", "ops": [
        {"op": "add_voice", "voice": "0123456789ab", "at": 40.0, "dur": 6.0},
        {"op": "add_audio", "path": brought, "dur": 8.0, "at": 0.0, "role": "voice", "source": "upload", "name": "Your voiceover"},
        {"op": "add_audio", "path": held, "start": 1.0, "end": 4.0, "dur": 3.0, "at": 90.0, "role": "voice", "source": "take", "name": "Your voice"},
        {"op": "extract_audio", "shot": "dinner000001:0"},
    ]}, cat, MK)
    a = narration.assets(s.board)
    check("three voices, in the order heard; the shot's own sound on a strip is not one of them",
          [x["kind"] for x in a] == ["upload", "recorded", "take"] and len(s.board["sound"]["strips"]) == 3, json.dumps([(x["kind"], x["at"]) for x in a]))
    check("each says the seconds of its file it plays and where it sits in the edit",
          [(x["src"], x["at"], x["end"]) for x in a] == [([0.0, 8.0], 0.0, 8.0), ([0.0, 6.0], 40.0, 46.0), ([1.0, 4.0], 90.0, 93.0)],
          json.dumps([(x["src"], x["at"], x["end"]) for x in a]))
    check("each names the scene under it", [x["scene"]["title"] for x in a] == ["Morning", "Market", "Temple"], str([x["scene"] for x in a]))
    check("each names its file, and all are approved (they are on the video)",
          a[0]["file"] == brought and a[2]["file"] == held and a[1]["file"].endswith("voice/0123456789ab.wav") and all(x["approved"] for x in a))
    check("which list holds it is a detail the record carries, not something to branch on", [x["lane"] for x in a] == ["strips", "voice", "strips"])

    print("which way it came in")
    old = {"path": said, "role": "voice"}
    check("a strip saved before `source` existed is told by where its file lives",
          narration.source_of(old) == "talk" and narration.source_of({"path": held}) == "take" and narration.source_of({"path": brought}) == "upload")
    check("control: what the op said wins over the folder", narration.source_of({"path": said, "source": "upload"}) == "upload")
    check("the board refuses a made-up source rather than keep it",
          "source" not in bd.applied(s.board, [{"op": "add_audio", "path": brought, "dur": 2.0, "at": 100.0, "role": "voice", "source": "elsewhere"}],
                                     cat, PROPOSALS)["sound"]["strips"][-1])

    print("one way to change any of them")
    ids = {x["kind"]: x["id"] for x in a}
    t = s.add({"kind": "direct", "text": "move both", "ops": [{"op": "edit_audio", "audio": ids["recorded"], "at": 125.0},
                                                             {"op": "edit_audio", "audio": ids["take"], "at": 10.0, "gain": 0.5}]}, cat, MK)
    b = {x["kind"]: x for x in narration.assets(s.board)}
    check("moved by the same op, by id: the recorded take is under Dinner now, the held one under Morning at half level",
          not t.skipped and b["recorded"]["at"] == 125.0 and b["recorded"]["scene"]["title"] == "Dinner"
          and b["take"]["at"] == 10.0 and b["take"]["scene"]["title"] == "Morning" and b["take"]["gain"] == 0.5, json.dumps(t.skipped))
    s.toggle(t.id, cat, MK)
    check("Undo puts both back", [(x["kind"], x["at"]) for x in narration.assets(s.board)] == [("upload", 0.0), ("recorded", 40.0), ("take", 90.0)])
    s.toggle(t.id, cat, MK)
    check("Redo moves both again", {x["kind"]: x["at"] for x in narration.assets(s.board)} == {"upload": 0.0, "recorded": 125.0, "take": 10.0})
    t = s.add({"kind": "direct", "text": "drop both", "ops": [{"op": "drop_audio", "audio": ids["recorded"]}, {"op": "drop_audio", "audio": ids["upload"]}]}, cat, MK)
    check("deleted by the same op", not t.skipped and [x["kind"] for x in narration.assets(s.board)] == ["take"])
    s.toggle(t.id, cat, MK)
    check("and Undo brings both back", len(narration.assets(s.board)) == 3)

    print("private stays private")
    state = {"facts": [{"id": "f1", "scene": "sc1", "audio": {"id": "64127a8b", "path": said, "seconds": 4.0, "use": False}},
                       {"id": "f2", "scene": "sc2", "audio": None}],
             "story": None, "audio": {"zz": {"id": "zz", "path": str(proj / "director" / "said-zz.wav"), "seconds": 2.0}}}
    p = narration.private(state)
    check("what she said to the Director is listed apart: the spoken answer, and one heard but not yet confirmed",
          [(x["fact"], x["approved"], x["confirmed"]) for x in p] == [("f1", False, True), (None, False, False)], json.dumps(p))
    check("none of it is on the video", not any(narration.PRIVATE_DIR in Path(x["file"]).parts for x in narration.assets(s.board)))
    state["facts"][0]["audio"]["use"] = True
    check("approving alone puts nothing on the video either", len(narration.assets(s.board)) == 3 and narration.private(state)[0]["approved"])
    mine = narration.keep(proj, said, "f1")
    check("placing it copies the recording into the project's narration folder",
          Path(mine).is_file() and Path(mine).parent == proj / "narration" and Path(mine).read_bytes() == Path(said).read_bytes(), mine)
    check("approved again: the same copy", narration.keep(proj, said, "f1") == mine)
    t = s.add({"kind": "direct", "text": "her voice", "ops": [{"op": "add_audio", "path": mine, "dur": 4.0, "at": 60.0, "role": "voice", "source": "talk"}]}, cat, MK)
    talk = next(x for x in narration.assets(s.board) if x["kind"] == "talk")
    check("on the video it is one more voice, and no path on the board leads into the private folder",
          talk["scene"]["title"] == "Market" and talk["file"] == mine and narration.PRIVATE_DIR not in json.dumps(s.board))
    # she forgets the answer while her voice is still on the video
    Path(said).unlink()
    state["facts"] = [f for f in state["facts"] if f["id"] != "f1"]
    kept = narration.sweep(proj, state["facts"], s.board)
    check("forgotten while it plays: the private recording is gone, the video's copy stays, and that is said",
          kept == [Path(mine).name] and Path(mine).is_file() and not Path(said).exists(), json.dumps(kept))
    s.add({"kind": "direct", "text": "anything", "ops": [{"op": "retitle_beat", "beat": "t3", "title": "Shrine"}]}, cat, MK)
    check("so the next edit doesn't lose her voice (the log replays against a file that is still there)",
          any(x["kind"] == "talk" for x in narration.assets(s.board)))
    s.toggle(t.id, cat, MK)
    kept = narration.sweep(proj, state["facts"], s.board)
    check("control, forgotten once it is off the video: the copy goes too", kept == [] and not Path(mine).exists())

    print()
    print(f"{len(failures)} failed: {failures}" if failures else "all passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
