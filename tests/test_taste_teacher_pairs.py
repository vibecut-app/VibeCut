"""The paid teacher's full run asks fair questions about two real vlogs,
keeps only what it says twice, stays under its cap and feeds the network.

1. which pairs: two vlogs of one kind, never a vlog against itself or a
   pair twice, each asked both ways, long and short in turn, the kinds in
   turn, a pro against a weaker vlog expecting the pro, no vlog in more
   than its share; the half run is the full run's first half; answered
   questions are skipped and count;
2. what is sent: each cut's list and sheets, nothing naming a vlog, a
   creator or how popular it is;
3. lessons: only a pair whose two answers pick the same vlog, both sure;
4. a whole run against a stand-in model and made-up videos: each vlog
   fetched once and the video deleted at once, the stills deleted at the
   end, the questions asked a few at a time, a rate limit waited out for
   free, the cap never passed with several questions out;
5. the network: the lessons become pairs of the stretches the teacher saw,
   and `compare` runs the round with and without them;
6. the price is read from what questions really cost; the command line
   sends nothing without a key and a yes;
7. the half-price lane (--flex): asked for on every question, priced at
   half by the lane the reply names, a busy model waited out longer and
   for free, the pilot's real cost halved in the price.

No network: the model is stood in for and the "download" is a video made
here with ffmpeg.

    python tests/test_taste_teacher_pairs.py
"""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

os.environ["VIBECUT_CACHE"] = tempfile.mkdtemp(prefix="vibecut-taste-pairs-")
os.environ.setdefault("VIBECUT_BED", "0")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from taste import model as tm  # noqa: E402
from taste import net  # noqa: E402
from taste import teacher as T  # noqa: E402
from taste import teacher_pairs as P  # noqa: E402
from web.backend import oai  # noqa: E402

failures: list[str] = []
LOG = lambda s: None   # print, to follow a run


def check(name: str, cond: bool, got: str = "") -> None:
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{': ' + got if got else ''}")
    if not cond:
        failures.append(name)


DESCS, ROWS = P._load()


def _with_weaker() -> list[dict]:
    """The sheet plus two weaker vlogs: one creator's own weakest, one small
    account (made from existing descriptions; only the rows change)."""
    rows = [dict(r) for r in ROWS]
    pros = [r for r in rows if r["id"] in DESCS and r.get("verdict") == "good" and r.get("group") == "long"
            and str(r.get("url_or_file") or "").startswith("http")]
    by_creator = Counter(r["creator"] for r in pros)
    two = next(r for r in pros if by_creator[r["creator"]] >= 2)
    two["verdict"] = "ordinary"
    small = next(r for r in pros if r["creator"] != two["creator"] and by_creator[r["creator"]] == 1)
    small["verdict"] = "small"
    return rows, two, small


