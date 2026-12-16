"""The paid teacher's full run: GPT says which of two real vlogs is better edited.

The pilot (teacher.py, sarah's run of 2026-12-07) showed the teacher can
tell a pro's real cut from a damaged copy: 37 of 45 (82%), every answer it
was sure of right (34 of 34), for $0.017 a question. The taste network
already learns that much for free from the damaged copies (model.py's
breakers); what it can't learn from them is which of two *real* edits is
better, and there its only signals are thin (likes per view, a creator's
weakest vlog, her marks). That is what the teacher is asked here.

Each question shows the opening stretch of two different vlogs of the same
kind (long or short; teacher.WINDOW shots each, whole when shorter), as
contact sheets and the shot list, and asks which is better edited, judging
only what the editor did with the footage. Every pair is asked twice, the
two vlogs swapped, because the pilot leaned towards whichever cut came
first (right 21 of 23 with the real cut as A, 16 of 22 as B). A pair
becomes a label for the network only when both answers pick the same vlog
and both are sure (`KEEP_SURE`).

Which pairs, in turn, long and short alike:

    below    a pro against a weaker vlog: the same creator's weakest
             ("ordinary") or a small account's ("small"). Its answer is
             known, so it also checks the teacher on real vlogs.
    creator  two vlogs of one creator
    across   two pros of different creators

no vlog in more than `MAX_USES` pairs. The order is fixed by the seed and
doesn't depend on how many pairs are asked, so a run of 500 is the first
half of a run of 1,000, and a second run carries on where the first
stopped (answered questions are skipped and count).

It runs on sarah's Mac: each vlog is fetched once (teacher._fetch: 480p, a
long one's first minutes), its stills taken and the video deleted at once;
the stills sit in one temporary folder while the questions are asked and
are deleted when the run ends, however it ends. What is kept, in
taste/teacher/ (never committed): each answer (which vlog, how sure, what
decided it, a short why in the model's words) and what each call cost.
One cap covers every run of it, earlier ones included (its own ledger,
apart from the pilot's).

`--flex` asks on OpenAI's slower lane (`service_tier: flex`): the same
model at half price (sarah, 2026-12-07: "Half price", 500 pairs about
$8.50, cap $13). An answer may take minutes, and a busy model turns a
question away (429, not charged), so each question is asked again for up
to about an hour (teacher.FLEX_RETRIES) before it counts as failed. Each
answer keeps the lane it was served on, and its cost is read from it.

    python -m taste.teacher pairs [--pairs 500] [--cap 25] [--flex] [--env ../repo/web/.env] [--workers 3] [--dry]
    python -m taste.teacher pairs-report
"""

from __future__ import annotations

import json
import math
import shutil
import sys
import tempfile
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from . import model as tm
from . import teacher as T

ANSWERS = T.FOLDER / "pairs.jsonl"
LEDGER = T.FOLDER / "pairs-spend.jsonl"
PAIRS = 500            # the half run; 1,000 is the full
FULL = 1000            # sets how often a vlog may come back, so the half run is the full run's first half
CAP = 25.0             # dollars, every run of it together
WORKERS = 3            # questions out at once
KEEP_SURE = ("high",)  # both answers this sure, or no label (the pilot: high 34/34 right, medium 3/9)
CYCLE = ("below", "creator", "across", "across")   # the kinds in turn, within a group [prior]
MIN_MEASURED = 10      # answers needed before the price is read from what questions really cost
STAGES = ("good", "sarah", "ordinary", "small")
PRO = ("good", "sarah")

