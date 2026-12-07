"""The paid teacher's pilot asks fair questions, shows the right pictures,
keeps to its cap and reports plainly.

1. a stretch of a vlog is an edit of its own: its first shots, each tagged
   with where it came from, cut off where the video goes on;
2. a damaged copy's stills are the real cut's, moved with its shots (a
   repeated shot shows the picture it repeats);
3. the questions: one vlog per creator, long and short in turn, each kind
   of damage used about as often, the real cut as often A as B, answered
   ones skipped and counted;
4. what is sent: each cut's list and its sheets at high detail, nothing
   saying which cut is real;
5. the cap: a question is asked only when the most it could cost fits,
   earlier runs included; a lost answer counts at its most; two failures
   in a row stop the run; nothing is sent when the sheets can't be drawn;
6. a whole pilot against a stand-in model and a made-up video: stills from
   the middle of each shot, answers and costs written, the video deleted;
7. the report and the command line (no key, no yes: nothing is sent).

No network: the model is stood in for and the "download" is a video made
here with ffmpeg.

    python tests/test_taste_teacher.py
"""

from __future__ import annotations

import base64
import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-taste-teacher-")
os.environ.setdefault("VIBECUT_BED", "0")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from taste import model as tm  # noqa: E402
from taste import net  # noqa: E402
from taste import teacher as T  # noqa: E402
from web.backend import oai  # noqa: E402

failures: list[str] = []


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


DESCS = {d["id"]: d for d in tm._read_descriptions(tm.DESCRIPTIONS)}
ROWS = tm._csv_rows()


def _long_one() -> dict:
    return next(d for i, d in sorted(DESCS.items()) if d.get("group") == "long" and len(d["shots"]) > T.WINDOW + 5)


def _short_one() -> dict:
    return next(d for i, d in sorted(DESCS.items()) if d.get("group") == "short" and 8 <= len(d["shots"]) <= 20
                and not d.get("cutoff"))


def stretch() -> None:
    print("a stretch of a vlog")
    d = _long_one()
    w = T.window(d)
    check("the first WINDOW shots, each tagged with where it sits",
          len(w["shots"]) == T.WINDOW and [s["_src"] for s in w["shots"]] == list(range(T.WINDOW)))
    check("joins between them only, the length theirs",
          len(w["joins"]) == T.WINDOW - 1 and abs(w["duration"] - sum(s["d"] for s in w["shots"])) < 1e-3)
    end = w["shots"][-1]["t"] + w["shots"][-1]["d"]
    check("cut off where the video goes on, no fade out claimed", w["cutoff"] and not w["close"])
    check("words only inside it", all(x["t"] < end and x["t"] + x["d"] <= end + 1e-3 for x in w.get("words") or []))
    check("the vlog's own description is left as it was", "_src" not in d["shots"][0] and len(d["shots"]) > T.WINDOW)
    s = _short_one()
    ws = T.window(s)
    check("a short vlog is whole, its ending its own", len(ws["shots"]) == len(s["shots"]) and not ws.get("cutoff"))
    check("…so its ending can be damaged", T.damage(ws, "stretch_ending") is not None and T.damage(w, "stretch_ending") is None)


def pictures() -> None:
    print("the damaged cut's pictures")
    w = T.window(_long_one())
    stills = [f"still-{k}" for k in range(len(w["shots"]))]
    sh = T.damage(w, "shuffle_all")
    check("shuffled: each shot keeps its own still",
          T.moved(sh, stills) == [f"still-{s['_src']}" for s in sh["shots"]] and T.moved(sh, stills) != stills)
    rp = T.damage(w, "repeat_shot")
    diff = [k for k, (a, b) in enumerate(zip(T.moved(rp, stills), stills)) if a != b]
    check("a repeated shot shows the picture it repeats (one tile changed, to an earlier shot's)",
          len(diff) == 1 and int(T.moved(rp, stills)[diff[0]].split("-")[1]) < diff[0], f"{diff}")
    vec = np.arange(len(w["shots"]))[:, None].astype(float) * np.ones((1, 3))
    rows = net.eye_rows(rp, vec)
    check("…and the network's eye sees the same picture there", rows is not None and rows[diff[0], 0] < diff[0])
    ev = T.damage(w, "even_rhythm")
    check("lengths changed, pictures in place", T.moved(ev, stills) == stills)
    s = next((T.window(d) for d in DESCS.values() if T.damage(T.window(d), "long_talk") is not None), None)
    lt = T.damage(s, "long_talk") if s else None
    check("talk left running: fewer tiles, each a real shot's",
          lt is not None and len(lt["shots"]) < len(s["shots"]) and all(isinstance(x["_src"], int) for x in lt["shots"]))