def which() -> None:
    print("which pairs")
    qs = P.plan(DESCS, ROWS, 200, 0, done={})
    rows = {r["id"]: r for r in ROWS}
    check("200 pairs", len(qs) == 200)
    check("two vlogs of one kind, never one against itself",
          all(len(set(q["ids"])) == 2 and {rows[v]["group"] for v in q["ids"]} == {q["group"]} for q in qs))
    check("never the same pair twice", len({q["pair"] for q in qs}) == len(qs))
    check("each asked both ways", all(sorted(q["asks"]) == sorted([tuple(q["ids"]), tuple(q["ids"][::-1])]) for q in qs))
    firsts = Counter(q["asks"][0][0] == min(q["ids"]) for q in qs)
    check("which way comes first is drawn at random", 70 <= firsts[True] <= 130, f"{firsts}")
    g = [q["group"] for q in qs]
    check("long and short in turn", abs(g.count("long") - g.count("short")) <= 2, f"{Counter(g)}")
    kinds = Counter(q["kind"] for q in qs)
    who = {r["id"]: r["creator"].casefold() for r in ROWS}
    check("pros of one creator and of two, each labelled so",
          kinds["creator"] > 0 and kinds["across"] > 0
          and all((who[q["ids"][0]] == who[q["ids"][1]]) == (q["kind"] == "creator") for q in qs), f"{dict(kinds)}")
    full = P.plan(DESCS, ROWS, P.FULL, 0, done={})
    uses = Counter(v for q in full for v in q["ids"])
    n = sum(len(v) for v in P.candidates(DESCS, ROWS).values())
    check("no vlog in more than its share of a full run", max(uses.values()) <= P.max_uses(n),
          f"{min(uses.values())}-{max(uses.values())} of {P.max_uses(n)}")
    check("the half run is the full run's first half",
          [q["pair"] for q in P.plan(DESCS, ROWS, 500, 0, done={})] == [q["pair"] for q in full[:500]])
    check("the same plan every time", [q["pair"] for q in P.plan(DESCS, ROWS, 200, 0, done={})] == [q["pair"] for q in qs])
    done = {f"{q['pair']}:{q['asks'][0][0]}": {} for q in qs[:20]}
    done.update({f"{q['pair']}:{q['asks'][1][0]}": {} for q in qs[:10]})
    rest = P.plan(DESCS, ROWS, 200, 0, done=done)
    check("answered questions skipped, answered pairs counted",
          len(rest) == 190 and all(len(q["asks"]) == 1 for q in rest[:10]) and rest[0]["pair"] == qs[10]["pair"],
          f"{len(rest)}")
    rows2, ordinary, small = _with_weaker()
    qs2 = P.plan(DESCS, rows2, 300, 0, done={})
    below = [q for q in qs2 if q["kind"] == "below"]
    check("a pro against a weaker vlog: the pro is the expected pick",
          below and all(q["expect"] in q["ids"] and rows[q["expect"]]["verdict"] == "good"
                        and ({ordinary["id"], small["id"]} & set(q["ids"])) for q in below), f"{len(below)} pairs")
    mine = [q for q in below if ordinary["id"] in q["ids"]]
    check("a creator's weakest only against their own vlogs",
          mine and all(who[q["expect"]] == ordinary["creator"].casefold() for q in mine))
    check("only rated vlogs with a link, never one VibeCut made",
          all(rows2_by[v]["verdict"] in P.STAGES and rows2_by[v]["url_or_file"].startswith("http")
              for q in qs2 for v in q["ids"]) if (rows2_by := {r["id"]: r for r in rows2}) else False)


def _stand_in(pick="A", sure="high", prompt=9000, out=1200, seen=None, delay=0.0, first_fail=None):
    state = {"n": 0}
    lock = threading.Lock()

    def post(url, body, headers):
        with lock:
            state["n"] += 1
            k = state["n"]
            if seen is not None:
                seen.append(body)
        if first_fail is not None and k == 1:
            raise first_fail
        if delay:
            time.sleep(delay)
        p = pick(body) if callable(pick) else pick
        content = {"better": p, "sure": sure(body) if callable(sure) else sure,
                   "decided": ["order", "colour"], "why": " ".join(["word"] * 50)}
        return {"model": "gpt-6.1-sol", "usage": {"prompt_tokens": prompt, "completion_tokens": out},
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(content)}}]}
    return post


def _jpegs(n: int, folder: Path, seed: int = 0) -> list[str]:
    folder.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    out = []
    for k in range(n):
        c = rng.integers(40, 220, 3)
        p = folder / f"{k:04d}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x{c[0]:02x}{c[1]:02x}{c[2]:02x}:s=96x54",
                        "-frames:v", "1", str(p)], check=True)
        out.append(str(p))
    return out


