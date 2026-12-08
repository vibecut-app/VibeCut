"""A paid teacher: GPT, as a senior editor, says which of two cuts is better.

sarah, 2026-12-03: an LLM should teach the taste network, "give me price
estimates before so I know how much we're sending and I'll approve"; then
2026-12-07: "Use open ai key pilot first" (her own OpenAI key, saved by
her in web/.env as OPENAI_API_KEY; never the course key).

The pilot asks one question it already knows the answer to: shown a
stretch of a pro's real vlog and the same stretch damaged by the computer
(taste/model.py's breakers), does the model pick the real cut? If it
can't, a paid teacher has nothing to teach and the full run isn't offered.

Each question is one request: for cut A and cut B, numbered contact sheets
(one still from the middle of every shot, its length under it; the AI
editor's drawing, taste/editor.py) and the list of what was measured per
shot. The damaged cut's stills are the real cut's, moved where its shots
moved (`_src`). Which side is real is drawn at random per question. The
prompt never says one is real: it asks which is better edited.

Only damage the stills and the list can show is used: the order, the
lengths, the opening and the ending, a repeated shot, talk left running,
the joins. Damage to the words (the stills carry the creator's own) or the
music (no sound is sent) is left out.

It runs on sarah's Mac, where the videos can be fetched: each vlog is
downloaded (480p; a long one's first minutes), its stills taken, its
questions asked, and the video and stills deleted. What is kept, in
taste/teacher/ (never committed): each answer (A, B or can't tell, how
sure, what differs, a short why in the model's words) and what each call
cost. The whole pilot has one cap: a call is made only when the most it
could cost still fits under it, earlier runs included.

    python -m taste.teacher pilot [--pairs 50] [--cap 3] [--env ../repo/web/.env] [--dry]
    python -m taste.teacher report

The full run, two real vlogs a question, is teacher_pairs.py
(`python -m taste.teacher pairs`).
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from . import model as tm

HERE = Path(__file__).parent
FOLDER = HERE / "teacher"
ANSWERS = FOLDER / "answers.jsonl"
LEDGER = FOLDER / "spend.jsonl"

WINDOW = 32            # shots of a vlog shown per cut: two sheets of 16 [prior]
MIN_SHOTS = 6          # a stretch shorter than this says too little about a cut
PER_VIDEO = 5          # questions per downloaded vlog, each a different damage
PAIRS = 50             # the pilot
CAP = 3.0              # dollars, the whole pilot
ANSWER_MAX = 6000      # the most a reply may run, its thinking included
SYSTEM_TOKENS = 700
SHOT_TOKENS = 50       # one listed shot (editor.py's prior)
SHEET_TOKENS = 1500    # one 16-still sheet at high detail (editor.py's prior)
OUT_TOKENS = 1500      # a reply's usual length with its thinking [prior; the real cost is read from usage]
FAILS = 2              # this many calls failing in a row stop the run (a rejected key, no budget)
STILL_H = 360          # stills are taken this tall; the sheets shrink them
RETRIES = 6            # a rate limit (nothing charged) is waited out this many times per question
FLEX_RETRIES = 30      # on the half-price lane, where a busy model turns requests away (~1 h of waiting) [prior]
WAIT_MIN, WAIT_MAX = 10.0, 120.0   # seconds, the wait growing with each retry

# damage the stills and the list can show, and what an editor would call it
KINDS = {
    "shuffle_all": "order", "swap_neighbours": "order",
    "even_rhythm": "shot_lengths", "permute_durations": "shot_lengths",
    "cold_open": "opening", "long_open": "opening",
    "stretch_ending": "ending", "cold_ending": "ending",
    "repeat_shot": "repeat", "long_talk": "talk",
    "add_flashes": "joins", "add_dissolves": "joins",
}
AREAS = ("order", "shot_lengths", "opening", "ending", "repeat", "talk", "joins", "nothing_clear")
SURE = ("low", "medium", "high")
WHY_WORDS = 30

SYSTEM = """You are a senior editor who has cut hundreds of vlogs, long YouTube day-in-my-life videos and vertical shorts alike. In an edit review you are shown two cuts, A and B, of the same stretch of one vlog, made from the same footage. Say which one is better edited, the way you would tell a junior editor.

