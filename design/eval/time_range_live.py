"""A stretch of time against a real model: does it answer the way the stand-ins assume?

tests/test_time_range.py plays the model's replies itself. This script sends
the same kind of request to the model that really answers the chat (OpenAI on
the course key, or Claude with --provider claude) and checks what comes back:

  schema       the provider accepts the answer schema with `stretch` in it
  speed        "slow this down" on 0:14-0:20 slows those seconds only
  partial      "cut this out" on part of one shot removes exactly that part
  multi        "make this black and white" over three shots changes the three pieces
  cross        a caption asked for over a stretch that crosses two scenes
  sound        "mute the sound here"
  words        "take the caption off here" removes that caption and no other
  control      the same kind of sentence with no stretch selected changes no stretch
  locked       a stretch inside a locked scene: nothing changes, and it says so
  stale        a stretch from another state of the edit is refused (no model call)
  undo         one Undo restores the board, Redo brings the change back

IT SPENDS MONEY. By default it only prints what it would send and what that
would cost (llm.estimate), and sends nothing. Nothing is sent without --spend,
and it stops once --cap dollars have been spent. The team rule stands: tell
the owner the cost and get her yes before running it with --spend.

    python design/eval/time_range_live.py                    # dry run: the plan and its price, nothing sent
    python design/eval/time_range_live.py --stand-in         # the harness itself, with played replies (free)
    python design/eval/time_range_live.py --spend --cap 0.50 # the real thing, on whoever answers the chat
    python design/eval/time_range_live.py --spend --provider claude

It needs no footage: the edit is the test fixture (13 shots of 12 s in four
scenes), so the model sees a realistic state text but no frame. A JSON record
is written to design/eval/time-range-live-<date>.json when --spend is given.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-range-live-")      # the AI switch lives here: never a real one
os.environ["VIBECUT_EXPORTS"] = os.path.join(os.environ["VIBECUT_CACHE"], "out")
os.environ.setdefault("VIBECUT_BED", "0")

from fastapi import HTTPException  # noqa: E402

from tests.test_board import CLIPS, PROPOSALS, session  # noqa: E402
from web.backend import app as A  # noqa: E402
from web.backend import board as bd  # noqa: E402
from web.backend import llm, oai  # noqa: E402
from web.backend import projects as pj  # noqa: E402
from web.backend import timeline as tl  # noqa: E402

MK = lambda d: PROPOSALS  # noqa: E731
H1, H2, M0 = "hotel0000001:1", "hotel0000001:2", "market000001:0"
results: list[dict] = []
spent = 0.0


def shown(board: dict) -> list[tuple]:
    return [(it["shot_id"], it["src_start"], it["src_end"], it.get("speed", 1.0)) for it in tl.layout(board)]


def fresh() -> tuple:
    s, cat = session()
    A.SESSION, A.CATALOG["cat"] = s, cat
    A.CLIPS.clear()
    A.CLIPS.update({c["id"]: c for c in CLIPS})
    A._make_proposals = MK
    A._session = lambda: {}
    A._save = lambda: None
    A.WORKFLOW.state = "story"
    A.PROJECT["p"] = pj.Project(id="range-live", name="Range, live")
    return s, cat


def rev() -> str:
    return A._version()["rev"]


# Each case: what is set up, what is said, the stretch, and what must be true after.
def cases() -> list[dict]:
    def setup_caps(s, cat):
        s.add({"kind": "direct", "text": "captions", "ops": [
            {"op": "add_overlay", "kind": "caption", "text": "so many stalls", "shot": M0},
            {"op": "add_overlay", "kind": "caption", "text": "dinner time", "shot": "dinner000001:0"}]}, cat, MK)

    def setup_lock(s, cat):
        s.add({"kind": "direct", "text": "lock", "ops": [{"op": "lock_scene", "beat": "t1", "on": True}]}, cat, MK)

    def slowed(b0, b1, t):
        slow = [x for x in shown(b1) if x[3] != 1.0]
        return (len(slow) == 1 and slow[0][:3] == (H1, 14.0, 20.0) and slow[0][3] < 1.0
                and sorted(x[:3] for x in shown(b1) if x[3] == 1.0) == sorted([x[:3] for x in shown(b0) if x[0] != H1] + [(H1, 12.0, 14.0), (H1, 20.0, 24.0)]),
                f"slowed: {slow}")

    def cut_out(b0, b1, t):
        total = tl.layout(b1)[-1]["seq_end"]
        return (abs(total - 150.0) < 0.05 and [x[:3] for x in shown(b1) if x[0] == H1] == [(H1, 12.0, 14.0), (H1, 20.0, 24.0)], f"total {total:.1f}s")

    def grey(b0, b1, t):
        got = [(it["shot_id"], it["src_start"], it["src_end"]) for it in tl.layout(b1) if (it.get("saturation") or 0) <= -0.9]
        return got == [(H1, 20.0, 24.0), (H2, 24.0, 36.0), (M0, 0.0, 4.0)], f"black and white: {got}"

    def captioned(b0, b1, t):
        new = [o for o in A.overlays.resolve(b1) if o["kind"] == "caption"]
        return (len(new) == 1 and abs(new[0]["start"] - 30.0) < 0.6 and abs(new[0]["end"] - 42.0) < 0.6 and "coffee" in new[0]["text"].lower()
                and shown(b1) == shown(b0), f"{[(o['text'], o['start'], o['end']) for o in new]}")

    def muted(b0, b1, t):
        got = [(it["shot_id"], it["src_start"], it["src_end"]) for it in tl.layout(b1) if it.get("mute") or it.get("gain") == 0]
        return got == [(H1, 14.0, 20.0)], f"silent: {got}"

    def caption_gone(b0, b1, t):
        left = [o["text"] for o in A.overlays.resolve(b1) if o["kind"] == "caption"]
        return left == ["dinner time"] and shown(b1) == shown(b0), f"captions left: {left}"

    def nothing_cut(b0, b1, t):
        return (len(shown(b1)) == len(shown(b0)) and all(x[3] == 1.0 for x in shown(b1)), f"{len(shown(b1))} shots, reply: {t.reply[:120]}")

    def held(b0, b1, t):
        return b1 == b0 and "locked" in t.reply.lower(), t.reply[:160]

    return [
        {"id": "speed", "say": "slow this down", "range": [14.0, 20.0], "want": slowed},
        {"id": "partial", "say": "cut this out", "range": [14.0, 20.0], "want": cut_out},
        {"id": "multi", "say": "make this black and white", "range": [20.0, 40.0], "want": grey},
        {"id": "cross", "say": "put the words 'coffee first' over this", "range": [30.0, 42.0], "want": captioned},
        {"id": "sound", "say": "mute the sound here", "range": [14.0, 20.0], "want": muted},
        {"id": "words", "say": "take the caption off here", "range": [36.0, 40.0], "setup": setup_caps, "want": caption_gone},
        {"id": "control", "say": "slow this down", "range": None, "want": nothing_cut},
        {"id": "locked", "say": "slow this down", "range": [14.0, 20.0], "setup": setup_lock, "want": held},
    ]


# What a model that reads the prompt as intended would answer: the harness is checked against these for free.
PLAYED = {"speed": {"speed": 0.5}, "partial": {"remove": True}, "multi": {"colour": "set", "saturation": -100},
          "cross": {"caption": "coffee first"}, "sound": {"sound": "mute"}, "words": {}, "control": {}, "locked": {"speed": 0.5}}


def played(case: dict, s) -> dict:
    ops = []
    if case["id"] == "words":
        oid = next(o["id"] for o in s.board["overlays"] if o["text"] == "so many stalls")
        fields = llm.SCHEMA["properties"]["ops"]["items"]["required"]
        ops = [{**{k: None for k in fields}, "op": "drop_overlay", "overlay": oid, "option": "unused", "amount": "unused"}]
    out = {"reply": "Done.", "question": None, "choices": [], "direction": None, "ops": ops,
           "stretch": {**llm.STRETCH_KEEP, **PLAYED[case["id"]]}}
    return llm._tidy({**out, "usage": {"model": "stand-in", "cost": 0.0}})     # read as a provider's answer is


def run(args) -> int:
    global spent
    who = args.provider
    if args.spend:
        if who == "openai":
            oai.switch(True)
        if llm.chat_provider() != who and not (who == "claude" and llm.available()):
            print(f"No {who} key is set (OPENAI_API_KEY / ANTHROPIC_API_KEY in the environment or web/.env). Nothing was sent.")
            return 2
    s, cat = fresh()
    todo = cases()
    # what one message costs: the prompt as it will be sent, and an answer of OUT_TOKENS, at each provider's list price
    tokens_in = int((llm.prompt_chars(cat, s, "") + 900) / llm.CHARS_PER_TOKEN)
    p_in, _cached, p_out = oai.PRICES[oai.MODEL]
    per = {"openai": [(tokens_in * p_in + o * p_out) / 1e6 for o in llm.OUT_TOKENS],
           "claude": [(tokens_in * llm.CLAUDE_PRICE_IN + o * llm.CLAUDE_PRICE_OUT) / 1e6 for o in llm.OUT_TOKENS]}
    lo, hi = per[who]
    if not args.spend and not args.stand_in:
        print(f"Dry run. {len(todo)} messages would be sent, each about {tokens_in} tokens in and {llm.OUT_TOKENS[0]} to {llm.OUT_TOKENS[1]} out.")
        print(f"  on the course key ({oai.MODEL}): ${per['openai'][0] * len(todo):.2f} to ${per['openai'][1] * len(todo):.2f} in all")
        print(f"  on Claude ({llm.MODEL}):        ${per['claude'][0] * len(todo):.2f} to ${per['claude'][1] * len(todo):.2f} in all")
        for c in todo:
            print(f"  {c['id']:8} “{c['say']}”" + (f" on {c['range'][0]:.0f}-{c['range'][1]:.0f} s" if c["range"] else " with no stretch selected"))
        print("Nothing was sent. Add --spend (and the owner's yes) to run it, or --stand-in to check the harness for free.")
        return 0

    real_ask = llm.ask
    for c in todo:
        s, cat = fresh()
        if c.get("setup"):
            c["setup"](s, cat)
        before = copy.deepcopy(s.board)
        if args.stand_in:
            llm.ask = lambda prepared, image=None, who_=None, c=c, s=s: played(c, s)
            llm.chat_provider = lambda: "claude"      # someone answers, and no price has to be shown first
        elif spent >= args.cap:
            results.append({"case": c["id"], "skipped": f"the cap of ${args.cap:.2f} was reached"})
            print(f"  SKIP  {c['id']}: the cap of ${args.cap:.2f} was reached")
            continue
        row = {"case": c["id"], "say": c["say"], "range": c["range"]}
        try:
            A.api_chat(A.ChatReq(message=c["say"], ai_ok=hi or 0.05, range=c["range"], version=rev() if c["range"] else None))
            t = s.turns[-1]
            ok, got = c["want"](before, s.board, t)
            row.update(ok=bool(ok), got=got, reply=t.reply, ops=[o.get("op") for o in t.ops], skipped=t.skipped, cost=t.cost)
            spent += float(t.cost or 0.0)
            if ok and c["id"] == "speed":
                s.toggle(t.id, cat, MK)
                undone = s.board == before
                s.toggle(t.id, cat, MK)
                row["undo"] = undone and any(x[3] != 1.0 for x in shown(s.board))
        except HTTPException as e:
            if e.status_code == 502:
                # the provider never answered (no credit, a rejected key, no connection): nothing was learnt
                # about the model, so this is not a failed case, and asking seven more times won't help
                down = str(e.detail)
                print(f"  STOP  {c['id']}: the model didn't answer: {down[:200]}")
                results.append({**row, "not_run": down[:200]})
                break
            row.update(ok=False, got=f"refused: {e.detail}")
        results.append(row)
        print(f"  {'PASS' if row.get('ok') else 'FAIL'}  {c['id']}: {row.get('got')}" + (f"  [{row['cost'] * 100:.1f}¢]" if row.get("cost") else ""))
        if "undo" in row:
            print(f"  {'PASS' if row['undo'] else 'FAIL'}  undo: one Undo restores the board, Redo brings the slowed stretch back")
    llm.ask = real_ask

    # stale version: refused before any model is asked (free either way)
    s, cat = fresh()
    try:
        A.api_chat(A.ChatReq(message="slow this down", ai_ok=0.05, range=[14.0, 20.0], version="another-state"))
        stale = False
    except HTTPException as e:
        stale = e.status_code == 409 and "changed since you selected" in e.detail
    results.append({"case": "stale", "ok": stale})
    print(f"  {'PASS' if stale else 'FAIL'}  stale: a stretch from another state of the edit is refused, nothing sent")
    # schema: at least one answer came back parsed, with `stretch` in it
    answered = [r for r in results if "reply" in r]       # a turn landed: the answer parsed in the schema
    down = next((r["not_run"] for r in results if r.get("not_run")), None)
    if answered or not down:
        print(f"  {'PASS' if answered else 'FAIL'}  schema: {len(answered)} answers came back in the schema" + (" (played, not a provider's)" if args.stand_in else ""))

    bad = [r["case"] for r in results if r.get("ok") is False or r.get("undo") is False]
    ran = [r for r in results if not r.get("not_run")]
    print()
    if down and not answered:
        print(f"{who} did not answer, so nothing about the model was checked ({len(todo)} cases not run). ${spent:.2f} spent. Reason: {down}")
        return 2
    print(f"{'Played replies' if args.stand_in else who}: {len(ran) - len(bad)} of {len(ran)} as expected"
          + (f", ${spent:.2f} spent" if args.spend else "") + (f"; not as expected: {bad}" if bad else ""))
    if args.spend:
        out = Path(__file__).parent / f"time-range-live-{time.strftime('%Y-%m-%d')}.json"
        out.write_text(json.dumps({"provider": who, "model": next((r.get("model") for r in results if r.get("model")), None),
                                   "spent": round(spent, 4), "results": results}, indent=2, default=str))
        print(f"Record: {out}")
    return 1 if bad else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--spend", action="store_true", help="really ask the model (costs money; get the owner's yes first)")
    ap.add_argument("--cap", type=float, default=0.50, help="stop asking once this many dollars are spent (default 0.50)")
    ap.add_argument("--provider", choices=["openai", "claude"], default="openai")
    ap.add_argument("--stand-in", action="store_true", help="check the harness with played replies; sends nothing")
    sys.exit(run(ap.parse_args()))