def sent() -> None:
    print("what is sent")
    os.environ["OPENAI_API_KEY"] = "sk-test-not-a-key"
    q = P.plan(DESCS, ROWS, 1, 0, done={})[0]
    x, y = q["ids"]
    a, b = T.window(DESCS[x]), T.window(DESCS[y])
    tmp = Path(tempfile.mkdtemp())
    seen: list = []
    ans, usage = P.ask(a, b, _jpegs(len(a["shots"]), tmp / "a"), _jpegs(len(b["shots"]), tmp / "b", 1),
                       post=_stand_in("B", seen=seen))
    body = seen[0]
    content = body["messages"][1]["content"]
    texts = [c["text"] for c in content if c["type"] == "text"]
    check("cut A's list then its sheets, then cut B's", texts[1].startswith("Cut A: ") and texts[2].startswith("Cut B: ")
          and content[1]["type"] == "text" and content[2]["type"] == "image_url")
    check("A is the first vlog's stretch, B the second's",
          texts[1].split("\n")[-1] == T._listing(a, "A").split("\n")[-1] and texts[2] == T._listing(b, "B"))
    heads = [line for t in texts for line in t.splitlines() if not line.startswith("#")]
    words = (P.SYSTEM + " ".join(heads)).lower()
    named = [r for r in ROWS if r["id"] in (x, y)]
    check("nothing names the vlogs, their creators or titles",
          not any(str(v).lower() in words for r in named for v in (r["id"], r["creator"], r["title"]) if v and len(str(v)) > 3))
    check("nothing about how popular or how rated they are",
          not re.search(r"\b(likes?|liked|views?|pros?|pro's|popular|small account|ordinary|weak\w*|damag\w*|real cut)\b", words),
          str(re.findall(r"\b(likes?|liked|views?|pros?|pro's|popular|small account|ordinary|weak\w*|damag\w*|real cut)\b", words)))
    check("the answer: a choice, its why cut to 30 words, unknown areas dropped",
          ans["better"] == "B" and len(ans["why"].split()) == T.WHY_WORDS and ans["decided"] == ["order"])
    check("strict schema, the pilot's allowance", body["response_format"]["json_schema"]["strict"]
          and body["max_completion_tokens"] == T.ANSWER_MAX and set(P.SCHEMA["required"]) == {"better", "sure", "decided", "why"})


def lessons() -> None:
    print("lessons")
    def two(pid, kind, p1, s1, p2, s2):
        x, y = pid.split("|")
        return [{"pair": pid, "group": "long", "kind": kind, "a": x, "b": y, "pick": p1, "sure": s1, "better": "A"},
                {"pair": pid, "group": "long", "kind": kind, "a": y, "b": x, "pick": p2, "sure": s2, "better": "B"}]
    ans = (two("a|b", "across", "a", "high", "a", "high") + two("c|d", "across", "c", "high", "d", "high")
           + two("e|f", "across", "e", "high", "e", "medium") + two("g|h", "across", "same", "high", "same", "high")
           + two("i|j", "creator", "j", "high", "j", "high") + two("k|l", "across", "k", "high", "k", "high")[:1])
    labs = P.labels(ans)
    check("kept: the same vlog both ways, sure both times", [(l["better"], l["worse"]) for l in labs] == [("a", "b"), ("j", "i")],
          f"{labs}")
    check("left out: the two answers disagree, one not sure, can't tell, asked one way only", len(labs) == 2)
    text = P.report([dict(r, cost=0.02, model="m", decided=[], expect=None) for r in ans])
    check("the report says how often it agreed with itself and what was kept",
          "Asked both ways: 5 pairs" in text and "same vlog both times in 3" in text and "kept 2" in text, text.splitlines()[1])