SYSTEM = """You are a senior editor who has cut hundreds of vlogs, long YouTube day-in-my-life videos and vertical shorts alike. In an edit review you are shown two cuts, A and B: the opening stretch of two different vlogs of the same kind, by the same creator or by two. Say which one is better edited, the way you would tell a junior editor.

For each cut you get contact sheets: one still from the middle of every shot, in playing order, left to right then top to bottom. Under each still is its number and how long it stays on screen; an amber strip means that shot joins the one before it by a jump cut (same framing, time skipped). You also get the list of shots of each cut with what was measured (length, the join into it, movement, faces and whether they look into the lens, voice, music, laughter, labels). The measurements can be wrong; the pictures and your judgement decide.

Judge the editing only: the order of the shots, how long each is held and the rhythm that makes, how it opens, how it ends where its ending is shown, whether a shot comes back, how talk and the shots between it alternate, and the joins between shots. The footage is different in each, so don't judge what was filmed, where, who is in it, the camera or the picture quality: judge what the editor did with what they had. A stretch that stops before its vlog ends isn't worse for that. Ignore any words visible in the stills.

Answer:
- better: A or B; same only if you truly can't tell which is better edited.
- sure: low, medium or high.
- decided: what decided it (order, shot_lengths, opening, ending, repeat, talk, joins), or nothing_clear.
- why: at most 30 words, in your own words. Never quote words seen in the stills."""

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["better", "sure", "decided", "why"],
    "properties": {
        "better": {"type": "string", "enum": ["A", "B", "same"]},
        "sure": {"type": "string", "enum": list(T.SURE)},
        "decided": {"type": "array", "items": {"type": "string", "enum": list(T.AREAS)}},
        "why": {"type": "string"},
    },
}


# --------------------------------------------------------------------------
# which pairs
# --------------------------------------------------------------------------

def pair_id(x: str, y: str) -> str:
    return "|".join(sorted((x, y)))


def _answered(path: Path | None = None) -> dict[str, dict]:
    """Every answer so far, by question (`key`: the pair and which vlog was A)."""
    out = {}
    try:
        lines = Path(path or ANSWERS).read_text().splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            r = json.loads(line)
            out[r["key"]] = r
        except (ValueError, KeyError, TypeError):
            continue
    return out


def candidates(descs: dict[str, dict], rows: list[dict]) -> dict[str, list[dict]]:
    """Per group, the vlogs that can be asked about: a description long
    enough, a link to fetch, rated (a pro's, or a weaker vlog's)."""
    out: dict[str, list[dict]] = {g: [] for g in tm.GROUPS}
    for r in sorted(rows, key=lambda r: r["id"]):
        d = descs.get(r["id"])
        if (d is None or r.get("verdict") not in STAGES or r.get("status") == "not a vlog"
                or not str(r.get("url_or_file") or "").startswith("http") or r.get("group") not in out
                or len(d.get("shots") or []) < T.MIN_SHOTS or d.get("source") == "vibecut"):
            continue
        out[r["group"]].append(r)
    return out


def max_uses(n_videos: int) -> int:
    """How many pairs one vlog may be in: each about as often as the others
    over a full run, and a little slack."""
    return max(4, math.ceil(2 * FULL / max(n_videos, 1)) + 2)