For each cut you get contact sheets: one still from the middle of every shot, in playing order, left to right then top to bottom. Under each still is its number and how long it stays on screen; an amber strip means that shot joins the one before it by a jump cut (same framing, time skipped). You also get the list of shots of each cut with what was measured (length, the join into it, movement, faces and whether they look into the lens, voice, music, laughter, labels). The measurements can be wrong; the pictures and your judgement decide.

Judge the editing only: the order of the shots, how long each is held and the rhythm that makes, how it opens and how it ends, whether a shot comes back, how talk and the shots between it alternate, and the joins between shots. The footage is the same in both, so don't judge what was filmed. Ignore any words visible in the stills.

Answer:
- better: A or B; same only if you truly can't tell them apart or they are equally good.
- sure: low, medium or high.
- differs: what differs between the two cuts that decided it (order, shot_lengths, opening, ending, repeat, talk, joins), or nothing_clear.
- why: at most 30 words, in your own words. Never quote words seen in the stills."""

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["better", "sure", "differs", "why"],
    "properties": {
        "better": {"type": "string", "enum": ["A", "B", "same"]},
        "sure": {"type": "string", "enum": list(SURE)},
        "differs": {"type": "array", "items": {"type": "string", "enum": list(AREAS)}},
        "why": {"type": "string"},
    },
}


class TeacherError(Exception):
    """Nothing was sent."""


# --------------------------------------------------------------------------
# the two cuts
# --------------------------------------------------------------------------

def window(desc: dict, n: int = WINDOW) -> dict:
    """The first `n` shots of a vlog as an edit of their own, each shot
    tagged with where it sits (`_src`). A stretch cut short of the video's
    end goes on after it (`cutoff`), so no damage to the ending is drawn."""
    out = copy.deepcopy(desc)
    shots = out.get("shots") or []
    for k, s in enumerate(shots):
        s.setdefault("_src", k)
    if len(shots) <= n:
        return out
    out["shots"] = shots[:n]
    out["joins"] = (out.get("joins") or [])[:n - 1]
    end = float(shots[n - 1]["t"]) + float(shots[n - 1]["d"])
    if out.get("words") is not None:
        out["words"] = [dict(w, d=round(min(float(w["t"]) + float(w["d"]), end) - float(w["t"]), 4))
                        for w in out["words"] if float(w["t"]) < end - 1e-3]
    out["duration"] = round(sum(float(s["d"]) for s in out["shots"]), 4)
    out["cutoff"] = True
    out["close"] = False
    return out


def damage(win: dict, kind: str, seed: int = 0) -> dict | None:
    """The stretch with one kind of damage, or None when it doesn't apply."""
    return tm.BREAKERS[kind](win, tm._rng(seed, str(win.get("id")), kind))


def moved(desc: dict, stills: list[str | None]) -> list[str | None]:
    """Each shot's still, from where the shot came from in the real cut."""
    out = []
    for k, s in enumerate(desc.get("shots") or []):
        j = s.get("_src", k)
        out.append(stills[j] if isinstance(j, int) and 0 <= j < len(stills) else None)
    return out


def kinds_for(win: dict, seed: int = 0) -> list[str]:
    """The damages that apply to this stretch, in a fixed order."""
    return [k for k in KINDS if damage(win, k, seed) is not None]


# --------------------------------------------------------------------------
# which questions
# --------------------------------------------------------------------------

def _answered(path: Path | None = None) -> dict[str, dict]:
    out = {}
    try:
        lines = Path(path or ANSWERS).read_text().splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            r = json.loads(line)
            out[r["pair"]] = r
        except (ValueError, KeyError, TypeError):
            continue
    return out