def _video(desc: dict, path: Path, seed: int) -> None:
    """A made-up 'download': each shot of the stretch one flat colour, 5 fps."""
    fps, w, h = 5, 64, 36
    rng = np.random.default_rng(seed)
    colours = [rng.integers(40, 220, 3) for _ in desc["shots"]]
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
    print("a whole run, stood in for")
    os.environ["OPENAI_API_KEY"] = "sk-test-not-a-key"
    short = [q for q in P.plan(DESCS, ROWS, 40, 0, done={}) if q["group"] == "short"][:5]
    ids = sorted({v for q in short for v in q["ids"]})
    fetched: list[tuple[str, Path]] = []
    gone_after: list[bool] = []

    def fetch(row, folder):
        folder.mkdir(parents=True, exist_ok=True)
        if fetched:
            gone_after.append(not fetched[-1][1].exists())     # the last video went before this one came
        p = folder / "v.mp4"
        _video(T.window(DESCS[row["id"]]), p, len(fetched))
        fetched.append((row["id"], folder))
        return str(p)

    tmp = Path(tempfile.mkdtemp())
    keep = (T.WAIT_MIN, T.WAIT_MAX)
    T.WAIT_MIN = T.WAIT_MAX = 0.01
    try:
        seen: list = []
        limited = oai.OAIError("OpenAI says the key is out of budget or rate-limited", {"cost": 0.0}, wait=20.0)
        run = T.Run(5.0, post=_stand_in(lambda body: "A", seen=seen, delay=0.02, first_fail=limited), log=LOG,
                    answers=tmp / "a.jsonl", ledger=tmp / "l.jsonl")
        roots: list = []
        real_mkdtemp = P.tempfile.mkdtemp

        def mk(*args, **kw):
            made = real_mkdtemp(*args, **kw)
            if str(kw.get("prefix") or "").startswith("taste-teacher-pairs"):
                roots.append(Path(made))
            return made
        P.tempfile.mkdtemp = mk
        try:
            got = P.run_pairs(short, DESCS, {r["id"]: r for r in ROWS}, run, fetch=fetch, workers=3, log=LOG)
        finally:
            P.tempfile.mkdtemp = real_mkdtemp
    finally:
        T.WAIT_MIN, T.WAIT_MAX = keep
    asks = sum(len(q["asks"]) for q in short)
    check("every question asked", len(got) == asks == len(P.read_answers(tmp / "a.jsonl")), f"{len(got)} of {asks}")
    check("each vlog fetched once, whatever pairs it is in", sorted(v for v, _ in fetched) == ids)
    check("each video deleted as soon as its stills were taken", gone_after and all(gone_after) and not fetched[-1][1].exists())
    check("every still deleted at the end", roots and not roots[0].exists())
    check("the rate limit waited out and asked again, nothing charged for it",
          len(seen) == asks + 1 and run.fails == 0 and abs(run.spent - asks * 0.03) < 1e-6, f"{len(seen)} sent, ${run.spent:.3f}")
    ans = P.read_answers(tmp / "a.jsonl")
    check("each answer names the vlog it picked (always A here), nothing of the video",
          all(r["pick"] == r["a"] for r in ans) and not any(isinstance(v, str) and v.endswith(".jpg") for r in ans for v in r.values()))
    check("a model that always picks A agrees with itself never: no lessons", P.labels(ans) == [])

    tmp2 = Path(tempfile.mkdtemp())
    most = T.worst(32, 32)
    seen2: list = []
    run2 = T.Run(2.5 * most, post=_stand_in(seen=seen2, delay=0.2), log=lambda s: None,
                 answers=tmp2 / "a.jsonl", ledger=tmp2 / "l.jsonl")
    win = {v: T.window(DESCS[v]) for v in ids}
    st = {v: _jpegs(len(win[v]["shots"]), tmp2 / v, k) for k, v in enumerate(ids)}
    jobs = [(q, a, b) for q in short for a, b in q["asks"]]
    threads = [threading.Thread(target=P.one, args=(run2, q, a, b, win, st)) for q, a, b in jobs[:4]]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    check("several questions out at once never pass the cap: the most they could cost is held",
          len(seen2) == 2 and run2.stopped and T.spent_so_far(tmp2 / "l.jsonl") <= 2.5 * most, f"{len(seen2)} sent")