def plan(descs: dict[str, dict], rows: list[dict], n_pairs: int = PAIRS, seed: int = 0,
         done: dict | None = None) -> list[dict]:
    """The pairs, in a fixed order: long and short in turn, within each the
    kinds in turn (`CYCLE`), each list drawn at random by the seed. Each
    entry names its two vlogs, the questions still to ask (each vlog once as
    A) and, for a pro against a weaker vlog, the vlog it should pick.
    Answered pairs count toward `n_pairs` and aren't asked again."""
    done = _answered() if done is None else done
    rng = np.random.default_rng(seed)
    cands = candidates(descs, rows)
    n_all = sum(len(v) for v in cands.values())
    cap = max_uses(n_all)
    who = {r["id"]: str(r.get("creator") or r["id"]).strip().casefold() for g in cands.values() for r in g}
    lists: dict[tuple[str, str], list[tuple[str, str, str | None]]] = {}
    for g, rs in cands.items():
        pros = [r["id"] for r in rs if r.get("verdict") in PRO]
        weak = [r for r in rs if r.get("verdict") not in PRO]
        below = []
        for r in weak:
            mine = [p for p in pros if who[p] == who[r["id"]]] if r["verdict"] == "ordinary" else pros
            below += [(p, r["id"], p) for p in mine]
        creator = [(x, y, None) for i, x in enumerate(pros) for y in pros[i + 1:] if who[x] == who[y]]
        across = [(x, y, None) for i, x in enumerate(pros) for y in pros[i + 1:] if who[x] != who[y]]
        for kind, xs in (("below", below), ("creator", creator), ("across", across)):
            lists[(g, kind)] = [xs[int(k)] for k in rng.permutation(len(xs))]
    at = Counter()
    used = Counter()
    step_of = Counter()
    seen: set[str] = set()
    out: list[dict] = []
    total = 0
    turn = 0
    live = {g for g in tm.GROUPS if any(lists.get((g, k)) for k in CYCLE)}
    while total < n_pairs and live:
        g = tm.GROUPS[turn % len(tm.GROUPS)]
        turn += 1
        if g not in live:
            continue
        got = None
        for step in range(len(CYCLE)):
            kind = CYCLE[(step_of[g] + step) % len(CYCLE)]
            xs = lists.get((g, kind)) or []
            while at[(g, kind)] < len(xs):
                x, y, expect = xs[at[(g, kind)]]
                at[(g, kind)] += 1
                pid = pair_id(x, y)
                if pid in seen or used[x] >= cap or used[y] >= cap:
                    continue
                got = (kind, x, y, expect, pid)
                break
            if got:
                break
        if got is None:
            live.discard(g)
            continue
        kind, x, y, expect, pid = got
        step_of[g] += 1
        seen.add(pid)
        used[x] += 1
        used[y] += 1
        total += 1
        first = (x, y) if rng.random() < 0.5 else (y, x)
        asks = [a for a in (first, first[::-1]) if f"{pid}:{a[0]}" not in done]
        if asks:
            out.append({"pair": pid, "group": g, "kind": kind, "ids": [x, y], "expect": expect, "asks": asks})
    return out


# --------------------------------------------------------------------------
# what it costs
# --------------------------------------------------------------------------

def measured(paths: tuple[Path, ...] | None = None, tier: str | None = None) -> tuple[float | None, int]:
    """What a question really cost so far (the pilot's and this run's
    answers), and over how many, on the lane `tier`: an answer from the
    other lane counts at this one's price (the half-price lane is half)."""
    from web.backend import oai
    costs = []
    for p in paths or (T.ANSWERS, ANSWERS):
        for line in (Path(p).read_text().splitlines() if Path(p).exists() else []):
            try:
                r = json.loads(line)
                if r.get("cost") is not None:
                    c = float(r["cost"]) / (oai.FLEX if r.get("tier") == "flex" else 1.0)
                    costs.append(c * (oai.FLEX if tier == "flex" else 1.0))
            except (ValueError, TypeError, AttributeError):
                continue
    return (float(np.mean(costs)) if costs else None), len(costs)


def price(qs: list[dict], descs: dict[str, dict], paths: tuple[Path, ...] | None = None,
          tier: str | None = None) -> tuple[float, float, str]:
    """(about, each, where the number comes from) for the questions planned."""
    n = sum(len(q["asks"]) for q in qs)
    per, k = measured(paths, tier)
    if per is not None and k >= MIN_MEASURED:
        return per * n, per, f"measured on {k} answers so far" + (", at half price" if tier == "flex" else "")
    ests = [T.estimate(len(T.window(descs[a])["shots"]), len(T.window(descs[b])["shots"]), tier=tier)
            for q in qs for a, b in q["asks"]]
    each = float(np.mean(ests)) if ests else 0.0
    return float(sum(ests)), each, "estimated"


# --------------------------------------------------------------------------
# the question
# --------------------------------------------------------------------------

def question(a: dict, b: dict, stills_a: list[str | None], stills_b: list[str | None]) -> list[dict]:
    """The request's content: cut A's list and sheets, then cut B's."""
    from web.backend import oai
    from . import editor
    content: list[dict] = [{"type": "text", "text": "The openings of two different vlogs of the same kind. Which is better edited?"}]
    for name, d, st in (("A", a, stills_a), ("B", b, stills_b)):
        pics, dark = editor.sheets(d, T.moved(d, st))
        if len(dark) > len(d["shots"]) / 2:
            raise T.TeacherError(f"most of cut {name}'s shots have no picture")
        content.append({"type": "text", "text": T._listing(d, name)})
        content += [oai.image(p, detail="high") for p in pics]
    return content