def questions() -> None:
    print("which questions")
    qs = T.plan(list(DESCS.values()), ROWS, 50, 0, done={})
    rows = {r["id"]: r for r in ROWS}
    check("50 questions", len(qs) == 50)
    vids = {q["id"] for q in qs}
    who = [rows[v]["creator"].casefold() for v in vids]
    check("one vlog per creator, each a pro's (verdict good, a link)",
          len(who) == len(set(who)) and all(rows[v]["verdict"] in ("good", "sarah") and rows[v]["url_or_file"].startswith("http")
                                            for v in vids))
    check("at most PER_VIDEO a vlog, each a different damage",
          all(sum(1 for q in qs if q["id"] == v) <= T.PER_VIDEO for v in vids)
          and len({q["pair"] for q in qs}) == len(qs))
    groups = [q["group"] for q in qs]
    check("long and short in turn", abs(groups.count("long") - groups.count("short")) <= T.PER_VIDEO, f"{groups.count('long')} / {groups.count('short')}")
    kinds = [q["kind"] for q in qs]
    common = [kinds.count(k) for k in T.KINDS if kinds.count(k)]
    check("every kind of damage asked, the common ones about equally", len(common) == len(T.KINDS) and max(common) - min(common) <= 3,
          f"{dict((k, kinds.count(k)) for k in T.KINDS)}")
    sides = [q["real"] for q in qs]
    check("the real cut is A about as often as B", 18 <= sides.count("A") <= 32, f"A {sides.count('A')}")
    check("only damage the pictures and list can show", set(kinds) <= set(T.KINDS)
          and not {"words_top", "words_caps", "music_off", "add_music", "words_none"} & set(kinds))
    again = T.plan(list(DESCS.values()), ROWS, 50, 0, done={})
    check("the same plan every time", [q["pair"] for q in again] == [q["pair"] for q in qs])
    done = {q["pair"]: {"pair": q["pair"], "kind": q["kind"]} for q in qs[:12]}
    rest = T.plan(list(DESCS.values()), ROWS, 50, 0, done=done)
    check("answered questions are skipped and count toward the 50",
          len(rest) == 38 and not {q["pair"] for q in rest} & set(done), f"{len(rest)}")


def _stand_in(pick="A", prompt=9000, out=1200, fail=None, seen=None):
    def post(url, body, headers):
        if seen is not None:
            seen.append(body)
        if fail:
            raise fail
        content = {"better": pick if not callable(pick) else pick(body), "sure": "high",
                   "differs": ["order", "colour"], "why": " ".join(["word"] * 50)}
        return {"model": "gpt-6.1-sol", "usage": {"prompt_tokens": prompt, "completion_tokens": out},
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(content)}}]}
    return post


def _jpegs(n: int, folder: Path, colours=None) -> list[str]:
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for k in range(n):
        c = colours[k] if colours else ((k * 37) % 255, (k * 91) % 255, (k * 53) % 255)
        p = folder / f"{k:04d}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x{c[0]:02x}{c[1]:02x}{c[2]:02x}:s=96x54",
                        "-frames:v", "1", str(p)], check=True)
        out.append(str(p))
    return out


def sent() -> None:
    print("what is sent")
    os.environ["OPENAI_API_KEY"] = "sk-test-not-a-key"
    w = T.window(_long_one())
    bad = T.damage(w, "shuffle_all")
    stills = _jpegs(len(w["shots"]), Path(tempfile.mkdtemp()) / "s")
    seen: list = []
    ans, usage = T.ask(w, bad, "B", stills, post=_stand_in("B", seen=seen))
    body = seen[0]
    content = body["messages"][1]["content"]
    texts = [c["text"] for c in content if c["type"] == "text"]
    imgs = [c for c in content if c["type"] == "image_url"]
    check("cut A's list then its sheets, then cut B's", texts[1].startswith("Cut A: ") and texts[2].startswith("Cut B: ")
          and [c["type"] for c in content][:2] == ["text", "text"])
    check("two sheets a cut at high detail (32 shots)", len(imgs) == 4 and all(c["image_url"]["detail"] == "high" for c in imgs))
    heads = [line for t in texts for line in t.splitlines() if not line.startswith("#")]   # shot lines carry Vision's labels
    words = (T.SYSTEM + " ".join(heads)).lower()
    check("nothing says which cut is the real one",
          not any(x in words for x in ("damag", "broken", "original", "pro's", "real cut", "computer")))
    check("cut B's list is the real one's (B was real), A's the shuffled",
          texts[2].split("\n")[-1] == T._listing(w, "B").split("\n")[-1] and texts[1] != T._listing(w, "A"))
    check("the answer: a choice, its why cut to 30 words, unknown areas dropped",
          ans["better"] == "B" and len(ans["why"].split()) == T.WHY_WORDS and ans["differs"] == ["order"])
    check("its cost read from the reply", abs(usage["cost"] - (9000 * 2 + 1200 * 10) / 1e6) < 1e-6, f"{usage['cost']}")
    check("the answer must be a JSON choice (strict schema)", body["response_format"]["json_schema"]["strict"]
          and body["max_completion_tokens"] == T.ANSWER_MAX)