def network() -> None:
    print("the network")
    descs, rows = net._load_all()
    by = {d["id"]: d for d in descs}
    qs = [q for q in P.plan(by, rows, 200, 0, done={}) if q["group"] == "short"]
    # a teacher that likes stretches with longer shots on average, both ways and sure
    mean = {v: float(np.mean([s["d"] for s in T.window(by[v])["shots"]])) for q in qs for v in q["ids"]}
    taught = []
    for q in qs:
        x, y = q["ids"]
        if abs(mean[x] - mean[y]) > 0.3:
            b = x if mean[x] > mean[y] else y
            taught.append({"pair": q["pair"], "group": "short", "kind": q["kind"], "better": b, "worse": y if b == x else x})
    D = net.gather("short", descs, rows, taught=taught, personal={})
    tp = D.pairs["teacher"]
    check("each lesson a pair, better over worse", len(tp) == len(taught) > 20, f"{len(tp)}")
    a, b, w, _ = tp[0]
    check("the items are the stretches the teacher saw, each shot tagged where it sits",
          D.items[a]["id"] == taught[0]["better"] and len(D.items[a]["shots"]) == len(T.window(by[taught[0]["better"]])["shots"])
          and all("_src" in s for s in D.items[a]["shots"]) and not D.real[a])
    check("one item per vlog, however many lessons it is in",
          len({D.items[i]["id"] for x, y, _, _ in tp for i in (x, y)}) == len({i for x, y, _, _ in tp for i in (x, y)}))
    check("each stretch counted as its creator's, for the folds",
          D.who[a] == net._key(next(r["creator"] for r in rows if r["id"] == D.items[a]["id"])))
    check("weighted by the setting", w == net.settings()["weight"]["teacher"])
    D0 = net.gather("short", descs, rows, taught=[], personal={})
    check("no lessons, no pairs, the rest unchanged", not D0.pairs["teacher"]
          and {t: len(v) for t, v in D0.pairs.items() if t != "teacher"} == {t: len(v) for t, v in D.pairs.items() if t != "teacher"})
    cfg = dict(net.settings(), folds=3)
    off, _ = net.run_round(D, cfg, quick=True, log=lambda s: None, test_only=("teacher",), final=False)
    on, _ = net.run_round(D, cfg, quick=True, log=lambda s: None, final=False)
    check("tested both ways on the same pairs", off.get("teacher") and on.get("teacher")
          and off["teacher"]["pairs"] == on["teacher"]["pairs"], f"{(off.get('teacher') or {}).get('pairs')}")
    check("learning from the lessons moves the network towards them on creators it never saw",
          on["teacher"]["net"] > off["teacher"]["net"] + 0.03, f"{off['teacher']['net']:.2f} -> {on['teacher']['net']:.2f}")
    keep = P.ANSWERS
    tmp = Path(tempfile.mkdtemp())
    P.ANSWERS = tmp / "pairs.jsonl"
    try:
        lines = []
        for lab in taught[:40]:
            x, y = lab["pair"].split("|")
            for first, second in ((x, y), (y, x)):
                lines.append(json.dumps({"key": f"{lab['pair']}:{first}", "pair": lab["pair"], "group": "short",
                                         "kind": lab["kind"], "a": first, "b": second, "pick": lab["better"],
                                         "sure": "high", "better": "A" if first == lab["better"] else "B"}))
        P.ANSWERS.write_text("\n".join(lines) + "\n")
        keep_cfg = net.settings
        net.settings = lambda path=None: dict(keep_cfg(path), folds=3)
        try:
            text = net.compare("short", quick=True, log=lambda s: None)
        finally:
            net.settings = keep_cfg
    finally:
        P.ANSWERS = keep
    check("`compare` reads the lessons kept so far and says the round with and without them",
          "| Without | With |" in text and "the vlog GPT called better edited" in text and "40 teacher pairs" in text,
          text.splitlines()[0])