def ask(a: dict, b: dict, stills_a: list[str | None], stills_b: list[str | None], post=None,
        tier: str | None = None) -> tuple[dict, dict]:
    """One question. -> (answer, usage with `cost`). TeacherError before
    anything is sent, oai.OAIError after."""
    from web.backend import oai
    try:
        content = question(a, b, stills_a, stills_b)
    except T.TeacherError:
        raise
    except Exception as e:      # a sheet that couldn't be drawn: nothing sent
        raise T.TeacherError(f"the contact sheets couldn't be drawn ({type(e).__name__}: {str(e)[:100]})") from e
    answer, usage = oai.ask_json(SYSTEM, content, SCHEMA, "which_vlog", max_tokens=T.ANSWER_MAX, post=post, tier=tier)
    if not isinstance(answer, dict) or answer.get("better") not in ("A", "B", "same"):
        raise oai.OAIError("the model's answer wasn't a choice", usage)
    answer["why"] = " ".join(str(answer.get("why") or "").split()[:T.WHY_WORDS])
    answer["decided"] = [x for x in answer.get("decided") or [] if x in T.AREAS]
    if answer.get("sure") not in T.SURE:
        answer["sure"] = "low"
    return answer, usage


def one(run: T.Run, q: dict, first: str, second: str, wins: dict[str, dict], stills: dict[str, list]) -> dict | None:
    """Ask about `first` as A and `second` as B; keep the answer."""
    a, b = wins[first], wins[second]
    key = f"{q['pair']}:{first}"
    most = T.worst(len(a["shots"]), len(b["shots"]), tier=run.tier)
    got = run.spend(key, most, lambda: ask(a, b, stills[first], stills[second], post=run.post, tier=run.tier))
    if got is None:
        return None
    answer, usage = got
    cost = float(usage.get("cost") or 0.0)
    pick = {"A": first, "B": second}.get(answer["better"], "same")
    rec = {"key": key, "pair": q["pair"], "group": q["group"], "kind": q["kind"], "a": first, "b": second,
           "expect": q.get("expect"), "better": answer["better"], "pick": pick, "sure": answer["sure"],
           "decided": answer["decided"], "why": answer["why"], "shots": [len(a["shots"]), len(b["shots"])],
           "cost": round(cost, 6), "model": usage.get("model"), "tier": usage.get("tier"),
           "date": time.strftime("%Y-%m-%d")}
    run.keep(rec)
    run.log(f"{key}: picked {answer['better']} ({rec['sure']}), ${cost:.3f}; ${run.spent:.3f} of ${run.cap:.2f} spent")
    return rec


# --------------------------------------------------------------------------
# on the Mac: fetch each vlog once, ask, delete
# --------------------------------------------------------------------------

def gather_stills(ids: list[str], descs: dict[str, dict], rows: dict[str, dict], root: Path, fetch=None,
                  log=print, stop=lambda: False) -> dict[str, list]:
    """Each vlog fetched once, its stretch's stills taken into `root`, the
    video deleted at once. -> stills by id (a vlog that couldn't be fetched
    is left out, and its pairs wait for the next run)."""
    fetch = fetch or T._fetch
    out: dict[str, list] = {}
    for k, vid in enumerate(ids):
        if stop():
            break
        tmp = root / f"v{k:04d}"
        (tmp / "dl").mkdir(parents=True, exist_ok=True)
        try:
            video = fetch(rows[vid], tmp / "dl")
            st = T.stills_of(video, T.window(descs[vid]), tmp / "stills")
        except Exception as e:  # noqa: BLE001
            log(f"{vid}: not fetched ({type(e).__name__}: {str(e)[:100]}); its pairs wait for the next run")
            shutil.rmtree(tmp, ignore_errors=True)
            continue
        finally:
            shutil.rmtree(tmp / "dl", ignore_errors=True)       # the video itself, at once
        out[vid] = st
        log(f"{k + 1} of {len(ids)} vlogs read: {vid}, {sum(1 for s in st if s)} of {len(st)} stills")
    return out