def cap() -> None:
    print("the cap")
    os.environ["OPENAI_API_KEY"] = "sk-test-not-a-key"
    tmp = Path(tempfile.mkdtemp())
    w = T.window(_long_one())
    stills = _jpegs(len(w["shots"]), tmp / "s")
    qs = [{"pair": f"{w['id']}:{k}", "id": w["id"], "group": "long", "kind": k, "real": "A"}
          for k in ("shuffle_all", "even_rhythm", "swap_neighbours")]
    most = T.worst(len(w["shots"]), len(w["shots"]))
    seen: list = []
    run = T.Run(most + 0.01, post=_stand_in(seen=seen), log=lambda s: None, answers=tmp / "a.jsonl", ledger=tmp / "l.jsonl")
    got = [run.one(q, w, T.damage(w, q["kind"]), stills) for q in qs]
    check("asked while the most it could cost fits, then stopped", len(seen) == 1 and got[0] and got[1] is None
          and run.stopped, f"{len(seen)} sent, {run.stopped}")
    check("the ledger holds what it cost", abs(T.spent_so_far(tmp / "l.jsonl") - 0.03) < 1e-6, f"{T.spent_so_far(tmp / 'l.jsonl')}")
    run2 = T.Run(most + 0.01, post=_stand_in(seen=seen), log=lambda s: None, answers=tmp / "a.jsonl", ledger=tmp / "l.jsonl")
    check("a second run counts the first run's spending", run2.spent == 0.03 and run2.one(qs[1], w, T.damage(w, "even_rhythm"), stills) is None
          and len(seen) == 1)
    tmp2 = Path(tempfile.mkdtemp())
    run3 = T.Run(5.0, post=_stand_in(fail=ConnectionResetError("gone")), log=lambda s: None,
                 answers=tmp2 / "a.jsonl", ledger=tmp2 / "l.jsonl")
    for q in qs:
        run3.one(q, w, T.damage(w, q["kind"]), stills)
    check("an answer lost on the way counts at its most; two in a row stop the run",
          abs(T.spent_so_far(tmp2 / "l.jsonl") - 2 * most) < 1e-6 and run3.stopped and run3.fails == 2)
    err = oai.OAIError("OpenAI rejected the key in web/.env")
    tmp3 = Path(tempfile.mkdtemp())
    run4 = T.Run(5.0, post=_stand_in(fail=err), log=lambda s: None, answers=tmp3 / "a.jsonl", ledger=tmp3 / "l.jsonl")
    run4.one(qs[0], w, T.damage(w, "shuffle_all"), stills)
    check("a refused key is counted at its most too (it may have been sent)", run4.spent == most and run4.fails == 1)
    seen5: list = []
    run5 = T.Run(5.0, post=_stand_in(seen=seen5), log=lambda s: None, answers=tmp3 / "a5.jsonl", ledger=tmp3 / "l5.jsonl")
    run5.one(qs[0], w, T.damage(w, "shuffle_all"), [None] * len(w["shots"]))
    check("no pictures: nothing sent, nothing spent", not seen5 and run5.spent == 0 and T.spent_so_far(tmp3 / "l5.jsonl") == 0)


def _video(desc: dict, path: Path, colours: list) -> None:
    """A made-up 'download': each shot of the stretch one flat colour, 10 fps."""
    fps, w, h = 10, 64, 112
    end = desc["shots"][-1]["t"] + desc["shots"][-1]["d"]
    frames = []
    for i in range(int(np.ceil(end * fps)) + 2):
        t = (i + 0.5) / fps
        k = next((k for k, s in enumerate(desc["shots"]) if s["t"] <= t < s["t"] + s["d"]), len(desc["shots"]) - 1)
        frames.append(np.full((h, w, 3), colours[k], np.uint8))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
                    "-i", "-", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-g", "1", str(path)],
                   input=np.stack(frames).tobytes(), check=True)


