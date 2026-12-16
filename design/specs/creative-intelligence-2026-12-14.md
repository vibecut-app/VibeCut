# Creative intelligence: audit, what changed, and the evaluation (2026-12-14)

Branch `feature/creative-intelligence`. Everything here was run on this Mac
with AI off (no credit was spent; no live model was called).

## 1. Audit: where creative decisions were made, lost or overridden

Verified in the code and by a trace of a real Make (`Job.trace`,
`GET /api/make/trace`), not from comments.

| # | Claim in the brief | Found |
| --- | --- | --- |
| 1 | `make.py` disables `story.plan()` when references, styles or vibes are given | **True.** `if use_ai and oai.enabled() and not styles and not vibe and not fp.get("refs_used")`. A reel, a trendy vibe, a recipe or a learnt style each switched the AI planner off. |
| 2 | `is_vlog()` disables vlog editing with references | **True.** `fmt != "short" and not fp.get("refs_used")`: with any reference the beat sheet, scene grammar, phrase fitting, natural-sound levels and teaser all go, and the reel picker cuts instead. |
| 3 | `story.py` gives one frame per candidate shot | **True.** One index still per rough-cut shot, low detail, plus labels. The planner never sees a clip over time. |
| 4 | Source seconds are picked by heuristics even with the AI planner | **True.** The planner chooses shots, order, a job and a length; `select.window` then cuts "N seconds before the busiest second", and the beat fitter, taste pick and smoother move it again. Nothing knew where a sentence starts. |
| 5 | AI failure falls back to generic rules | **True, but said**: the reply reports it. The fallback was the old rules cut. |
| 6 | Creative modules are exclusive or overwrite each other | **True.** AI chapters xor references xor vlog grammar; the taste pick re-orders and re-times; "Smoother cuts" moves windows up to 2 s; "From your profile" restyles every cut; a trendy vibe replaces the look and "Cut it like". |

Also found: a clip whose sound failed to read once was cached as silent for
good (24 of the 42 real clips), so every later edit played them mute.

The root cause under all six: **Make never produced an edit decision**. Its
unit was "the best window of a clip", and each later stage re-decided it.

## 2. What changed

