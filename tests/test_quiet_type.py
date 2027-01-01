"""The default typography stays quiet, whatever writes the words.

sarah, 2026-12-31: one plain style for every video; spaced capitals, serif,
script, bold titles, boxes and moving words only when picked by hand, and no
line the footage doesn't support. This holds the backend to it, so a new
feature can't bring the old defaults back (the drawing itself is held by
web/frontend/src/typographyDefaults.test.ts).

    python tests/test_quiet_type.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("VIBECUT_CACHE", tempfile.mkdtemp(prefix="vibecut-quiet-"))
os.environ.setdefault("VIBECUT_BED", "0")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from web.backend import cutplan, daylog, editorial, llm, overlays as ov, pitch, story  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


def board() -> dict:
    return {"beats": [{"id": "b1", "title": "x", "shots": [{"id": "c:0", "start": 0, "end": 6}]}], "overlays": []}


def main() -> int:
    print("every kind of text starts the same way")
    words = {k: v for k, v in ov.KINDS.items() if k != "chapters"}
    check("one size", {v["size"] for v in words.values()} == {"M"}, str({k: v["size"] for k, v in words.items()}))
    check("they only fade", {v["anim"] for v in ov.KINDS.values()} == {"fade"})
    check("on the left, low (a date keeps its corner)", {v["pos"] for k, v in words.items() if k != "date"} == {"bottom-left"})
    st = ov.style_of(None)
    check("no template, entrance, box or edge, white", not any(st.get(k) for k in ("template", "enter", "outline", "backdrop", "thick"))
          and st["backing"] == "shadow" and st["color"] == "#ffffff", str(st))

    print("a decorative title is only ever picked")
    for look in ("spaced", "script", "serif", "bold"):
        b = board()
        ov.add(b, {"op": "add_overlay", "kind": "heading", "text": "hi", "beat": "b1", "look": look}, lambda: "a")
        ov.add(b, {"op": "add_overlay", "kind": "heading", "text": "hi", "beat": "b1", "look": look, "picked": True}, lambda: "b")
        check(f"{look}: plain unless picked", [o["look"] for o in b["overlays"]] == ["plain", look])
    # an edit made before the quiet default: Make put the title on spaced, then she picked another design
    b = board()
    ov.add(b, {"op": "add_overlay", "kind": "heading", "text": "hi", "beat": "b1", "look": "spaced"}, lambda: "a")
    ov.edit(b, {"op": "edit_overlay", "overlay": "a", "look": "serif", "lines": {"sub": {"typeface": "montserrat-light"}}})
    check("a design and a font she picked in an older edit are kept", b["overlays"][0]["look"] == "serif"
          and b["overlays"][0]["lines"]["sub"]["typeface"] == "montserrat-light", str(b["overlays"]))
    check("the story writer sets titles plain", story.HEADING_LOOK == "plain")

    print("a look is the picture, never the lettering")
    for p in sorted((ROOT / "web/backend/looks").glob("*.json")):
        r = json.loads(p.read_text())
        check(f"{p.stem}", "type" not in r and set(r["motion"]) <= {"beat_lock"}
              and ov.style_of({"look": r["id"]})["font"] == st["font"] and ov.style_of({"look": r["id"]})["color"] == st["color"])

    print("nothing is made up")
    check("a guessed description is no title", pitch.is_guess("A day in my life") and not pitch.is_guess("three days in lisbon with my sister"))
    check("nothing recognised: nothing said", daylog.phrases({}) == [] and daylog.phrase({"wall": 0.9}) is None)
    said = " ".join(p for _, p in daylog.PHRASES).lower()
    check("no travel-brochure phrases", not any(w in said for w in ("sightseeing", "city views", "adventure", "wander", "vibes", "views")), said[:80])
    for name, text in {"story": story.SYSTEM + story.VOICE, "editor": editorial.CONTRACT, "cut plan": cutplan.SYSTEM,
                       "chat": llm.SYSTEM, "day lines": llm.DAY_SYSTEM}.items():
        low = text.lower()
        check(f"{name}: the model is told never to invent", "invent" in low or "make up" in low or "made up" in low or "did not give you" in low)
        check(f"{name}: …and not offered the old look as the default", "thin white" not in low and "spaced capitals by default" not in low)

    print(f"\n{len(failures)} failed: {failures}" if failures else "\nall passed")
    return 1 if failures else 0


def test_quiet_type() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
