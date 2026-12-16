# Creative Research Engine

Studies how good human editors cut and hands the editing agent general,
reusable strategies for the footage a creator actually has. Standalone: it
imports nothing from the app except two read-only lookups (the capability
registry in `web/backend/techniques.py`, and `cutgrammar`'s decoder for
measuring an authorized local file), and it changes nothing in the editor.

```
discover (YouTube Data API)  ->  candidates          research folder, expires in 30 days
founders' links, local files ->  manifest            who supplied it, on what basis, what was done
analyse (Gemini on the URL)  ->  analyses            findings marked observed / approximate / interpretation / unavailable
propose                      ->  review queue        a person accepts or rejects
accept                       ->  library vN          creative_research/library/, versioned, with a change log
retrieve_editing_patterns()  ->  JSON for the editing agent
```

## Where it stands (2026-12-14)

**Built and tested** (`python tests/test_creative_research.py`, 70 checks,
against stand-ins; nothing is called or spent): discovery, the analysis
schema and provider, exact local measurement, the library with versions and
a review queue, retrieval, the rubric, the research job, the CLI.

**Not run live.** The machine it was built on has no `YOUTUBE_API_KEY` and
no `GEMINI_API_KEY`, so:

- No video has been analysed. The three founder links are in
  `library/founders.json` and are first in line; there are **no
  observations about them** anywhere, because none were made.
- No candidates have been discovered. The plan for the first run is 45
  searches (15 categories x 3 orderings) of the 100 a day allowed.
- The library is **version 1: 58 editorial priors**. General editing
  practice written down by the engine's author, each marked
  `source: editorial_prior`, `confidence: null`, zero supporting
  references. They are not findings. They give retrieval something honest
  to return and give analysis names to confirm or contradict.
- The Gemini request follows the official guide as read on 2026-12-14 (the
  Interactions API). Its reply's usage fields aren't documented there, so
  until a first live call shows them, cost falls back to the estimate and
  is marked `estimated`.

### To run it live

1. A Google Cloud project with **YouTube Data API v3** enabled; its key as
   `YOUTUBE_API_KEY` in the environment.
2. A **Gemini API** key as `GEMINI_API_KEY` in the environment. (On the
   free tier the provider may use what is sent to improve its products;
   the paid tier does not. Public YouTube videos only either way.)
3. A cap: `python -m creative_research run --cap 5 --n 8`.

Keys are only ever read from the environment. No file here holds one and
the CLI never prints one (`status` shows only whether each is set).

## Cost and runtime

Prices from Google's pricing page on 2026-12-14, in `config.default.json`
(`gemini-3.8-flash`: $0.75 in / $3.75 out per million tokens until
2026-12-31, then double). One reference = the whole video at 1 frame a
second, plus its first 45 s again at 5 frames a second.

| Video | Expected | Worst (what the cap is held to) |
| --- | --- | --- |
| 1-minute short | $0.17 | $0.29 |
| 10-minute vlog | $0.29 | $0.40 |
| 20-minute vlog | $0.42 | $0.53 |
| 40 minutes (the longest read) | $0.68 | $0.80 |

- **Pilot of 8** ten-minute videos: about **$2.30**, at most $3.25. Without
  a YouTube key the lengths aren't known and each is priced at 40 minutes:
  about $5.50. The default cap is $5.
- Much of that is the answer and the model's thinking (15,000 tokens
  allowed, a prior). The guide says the YouTube URL feature is free of
  charge while in preview; the engine prices it as paid anyway.
- **Discovery is free** but rationed: 45 of the day's 100 searches, plus
  about 45 quota units of 10,000.
- **Runtime** (not measured: no live run): discovery about 90 requests, a
  minute or two. Analysis is one request per pass, 10-minute timeout each;
  expect a few minutes a video, so 20-40 minutes for the pilot, in sequence.
- Local measurement of an authorized file is free and runs at roughly the
  speed `cutgrammar.media.load` decodes.

Every call is reserved at its worst price before it is sent
(`budget.Ledger`); a call that could pass the cap isn't made. The ledger
(`spend.json`) outlives a run.

## What keeps it inside the platforms' rules