def run_pairs(qs: list[dict], descs: dict[str, dict], rows: dict[str, dict], run: T.Run, fetch=None,
              workers: int = WORKERS, log=print) -> list[dict]:
    """Every planned question: the vlogs fetched and read, then the
    questions asked `workers` at a time; the stills deleted at the end,
    however it ends."""
    ids = sorted({v for q in qs for v in q["ids"]})
    root = Path(tempfile.mkdtemp(prefix="taste-teacher-pairs-"))
    got: list[dict] = []
    lock = threading.Lock()
    try:
        stills = gather_stills(ids, descs, rows, root, fetch=fetch, log=log, stop=lambda: bool(run.stopped))
        wins = {v: T.window(descs[v]) for v in stills}
        jobs = [(q, a, b) for q in qs for a, b in q["asks"] if a in stills and b in stills]
        if len(jobs) < sum(len(q["asks"]) for q in qs):
            log(f"{sum(len(q['asks']) for q in qs) - len(jobs)} questions wait for vlogs that couldn't be fetched")

        def work(job):
            q, a, b = job
            rec = one(run, q, a, b, wins, stills)
            if rec:
                with lock:
                    got.append(rec)

        pool = ThreadPoolExecutor(max_workers=max(1, int(workers)))
        try:
            for f in [pool.submit(work, j) for j in jobs]:
                f.result()
        except KeyboardInterrupt:
            run.stop("stopped by hand")
            pool.shutdown(wait=True, cancel_futures=True)
            raise
        finally:
            pool.shutdown(wait=True)
    finally:
        shutil.rmtree(root, ignore_errors=True)    # every still
    return got


# --------------------------------------------------------------------------
# what it showed, and the labels the network learns from
# --------------------------------------------------------------------------

def read_answers(path: Path | None = None) -> list[dict]:
    return list(_answered(path).values())


def both_ways(answers: list[dict]) -> dict[str, list[dict]]:
    """The pairs asked both ways: their two answers."""
    by = defaultdict(dict)
    for r in answers:
        by[r["pair"]][r["a"]] = r
    return {p: list(xs.values()) for p, xs in by.items() if len(xs) == 2}


def labels(answers: list[dict] | None = None, sure: tuple[str, ...] = KEEP_SURE) -> list[dict]:
    """A label for each pair whose two answers pick the same vlog, both as
    sure as `sure`: {pair, group, kind, better, worse}."""
    answers = read_answers() if answers is None else answers
    out = []
    for pid, (r1, r2) in sorted(both_ways(answers).items()):
        if r1["pick"] == r2["pick"] != "same" and r1["sure"] in sure and r2["sure"] in sure:
            x, y = pid.split("|")
            better = r1["pick"]
            out.append({"pair": pid, "group": r1["group"], "kind": r1["kind"], "better": better,
                        "worse": y if better == x else x})
    return out