def plan(descs: list[dict], rows: list[dict], n_pairs: int = PAIRS, seed: int = 0, per_video: int = PER_VIDEO,
         done: dict | None = None) -> list[dict]:
    """The questions: pros' real vlogs (verdict good, a description, a link),
    one per creator, long and short in turn; per vlog `per_video` damages,
    the kinds used least so far first. Questions already answered are
    skipped and count toward `n_pairs`, so a second run carries on."""
    done = _answered() if done is None else done
    by_id = {d["id"]: d for d in descs if d.get("shots")}
    rng = np.random.default_rng(seed)
    pools: dict[str, list[dict]] = {g: [] for g in tm.GROUPS}
    seen_creator: set[str] = set()
    ordered = sorted(rows, key=lambda r: r["id"])
    for r in [ordered[int(i)] for i in rng.permutation(len(ordered))]:
        d = by_id.get(r["id"])
        who = str(r.get("creator") or "").strip().casefold()
        if (d is None or r.get("verdict") not in ("good", "sarah") or r.get("status") == "not a vlog"
                or not str(r.get("url_or_file") or "").startswith("http") or r.get("group") not in pools
                or who in seen_creator or len(d["shots"]) < MIN_SHOTS):
            continue
        seen_creator.add(who)
        pools[r["group"]].append(r)
    used: Counter = Counter(r["kind"] for r in done.values())
    out: list[dict] = []
    total = len(done)
    turn = 0
    while total < n_pairs and any(pools.values()):
        g = tm.GROUPS[turn % len(tm.GROUPS)]
        turn += 1
        if not pools[g]:
            continue
        r = pools[g].pop(0)
        win = window(by_id[r["id"]])
        fits = kinds_for(win, seed)
        mine = [k for k in fits if f"{r['id']}:{k}" in done]
        fresh = sorted((k for k in fits if f"{r['id']}:{k}" not in done), key=lambda k: (used[k], list(KINDS).index(k)))
        for k in fresh[:max(0, per_video - len(mine))]:
            if total >= n_pairs:
                break
            out.append({"pair": f"{r['id']}:{k}", "id": r["id"], "group": r["group"], "kind": k,
                        "real": "A" if rng.random() < 0.5 else "B", "row": r})
            used[k] += 1
            total += 1
    return out


# --------------------------------------------------------------------------
# what it costs
# --------------------------------------------------------------------------

def _prices(model: str | None = None, tier: str | None = None):
    from web.backend import oai
    return oai.prices(model or oai.model(), tier)


def tokens_in(n_a: int, n_b: int) -> int:
    from . import editor
    sheets = math.ceil(min(n_a, editor.TILES * editor.MAX_SHEETS) / editor.TILES) + \
        math.ceil(min(n_b, editor.TILES * editor.MAX_SHEETS) / editor.TILES)
    return SYSTEM_TOKENS + (n_a + n_b) * SHOT_TOKENS + sheets * SHEET_TOKENS


def estimate(n_a: int, n_b: int, model: str | None = None, tier: str | None = None) -> float:
    """Dollars for one question, before it's sent [prior; the real cost
    is read from the reply's usage]."""
    p_in, _, p_out = _prices(model, tier)
    return (tokens_in(n_a, n_b) * p_in + OUT_TOKENS * p_out) / 1e6


def worst(n_a: int, n_b: int, model: str | None = None, tier: str | None = None) -> float:
    """The most one question can cost: its reply at the full allowance."""
    p_in, _, p_out = _prices(model, tier)
    return (tokens_in(n_a, n_b) * p_in + ANSWER_MAX * p_out) / 1e6


def _note(rec: dict, ledger: Path | None = None) -> None:
    p = Path(ledger or LEDGER)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def spent_so_far(ledger: Path | None = None) -> float:
    """Every call of the pilot so far: its real cost, or its most when the
    answer never came back (a closed window, a dropped connection)."""
    calls: dict[str, float] = {}
    try:
        lines = Path(ledger or LEDGER).read_text().splitlines()
    except OSError:
        return 0.0
    for line in lines:
        try:
            r = json.loads(line)
            if "cost" in r:
                calls[r["call"]] = float(r["cost"])
            else:
                calls.setdefault(r["call"], float(r["upto"]))
        except (ValueError, KeyError, TypeError):
            continue
    return round(sum(calls.values()), 4)


