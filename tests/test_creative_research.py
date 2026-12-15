"""The Creative Research Engine, against stand-ins for YouTube and Gemini. Nothing is called or spent.

Each check is a pair where it can be: the same request with and without
the thing the rule is about, so a rule that fires on everything fails.

    python tests/test_creative_research.py
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="vibecut-research-"))
os.environ["VIBECUT_RESEARCH"] = str(TMP / "research")
for k in ("YOUTUBE_API_KEY", "GEMINI_API_KEY", "VIBECUT_RESEARCH_CONFIG"):
    os.environ.pop(k, None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from creative_research import budget, config, gaps, gemini, job, local, rubric, schema, sources, youtube  # noqa: E402
from creative_research import retrieve_editing_patterns as retrieve  # noqa: E402
from creative_research.library import Library, Queue, accept, diff, propose  # noqa: E402

failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("ok   " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))
    if not ok:
        failures.append(name)


CFG = config.load()

# ---- references ------------------------------------------------------------
check("a watch link, a short link and a youtu.be link give the video id",
      [sources.youtube_id(u) for u in ("https://www.youtube.com/watch?v=edUaLEaKk8s&t=3", "https://www.youtube.com/shorts/n7-R7cCDbg8",
                                       "youtu.be/_dLebr6lcoA")] == ["edUaLEaKk8s", "n7-R7cCDbg8", "_dLebr6lcoA"])
check("a link that isn't a video gives none", sources.youtube_id("https://www.youtube.com/@someone") is None
      and sources.youtube_id("https://example.com/watch?v=edUaLEaKk8s") is None)
reel = sources.reference("https://www.instagram.com/reel/abc123/")
check("a Reel link alone is not analysed, and says what is needed", not reel["ok"] and "permission" in reel["unavailable"])
clip = TMP / "ref.mp4"
clip.write_bytes(b"0" * 10)
check("a local file with no rights statement is refused", not sources.reference(str(clip))["ok"])
check("the same file with one is accepted", sources.reference(str(clip), rights="my own video")["ok"])

# ---- discovery -------------------------------------------------------------
CALLS: list[tuple[str, dict]] = []


def item(vid, ch, dur="PT8M", privacy="public", live="none", views="1000"):
    return {"id": vid, "snippet": {"title": "t " + vid, "channelId": ch, "channelTitle": "c " + ch, "categoryId": "22",
                                   "publishedAt": "2026-10-01T00:00:00Z", "liveBroadcastContent": live},
            "contentDetails": {"duration": dur}, "status": {"privacyStatus": privacy, "embeddable": True, "license": "youtube"},
            "statistics": {"viewCount": views, "likeCount": "10", "commentCount": "2"}}


VIDEOS = {f"vid{n:08d}": item(f"vid{n:08d}", "chA" if n < 6 else f"ch{n}") for n in range(12)}
VIDEOS["private0001"] = item("private0001", "chP", privacy="private")
VIDEOS["livestrm001"] = item("livestrm001", "chL", live="live")
GONE: set[str] = set()


def fake_get(url, headers, timeout=30.0):
    CALLS.append((url, headers))
    if "/search?" in url:
        return {"items": [{"id": {"videoId": v}} for v in VIDEOS]}
    ids = url.split("id=")[1].split("&")[0].replace("%2C", ",").split(",")
    return {"items": [VIDEOS[i] for i in ids if i in VIDEOS and i not in GONE]}


client = youtube.Client(CFG, api_key="test-key", get=fake_get)
searches = youtube.plan(CFG, categories=["college_lifestyle", "food_cafe"])
check("the plan is one search per ordering per category, within the daily allowance",
      len(searches) == 6 and len(youtube.plan(CFG)) <= CFG["youtube"]["searches_per_day"])
check("the recent search is bounded by date and the view-count one is not",
      next(s for s in searches if s["order"] == "date")["published_after"] and
      not next(s for s in searches if s["order"] == "viewCount")["published_after"])
got = youtube.discover(client, searches)
ids = [c["id"] for c in got["candidates"]]
check("no video twice", len(ids) == len(set(ids)))
per = {}
for c in got["candidates"]:
    per[c["channel_id"]] = per.get(c["channel_id"], 0) + 1
check("one creator with six videos in one category is held to the limit for a category",
      per.get("chA") == CFG["youtube"]["per_creator_in_category"] and max(per.values()) <= CFG["youtube"]["per_creator"], str(per))
check("private videos and live streams are not candidates", not {"yt:private0001", "yt:livestrm001"} & set(ids)
      and got["skipped"].get("not public") and got["skipped"].get("a live stream, not an edited video"))
check("the key travels in a header, never in the URL", all("test-key" not in u and h.get("X-goog-api-key") == "test-key" for u, h in CALLS))
c0 = got["candidates"][0]
check("platform numbers are kept as returned, under their own heading", c0["platform"]["view_count"] == "1000"
      and set(c0["platform"]) == {"note", "view_count", "like_count", "comment_count"}
      and not {"score", "rank", "popularity", "engagement"} & set(c0))
check("a candidate says where it came from", c0["source"] == "YouTube Data API" and c0["url"].startswith("https://www.youtube.com/watch"))
again = youtube.discover(client, searches, known=set(ids))
check("already-known videos are not discovered again", not set(ids) & {c["id"] for c in again["candidates"]})
q = youtube.Quota(CFG)
q.state["searches"] = CFG["youtube"]["searches_per_day"]
try:
    q.take(searches=1)
    check("the search allowance stops the run", False)
except youtube.QuotaSpent:
    check("the search allowance stops the run", True)
os.remove(q.path)
cands = youtube.Candidates(CFG)
cands.add(got["candidates"])
old = (datetime.now(timezone.utc) - timedelta(days=31)).strftime("%Y-%m-%dT%H:%M:%SZ")
k_old, k_new = ids[0], ids[1]
cands.rows[k_old]["fetched_at"] = old
check("only data kept past 30 days is stale", cands.stale() == [k_old])
GONE.add(cands.rows[k_new]["video_id"])
r = cands.refresh(youtube.Client(CFG, api_key="test-key", get=fake_get))
check("a refresh drops a video YouTube no longer returns and renews the rest", k_new in r["removed"] and k_new not in cands.rows
      and cands.stale() == [] and cands.rows[k_old]["category"] == "college_lifestyle")
cands.rows[k_old]["fetched_at"] = old
check("a purge deletes what is past 30 days", cands.purge() == 1 and k_old not in cands.rows)
GONE.clear()

# ---- the analysis schema -----------------------------------------------------
RAW = {
    "summary": {"premise": "a day on campus", "format": "long vlog", "length_s_approx": 480},
    "findings": [
        {"level": "micro", "aspect": "shot_duration", "statement": "shots run about two seconds", "basis": "observed",
         "at": ["00:10"], "measure": {"value": 2.0, "unit": "s"}},
        {"level": "audio", "aspect": "music_ducking", "statement": "music drops under speech", "basis": "observed", "at": ["01:05"]},
        {"level": "macro", "aspect": "opening_hook", "statement": "opens on a line", "basis": "observed", "at": []},
        {"level": "typography", "aspect": "handwriting", "statement": "could not tell at this resolution", "basis": "unavailable"},
        {"level": "micro", "aspect": "made_up_aspect", "statement": "x", "basis": "observed", "at": ["00:01"]},
        {"level": "personality", "aspect": "humor_style", "basis": "interpretation",
         "statement": 'she says "this is a very long sentence that the creator actually said out loud" and laughs'},
    ],
    "patterns": [
        {"pattern": "Music Out When She Speaks", "kind": "conditional_rule", "trigger": "someone speaks", "goal": "words first",
         "operations": ["duck music"], "avoid_when": [], "needs": ["talk"], "at": ["01:05"], "basis": "observed"},
        {"pattern": "campus_gate_bookend", "kind": "narrative_template", "trigger": "same place filmed at start and end",
         "goal": "close the loop", "operations": ["open on it", "end on it"], "at": ["00:00", "07:50"], "basis": "observed"},
        {"pattern": "bad one", "kind": "nonsense", "trigger": "x", "operations": ["y"]},
    ],
    "assessment": {"opening_effectiveness": {"score": 4, "reasons": "a line before any title", "evidence": ["00:00"]},
                   "typography": {"score": 9, "reasons": "x"}},
    "limits": ["fast cuts may be missed"],
}
clean, dropped = schema.check(copy.deepcopy(RAW))
by = {(f["level"], f["aspect"]): f for f in clean["findings"]}
check("a number said to be observed is kept as approximate", by["micro", "shot_duration"]["basis"] == "approximate")
check("the same claim without a number stays observed", by["audio", "music_ducking"]["basis"] == "observed")
check("an observation with no time is kept only as interpretation", by["macro", "opening_hook"]["basis"] == "interpretation")
check("what could not be told is kept as unavailable, not dropped", by["typography", "handwriting"]["basis"] == "unavailable")
check("an aspect outside the schema is dropped and said", ("micro", "made_up_aspect") not in by and any("made_up" in d for d in dropped))
check("a creator's words quoted at length are cut", "very long sentence" not in by["personality", "humor_style"]["statement"])
check("pattern names are normalised and a bad kind is dropped",
      [p["pattern"] for p in clean["patterns"]] == ["music_out_when_she_speaks", "campus_gate_bookend"])
check("an assessment outside 1-5 is dropped", set(clean["assessment"]) == {"opening_effectiveness"})

# ---- the Gemini provider -------------------------------------------------------
POSTS: list[dict] = []


def fake_post(answer=None, usage=None, refuse: set[str] = frozenset()):
    def post(url, headers, body, timeout, method="POST"):
        b = json.loads(body)
        POSTS.append({"url": url, "headers": headers, "body": b})
        uri = b["input"][0]["uri"]
        if any(x in uri for x in refuse):
            raise gemini.Unavailable("provider refused (403): video is private")
        return {"output_text": "```json\n" + json.dumps(answer or RAW) + "\n```", **({"usage": usage} if usage else {})}, {}
    return post


ref = sources.reference("https://www.youtube.com/watch?v=edUaLEaKk8s", supplied_by="founder")
led = budget.Ledger(5.0, path=TMP / "spend-a.json")
prov = gemini.Provider(CFG, led, api_key="g-key", post=fake_post(usage={"total_input_tokens": 100000, "total_output_tokens": 4000}))
a = prov.analyse(ref, 480)
whole, dense = POSTS[0]["body"], POSTS[1]["body"]
check("the public YouTube URL is the video input, and the brief comes after it",
      whole["input"][0] == {"type": "video", "uri": ref["url"]} and whole["input"][1]["type"] == "text"
      and POSTS[0]["url"].endswith("/interactions") and POSTS[0]["headers"]["x-goog-api-key"] == "g-key")
check("the opening is read again at a higher frame rate, clipped",
      dense["input"][0]["processing"] == {"type": "static", "fps": 5.0, "start_offset": "0s", "end_offset": "45s"})
check("both passes are in the analysis and every finding says which pass saw it",
      [p["pass"] for p in a["passes"]] == ["whole", "dense_opening"] and all(f.get("pass") for f in a["findings"]))
p_in, p_out = CFG["gemini"]["prices_usd_per_mtok"][CFG["gemini"]["model"]]
check("the cost is read from the reply's usage", abs(led.spent - 2 * (100000 * p_in + 4000 * p_out) / 1e6) < 1e-6
      and all(r["basis"] == "reply usage" for r in led.rows))
led2 = budget.Ledger(5.0, path=TMP / "spend-b.json")
gemini.Provider(CFG, led2, api_key="g-key", post=fake_post()).analyse(ref, 480)
check("with no usage in the reply the cost is the estimate, and says so", led2.spent > 0 and all(r["basis"] == "estimated" for r in led2.rows))
n_before = len(POSTS)
tiny = budget.Ledger(0.01, path=TMP / "spend-c.json")
try:
    gemini.Provider(CFG, tiny, api_key="g-key", post=fake_post()).analyse(ref, 480)
    check("a call that could pass the cap is not sent", False)
except budget.OverCap:
    check("a call that could pass the cap is not sent", len(POSTS) == n_before and tiny.spent == 0)
check("a longer video is priced higher, and the worst case above the expected one",
      gemini.estimate(CFG, 1200)["usd"] > gemini.estimate(CFG, 300)["usd"]
      and gemini.estimate(CFG, 300, worst=True)["usd"] > gemini.estimate(CFG, 300)["usd"])
check("no key or no cap: the provider says what is missing and sends nothing",
      "GEMINI_API_KEY" in gemini.Provider(CFG, led).ready() and "cap" in gemini.Provider(CFG, budget.Ledger(0, path=TMP / "s0.json"), api_key="k").ready())
try:
    gemini.parse_json("I could not watch it")
    check("an answer that isn't JSON is a failure, not an analysis", False)
except gemini.Unavailable:
    check("an answer that isn't JSON is a failure, not an analysis", True)

# ---- the library ------------------------------------------------------------------
lib = Library(root=TMP / "library")
check("the starting library is version 1, every entry marked as a prior with no confidence number",
      lib.init() == 1 and len(lib.patterns) >= 50 and all(p["confidence"] is None and p["support"]["references"] == 0
                                                         and p["provenance"][0]["source"] == "editorial_prior" for p in lib.patterns.values()))
ids_ok = all(set(p["requires"]) | set(p["requires_any"]) | set(p["helps"]) <= set(__import__("creative_research.retrieve", fromlist=["FOOTAGE"]).FOOTAGE)
             for p in lib.patterns.values())
check("every footage tag a pattern names is one retrieval can recognise", ids_ok)


def analysis(rid, patterns):
    return {"reference": rid, "provider": "gemini", "model": "m", "analysed_at": "2026-12-14T00:00:00Z",
            "patterns": [p for p in clean["patterns"] if p["pattern"] in patterns]}


one = propose(lib, [analysis("yt:a", ["campus_gate_bookend", "music_out_when_she_speaks"])], {"yt:a": "ch1"}, CFG)
kinds = {p["id"]: p for p in one}
check("a known pattern seen in an analysis becomes a support proposal; an unknown one a new one",
      kinds["support:music_out_when_she_speaks"]["support"]["references"] == 1 and kinds["new:campus_gate_bookend"]["type"] == "new")
check("seen in one reference, a new pattern is only a candidate", kinds["new:campus_gate_bookend"]["recurring"] is False)
same = propose(lib, [analysis("yt:a", ["campus_gate_bookend"]), analysis("yt:b", ["campus_gate_bookend"])], {"yt:a": "ch1", "yt:b": "ch1"}, CFG)
two = propose(lib, [analysis("yt:a", ["campus_gate_bookend"]), analysis("yt:b", ["campus_gate_bookend"])], {"yt:a": "ch1", "yt:b": "ch2"}, CFG)
check("two videos by one creator are still not a recurring pattern; two creators are",
      same[0]["recurring"] is False and two[0]["recurring"] is True)
before = copy.deepcopy(lib.patterns)
check("proposing changes nothing in the library", lib.patterns == before and lib.version == 1)
v2 = accept(lib, two + [kinds["support:music_out_when_she_speaks"]], ["new:campus_gate_bookend", "support:music_out_when_she_speaks"])
d = diff(lib.at(1), lib.at(2))
check("accepting makes version 2 and the change is recorded",
      v2 == 2 and d["added"] == ["campus_gate_bookend"] and "support" in d["changed"]["music_out_when_she_speaks"]
      and lib.changes()[-1]["version"] == 2)
check("an accepted pattern still has no invented confidence number, and says what it rests on",
      lib.patterns["campus_gate_bookend"]["confidence"] is None and "2 analysed reference" in lib.patterns["campus_gate_bookend"]["confidence_basis"])
check("accepting nothing makes no version", accept(lib, two, []) == 2)

# ---- retrieval ----------------------------------------------------------------------
lib1 = Library(root=TMP / "library1")
lib1.init()
FOOT = ["University campus", "Coffee", "Studying", "Friends laughing", "Dance practice"]
out = retrieve("Make a fun realistic college vlog.", FOOT, "youtube", 240, None, top_k=6, library=lib1)
got_ids = [p["id"] for p in out["patterns"]]
check("the college request reads its footage and its intent",
      {"campus", "coffee", "studying", "friends", "laughter", "dance"} <= set(out["query"]["footage_tags"])
      and {"fun", "realistic"} <= set(out["query"]["intent_tags"]))
used = set().union(*(p["why"]["footage_matched"] for p in out["patterns"]))
check("the picks cover laughter, dance and studying, not one of them six ways",
      {"laughter", "dance", "studying"} <= used and out["style_profile"]["id"] == "style_realistic_college", str(got_ids))
quiet = retrieve("Make a fun realistic college vlog.", ["University campus", "Coffee", "Studying"], "youtube", 240, None, top_k=6, library=lib1)
quiet_ids = [p["id"] for p in quiet["patterns"]]
needs_people = {"group_energy_scene", "keep_the_imperfect_take", "freeze_frame_label", "performance_build", "dance_move_carries_location"}
check("without friends laughing or dancing, none of the patterns that need them come back",
      needs_people & set(got_ids) and not needs_people & set(quiet_ids), str(quiet_ids))
check("and the answer says which footage each left-out pattern lacked",
      any(r["id"] == "group_energy_scene" and "laughter" in r["why"] for r in quiet["left_out"]))
by_id = {p["id"]: p for p in lib1.patterns.values()}
for res in (out, quiet):
    have = set(res["query"]["footage_tags"])
    bad = [p["id"] for p in res["patterns"] if not set(by_id[p["id"]]["requires"]) <= have
           or (by_id[p["id"]]["requires_any"] and not set(by_id[p["id"]]["requires_any"]) & have)]
    check("no returned pattern needs footage that isn't there", not bad, str(bad))
short = retrieve("a quick fun reel", FOOT, "tiktok", 30, None, top_k=20, library=lib1)
long_ = retrieve("a quick fun vlog", FOOT, "youtube", 600, None, top_k=20, library=lib1)
check("a short gets the short-form rule and not the long-form one, and the other way round",
      "short_form_front_load" in [p["id"] for p in short["patterns"]] and "short_form_front_load" not in [p["id"] for p in long_["patterns"]]
      and any(r["id"] == "song_change_marks_chapter" for r in short["left_out"]))
no_freeze = retrieve("Make a fun realistic college vlog.", FOOT, "youtube", 240, {"avoid": ["freeze_frame"]}, top_k=20, library=lib1)
check("a technique the creator said to avoid is left out, and it was there before",
      "freeze_frame_label" in [p["id"] for p in retrieve("Make a fun realistic college vlog.", FOOT, "youtube", 240, None, top_k=20, library=lib1)["patterns"]]
      and "freeze_frame_label" not in [p["id"] for p in no_freeze["patterns"]])
check("the same question gives the same answer, as plain JSON",
      json.dumps(out, sort_keys=True) == json.dumps(retrieve("Make a fun realistic college vlog.", FOOT, "youtube", 240, None, top_k=6, library=lib1), sort_keys=True))
check("every pick says why, what it rests on and whether VibeCut can do it",
      all(p["why"]["parts"] and p["confidence_basis"] and p["vibecut"]["capability"] and p["restrictions"] for p in out["patterns"]))
empty = retrieve("make something", None, None, None, None, library=lib1)
check("with no footage read, it says so", any("no footage tags" in n for n in empty["notes"]))
rep = gaps.report(list(lib1.patterns.values()))
check("the gap report sorts every pattern once", sum(rep["counts"].values()) == len([p for p in lib1.patterns.values() if p["kind"] != "anti_pattern"]))
if rep["registry"]:
    check("a pattern resting on a technique VibeCut can't do is reported as cannot",
          "song_change_marks_chapter" in [p["id"] for p in rep["cannot"]])

# ---- the rubric ----------------------------------------------------------------------
ass = rubric.assess({**clean, "provider": "gemini", "model": "m"})
check("the assessment covers ten dimensions, judged or said not to be, with no single overall score",
      len(ass["dimensions"]) == 10 and ass["judged"] == 1 and ass["dimensions"]["typography"]["score"] is None
      and not any(k in ass for k in ("score", "overall", "total")) and "not a YouTube metric" in ass["label"])
popular = rubric.assess({**clean, "platform": {"view_count": "99999999"}})
check("a platform number in reach changes nothing in the assessment", popular["dimensions"] == ass["dimensions"])

# ---- the whole job ---------------------------------------------------------------------
shutil.rmtree(config.data_dir(CFG))
joblib = Library(root=TMP / "library-job")
joblib.init()
yt = youtube.Client(CFG, api_key="test-key", get=fake_get)
led = budget.Ledger(5.0, cfg=CFG)
POSTS.clear()
bad_id = "_dLebr6lcoA"
prov = gemini.Provider(CFG, led, api_key="g-key", post=fake_post(refuse={bad_id}))
rep1 = job.run(CFG, cap_usd=5.0, n=5, yt_client=yt, provider=prov, library=joblib, log=lambda s: None)
check("the founders' references are analysed first", rep1["analysed"][:2] == ["yt:edUaLEaKk8s", "yt:n7-R7cCDbg8"], str(rep1["analysed"]))
check("one that can't be opened is recorded with the reason and the run goes on",
      rep1["unavailable"] == [{"id": "yt:" + bad_id, "reason": "provider refused (403): video is private"}] and len(rep1["analysed"]) == 4)
man = sources.Manifest(cfg=CFG)
check("the manifest keeps who supplied each reference, on what basis, and what was done",
      man.refs["yt:edUaLEaKk8s"]["supplied_by"] == "founder" and man.studied("yt:edUaLEaKk8s")
      and man.refs["yt:" + bad_id]["unavailable"] and "Never reproduce" in man.refs["yt:edUaLEaKk8s"]["use"])
check("the pilot takes one video per creator from discovery",
      len({youtube.Candidates(CFG).rows[i]["channel_id"] for i in rep1["analysed"][2:]}) == 2)
check("the job leaves the library alone and fills the review queue",
      joblib.version == 1 and Library(root=TMP / "library-job").version == 1 and rep1["review_queue"] >= 2 and Queue(CFG).open)
n_posts = len(POSTS)
rep2 = job.run(CFG, cap_usd=5.0, n=5, yt_client=yt, provider=prov, library=joblib, log=lambda s: None)
check("a second run studies nothing twice", not set(rep2["analysed"]) & set(rep1["analysed"]))
rep3 = job.run(CFG, cap_usd=0.0, n=3, discover=False, library=joblib, log=lambda s: None)
check("with no key and no cap the job still runs, analyses nothing and says why",
      rep3["analysed"] == [] and "analysis not run" in rep3["stopped"] and rep3["spent_usd"] == led.spent)
os.environ["VIBECUT_CACHE"] = str(TMP)
try:
    config.data_dir(CFG)
    check("research data may not live inside the creator's cache", False)
except ValueError:
    check("research data may not live inside the creator's cache", True)
os.environ.pop("VIBECUT_CACHE")

# ---- exact measurement of a local file ----------------------------------------------------
if shutil.which("ffmpeg"):
    def make(path, lengths):
        cols = ["red", "blue", "green", "yellow", "white", "purple"]
        ins = []
        for k, s in enumerate(lengths):
            ins += ["-f", "lavfi", "-t", str(s), "-i", f"color={cols[k % 6]}:s=320x180:r=30"]
        f = "".join(f"[{k}:v]" for k in range(len(lengths))) + f"concat=n={len(lengths)}:v=1[v]"
        subprocess.run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", f, "-map", "[v]", "-pix_fmt", "yuv420p", str(path)], check=True)
    fast, slow = TMP / "fast.mp4", TMP / "slow.mp4"
    make(fast, [0.5] * 8)
    make(slow, [2.0, 2.0])
    mf = local.measure(sources.reference(str(fast), rights="made for this test"))
    ms = local.measure(sources.reference(str(slow), rights="made for this test"))
    med = lambda m: next(f["measure"]["value"] for f in m["findings"] if "Median shot length over" in f["statement"])
    check("eight half-second shots measure as half a second, two two-second shots as two",
          len(mf["shots"]) == 8 and abs(med(mf) - 0.5) < 0.07 and len(ms["shots"]) == 2 and abs(med(ms) - 2.0) < 0.07,
          f"{len(mf['shots'])} {med(mf)} {len(ms['shots'])} {med(ms)}")
    kept, _ = schema.check({"findings": mf["findings"]})
    check("a locally measured number is the one number kept as observed", all(f["basis"] == "observed" for f in kept["findings"]))
    try:
        local.measure(sources.reference("https://www.youtube.com/watch?v=edUaLEaKk8s"))
        check("local measurement refuses anything that isn't an authorized file", False)
    except ValueError:
        check("local measurement refuses anything that isn't an authorized file", True)
else:
    print("skip local measurement: no ffmpeg")

shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{len(failures)} failed" if failures else "\nall passed")
sys.exit(1 if failures else 0)
