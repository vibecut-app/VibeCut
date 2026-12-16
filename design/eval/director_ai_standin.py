"""Run the app with a stand-in for OpenAI, to walk the Director's AI path
and the AI editor's cut (editorial.py) through by hand without spending anything.

    VIBECUT_CACHE=/tmp/vcsubs/cache .venv/bin/python design/eval/director_ai_standin.py

The stand-in answers like a careful model would for the walk-through's
script: it calls an answer the highlight when it speaks of hours or of
being proud, picks a few of her own words, and asks one more thing once.
It is not a model and proves nothing about one: `tests/test_director_ai.py`
checks what the app does with good and bad answers; only a live run shows
what a real model says.
"""

from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.environ["OPENAI_API_KEY"] = "standin"      # only so the app sees "a key is set"; nothing is ever sent with it

import uvicorn  # noqa: E402

from web.backend import oai  # noqa: E402


def post(url, body, headers):
    name = body["response_format"]["json_schema"]["name"]
    first = body["messages"][-1]["content"]
    text = first[0]["text"] if isinstance(first, list) else str(first)
    if name == "edit_check":            # the look at the finished cut (selfcheck.py)
        out = {"summary": "It holds up.", "issues": [], "fixes": []}
    elif name == "editor_cut":
        # the AI editor (editorial.py): a cut read off the sheet it was sent -- real clip numbers and
        # seconds inside each clip, two moments from the first clip, and one shot past the end of the
        # last clip on purpose, so the walk shows what the check says about it
        sheet = [p_["text"] for p_ in body["messages"][-1]["content"] if p_["type"] == "text"]
        durs = {int(m.group(1)): float(m.group(2)) for t in sheet
                for m in [re.match(r"CLIP C(\d+) · .*? · ([\d.]+) s long", t)] if m}
        n = sorted(durs)

        def shot(c, a, b, why, caption="", sound="under"):
            return {"clip": c, "in": a, "out": min(b, durs[c]) if c in durs and b <= durs[c] + 1 else b, "why": why,
                    "sound": sound, "join": "auto", "caption": caption, "said": False}
        half = max(2, len(n) // 2)
        one = [shot(n[0], 1.3, 2.9, "it starts moving at 1 s")] + [shot(c, 1.0, 3.4, "the middle of it") for c in n[1:half]] \
            + [shot(n[0], 5.2, 6.0, "the same place, later")]
        two = [shot(c, 0.8, 2.6, "arriving") for c in n[half:]]
        if two:
            two[-1]["caption"] = "finally outside"
        two.append(shot(n[-1], durs[n[-1]] + 5.0, durs[n[-1]] + 7.0, "a moment that was never filmed"))
        out = {"video_title": "A day out", "music": "calm", "opening": "it opens on movement", "ending": "it stops on the last place",
               "removed": "a second look at the same view",
               "sequences": [{"name": "Morning", "idea": "getting going", "title": "", "subtitle": "", "clock": False, "shots": one},
                             {"name": "Out", "idea": "the rest of the day", "title": "Out", "subtitle": "heading out", "clock": True, "shots": two}]}
        return {"model": "stand-in (no model)", "usage": {"prompt_tokens": 30000, "completion_tokens": 4000},
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(out)}}]}
    elif name == "director_story":
        m = re.search(r'THEIR STORY: "(.*)"', text, re.S)
        told = m.group(1) if m else ""
        n = len(re.findall(r"^\d+\. ", text, re.M))
        last = re.search(r"([^.,;]*\b(best|favourite|highlight)\b[^.,;]*)", told, re.I)
        out = {"scenes": [{"scene": max(1, n - 1), "highlight": True, "leave_out": False, "quote": last.group(1).strip()}] if last else []}
    else:
        said = re.findall(r'THEY SAID: "(.*?)"', text, re.S)
        mine = " ".join(said)
        big = bool(re.search(r"\b(hours?|proud|whole day|everything)\b", mine, re.I))
        words = mine.split()
        k = next((i for i, w in enumerate(words) if re.fullmatch(r"(nine|\d+)", w, re.I)), None)
        line = " ".join(words[k:k + 2]) if k is not None and k + 1 < len(words) else ""
        may = "YOU MAY ASK ONE FOLLOW-UP" in text
        out = {"highlight": big, "leave_out": False, "ending": "none", "line": line.strip(".,!?"),
               "follow_up": "What were you getting ready for?" if may and big else ""}
    return {"model": "stand-in (no model)", "usage": {"prompt_tokens": 850, "completion_tokens": 400},
            "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(out)}}]}


oai._post = post
oai.switch(True)

if __name__ == "__main__":
    from web.backend import app as backend
    uvicorn.run(backend.app, host="127.0.0.1", port=int(os.environ.get("VIBECUT_PORT", 8765)), log_level="warning")