# --------------------------------------------------------------------------
# the question
# --------------------------------------------------------------------------

def _listing(desc: dict, name: str) -> str:
    from . import editor
    text = editor.listing(desc)
    return text.replace("The video: a ", f"Cut {name}: a ", 1)


def question(real: dict, bad: dict, real_is: str, stills: list[str | None]) -> list[dict]:
    """The request's content: cut A's list and sheets, then cut B's."""
    from web.backend import oai
    from . import editor
    a, b = (real, bad) if real_is == "A" else (bad, real)
    content: list[dict] = [{"type": "text", "text": "Two cuts of the same stretch of one vlog. Which is better edited?"}]
    for name, d in (("A", a), ("B", b)):
        pics, dark = editor.sheets(d, moved(d, stills))
        if len(dark) > len(d["shots"]) / 2:
            raise TeacherError(f"most of cut {name}'s shots have no picture")
        content.append({"type": "text", "text": _listing(d, name)})
        content += [oai.image(p, detail="high") for p in pics]
    return content


def ask(real: dict, bad: dict, real_is: str, stills: list[str | None], post=None, tier: str | None = None) -> tuple[dict, dict]:
    """One question. -> (answer, usage with `cost`). TeacherError before
    anything is sent, oai.OAIError (with what a paid answer cost on
    `.usage`) after."""
    from web.backend import oai
    try:
        content = question(real, bad, real_is, stills)
    except TeacherError:
        raise
    except Exception as e:      # a sheet that couldn't be drawn: nothing sent
        raise TeacherError(f"the contact sheets couldn't be drawn ({type(e).__name__}: {str(e)[:100]})") from e
    answer, usage = oai.ask_json(SYSTEM, content, SCHEMA, "which_cut", max_tokens=ANSWER_MAX, post=post, tier=tier)
    if not isinstance(answer, dict) or answer.get("better") not in ("A", "B", "same"):
        raise oai.OAIError("the model's answer wasn't a choice", usage)
    answer["why"] = " ".join(str(answer.get("why") or "").split()[:WHY_WORDS])
    answer["differs"] = [x for x in answer.get("differs") or [] if x in AREAS]
    if answer.get("sure") not in SURE:
        answer["sure"] = "low"
    return answer, usage


# --------------------------------------------------------------------------
# on the Mac: fetch, look, ask, delete
# --------------------------------------------------------------------------

def stills_of(video: str, desc: dict, folder: Path) -> list[str | None]:
    """One JPEG per shot, from the middle of it (None where it couldn't be read)."""
    folder.mkdir(parents=True, exist_ok=True)
    out: list[str | None] = []
    for k, s in enumerate(desc.get("shots") or []):
        t = float(s["t"]) + float(s["d"]) / 2
        p = folder / f"{k:04d}.jpg"
        r = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", f"{t:.3f}", "-i", str(video),
                            "-frames:v", "1", "-vf", f"scale=-2:{STILL_H}", "-q:v", "4", str(p)],
                           capture_output=True, timeout=60)
        out.append(str(p) if r.returncode == 0 and p.exists() and p.stat().st_size else None)
    return out


def _fetch(row: dict, tmp: Path) -> str:
    """The vlog on disk: a long one's first minutes (collect._download, a
    cut that hands the download to ffmpeg), else, when that cut fails or
    stalls, the whole picture by yt-dlp's own downloader, as the tutorials
    are fetched (her full run, 2026-12-08: 2 of the first 36 vlogs lost to
    ffmpeg's exit 8 and a stall)."""
    from . import collect
    try:
        return collect._download(row, tmp)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        if not str(row.get("url_or_file") or "").startswith("http"):
            raise
    for p in list(tmp.iterdir()):      # what the failed try left
        shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    return collect._fetch_video(row["url_or_file"], tmp, "whole", collect.TUTORIAL_S)