def cost_and_command() -> None:
    print("the price and the command line")
    tmp = Path(tempfile.mkdtemp())
    (tmp / "pilot.jsonl").write_text("\n".join(json.dumps({"pair": f"p{k}", "cost": 0.017}) for k in range(45)) + "\n")
    qs = P.plan(DESCS, ROWS, 500, 0, done={})
    about, each, how = P.price(qs, DESCS, paths=(tmp / "pilot.jsonl", tmp / "none.jsonl"))
    check("priced from what the pilot's questions really cost", abs(each - 0.017) < 1e-9 and abs(about - 17.0) < 1e-6
          and "measured on 45" in how, f"${about:.2f}")
    about2, each2, how2 = P.price(qs, DESCS, paths=(tmp / "none.jsonl",))
    check("no answers yet: the estimate", how2 == "estimated" and each2 > 0.017)

    keep = (oai.ENV_FILE, os.environ.pop("OPENAI_API_KEY", None), P.ANSWERS, P.LEDGER, sys.stdin)
    P.ANSWERS, P.LEDGER = tmp / "a.jsonl", tmp / "l.jsonl"
    sys.stdin = io.StringIO("yes\n")
    try:
        (tmp / ".env").write_text("OTHER=1\n")
        out = io.StringIO()
        with redirect_stdout(out):
            code = T.main(["pairs", "--env", str(tmp / ".env")])
        check("no key in the named file: it says so and sends nothing",
              code == 1 and "No OPENAI_API_KEY" in out.getvalue() and not P.LEDGER.exists())
        check("the price first: pairs, questions, dollars, the cap",
              "500 pairs to ask, each both ways (1000 questions" in out.getvalue() and "Stops by itself at $25.00" in out.getvalue())
        (tmp / ".env").write_text("OPENAI_API_KEY=sk-test-not-a-key\n")
        out = io.StringIO()
        with redirect_stdout(out):
            code = T.main(["pairs", "--pairs", "1000", "--cap", "45", "--env", str(tmp / ".env")])
        check("not in a terminal and no --yes: nothing sent", code == 1 and "Nothing was sent" in out.getvalue()
              and "Stops by itself at $45.00" in out.getvalue() and not P.LEDGER.exists())
        out = io.StringIO()
        with redirect_stdout(out):
            code = T.main(["pairs", "--dry", "--pairs", "20"])
        check("--dry lists the pairs and sends nothing", code == 0 and out.getvalue().count("question(s)") == 20
              and not P.LEDGER.exists())
        out = io.StringIO()
        with redirect_stdout(out):
            code = T.main(["pairs-report"])
        check("the report with nothing asked yet", code == 0 and "No answers yet" in out.getvalue())
    finally:
        oai.ENV_FILE, key, P.ANSWERS, P.LEDGER, sys.stdin = keep
        if key:
            os.environ["OPENAI_API_KEY"] = key


def limits() -> None:
    print("OpenAI saying no")
    import urllib.error
    import urllib.request
    from email.message import Message

    def refusal(code, body, after=None):
        def opener(req, timeout=None):
            h = Message()
            if after:
                h["retry-after"] = after
            raise urllib.error.HTTPError(oai.URL, code, "no", h, io.BytesIO(json.dumps(body).encode()))
        return opener

    keep = urllib.request.urlopen
    try:
        urllib.request.urlopen = refusal(429, {"error": {"message": "Rate limit reached for requests", "code": "rate_limit_exceeded"}}, "7")
        try:
            oai._post(oai.URL, {}, {})
            e = None
        except oai.OAIError as x:
            e = x
        check("a rate limit: nothing charged, wait as long as it says", e is not None and e.wait == 7.0 and e.usage == {"cost": 0.0})
        urllib.request.urlopen = refusal(429, {"error": {"message": "You exceeded your current quota", "code": "insufficient_quota"}})
        try:
            oai._post(oai.URL, {}, {})
            e = None
        except oai.OAIError as x:
            e = x
        check("an empty budget: nothing charged, no waiting (the run stops)", e is not None and e.wait is None
              and e.usage == {"cost": 0.0} and "out of budget" in str(e))
        urllib.request.urlopen = refusal(429, {"error": {"message": "Resource unavailable, please try again later.",
                                                         "type": "resource_unavailable"}})
        try:
            oai._post(oai.URL, {"service_tier": "flex"}, {})
            e = None
        except oai.OAIError as x:
            e = x
        check("the half-price lane busy: nothing charged, wait and ask again", e is not None and e.wait == 20.0
              and e.usage == {"cost": 0.0})
    finally:
        urllib.request.urlopen = keep