| Rule | Where |
| --- | --- |
| YouTube API data refreshed or deleted within 30 days (Developer Policies III.E.4.d) | `youtube.Candidates`: `fetched_at`, `refresh()`, `purge()`; every `run` purges first. Candidates live in the research folder, never the repo |
| No new or derived metrics from API data (III.E.4.h) | View, like and comment counts are stored as returned under `platform` and nothing computes from them. No ratio, score, rank or size tier exists anywhere |
| Our judgement kept apart and labelled | `rubric.py` reads only an analysis; its label says "not a YouTube metric"; there is no overall score |
| Views are not quality | `found_by` records which ordering surfaced a video. Nothing else follows from it |
| No copies of audiovisual content (III.E.1.a), no scraping (III.E.6) | Nothing is downloaded. Gemini is given the public URL. No yt-dlp here |
| Say YouTube is the source (III.F.2) | `source: "YouTube Data API"` and the watch link on every candidate; the CLI prints both with the Terms link |
| Private, unlisted, live, made-for-kids | Never candidates; a video Gemini can't open is recorded with the reason and the run goes on |
| Instagram Reels | Only as a local file with a rights statement, or media from an authorized API. A Reel link alone is recorded as "needs an authorized file" |
| Research apart from user media | `$VIBECUT_RESEARCH` (default `~/.vibecut-research`); refuses to sit inside `$VIBECUT_CACHE` |
| No training on third-party video | Nothing here trains or fine-tunes anything. The library is text we wrote or reviewed |
| Technique, not a creator's work | The prompt forbids quoting speech, captions and lyrics and naming creators or songs; `schema.check` cuts long quotes; every pattern carries its restriction |

Two readings of the policy worth the owner's eye: (1) the policy text read
doesn't say whether a bare video id counts as API data, so discovered ids
are treated as if they do (they expire with the candidate; only links
people gave us are kept in the repo). (2) Showing API data in a product
would need the YouTube Terms link and branding; this engine only shows it
in a terminal to the person running it.

## For the editing agent

```python
from creative_research import retrieve_editing_patterns

out = retrieve_editing_patterns(
    user_intent="Make a fun realistic college vlog.",
    footage_analysis=["University campus", "Coffee", "Studying", "Friends laughing", "Dance practice"],
    target_platform="youtube",
    target_duration=240,
    user_preferences={"prefer": [], "avoid": ["freeze_frame"]},
    top_k=5,
)
```

`footage_analysis` may be a string, a list of labels, or a dict (values are
read as text; `{"tags": [...]}` is taken as given; `{"talk_to_camera":
true}` counts). Free, instant, no network, no model. The answer:

```json
{
 "query": {"intent_tags": ["fun", "realistic", "story"],
           "footage_tags": ["campus", "coffee", "dance", "friends", "laughter", "movement", "reaction", "rehearsal", "studying"],
           "platform": "long"},
 "library_version": 1,
 "patterns": [
  {"id": "keep_the_imperfect_take", "kind": "editing_pattern",
   "trigger": "a stumble, a failed attempt or someone breaking into laughter was filmed",
   "goal": "show a person, not a performance",
   "operations": ["keep the mistake and the recovery", "cut just after the recovery, not before", "no music sting"],
   "avoid_when": ["the person would be embarrassed by it"],
   "score": 0.783,
   "why": {"footage_matched": ["dance", "friends", "laughter"], "intent_matched": ["fun", "realistic"], "parts": {"...": 0}},
   "confidence": null,
   "confidence_basis": "unmeasured: editorial prior, not yet seen in an analysed reference",
   "support": {"references": 0, "creators": 0},
   "vibecut": {"capability": "can", "direction": "personality",
               "techniques": [{"id": "keep_the_laughs", "does": "can", "ops": []}]}}
 ],
 "style_profile": {"id": "style_realistic_college", "...": "..."},
 "anti_patterns": [{"id": "anti_cut_off_the_laugh", "...": "..."}],
 "left_out": [{"id": "dialogue_scene_two_sides", "why": "footage lacks dialogue"}]
}
```

For that request with `top_k=6` the picks are: keep the take that went
wrong (the laughing), rehearsal builds to the take (the dance), cut on the
look (the friends), compress the long sit (studying), a burst then a hold
(movement), three details make a ritual (the coffee); the style is
"Realistic college life". Each pick lowers the others resting on the same
footage, which is why "arrive in the middle of the laugh" and "freeze and
label" come after these rather than beside the first. Take the campus-only version of the same footage
(no friends, no dance) and none of the people patterns come back, each
listed under `left_out` with the footage it lacked.

How to use it without coupling:

- **A planner with a model** (cutplan written by AI): put `patterns[*]`'s
  `trigger`, `operations` and `avoid_when`, and the `anti_patterns`, in the
  prompt as conditional strategies. Use only those whose
  `vibecut.capability` is `can` or `near`; say `near`'s limit.