class Run:
    """One run: the cap over every run so far (a call is sent only while the
    most it could cost, the calls still out included, fits), the answers
    written as they come, a rate limit waited out, the run stopped after
    FAILS failures in a row. `tier` "flex" asks on OpenAI's half-price lane,
    where a busy model turns a question away more often, so it is asked
    again more times (FLEX_RETRIES). Safe to share between threads."""

    def __init__(self, cap: float, post=None, log=print, answers: Path | None = None, ledger: Path | None = None,
                 tier: str | None = None):
        self.cap = float(cap)
        self.post = post
        self.log = log
        self.tier = tier
        self.retries = FLEX_RETRIES if tier == "flex" else RETRIES
        self.answers = Path(answers or ANSWERS)
        self.ledger = Path(ledger or LEDGER)
        self.spent = spent_so_far(self.ledger)
        self.held = 0.0           # the most the calls still out could cost
        self.fails = 0
        self.asked = 0
        self.stopped: str | None = None
        self.lock = threading.RLock()

    def stop(self, why: str) -> None:
        with self.lock:
            if self.stopped:
                return
            self.stopped = why
        self.log(f"Stopped: {why} (${self.spent:.3f} of ${self.cap:.2f} spent).")

    def _failed(self, key: str, call: str, cost: float, known: bool, why: str) -> None:
        with self.lock:
            if known:
                _note({"call": call, "pair": key, "cost": round(cost, 6)}, self.ledger)
            self.spent += cost
            self.fails += 1
            fails = self.fails
        self.log(f"{key}: failed ({why}), " + (f"cost ${cost:.3f}" if known else f"counted at ${cost:.3f}"))
        if fails >= FAILS:
            self.stop(f"{fails} questions failed in a row")

    def spend(self, key: str, most: float, send) -> tuple[dict, dict] | None:
        """One paid call, `send() -> (answer, usage)`, under the cap. None
        when it wasn't asked or didn't answer (said in the log)."""
        from web.backend import oai
        with self.lock:
            if self.stopped:
                return None
            if self.spent + self.held + most > self.cap + 1e-9:
                self.stop(f"the next question could cost up to ${most:.3f}, past the cap")
                return None
            self.held += most
            call = f"{key} {time.strftime('%Y-%m-%dT%H:%M:%S')}"
            _note({"call": call, "pair": key, "upto": round(most, 4)}, self.ledger)
        waited = 0
        try:
            while True:
                try:
                    answer, usage = send()
                    break
                except TeacherError as e:
                    with self.lock:
                        _note({"call": call, "pair": key, "cost": 0.0}, self.ledger)
                    self.log(f"{key}: not asked ({e})")
                    return None
                except oai.OAIError as e:
                    if e.wait is not None and waited < self.retries and not self.stopped:
                        waited += 1
                        pause = min(WAIT_MAX, max(WAIT_MIN, float(e.wait)) * waited)
                        self.log(f"{key}: OpenAI is busy or asks to slow down; waiting {pause:.0f} s")
                        time.sleep(pause)
                        continue
                    known = isinstance(e.usage, dict) and e.usage.get("cost") is not None
                    self._failed(key, call, float(e.usage["cost"]) if known else most, known, str(e))
                    return None
                except Exception as e:  # sent, maybe paid for, never answered: counted at its most
                    self._failed(key, call, most, False, f"{type(e).__name__}: {str(e)[:120]}")
                    return None
        finally:
            with self.lock:
                self.held -= most
        cost = float(usage.get("cost") or 0.0)
        with self.lock:
            self.fails = 0
            _note({"call": call, "pair": key, "cost": round(cost, 6)}, self.ledger)
            self.spent += cost
            self.asked += 1
        return answer, usage

    def keep(self, rec: dict) -> None:
        with self.lock:
            self.answers.parent.mkdir(parents=True, exist_ok=True)
            with self.answers.open("a") as f:
                f.write(json.dumps(rec) + "\n")

    def one(self, q: dict, real: dict, bad: dict, stills: list[str | None]) -> dict | None:
        """A pilot question: the real stretch against its damaged copy."""
        most = worst(len(real["shots"]), len(bad["shots"]), tier=self.tier)
        got = self.spend(q["pair"], most, lambda: ask(real, bad, q["real"], stills, post=self.post, tier=self.tier))
        if got is None:
            return None
        answer, usage = got
        cost = float(usage.get("cost") or 0.0)
        rec = {"pair": q["pair"], "id": q["id"], "group": q["group"], "kind": q["kind"], "area": KINDS[q["kind"]],
               "real": q["real"], "better": answer["better"], "sure": answer["sure"], "differs": answer["differs"],
               "why": answer["why"], "right": answer["better"] == q["real"], "shots": len(real["shots"]),
               "cost": round(cost, 6), "model": usage.get("model"), "tier": usage.get("tier"),
               "date": time.strftime("%Y-%m-%d")}
        self.keep(rec)
        said = "the real cut" if rec["right"] else ("can't tell" if rec["better"] == "same" else "the damaged cut")
        self.log(f"{q['pair']}: picked {said} ({rec['sure']}), ${cost:.3f}; ${self.spent:.3f} of ${self.cap:.2f} spent")
        return rec