def flex() -> None:
    print("the half-price lane")
    import urllib.request
    os.environ["OPENAI_API_KEY"] = "sk-test-not-a-key"
    try:
        seen: list = []

        def served(lane):
            def post(url, body, headers):
                seen.append(body)
                r = _stand_in(prompt=9000, out=1200)(url, body, headers)
                if lane:
                    r["service_tier"] = lane
                return r
            return post
        schema = {"type": "object", "additionalProperties": False, "required": ["better"],
                  "properties": {"better": {"type": "string"}}}
        _, full = oai.ask_json("s", [{"type": "text", "text": "q"}], schema, "x", post=served(None))
        _, half = oai.ask_json("s", [{"type": "text", "text": "q"}], schema, "x", post=served("flex"), tier="flex")
        _, fell = oai.ask_json("s", [{"type": "text", "text": "q"}], schema, "x", post=served("default"), tier="flex")
        check("the lane is asked for only when wanted", "service_tier" not in seen[0] and seen[1]["service_tier"] == "flex")
        check("an answer on the half-price lane costs half", abs(half["cost"] - full["cost"] / 2) < 1e-4
              and half["tier"] == "flex" and full["tier"] == "default", f"${full['cost']:.4f} -> ${half['cost']:.4f}")
        check("an answer served on the usual lane is counted at the usual price", fell["cost"] == full["cost"])
    finally:
        os.environ.pop("OPENAI_API_KEY", None)

    waits: list = []
    keep = urllib.request.urlopen

    class Done(Exception):
        pass

    def opener(req, timeout=None):
        waits.append(timeout)
        raise Done
    urllib.request.urlopen = opener
    try:
        for body in ({"service_tier": "flex"}, {}):
            try:
                oai._post(oai.URL, body, {})
            except Done:
                pass
    finally:
        urllib.request.urlopen = keep
    check("a slow answer on that lane is waited for longer", waits == [oai.FLEX_TIMEOUT_S, oai.TIMEOUT_S], str(waits))

    check("the most a question can cost is halved too", abs(T.worst(32, 32, tier="flex") - T.worst(32, 32) / 2) < 1e-9)
    busy = oai.OAIError("OpenAI says the key is out of budget or rate-limited: Resource unavailable", {"cost": 0.0}, wait=5.0)
    state = {"n": 0}
    sent_bodies: list = []

    def post(url, body, headers):
        state["n"] += 1
        sent_bodies.append(body)
        if state["n"] <= T.RETRIES + 2:       # busier than the usual lane's patience
            raise busy
        r = _stand_in("A")(url, body, headers)
        r["service_tier"] = "flex"
        return r
    tmp = Path(tempfile.mkdtemp())
    ids = sorted(DESCS)[:2]
    win = {v: T.window(DESCS[v]) for v in ids}
    st = {v: _jpegs(len(win[v]["shots"]), tmp / v, k) for k, v in enumerate(ids)}
    q = {"pair": P.pair_id(*ids), "group": "long", "kind": "across", "ids": ids, "expect": None, "asks": [tuple(ids)]}
    keep_w = (T.WAIT_MIN, T.WAIT_MAX)
    T.WAIT_MIN = T.WAIT_MAX = 0.001
    os.environ["OPENAI_API_KEY"] = "sk-test-not-a-key"
    try:
        run = T.Run(5.0, post=post, log=LOG, answers=tmp / "a.jsonl", ledger=tmp / "l.jsonl", tier="flex")
        rec = P.one(run, q, ids[0], ids[1], win, st)
        plain = T.Run(5.0, post=post, log=LOG, answers=tmp / "b.jsonl", ledger=tmp / "lb.jsonl")
    finally:
        T.WAIT_MIN, T.WAIT_MAX = keep_w
        os.environ.pop("OPENAI_API_KEY", None)
    check("a busy model is asked again past the usual patience, nothing charged for it",
          rec is not None and state["n"] == T.RETRIES + 3 and run.fails == 0 and plain.retries == T.RETRIES
          and run.retries == T.FLEX_RETRIES > T.RETRIES, f"{state['n']} sent")
    check("every try asks for the lane", all(b.get("service_tier") == "flex" for b in sent_bodies))
    check("the answer keeps the lane it was served on, and what it cost there",
          rec and rec["tier"] == "flex" and abs(T.spent_so_far(tmp / "l.jsonl") - rec["cost"]) < 1e-9
          and abs(rec["cost"] - 0.030 / 2) < 1e-6, f"${(rec or {}).get('cost')}")

    (tmp / "pilot.jsonl").write_text("\n".join(json.dumps({"pair": f"p{k}", "cost": 0.017}) for k in range(45)) + "\n")
    qs = P.plan(DESCS, ROWS, 500, 0, done={})
    about, each, how = P.price(qs, DESCS, paths=(tmp / "pilot.jsonl",), tier="flex")
    check("priced from the pilot's real cost, halved: 500 pairs about $8.50",
          abs(each - 0.0085) < 1e-9 and abs(about - 8.5) < 1e-6 and "at half price" in how, f"${about:.2f}, {how}")
    (tmp / "mixed.jsonl").write_text("\n".join(json.dumps({"pair": f"p{k}", "cost": 0.0085, "tier": "flex"})
                                               for k in range(20)) + "\n")
    per, k = P.measured((tmp / "mixed.jsonl",))
    check("an answer from the half-price lane counts at full price on the usual one", k == 20 and abs(per - 0.017) < 1e-9)

    keep = (oai.ENV_FILE, os.environ.pop("OPENAI_API_KEY", None), P.ANSWERS, P.LEDGER, sys.stdin)
    P.ANSWERS, P.LEDGER = tmp / "a2.jsonl", tmp / "l2.jsonl"
    sys.stdin = io.StringIO("yes\n")
    try:
        (tmp / ".env").write_text("OPENAI_API_KEY=sk-test-not-a-key\n")
        out = io.StringIO()
        with redirect_stdout(out):
            code = T.main(["pairs", "--flex", "--cap", "13", "--env", str(tmp / ".env")])
        check("the command line says the lane and the cap, and sends nothing without a yes",
              code == 1 and "slower half-price lane" in out.getvalue() and "Stops by itself at $13.00" in out.getvalue()
              and not P.LEDGER.exists(), out.getvalue().splitlines()[0][:160])
    finally:
        oai.ENV_FILE, key, P.ANSWERS, P.LEDGER, sys.stdin = keep
        if key:
            os.environ["OPENAI_API_KEY"] = key