def report(answers: list[dict], rows: list[dict] | None = None) -> str:
    if not answers:
        return "No answers yet."
    n = len(answers)
    cost = sum(float(a.get("cost") or 0) for a in answers)
    pairs = both_ways(answers)
    agree = [p for p, (r1, r2) in pairs.items() if r1["pick"] == r2["pick"] != "same"]
    keep = labels(answers)
    lines = [f"{n} questions answered on {len({a['pair'] for a in answers})} pairs; spent ${cost:.2f} "
             f"(${cost / n:.3f} a question, {answers[-1].get('model')}).",
             f"Asked both ways: {len(pairs)} pairs. It picked the same vlog both times in {len(agree)} "
             f"({len(agree) / max(len(pairs), 1):.0%}); kept {len(keep)} as lessons for the network "
             f"(the same vlog both times, sure both times)."]
    firsts = [a for a in answers if a["better"] in ("A", "B")]
    if firsts:
        lines.append(f"It picked the vlog shown as A in {sum(a['better'] == 'A' for a in firsts) / len(firsts):.0%} "
                     f"of its answers (50% is no lean).")
    below = [(p, xs) for p, xs in pairs.items() if xs[0]["kind"] == "below"]
    if below:
        right = sum(1 for _, xs in below if all(r["pick"] == r["expect"] for r in xs))
        lines.append(f"A pro against a weaker vlog: it picked the pro both times in {right} of {len(below)}.")
    if rows is not None:
        from . import net
        ratio = {r["id"]: net._ratio(r) for r in rows}
        same = [k for k in keep if k["kind"] == "creator" and ratio.get(k["better"]) and ratio.get(k["worse"])]
        if same:
            hit = sum(1 for k in same if ratio[k["better"]] > ratio[k["worse"]])
            lines.append(f"Two vlogs of one creator: its pick had more likes per view in {hit} of {len(same)} "
                         f"(likes are a weak sign of editing).")
    for g in tm.GROUPS:
        xs = [k for k in keep if k["group"] == g]
        if xs:
            lines.append(f"{tm.GROUP_WORDS.get(g, g).capitalize()}: {len(xs)} lessons.")
    sure = Counter(a["sure"] for a in answers)
    lines.append("How sure: " + ", ".join(f"{s} {sure[s]}" for s in T.SURE if sure[s]) + ".")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# command line (through python -m taste.teacher pairs / pairs-report)
# --------------------------------------------------------------------------

def _load():
    from . import net
    descs, rows = net._load_all()
    return {d["id"]: d for d in descs}, rows


def main(a) -> int:
    from web.backend import oai
    descs, rows = _load()
    if a.cmd == "pairs-report":
        print(report(read_answers(), rows))
        return 0
    if a.env:
        oai.ENV_FILE = Path(a.env).expanduser().resolve()
    done = _answered()
    qs = plan(descs, rows, a.pairs, a.seed, done=done)
    n = sum(len(q["asks"]) for q in qs)
    tier = "flex" if getattr(a, "flex", False) else None
    about, each, how = price(qs, descs, tier=tier)
    spent = T.spent_so_far(LEDGER)
    kinds = Counter(q["kind"] for q in qs)
    lane = " on the slower half-price lane (an answer may take minutes)" if tier else ""
    print(f"Teacher, two real vlogs: {len(qs)} pairs to ask, each both ways ({n} questions; {len(done)} answered before), "
          f"on {oai.model()}{lane}, about ${about:.2f} (${each:.3f} a question, {how}). "
          f"Stops by itself at ${a.cap:.2f} for every run of it together; ${spent:.2f} spent so far. "
          f"Pairs: " + ", ".join(f"{k} {kinds[k]}" for k in ("below", "creator", "across") if kinds[k]) + ".")
    if a.dry:
        for q in qs:
            print(f"{q['pair']}: {q['group']}, {q['kind']}, {len(q['asks'])} question(s)")
        return 0
    if not qs:
        print(report(read_answers(), rows))
        return 0
    if not oai.has_key():
        print(f"No OPENAI_API_KEY in {oai.ENV_FILE}: save your key there first. Nothing was sent.")
        return 1
    if spent >= a.cap:
        print(f"The cap of ${a.cap:.2f} is already spent. Nothing was sent.")
        return 1
    if not a.yes:
        if not sys.stdin.isatty():
            print("Run it in Terminal (it asks before spending), or add --yes. Nothing was sent.")
            return 1
        try:
            said = input(f"This spends up to ${a.cap - spent:.2f} on the OpenAI key in {oai.ENV_FILE}. "
                         "It must be your new key, not the course key. Type yes to go: ")
        except EOFError:
            said = ""
        if said.strip().lower() not in ("yes", "y"):
            print("Nothing was sent.")
            return 1
    run = T.Run(a.cap, answers=ANSWERS, ledger=LEDGER, tier=tier)
    run_pairs(qs, descs, {r["id"]: r for r in rows}, run, workers=a.workers)
    print()
    print(report(read_answers(), rows))
    return 0