- `reading.py`: a clip as moments over time. Sentences with their seconds
  (Apple's on-device recogniser, cached), laughs, movement starting and
  settling, looks to the lens, sharp sounds, pauses → `moments` (talk /
  laugh / action / hold / whole) with in and out points that follow them.
  Nothing invented: a moment is only what a reader measured.
- `cutplan.py`: the edit decision list. Scenes → shots with exact source in
  and out, what the shot's own sound does, how it joins the next, words,
  `punch`, `hold`; the music's entry, exits, drop and level. `check` holds it
  to the footage (no unfilmed seconds, none twice, no cut inside a word),
  `ops` carries it out with existing board operations. No later stage
  re-cuts it; a free cut may drift ≤ 0.2 s onto the beat.
- `direct.py`: a director with no model, five directions (Personality vlog,
  Cinematic diary, Day in my life reel, Chaotic Gen Z vlog, Minimal
  lifestyle) plus "Directed for you" (picks one from the footage). Listed in
  the Make popup's vibe picker; "Classic vlog" is still the old Make.
- AI and references together: with AI agreed, the model directs from every
  clip's filmstrip and events, briefed with the direction *and* the
  reference's principles; a failure hands over to the rules and says so.
- `knowledge.py`: optional reference-research provider
  (`design/specs/creative-knowledge-interface.md`).
- `screening.py` + `POST /api/screen/revise`: the rendered file is watched,
  and what a timeline operation can answer is fixed once, as one Undo.
- Reference research: `design/research/references/2026-12-14-creator-references.{json,md}`.

## 3. Renderer capabilities (audited, not changed)

| Wanted | Exists | Used by a directed cut |
| --- | --- | --- |
| Keyframed zoom | `punch` (linear push over the shot, ±25%) | yes, only on a jump cut |
| Position / scale animation | no general keyframes; `aim` is one window per shot | no |
| J and L cuts | `set_join carry_in / carry_out` (needs footage past the cut) | yes |
| Original audio kept, per-shot level | `set_shot gain / mute` | yes, levelled per shot |
| Music ducking | `set_music duck` (level per stretch) | yes: entry, exits, under talk |
| Room tone | no | no |
| Freeze frame | `freeze_frame` | yes, only after a laugh (chaotic) |
| Speed changes | `set_shot speed` | no |
| Text animation, several layers | captions + graphics, drawn in the browser | captions only |
| Captions off faces | export of other-frame versions only | no |
| Sound effects | `sfx` pack | no (off unless the creator turned it on) |

HyperFrames / Motion Canvas were not evaluated: another agent owns
`claude/hyperframes-graphics`, and nothing here was blocked by the renderer.

## 4. Evaluation

`design/eval/creative_eval.py`, on the one real shoot on this Mac (42
clips, 486 s filmed, a college day; it has talk, laughs and b-roll). Same
footage, same 59 cached songs, same target length. **All numbers are
automated measures. No person has judged these videos.**

Vertical vlog, asked for 90 s:

| | Old Make | Directed for you (picked Personality) | Cinematic | Day reel | Chaotic | Minimal |
| --- | --- | --- | --- | --- | --- | --- |
| Shots / seconds | 27 / 83 | 35 / 74 | 28 / 69 | 30 / 34 | 36 / 51 | 27 / 69 |
| Median shot | 3.0 s | 1.7 s | 2.3 s | 0.9 s | 0.9 s | 2.6 s |
| Unevenness (cv) | 0.52 | 0.69 | 0.35 | 0.69 | 0.76 | 0.36 |
| Runs of 3+ quick shots | 0 | 1 | 0 | 4 | 2 | 0 |
| Talk kept | 27 s | 51 s | 11 s | 12 s | 30 s | 7 s |
| Sentences kept whole / cut into | 7 / 4 | 15 / 0 | 7 / 0 | 6 / 0 | 13 / 0 | 4 / 0 |
| Seconds shown twice | 11.6 | 0.4 | 0 | 0 | 0.1 | 0 |
| Music level changes | 8 | 6 | 5 | 4 | 7 | 6 |
| Punch-ins / held frames | 0 / 0 | 2 / 0 | 0 / 0 | 0 / 0 | 2 / 3 | 0 / 0 |
| Invalid operations | 0 | 0 | 0 | 0 | 0 | 0 |
| Time to make | 137 s | 16–22 s (137 s the first time, hearing the speech) | 16 s | 27 s | 21 s | 13 s |
| AI cost | $0 | $0 | $0 | $0 | $0 | $0 |

Short, asked for 45 s: old Make 24 shots in 21 s, 0 sentences whole and 6
cut into, music at one level; "Directed for you" picked Chaotic: 32 shots in
40 s, 10 whole and 0 cut into, 7 music level changes, 3 held frames.

Rendered and screened (`screening.py` on the exported file; the first
four were made before the last two fixes; the last row is the cut as it is now):

| File | Cuts inside a word | Sentences cut off | Voice lost under music | Other |
| --- | --- | --- | --- | --- |
| Old, vertical vlog (83 s) | 4 | 0 | 4 | one shot's own sound not in the mix |
| Directed, vertical vlog (72 s) | 0 | 2 (fixed since) | 1 | music out of the way 61 s of 72 |
| Old, short (21 s) | 5 | 1 | 1 | music at one level; ending stops |
| Directed, short (39 s) | 0 | 1 (fixed since) | 2 | ending stops (fixed since) |
| **Directed, vertical vlog, final (74 s)** | 0 | 0 | 1 | music out of the way 63 s of 74; 4 of 6 sound carries became plain cuts (clip not filmed long enough past the cut) |

No render failed. Render time is the export's own: about 7 minutes for a
72 s video from 4K phone clips on this Mac (the old short took 28 minutes
because of its per-shot push-ins).

Test cases the brief asked for, and what was actually covered:

- Lifestyle vlog, short-form reel, dialogue-heavy: the real shoot, above.
- No speech: synthetic only (`tests/test_direct.py`: with nobody talking,
  auto picks Minimal or Cinematic and Personality opens on something else).
- Dance / action: **not tested.** There is no such footage on this Mac.
- Reference similarity: **not measured.** The references were read on their
  openings only (YouTube refused the long downloads part-way).

## 5. Limits

- One real shoot. Every weight and length in `direct.py` is a prior.
- Not run against a live model: `cutplan.ask` is tested with stand-in
  replies only. Its cost estimate (`cutplan.estimate`) is a guess.
- The cinematic and minimal cuts are still even (cv about 0.35); the
  references of that kind run 0.45 and up.
- Auto picks by counting clips with talk; it knows nothing about dance.
- A directed cut has no teaser title, no place lines, and skips the taste
  pick, so the "Which do you like better?" cards are not dealt after it.
- The Make popup hides "Cut it like" while a direction is picked, so a
  reference reel meets a direction only through Remix, Your style or the API.
- No UI for the trace, the screening or the revision (API only).
- "Voice lost under music" still fires once or twice: the music's duck under
  talk is a prior (0.08) and phone speech is quiet.
- Captions on a directed cut are her own short spoken lines as the
  recogniser heard them; a misheard word would go on screen.
- Chaotic and minimal have no measured reference (downloads refused).

## 6. Integration

- Branch `feature/creative-intelligence`, from `origin/main` 7b08ff0. No
  migration, no new dependency, no frontend change.
- Public API: unchanged requests keep working. Added, all optional:
  `POST /api/make {cut}`; `trend: "dir:<style>"` (or `dir:auto`) on
  `/api/brief/auto` and Make; `GET /api/make/package`, `GET /api/make/trace`,
  `POST /api/screen`, `POST /api/screen/revise`. `/api/brief/setup` `trends`
  now lists six more entries.
- `VIBECUT_DIRECTOR=0` turns the directed path off entirely.
- To make "Directed for you" the default instead of Classic: in
  `app.api_make`, use `direction = direct.style_of(style.get("trend")) or direct.AUTO`
  when no trendy vibe is picked. Not done: that is the owner's call, after
  watching the files.
- The research engine plugs in through `knowledge.set_provider` or a
  `knowledge.json` (see the interface spec).
- Tests: `tests/test_reading.py`, `test_cutplan.py`, `test_direct.py`,
  `test_knowledge.py`, `test_screening.py`, `test_audiomix.py`; unchanged and
  passing: `test_make.py`, `test_format.py`, `test_defaults.py`.