def fetch_fallback() -> None:
    print("a vlog the cut download can't fetch")
    from taste import collect
    keep = (collect._download, collect._fetch_video)
    calls: list = []

    def cut(row, tmp):
        calls.append("cut")
        (tmp / "v.mp4.part").write_bytes(b"half")
        raise subprocess.CalledProcessError(8, ["yt-dlp"])

    def whole(url, tmp, name, limit_s):
        calls.append("whole")
        left = sorted(x.name for x in tmp.iterdir())
        p = tmp / f"{name}.mp4"
        p.write_bytes(b"video")
        calls.append(left)
        return str(p)
    collect._download, collect._fetch_video = cut, whole
    try:
        tmp = Path(tempfile.mkdtemp())
        got = T._fetch({"url_or_file": "https://example.com/v", "group": "long"}, tmp)
        check("ffmpeg's cut fails: the whole picture is fetched instead, the half file gone first",
              calls == ["cut", "whole", []] and got.endswith("whole.mp4"), str(calls))

        def stall(row, tmp):
            raise subprocess.TimeoutExpired(["yt-dlp"], 600)
        collect._download = stall
        calls.clear()
        T._fetch({"url_or_file": "https://example.com/v", "group": "long"}, Path(tempfile.mkdtemp()))
        check("a stalled cut: the same", calls[:1] == ["whole"])
        collect._download = cut
        try:
            T._fetch({"url_or_file": "/no/such/file.mp4", "group": "long"}, Path(tempfile.mkdtemp()))
            ok = False
        except subprocess.CalledProcessError:
            ok = True
        check("a file of her own isn't fetched again", ok)
    finally:
        collect._download, collect._fetch_video = keep


def main() -> int:
    which()
    fetch_fallback()
    limits()
    sent()
    lessons()
    whole()
    network()
    cost_and_command()
    flex()
    print()
    if failures:
        print(f"{len(failures)} FAILED: " + "; ".join(failures))
        return 1
    print("all passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