def pilot(questions: list[dict], descs: dict[str, dict], run: Run | None, fetch=None, seed: int = 0,
          log=print, dry: bool = False) -> list[dict]:
    """Every question, a vlog at a time: fetched, its stills taken, its
    questions asked (or, `dry`, only priced), deleted."""
    fetch = fetch or _fetch
    got: list[dict] = []
    by_video: dict[str, list[dict]] = defaultdict(list)
    for q in questions:
        by_video[q["id"]].append(q)
    for vid, qs in by_video.items():
        if run is not None and run.stopped:
            break
        win = window(descs[vid])
        bads = {q["pair"]: damage(win, q["kind"], seed) for q in qs}
        if dry:
            for q in qs:
                b = bads[q["pair"]]
                log(f"{q['pair']}: {len(win['shots'])} vs {len(b['shots'])} shots, about "
                    f"${estimate(len(win['shots']), len(b['shots'])):.3f} (at most ${worst(len(win['shots']), len(b['shots'])):.3f})")
            continue
        tmp = Path(tempfile.mkdtemp(prefix="taste-teacher-"))
        try:
            try:
                video = fetch(qs[0]["row"], tmp)
            except Exception as e:
                log(f"{vid}: not fetched ({type(e).__name__}: {str(e)[:100]}); its questions wait for the next run")
                continue
            stills = stills_of(video, win, tmp / "stills")
            log(f"{vid}: {sum(1 for s in stills if s)} of {len(stills)} stills taken")
            for q in qs:
                if run.stopped:
                    break
                rec = run.one(q, win, bads[q["pair"]], stills)
                if rec:
                    got.append(rec)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)    # the video and its stills
    return got


# --------------------------------------------------------------------------
# what it showed
# --------------------------------------------------------------------------

def report(answers: list[dict]) -> str:
    """How often the teacher picked the real cut, by kind of damage, by
    group, by side, and how sure it was when right and when wrong."""
    if not answers:
        return "No answers yet."
    n = len(answers)
    right = sum(1 for a in answers if a["right"])
    same = sum(1 for a in answers if a["better"] == "same")
    cost = sum(float(a.get("cost") or 0) for a in answers)
    lines = [f"The teacher picked the pro's real cut in {right} of {n} ({right / n:.0%}); "
             f"can't tell {same}, the damaged cut {n - right - same}. Spent ${cost:.2f} "
             f"(${cost / n:.3f} a question, {answers[-1].get('model')})."]
    by = defaultdict(list)
    for a in answers:
        by[a["area"]].append(a)
    parts = []
    for area in AREAS[:-1]:
        xs = by.get(area) or []
        if xs:
            r = sum(1 for a in xs if a["right"])
            named = sum(1 for a in xs if a["right"] and area in (a.get("differs") or []))
            parts.append(f"{area.replace('_', ' ')} {r}/{len(xs)}" + (f" (named it {named})" if r else ""))
    lines.append("By what was damaged: " + ", ".join(parts) + ".")
    for g in tm.GROUPS:
        xs = [a for a in answers if a["group"] == g]
        if xs:
            lines.append(f"{tm.GROUP_WORDS.get(g, g).capitalize()}: {sum(1 for a in xs if a['right'])}/{len(xs)}.")
    for side in ("A", "B"):
        xs = [a for a in answers if a["real"] == side]
        if xs:
            lines.append(f"Real cut shown as {side}: right {sum(1 for a in xs if a['right'])}/{len(xs)}.")
    sure = Counter((a["sure"], a["right"]) for a in answers)
    lines.append("How sure: " + ", ".join(f"{s} {sure[(s, True)]} right / {sure[(s, False)]} not" for s in SURE
                                         if sure[(s, True)] or sure[(s, False)]) + ".")
    return "\n".join(lines)