def whole() -> None:
    print("a whole pilot, stood in for")
    os.environ["OPENAI_API_KEY"] = "sk-test-not-a-key"
    tmp = Path(tempfile.mkdtemp())
    s = _short_one()
    w = T.window(s)
    rng = np.random.default_rng(3)
    colours = [tuple(int(x) for x in rng.integers(30, 225, 3)) for _ in w["shots"]]
    places: list[Path] = []

    def fetch(row, folder):
        places.append(folder)
        p = folder / "v.mp4"
        _video(w, p, colours)
        return str(p)

    stills = T.stills_of(str(fetch(None, Path(tempfile.mkdtemp()))), w, tmp / "probe")
    means = []
    for p in stills:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-vf", "scale=8:8", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True).stdout
        means.append(np.frombuffer(raw, np.uint8).reshape(-1, 3).mean(0))
    err = max(float(np.abs(m - np.array(c)).max()) for m, c in zip(means, colours))
    check("one still from the middle of every shot", all(stills) and err < 20, f"worst colour off by {err:.0f}")
    row = {"id": s["id"], "group": s["group"], "url_or_file": "https://example.invalid/v", "creator": "x"}
    kinds = T.kinds_for(w)[:4]
    qs = [{"pair": f"{s['id']}:{k}", "id": s["id"], "group": s["group"], "kind": k, "real": "AB"[i % 2], "row": row}
          for i, k in enumerate(kinds)]
    seen: list = []
    run = T.Run(5.0, post=_stand_in("A", seen=seen), log=lambda s: None, answers=tmp / "a.jsonl", ledger=tmp / "l.jsonl")
    got = T.pilot(qs, {s["id"]: s}, run, fetch=fetch, log=lambda s: None)
    check("every question asked, one download for the vlog", len(got) == len(qs) == len(seen) and len(places) == 2)
    check("the download and its stills are deleted", not places[-1].exists())
    ans = T.read_answers(tmp / "a.jsonl")
    check("each answer kept with its damage, side and cost, nothing of the video",
          len(ans) == len(qs) and all(set(a) >= {"pair", "kind", "area", "real", "better", "right", "cost"} for a in ans)
          and not any(isinstance(v, str) and v.endswith(".jpg") for a in ans for v in a.values()))
    check("right when it picked the side the real cut was on", [a["right"] for a in ans] == [q["real"] == "A" for q in qs])
    img = next(c for c in seen[0]["messages"][1]["content"] if c["type"] == "image_url")
    jpg = base64.b64decode(img["image_url"]["url"].split(",", 1)[1])
    check("the sheets sent are pictures", jpg[:2] == b"\xff\xd8")
    text = T.report(ans)
    check("the report says how often it picked the real cut, by damage and by side",
          f"in {sum(a['right'] for a in ans)} of {len(ans)}" in text and "Real cut shown as A" in text and "By what was damaged" in text,
          text.splitlines()[0])
    fails = [0]

    def gone(row, folder):
        fails[0] += 1
        raise RuntimeError("private video")

    seen2: list = []
    run2 = T.Run(5.0, post=_stand_in(seen=seen2), log=lambda s: None, answers=tmp / "b.jsonl", ledger=tmp / "lb.jsonl")
    check("a vlog that can't be fetched: its questions wait, nothing sent",
          T.pilot(qs, {s["id"]: s}, run2, fetch=gone, log=lambda s: None) == [] and not seen2 and fails[0] == 1)


def command_line() -> None:
    print("the command line")
    tmp = Path(tempfile.mkdtemp())
    keep_env, keep_key = oai.ENV_FILE, os.environ.pop("OPENAI_API_KEY", None)
    keep_answers, keep_ledger, keep_stdin = T.ANSWERS, T.LEDGER, sys.stdin
    T.ANSWERS, T.LEDGER = tmp / "a.jsonl", tmp / "l.jsonl"
    sys.stdin = io.StringIO("yes\n")      # not a terminal, whatever it says
    try:
        (tmp / ".env").write_text("OTHER=1\n")
        out = io.StringIO()
        with redirect_stdout(out):
            code = T.main(["pilot", "--env", str(tmp / ".env")])
        check("no key in the named file: it says so and sends nothing",
              code == 1 and "No OPENAI_API_KEY" in out.getvalue() and not T.LEDGER.exists(), out.getvalue().splitlines()[-1])
        check("the price is said first", "about $" in out.getvalue() and "Stops by itself at $3.00" in out.getvalue())
        (tmp / ".env").write_text("OPENAI_API_KEY=sk-test-not-a-key\n")
        out = io.StringIO()
        with redirect_stdout(out):
            code = T.main(["pilot", "--env", str(tmp / ".env")])
        check("not in a terminal and no --yes: nothing sent", code == 1 and "Nothing was sent" in out.getvalue()
              and not T.LEDGER.exists())
        out = io.StringIO()
        with redirect_stdout(out):
            code = T.main(["pilot", "--dry"])
        check("--dry prices every question and sends nothing", code == 0 and out.getvalue().count("at most $") == 50
              and not T.LEDGER.exists())
    finally:
        oai.ENV_FILE = keep_env
        T.ANSWERS, T.LEDGER, sys.stdin = keep_answers, keep_ledger, keep_stdin
        if keep_key:
            os.environ["OPENAI_API_KEY"] = keep_key


def main() -> int:
    stretch()
    pictures()
    questions()
    sent()
    cap()
    whole()
    command_line()
    print()
    if failures:
        print(f"{len(failures)} FAILED: " + "; ".join(failures))
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