- **The rules director** (`direct.py`): `vibecut.direction` is the closest
  of its styles (`personality`, `cinematic`, `dayreel`, `chaotic`,
  `minimal`) as a hint, and `style_profile.vibecut.direction` is a
  candidate for `pick_style`. Nothing here calls into it.
- **A check on a finished plan**: each anti-pattern carries `signals`
  (e.g. "shot lengths within 20% of each other", "music gain constant")
  that a plan can be held against.
- `confidence` is null until analyses support a pattern; never treat the
  score as one. `score` only orders this answer.

## What VibeCut is missing (library v1 against the capability registry)

`python -m creative_research library gaps`. Of 51 patterns (anti-patterns
aside): 29 rest only on techniques the registry says VibeCut **can** do,
17 on one it does only **nearly**, 2 on one it **cannot**, 3 are planning
judgement with no single operation.

Cannot:
- **A new song for a new part** — one song per video today.
- **End on a callback** — nothing knows which shot is the goodbye, or can
  match the last frame to the first.

Nearly (the missing piece, in the registry's words):
- **Match cuts** (match cut on an action, one dance move across places,
  before/process/reveal): finding two shots whose movements line up.
- **Jump cuts outside talk** (personality style, tightening talk).
- **Knowing a travelling shot** from any other (bridges between places).
- **Asking for more close shots** than the picker would choose (three
  details make a ritual, establish then inhabit, the meal's first bite).
- **A sign-off** (a day with a shape, goal-obstacle-result).
- **Drawn annotations** made for this video (nothing is generated).
- Her **thoughts and written narration**: left to her on purpose.

Read "can" narrowly: the operations exist. Whether Make *chooses* to
freeze on a face after a laugh, or to arrive in the middle of one, is the
planner's decision, and the things most likely behind the
"Apple Memories" look are the conditional ones no operation covers: length
following what is in the shot, music stepping out under speech, a burst
against a hold, a cold open, and the seven anti-patterns. Those are where
the editing agent should look first. This list comes from priors plus the
registry; it becomes evidence only after the pilot.

## Commands

```bash
python -m creative_research status
python -m creative_research discover --dry-run            # the searches a run would make
python -m creative_research discover --topic "silent vlog" --duration medium --lang ja --order date --after 2026-06-01T00:00:00Z
python -m creative_research discover --creator <channel id>
python -m creative_research candidates [--refresh | --purge]
python -m creative_research add <youtube link | file> [--rights "who allowed it, for what"]
python -m creative_research estimate --n 8
python -m creative_research run --cap 5 --n 8             # discover, analyse, propose
python -m creative_research measure clip.mp4 --rights "my own video"
python -m creative_research assess yt:<id>
python -m creative_research review [list | accept <id>... | reject <id>...]
python -m creative_research library [show | changes | diff 1 2 | gaps]
python -m creative_research retrieve --intent "..." --footage "campus, coffee, friends laughing"
```

Scheduling later: `run --cap <usd>` is safe to repeat (it skips what was
studied, purges expired candidates, and stops at the cap or the day's
search allowance), so a cron line or a scheduled task is enough. It never
changes the library; that takes `review accept`, which makes a new version
with its line in `library/changes.jsonl`.

## Files

| | |
| --- | --- |
| `config.py`, `config.default.json` | settings; where research data lives; keys from the environment |
| `categories.py` | the fifteen kinds of video and how each is searched |
| `youtube.py` | discovery, quota, the 30-day rule |
| `sources.py` | what a reference is and whether it may be analysed; the manifest |
| `schema.py` | the six levels, the four kinds of statement, the check, the prompt |
| `gemini.py` | the provider: YouTube URL or authorized file, passes, estimate |
| `local.py` | exact shot lengths of an authorized local file |
| `budget.py` | the spending cap |
| `rubric.py` | ten dimensions, scored with reasons, never from platform numbers |
| `seed.py`, `library.py`, `library/` | the library, its versions, proposals, the review queue |
| `retrieve.py` | `retrieve_editing_patterns` |
| `gaps.py` | the library against VibeCut's capability registry |
| `job.py`, `__main__.py` | the research job and the CLI |

## Known limits

- Retrieval reads English words into tags; the tables are small and by hand.
- Weights and thresholds in `retrieve.py` are priors. No embeddings: there
  is nothing yet to measure a benefit against.
- A model's pattern names won't line up by themselves: two analyses may
  name one technique two ways. The reviewer merges them; nothing automatic
  does.
- "Established and lesser-known creators" is approached only through the
  platform's own orderings (view count, date, relevance). Channel size is
  not read, because sorting creators into tiers by it would be a derived
  metric.
- Gemini model ids and prices move; they are settings, not code.