def read_answers(path: Path | None = None) -> list[dict]:
    return list(_answered(path).values())


# --------------------------------------------------------------------------
# command line
# --------------------------------------------------------------------------

def _load():
    descs = {d["id"]: d for d in tm._read_descriptions(tm.DESCRIPTIONS)}
    return descs, tm._csv_rows()


def main(argv: list[str] | None = None) -> int:
    from web.backend import oai
    ap = argparse.ArgumentParser(prog="python -m taste.teacher", description="GPT as a teacher: the pilot and its report.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pilot", help="ask which of two cuts is better, a pro's real one against a damaged copy")
    p.add_argument("--pairs", type=int, default=PAIRS)
    p.add_argument("--cap", type=float, default=CAP, help="dollars for the whole pilot, earlier runs included")
    p.add_argument("--env", help="the .env file holding OPENAI_API_KEY (default web/.env)")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--dry", action="store_true", help="plan and price only: nothing fetched, nothing sent")
    p.add_argument("--yes", action="store_true", help="don't ask before spending")
    sub.add_parser("report", help="what the answers so far show")
    q = sub.add_parser("pairs", help="the full run: which of two real vlogs is better edited, each pair asked both ways")
    q.add_argument("--pairs", type=int, default=500, help="pairs to ask (500 = the half run, 1000 = the full)")
    q.add_argument("--cap", type=float, default=25.0, help="dollars for every run of it together")
    q.add_argument("--env", help="the .env file holding OPENAI_API_KEY (default web/.env)")
    q.add_argument("--workers", type=int, default=3, help="questions out at once")
    q.add_argument("--flex", action="store_true", help="OpenAI's slower lane, at half price (answers may take minutes)")
    q.add_argument("--seed", type=int, default=0)
    q.add_argument("--dry", action="store_true", help="plan and price only: nothing fetched, nothing sent")
    q.add_argument("--yes", action="store_true", help="don't ask before spending")
    sub.add_parser("pairs-report", help="what the full run's answers so far show")
    a = ap.parse_args(argv)
    if a.cmd in ("pairs", "pairs-report"):
        from . import teacher_pairs
        return teacher_pairs.main(a)
    if a.cmd == "report":
        print(report(read_answers()))
        return 0
    if a.env:
        oai.ENV_FILE = Path(a.env).expanduser().resolve()
    descs, rows = _load()
    qs = plan(list(descs.values()), rows, a.pairs, a.seed)
    done = len(_answered())
    ests = []
    for q in qs:
        win = window(descs[q["id"]])
        bad = damage(win, q["kind"], a.seed)
        ests.append(estimate(len(win["shots"]), len(bad["shots"])))
    spent = spent_so_far()
    print(f"Pilot: {len(qs)} questions to ask ({done} answered before), on {oai.model()}, about "
          f"${sum(ests):.2f} (about ${(sum(ests) / len(ests)) if ests else 0:.3f} each). "
          f"Stops by itself at ${a.cap:.2f} for the whole pilot; ${spent:.2f} spent so far.")
    if a.dry:
        pilot(qs, descs, None, seed=a.seed, dry=True)
        return 0
    if not qs:
        print(report(read_answers()))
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
    run = Run(a.cap)
    pilot(qs, descs, run, seed=a.seed)
    print()
    print(report(read_answers()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
