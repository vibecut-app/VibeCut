# VibeCut — working notes for Claude

Start with @CLAUDE.team.md: how the team works, the security and money
rules, sarah's Mac and where things stand. This file is the product's notes.

Read this before touching anything. It carries the decisions that are
already made, so they don't get relitigated every session.

## What this is

A tool that turns fragmented footage into something worth watching.
Target user: a vlogger who films 100 clips on a trip and cannot face
editing them. Not agencies, not ad teams, not performance marketers.

## The bet

Whether a vlog is *beautiful* is not computable. But most of what makes
amateur footage read as amateur is craft nobody taught the person holding
the camera — and craft is measurable.

Rough split of what drives the impression:

| Share | What | Automatable |
| --- | --- | --- |
| 40% | Hard constraints: exposure jumps, loudness, subtitle over a face | yes |
| 30% | Editing grammar: J/L cuts, cut on motion, 180° rule, shot size | yes |
| 20% | Surface consistency: one LUT, one font, fixed subtitle position | yes |
| 10% | Taste: what to include, where the emotion goes | **no — left to the user** |

The promise to a user is therefore *not* "this will be beautiful." It is
**"this will have no amateur tells."** Don't let the copy drift past that.

## Status

**Development protocol (sarah, 2026-12-06).** Work runs in cycles
(inspect, diagnose, plan, implement, run, evaluate, debug, retest, document)
in the priority order of her protocol, section 15. The audit and the map are
in `ARCHITECTURE.md`; open work in `TASKS.md`; the end-to-end benchmark
(`python -m bench.e2e`, real clips through import, Make, export and the
rendered-file check; `--ui` exports through the real app in headless
Chromium so captions are drawn, and `bench/critic.py` scores the file
against the pros) in `BENCHMARKS.md`; what was tried in `EXPERIMENTS.md`;
known defects in `KNOWN_ISSUES.md`; decisions in `DECISIONS.md`. Never claim
a feature works without a test or a benchmark run behind it.

- `cutgrammar/` — measurement. Built, tested, uncalibrated.
- `cutfix/` — acts on the measurements. **Not built. Do not start yet.**
- `storyline/` — proposes several edits from one shoot. Not built as a
  module; v1 axis enumeration (time / place / subject, no LLM) lives in
  `web/backend/storyboard.py`.
- `taste/` — the taste model (sarah, 2026-10-21: "a learnable model that
  iterates and improves", read the way a pro editor reads a cut): reference
  vlogs described shot by shot, a scorer trained on real edits against
  damaged copies, Make weighs a few one-change versions with it and keeps
  at most one change per part (opening / rhythm / order / ending;
  `web/backend/tastepick.py`). Trained 2026-10-21 on her Mac (24 long vlogs /
  8 creators: 90% real-vs-damaged on unseen creators; 28 shorts / 12
  creators: 85%; both past `MIN_LOCO`, so Make uses them). 2026-10-23 (her
  Build it): new readings for talk left running and swapped shots
  (`longest_hold`, `talk_longest`, `flow_seen`, `continuity`,
  `music_under_talk`); retrained here: 93% / 85%; cold openings and endings
  are still not caught (half the pros open on an ordinary shot). 2026-10-24:
  20 more creators, mostly American (50 long / 20 creators: 92%; 37 shorts /
  17: 87%; better on the creators it knew, see the README). **Which do you
  like better?** (sarah, 2026-10-21; `web/backend/prefer.py`,
  `PreferCards.tsx`, `/api/prefer`): under the made video up to 3 cards
  play two versions one change apart; a pick refits her layer
  (`taste/model.py` `PICK_STEP`) and, while the video is untouched since
  Make, lands as one undoable turn. A turn the app adds by itself after Make
  (a profile's captions or transition) isn't a change: register its text in
  `app.REDRESS` and the picked version gets it too, inside the pick's turn
  (#47's "From your profile" needs that one line when the two meet).
  `tests/test_prefer.py`. Every threshold
  a prior. See `taste/README.md`. **Where to cut** (`taste/cuts.py`, sarah
  2026-11-19 "Do the MIT learn to cut"; Learning to Cut's method, MIT,
  method only): pros' real cut points vs the other moments of the same shot,
  read from what a clip has at Make time (voiced intervals, laughter, the
  once-a-second movement), never where in the shot a moment sits; ranked by
  a conditional logit per side, tested leave-one-creator-out against the
  busiest-second rule (`wins`). `taste.collect --only cuts` on her Mac.
  First run (2026-11-19, 87 vlogs / 32 creators): the cut out won (56.9%
  vs 54.6% for the better rule, +0.6 to +4.0 points), the cut in didn't;
  so `select.window` slides the rule's window ≤ `NUDGE` 1 s to where the
  pros cut out (`place`, only for clips with a voice reading;
  `VIBECUT_CUTS=0` = the rule). `tests/test_cuts.py`.
  **The taste network** (`taste/net.py`, sarah 2026-12-03; merged here
  2026-12-07): a small numpy network over every shot plus the 54 readings,
  trained on pairs (broken copies, likes, ordinary and small vlogs, her
  marks, her picks), the pretrained eye (`taste/eye.py`, SigLIP 2) on her
  Mac only. Its unseen-damage test holds opposite damages out together
  (`DAMAGE_FAMILIES`; split, it measured the opposite's leak). Round 2:
  level with the old scorer (long 91 vs 93% on known damage, 58 vs 53% on
  new; shorts level), so Make and the critic keep the old one and
  `bench/critic.py` reports the network beside it. `tests/test_taste_net.py`,
  `tests/test_damage_groups.py`.
  **What editors keep of a clip** (`taste/tutorial.py`, sarah 2026-11-24
  "build 1": "learn and imitate how humans edit"): screen recordings of
  editors at work (`data/tutorials.csv`, 43 on YouTube / Bilibili). The
  preview window is found, its playbacks are read, and the finished vlog is
  matched back to them (`pairs.align`), giving each clip's kept and
  left-out seconds and the clips dropped. A scorer of which window to keep
  (movement / subject / edge, never position, never the rule's distance)
  must beat the rule, the middle and chance on unseen creators; once
  trusted, `select.window` lets it pick the part of the clip. Since
  2026-11-29 (her "continue building this") every look at a clip is read
  onto its clock (on its own, or the timeline played through), the report
  says how the editors worked (looks, watching it back, the vlog's order
  against the order clips were first played, how far Make's rule cuts in
  from them), and `python -m taste.tutorial show` draws a session as a
  replay (`taste/replay.py`, numbers only, the rule's window dashed beside
  the editor's). Her first run (2026-11-29) found the host on camera as the
  preview; since then (record version 3) a viewer is a rectangle whose
  picture changes all at once inside a still frame, up to three viewers
  (source + program), "away" per viewer, the host's talk trimmed off a
  shown vlog, and a description's "final vlog" link tried as the posted
  vlog (`collect.final_link`). Her rerun (2026-12-01, 40 of 43 fetched)
  gave clips from 4 only; most said the finished vlog wasn't found. Record
  version 4: the timeline played through is followed in each viewer on its
  own and across a gap that opens on a cut (a shot too short or too still
  to read as play, `GAP_S`), a still shot with something moving in 3% of
  it is play, not a pause (`MOVE_SHARE`), the six longest runs are tried, playbacks
  shown at the same time are never matched to each other, slower speeds
  are tried (a recording sped up up to 8x), and every stretch tried is
  checked for how much of it the preview showed (`how_seen`: in the
  playbacks / at all / nearly), so a failure says why (`why`, also counted
  in the report). Recordings are downloaded whole (the ffmpeg-cut
  download stalled on YouTube and failed on Bilibili), and
  `taste.collect --only tutorials --ids T001,T006` re-reads chosen ones.
  `tests/test_tutorial.py`.
  **A network that keeps learning** (sarah 2026-12-03, "Build"; `taste/
  net.py`, `eye.py`, `review.py`, `nightly.py`; README section of that
  name): a pretrained eye (SigLIP 2 on her Mac, numbers per shot only)
  under a small judge trained by gradient descent on pairs (broken, likes,
  ordinary, small, her review marks ×3, her card picks, VibeCut's own
  edits), knobs in `taste/net-settings.json`, each round scored on unseen
  creators against today's model in `taste/rounds/`. The collector
  searches YouTube itself and lists each creator's weakest vlog; a launchd
  job runs it all nightly; her Good / Not good on its top picks is
  Profile › Teach the taste model (`#/taste-review`). The taste work may
  use PyTorch (her decision, 2026-12-03); the app stays numpy. Make
  doesn't use the network yet. `tests/test_taste_net.py`. **The paid
  teacher, pilot first** (sarah 2026-12-07: "Use open ai key pilot
  first"; `taste/teacher.py`, README section of that name): GPT on her
  own OpenAI key is asked 50 times which of two cuts is better edited, a
  pro's real stretch or a damaged copy (contact sheets + the shot list,
  sides at random), under a $3 cap for the whole pilot that she types yes
  to in Terminal; nothing of the videos is kept. Her run: 37 of 45 right
  (82%), every sure answer right, $0.78. **The full run**
  (`taste/teacher_pairs.py`) asks about two real vlogs instead, each pair
  both ways; only a pick made both times, sure both times, becomes a
  lesson (net task `teacher`; `python -m taste.net compare teacher` says
  whether it helps). Her pick (2026-12-07, "Half price"): 500 pairs on
  OpenAI's slower half-price lane (`--flex`), ~$8.50, cap $13.
  `tests/test_taste_teacher.py`,
  `tests/test_taste_teacher_pairs.py`.
- `web/` — the app (FastAPI + Vite/React). Built at the user's explicit
  request despite the "no web UI" non-goal below; scope is deliberately one
  path: **Projects → Footage → (style questions) → Story → Export**, the rough trim automatic
  (Phase 1 baseline, 2026-09-28; audit, parity matrix against Vyra and the
  plan in `design/specs/phase1-baseline.md`). The stage shown is *derived*
  from project state (`web/frontend/src/stage.ts`), never set by hand.
  Projects persist on disk (`web/backend/projects.py`: clip ids, turn log,
  workflow, cut overrides, brief, exports) and survive restarts; the
  middleware saves after every mutating request. A new video starts from
  its clips on the home page (drop or choose, see the row, remove any,
  Create; `drop.handOff` carries them into the project), and asks for no
  name: it is "Project N", numbered in the order videos were made
  (`projects.next_number`; sarah, 2026-12-09: "project 1 2 3 4 instead of
  dates"; older date-named ones are renumbered once at start,
  `number_unnamed`) until the creator renames it. The Footage page is
  two stacks, Kept / Left out, dealt as clips are read (`Footage.tsx`). Two levels inside Story:
  **Story** (parts and shots, no timecodes) and **Frames** (the precise
  timeline). Select, then act; no jargon in the UI. One design system
  (`web/frontend/src/ui.tsx`); the old Creative-tools page and its four
  "coming soon" cards are gone (see `web/feature-roadmap.md`). What the
  machine can't do (no key, not macOS, no yt-dlp) is stated where the action
  would be, never hidden. Home is as bare as it can be (sarah, 2026-10-06:
  "as simple as possible"): "Good morning / afternoon / evening, <profile first name>.", then
  "Start with your clips", "Drag clips / folder here", Add clips + Add folder (a
  browser picker can't take both; a phone version only needs Add clips).
  **Since 2026-12-10 (Focal plane, see CLAUDE.team.md) Home is the
  creator's studio**: the newest film with footage shown large on a field
  of its own picture (blurred and dimmed, a fine point grid over it), held
  in viewfinder brackets, a line on where it stands, its length / scenes /
  clips in mono, Continue editing, New film, Add a folder; then "Your
  films" with a New film tile first. Since 2026-12-16 (Day to night) the
  film sits in a camcorder frame on a warm night with an amber glow, and
  "Your films" is a shelf of taped prints on paper. The notes below on the
  gold look and the serif describe the earlier Home.
  Home wears the landing page's look (sarah, 2026-11-09: it "doesn't match the
  aesthetics of the landing page", then "all five" of five ideas): `.on-video`
  dark with film grain and a gold glow, the greeting as a big serif headline
  with an italic "What did you film?", the landing's gold `Btn` (Add clips,
  Create) and outline (Add folder), the drop box a hairline frame with crop
  marks (`Ticks`) and no line under it (sarah took "Runs on your Mac · No
  upload · Nothing generated" off the same day), the logo (`Mark`) in the top bar, "01 — Your recent videos" as a
  `Label`. Those four are exported from `Landing.tsx`. The editor stays bright.
  Under the box, **Your recent videos** (sarah, 2026-10-27; `web/backend/
  recent.py`, `tests/test_recent.py`): every video upright and whole on a 9:16
  card, the picture filling it, where it stands · its length, name and date
  over the bottom; tapping the card opens it, Share sits on the picture once
  an export's file is still where it was saved, ⋯ renames or deletes. The
  picture (2026-11-09, sarah: "so blurry ... a really ugly cover"; the
  216 px index thumbnails were blown up and padded with a blurred copy): the
  clearest of the edit's first `OPENING` 3 shots by the indexer's best-frame
  `quality`, at its `best_t` when the edit keeps it (`recent.pick_still`,
  kept on the snapshot as `still`), read from the original clip big enough to
  cover a 540 × 960 card (`FIT`, ≤ 1280, never enlarged), HDR toned by
  `media.to_sdr` as the thumbnails are, cached under `posters/`
  (`/api/projects/{pid}/picture`). A cover the creator chose to post with
  takes the card instead (`video.chosen`, a frame of the export at that
  moment, same size); a clip that has moved falls back to the export's frame
  at the hook's middle (`poster_t`), then the old thumbnails.
  Share opens the project (the words, credit and cover are read from it) and
  takes the export up again from its record when the job is gone after a
  restart (`recent.revive`), then shows the video and the same Share box.
  Videos saved before this get their picture, first shot and length filled
  once in the background from their own log (`projects.refresh_snapshot`,
  keeps `updated`; `stale` = no `still` on the snapshot); a picture that
  won't load falls back to the next one.
  Footage has no preview panel: an opened stack is a vertical column on its own side (Kept left, Left out right), the other stack shrinks opposite as the drop target; a clicked clip plays in place with a "Move to …" button (no double-click). See `web/README.md`.
  **The edit screen** (sarah, 2026-10-16: "change the layout to this
  reference photo", same colours; `App.tsx` frames view, `Inspector.tsx`,
  `Shelf.tsx`, `PreviewBar.tsx`, `Split.tsx`): top bar = name ▾ (rename, back
  to Footage, Other stories, Reference, Remix, Start over…), undo / redo,
  "Draft saved", Export. Left: a rail (Media · Text · Music · AI Edit, called
  History while the AI is off) opening one panel; Media is the clip grid with
  All / Kept / Left out tabs. Middle: the preview on black with play, time,
  a scrub bar, the frame (cycles short / vlog / wide) and full screen. Right:
  an inspector with Edit (trim bar, speed, rotate, mirror, fit / fill; with
  nothing clicked, Length / Tempo / Smoother cuts), Captions (style +
  animation for every caption), Effects (transition at the clicked cut, else
  every cut), Audio (shot / strip sound, else music), Adjust (the look).
  Bottom: the timeline with Video / Captions / Audio lanes (music drawn as a
  strip). Clicking something opens its tab. Every border drags (sizes saved
  in this browser). The old bottom tool bar (ShotBar) is gone.
- **Landing page** (`web/frontend/src/components/Landing.tsx`, route
  `#/welcome`; 2026-10-21, the user: "like those websites selling this
  product"; tightened 2026-10-22). Hero (two-line pitch + a before/after:
  the shoot as a pile of clips with its tells marked, then the edit; flips
  by itself until clicked), the 40/30/20/10 promise, three steps (with
  "or paste a reel you love" under them), what it fixes, pricing (early
  access free; a Creator plan named but unpriced), FAQ (which carries the
  privacy answers), closing. Restyled 2026-10-23 (the user: "the vibe of
  current YC companies' landing pages", then "too cartoon-ish, make it more
  aesthetic, cool and sharp"): on the app's own dark palette (`.on-video`,
  the one the player uses over footage), the app's own faces (Garamond
  headlines and wordmark, system sans labels; the user, 2026-10-23: "the
  font does not match the app"; Nunito only inside drawn captions) with one
  italic turn per headline, numbered section labels, hairline grids instead
  of cards, 4–10 px corners, film grain, one pale-blue accent, no emoji or
  pastels; the carousel's scenes are light (dusk, coast, night street), not
  drawings. A marquee of the tells, and a plain mark (`Mark`: one frame cut in two on a diagonal,
  also `public/favicon.svg`; the clapperboard mascot went, the user:
  "too cartoonish"); motion is in the file's
  own CSS and off under reduced motion. No logos, quotes or backers we don't
  have. Cut down 2026-10-23 (the user: "less words, more straight to the
  point, and a carousel of animations that we can do"): every section is a
  headline and a line; "What it can do" (`Moves`) is a carousel of 29 looping
  9:16 cards, filterable by Captions / Transitions / Effects / On the beat,
  each a move the editor has under its menu name, drawn as CSS over made-up
  scenes (no faces); it advances by itself until touched. Both
  sides of the before/after are drawn in CSS because every real screenshot
  shows the creator's face. The app's home (`#/`) stays bare (in the page's look since 2026-11-09); the page is
  linked only from the profile page ("About VibeCut"). Copy keeps to "no amateur tells", never "beautiful".
- **The studio** (the user's redesign brief of 2026-11-30, "Immersive AI
  Creative Studio": the talk "feels like a sequential questionnaire
  presented through modal dialogs"). A project is one workspace with four
  modes in the top bar where the Footage · Edit stepper was (`ModeNav` in
  `App.tsx`: Footage, then **Story · Style · Edit · Review**). Story and Style
  lie over the editor, which stays mounted underneath, so switching loses
  nothing; Edit is the editor, Review the Watch screen ("Watch and tell me",
  `Review.tsx`). **Story** (`StoryStudio.tsx`, replaces `Director.tsx`, which
  is gone): the footage plays large (the clip of the moment, looping the
  seconds in question until she scrubs away; play, replay, scrub, sound),
  every scene of the day sits in a strip underneath to pick in any order
  (the talk's own few questions are only "Suggested next"), and the
  conversation stays beside it, rebuilt from the Director's own state so
  leaving and coming back loses nothing. Any scene can be talked about:
  `director.ask_for` gives a scene the talk wouldn't ask after a plain
  question (`any:<scene>`), answered and read exactly as the others.
  **Voice first, and honest**: one large tap-to-talk control with real
  states (ready, allow the microphone, listening with a level meter drawn
  from her own microphone, hearing, heard, microphone off, typing only);
  what was heard comes back as words to check before it is sent. There is no
  live model and none is pretended. **The story so far** replaces the
  "Here's what I heard" dialog: scene cards with the real thumbnails, what
  each is for and who said so (`director.moments`: `by` = `you` / `read`
  from her free words until she confirms / `vibecut` = only suggested from
  the footage), about how long each gets (`share`, the picker's square-root
  quota, a highlight doubled, a left-out scene none), her line on screen,
  and the picks Make uses (frame, look, In your style, Cut it like, music;
  the sound and caption words from `app._direction_words` on the setup
  data). Her hand on a scene is `POST /api/director/scenes/{id} {emphasis,
  line}` (`director.mark`: kept as hers, `read: you`). **Make the first cut**
  is in the workspace at any time and runs with no dialog between; the two
  picks dialog (`Setup.tsx`) stays as "More choices" and is where an edit
  planned by AI shows its price, so with the AI switch on the button opens
  it. What costs or leaves the computer is one click away under the
  composer, not in the way. **The palette**: `.studio` on `<html>`
  (`index.html`, `index.css`): canvas #161619, raised #222228, text #F5F3FA,
  secondary #B1B0B9, accent #C7B5FF, and the system sans for the interface
  (`--font-serif` points at it). This reverses the recorded "Bright UI,
  serif buttons"; it is one class, and taking it off brings the paper theme
  back untouched. `tests/test_studio.py`;
  `design/eval/2026-11-30-studio-*.jpg` (synthetic clips). Not built from
  the brief, each said in `design/specs/story-director.md` part three: a
  conversation that adapts (needs a model; decision 5), real-time voice
  (decision 8), reordering or replacing footage *before* the first cut (Make
  cuts the day in order), the Style mode's reference frames and previews on
  her own footage, a redesigned Review, a narrow layout. **With the lockable
  Scenes storyboard and the time-range selection** (merged the same day, the
  user: "Merge them here"): once there is a cut, "Story so
  far" shows it first as "The cut you have" (`Scenes.tsx`: drag to reorder,
  rename, lock), above the cards "For the next cut"; Edit has the Timeline |
  Scenes tabs and the stretch of time on the timeline's top. In a Make, a
  locked scene is carried over (`scenes.carry`) before the creator's style
  is put on (`dna.dress`). Not tried on real footage or with a
  real microphone (the Browser pane blocks it).
- **Your style** (the brief's "Creative DNA", `design/specs/story-director.md`
  plan item 3; 2026-11-30; `web/backend/dna.py`, `dna_api.py`, `/api/dna`,
  `YourStyle.tsx`, route `#/style`, reached from the profile page's card and
  the name menu's "Your style…"). One page of *traits*: what VibeCut knows
  about how the creator's videos look and sound, each a plain line with where
  it came from, in the brief's groups: colour, rhythm, words, motion, sound,
  story. Nothing is copied: `dna.gather` reads the stores that act (a learnt
  reel's `style`, the library's vibes, recipes, `defaults`, `habits`, the
  confirmed rules, the caption voice, the song taste) and `dna.json` keeps only
  the creator's answers and the named styles. **Status** says how well a
  thing is known, never how good it is: *Seen once* (one reel), *Not sure yet*
  (a set of reels, or a pick made once), *Yours* (saved, confirmed, repeated,
  or said yes to for good). Two kinds: what already **acts by itself** (a
  habit, the caption voice, the song taste, a remembered pick) until refused,
  and what a reel / recipe / vibe could **supply**, which does nothing until
  a yes. Answers: yes, no, "for this video" or always (supplied traits only),
  a little less or more where the thing underneath has such a knob
  (`STRENGTHS` 0.5 / 1 / 1.5: a label habit's nudge via `habits.bias`, the
  song taste's lean in `songs.lean_for`, a recipe's effect amount, a reel's
  grade subtle / full). A no on something that acts by itself goes through
  to its own switch (`habits.switch`, `captionmem.switch`, the pick cleared,
  the rule revoked), so there is one truth; a refused trait leaves the list,
  is listed under "What you said no to" (Bring back), and
  `dna.allowed(defaults.get())` keeps a refused pick from being offered "as
  last time" even after Make writes it down again. **Mixing**: one supplier
  per kind (`SLOT`), the latest yes wins and the loser says what is used
  instead; `style_of` → `compose` gives `shape` (laid over the fingerprint by
  `make.start(shape=)`: pace, opening, words, music, ending, each from its
  own source; `refs_used` only when a pace was supplied) and `dress` (the
  Make turn's ops: caption style, a transition for every cut, an effect, and
  **one** `apply_style` op carrying one reel's fitted grade and another's
  transitions, since the board has one `style` slot). **Named styles**
  (`save_style`: what is in use and Yours, as a snapshot, so it means the
  same after its reel is forgotten; rename, delete) are picked in the two
  picks under "In your style" (above "Cut it like"; `style.dna`,
  `BriefAutoReq.dna`, remembered as `defaults` `dna`); "What you've said yes
  to" is the unnamed one (`current`), offered once something was chosen. A
  chosen style replaces the caption default and the "From your profile" turn
  on that Make. **Restraint** (`limits`, `restrain`, `adds`): a words trait
  under `NO_WORDS` 0.05 = no words, under `FEW_WORDS` 0.2 = the title alone
  (`fp["titles_only"]`); motion traits that are all plain cuts = `plain`
  (`fp["plain"]`: make.ops skips the ramp, the pushes and the flash, no
  transition sounds; the apply_style op carries a cut policy over the look's
  joins and `still`, which `looks.camera` honours). `adds(board)` counts what
  was added, so the claim is checked: the same Make went from 2 words, 4
  moves, 1 transition and 3 sounds to none. **Reset** takes back the answers;
  **Delete everything VibeCut has learnt** removes the reels, vibes, habits,
  caption voice, song taste, picks and answers, keeps what was saved by hand
  (recipes, named styles, My resources, confirmed rules), and sets
  `forgot_at` so `habits.derive` no longer counts earlier videos. Mirrored as
  kind `dna` (migration 0003; `absorb` on start). No model, nothing
  generated, and a reel's font is never a trait. `tests/test_dna.py`;
  `design/eval/2026-11-30-your-style-{page,pick}.jpg` (synthetic clips).
  Known: a later beat snap from the Music switch replaces the board's one
  `style` slot, a borrowed grade included (as it does after Borrow a
  feeling); approving a reel's "hard cuts only" makes the whole style plain;
  the thresholds are priors; not tried on real footage or real learnt reels.
- **Sample footage** (2026-12-14; `samples/manifest.json`, `samples/footage.py`,
  `samples/README.md`, `tests/test_sample_footage.py`; the runtime is
  `web/backend/sample.py`, the activation branch's). What "Try with sample
  footage" opens is real video from Wikimedia Commons, CC0 and CC BY 2.0 / 3.0 /
  4.0 only, each clip in the manifest with its page, creator, licence, the
  sha256 of the original and whether its Commons licence review passed. No
  footage is in the repo: `python samples/footage.py build` downloads each
  original, refuses one whose hash differs, cuts it to its seconds and writes
  .mp4 (Commons serves WebM / Ogg, which VibeCut doesn't read) stamped with a
  time of day (`filmed`, ours, not the creators'), then writes a manifest
  beside the files with the built files' hashes, which `sample.py` reads
  first; `python -m web.backend.sample prepare` then indexes and makes the
  first cut. Two sets: `day-in-my-life` ("A day out", 17 clips, 154 s) and
  `nyc-weekend` (11 clips, 111 s; Home offers only the first unless
  `VIBECUT_SAMPLE_SET`). Excluded on purpose: share-alike, anything whose
  review is pending, and Pexels / Pixabay / Mixkit direct (their licences
  don't allow handing out the clips themselves). **Honest gaps**: set one is
  a day out from several people and places, not one student's day (no
  getting ready, classroom or friends; 5 of 17 upright); set two is mostly
  subway; "before the show" found six clips with third-party music and named
  performers and is not shipped. Team-filmed footage (`Team-owned`) is the
  fix. On this Mac, 2026-12-14, rules only: Make gave a 51 s wide vlog of 17
  moments in 4 parts with an Openverse song; the sample opened to a playing
  editor in 0.5–0.7 s the first time, "Too slow" landed in 0.14 s (51 → 37 s),
  Undo, export (39 s) and a fresh copy on reopening all worked; `prepare`
  itself took 12 minutes, most of it the first music fetch.
- Chat editing rule: a turn applies operations to the working storyboard
  (`web/backend/board.py`), never regenerates it. The LLM only emits ops;
  the diff is computed, not reported by the model. Keep it that way.
- **Chat on pause** (`web/backend/moment.py`, `/api/moment`, `/api/moment/chat`,
  `PauseChat.tsx`; sarah, 2026-10-05: pausing means something should change).
  While the edit is paused a box under the preview is pinned to that moment
  ("Shot 12 · 0:34 · IMG_4492"): the model gets the shot, its clip time and
  kept range, its neighbours, the words on screen and the paused index frame
  (small JPEG) with the message, through the same `llm.interpret`; its ops
  are only previewed (diff computed on a copy of the log) until Apply sends
  them to `/api/ops` as one undoable turn. `/api/moment` never calls the model
  and returns a per-message cost estimate (Opus 5 list price, output 600–2500
  tokens, priors; since 2026-10-18 priced for whoever answers, see AI Edit on
  the course key, and shown on Send). No AI: the box says so, offers the
  switch and sends nothing. `tests/test_moment.py` (mocked model).

- `cutgrammar/music.py` — energy-shape matching of the user's own tracks to
  the storyboard. Built, synthetic-tested; **not yet judged on a real music
  library** (none on the dev machine). Beat snapping is the next task.

- Timeline precision (`web/backend/timeline.py`, `web/frontend/src/snap.ts`):
  built and tested. Known: scrub-snapping at fit zoom on long edits pulls
  too far (21% of scrubs >1 s); motion targets are ±0.5 s (keyframe index).

- Rough cut (`cutgrammar/reject.py`, `trim.py`, `signals.py`; gate in
  `web/backend/workflow.py`, design adapted from cut-motion — see NOTICE).
  Discrimination-tested on synthetic fixtures; thresholds are guesses. A
  clip that is the same file as an earlier one (size + a hash of its first
  MiB, `cut._digest`; a Finder " 2" copy) is left out as a copy, never kept
  as a retake (cycle 40, `tests/test_copies.py`). The
  gate's page is gone (sarah, 2026-10-07: "skip it"): once the style questions
  are answered the trim is approved as it stands, and every trim stays
  changeable in Frames by dragging a shot's ends out to the whole shot as
  filmed (`timeline.build` gives `src_min`/`src_max`); left-out clips are
  overruled on Footage's stacks. `speech_mask` is level-based, so
  music read as talking and those clips were barely trimmed (3 real clips:
  7:16 → 7:12). **Voice reading** (`web/backend/sound.py`,
  `sound/vibesound.swift`, `signals.with_voice`): Apple's on-device sound
  classifier (macOS; audio track only, nothing leaves) gives per-second
  voice / music / singing / laughter, cached as `sound.json`; speech counts
  only where a voice is heard (VOICE_LO 0.15 → VOICE_HI 0.45, priors).
  Filled once on project open for older clips. Elsewhere the level mask
  stays. Silero was the brief's default but needs onnxruntime (not numpy-
  only, and pip installs are blocked on her Mac). `tests/test_voice.py`.
  At the gate the kept range can be dragged by its ends (`set` override,
  min 1 s, undone by `auto`; `tests/test_cut_set.py`); hovering the bar shows
  the frame at that moment (index sample first, then the clip seeked).
  **Best moment** (`web/backend/moments.py`, `trim.candidates`): the trim
  offers up to 3 different windows per shot (share ≤ ⅓ of their seconds,
  score within RUNNER_UP 0.1 of the best); with a key, Claude sees 3 index
  frames from each and picks one (frames leave the Mac; nothing else).
  Cached per shot in the clip dir's `moments.json`; no key, an error or a
  bad answer leaves the rules' first pick. `VIBECUT_MOMENTS=0` turns it off.
  `tests/test_moments.py`. Not yet judged against her picks on real footage.

- Words on screen + export (`web/backend/overlays.py`, `export.py`,
  `web/frontend/src/overlayDraw.ts`; ideas from Overlay Studio — design
  only, its licence forbids including its code, see NOTICE). Overlays are
  ops in the turn log, anchored to edit / end / part / shot; one style per
  video; suggestions only use words the edit already knows; checks report,
  never change. One Canvas function draws both preview and export frames;
  ffmpeg here has no drawtext, so don't move text rendering server-side.
  Export is the only place pixels are re-encoded. Checks' thresholds
  (reading speed etc.) are guesses, uncalibrated.

- Talking-head mode (`web/backend/talk.py`, `speech.py`, `TalkCut.tsx`):
  rules + optional model review; tested on synthetic transcripts and through
  the real recogniser (`tests/test_talk_speech.py`, macOS TTS). Thresholds
  (MIN_PAUSE 0.45 s, breath 0.27 s, retake similarity 0.6) are guesses. Not
  yet tried on a real creator's talking-head footage or with the live model.

- **Borrow a feeling** (`cutgrammar/style.py`, `grade.py`; `web/backend/
  reference.py`, `restyle.py`; `BorrowStyle.tsx`; idea from Hypit, analysis
  only — see NOTICE). A reference video (file, or link via yt-dlp) is read
  with `load()` and reduced to measurements: pace + arc, transitions, beat
  alignment, look, letterbox, music feel. Applied as one `apply_style` op
  (never from chat): pace/beat retime shots; LUT, transitions and bars are
  rendered only in `export.py` (dissolves use source handles so cuts stay
  on their frame, else fall back to cuts and say so). Tests:
  `tests/test_style.py` (discrimination; optional real footage via
  `VIBECUT_REAL_CLIPS`), `tests/test_restyle.py` (board + full render round
  trip). Dissolve thresholds were set on real handheld footage (a few
  dozen joins); a soft transition only counts as a habit above 15% of joins.
  Beat alignment needs a steady tempo, because hard audio cuts make their own onsets.
  Everything else is a guess. The reference's frames and audio never reach an export.

- **Remix** (`web/backend/remix.py`, `select.py`; `cutgrammar/openverse.py`;
  CLI: `python -m web.backend.remix --ref <link|file>… --footage <folder>`;
  since 2026-10-11 (plan step 4) also the **front door**: the home page's
  start box has "Make it like a reel you love" under the picked clips —
  links ride with the clips (`drop.handOffRefs`), the project starts a
  Remix the moment the clips are read (`Remix.tsx` `autoStart`), and when
  it lands `api_remix_start.on_done` passes the gate in the creator's name
  and writes a brief from the fingerprint (frame, length), so the stage
  reads story and the two-pick popup stays shut. **Judged picks**
  (`select.judge`, `llm.rank_shots`): with a key, Claude sees one index
  frame per candidate — the rules' picks plus `RUNNERS_UP` per session —
  and names which to keep; the rules still set the pool, quota and
  windows; no key / error → the rules' picks, and the plan's notes say
  when it was judged. `VIBECUT_REMIX_JUDGE=0` turns it off. Not tried
  against the live model. `select.time_windows` no longer indexes an
  empty target list (tiny shoots). `tests/test_frontdoor.py`.) Reference reels + the shoot → one finished short, server-side,
  no browser. The references' styles (Borrow a feeling) are merged into a
  fingerprint (median shot length + arc, hook hold, tempo range, energy arc,
  length); `select.py` picks that many moments — distinctive labels (IDF
  across the shoot), face-in-the-world, subject, steadiness; sqrt-of-footage
  quota per session; look-alikes (cosine ≥ 0.78 in a session) collapse;
  windows cut in just before the busiest second. Music comes from Openverse
  (Jamendo/Freesound, CC0/BY/BY-SA only, credit line written next to the
  export); the drop is found from the waveform and placed at the end of the
  hook; every shot is a whole number of beats. Captions (title, tag, clock +
  a phrase from a label) are drawn by an AppKit helper into export's PNG
  schedule; `export.py` gained `mix` (in-point, gain, original gain, ducks,
  sfx, loudnorm) and a per-item `punch` (zoompan). Tested on synthetic
  fixtures (`tests/test_select.py`, `test_remix.py`, `test_openverse.py`);
  judged on one real shoot (42 clips, 3 references). Every weight is a
  guess; the selector has no model behind it (no key on this Mac).

- **A reel's ideas, not only its rhythm** (2026-10-18, the user's vision
  restated: "analyse the aesthetics, get a similar version"). `style.learn`
  gained three traits: **words** (`text_style`: share of time with text,
  first words at, band bottom / middle / top, hold, cards, caps, size; from
  `vibevision --text` = Vision `RecognizeTextRequest` at `.fast`, spec P16,
  over the source's frames at 2 fps 540p, `reference.text_events`; frames
  deleted after; `pending: ["vision"]` elsewhere), **opening** (first cut,
  motion in the first 2 s vs the rest) and **ending** (last shot held,
  fade out, motion in the last 2 s). `VERSION` 2. `remix.fingerprint`
  carries `text` and `last_s`; `make.ops` puts captions where the reel's
  words were (`overlay_style captions`, `template: bold` for caps), holds
  them as long (`remix.captions(hold_s=…)`), gives no title when the reel's
  words start late, no words at all for a wordless reel, and `end_beats`
  holds the ending as many beats as the reel's last shot (1–4). Verified
  OCR end to end on this Mac (`tests/test_ideas.py`); references learnt
  before this have no `words` and fall back to the priors.
- **Into the drop** (`make.ramp_hook`, 2026-10-18; built from `split`,
  `set_shot speed` and `set_transition`, nothing new on the board): for a
  short with a beat, the hook grows by one beat of footage and its last
  sequence beat runs at `RAMP_SPEED` 2× (two beats of footage in one, so the
  drop doesn't move); Hype and Playful (`FLASH_LOOKS`) get a `FLASH_S` 0.2 s
  white flash on that cut. The split's second key is `{id}~{ms}` as
  `board._split` names it. A shot may now appear twice on a made board only
  as the two touching halves of that split. Preview plays the ramp by rate
  and the flash by veil; export by atempo and fade. Priors.
- **Motion on the beat and a deliberate ending** (`make.py`, 2026-10-18):
  `punch` is a shot fix like speed or mirror (`board.SHOT_FX`, ±`PUNCH_MAX`
  0.25; `timeline.layout` carries it, `export._shot` renders it as zoompan,
  the player reads it from the playhead, `sequence.pushAt` in
  `transport.paint`, so a paused picture holds still at its moment; it was a
  CSS animation that kept zooming after a pause until 2026-11-12 —
  preview and export agree). `make.punches`: the hook pushes in
  (`PUSH_HOOK` 0.08), the first body shot after the drop hits (`PUSH_HIT`
  0.14), every bar's first shot pushes ±`PUSH_BAR` 0.05 alternating; no
  beat known → hook and hit only. `make.end_strong`: the last stop ends on
  its strongest moment (only that stop reordered); `hold_ending`: ≥
  `END_BEATS` 2 beats. The hook is lifted out of its stop, not copied (a
  Remix played it twice). After Make the brief's pace / seconds / tempo
  describe the cut (`make.pace_of`), so the Frames chips tell the truth.
  Cuts sit on the half-beat grid (filler) with the hook and heroes on whole
  beats — `remix.quantise`'s rule. Since 2026-12-07 that holds only for a
  copied reel: a Make's own short puts the hook and every scene change on
  the beat counted from the drop and lets the shots inside take lengths by
  how still they are (`make.loosen`; the critic read the grid as a
  metronome, 100% of lengths against pros' 20%; `tests/test_loosen.py`,
  `VIBECUT_LOOSE=0` = the grid). (Cycle 4 made a short change scene on a
  plain cut; cycle 5 took it back: the critic's reader had missed the
  swipes, and once it saw them the same edit scored better with them.) A
  blend whose shot has no footage past the cut leans
  to the side that has some (`export._handles`), and an L cut with none
  turns into a J cut unless the next shot is > 6 dB louder
  (`audiomix.SWAP_LOUDER_DB`). All priors.
- **Habits: the second video learns from the first** (`web/backend/
  habits.py`, 2026-10-18; the user's ask "do everything now"). At export,
  `habits.record` keeps the video's *signals* on its record (`events`
  kind "signals": shots removed / kept / held by hand with their top
  labels and hour, music switched off by hand, lines retyped; the
  machine's own turns don't count). At Make, `habits.derive(pj.list_all())`
  turns the same thing on ≥ `MIN_PROJECTS` 2 videos into a habit (`avoid:`
  / `prefer:` a label at ±`LABEL_W` 0.2, `music_off`), kept in
  `$VIBECUT_CACHE/habits.json` with evidence, use count and an off switch
  that survives re-deriving; a label both removed and kept is no habit.
  Habits only *bias*: `select.hero_score(bias=)` adds weight × confidence
  per label (the "why" part `habit`), `music_default` sets the switch,
  `phrases` (retyped lines, also `remember_phrase` from `edit_overlay`)
  ride on the writer's prompt. The Make reply ends "Kept more food and
  fewer whiteboard shots, as you did last time."; `session.habits` lists
  what acted; the Watch screen's "Undo that" = `POST /api/habits/{id}
  {off, remake}` (switch off, undo the Make turn, make again). Used
  `SUGGEST_AFTER` 3 times without an undo → offered once as a rule
  (`_prefs_public`, id `habit:…`). Profile page: "What VibeCut has learned
  about you" with switches (`/api/habits`). Local only (not mirrored yet).
  `tests/test_habits.py`.
- **Lines from place and time** (`make.plain_lines`, `time_of_day`,
  2026-10-18): without a key a stop's line is "Morningside Heights,
  morning" from the clip's GPS (places.py) and hour — never a clock stamp
  alone, and a stop with nothing to say says nothing
  (`remix.captions(clock=False)`); with a key the writer gets the place as
  a label and the creator's own retyped lines (`phrasing`), and any empty
  answer falls back to the plain line.
  **Rewritten 2026-10-25** (the user: "no repeated place names, write lines
  a vlogger would actually post, and make the length match what was
  promised"; a day on one campus read "Columbia University, morning … ,
  night" seven times, two identical, and "about 50 seconds" made 29):
  the place is named once, as the overlay's `sub` above the line, where
  the day arrives there (`make.arrivals`, `PLACE_SEP` "\n" inside a line);
  the line says what the picture shows (`daylog.phrases`, most specific
  first, not said before), else how the day moved on (`HOUR_LINES`: "good
  morning", "night time"); never a line twice, never the title again, and
  an empty line stays empty (`remix.captions` no longer fills it from its
  own table). Length: a thin shoot's vlog holds its b-roll longer, the
  stillest first, up to `vlog.FILL_MAX_S` 5 s and never past what was
  filmed (`vlog.fill`, after the hook is lifted); the setup never promises
  a vlog longer than `vlog.reach` (`brief.length_for(…, reach)`); the beat
  fit rounds a scene up to its next phrase while the video is short; the
  taste pick may not choose a version under `vlog.LENGTH_OK` of the length
  (`tastepick.keeps_length`: a one-beat ending had taken 42 s to 33). On
  the face-free half of her shoot: 42 s promised, 39.8 made; lines "class
  time" (under Columbia University), "lunch", "study time", "heading out",
  "night time", "walking". `tests/test_plain_lines.py`. Priors.
  **Her lines first** (`web/backend/captionmem.py`, 2026-10-25; the user:
  "i dont want the caption to be ai generated … i fine tune it to make it
  something i want"; research in `reports/Vlog formats captions and
  graphics.md`: no tool learns a creator's caption words). Caption memory:
  `/api/ops` records each hand retype / deletion / line written over a
  placeholder of a caption, stop line or title with its moment (the stop's
  first shots' labels, hour, weekday, place, position; `app._caption_ctx`),
  in `$VIBECUT_CACHE/caption-memory.json`, never mirrored. Moves and
  restyles record nothing. `make.plain_lines` offers, per stop, first her
  own past line whose moment matches (`Memory.suggest`: labels 0.6, time of
  day 0.2, place 0.15, position 0.05, ≥ `MIN_MATCH` 0.45; a line that named
  the place / weekday / time of day is a template, "lunch at {place}";
  never twice in a video, of equals the one used least; titles only for
  titles), else the table line in her style (`Memory.shape`: her case, her
  ending, nothing for the lines she deletes), else nothing. Rules need
  `MIN_RULE` 3 edits at `RULE_SHARE` 0.7 (titles don't count toward case).
  Profile page section 04 "Your caption voice": the rules with switches,
  "My lines" to add / remove (`/api/captions/voice`, `/lines`, `/rules/{id}`),
  and the edit-distance trend from what was offered to what she kept (the
  PRELUDE measure). No model writes a word. Also fixed that day:
  `remix.captions` skipped a silent stop without advancing its clock, so
  every later line landed a stop early. `tests/test_caption_memory.py`.
  Walked through on her face-free clips: three retypes on one video came
  back at the same stops on the next. Priors.
  **The venue's name, without typing it** (2026-10-26, the user: "餐厅名也
  可以作为独自的 … 就不用写上啥餐厅了"; `places.with_venues` / `venue_at`,
  `vibeplace --poi`): the geocoder names a campus or a neighbourhood, never
  which restaurant, so the Swift helper gained a `--poi` mode (MapKit
  `MKLocalPointsOfInterestRequest`, 120 m, coordinates only leave the Mac,
  ~0.5 s a point, cached in `venues.json` at 4 decimals). At Make, Apple
  Maps is asked only around shots whose picture vouches for a kind of venue
  (`VENUE_KINDS`: food labels ↔ Restaurant / Cafe / Bakery…, grass ↔ Park,
  art ↔ Museum, books ↔ Library, gym, shop, fun; `MIN_LABEL` 0.3), and
  `make.stop_places` takes the venue over the neighbourhood when the
  nearest place of a vouched kind is within `RADIUS_M` 60 and no other of a
  vouched kind sits within `AMBIG_M` 15 of it in distance (a street of
  restaurants names none; the same name twice is one place; a landmark with
  no category never counts). It rides as the stop's `sub` through
  `arrivals` as before (named once, alone when the stop has no line) and
  reaches caption memory's "lunch at {place}". Good is the bar, not
  complete: a missed name costs nothing. The venues ride in the same
  `found` dict as the geocoder's answers under `poi:` keys. Not for the
  describe captions (daylog) or the chat yet. `tests/test_venues.py`
  (`VIBECUT_LIVE_POI=1` also asks Maps once). Every number is a prior.
- **Posting** (2026-10-18): `POST /api/export/{jid}/photos` imports the
  file into Photos by AppleScript (Mac only, says so elsewhere); the
  export dialog has Save to Photos and "Copy caption + credit" (the title
  line plus the track's licence credit, now on `session.music.credit`);
  the no-music export is the dialog's Music switch; "Would you post this?"
  stays the number.
  **Share it** (2026-10-23, the user: "after the video is created how to
  move it to like tiktok youtube … publish share it save it";
  `web/backend/share.py`, `SharePanel.tsx`): after an export the dialog
  shows Download, Save to Photos, Show in Finder (Mac) and Share… (the
  system sheet, AirDrop / Messages / Mail, through `navigator.share` with
  the file, fetched ahead so the click opens it; where the browser can't
  share files it says so and the button isn't there), then one link each
  for TikTok, YouTube (Shorts when vertical and ≤ 3 min, else a normal
  upload) and Instagram: the click copies the caption + credit (the credit
  only when the file has the music) and opens that platform's own upload
  page in a new tab, and the line under it says which file to pick from
  which folder. Each platform is checked against the file first
  (`GET /api/export/{jid}/share`: frame and length, e.g. "Too long for a
  Short", "Wide — TikTok shows it small with bars"), said in amber, never
  hidden. Limits are the platforms' own numbers as of 2026-10, in one
  table. Every way out is a `Project.events` entry (kind `share`, `how`,
  `export`; browser-side ones through `POST /api/export/{jid}/shared`,
  Photos and Finder by their own endpoints) and `launchlog` counts
  projects shared and each way next to "would you post this?". **VibeCut
  never posts by itself**: posting through TikTok's and Instagram's APIs
  (OAuth, app review, audits) is written up in `web/feature-roadmap.md` and
  waits for the user's go-ahead. `tests/test_share.py`.
  **Posting to YouTube** (the user, 2026-10-23: "start direct posting with
  YouTube … with a confirm before every post"; `web/backend/youtube.py`,
  `YouTubePost.tsx`): the creator's own Google Cloud "Desktop app" OAuth
  client (`YOUTUBE_CLIENT_ID` in web/.env; setup in web/README.md), else
  the Share box says it isn't set up. Sign-in = Google's page + a one-time
  listener on 127.0.0.1 (random port, closed after the answer), PKCE + state;
  scopes `youtube.upload` + `youtube.readonly` (to name the channel on the
  confirm screen); refresh token in the Keychain (`security`), channel in
  `$VIBECUT_CACHE/youtube.json`; disconnect revokes at Google. **Every post
  is confirmed**: `POST /api/export/{jid}/youtube/prepare` returns the
  channel, title, description (the music credit), whether it'll be a Short
  and a single-use code; `POST /api/export/{jid}/youtube` refuses without
  that code for that export, or without a made-for-kids answer; privacy
  defaults to Only me. Resumable upload over urllib in 8 MiB chunks, a
  dropped chunk asks where it stands and carries on, Stop between chunks
  leaves nothing; the reply reports the privacy YouTube actually set.
  Landed posts are a `share` event (`how: youtube_post`, video id) and
  `posted` on the export; launchlog counts `posted`. Never retried, never
  posted again by itself. `tests/test_youtube.py` against a stand-in Google
  (`tests/fake_google.py`); walked through in the app against the stand-in,
  not yet against real Google (needs the creator's client id).
  **Words and a cover to post with** (2026-10-24, the user: "think about
  what other feature is missing, keep building"; the Share box said "No
  caption to copy" on most edits). `web/backend/postcopy.py`: a draft from
  the edit alone, never the model — the title on screen, else where and
  when it was filmed ("A Saturday in Lisbon, morning to night", "3 days in
  Lisbon", from the edit's clips' times and the place names places.py has
  cached, no new lookups); ≤ `MAX_TAGS` 5 hashtags (#dayinmylife /
  #weekendvlog / #travel, #vlog, city, a named place, #shorts for a Short);
  YouTube chapters by YouTube's rules (first 0:00, ≥ 3, each ≥ 10 s; chapter
  titles on screen first, else stops by place; none for a Short). The Share
  box's "Words to post with it" is that draft, the creator's to change; the
  music credit is added to whatever they write. YouTube's confirm screen
  starts from its title / description. `web/backend/covers.py`: the cover
  is a frame of the export itself (captions and look included, never made
  up): up to 6 stills, the hook then the longest-held shots, picked in the
  Share box, saved full size as "<name> cover.jpg" beside the video (≤ 2 MB)
  and on the export's record; YouTube gets it with the post through
  `thumbnails.set` (`youtube.set_thumbnail`, not for a Short; a refusal,
  e.g. an unverified channel, is said and the post stands). The post sends
  only the cover the confirm screen showed (`cover_t`). Tests:
  `tests/test_postcopy.py`, additions in `test_share.py`, `test_youtube.py`.
  Tags and the cover rule are priors.
  **The other frame, one click** (2026-10-24, the user: "when an export is
  wide, add a one-click 'make a vertical version too' … and the other way
  round for YouTube"): the Share box offers the same edit in the other
  frame (`share.other_version`: wide → vertical "for TikTok, Reels and
  Shorts" as far as the length allows; vertical → wide "for YouTube"; not
  for a version or a square). `POST /api/export {frame: tall | wide}`
  exports it without touching the project's own frame; captions are drawn
  again for the new size by the same browser pipeline; `export.create(crop=
  True)` → `cover_mismatched`: shots filmed the other way up (after their
  quarter turns) fill the frame instead of bars, and the export says how
  many. Saved as "<name> · vertical …" / "· wide", `alt` on the job and the
  export record; the dialog lists what it made just now and asks "would you
  post this?" only of the original. `test_share.py` (bars vs filled, by
  brightness). **The crop follows the people** (2026-10-24, the user:
  "follow the people in each shot instead of always keeping the middle";
  `web/backend/aim.py`, `export.aim_refits`): one window per shot (a
  window chasing every frame reads as a robot camera), from Vision's face
  boxes on the index samples inside the seconds the shot uses (cached as
  `faceboxes.json`, written at index time from now on, read once for older
  clips): people who fit in the window together are kept together, else
  the largest face; the median across samples; centred across, `HEAD_AT`
  0.4 down (headroom); stops at the picture's edge; the shot's mirror and
  quarter turns applied to the point. Faces on under `MIN_SEEN` 0.3 of its
  samples, no Vision (not a Mac) or a shot filled by hand (the preview
  shows it centred) → the middle, and the note says how many were kept on
  people. Only the other-frame version aims; preview has no crop to match.
  **And a Make fills too** (2026-10-26, the user after the side-by-side
  against two 16:9 travel vlogs: a wide Make of her 41 vertical clips was
  68% black side bars, theirs 0–3%): `make.fill_ops` gives every shot filmed
  the other way to the frame `set_shot {fill, aim}` on the Make turn
  (before the hook's split; tastepick's versions too), the point from the
  same `aim.aim`; nobody found → fill, the middle. `aim` is a shot field
  (`board.SHOT_FX`, dropped when the shot is turned or mirrored by hand,
  never saved into My resources), so the export's `_fit` cuts it and the
  preview draws the same window (`aimView.aimPosition` → CSS
  object-position; checked in the app: 63.7% down, as the export). On her
  day: 26 of 26 shots filled, 12 aimed at people, bars 68% → 0%. A wide
  window shows ~⅓ of a vertical picture's height, so close selfies lose the
  top of the head. `tests/test_fill_aim.py`, `aimView.test.ts`.
  **Never a face cut** (2026-10-26, the user: "if it's wide it will cut the
  face out, which is not what we want"): `aim.cuts_face` checks the whole
  head, not just its centre — the main faces' boxes grown by `HAIR` 0.4 of
  their height above and `CHIN` 0.15 below, inside the window export._fit
  cuts, on ≥ `CUT_SHARE` of the shot's samples with a face (`CUT_TOL`
  0.04). Where it would cut, Make sets `set_shot {backdrop: "blur"}`
  instead of fill: the whole picture over a blurred, darkened copy of
  itself covering the frame (export: `split` → small `gblur` →
  `colorchannelmixer`, `BACKDROP_SCALE / SIGMA / DIM`; the player: a small
  `canvas[data-backdrop]` behind the video drawn each paint with the same
  numbers, `aimView.drawBackdrop`; a test checks the two sets agree). A
  version in the other frame leaves it alone. On her day: 23 filled, 8
  over their blur, none cut. Priors.
  **No face, still not the middle** (2026-11-29, sarah: her London Live
  Photos turned wide were "randomly cut in the middle and not so pretty";
  `aim.place`, `aim.from_bodies`, `aim.from_detail`, `vision/vibebody.swift`):
  with no face to keep, someone seen from behind is kept by Vision's body
  box (a separate helper, cached `bodyboxes.json`; a failed build only loses
  bodies), head `BACK_HEAD_AT` 0.30 down the window, never above it; with
  nobody in it the window goes where the index samples have the most edges
  and colour (`interest`, `FLAT` plain = middle), only when that holds
  `DETAIL_GAIN` more than the middle, leaning to it (`DETAIL_PULL`). Faces
  first, then bodies, then detail; Make's fill and the other-frame version
  alike, the note counts each. On six of her clips: the sunglasses close-up
  and the ginkgo walk from behind kept whole where the middle cut the face /
  head. Priors. `tests/test_aim_nobody.py`.
  **Templates** (2026-11-30, sarah: "make this template 1 in template folder
  in vibecut that is allowed to learn", after 26 hand-cut versions of her
  London montage; `web/backend/templates.py`, `Templates.tsx` under "Or
  follow a template" in the Make popup, `/api/templates`, CLI `python -m
  web.backend.templates learn <video> --name … [--allowed]`). Not a vibe:
  a template keeps one video's own timeline. `learn` reads every frame at
  60 fps, 64×36 inside its black bars: cuts where the brightness histogram
  jumps (`CUT_HIST` 0.35; movement inside a shot stayed ≤ 0.27 on Template
  1), each moved onto the nearest hit of its song (spectral-flux onsets,
  timed at the window's middle, within `SNAP_S` 0.08), and each stretch's
  layout: `inset` (a picture lands while the sides keep the moving scene),
  `page` (a picture on a plain light page), else `full`. Its song is kept
  (`$VIBECUT_CACHE/templates/<id>/song.m4a`) only when the creator says it
  may be used (`allowed`); never its frames. `templates/template-1.json`
  ships the numbers of hers (35 shots in 14.3 s, 24 under 0.5 s, 2 inset,
  2 page); its song arrives when its video is added once under the same
  name. `fill`: held (≥ `HELD_S` 0.5 s) and framed slots take clips with
  people (faces on ≥ `aim.MIN_SEEN` of samples), framed first then longest,
  the rest go to the flashes; each pool in filming order; a clip comes back
  only when there are more slots than clips, the longest first, ≥ `APART` 6
  slots apart; an inset sits over the stretch before it, still playing on.
  `render` (server-side like a Remix, not the board: the board's shortest
  shot is ~0.7 s): each crop aimed by `aim.place`, insets `INSET_H` 0.86 of
  the height right of centre (`INSET_X` 0.55), pages on 0xF4F1EC, the song
  levelled to -14 LUFS; the file joins the project's exports (Home, Share).
  Not editable in Frames yet. Priors from one template. `tests/test_templates.py`.
  **A teaser opening** (`make.teaser`, 2026-10-26, the user after the
  side-by-side: both references open on a reason to keep watching, Seoul
  on a "preview" of later moments; ours opened on "A day in my life" over
  the first shot): a vlog (tall / wide, no copied reel) with ≥ `TEASE_MIN`
  3 later stops opens on one glimpse from each of up to `TEASE_N` 5,
  spread over the day — the stop's strongest moment that isn't someone
  talking, in the day's order, never the first stop — then the hook with
  the title (now `at` the teaser's end) and the music's drop at the
  teaser's end (`make.opening_s`, `board.opening_s`: the bed's
  fingerprint, the song swap and tastepick's refit all use it). A glimpse
  uses seconds of its shot the body doesn't show when there's
  `TEASE_ROOM_S` 0.6 to spare (`Pick.room`), else the middle of the body's;
  `vlog.phrase` makes each a whole number of beats inside that room. On the
  board it is its own first part, `board.TEASER_BEAT` "Coming up", entries
  keyed `{id}~t{n}` and marked `teaser`, which `brief.repeat_ops` never
  drops or keeps against; tastepick's other opening never picks a shot the
  teaser shows (`_runner_up`). AI chapters plan their own opening. On her
  day: 5 glimpses × 1.26 s, title at 6.3 s. `tests/test_teaser.py`. Priors.
  On six real vertical clips cut wide, every aimed crop kept the face where
  the middle showed a neck. Numbers are priors. `tests/test_aim.py`
  (a person left / right of centre centred, the middle crop as control,
  headroom, turned shots, the note).
  **Captions off faces** (2026-10-24, the user: "move any caption that
  would sit over a face, using the same face boxes as the crop"): a
  version's captions are laid out again for its size, so they could land
  on the person the crop just centred. `export.face_areas` maps the same
  face boxes into the version's frame shot by shot (crop at its aim, or the
  picture between bars), `GET /api/export/{jid}/faces` (versions only: an
  export in the edit's own frame keeps the captions the preview showed),
  and the browser's `overlayDraw.faceShifts` slides each caption up or down
  (never sideways: the alignment is the look's) to the nearest place clear
  of every face on screen at any moment it's shown (`FACE_MARGIN` 0.02 of
  the short side), else the place that covers least, inside the safe area
  (the frame for words placed by hand); one shift for its whole time on
  screen, so words don't jump at a cut. The count rides on the start
  request (`moved`) into the export's notes. Priors. `tests/test_aim.py`
  (each face area against where the person is in the rendered file),
  `faceShifts.test.ts`; `design/eval/2026-10-24-captions-off-faces.png`
  (before / after, a stand-in face on the synthetic test shoot).
- **Watch, then Fine-tune** (2026-10-18, `App.tsx` `watching`): a made or
  remixed video opens as the video, full-size, with four chips under it —
  music (the bed switch), length (`LengthButton`), look (cycles the looks
  as one `set_look` turn), words (the captions switch) — plus Download
  (the export dialog) and one Fine-tune link that reveals the editor
  (rail, inspector, timeline). A hand-cut video opens in the editor as
  before. Same player wiring (`player(true)`), so nothing is duplicated.
  `design/eval/2026-10-18-watch.png`.
  **Watch it edit** (sarah, 2026-11-24: "instead of making it generating
  immediate, can you show the specific moves youre doing … with all the
  existing functions to get to the final result"; `web/backend/show.py`,
  `GET /api/make/show`, `makeShow.ts`, `ShowBar.tsx`): after Make lands,
  the editor plays back how the edit was put together on its own panels,
  then opens Watch as before. The moves are read from the Make turn (and
  the Smoother cuts / From your profile / check turns after it): an empty
  timeline; every clip laid whole (≤ `WHOLE_MAX_S` 12 s around its window)
  in the order it was filmed, one at a time (`reveal`); each part trimmed
  to the windows as picked (`MAKE["show"].raw`, before the beat moved
  them); the hook to the front; the parts' own order; the teaser; then the
  turn's ops by kind (song, fill, look, each caption typed, push-ins,
  speed, joins). Ops apply with the replay's ids (`n{turn}{letter}`), so
  the last step is exactly the edit that landed. Each step is a *view*
  (board, timeline, overlays, music, mix without a sound to render, the
  computed diff); the session's turns stay the real ones. The page is
  covered by a clear layer while it plays (nothing can be changed), the
  panel in use opens and lights, the timeline holds one scale for the
  whole show (`Timeline` `fit`), one line above the timeline says the move
  and Skip / Escape goes to the result. About 20–30 s whatever the shoot:
  clips share 5 s, trims 4 s, lines 6 s, and past 36 / 10 / 8 of a kind
  they land in handfuls (`compact`). Nothing to play once the edit was
  touched by hand. Priors. `tests/test_show.py`, `makeShow.test.ts`.
  Also found then: a paused jump inside the clip already loaded waited 4 s
  for a `loadeddata` that had come long ago (`transport.ensureClip` now
  also takes `seeked`).
- **The editor pass** (`web/backend/agent.py`, sarah 2026-12-03 "build":
  the AI using the tools like an editor, not a finished product appearing).
  After Make's first cut, inside the job (stage `editing`), a free loop: the
  board read by the taste model (`describe.from_board` → `model.score`), up
  to `MAX_TRIES` 36 changes tried with the editor's tools as plain board ops
  (Trim an end, let a shot run longer, Split and cut out a slow middle,
  Delete, Move one along, Replace with a better take from clips not left
  out), the best kept if it gains `MIN_GAIN` 0.05, again up to `ROUNDS` 5,
  ≤ `BUDGET_S` 6 s. Safety rules: the opening, the last shot, talking, held
  frames, sped / backwards shots and locked parts untouched; a vlog stays
  within its length floor and ≤ `EXTEND_MAX` 1.15; no shot under `MIN_KEEP`;
  a short holds ≤ 3.5 s; a move that takes a caption off is refused; trims
  are half-beats; music dips and sounds follow their shots (`_retime_music`).
  No Duplicate (sarah: never the same shot twice). Runs on an AI-planned cut too (2026-12-06: her Makes with the AI switch on skipped it; chapter titles are captions, never taken off), not on a copied reel's rhythm; the AI self-check then looks at the cut after it. One turn "Editor pass"
  after Make (own Undo; prefer picks replace it whole via `REDRESS`).
  Watch it edit plays it (`show._edit_steps`): the cut watched back, each
  change as the tool picked up on its shot (`aim`) then the result with the
  model's words and score (`done`); the editor page lights the tool in a
  tool strip and the timeline's Split / Delete, marks the shot (trim edge,
  blade thirds, red delete), shows "Taste check +x" against the first cut,
  and clips fly in from Media as they land (`showFly.ts`). On a vlog already
  at its promised length the length floor leaves few moves (13 tried, 1 kept
  on a synthetic 24-clip day). **Off by default from 2026-12-07** (protocol
  cycle 17 to 19; on again since cycle 20, below): on the London benchmark its five kept
  changes read better on the plan (-4.5 -> +0.4 by `describe.from_board`)
  but the rendered file scored lower on both judges (scene grammar 8.35 ->
  4.58, network 7.49 -> 4.33; beat sheet 3.14 -> -0.35, 5.02 -> 1.77): the
  plan's reading and the file's disagree, so the pass optimises the wrong
  one. Off the Mac it also read every shot as talk (the level-only voiced
  intervals) and touched nothing; `_talking` now needs the classifier's
  voice reading, as `tempo.talking` does. **Cycle 18**: most of the
  disagreement was the plan's motion, read from the index's one sample a
  second (no relation to the file's frame-to-frame motion on London) and
  blind to a montage clip's own cuts. A plan is now read with each clip's
  frame-rate motion and cuts (`inner.reading`: one `media.load` per clip,
  cached in `inner_cuts.json`; `inner.warm_all` at Make before the taste
  pick, ~2 s a clip here; `describe._fine_track` lays it on the edit's clock
  and leaves out the frames at every cut, as `from_video` does; one clip
  unread = the whole plan on the index's scale; `VIBECUT_FINE=0` = the
  index). Like for like the London plan then reads 9.2 against its file's
  8.35 (was 4.43). The pass on: scene grammar 7.43 (off 8.35), beat sheet
  2.62 (off 3.28): a smaller loss, still a loss, so still off. **Cycle
  19**: the file still split shots the plan didn't (a vertical clip filled
  into a wide frame is a zoomed third of its height, so its own movement
  reads as cuts), so a plan is now drawn at the file reader's 48x27 as the
  file shows it (crop at the aim or bars, `_as_shown`; blends with their
  handles, the swipe's slide and smear, dips and fades, `_blend`) from each
  clip's kept frames (`inner_frames.npz`) and read by the file's own reader
  (`joins_of`, `_motion`): 31 shots against the file's 31, and the pass's
  effect reads as the file reads it. The taste pick chose better on it
  (scene grammar 8.35 -> 9.58, beat sheet 3.28 -> 4.90), and the pass,
  given 120 s, raised the file on both judges (11.15 / 7.76) but used
  76-111 s; at its 6 s it barely tries (a read is ~1.3 s). **Cycle 20, on
  by default again** (`VIBECUT_AGENT=0` = off, `BUDGET_S` 15; a benchmark sets `VIBECUT_AGENT_TRIES` 57 to stop by tries, not seconds, cycle 34): the swipe
  and dissolve finders remember each window's verdict by its pixels
  (`style._SEEN`, exact, `tests/test_reader_memo.py`), so a re-read of a
  copy changed in one shot takes ~0.36 s; at 15 s the London file rose on
  both judges (scene grammar 9.58 -> 10.60, beat sheet 4.90 -> 6.36) and
  Make took 6-17 s longer. Re-reading only the changed stretch was tried
  and dropped (later shots move by a frame). **Cycle 21**: trims are whole
  beats and no change may move a later scene change off its beat
  (`keeps_grid`; half-beat trims had taken them off the beat on every
  format); on the short, tall and both wide grammars the file then rose on
  both judges (short 1.86 -> 4.32, tall 4.14 -> 5.74, wide 9.58 -> 12.02 /
  4.90 -> 6.71). Priors.
  `tests/test_agent.py`, `tests/test_board_reading.py`, `makeShow.test.ts`;
  `/mnt/project-files/editor-agent/*.png` (synthetic clips).
- **Music that matches a reel's feel** (2026-10-18): `music.brightness`
  (median spectral centroid over the middle minute, Hz) joins every track's
  features (`FEATURE_VERSION` 3: cached folders re-analyse once) and the
  reel's `music.bright` (`style.music_feel`, "a bright, airy sound" /
  "a warm, low sound"); `remix.fingerprint` carries the median as
  `bright`; `remix.pick_from` scores timbre (an octave off = 0) at 0.15
  when both are known, else the old weights. Priors. `tests/test_feel.py`.
  **Learn a vibe in the app**: `POST /api/vibes {niche, name, links}` runs
  `vibes.learn_set` as a job (`vibes.start`, `/api/vibes/jobs/{id}`); the
  Setup dialog has "+ Learn a vibe from reels you love…" under Cut it
  like, polls it, reloads the choices and selects the new vibe.
- **What you undo and refuse** (layer 3, 2026-10-18; `Preferences.
  suggestions` / `take`, `/api/preferences/suggest`, "From what you did"
  in `Chat.tsx`): an undone turn of the machine's own (`MACHINE`: the bed,
  the captions, the repeat check, smoother cuts) and a "no" at export with
  a note are offered once as suggested rules; only the creator turns one
  into a rule (every video needs when / when not; this video; or No), and
  the decision is kept in the preferences file (`suggested`) so it never
  comes back. Undone hand edits are not suggested (they're the creator's
  own). Nothing is applied from a suggestion by itself. `tests/test_learn3.py`.
  Also that day: the writer hears the reel's own lines (`words.samples`
  from the OCR, ≤ 12, on `fp.text.samples`, appended to the taste as
  "write new ones in that spirit, never these"); the setup's lengths
  differ by frame (`brief.length_for`: a vlog takes the Medium mark);
  Keyboard shortcuts and Polish left the name menu (the `?` in the timeline
  bar and `#polish` still reach them).
- **Taste in the loop** (layer 2 of preserving preference, 2026-10-18;
  key only). `make.taste_text(profile, PREFS.for_model())` renders the
  creator in their own words (name, what they make, the feeling, pace,
  never…) plus the confirmed rules; it rides on the system prompt of the
  two calls that choose and write: `llm.rank_shots(…, taste)` through
  `select.judge(taste=)` / `remix.plan_shots(taste=)`, and
  `llm.day_phrases(…, taste)` through `make.words`, which writes one line
  per stop from its time and labels (the same writer as the describe
  captions) and hands them to `remix.captions(phrases=)`; caps when the
  reel's words were caps; a failed call leaves the label table's phrase;
  the job records `taste` and `written`. The profile the server knows is
  the one mirrored from the profile page (`/api/profile`). Not tried
  against the live model (no key on this Mac). `tests/test_taste.py`.
  Layer 3 (undo and verdicts as candidate rules) is not built.
- **Recipes** (`web/backend/recipes.py`, `/api/recipes`, `SaveRecipe.tsx`;
  idea 4 of the open-tools research, built on barbie's vibes and Watch
  screen once merged, 2026-10-19). "Save as my recipe" (next to Download on
  the Watch screen, and in the name menu) measures the finished board, not
  the clips: pace and arc from `timeline.layout`'s shot ends, words from the
  resolved overlays (share, band by time held, hold, samples), the music's
  BPM and energy arc from its in-point, the ending; plus its dress (frame,
  look, music on/off, the caption `overlay_style`, a transition on every
  join, an effect on ≥ 75% of shots). Saved under a name (the same name
  replaces it) in `$VIBECUT_CACHE/recipes/`, mirrored as kind `vibe`, key
  `recipe:<id>`. Listed first under "Cut it like" (♥, renamed or deleted
  there; picking one preselects its frame, look and music). A Make with
  one: `make.fingerprint(vibe=…)` like any vibe, its caption samples ride
  as phrasing, and `recipes.dress_ops` lands on the same Make turn (one
  Undo; `board.applied` gives the trial board). A recipe is a vibe: no AI,
  nothing spent. `tests/test_recipes.py`.
- **The viral library** (`web/backend/vibes.py`, `/api/vibes`, "Cut it
  like" in `Setup.tsx`; the user's vision, 2026-10-18: learn from viral
  vlogs). A vibe = `remix.fingerprint` over a *set* of reels learnt through
  `reference.start` (so each has words / opening / ending too), saved as a
  dated record under `$VIBECUT_CACHE/vibes/` naming its sources, mirrored
  as kind `vibe` (`lib:<id>`). `MIN_REELS` 3. CLI: `python -m
  web.backend.vibes --niche … --links file | --files …` (`--limit` 120 s of
  each reel). The Setup dialog offers the library's vibes, then the
  creator's own learnt reels as one-reel vibes (`ref:<rid>`); the pick
  travels as `style.vibe`, is remembered (`defaults`), and
  `make.fingerprint(vibe=…)` takes it over the frame's prior (duration
  still capped by the frame). Popularity stands in for "well cut"; the
  record names its reels so that can be judged. `tests/test_vibes.py`.
  First real vibe, 2026-10-18: `day-in-my-life-popular-reels-20261018`
  from the 19 vlogs and reels on this Mac (the calibration set): 1.20 s a
  shot, hook 2.1 s, 69–144 BPM, builds; 90 s learnt of each.
- **The Supabase mirror** (`web/backend/cloud.py`, `supabase/migrations/
  0001_preferences.sql`; the user's decision, 2026-10-18: preferences in a
  backend connected to Supabase). One table, `preferences(device, kind,
  key, value, updated_at)`, kinds default / rule / profile / vibe. Local
  JSON stays the source of truth; every change pushes an upsert in a thread
  through PostgREST over urllib (no SDK), failures are logged and retried
  on the next push, nothing raises into a request. On start `_cloud_pull`
  applies rows newer than the local copy (`CLOCK_SLOP` 5 s): defaults
  (`defaults.note(_sync=False)`), rules (`Preferences.absorb`), the profile
  (`/api/profile`, also mirrored from the profile page's Save). A learnt
  reel pushes its numbers (`style` minus the transition list), never a
  frame. Identity is a `device` id in settings.json until sign-in. Config:
  `SUPABASE_URL` + `SUPABASE_ANON_KEY` in `web/.env`; off otherwise
  (`capabilities.cloud`). `tests/test_cloud.py` against a fake endpoint.
- **Defaults that follow the creator** (`web/backend/defaults.py`, layer 1
  of preserving preference, 2026-10-18): the frame, look and Music switch
  from Make, the frame chip, a look picked under Captions and a caption
  template / entrance are remembered in `$VIBECUT_CACHE/settings.json`
  and offered next time as the *preselected* answer ("as last time"; the
  footage's own frame suggestion still shown), never applied silently; the
  remembered caption style rides on the Make turn as its own `overlay_style`
  op (`source: "defaults"`, which is not re-remembered). `BriefAutoReq.music`
  None = as last time. Layer 2 (taste + confirmed rules into the judge's
  prompt, key only) and layer 3 (undo / verdicts as candidate rules) are
  not built. `tests/test_defaults.py`. `make.start(register=…)` sets the
  job before its thread runs — a fast job landed as "not mine" before.
- **The one pipeline** (`web/backend/make.py`, `/api/make`, 2026-10-17;
  after rendering the app headless on sarah's shoot: "Make my video" gave a
  13-shot chronological timeline with clock captions and no music, while the
  engine that makes the video she asked for lived under "Build a short from
  reference reels"). Make = the brief from the two picks → gate passed in
  the creator's name → a job: fingerprint (references', else `PRIOR` by
  frame and pace: a short 0.7–1.2 s a shot, hook 1.5 s, ≤ 60 s; a vlog
  1.8–3.2 s, hook 2.5 s) → `remix.plan_shots` (worth-ranked, judged with a
  key) → music from `bed.candidates` (own folder / Openverse / pack,
  prefetched at import now) with shots quantised to its beat and the drop
  at the end of the hook → one turn: `choose_option` (option `made`),
  `set_music` at the frame's levels (`LEVELS`: a short rides on the music,
  a vlog keeps its sound and ducks under talking), `set_look`, a title and
  a line per stop (`remix.captions`). Lands in Frames and plays. The
  three stories still exist under Other stories (the direction turn is
  added first). On her 42 clips: 27 moments, 25 s, hook first, cuts on the
  beat, music under it — see `design/eval/` screenshots 23–25. Every number
  in `PRIOR` / `LEVELS` is a guess. `tests/test_make.py`.
- **The story editor** (`web/backend/story.py`, `oai.py`; sarah, 2026-10-18,
  after comparing VibeCut with a London day vlog: named chapters, each a
  setup → steps → payoff, a designed title over a plain line). Inside Make,
  one OpenAI call (her course's team key, $25 for the term; **not Claude**)
  sees up to 60 rough-cut moments (one index frame each, low detail, plus
  time / stop / labels / faces / talking / worth) and returns chapters named
  by what happens, what's kept, its order, each shot's job and length
  (`ROLE_S` by frame, priors), a hook, a line under each chapter title and
  a caption on the few moments that want one. The rules still cut each
  window, the beat and the music. **The words** (sarah, 2026-10-18:
  "captions usually convey 1. a thought ... 2. what we're doing at a
  timestamp"; "green spaces, a green drink, and sunny streets" read as AI):
  every line is the creator typing over their own clip, a first-person
  thought or what they're doing, 3-5 words, lowercase, ≤ 1 emoji, never a
  description or list of the picture (`story.VOICE`, also in the chat's
  overlay rule and `llm.DAY_SYSTEM`); lines they typed before
  (`habits.phrases`) and their taste ride along. Checked in code
  (`story.line_of`: a list, a clock left mid-line, > 6 words or > 42
  characters drops the line, never cut to a fragment; a model's clock only
  comes off either end; one emoji, flags and CJK counted right);
  `clock` puts the real filming time in front ("7:40 am · walk to class").
  Captions (kind `caption`, so the Soft look) hang on their shot once the
  title has gone (a moment under the title starts its caption just after
  it), ≤ 2 a chapter, held 1.4-3 s to read, never past the chapter; after
  the self-check moves shots, `story.fit_captions` rides on the check turn
  and keeps each title inside its chapter and each caption after it, ≥ 1 s
  or dropped. Chapter titles are overlay kind `heading` with their own `look`,
  independent of the captions' one style: every AI title, and any added by
  hand, is `spaced` = thin white widely spaced capitals (Montserrat Light,
  bundled) over an italic line in the same family, with its own calm
  entrance (no card tilt or slam); a title always fits the frame on one
  line by getting smaller (`fitTitle`, ≥ 40% of its plain size, so one
  sized up by hand comes back down), in the typing box too (measured on the
  words being typed); where ink.py asks for a halo it wins over the title's
  soft shadow.
  script / bold / serif stay pickable by hand. `tests/test_story.py`,
  `headingLook.test.ts`.
  Runs only with `OPENAI_API_KEY` in web/.env **and** the AI switch on (the
  "AI" pill in the top bar and in the two-picks popup, `/api/ai`, kept in
  `$VIBECUT_CACHE/ai.json`, off by default; sarah, 2026-10-18), and only for
  a Make that carries the estimate she saw (`/api/make/estimate` → `ai_ok`):
  the popup shows "this edit will cost about $…" before Make. A key is not a
  yes to spend it. `OPENAI_MODEL` overrides `oai.MODEL`.
  Cost is read from each reply's usage, said in the reply and kept in
  `Project.events`. Any failure → the rules' edit, and the reply says so.
  urllib only (no SDK on her Mac). `tests/test_story.py` (stand-in replies).
  Not yet run against the live model.
- **The AI editor** (`web/backend/editorial.py`, `web/backend/prompts/editor.md`;
  barbie, 2026-12-14: "the system prompt for the model that really makes the
  cutting decisions each time footage is uploaded; it has to be wired to
  real timestamps and the video and audio analysis"). On the AI path of Make
  (same gate as the story editor: `OPENAI_API_KEY`, the AI switch on, this
  edit's price agreed) this now plans the edit instead of the chapter
  planner; `VIBECUT_EDITOR=chapters` puts that back (story.py is untouched
  and `tests/test_story.py` pins it). **Her prompt is a file**, sent word
  for word as the start of the system prompt: the editor is changed by
  changing that text, never by code. After it come `editorial.CONTRACT`
  (only paperwork: what the sheet is, what an answer means, what is
  checked), `story.VOICE` (sarah's rule for every line on screen) and the
  creator's taste and talk. **The sheet** is built only from what this
  computer measured, per *clip*, whole, not per rough-cut moment
  (`offered`: the rough cut's window is a hint; a dark or soft clip stays
  and is marked; screenshots and clips left out by hand don't go; over
  `MAX_CLIPS` 60 the strongest by worth, and it says how many it left off):
  the time filmed, the stop, the length, labels, which clips look alike;
  `picture_line` (per stretch: still / moving / busy with the reading, who
  is in frame, whether they look into the lens: signals + faces.json),
  `sound_line` (a voice, laughter, singing, music playing: sound.json), the
  words said with their seconds where a voice is heard (`hear`: the speech
  cache, else heard now on this Mac for up to `HEAR_MAX` 24 clips), and
  frames from the index's own samples labelled "C3 @ 4.0 s" (about one every
  2 s, ≤ 6 a clip, ≤ `MAX_FRAMES` 150). All times are seconds in the clip's
  own file. **The answer** is sequences of shots as (clip, in, out) in those
  seconds with a `why`, `sound` (up / under / mute), `join` (auto / hard /
  lead / trail), a caption and whether it quotes speech; a sequence's title
  on screen is optional; the video's music feel, and why it opens and ends
  where it does. **Its timing is the edit** (`sel.Pick.fixed`): `remix.
  quantise`, `vlog.phrase` and `hold_ending` no longer re-cut such a window
  to the busiest second or stretch it onto a phrase; `editorial.nudge`
  moves an out point onto the half-beat only when it is within
  `BEAT_NUDGE_S` 0.12 s; no ramp, push or flash is added, and the vlog's
  "Smoother cuts" turn doesn't run after it. A second moment from one take
  is the same shot again under its own key (`{id}~e{n}`, `remix.board_of`).
  **Nothing it says is trusted** (`plan_from`, counted in the report and
  said in the Make reply): a clip it wasn't given, seconds that were never
  filmed, a window running past the file (held to it), the same seconds
  twice, the same picture twice (`sel.same_view`: sarah's "no identical
  shots" outranks the prompt's "unless repetition is deliberate"), a cut
  inside a word (moved to the word's edge, ≤ `WORD_SNAP_S` 0.35 s), a
  caption marked as a quote whose words aren't in that clip's speech at
  those seconds (taken off; so is a quote on a clip whose words were never
  read), a sound led or trailed between two different stops (refused: one
  place's sound under another's picture). `sound: up` shots count as
  talking for the music's ducks; `mute` and the joins land as `set_shot` /
  `set_join` on the Make turn (`extra_ops`). The report (what was read,
  each shot's seconds and reason, every correction) is on the `make` event
  (`ai.editor`). **What leaves the computer changed**: before, one frame a
  moment and labels; now several frames a clip, the readings and the words
  heard. The two-picks dialog says so with the price (`/api/make/estimate`:
  `frames`, worked out from the sheet itself, `editorial.estimate`; about
  8¢ to plan 8 short clips against 5¢ before, by each one's own estimate). Not built or not true yet: the
  readings are one a second and frames ~1 s apart, so "a half-second
  glance" is cut on evidence coarser than the cut; clips the rough cut
  rejected by its own rules are not offered (only its trims are lifted);
  the hook, the teaser and a title card are no longer added for it (the
  first shot is the opening); the music feel only sets the pace asked of
  the catalogues; the self-check (selfcheck.py) may still shorten or drop
  its shots afterwards; a cut that runs past the frame's limit is said,
  not shortened. Every number is a prior. `tests/test_editorial.py`
  (stand-in replies; each check a pair differing in one respect). Walked
  through in the app against the stand-in (`design/eval/
  director_ai_standin.py` now plays the editor too;
  `design/eval/2026-12-14-ai-editor-{price,made}.jpg`): on six synthetic
  clips, all one ball on one colour, the look-alike check took five of
  its seven shots out and said so; the two moments left were from one
  take and played. **Not
  run against a live model**: what a real model does with this prompt on
  real footage is unjudged, and the shell's key has no credit.
- **AI Edit on the course key** (sarah, 2026-10-18: "Build it" on putting the
  chat on the course key so it shows when AI is on). `llm.chat_provider()`:
  OpenAI (`oai.enabled()`: key + AI switch) else Claude (its key) else
  nobody; only the chat moves (`interpret`, so the left-rail chat and Chat on
  pause), every other call in llm.py stays on Claude's key. Same SYSTEM,
  state text, history and SCHEMA (strict) on OpenAI, the paused frame at low
  detail. Before sending: `/api/chat/estimate` (free; `llm.estimate`, priced
  for whoever answers, output 600–2500 tokens, priors) puts "Send · 1–3¢" on
  the button, and on the course key a message is answered only when it
  carries that estimate (`ai_ok`, `_chat_gate`). After: the cost is on the
  turn (`Turn.cost`, persisted), in `Project.events` (kind `chat`, also for a
  paid answer that failed) and in the panel's "6¢ spent" (`_ai_spent`: chat
  + AI-planned Makes). The rail reads AI Edit whenever someone answers, else
  History, which then offers the switch (no key: says so, no switch). Idea
  chips above the box fill it, never send. Like other editors' assistants: an
  "About [Shot 3 · 0:12] / Whole video" chip (the clicked shot, else the one
  under the paused playhead) sends that moment's text + frame with the
  message (`ChatReq.t`, `_target`; never a `choose_option`); the AI is asked
  outside LOCK (`llm.prepare` → `llm.ask` → apply), so the app keeps
  working; Stop (`/api/chat/stop`, by the box's `rid`) frees the box at once
  and the answer changes nothing when it lands, its cost still counted; an
  answer landing on another video changes nothing; a failed one offers Try
  again. The app's own first story (no board, no `ai_ok`) is the free rules'.
  `tests/test_chat_ai.py` (stand-in replies). Not yet run live.
  **Caption looks by chat** (sarah, 2026-10-20: the chat said it "can't set
  custom fonts or background-matched contrasting colours"; "Build it"): the
  chat has the Captions tab's controls as `caption_style {captions}` (word
  art / soft, font / own, colour / auto, outline, shadow, background, boldness,
  animation, position) and moves or sizes words with `placement` on
  edit_overlay / add_overlay (set x, y, scale / usual, size, a chapter
  title's look); overlay `all_captions` (kind caption) / `all_titles` (kind
  heading) = one edit (or drop_overlay) each, never their words or timing; part labels, name
  tags, dates and the opening title go one at a time (they share moments on
  screen, so one point would stack them). Every field is `keep` unless asked
  and a number left alone is -1, so the strict schema can't reset the rest;
  `llm.expand` turns the answer into board ops against the edit as it is,
  exactly as the tab would: a new word art starts fresh (StyleBars `PLAIN`),
  a switch turned on starts from what the captions show (`_dress_of` mirrors
  overlayDraw's `dressOf` / `tinted`, word arts' own edges and boxes in
  `ART_DRESS`: keep the two in step), numbers clamped to its sliders (12 read
  as 12%), an unplaced overlay's spot as `CaptionWords` reckons it, enums
  without case, each op reading the edit as the earlier ops in the same answer
  left it (`board.applied` on only the ops added since, so a long answer stays
  quick; an outline or shadow asked before a new word art is read again on it,
  so the order in the answer doesn't matter); in the chat and on pause. What can't land still reaches the
  board, so the turn says "Skipped: …" instead of nothing. The state shows
  CAPTION STYLE (with the word art's own numbers) and each overlay's place
  (an unplaced one: where it's drawn and where a set starts, x 0.5 as the tab's
  Place / Size start; resizing in place is `size`).
  Many changed at once read as one line (`overlays._fold`). A template or
  entrance asked for in words is remembered like one picked in the tab, once
  it landed. What it can't do, it says where in the app it's done. The schema
  is at Claude's limit of 16 nullable fields: `option` / `amount` say
  "unused" instead. `tests/test_chat_captions.py`. Not yet run live.
- **A stretch of time** (Story Director brief §11, plan P0 item 2,
  2026-11-30; `timeline.under`, `web/backend/stretch.py`, `/api/range`,
  `ChatReq.range` + `version`). Hold Shift and drag along the timeline's
  ruler (or mark I and O): the stretch is a band through every lane, the
  chat's chip reads "Editing 0:12–0:18 · <scene>", and what is said or
  picked changes exactly those seconds, never the shot or part around them
  guessed. `timeline.under(board, a, b)` is the mapping: each shot piece
  with its board key, clip and the source seconds it shows there (speed and
  backwards counted; a held frame is one frame), the scenes, captions,
  graphics, sound strips and music under it, and the cuts that would
  isolate it; an end within half a frame of a cut is on the cut, an empty
  space is taken whole. **No new board op**: `stretch.ops` composes `split`
  at both ends (the later cut first, both naming the shot as it is), then
  `set_shot` on the pieces between (`stretch.FIELDS`: speed, sound, effect,
  colour, reverse, mirror, stabilise), `drop_range` to cut it out,
  `add_overlay` for words over it; one turn, one Undo. The chat model
  answers with one `stretch` object beside its ops (never null: every field
  has a "leave it" value, because the schema is at Claude's limit of
  nullable fields; `llm.stretch_change`), ignored when no stretch was sent.
  `stretch.reach` says, from the boards before and after and never from the
  model's word, what reached outside: everything after starts later or
  earlier, the music and sound strips didn't move, a shot outside changed,
  the look is one for the whole video. A stretch names seconds of one state
  of the edit: sent with another `session.version.rev`, or answered after
  the edit moved on, it is refused in a plain sentence and nothing changes
  (the answer's cost is still counted). The app lets a dragged stretch go
  when the edit changes under it, and keeps it (at its new length) after
  its own change. Without AI the stretch still selects: the Edit tab shows
  "These seconds" (Speed, Mute, Cut out), Effects / Adjust / "Add a caption
  over …" act on it through `/api/range`, and the chat says where the box
  is that describing a change needs AI. Escape, "Whole video" or a plain
  click on the ruler lets a dragged stretch go (marks set with I / O stay
  while the playhead is moved). `tests/test_time_range.py` (stand-in model
  replies); walked through in the app with no key
  (`design/eval/2026-11-30-time-range-*.jpg`). Not run against a live
  model; the Shift-drag was driven by scripted pointer events, not by hand.
- **The AI checks its own edit** (`web/backend/selfcheck.py`, `/api/check`,
  `/api/check/estimate`, `/api/check/sheet/{name}`; sarah, 2026-10-18: "lets
  do AI checks own edit"). The story editor sees one frame per moment and
  never the finished cut, so after an AI-planned Make (inside the job, stage
  `checking`) and on "Check my whole edit · ¢" in AI Edit, one call on the
  course key looks at contact sheets of the cut: one still per shot from the
  middle of the seconds it uses, 16 to a sheet at high detail, numbered as
  the timeline numbers them, a strip coloured by chapter (drawn in numpy: no
  drawtext here), plus a list (chapters with seconds and share; each shot's
  clip, time, labels, talking; the phone's look-alike and same-seconds
  hints). It answers with issues (repeat, drags, back_and_forth, opening,
  ending) and fixes (drop / shorten / move), checked in code: at most a
  quarter dropped, none from 5 shots or fewer, a talking shot dropped only
  as a repeat, shortening on whole half-beats and never under 0.6 s. One
  turn of kind `check` (its own Undo, its cost, "What it looked at"); one
  round, never a loop. Make's estimate covers planning + the check (`plan` /
  `check`); a button press carries its price (`ai_ok`); Stop by `rid` like
  the chat; a failed check is a turn that says so and changes nothing.
  Research of open tools (oh-my-cassette, ffmpeg-skill, OpenStoryline,
  ai-video-editing-skill): sheets there are for people or layout checks,
  none has a model review its own cut. `tests/test_selfcheck.py` (stand-in
  replies). Every number is a prior; not yet run live.
- **Two picks up front** (plan of 2026-10-10, step 2; `Setup.tsx`,
  `/api/brief/setup`, `/api/brief/auto {format, look}`, `/api/format`):
  after Footage's "Looks good" one popup asks the **frame** (short ·
  vertical ≤ `SHORT_MAX_S` 90 s / tall · vertical vlog / wide · 16:9;
  default from the upright share of the footage, `brief.suggest_format`)
  and the **look** (the seven of `looks/*.json`, default cozy), then "Make
  my video". They travel as `style.format` / `style.look`: the frame sets
  `export.frame_size(..., want)` for the stage and the export (a chip in
  Frames cycles it; not a board op, so not in the log) and the length
  (`brief.length_for`); the look is the first op when the story is chosen
  (`caption_ops` takes a look id, and dresses the video even with no
  captions). `tests/test_format.py`. `StyleQuestions.tsx` stays only for
  the chat's first message.
  **Where you post sets the frame** (2026-10-27, the user: "ask where I
  post once and remember it, so the default frame matches"; the
  side-by-side of 2026-10-26 had her upright day offered a 60 s Short while
  the vlogs she wanted were 15-minute YouTube videos). Until it's known the
  popup asks "Where will you post it?" — YouTube / TikTok, Reels or Shorts /
  Both — one tap, `POST /api/post-to {platforms}` (the profile's "Where you
  share" names, `brief.PLATFORMS`), kept as `defaults` `post_to` and written
  into the browser's profile too. `brief.frame_for`: any YouTube → wide
  (with the others, the vertical is the Share box's one click); TikTok /
  Instagram only → a short with little footage, else a vertical vlog; the
  answer sets the remembered frame at once (said beside "Which frame?":
  "as you post on YouTube"); a pick made in the popup still wins next time.
  The profile page's pills save the same answer (and clear the remembered
  frame, so the next setup works it out). The profile page's own answers
  (`/api/post-to`, `/api/captions/voice|lines|rules`) work with no video
  open (`_PROFILE_ONLY`; caption memory's profile card was refused without
  one before); the Captions switch still needs one. `tests/test_post_to.py`.
- **Style questions** (`web/backend/brief.py`, `StyleQuestions.tsx`,
  `web/frontend/src/brief.ts`): straight after Footage's "Looks good" (no
  "What's this video about?" box since 2026-10-06, sarah; the description is
  guessed from the shoot, `pitch.guess`, never the model). Since 2026-10-07 (sarah: "build") the popup isn't shown on the main path either: `/api/brief/auto` writes the brief itself (suggested length from `length_marks`, captions = describe, no pace question any more) and the stories are built, the one the shoot suggests is taken and the edit opens in Frames (sarah, 2026-10-07: no story choice for now; the others stay under Story). **Tempo** (`web/backend/tempo.py`, `PaceButton.tsx`; sarah: "you should be able to realize what kind of editing tempo we want"): quick / steady / calm read from the shoot (share of moving vs still shots by `activity`, talking and music from sound.json, median clip length), travels as `style.pace`; talking shots keep their whole window at any pace. The story: on camera most of the time → subject, several days over ≥3 places → place, else time. The top bar is Footage · Edit only, there is no Story / Frames switch (Other stories is under More and closes back into Frames), Media in Frames is two piles like Footage's, Kept = in the video / Left out (sarah, 2026-10-13; `Shelf.tsx`, `/api/pile`, `brief.clip_ops`): a clicked clip plays, says why it's out, and "Move to …" puts its rough-cut window in where it was filmed or takes every shot of it out, one undoable turn, the rough cut's call set to match, one Export button (sarah, 2026-10-07). Both shown with their reason under the tempo button in Frames, changeable there (`/api/pace`, one undoable turn). MOVING 30 / STILL 10 were set on her one shoot; the rest are priors. `tests/test_tempo.py`; Length and a Captions on/off switch (`/api/captions`, one undoable turn) sit in Frames. The popup code remains for the chat's first message: a
  popup asks length / pace / opening / focus, one question at a time, before
  the rough cut is shown. Length, pace and opening travel as `style` on the
  direction and reshape each proposal (`brief.shape`); focus and any
  Claude-tailored question (key only) become direction words. Targets (60 s,
  180 s, pace caps 8 / 5 / 2.5 s) are guesses. Tests: `tests/test_brief.py`.
  **Length is a slider** (sarah, 2026-10-06; `brief.length_marks`,
  `LengthSlider.tsx`): 15 s to everything the rough cut kept, Short / Medium
  / Long marks from how much there is and the kind of video the description
  says (day vlog / trip / event / other), one suggested with a reason; its
  end is what the edit can reach (`brief.reachable_s`: look-alikes count once,
  as `length_ops` never puts one back), not every usable second; it
  travels as `style.seconds` (≤ 75 s = one shot per moment, as `short` did).
  The same slider in Frames ("Length · 2:36") is one undoable turn
  (`brief.length_ops`, `/api/length`): weakest shots out first, else good
  shots back in filming order, their rough-cut window only (`add_shot` takes
  start/end), never a look-alike. Kind lengths and the "plenty" rule are
  priors. `tests/test_length.py`.
  **Captions** (none / describe / transcribe) travels as `style.captions`,
  and a follow-up asked only when there are captions (`when` on the
  question), the look (clean / bold = hype / cozy / quiet), as
  `style.caption_look`. When a story is chosen it becomes one undoable turn
  (`brief.caption_ops`: look + captions; no opening title, sarah 2026-10-06 — a cover image is planned instead). **Describe** = per moment
  the day moves on, "7:42 am · coffee run" (`daylog.py`; clock from the
  clip's recording time + shot offset, phrase from Vision labels, a bigger
  table incl. scenery; with a key Claude may phrase labels + time, text
  only) plus, where a new place starts, its name above the line (`sub`):
  GPS rounded to ~100 m → Apple's geocoder on the Mac (`places.py`,
  `place/vibeplace.swift`; coordinates only, free, cached in
  `$VIBECUT_CACHE/places.json`; a place, area or city, never an address).
  The default when the description says day-in-my-life. **Transcribe** =
  subtitles of what's said (`subtitles.py`): only clips where a voice is
  heard, Apple SpeechTranscriber on the Mac (speech.py, cached), lines
  broken at pauses ≥0.6 s / sentence ends / 42 chars (16 CJK), timed to the
  words, anchored to the shot; prefetched in the background when the brief
  is saved. Words never decide the cut. **Subtitles on the switch**
  (2026-10-26, the user: "make Transcribe reachable … with word confidence
  so uncertain words are shown for me to fix"; until then transcribe was
  only an answer in the chat's popup, off the main path): the Captions
  switch in Frames is Off / Describe / Subtitles (`POST /api/captions {on,
  mode}`, `app.CAPTION_MODES`), one undoable turn that replaces the other
  kind's lines (`STOP_KINDS` caption + part; a title or chapter heading
  stays); the same kind again is no turn; no recogniser or nobody talking →
  409 said where the switch is, nothing changes. Which kind is on is read
  from the board (`_captions_mode`, `overlays.mode` on the session: any
  `heard` caption = subtitles), so Undo moves the switch. The Swift helper
  asks for `.transcriptionConfidence` (speech cache `v3`, `speech.parse`);
  `subtitles.unsure` marks words under `UNSURE` 0.5 on the subtitle
  (`unsure`, bare of punctuation; a word with no confidence isn't marked)
  and every subtitle `heard`; the Captions tab lists "Words to check" (click
  = pick it), the picked subtitle shows them in amber with "Sounds right"
  (`edit_overlay unsure: []`); a retype clears the mark too. A fixed
  subtitle never enters caption memory. The profile's captions default may
  be "subtitles". On the Mac's TTS the recogniser is sure of nearly every
  word (median 1.0): a misheard character (第二部) read 0.96 and a right
  word (Heights) 0.47, so the threshold catches little and isn't a judge of
  wrongness; a context word list (place names, labels, her own lines) for
  the recogniser is the next step, not built.
  `tests/test_subtitles_switch.py` (parser, marking, the overlay fields,
  the switch through the API); `test_talk_speech.py` checks the real helper
  reports a confidence per word. **Ink** (`ink.py`): each overlay's
  colour is checked against the frame behind it (32×18 tone grid per index
  sample, `tones.npy`, written at index time or once from the sample JPEGs
  for older clips); where the look's colour is under WCAG 4.5 it takes a
  tint / shade of the footage's own hue that reads over ≥95% of the band, a
  neutral only if none does; when none does (part light, part dark under
  the words) light words on a tight dark edge + soft shadow, never dark
  words (they vanished into hair and trousers on her footage). Derived per request, never stored in the log. The UI calls
  overlays "Captions". `tests/test_ink.py`. **Dragged by hand**: click a
  caption on the preview to select it, drag to move (snaps to the centre
  lines), drag a corner to size it, double-click for its words; each drop is
  one `edit_overlay` with `place: {x, y, scale}` (block centre, 0–1; null =
  back to its usual spot), drawn by the same `overlayDraw` in export, free
  up to the frame's edge (sarah, 2026-10-18: "all the way to the edge"; the
  safe area only places captions left where they usually go); checks still only warn. "Same place for all
  captions" is one turn. `test_overlays.py`, `overlayLooks.test.ts`. Older answers (day / simple / bold /
  key) map to describe + a look. `tests/test_captions_answer.py`.
  The description is read from the shoot (`pitch.py`: days,
  morning→night, themes, faces, talking, rough GPS; `guess` = the first
  template line, so `kind_of` sees day / weekend / days away).
  `tests/test_pitch.py`.
- **About the day, not the face** (sarah, 2026-10-14, after comparing
  VibeCut's edit of her school day with her own: half of it was her face,
  one chat with a friend held 14 s, food / stairs / night campus were left
  out). `tests/test_day_picking.py`. **Talk said to the audience vs talk
  overheard** (`trim.addressed`): faces.json rows are now `[presence, edge,
  people, facing]` (`vision.face_track`; the Swift helper adds each face's
  yaw, looking in = |yaw| ≤ 25°; older 2-column caches are re-read once on
  project open, `indexer.refresh_faces`, Mac only). Talking while looking
  into the lens keeps its sentence; talking turned away, or two people with
  no direction read, is chatter: `CHATTER_S` 3 s in the rough cut, cut by the
  pace like any shot, not counted as talking by `tempo.read`. No face at all
  (narration from behind the camera) changes nothing. **Every stop first**
  (`brief.spots`, `weakest`): a new stop when GPS moves > 150 m or 20 min
  pass; shortening (`shape`, `length_ops`) drops from the stop with the most
  shots, lengthening brings back stops not shown yet. **Shorts** hold no
  moment over `SHORT_CAP_S` 3.5 s (`brief.cap_for`, also `/api/pace`). **Lit
  night** shots (after 6 pm, contrast ≥ 0.4) are never left out for quality
  (`storyboard.lit_night`). **Swipe**: cozy and hype join parts with a whip
  (xfade slideleft + sideways smear, `export.swipe_blur`; the player slides
  both pictures, `joinView.swipeAt`); needs a dissolve's handles, else a cut.
  All numbers are priors from one of her edits. Not yet run on her clips.
- **What a moment is worth** (`web/backend/worth.py`; outside evaluation of
  the Oct 16 demo, sarah: "implement"). Every Shot gets `worth` (0..1) and
  `worth_why` in `shots_from_clips`: craft (`score`) plus feeling (laughter
  ≥2 heard seconds, singing, talking to the lens, from sound.json, which
  nothing used for picking before), label rarity across the shoot, the
  first face-free shot at a new stop ("first look at a new place"), minus a
  little for a face with nothing said. `shape` and `length_ops` rank by it
  (hook = the strongest moment, not the best-exposed), and `weakest` drops
  from the stop with the most shots *per its importance* (its best worth),
  so screen time follows what happened at a stop, not how much was filmed;
  a stop's last shot still goes last. Look-alike collapsing stays on craft.
  Weights are priors. `tests/test_worth.py`.
- **Music at social volume**: the bed's `set_music` asks for levelling
  (-14 LUFS, `audiomix.write_wav`: since 2026-12-07 measured, one gain and a
  numpy lookahead limiter with a hold, `level_buf` / `limit`, in place of
  ffmpeg's one-pass loudnorm; the encoded file's peak is checked after,
  `ship_peak`: since cycle 4 it dips only the 50 ms windows where the AAC
  rings over -1 dBTP, the whole file turned down only if that isn't enough,
  measured again after each turn-down since cycle 26, `SHIP_TRIES`; a song
  mastered into hard clipping is mended first, its flat tops drawn back on
  the curve either side, `music.declip` via `audiomix.song`, cycle 38,
  `tests/test_declip.py`),
  preview and export alike; the Oct 14
  school-day edit was -20 LUFS against her own -15. `tests/test_loudness.py`.
- HDR (HLG/PQ) footage: thumbnails and samples are tone-mapped to SDR in
  `media.to_sdr` so they look like the phone showed them; measurement frames
  are untouched. `tests/test_hdr.py`.
- **One colour description per export** (2026-11-30; `export.ONE`,
  `colour_of`, `hdr_as_filmed`, `sdr_lut`; `tests/test_export_colour.py`).
  The export converted no colour: each shot kept its clip's matrix and range
  through the stream-copy join. Measured on one picture encoded five ways
  (BT.709, BT.601, untagged HD, full range, untagged SD): the file changed
  description at the cuts and its header named the first shot's; the same
  patch came out up to 50 (of 255) apart from shot to shot as ffmpeg reads
  it (its decoder carries the last description into an untagged shot), 27
  read by the header alone, 21 in Chromium (which follows the frames; its
  miss was the untagged SD clip, BT.601 in the preview and BT.709 once
  scaled to 1080p). With captions on (one more encode, tagged as its first
  shot) it was worse: an SDR shot after an HLG one played as HLG, about 40
  off, and the caption layer vanished after the first cut where the
  description changed. **Now** every shot is brought to BT.709, limited
  range, 8-bit 4:2:0 as it is scaled (the conversion rides on the first
  scale, no extra pass), held again after the effects, and every segment,
  gap, dissolve run and the final encode carry the same four tags: within 2
  of the picture in every shot, read frame by frame or by the header.
  **A clip that doesn't say** is read as the preview read it, since
  converting it changes its pixels: Chromium on this Mac, read back from a
  canvas at 25 sizes, takes it as BT.709 from 720 wide or 576 high as stored
  and BT.601 below, limited range (`UNTAGGED_709`; ffmpeg's own default is
  BT.601 at every size). The true thresholds lie somewhere in 660–720 wide
  and 500–576 high; Safari wasn't measured. **HDR**: all 119 real clips on
  this Mac are iPhone HLG, so this is the common case. An edit whose every
  shot is the same HDR is left exactly as it was (`hdr_as_filmed`): HLG on
  every frame, 8-bit H.264, the look's table applied to HLG-coded pixels.
  Whether an HDR shoot should come out SDR is the creator's decision and
  wasn't made here. An HDR shot among SDR ones can't keep its own
  description, so it goes through the thumbnails' tone map
  (`media.sdr_signal`, the float core of `to_sdr`, as a 65-point table
  applied in 10 bits; on a real 4K frame within 1.4 on average of `to_sdr`
  of that frame) and the export notes "N shots filmed in HDR are shown in
  standard range…"; those shots take about twice as long to render. Also:
  `stable.py`'s numpy path wrote untagged BT.601 files at any size (a
  steadied HD shot was about 20 off in the browser, preview and export, and
  an HLG one lost its HLG); it now writes its clip's own description (cache
  key `numpy2`). Captions take the file's matrix. Not done: primaries and
  gamma between SDR standards aren't converted (a BT.601 clip is tagged with
  BT.709's; a few units at most, not measured); a 10-bit SDR clip is 8-bit
  before the grade, not after; Chromium shows a pure HLG clip darker than
  `to_sdr` does (mid-grey 99 against 137), so in a mixed edit the mapped
  shot matches its thumbnail, not the player. Two older tests read their
  files through ffmpeg's quick conversions, which shift with the tags; they
  now read properly (`test_export.py`, `test_clip_tools.py`; both pass on
  the old export too).

- **The vlog grammar** (`web/backend/vlog.py`; 2026-10-19, after the creator
  watched a made video: "the cut is too random, not those pretty vlogs on
  YouTube"). A tall or wide Make, when no reel is being copied, is cut like
  a vlog, not a reel: `make.PRIOR` holds 3–6 s a shot (hook 3 s), no speed
  ramp, no flash, only the hook pushes; the picker refuses shots filmed
  under 2.5 s (`select.choose(min_s)`) and a vlog that lands under 90% of
  its length asks for more moments once. Picks are regrouped into *scenes*
  (`brief.spots`: a place, twenty minutes; at most 7), each stop sequenced
  wide → medium → close from face area + detail labels, look-alikes apart,
  ending on a detail or a face; folded scenes keep the day's order. Holds
  follow stillness (`activity` < 15 ×1.5, > 40 ×0.7, clamped 1.5–7 s), cut
  in before the action (`select.window`); since cycle 25 the movement is
  read at frame rate (`vlog.read_motion`: inner.py's reading, ranked onto
  the index's scale; the index's once-a-second reading had London's steady
  long clips as walks; `VIBECUT_FINE_HOLD=0` = the index;
  `tests/test_fine_hold.py`). A long still clip may be told in two
  pieces with its middle left out (a jump cut, `vlog.jump_cuts`,
  `remix.pieces_of`; off by default, `VIBECUT_JUMP=1`: on London both
  judges scored it lower, cycle 26; or as a run of quick pieces over the
  whole take, as the pros' quiet b-roll jumps are, `vlog.jump_runs`,
  `VIBECUT_JUMP=2`, which lost harder, cycle 27; `tests/test_jump_cuts.py`). Shorts are unchanged. Judged on
  the one real shoot (42 clips: 27 shots of 0.6–3.9 s in 45-min sessions →
  20 shots of 2.6–6.8 s in 7 scenes, 73 s of the 90 asked: the footage is
  short). Every number is a prior. Then, the same day, the rest of the plan:
  **continuity** (`vlog.flow`: inside one stop, among the orders that keep
  wide → medium → close, the one the joins checker scores smoothest, with
  look-alikes apart and the scene still ending on a detail or a face;
  never across stops, so the day's order holds) and the smoother's nudge
  onto movement runs after a vlog Make as its own "Smoother cuts" turn
  (user decision 2026-10-19: Make is the machine's own edit, so this is
  not cutfix; it still never touches a hand-cut edit); **phrases**
  (`vlog.phrase`: the hook on a whole beat, every scene a whole number of
  two- or four-bar phrases, shots inside a scene where the action ends,
  not on the beat; the closing shot takes the slack); **natural sound**
  (the vlog's own sound at 1.0, music at `vlog.MUSIC_GAIN` 0.5 settling to
  `SETTLE` 0.6 of that inside each scene via the bed's duck list, so it
  rises at a scene change; `set_join carry_out` inside a scene = L cuts;
  since cycle 22 a loud place is turned down to the edit's middle place
  sound + `PLACE_OVER_DB` 3 dB, never up, talk as filmed,
  `vlog.place_levels`, `VIBECUT_PLACE=0` = off: London's clips spanned
  34 dB and the street buried the song; `tests/test_place_levels.py`);
  **one word per scene** (`POST /api/scenes/{beat}/verdict {keep|cut|
  longer}` from the Watch screen; cut and longer are one undoable turn
  each, every word is a `scene_verdict` event on the project with the
  scene's labels and holds — the calibration record — and `habits.derive`
  reads cut / longer as removed / held; `launchlog.summary` counts them).
  Tested in `tests/test_vlog.py` and the wide Make in `test_make.py`.
- **The beat sheet** (`web/backend/beats.py`, 2026-11-10; sarah: Make "doesnt
  understand how to develop films like a filmmaker, it just takes the final
  taste and turn it into a mashed video", then Build it on "beat sheet
  first"). A tall or wide Make plans the spine before picking a moment:
  chapters from the day's stops (closest-filmed join first; a stop under
  `MIN_STORY` 3 moments joins its nearest), their share of the time (one
  peak, the chapter with the strongest moment, at the pros' ~1.9x; the
  first ~1x; the last ~0.86x, the wind-down) and each chapter filled as a
  setup (of its first 3 moments, the one that looks most like a place) ->
  steps (wide -> medium -> close, then `vlog.flow` for smooth cuts; setup
  and payoff never move) -> payoff (its strongest moment, held at least the
  pros' payoff length) -> on the last chapter, a sign-off (someone talking
  to the lens in its last third). The reason to watch is held back from the
  chapters to open the video. Every ratio is read from `taste/descriptions`
  (the AI editor's shot jobs on 87 pro vlogs, `beats.measured`; the shorts'
  spine, read whole, the length of ours); `Pick.job` carries the job; the
  Make reply says the plan. What a moment shows can't name its job (a
  reader of faces / voice / motion / labels names pros' setups 11% right on
  an unseen creator), so jobs come from position. Rules only (the Claude
  judge re-picks old sessions, not chapters). A chapter gets no more moments
  than its clips can give (one a clip, two from a long one) and at most
  `SEAT_SLACK` 1.25 of its share. The taste model's order changes
  (`tastepick` filming order / strongest last / wide first / another
  opening) move only the steps between a chapter's setup and its payoff
  (`_pinned`), and the plan's sheet rides through `copy_plan`; the reply
  says only what the cut does (`beats.describe` reads the made plan).
  What she told the Director outranks the sheet (`beats.plan(boost=, lift=)`,
  as `select.choose` takes them): her highlight's chapter is the peak, gets
  `lift` more of the time and opens the video (a step of it, never its setup
  or payoff). A thin shoot's stops join into one chapter (`MIN_STORY`), so
  `tests/test_scene_lock.py` walks the lock through on the scene grammar.
  Spare seconds (to reach the promised length, or a scene's musical
  phrase) are shared across the shots in even steps, each as far as its
  footage goes (`vlog._spread`, `vlog.fill`; cycle 11: poured onto one, a
  still shot sat at 7 s among 1-3 s ones). A clip that is already a montage
  is read for its own cuts by `inner.py`, off by default (`VIBECUT_INNER=1`:
  a window's ends move off slivers of its pieces; both judges scored that
  lower on the one shoot that has such a clip).
  `VIBECUT_BEATS=0` = the scene grammar above (on the London benchmark,
  cycle 9, the scene grammar scored 7.74 against the beat sheet's 3.04 and a
  plain even cut's 6.53: the reorder costs shots following on and smooth
  lengths; kept as the default on her bigger shoot's result until more
  shoots decide). `VIBECUT_TEASER=0` = no teaser. The teaser's glimpses
  are each whole beats; letting them quicken into the drop off the grid
  (`vlog.loosen_teaser`, `VIBECUT_TEASE_LOOSE=1`, cycle 23) lost on the
  critic's alternation reading and is off (`tests/test_loosen_teaser.py`).
  The critic's reading of lengths on the beat counts only what sits there
  above chance (cycle 24: the pros' tempo goes unread under talk, so they
  were measured on a coarser grid than a Make whose song is heard). `tests/test_beats.py`;
  `design/eval/beats_eval.py [--modes …]` scores it on a real shoot with the
  taste model. On her 115-clip shoot (2026-11-10, AI off): -9.1, against
  -10.2 with the setup and payoff free to move and -12.1 for the scene
  grammar; every version still under every good vlog (-3.8 to 18.5).
  Holding each chapter to its share of the seconds (stretching its b-roll)
  scored -13.0 there and was taken out: the seats set the share, the holds
  follow what each shot is.
  **The house style** (`web/backend/house.py`, 2026-10-24; the user: "how
  can we make that kind of vlog that people love?"). The Oct 23 merge
  (449ce21) kept main's `make.py`, which never had the vlog grammar, so
  from then until this date a tall / wide Make ran none of it (test_vlog
  and test_make failed on it). Restored, and re-cut to what taste/ measured
  instead of the 3–6 s guess: `house.recipe` reads `taste/fingerprints/`
  and `taste/descriptions/` (median 2.5 s, quick shots ~1 s, held p90 up
  to 16 s; b-roll ~2.2 s, talk to the lens ~3.2 s; music under ~2% of
  talking time); `make.fingerprint` takes it for tall / wide (a short keeps
  `PRIOR`: the house's short numbers put every cut on the beat and scored
  lower). `vlog.hold_for`: talk keeps its sentence, a laugh is held, one
  still rest per scene holds `REST` b-roll lengths, b-roll shortens
  smoothly with movement (a walk ~1 s); `vlog.cutaways`: talk never runs
  into talk while there's b-roll; `vlog.talk_out`: the bed steps out
  (`TALK_OUT` 0.05) under talk; `phrase` keeps talk, laughs and the rest
  as held; `make.fit_beat` is the one beat fitter (tastepick's refit uses
  it; its rhythm_by_role variant is off for vlogs); a vlog's stop lines sit
  bottom-left (12% of good vlogs' word time is at the top). Cozy no longer
  fades from / to black (2 of 25 good long vlogs open on black, none
  close). `describe.from_board` now reads music as the share of time it's
  heard (`heard_share`: not ducked below `HEARD` 0.2, or in the footage's
  own sound), as a real vlog is read; before, any track read 1.0.
  `design/eval/house_style.py` scores a Make on her cached shoot (77 clips,
  cached Openverse tracks): wide −10.5 → +1.27 on the taste model (good
  long vlogs 0.15–14.8: from below all of them to above one), short −1.45
  → +1.88 (`design/eval/2026-10-24-house-style-{before,after}.json`). Still
  out of range: unevenness (0.5 vs 0.8–1.6) and held shots (3 s vs 5–16 s),
  because her clips are filmed 3–5 s; the model also counts the lowercase
  Soft captions against it (31% capitals in good vlogs), left as her
  decision. Every number not read from taste/ is a prior. `tests/test_house.py`.

- From montage-vlog-compiler (MIT; see NOTICE), four pieces:
  - **Evidence levels** (`cutgrammar/evidence.py`): every finding names
    what it rests on — meta / still / motion / audio. A finding whose
    reading the media lacks gets verdict `pending` ("not checked"), value
    kept. `load_index()` carries no motion. Rough-cut "shaky" is only a warning
    at the gate, never a rejection: guessed from stills, it threw out 17 of
    42 handheld videos once music stopped counting as talking.
  - **Inventory** (`cutgrammar/inventory.py`, `inventory.py`): read-only
    sha256 manifest of a shoot folder; verify names missing / changed /
    unexpected files. CLI only, not wired into import.
  - **Preferences** (`web/backend/preferences.py`): each edit turn is a
    candidate; only the creator sorts it. Only "every video" (needs rule +
    when + when-not) and "this video" are ever reused, and only confirmed
    rules reach the model. Undone edits can't be confirmed. Long-term rules
    live in `$VIBECUT_CACHE/preferences.json`.
  - **Voiceover mode** (`web/backend/voiceover.py`): opt-in fourth proposal
    from the creator's SRT or script. See the amended non-goal below.
    **Reachable and complete since 2026-10-26** (the Audio tab with nothing
    clicked, "Add a voiceover…", also under the name menu; `Voiceover.tsx`):
    a recording (any sound or video file) is uploaded to the cache
    (`/api/voiceover/upload`) and heard on this Mac (`speech.transcribe`,
    nothing leaves it; `voiceover.from_transcript`: one line per sentence,
    split again at a pause ≥ `LINE_PAUSE_S` 0.8 s, timing `measured`), or
    the subtitles / script are pasted as before. `POST /api/voiceover {path |
    text, locale}` lands one undoable turn of ops on the working board, never
    a regenerated one: `choose_option voice` (each part exactly as long as
    its line), the look, caption style and music the edit had, the recording
    on its own sound strip (`board.add_audio`, `role: voice`, name "Your
    voiceover"; `audiomix._place` reads the file, `strips_of` carries it)
    with the music ducked under it wherever it plays (`audiomix.render`
    adds `[at, end, bed.TALK_DUCK]` to the bed's ducks; preview and export
    alike), and the narration's words as captions anchored to the edit at
    the voice's seconds (`voiceover.caption_ops`: heard lines broken by
    `subtitles.lines`, marked `heard` with the `unsure` words; a file's or
    script's lines shown as written). A line nothing filmed shows stays an
    **empty space** on the timeline carrying the line's words, listed under
    Audio › Voiceover; a clip dragged from Media onto it is `board.fill_gap`
    (the shot's window of the gap's length around its best moment, so the
    line stays as long; a shorter shot leaves the rest empty). Not a Mac:
    the dialog says hearing needs macOS 26 and still takes subtitles or a
    script. No model writes or picks anything. Every number (the pause, the
    caption tail, the duck) is a prior; the recogniser's line breaks are
    not yet judged against a creator's real narration.
    `tests/test_voiceover_app.py` (a `say`-made narration through the API,
    export audio checked against it; needs macOS for the hearing part),
    `design/eval/2026-10-26-voiceover.png`.
    **Hold to record** (the user, 2026-10-26: "press hold and do a voice
    over"; `HoldToRecord` in `Voiceover.tsx`, in the Audio tab with nothing
    clicked and at the top of the dialog): press and hold (or hold R, taken
    in the capture phase so the timeline's keys never see it) = the picture
    plays from the playhead with its own sound at `transport.QUIET` 0.2
    (`setQuiet`), the mic is live with a level meter, `MediaRecorder`
    records; release = both stop and the take goes as one file to
    `POST /api/voiceover/record` (headers `x-at` = the playhead second,
    `x-type`, `x-locale`). The original is kept in the project's own folder
    (`projects.folder(pid)/voiceover/take-NNN.*`), converted with ffmpeg to
    the 16 kHz wav the recogniser reads, heard on this Mac, and lands by the
    same path as a dropped recording: `voiceover.take` (lines in edit time),
    `merge_takes` (a take over an earlier one replaces that stretch: the
    older strip is trimmed to the pieces before and after, ≥ `MIN_PIECE_S`
    0.3 s, its lines under the new take dropped), `script_of_takes` (the
    takes together are the script, `recorded`, timing `measured`: the one
    case the picture is locked to the voice, and the proposal's note says
    so; SRT stays `estimated`, a script `text_only`), one strip per take
    piece at its second (`strip_ops`, `add_audio` with a `start` / `end`
    window), subtitles as heard captions, one undoable turn
    (`app._voiceover_turn`; `_voiceover_snapshot` keeps the creator's own
    shots on the lines the new take didn't cover). Each take is a
    `voiceover` event (`how: recorded`, `at_s`, `seconds`, `heard`). The
    mic refused: said under the button, the drop / script way stays. No
    recogniser: the take still goes under the picture, the reply says
    macOS and offers typing the lines; a take under `MIN_TAKE_S` 0.4 s is
    refused. `tests/test_voiceover_record.py` (a `say`-made take posted as
    held from 3.0 s: strip at 3.0, lines heard, export audio carries it
    from 3.0 and not from 0, a second take trims the first, Undo, no
    recogniser). `MediaRecorder` can't be driven headless and the Browser
    pane blocks the mic, so the walk-through posted the take to the
    endpoint and shows the refusal line under the button
    (`design/eval/2026-10-26-voiceover-record.jpg`, `…-take.png`); the
    recording itself is not yet tried by hand. Priors: QUIET, MIN_PIECE_S,
    MIN_TAKE_S.

- **The Director** (`web/backend/director.py`, `/api/director…`,
  `Director.tsx`; the user's brief of 2026-11-30, "AI Story Director":
  audit against the repo, the gaps and the plan in
  `design/specs/story-director.md`; this is its first slice). A talk about
  the footage before it is cut, between Footage's "Looks good" and the two
  picks (`App.startQuestions` opens it until `session.director.done`; the
  name menu's "Talk it through…" reopens it, and on a made video ends in
  "Make it again with this"). Three ways on: **talk it through**, **tell
  the story** (her own words about the whole video), **surprise me** (as
  before, no questions). **Scenes** are `brief.spots` stops with a name
  (`director.scenes`: daylog's phrase, else the place, else the part of
  day; id `sc<first clip id>`). **Questions** (`asks`, ≤ `ASK_MAX` 4, one
  per scene, the ending last): the strongest moment (worth.py), a laugh
  (sound.json), something filmed once, the most footage, the last thing
  filmed; each shows `PREVIEW_S` 6 s of the clip on a loop, says why it is
  asked, offers suggested answers (`CHIPS`), a box and hold to talk, and
  can be skipped. **Facts** (`Project.director`: story, facts, skipped,
  audio): her words as given, the scene, its clips, the seconds shown; a
  tap sets `means` (`highlight` / `leave_out` / `ending`), free words are
  read by a short word table (`read_means`) and marked `read: "rules"`,
  shown as "I took that as …" with "Not what I meant"; a guess is never
  stored as something she said. **Effects** (`director.effects` →
  `make.start(told=)`; the talk outranks the measurements): a highlight
  adds `HIGHLIGHT_W` 0.3 to its shots (`select.choose(boost=, lift=)`: they
  win their session, the session's quota is lifted by `HIGHLIGHT_LIFT`,
  the hook comes from them, the pick's why says "you said"); `leave_out`
  adds the scene's clips to this Make's rejected set only (they stay in
  Media); a line that passes `story.line_of` goes on screen at that scene
  as typed, before caption memory (`make.plain_lines(told=)`, and it
  stands over a writer's line); a quiet ending holds the last shot
  `QUIET_END_S` and takes its line off; labels her story names get
  `MENTION_W`; with AI agreed, all of it rides on the planner's prompt as
  her words (`context`). The taste pick is skipped when she named the
  highlight or the ending (a version that opens elsewhere would undo it).
  The Make reply ends "From what you told me: …" and claims a line only
  if it is on the board; the `make` event carries the talk (`director`),
  for guided against unguided. **Her voice needs her yes**: hold to talk
  → `POST /api/director/voice` keeps the take under
  `projects.folder(pid)/director/`, hears it on this Mac and hands back
  words to confirm (not an answer yet; no recogniser → 409 "type it
  instead", the take not kept); a confirmed spoken fact has `audio.use`
  false; only `POST /api/director/facts/{id} {use_voice}` sets it; after
  Make the approved ones land as one turn "Your voice, from our talk"
  (`_director_voices`: `add_audio` voice strips where each scene starts,
  heard captions, music ducked), undoable alone; forgetting a fact deletes
  its recording, `DELETE /api/director` everything. `session.version`
  (`app._version`: the turn log's ids and which are undone) names the
  state a talk or an answer was about. `HoldToRecord` took `send`, `label`
  and `hotkey` props for this. Without AI no model asks or reads anything.
  **With AI, priced first** (the user, same day: "Yes, priced first"; the
  course key through `oai.ask_json`, only when `oai.enabled()`): the
  opening's cards carry the price (`director.price`: `AI_IN` / `AI_OUT`
  900 tokens a reading ≈ 1¢ on the course model, `most` = every moment
  answered and followed up plus the story) and a tick "Let AI read what I
  say"; picking a card with it is her yes to at most that
  (`/api/director/mode {ai_ok}` → `state.ai {ok, spent, calls}`; the
  switch on is not a yes). Then an answer **in words** is read by the
  model (`read_answer`, outside LOCK via `_director_read`; a tap alone is
  never sent): what it means, a line for the screen, and at most one
  follow-up per moment (`FOLLOW_MAX` 1; `/api/director/follow`, her reply
  joins the fact's `more`, the model reads once more and is told not to
  ask again). `check_reading` holds it: her tap outranks its reading; a
  line survives only if it is word for word hers (`_within`) and passes
  `story.line_of`; a follow-up is one question or none. Its reading is
  `read: "ai"`, shown as "AI took that as …" / "AI picked your words …"
  with "Not what I meant" / "Don't use them" (a meaning she sets is
  `read: "you"` and nothing re-reads it). Told the whole story, the model
  places it on scenes (`read_story` → `story_facts`, kind `story`:
  replaced on a retelling, never over an answer she gave about that scene
  herself, never a line on screen by itself). **Only text goes**: her
  words and each scene's time, place and labels; no frame, no recording.
  Every call is a `director` event with its cost (a failed one too) and
  counts in `_ai_spent`; used up, switched off or unreachable → the
  rules' reading stands and the reply's `note` says which. An unknown tap
  id is refused (it was read as no tap). `tests/test_director_ai.py`
  (stand-in replies: good, wrong and failed). Walked through against a
  stand-in (`design/eval/director_ai_standin.py`, launch config
  `backend-standin-ai`; `design/eval/2026-11-30-director-ai-*.jpg`).
  **Not yet run against the live model**: what a real model asks and
  reads is unjudged, and `AI_OUT` is a guess at its thinking. Not tried:
  the microphone in a real browser (the Browser pane blocks it; the
  endpoint was fed a `say`-made file), her words reaching a live planner. An
  approved recording isn't fitted to its scene's length. Her lines from
  the talk don't yet enter caption memory. Every number is a prior.
  `tests/test_director.py` (each effect against the same Make with no
  talk; consent with a spoken answer); walked through in the app
  (`design/eval/2026-11-30-director-*.jpg`). `tests/test_story.py` had one
  failing check before this work ("the look lands as its own turn").
  **Every answer is said back, and the whole video can be talked about**
  (sarah, 2026-12-06, typed under the question about a night scene: "can
  you not just follow chronological order"; the talk read nothing in it,
  showed its next question and changed nothing). `director.read_wants`
  reads words about the whole video wherever she says them (an answer or
  the whole-video box): her sentence, "keep it in the order I filmed it",
  "why is it out of order" ask for the filming order (`{"order": "time"}`);
  "in order to" doesn't; "it doesn't have to be in order" gives it back.
  Kept as `state.wants` with her words and the answer they came in; an
  answer that was only that is marked `want`, so it is never a caption or
  read as about its scene, and with AI agreed for the talk it isn't sent
  (nothing to read, nothing spent). Said back at once under her words
  (`wants[].says`, "Not what I meant" = `/api/director/unwant`), and when
  there is a cut it is put in filming order then and there as one turn,
  "In the order you filmed it" (`chrono.ops`: the teaser part dropped, a
  Hook / Opening part's shots back into the stop whose hours hold them,
  each part and the parts sorted by when each moment was filmed; a locked
  scene or a part with voiceover gaps keeps its place and its order).
  Every Make after it follows it (`effects` `order` → `make.start`: no
  teaser, `chrono.plan` puts the hook back and lets the day's first shot
  open the video, no strongest-last, no taste-model reorder; with AI
  chapters they move with their picks and her words ride on the planner's
  prompt). A highlight then gets more time in its place, not the opening.
  Every other answer says what it does under it (`facts[].does`): left
  out, the highlight, the line that goes on screen, or that the rules
  can't act on it and it doesn't change the cut. `tests/test_told_order.py`
  (a vlog Make out of order without the words, in order with them, the
  turn undone and redone, AI not called for the instruction against an
  ordinary answer that is).
- **Where the 2026-11-30 branches meet** (merged here the same day, on
  the user's "Yes, merge them": Your style and the studio workspace, the
  lockable storyboard, time-range selection, versions of a video; each
  carried main's PRs #58–#62 with it). Three ways to change a shot's
  colour now sit side by side and are drawn in one order, in the export
  (`export._fit`) and the player (`transport.paint`) alike: **matched to
  its part** (`match.py`, entry `tone`) → **her own sliders** (main's
  `tone.py`: `brightness` / `contrast` / `saturation`) → **the part's
  lean** (`moods.py`) → the look's LUT. Mind the names: main's module is
  `tone`, the match's board field is `tone`; in `_fit` the match arrives
  as `matched=`. The Adjust tab shows them as Colour of every shot · Mood,
  part by part · Match my clips · Look; a mood's light and punch overlap
  the sliders (the mood adds warmth, the part level, and levels that add
  up), which is hers to prune. **A lock holds the colour too** (since the
  integration below; as first merged it held only the cut): a match, a
  part's or a shot's mood and the sliders are refused on a scene locked
  whole and land on one narrowed to its shots and words; a review note
  that would cut into or lean a locked scene is refused by the board and
  the note says the scene is locked (`api_review_apply` reads
  `turn.skipped`). The Director's dialog
  (`Director.tsx`) is gone: the studio's Story workspace
  (`StoryStudio.tsx`) is the same talk on the same endpoints, and the
  Scenes cards read "what it is for" from the Director's facts.
- **A mood per part** (`web/backend/moods.py`, op `set_mood`, `Mood.tsx`;
  the brief's sections 22.4–22.5, on the user's "Yes, per scene",
  2026-11-30). **Not a different look per scene**: the video keeps its one
  look (the bet's "one LUT" stands) and it is *leaned* along three plain
  directions, two steps either way: warmth (cooler … warmer), light
  (darker … brighter), punch (softer … punchier: contrast and colour
  together). Three levels that add up: the whole video (`board.mood`), a
  part (`beat.mood`) and a shot (`entry.mood`, kept through a cut, never
  copied as a setting); together held to `LIMIT` 3 steps. A part's own
  lean survives a change to the whole video and a shot's survives a change
  to its part (the brief's "global changes preserve local overrides").
  `set_mood {all | beat | shot, warm, light, punch | mood}` gives one
  level whole (all zero = off); four shortcuts (`MOODS`: Soft, Golden,
  Crisp, Moody) are points on the same directions. `timeline.layout`
  puts the summed lean on each shot as numbers (`moods.numbers` →
  `{p, r, b, k, s}`); one formula, `clip(gain·in^p)` → contrast about the
  middle → saturation with SVG's own weights, drawn by the player as an
  SVG filter (`ToneDefs moods`, `transport.paint`: after the match,
  before the join and the effect) and by the export as `lutrgb` +
  `colorchannelmixer` after the match and before the look's LUT
  (`export._fit(mood=)`). So a lean shows in the player at once, while
  the look's own colour is still export-only. Adjust tab, "Mood, part by
  part": pick the whole video, a part or the clicked shot; tap a shortcut
  or a step; each tap is one undoable turn, put in words ("“Morning” is
  warmer and a little softer"). The review pass does it too, free
  (`review.leans`, `_lean_ops`): "make this part warmer", "that last shot
  felt too dark", "the whole thing softer" are one step at the level the
  note is about, on top of what is there; not when the note is about the
  music, the words or the cuts. Not from the chat (its schema is at the
  limit). Not built: a mood chosen for her (nothing is measured or
  decided here), grain, a different look per part. `WARM_STEP` 0.035,
  `LIGHT_STEP` 0.075, `PUNCH_K` 0.07, `PUNCH_S` 0.08 are priors.
  `tests/test_moods.py` (each direction against the same pixels left
  alone; the levels; the exported file against the formula),
  `toneView.test.ts`, additions in `test_review.py`;
  `design/eval/2026-11-30-mood-*.jpg`.
- **Match my clips** (`web/backend/match.py`, `/api/match…`,
  `MatchClips.tsx`, `toneView.ts`; the brief's section 22.2, on the user's
  "Yes, opt-in", 2026-11-30). The one place a measurement is acted on
  outside Make, in the only form the rule below allows: asked for, shown
  before and after, one undo, never by default. Adjust tab, "Match my
  clips" → "Show me what it would change" (`POST /api/match/preview`,
  changes nothing): each shot is compared with **its own part of the
  board**, never a standard and never across parts (a warm room after a
  cool street is the day). Read from the index's sample frames inside the
  seconds the shot uses (`pixels_of`, ≤ `SAMPLES` 3 at 48×27, cached):
  brightness = the middle value of every pixel (`stats`; a mean of "the
  mid-tones" moved the wrong way on a picture with a lot of black, which
  the discrimination test caught), colour = the red/green and blue/green
  of pixels that are nearly grey (`GREY` 0.18; under `MIN_GREY` 0.04 of
  the picture the colour isn't read and only brightness moves, said in the
  row; a cast heavier than `GREY` is a look someone chose and is left).
  `tone_for` moves a shot `STRENGTH` 0.7 of the way to its part's median,
  nothing inside `EXPO_TOL` 0.035 / `CAST_TOL` 0.025, held to `P_RANGE`
  (about half a stop) and `GAIN_RANGE`; the tab's "How far" slider scales
  it. A shot alone in its part has nothing to match to. Her yes
  (`POST /api/match`) is one turn "Matched your clips" of `set_shot
  {tone: {p, r, b}}` ops (a shot matched before and now inside the
  tolerance goes back to as filmed) and a `match` event carrying every
  row's readings, target and tone (the calibration record);
  `/api/match/clear` and `set_shot tone: null` take it off. `tone` lives on
  the board entry but is not one of `SHOT_FX`: it belongs to this footage
  in this part, so Copy / Paste settings and My resources never carry it;
  a cut keeps it on both halves; a held frame doesn't take it (not
  built). One transfer, `out = gain_c * in ** p`: the player draws it as
  an SVG `feComponentTransfer` per distinct tone (`ToneDefs`,
  `transport.paint` puts it before the join and the effect), the export
  as `lutrgb` with the same numbers, after the scale and **before** the
  look's LUT (`export._fit(tone=)`): evened out first, graded after. The
  look's own fit (`_story_pixels`) still reads the footage as filmed. Not
  built from section 22: a look per scene or clip, white balance against
  skin, grain as part of a look, the LUT in the player. Every number is a
  prior. `tests/test_match.py` (a known darkening and a known cast, each
  against the same clips untouched; the exported file measured against
  the formula), `toneView.test.ts`; `design/eval/2026-11-30-match-clips.jpg`.
  Found on the way, not fixed: several `add_shot` ops in one step onto an
  empty board don't replay to the same board (the test builds its board
  as one `choose_option` snapshot instead).
- **The review pass** (`web/backend/review.py`, `/api/review…`,
  `Review.tsx`; the user's second brief of 2026-11-30, sections 21–31,
  audited in part two of `design/specs/story-director.md`; this is the
  part of its "Live Director Mode" that needs no live model). On the Watch
  screen, **Watch and tell me**: the video plays and keeps playing while
  she holds a button and says what should change, or types it. A note is
  about what was on screen when she *began* (`t0`; typed: the first
  keystroke), and her words can point it elsewhere (`review.resolve`:
  "that last shot" = the one before, "the intro" = the opening, "the
  ending", "this part" = the scene, "the whole thing"); begun within
  `EARLY_S` 0.6 s of a cut it is marked unsure and offers the shot
  before. A note holds on to its shot, not a second (`target`: board key,
  shot id, source seconds; `locate` finds it by key, else the same footage
  after a cut or trim, else says its shot is gone), and the pass records
  the version it watched (`session.version.rev`). The queue
  (`Project.review.pass.notes`) shows what each is about and why, free or
  AI; she can retype, point elsewhere (`retarget`: shot / previous / next /
  scene / video) or remove. `POST /api/review/apply {ai_ok}` runs as a job
  in the video's order, each note its own undoable turn ("Review note:
  …"): two changes are plain enough for a rule (`plain`: take this shot
  out → `drop_shot`; take the words off here → `drop_overlay` of the line
  that was up), everything else is one AI Edit message about its moment
  (`_target` at the located shot, `review.message` says how wide she
  meant it; `choose_option` never), sent only with the price she saw
  (`_review_price`: notes × the chat's estimate; `ai_ok` is the most,
  counted as it goes; a `chat` event `where: review`). No AI, not agreed,
  used up or failed → the note stays a note and says which. A spoken note
  (`/api/review/voice`, headers `x-t0` / `x-t1`) is heard on this Mac and
  its recording and the recogniser's copy are deleted at once: never
  narration. `POST /api/review/done` keeps the pass as counts (a `review`
  event: notes, applied, kept, skipped, retargeted, unsure). Not built: a
  streaming model that answers while she watches (the brief names Gemini
  Live; a provider, key and frames leaving the Mac are her decisions),
  previews of a change, echo cancellation. Not tried: the microphone in a
  real browser; the AI path beyond stand-in answers. The rules read
  English. `tests/test_review.py`; `design/eval/2026-11-30-review-*.jpg`.
- **Integration, 2026-11-30** (branch `claude/integration-story-director`;
  the full account, the test report and the commands are in
  `design/specs/integration-2026-11-30.md`). The Director, Your style,
  scenes and locks, a stretch of time, both voiceovers, the review pass and
  Match my clips in one branch on top of `origin/main` c801d9a. What changed
  in how things work, beyond merging:
  - **A lock holds the whole scene** (`board.LOCK_PARTS`: cuts, voice,
    sound, colour, type, art, motion; `_lock_sig` by part). Default = all of
    it; `lock_scene {keep}` narrows it (the card's "Locked: all of it /
    shots and words only"). An AI's turn (`kind` chat or check) may not
    change what is one per video (look, caption style, borrowed style, one
    transition for every cut, music: `board.WHOLE`) while a locked scene
    holds that part; her own hand and a new Make may. A stretch of time
    that would change a locked scene is refused before anything is cut
    (`/api/range` 409, the chat's reply), with "Change it anyway"
    (`over_lock`) beside the control.
  - **What moves when the picture changes length.** Words and graphics
    hang off a shot, so they move. Sound strips, recorded voice and the
    music stay at their place in the edit (sarah, 2026-10-14) and every
    turn that leaves one over a different picture says so
    (`board.left_behind`, in the turn's own lines). An op carrying
    `ripple: true` moves strips and voice with the shot they started over
    (`board.ride`; the music never rides). Nothing sets `ripple` by default:
    that is the owner's decision, still open.
  - **Her voice as one list** (`web/backend/narration.py`,
    `session.narration`): `add_voice` takes and `add_audio` voice strips
    read as the same record (file, source seconds, place, scene, level;
    `source` upload / take / talk). Both ops stay, so old projects replay.
    A spoken answer approved for the video is copied to the project's
    `narration/` folder; no board path leads into `director/`. The two
    mixer rules (a recorded take ducks the music where she speaks at
    `mic.VOICE_DUCK`; a voice strip ducks it for its whole length at
    `bed.TALK_DUCK`) were left as they are: one rule is a decision.
  - **An export is as long as its timeline, to the frame**
    (`export._seek` rounds a segment's seek time down; it was rounding up
    past the frame and losing one). An export is written in **one colour
    description** (main's #71: BT.709 SDR, `export.ONE` / `colour_of`; this
    branch's own version of that fix was dropped for it), and `media.load`
    reads a file whose tags change part-way at its true length
    (`-reinit_filter 0`).
  - **A Make says done only once its turn is on the edit**
    (`make.Job.landed`, stage `landing` until then).
  - **Read-only tools** for anything that reasons about the edit live:
    `GET /api/range?a=&b=` and `POST /api/ops/preview` (nothing logged).
  - `design/eval/time_range_live.py` is the live-model check for a stretch
    of time: a dry run unless `--spend`, which needs the owner's yes.
  - **Main as of 2026-12-01 is merged in** (#63–#73: the studio and Story
    workspace, moods, versions, the check of the rendered file, templates,
    the story plan). Where the two met: a part's and a shot's mood are
    colour a lock holds (`ENTRY_PARTS`, `_lock_sig`), and the whole video's
    mood is one per video (`board.WHOLE`), so an AI's turn may not change
    it while a scene holds its colour; `export._seek` is this branch's
    (rounded down; main's `SEEK_BACK` fixed the same lost frame another
    way); the export chain is match → her sliders → mood → fades → look,
    then the one colour description.
  Tests added: `test_narration`, `test_live_tools`, `test_media_tags`,
  `test_export_frames`; `test_scene_lock`, `test_time_range`,
  `test_director`, `test_story`, `test_restyle`, `test_make` extended.
- **Scenes: the storyboard as the shared workspace** (`web/backend/
  scenes.py`, `board.SCENE_OPS`, `Scenes.tsx`; the Story Director plan's P0
  item 4, 2026-11-30). A **Timeline · Scenes** switch sits above the
  timeline in the editor; Scenes shows the same board as one card per part
  (`session.storyboard`, read from the board on every request, never
  stored): its name, where it starts, seconds, its shots' pictures, the
  words on screen during it, "Your voice plays over this", and **what it
  is for, only from the talk**: her words, and / or the answer she tapped
  ("The highlight", "A quiet ending"); where she said nothing the card says
  nothing. Click a card = the playhead goes there (a picture = that shot);
  drag = `move_beat`; double-click the name = `retitle_beat`; the gap
  between two pictures = `split_beat {shot}` (that shot starts a scene of
  its own; the scene's own words stay with the first half); the line
  between two cards = `merge_beats {beat}` (joined with the one after;
  words that hung off the second keep their moment). **One name per
  scene**: a rules Make gives its parts the Director's scene titles on its
  own board (`scenes.name_parts` on the Make turn's snapshot; an opener
  — Hook / Opening / Coming up — a part cut from two scenes, an hour-only
  scene and AI chapters keep their own), so the card, the timeline's part
  label, History and the chat's state text agree; a part named another way
  is offered "Call it “…”" (one retitle), never renamed for her.
  **The lock** (`lock_scene {beat, on}`, board state `locked`, undone like
  any turn): enforced in `board.apply`, where every op lands, not per
  feature. An op that would change a locked part's shots, their order,
  trims or speed, its name, the words that hang off it (overlays anchored
  to the part or its shots: text, sub, moment, length), its place among
  the locked parts, or move it (`move_beat`) raises `LockError` and
  changes nothing; the turn reports it once ("Skipped: that scene is
  locked (“…” stays as you left it)"). **Since the integration of 2026-11-30 the lock
  holds the whole scene** (see "Integration" below): its shots and cuts,
  her voice over it, its sound, colour, words, graphics, effects and
  transitions; `lock_scene {keep: ["cuts", "type"]}` is the old, narrower
  lock, one click on the card. `over_lock: true` on an op is her own yes and is
  recorded, so replay is exact; `/api/ops` asks first (`locked_ask`: the
  scenes named, nothing landed, no turn) and the app shows "This scene is
  locked — Change it anyway?"; it stays locked afterwards as she leaves it.
  A `choose_option` refused for a lock takes the rest of its turn with it
  (`Session.replay`, `board.applied`): no music or words of a video that
  wasn't made. Features also plan around locks so the rest still changes:
  `brief.length_ops` (never shortens, drops or adds into a locked part,
  and says so), `brief.repeat_ops` (the repeat outside the lock goes),
  `smooth.order_ops` / `nudge_ops`, `restyle.retime` (a locked part holds
  like a voiceover line, so a new song's beat moves the cuts around it);
  the chat model sees "LOCKED by the creator" on the part and is told to
  leave it. A song swap never remakes the whole video while a part is
  locked (it re-snaps), and the "which do you like better?" cards aren't
  dealt after a Make that kept one. **Make it again** (`scenes.kept`,
  `scenes.carry`): the new cut is made from the other clips (the locked
  parts' clips join this Make's rejected set) and shorter by their
  seconds (≥ `MIN_REMAKE_S` 8); `carry` puts the locked parts into the
  new board exactly as they were with their words, graphics, joins, sound
  taken off and her voice (a strip, or a take recorded over it) — her opening stays first, her ending
  last, anything else where it falls in the day — renames a new part that
  shares a locked part's id (`r2.2`), and moves the new cut's own times
  (lines placed by time, music dips, transition sounds) later by the
  locked parts before them; the reply says "Kept “…” as you locked it and
  cut the rest around it." Can't (every clip is locked: 409 before the
  job; a Make with no board of its own: the job errors) → said, nothing
  changed. Also fixed: a new overlay placed by time within 1.5 frames
  before a cut hangs off the shot after it (`overlays.CUT_SNAP`); Make's
  lines arrive rounded to 0.01 s and were pinned to the last frame of the
  scene before the one they were written for, so a lock (or a move) took
  the wrong scene's words. Not done: the cuts after a carried scene were
  fitted to the beat without it (on the beat only if the locked scene is
  a whole number of beats); the other machine turns (`/api/pile`, the
  Watch screen's cut / longer, the Captions switch, `/api/pace`, Other
  stories, Remix, the talking-head cut) meet the lock at the board and
  report the skip rather than asking; the Scenes view is in the editor,
  not on the Watch screen; card dragging was not driven by hand in the
  Browser pane (the op is tested); judged only on synthetic clips, where
  the Director can name scenes only by the hour. `tests/test_scene_lock.py`
  (each edit against an unlocked control), walked through in the app
  (`design/eval/2026-11-30-scenes-*.jpg`). `tests/test_restyle.py` had one
  failing check before this work ("the export is exactly as long as the
  timeline"), and `tests/test_director.py`'s "undo takes her voice out"
  fails on runs where the scene it picks gets an "unclear" question (that
  kind has no "highlight" answer to tap).
- **Versions of a video** (`web/backend/versions.py`, `versions_api.py`,
  `/api/versions…`, `Versions.tsx`, `versionStore.ts`; the brief of
  2026-11-30, section 24 "Creative Branching"; spec §10). A version is a
  second project record that **shares its parent's clips** (ids and paths;
  no footage, index or thumbnail is copied) and starts from a copy of its
  turn log, brief, rough-cut choices, this-video rules and the Director's
  talk. Fields on `Project`: `family` (the id of the first video of the
  line; "" on that first one), `version` (its name), `main`, `parent`. The
  first video is the **Original** and carries none of them, so branching
  never writes to it (its record is byte for byte the same after; the open
  video is only saved first if what's on disk differs, `_settle`).
  Deliberate choices, said in `versions.py`: her **recordings** in the
  video's own folder (`projects.folder`: voiceover takes, spoken answers)
  are **hard-linked** into the version's folder and the copied log and talk
  re-pointed at those names, so "forget what I said" in one version can't
  silence the other and no bytes are duplicated (a copy where the disk
  can't link); **exports, events and the review queue are not carried**
  (each version lists only what was exported from it); deleting a version
  removes its record only, never a recording, clip or export. `POST
  /api/versions {name, before?}` (`before` = a turn id: "as it was before
  this step", the log up to it) opens the new one; `PATCH` renames (names
  are unique in a family), `POST /{id}/main` = the one Home shows, opens
  and shares, `DELETE /{id}` never the last one and the Original only with
  `?confirm=true` (428 without). The video's own name is one for the family
  (`rename_family`); Home's Delete removes the whole family
  (`DELETE /api/projects/{id}?family=true`). **UI**: "Try another version…"
  on the Watch screen and in the name menu: a name and three starting
  points, the same edit (now, or before a step), made again in the other
  frame, made again with another look or recipe; the last two open the
  two-picks dialog (`Setup` `version` prop) and the version is only made
  when Make is pressed (`versionFor` in `App.makeIt`). A chip next to the
  name (shown once there are two) switches version; App is keyed by id, so
  the moment to land on and the pair being compared ride across in
  `versionHandOff`. Home shows a family as one card, its versions inside
  (`versionStore.families`, `versions.mark_main`). **Compare**
  (`GET /api/versions/compare`): what differs, from the two boards, in
  plain words (`versions.differences` over `facts`: length, opening shot,
  a teaser, scenes, look, music, captions, frame); only what differs is
  said and there are no scores. "Watch them in turn" is A/B on the one real
  player: the bar under the video switches version at the same moment of
  the story (`versions.moment`: the same seconds of the same shot, else
  that shot's nearest end, else another shot of the clip, else the same
  scene as far through, else the same share of the whole). **A scene
  across** (`POST /api/versions/{id}/scene {beat}`): one new board op,
  `put_scene` (`board._put_scene`), in place of this edit's part of the
  same id, else where it sits there; its shots come with their trims and
  settings, seconds it brings never play twice (this edit's own shot over
  them goes; a teaser glimpse is left), this edit's words, look and music
  stay; one turn, one Undo; a scene with a clip this version lacks is
  refused. Every export's record names its `project`, `family`, `version`
  and the log's `rev`, and a version's file carries its name. Out of scope
  on purpose: re-edits per platform beyond what Make does per frame, and
  the AI proposing versions by itself. `SAME_S` 0.5 is a prior. Walked
  through in the app on a synthetic shoot (`design/eval/2026-11-30-
  versions-*.jpg`); rename, main and delete were exercised through the API
  only. `put_scene` doesn't know about scene locks (the storyboard-lock
  branch): when the two meet, a locked part must refuse it.
  `tests/test_versions.py`, `versionStore.test.ts`.
- **Launch log** (`web/backend/launchlog.py`, `/api/exports/{n}/verdict`,
  the question in `Export.tsx`; launch checklist, 2026-10-11): the one
  workflow is drop → two picks → watch → export; completion = an export
  without a chat edit (`default_path` on the record), success = "would you
  post this?" answered yes. Bed outcomes and verdicts are `Project.events`;
  the CLI sums completions, failures, costs and feedback from the records.
  `tests/test_launchlog.py`. Eval of 2026-10-11 (20 real cases from the
  index, 20 pass) and the launch plan: `design/eval/`.
- **The bed** (`web/backend/bed.py`, `/api/bed`, the Music switch in
  Frames; plan of 2026-10-10, step 1): choosing a story puts music under
  it and moves the cuts onto its beat, one undoable turn that lands when
  the pick is ready (background job, `session.bed`). Track from the
  creator's folder, else Openverse by moods the pace suggests
  (`PACE_BPM`, `MOODS` — priors); scored by `remix.pick_from` (the Remix
  picker, now source-agnostic); drop at the end of the first shot (`HOOK_S`
  cap 8 s). Beat snap via `apply_style` traits=["beat"] with the grid in
  edit time and `keep` = talking shots (`restyle.retime` gained `keep`);
  `set_music` at `audiomix.MUSIC_GAIN`, original 1.0, ducked to
  `TALK_DUCK` under talking. Not for remix / talk / voiceover boards.
  **Backup songs** (`cutgrammar/songpack.py`; sarah, 2026-10-11: "only
  used if users link fail"): 24 songs VibeCut composes itself (8 per pace,
  CC0, no audio in the repo; rendered once into `$VIBECUT_CACHE/music/
  pack/`, ~20 s each, then measured like any track). Used only when
  Openverse hands back nothing or nothing that fits; never preferred. A
  failed Openverse search is no longer cached as "no songs".
  `tests/test_songpack.py`.
  `timeline.grid_of` now subtracts the music in-point (every Remix grid was
  off before). `VIBECUT_BED=0` keeps tests offline. `tests/test_bed.py`.
  A picked track (Openverse download or backup song) is found again by id
  in the music cache after a restart (`musiclib.find`); before, the edit
  lost its song. `tests/test_music_restart.py`.
  Measured 2026-10-10 on this Mac: a cold online pick took 195 s (36 tracks
  fetched + analysed), so `/api/brief/auto` calls `bed.prefetch(pace)` as
  soon as the pace is read and the chip shows done/total. Openverse's
  commercial slice is thin: one-word moods only (phrases return 0).
  Not yet judged on real footage.
  **The free pipe delivers** (2026-10-26, the user: "right now there is no
  music … how can we fetch those from tiktok and youtube capcut"; the
  platforms' libraries can't be fetched, research/01 §5, so the free pipe
  was made to deliver instead). Four pieces, `tests/test_music_pipe.py`:
  (1) **ccMixter** (`cutgrammar/ccmixter.py`) is a second catalogue beside
  Openverse: its free query API (`/api/query?f=json&tags=…&lic=open`, no
  key), only CC BY / BY-SA finished tracks (`ccud` "media", not samples)
  40–420 s, instrumentals first, occasion songs and nsfw out, the licence
  record in Openverse's shape so `ov.credit` / `songs.tags_of` read it;
  search cached a week, a failed search never cached as empty; downloads
  under `music/ccmixter/`. `bed.online(pace)` pools both catalogues (a
  failing one contributes nothing), `bed.candidates` reads it, `ONLINE`
  reads "the free catalogues". (2) `bed.prefetch(pace)` now warms the
  shoot's pace first and then the other two in the same thread
  (`others=True`), so a Tempo change or a Make at another pace finds its
  tracks waiting; `bed.warming()`. (3) **The song pack renders on first
  run**: `songpack.warm()` from `lifespan` (gated on `VIBECUT_BED`) renders
  and measures all 24 in a background thread (~3 s a song here), one run
  at a time; `songpack.ready()` counts them. Before, the pack was rendered
  the first time the catalogues failed, inside the bed's job. (4) **A song
  from YouTube's Audio Library** (`web/backend/ytlib.py`, `POST
  /api/music/library`, `LibraryDrop` in `SongPicker.tsx`): the Music panel
  has "Open the library ↗" (youtube.com/audiolibrary, a new tab) and a
  drop target; the file's name is read as "Title - Artist" (editable), the
  creator says which licence the library's Licence column showed —
  **Free to use** = YouTube's standard licence, which covers YouTube only:
  the song goes under the video, `session.music.yt_only`, the Music panel
  says so in amber and the Share box's TikTok / Instagram buttons say it
  (`share.youtube_only`); **Creative Commons** = CC BY 4.0, usable
  anywhere, the credit line YouTube asks for written (`ytlib.credit`,
  through `app._credit_line`, which now picks the catalogue's own form).
  Kept under `music/ytlib/` with a licence sidecar (`musiclib._cached`
  finds it after a restart); put under the video as one undoable "Song:"
  turn by `_swap_ops` when it has a beat and is long enough, else from
  its start with the cuts left alone, and the reply says which; a
  `song_swap` event with `how: library` and the licence. Nothing is
  fetched from YouTube by VibeCut. Walked through on the scratch cache
  (`design/eval/2026-10-26-music-library.png`). On this Mac the Openverse
  cache already held ~60 tracks, so a silent Make there is not an empty
  cache; check the bed's `why` on the session before blaming the sources.
  **Songs to swap, transition sounds, a trending sound** (2026-10-24, the
  user: trending vlog audio and transition sounds, a song that fits their
  style, a few suggestions to switch between). `remix.rank_from` keeps the
  ranking (top `songs.N` 5, a title once; `pick_from` is its first): Make
  and the bed hang the rest on `mx["others"]`, `app.SONGS` keeps them (and,
  after Make, what a remake needs: the plan before music, fp, lines, the
  taste pick's changes), `/api/music/options` lists them (looked for in the
  background when there's none), `/api/music/swap` = one turn "Song: …":
  a made vlog only moves the music (its cuts follow the action; mix kept,
  in-point = drop − hook), a short untouched since Make is made again on
  the new beat (`tastepick.build`, redress and caption defaults kept; the
  prefer deck is dropped), anything else re-snaps like the Music switch.
  `songs.py`: the look leans the ranking (`LOOK_WORDS`, +`LOOK_W`) and so
  do the creator's own swaps (`$VIBECUT_CACHE/music-taste.json`: tempo and
  tags of picks, +`PICK_W` at most; passed over `PASS_AFTER` times −`PASS_W`);
  the machine's own picks never teach it. **Transition sounds**:
  `cutgrammar/sfxpack.py` composes whoosh / swish / riser / hit / pop from
  noise and sine sweeps (ours, CC0, rendered once to the cache, each with
  its `peak_s`); `sfx.place` reads the joins the export will really draw
  (`export.plan_transitions`): whoosh on a swipe / zoom, swish on a slide /
  blur, hit on a white flash, riser + hit on a short's drop; a vlog gets
  only scene-change swipes at `VLOG_GAIN`; ≥ `GAP_S` 1.5 s apart, ≤
  `MAX_PER_MIN` 8. They ride on the bed's `sfx` (so none with the music
  off). Make adds them (`make.with_sounds`, on by default, `defaults` key
  `sfx`; the prefer cards add them the same way), `/api/sfx {on}` is one
  turn. **Trending sounds** can't go in an export (research/01 §5: the
  platforms' libraries are licensed in-app only), so `trend.py` reads one
  as a *guide*: a TikTok / Reel / Short link (yt-dlp, first `LIMIT_S` 90 s
  of sound) or a saved file → measured like a track → the same swap with
  `guide: true` on the board's music (`board.MUSIC_KEYS`). Preview plays it
  on this Mac; `export.create` drops it (and the sfx) and notes which sound
  to add in the app from which second; no credit is offered. No charts are
  read (research/04). The Music panel (`SongPicker.tsx`): Songs that fit
  (play from its in-point, Use this), Transition sounds, Cut to a trending
  sound; the folder list (`Music.tsx`) shrinks to its folder line while a
  song plays. `tests/test_songs.py`. Walked through in the app on a scratch
  cache with synthetic clips and cached Openverse songs; the trending path
  was tried with a saved file, not a live TikTok link. Every weight and
  gain is a prior.
- **The song library and the song chooser** (2026-12-03, sarah: "find
  some music libraries on github … do we have a model to smartly choose
  music", then "build everything"). **Library** (`cutgrammar/songlibrary.py`,
  list in `songlibrary.json`, no audio in the repo): 127 recorded songs, 46
  FreePD (CC0) and 59 Free Music Archive tracks their artists released as
  CC0 (both through the SoundSafari/CC0-1.0-Music mirror) and 22 of Tanner
  Helland's own compositions (CC BY 4.0; his arrangements of game / film
  themes left out), each link pinned to a commit with its size. Chosen from
  ~1,000 by VibeCut's own reader (steady beat, 60–140 BPM, 1–7 min, a filled
  sound) and a title filter (horror, battles, holidays, joke cues); nobody
  has listened to all of them. `songlibrary.warm()` fetches them once in the
  background from the first start (and `bed.prefetch`), urllib then the
  system's curl; a Make uses only what has arrived (`bed.library`,
  `fetch_missing=False`), pooled with the free catalogues (`bed.BOTH`), the
  composed pack only when both are empty. Credited in NOTICE, song by song;
  the export's credit line as for the catalogues. `tests/test_songlibrary.py`.
  **Chooser** (`taste/musicfit.py`): the Learning-to-Cut method on songs: a
  pro vlog's footage (median shot, motion, voice, faces, laughter, outdoors,
  short) chose its music (tempo folded to 70–140, brightness, fill, swell,
  read from the seconds the Mac's classifier hears music and no voice);
  other creators' songs are the negatives; a conditional logit over music,
  music² and footage × music, tested leave-one-creator-out against the tempo
  rule. `taste.collect --only music` on her Mac (sound only, deleted after;
  records `taste/music/<id>.json`), then `train`; **not run yet**, so Make
  keeps the rules. Once `trusted` (≥ 40 vlogs, 8 creators, bootstrap low end
  > 0) `make.song_lean` adds ≤ `MODEL_W` 0.15 to a song's score; her swaps
  in the Music panel teach a personal layer (`learn_pick`,
  `$VIBECUT_CACHE/music-fit.json`) that acts from `MIN_PICKS` 3 at ≤ `MINE_W`
  0.08. `VIBECUT_MUSICFIT=0` = rules only. On made-up pros: 84% vs the rule's
  62%, shuffled songs at chance. `tests/test_musicfit.py`. Priors.
- **Sound as glue** (`web/backend/audiomix.py`; research
  `design/research/08-fluency-and-motion-ux.md`, P0/P1). One numpy mixer builds the
  edit's whole sound; the preview plays it (picture muted, rate-nudged to
  stay in sync) and export muxes the same samples, so they can't disagree.
  Every join is micro-faded (15 ms); joins are per cut on the board
  (`set_join`: cut / carry_out = L / carry_in = J; default carry_out between
  parts, cut inside), carried only where the source has footage past the
  cut, else a clean break reported at the join. Music is board state
  (`set_music`: track, in-point, gains, ducks, sfx, level) — Remix writes it
  (and its grade via `apply_style`), so editing a remix no longer loses its
  mix. Default proposals keep one of each look-alike group filmed within
  15 min (Vision only; cos ≥ 0.78, or ≥ 0.72 from the same spot, GPS ≤150 m).
  An edit that already exists gets the same check (`brief.repeat_ops`, also
  the same stretch of one clip twice, across parts): when a story is chosen,
  and once for stories chosen before it, one undoable turn drops the
  weaker of each (sarah: never identical shots in the edit); later hand
  edits are never second-guessed. Overlay ffconcat gets `option framerate 30` (10 of
  30 frames were wrong). CARRY_S 0.5 s and MICRO_S are priors — calibrate.
  Tests: `tests/test_audiomix.py`, additions in `test_export.py`,
  `test_brief.py`, `test_remix.py`.
- **Extract audio** (`board.SOUND_OPS`: `extract_audio` / `edit_audio` /
  `drop_audio`; `audiomix.strips_of`, `timeline.audio_lane`; sarah,
  2026-10-14: "at least have the basic functions for most video editing
  apps"). The shot bar's Sound › "Take the sound off" puts the shot's sound
  on its own strip in a Sound lane under the picture (`sound.off` +
  `sound.strips` on the board), sounding as the shot did (its speed, volume
  and fades come along): the strip sits at a place in the edit (unlinked,
  like CapCut), drag to move it (sticks to the same targets), click it for
  its own bar (Volume 0–200%, Fade in / out, Mute, Delete this sound).
  Deleting leaves the shot silent; a cut through a silenced shot keeps both
  pieces silent. Preview and export hear it through the same mixer.
  `tests/test_extract_audio.py`.
- **Voiceover** (sarah, 2026-10-27: "build voiceover"; `web/backend/mic.py`,
  `/api/voice`, `board.add_voice`, the timeline's Record button, `App.tsx`
  `startRecording`). CapCut / iMovie's convention whole: Record (next to
  Split / Delete) → 3-2-1 over the preview → the edit plays from the playhead
  without its sound (`transport.silent`, iMovie's "Mute project") while the
  browser records the mic (echo cancel, noise suppression) → Stop, Space,
  Escape or the end of the video puts the take on its own orange strip in a
  Voice row of the Audio lane where recording started, one undoable turn.
  The take is saved once as 48 kHz WAV under `$VIBECUT_CACHE/voice/`; the
  board keeps its id, place and level (`sound.voice`), and it is moved,
  levelled (0–200%), faded, muted and deleted like an extracted strip
  (`edit_audio` / `drop_audio`). The mixer (preview and export alike) places
  it and ducks the music to `VOICE_DUCK` 0.3 where the voice is heard
  (`mic.speaking`: a level gate, pauses under 0.6 s bridged), back up in the
  pauses. Nothing is transcribed and nothing leaves the computer; this is not
  the script-led voiceover proposal (`voiceover.py`). Not from chat. Priors.
  `tests/test_mic.py`.
- **Shot bar** (`ShotBar.tsx`; `board.set_shot`, fields `speed` / `gain` /
  `mute` / `rotate` / `fill` / `mirror` / `fade_in` / `fade_out` on the
  entry, kept through a cut except the fade on the cut side; sarah,
  2026-10-14: the stepped menus were "very not user friendly", one click to
  a tool then a slider). Clicking a shot in Frames opens a bar along the
  bottom, no pop-up menu: Split · Sound (Volume slider 0–200%, Fade in /
  out 0–3 s, Mute, Take the sound off) · Speed (doubling slider ¼×–4×,
  0.5 / 1 / 2 / 4 presets) · Turn & crop (quarter turns, Mirror, Fill the
  frame = cover and crop instead of bars, Show it all) · Swap · Delete.
  A slider is one undoable turn when let go. A shot lasts `bd.seq_dur` =
  source seconds / speed; `timeline.layout`, the board's own arithmetic and
  overlays use it, the player plays the file at rate × speed and dresses
  the picture with the same turn / mirror / fill as `export._shot`. Sound
  at a speed is stretched with atempo (pitch kept, `audiomix.stretched`); a
  sped-up or slowed shot never carries sound or dissolves across its cuts.
  Known: the length slider, the bed's beat snap and restyle still count
  source seconds, so they're approximate on a shot that isn't at 1×.
  `tests/test_shot_fixes.py`.
- **Clip tools: Duplicate, Freeze frame, Reverse, Copy / Paste settings,
  music Volume** (sarah, 2026-10-19, "Build it"; Inspector Edit tab, ⌘D,
  ⌥⌘C / ⌥⌘V; `tests/test_clip_tools.py`). `duplicate_shot` puts a copy
  right after the shot; `freeze_frame {shot, at, dur}` (default `FREEZE_S`
  3 s, CapCut's) cuts in a held frame `{freeze: True}` whose span is its
  length (start = the frame), silent, keeps turn / mirror / fill; its ends
  only change how long it holds. `reverse` is a `set_shot` field: a cut or
  trim on a reversed shot acts on what plays first / last (`board.
  play_offset`; the frontend's `toSource` gives true source time).
  `reverse.py` makes the backwards span in 2 s pieces (ffmpeg's reverse
  holds every frame) for both the player (`/api/reversed`, 540p) and export
  (output size); the mixer reverses the samples; no handles, no carries.
  Copy / Paste settings is frontend only (one `set_shot`). Music volume is
  `set_music volume` (1 = as placed, ≤2) folded into the gain by
  `export.music_spec`; with `level` the loudnorm still levels the whole
  mix, so on a short it mostly moves the balance.
- **Colour adjust and Stabilise** (sarah, 2026-10-27: "build colori adjust
  and stabilize"; `tests/test_adjust.py`, `tone.test.ts`). Both are
  `set_shot` fields, kept through a cut and by Copy / Paste settings.
  **Adjust tab**: Brightness / Contrast / Saturation sliders, -100..100
  (`brightness` / `contrast` / `saturation`, -1..1 on the entry), on the
  clicked shot, else every shot; Use for every shot, Back to as filmed; the
  picture follows the hand while a slider is held (`transport.setToneLive`),
  one turn when let go; the look stays below. They are the browser's own
  CSS filters (`tone.ts` in `transport.paint`, also on the held-frame
  canvas) and export copies the same sums in ffmpeg (`tone.chain`: lutrgb
  then CSS saturate's matrix in colorchannelmixer, before fades and the
  look's LUT), within 1 of 255 on known colours. Ends (`BRIGHT` 0.4,
  `CONTRAST` 0.5, `SATURATE` 1; -100 = black and white) are priors. A held
  frame keeps the colour. **Stabilise** (Edit tab slider, Off..100%,
  `stabilize` 0..1): `stable.py` runs vidstabdetect + vidstabtransform
  (optzoom: cropped just enough to hide the moving edges) over the span
  with `PAD` 1.5 s either side (a dissolve's handles), strength = how much
  of the camera's path is smoothed (`SMOOTH_S` 0.25–1.5 s, priors), for
  the player (`/api/steady`, 540p, made on first ask, so the shot waits a
  moment the first time) and export (output size); backwards = the steady
  span reversed. Hardware decode on the Mac. Not on a held frame. An ffmpeg
  without vid.stab (Homebrew's slim one) gets the same in numpy: phase
  correlation for the picture's shift, the path smoothed, each frame's
  window moved against it (`MAX_ZOOM` 1.2), sideways / up-down only, no
  tilt. On a synthetic shaky pan: 4.7 px of shake → 0.7 / 0.4 (vid.stab,
  30% / 100%), 0.6 / 0.3 (numpy), the pan kept. Not yet judged on her footage.
- **My resources** (`web/backend/resources.py`, `/api/resources`,
  `Resources.tsx`; sarah, 2026-10-19: "a resources folder so i can save my
  own animations or templates forever", on the left rail, in the profile,
  signed out it guides to sign in). A folder on the rail under AI Edit:
  caption looks (the hand-picked `overlay_style` fields, never the
  entrance), animations, transitions, effects, shot settings (`SHOT_FX`;
  a held frame takes only what it can show) and songs (track + in-point).
  Saved by "Save from your video" at the top of the folder (sarah, 2026-10-19:
  she couldn't find the tabs' buttons) and by "Save … to My resources" at the
  top of where each is made (Captions, Effects, Edit, Audio tabs): what's on
  the video now, never typed in; one readiness list (`saveWhy` in App.tsx)
  says what to do first when there's nothing to keep. One click
  puts it on as ops (`overlay_style`, `set_transition`, `set_shot`,
  `set_music` at the current levels, else the bed's) in one undoable turn,
  on the clicked shot / cut else everywhere. Kept in `$VIBECUT_CACHE/
  resources.json`, outside projects, and mirrored as kind `resource`
  (migration 0002; a delete is `{deleted: true}`). No accounts yet: the
  browser on the computer VibeCut runs on is signed in; a request relayed
  from elsewhere (X-Forwarded-For etc.) or `VIBECUT_PUBLIC=1` is signed out,
  sees "You need to log in to save your resources" with Log in and "No
  account? Create one now" (her words), and every Save opens it;
  `VIBECUT_SIGNIN_URL` / `VIBECUT_SIGNUP_URL` are where they will go. The
  app's `?visitor` (header `x-vibecut-visitor`, can only take rights away)
  shows the owner what a visitor sees. `tests/test_resources.py`.
- **Your profile, after an export** (sarah, 2026-10-14, draft #26 never
  merged; rebuilt 2026-10-19: "there isnt any page for me to build my own
  profile after my export"; `ProfileAsk.tsx`, `/api/profile/start`,
  `/api/profile/skip`, `defaults.asked` / `answer`). Closing Export after a
  video came out asks once: the email (the only typing; on the profile
  page's profile, never sent anywhere) and name, then taps preset to what
  that video used: Vlogs / Lessons, Quick / Steady / Calm, the transition for
  every cut, the caption style (Soft, a template, or No captions), plus "Keep
  this video's looks in My resources" for what it has. Not now = never asked
  again. The picks are defaults keys (`makes`, `pace`, `transition`,
  `captions` "off", `caption_template`): `/api/brief/auto` takes the pace
  ("…, as in your profile.") and, for lessons, captions "transcribe"; after
  Make (and on a chosen story) `_from_profile` adds one undoable "From your
  profile" turn: no captions, or a lesson's subtitles in place of Make's
  lines, the transition at every cut, on a chosen story the caption style.
  Once made, Frames keeps it up (the pace, the Captions switch, a transition
  for every cut); a skip learns nothing. The profile page's "How your videos
  start" saves each tap. Logged out (`?visitor`) it asks for an account
  instead, once per browser. `tests/test_profile_start.py`.
- **Graphic animations** (sarah, 2026-10-19: "make it an extra tool on the
  right called graphic animations"; `web/backend/graphics.py`,
  `web/frontend/src/graphicDraw.ts`, `Graphics.tsx`, the inspector's
  Graphic animations tab). Ten pieces drawn in code over her own frames,
  opt-in, free: Title card, Chapter opener, Route map, Place pin, Camcorder,
  Clock, Beat sticker, Sparkles, Circle it, Progress bar. They are board
  `graphics` (`add_graphic` / `edit_graphic` / `drop_graphic`, anchored like
  overlays, undone like any turn), kept apart from captions so the Captions
  switch, caption checks and the writer never touch them. Words come only
  from what the edit knows (name, days, part titles, places, recording
  time); the beat, camcorder clock, clock time and route are derived per
  request (`graphics.public`), and a piece with nothing true to show says
  why (`can`); the clock with no recording time shows no time. Editable:
  words, colour (muted swatches), sticker, length, `size` (0.4–3, apart
  from `place`), dragged on the picture like a caption (camcorder and
  progress are frame-wide). One function draws preview, tab tiles and
  export: each piece is a pure function of time; the export renders them
  as an under-layer beneath the captions (`renderSchedule` `under`, one PNG
  per run of equal `graphicsKey`s). Thin type and readouts use Montserrat
  400/500 and Playfair 400 italic (OFL, in `public/fonts`, added by
  FontFace so fonts.css is untouched). Saved to My resources as kind
  `graphic`. Each piece was scored by a separate reviewer pass (7 areas,
  redone below 7.5). Sizes, timings and colours are priors.
  `tests/test_graphics.py`, `graphicDraw.test.ts` (safe area, frame
  bounds, purity, export keys).
- **Motion designs** (2026-12-14, a brief from the Story Director
  session: HyperFrames as an optional engine for motion graphics;
  `web/backend/motion.py`, `motion_api.py` `/api/motion…`,
  `hyperframes.py`, `web/frontend/src/motionDraw.ts`, `MotionDesigns.tsx`
  in the Graphics panel). A graphic piece `motion` with a `design`: eleven
  in five kinds, editorial not SaaS (no glow, gradient or bounce): type
  (Issue cover, Film credit, Chapter mark), notes (Arrow and a note,
  Doodle), scrapbook (Scrapbook page, Contact sheet: prints of her own
  frames), callouts (Place callout, Margin note), bookends (Diary intro,
  Sign-off). A design is **data**: `build(design, params)` gives a
  composition (layers of text, line, stroke, dot, rect, photo, each with
  one entrance: fade, rise, wipe, type, stamp, draw, drop), kept on the
  board with its parameters and a hash, so it is added, edited, switched
  `off` and removed alone like any graphic, undone by turn. Faces are the
  bundled OFL fonts only. One TS interpreter draws it for the preview and
  the export (`graphicDraw` → `drawMotion`, the export's under-layer), kept
  in the safe area; a still is a frame of her clip (`/api/motion/still`,
  `recent.clip_still`; a slow one answers 503 and the page asks again).
  **The director** (`suggest`, free): about one design per `PER_S` 18 s,
  at most `MAX_PICKS` 5, none under `MIN_LEN_S` 12 s or in the first
  `FIRST_S` 1.2 s, `GAP_S` 5 s apart, never over a caption: an intro when
  the video has no title of its own, a sign-off unless the ending is quiet,
  a chapter mark where a new name starts ≥ `CHAPTER_GAP_H` 1 h later or on
  another day (numbered by name; a run of parts under one name is one
  stretch), a scrapbook page from a part with ≥ 3 clips starting in its
  stillest held shot and kept off faces (`spot_for`: its own spot, the top
  or the bottom; faces everywhere = no page), a place callout where the day
  arrives somewhere named unless a caption already says the name, an arrow
  at one small person in a held shot. "Put these on" = one turn. With AI
  agreed and priced first (`AI_IN` / `AI_OUT`), the model chooses among
  those moments and may use only words it was given. **Plain words** on a
  picked design (`say`): rules first (words, typeface, colour, slower,
  bigger, top / bottom, another design, off), else the AI only with a
  price; never a call with AI off. **Saved designs** go to My resources
  with versions (same name + design = a new version, `VERSIONS_MAX` 20,
  `revert`; MotionGit's idea, none of its code). **HyperFrames**
  (Apache 2.0, never fetched by VibeCut): `compile_html` writes the same
  composition as a sandboxed HTML page (CSP `default-src 'none'`, no
  network, no other origin; no script of its own and every word escaped;
  inline scripts allowed only because HyperFrames puts its player into the
  page that way, without which nothing renders; fonts and images from the
  folder or as `data:`, which is how HyperFrames hands them back; CSS
  keyframes, local fonts with their unicode ranges, local stills) and `render` calls a
  `hyperframes` binary only if one is installed (`VIBECUT_HYPERFRAMES`,
  PATH or web/frontend's node_modules), with `--refuse-outside-files`, no
  keys and its usage reports and update check off (`QUIET`), for a
  transparent PNG sequence, cached by hash; the export does not use those
  frames. On barbie's yes (2026-12-14) HyperFrames 0.10.44 was installed
  on this Mac outside the repo (`~/.vibecut-tools`, 125 MB, and its
  headless Chrome under `~/.cache/hyperframes`, 217 MB): a 4.2 s design at
  1080 × 1920 rendered as 126 RGBA frames in about 16 s, a scrapbook page
  with three of her stills (scratch copy) 138 in 31 s. The first real
  renders found three faults the stand-in couldn't: `script-src 'none'`
  kept the player out; `font-src 'self'` refused the fonts it inlines, so
  every word came out in a system font; and a face split into latin /
  latin-ext files without ranges would have lost its letters to the
  second file.
  `VIBECUT_HYPERFRAMES_LIVE=1` renders one design for real, with the page
  minus its fonts as the control. Tried on the 42-clip shoot's 39 s Short (scratch copy, AI off):
  the director put on one chapter mark ("02 · Afternoon", 3 h later) and
  held a scrapbook page and a Barnard College callout for the budget; a
  scrapbook added by hand at 0:28 moved below the faces. Not tried: every
  design rendered by HyperFrames beside motionDraw's drawing of it (two
  were looked at by eye), a HyperFrames render through the app's endpoint,
  the AI path beyond
  stand-in replies, a wide video. Known: a design's colour isn't checked
  against the picture behind it (ink.py reads captions only): in that
  export the chapter mark sat over a bright projector screen and read
  faintly. Every number is a prior.
  `tests/test_motion.py` (each director rule against a control),
  `motionDraw.test.ts`.
- **Every cut checked** (`cutgrammar/joins.py`, `web/backend/seams.py`;
  research 08 P2). Report only: per cut, brightness jump, colour change
  (best-frame proxy), same view again, energy step, loudness step, going
  back in time, shot size — each a Finding declared in `grammar.NEEDS`,
  from the index (no pixel decode). Story marks rough cuts (! + numbers on
  hover); each turn gets a second look in chat. The place axis now gives a
  return visit its own chapter in day order. Thresholds are priors.
  **Check my cut** (2026-10-24, the user: "timestamped notes on my own
  hand edit, from the cut checks you already have, report only"; idea from
  Eddie AI's feedback mode, `design/research/09-competitors-2026-10.md`;
  `web/backend/cutnotes.py`, `POST /api/cutnotes`, `CutNotes.tsx` under
  Smoother cuts in the Edit tab with nothing clicked). The same per-cut
  findings (`seams.check`, now carrying each finding's numbers as `data`)
  and caption findings (`overlays.check`), as a list in edit order: the
  time, "Cut from shot 4 to 5" or the caption's first words, what's off in
  plain words with the numbers ("much brighter at the cut (40 → 200 on a
  0–255 scale)"), and "Usually helps: …" in words only. A click plays
  through the cut from 1.5 s before (a caption: shows it); after any later
  turn the list says the edit changed since. Checks the media couldn't
  support are listed as not checked; the report says its limits are first
  guesses. Never an op, no model, free; each check is a `cut_check` event
  on the project (turn, notes, which checks fired) for calibration. Works
  on any edit, hand-cut or made. `tests/test_cutnotes.py` (a bright shot
  gives one note at its cut with the built-in numbers, an evenly lit one
  none, moving the shot moves the note; captions; through the API, nothing
  changes).
- **How a reel is cut** (2026-11-30, the brief's third part, "Reference
  Video Reverse Engineering"; audit, decisions 12–15 and the plan in
  `design/specs/story-director.md` sections 15–18; `web/backend/
  techniques.py`, `/api/techniques`, `/api/references/{rid}/techniques`
  `…/read` `…/apply` `…/video`, `HowItsCut.tsx` inside "Feel like a video
  you love"). **The library**: 37 techniques (the 27 names of
  `taste/editor.TECHNIQUES` plus ten from the brief's design list), each
  with what it is for and `does`: `can` (22, with the board ops that do
  it), `near` (8, with what VibeCut does instead) or `cannot` (7, with
  what is missing: several pictures at once, more than one song,
  generated drawings). This is the capability registry: a technique is
  never offered beyond it, `for_model()` is the same list for a prompt
  (**not yet in `llm.SYSTEM`**: that changes every chat request and wants
  a live run first). `contexts()` reads where editors use each from the
  101 breakdowns in `taste/descriptions` (roles at ≥ `ROLE_LIFT` 1.5× a
  vlog's usual share). **Reading**: `reference._run` now also writes
  `description.json` (`taste/describe.from_video`, the Mac's readers,
  numbers only) and `techniques.read(desc)` finds techniques by rule with
  their seconds; a reading the description lacks, or a technique with no
  rule, is `not_read` with why, never absent. **Calibrated**:
  `agreement()` scores each rule against the 101 (`AGREE`; record in
  `design/research/calibration/2026-11-30-techniques.md`): ≥ `SURE` 0.8
  said plainly (jump cuts, kept laughs, the music stepping out, sound
  across the cut), ≥ `LIKELY` 0.65 said as "looks like" with the number
  (plain cuts, a teaser, say it then show it), under it the rule is not
  used (`TRIED`: held opening, signposts, subtitles, the place's own
  sound, punch-in). Limits were set on the same vlogs, and the "editors"
  are a model: a first measure, not held out. **Carrying over**:
  `place()` picks places from *her* shots through `view()` (her board as
  the same description, `describe.from_board`): sound across the cut at
  the end of each shot where someone talks to her camera (never a cut she
  set, never one that already carries), the music stepping out under her
  talk (`TALK_OUT` 0.05), plain cuts over drawn transitions; each says
  where or why not before anything changes; ticked ones are one `direct`
  turn. Make-time techniques (teaser, kept laughs, wide then close) say
  so. Only three are placed; the plan lists the next five. `tests/
  test_techniques.py`. Not run on a real reel or her footage.
  **Do not build on** `deep_learn.py`, `emotional_analysis.py`,
  `moment_detector.py`, `graphics_finder.py`, `animation_generator.py`,
  `intelligent_editing.py`, `web/backend/recipe.py` as they stand: they
  return fixed values (the same palette, font counts and "drop at 8.5 s"
  for every reel) and most are imported by nothing that runs (spec
  section 15).
- **The check of the rendered file** (2026-11-30, the Story Director brief's
  25.2; `cutgrammar/rendered.py`, `web/backend/shipcheck.py`,
  `ShipCheck.tsx` in the Export dialog, `POST` / `GET
  /api/export/{jid}/check`). Every other check reads the edit's plan; this
  reads the file the export wrote, once: the picture through one pipe at 320
  px on its long side, reduced as it streams to a few numbers and a 32×18
  grey grid per frame (only the frames named in `keep` are held whole), the
  sound through a second pipe in 10 ms and 1 ms windows with ffmpeg's R128
  meter in the same pass. No rule goes back to the file. It is held against
  what the export was meant to be: `shipcheck.keep` runs inside `export._run`
  before the working folder goes (the transitions as rendered, the mix's
  level over time, where the mix ran past full scale, the music against the
  voice from `audiomix.render(stems=)`, a small premultiplied copy of each
  caption frame it will look for), and the browser says what it drew
  (`ExportStartReq.drawn` / `left` / `safe`: each caption's words, time and
  box from `overlayDraw.settledBoxes`). **Picture**: black where the edit
  has footage (gaps, fades and dips are the edit's; a hit is held against
  the clip itself, so a shot that is black as filmed isn't one), a picture
  that sticks while the clip moves (a still scene and slow motion aren't),
  each plain cut on its frame (`rendered.cut_side`; two shots that look
  alike are "not checked"), the size, the length (± `LENGTH_TOL` 2 frames).
  **Sound**: the mix past full scale (exact, from the buffer) and cut-off
  tops in the file (AAC hands a clipped top back as a plateau near 0.93, so
  plateaus with a steep edge count, `rendered._plateaus`), silence where the
  mix has sound, loudness against the mix and against -14 when levelling was
  asked, the voice under `VOICE_MARGIN_DB` 6 over the music it ducks for
  (measured in the mix: a file can't be pulled apart), a hole or a click at
  a cut with sound on both sides. **Words**: each caption found in the file
  (its solid pixels against the frame, with a nearby frame without it as
  the control), past the frame's edge, in the apps' margin, too quick to
  read (`overlays.read_time` against the schedule's own frames), two
  sharing space. **Missing**: a caption with no frame, music that never
  reached the mix, a strip that couldn't be read, and what the export
  already said (a blend that became a cut). The report is a list in plain
  words with the time and the numbers; a click plays that moment of the
  saved file; what couldn't be checked is listed as not checked (an export
  from an earlier sitting has no plan: only size, length and clipping are
  judged, black frames are a question). It never changes the edit. A note
  is the file's (`whose: file`) or the edit's; only a `bad` one of the
  file's offers **Export it again**, a new file from the same edit, and the
  second check says whether the fault is gone. Each check is a `ship_check`
  event on the project (each note's check, time, value, verdict; what was
  and wasn't checked). `tests/test_shipcheck.py` (one real export clean, then
  a pair per rule: the file damaged or one thing wrong in the edit, found
  at its second with the size built in), `tests/test_shipcheck_api.py`
  (through the app). Every limit is a prior, uncalibrated; not yet run on
  her footage. **Since cycle 8** (2026-12-07, `bench/negatives.py`: the
  benchmark's own export damaged eight ways): a night shot excuses black
  only while the file keeps `KEPT_LIGHT` 0.1 of the clip's light (1 s painted
  black over one was let through), and the same picture shown twice where the
  edit has two different clips is a fault (`rendered.repeats`: every third
  frame against every earlier one, `REPEAT_RMS` 2.0, `REPEAT_MIN` 0.5 s; the
  same clip twice is the edit's, a teaser, only where both are the same
  seconds of it, within `SAME_SECONDS_S` 0.5 s, or the clip looks the same
  at both moments; since cycle 37 every earlier frame really is compared,
  before only every third). The critic doesn't see any of
  the eight. **What it found on its first real export**: a shot whose
  trim starts in the second half of a frame of its clip (about half of all
  trims at 30 fps), or on a frame whose time printed rounded up, was
  rendered one frame short, so every later cut was a frame early and the
  picture crept ahead of the sound. Fixed in `export._shot` (`_seek`, and
  time starts at the first frame); `tests/test_export.py` pins it.
- **Smoother cuts** (`web/backend/smooth.py`, P3-1/P3-2). Only when asked,
  one undoable turn: beam search over join roughness + filming-order
  penalty inside a part (move_shot), and window nudges ≤2 s onto movement,
  never onto a word (trim). Never runs by default on a hand-cut edit — that
  would be cutfix. The one exception (2026-10-19, vlog.py step 5): the
  nudge alone runs after a vlog *Make*, as its own turn, because that edit
  is the machine's to begin with.
- **Looks** (`web/backend/looks.py`, `looks/*.json`, P3-3). The spec's 7
  vibes as dated records: type + motion, and since 2026-10-10 (plan step 1)
  the picture too — `grade` (relative to the footage: warmth, black floor /
  ceiling, sat and contrast ratios, split; `grade_target` → `grade.Look` →
  a .cube under `$VIBECUT_CACHE/looks/`, fitted on the story's thumbnails,
  export-only), `joins` (a transition policy, honoured by preview and
  export alike) and, for Hype / Playful, `camera` (Remix's push, export-only).
  `looks.picture(board, px)` is the one place the board's `style` is read
  for rendering (`app._style`): a borrowed reference's own look / joins win,
  the look fills what's empty; with no pixels the grade is `pending` so the
  Export dialog can say it's coming. Texture, sounds and music stay
  `not_yet`. All grade / join / camera numbers are priors; the export round
  trip in `tests/test_bed.py` shows the Cozy file comes out warmer.
  `set_look` (chat too) keeps what was set by hand and
  shows it; the profile's saved style is a default, not a choice.
  `overlayDraw.ts` reads the look's curve, entrance time, stepping, stagger,
  slam/card entrances, case and tracking; beat lock moves words onto a beat
  ≤0.25 s away. `overlayLooks.test.ts` checks every look keeps every word in
  the safe area on every intro frame. Tests: `test_joins.py`,
  `test_axes.py`, `test_smooth.py`, `test_looks.py`.
- **Joins you can see while playing** (P4; `web/frontend/src/joinView.ts`,
  `transport.ts`, `Player.tsx`). The player has two `<video>`s: the next
  shot is loaded and parked on its first frame before the cut, so a cut is
  a swap, not a seek (no black flash; `hold.ts` is only the fallback). A
  dissolve plays both over the export's own overlap window
  (`export.plan_transitions`, sent in `session.mix.transitions`), dips and
  flashes are a colour veil at the same opacity as the export's fade, and
  cinematic bars are drawn. The grade (LUT) still appears only in export.

- **Caption and transition templates** (sarah, 2026-10-15: "build";
  mockups in the project's `templates/` folder). Opt-in: nothing changes
  until picked. Click a caption → the bottom bar's **Style** (8 templates,
  `overlays.TEMPLATES`: outlined = her own hand edit, serif + black edge +
  the time on its own line; bold, label, highlight, handwritten, tape, pop,
  quiet) and **Animation** (6 entrances, `overlays.ENTERS`: fade, pop,
  slide, stamp, type, word). Both are `overlay_style` fields (`template`,
  `enter`; None = the look's own), one per video, kept when the look
  changes, drawn by `overlayDraw.ts` (TEMPLATES, motionFor) for preview and
  export alike; Mac system fonts only. Click the dot between two shots →
  **transitions** (`transitions.py`, `set_transition {shot | all, kind,
  dur}`): cut, fade, dip, flash, zoom through, slide up, blur, light leak;
  board `picture_joins` / `picture_all`, folded into the style's
  transitions policy (`at`) that `export.plan_transitions` reads. The four
  new ones are ffmpeg xfades over footage past the cut (light leak a custom
  expression), else a cut, said at export and in the bar; the player draws
  the same with CSS (`joinView.blendLook`; its blur is a plain blur where
  ffmpeg's hblur smears sideways). Tiles move the way the result will.
  Tests: `test_transitions.py` (each blend really at its cut, centred,
  length kept, all different), `test_caption_templates.py`,
  `overlayTemplates.test.ts` (safe area every intro frame, every template ×
  entrance). Sizes, durations and the glow are priors.
  **Caption words and colour in the Captions tab** (sarah, 2026-10-17): a
  clicked caption shows its words in one box, lines as on the picture (the
  place name is its first line; sarah 2026-10-18), See it play,
  Delete; with none clicked, Off/On and "Add a caption at the playhead".
  **Typed on the picture** (sarah, 2026-10-18: "edit the words on screen"):
  clicking a picked caption again (or Edit words, or a double-click) opens a
  box right where it's drawn, same lines as the tab (`captionWords.ts`);
  click away or Cmd/Ctrl+Enter = one undoable edit, Escape = no change.
  The box wears the caption's own look while typing (`overlayDraw.typeLook`:
  each line's font, size, colour, edge, band; the place name small above).
  **Soft is the default caption** (sarah, 2026-10-19, after a look at how
  day-in-my-life vlogs and Shorts caption): no template = `softTpl` in
  overlayDraw: the look's lettering at its regular weight, lowercase, small
  (0.05 of the short side), a soft shadow, low left; the place name in the
  same case above. A picked template keeps the centre. The Style tab calls
  it Soft. The words themselves (a thought or what's happening, never a
  scene description) belong to the story writer, not here.
  **Colour** is `overlay_style.text_color` (None = automatic, ink.py picks
  one that reads; never set by a look): a picked colour is kept as picked,
  ink.py only adds a glow where it would blend in; a template takes it as
  its letters (edge flips white under dark ones) or as its box / band.
- **Video effects** (sarah, 2026-10-18: "more effects ... i want the popular
  ones"; `web/backend/effects.py`, `web/frontend/src/effectView.ts`,
  `Effects.tsx`). 14 of the effects short-form edits use most, opt-in, one
  per shot: Shake, Zoom in / out, Pulse, Flash, Strobe, Blur in, Glow, VHS,
  Glitch, Film grain, Old film, Vignette, Disco. On the entry as
  `set_shot {effect, effect_amount}` (Strength 25–200%), kept through a cut;
  "Use for every shot" is one turn of set_shots. Each is a function of time
  into the shot: export runs `effects.chain` after `_fit` (ffmpeg crop /
  zoompan / blend / gblur / rgbashift / noise / vignette / hue), the player
  draws the same numbers with CSS + two SVG filters (`FxDefs`) and an overlay
  for tints and grain (`transport.paint`). Built from the filmed frames only.
  Every number is a prior. `tests/test_effects.py`, `effectView.test.ts`.
- **polish/** (`polish/`, `web/backend/polish_api.py`, `Polish.tsx`,
  `polishDraw.ts`; page `#polish`). Assisting an edit that is already cut:
  input is one finished video, never raw clips; no auto-editing, no
  storyboard, no selection, no music, no export, no login. One interaction:
  click the picture → anchor `{t on a frame, x, y in the picture, shot}` →
  one sentence → ops on caption/effect layers (turn log, computed diff,
  undo by replay, like `board.py`). Sentences are read by rules first
  (`parse.py`: 写上「…」 / boom / 大一点 小一点 / 删掉 / 改成 / 用我的配方 /
  存成配方); the model is asked only when no rule matches (key only).
  Captions use the creator's **recipe** (`recipe.py`, `$VIBECUT_CACHE/
  polish/recipes.json`): saved *from* a tuned caption, first = default.
  Layout (`layout.py`) is decided once, server-side, and the browser draws
  exactly those lines in that box (shrinking only if its real font is
  wider): off every face over the caption's span (moves above / below /
  top and says so), inside the safe area, no one-character last line.
  Effects snap to a movement onset (±0.4 s, frame-accurate from one
  `media.load()` of the finished video) or a beat (±0.25 s). Face boxes
  come from on-device Vision over the index's samples (macOS only);
  elsewhere the face rule reports `pending`, never "clear". Tests:
  `tests/test_polish.py`, `test_polish_api.py` (face in the lower third vs
  the top, through the API), `polishDraw.test.ts`. Windows and margins are
  priors.
- **Fonts: openly licensed, or already on the creator's machine.** A system
  family, a font file the creator points at (served back only if a saved
  recipe names it), or one of the caption fonts that ship with the app
  (below). Only OFL / Apache faces are ever bundled, each with its licence
  beside it; never a proprietary face (CapCut's, TikTok's or Instagram's own
  app fonts), never a look-alike pulled from a reference. **Recognising a
  font in a reference image or video is not a licence to render it** —
  naming it is fine, drawing with it needs the creator's own licensed copy.
  **Caption fonts** (sarah, 2026-10-18: "i want the popular ones to all be in
  our app"; `captionFonts.ts`, `public/fonts/`, `overlays.TYPEFACES`): 15
  faces popular in CapCut / TikTok / Reels captions (TikTok Sans, Montserrat,
  Poppins, Bebas Neue, Anton, Archivo Black, Luckiest Guy, Bangers, Fredoka,
  Permanent Marker, Caveat, Pacifico, Lobster, Playfair Display, Courier
  Prime), latin subsets, one weight each, from Fontsource (~850 KB), family
  names prefixed "VC " so a Mac's own copy never stands in. Picked in the
  Captions tab as `overlay_style.typeface` (None = the template's or look's
  own), one font per video like the colour; a template keeps its edge and
  backing around it; drawn by `overlayDraw` so preview, typing box and export
  match. Per-font size factors are eyeballed. `captionFonts.test.ts`.
  **Quiet faces first** (sarah, 2026-11-10: "the fonts we use right now are
  not the ones the good vlogs would use"; she said "make changes" to the five
  swaps): Inter Light, Montserrat Light, Poppins Light, Cormorant Garamond
  Italic, Nunito and Reenie Beanie lead the picker; Archivo Black, Luckiest
  Guy, Bangers, Permanent Marker and Lobster left it (`RETIRED`: still drawn
  for videos that use them, still accepted by the backend). The taste set
  measured size and case (small, a quarter capitals), not the faces, so the
  picks are by eye. Inter at regular weight sits next to Inter Light (sarah,
  2026-11-24: "ok add"): the plain caption most vloggers use; the quiet
  default caption look is unchanged. A chapter title has one Font grid, no separate Title
  look (sarah, 2026-11-12: "just merge them together"): its four designs
  (Spaced caps, Script, Serif, Bold caps = `look`) are the first tiles, then
  the fonts (`lines.main.typeface`, keeping the design's case and spacing);
  picking a design clears the font.
  **The whole Google Fonts library** (sarah, 2026-12-11: "font有没有一个库？",
  then "The whole library"; `web/backend/fontlib.py`, `/api/fonts/library`,
  `/api/fonts/meta/{id}`, `/api/fonts/file/{id}/{name}`, `FontLibrary.tsx`).
  Under the font tiles, "More fonts" opens ~1,900 Google families (OFL /
  Apache / UFL only, from Fontsource's catalogue, sorted by Google's own
  popular / trending / new; kinds Serif, Sans, Display, Handwriting, Mono,
  中文), with a "Picked for vlogs" shelf by eye. A pick is `typeface:
  "gf:<id>"` (`overlays.TYPEFACES` accepts any valid one); the server
  fetches its woff2 files from jsDelivr the first time and keeps them with
  their licence under `$VIBECUT_CACHE/fonts/`; the browser registers one face
  per subset with its unicode range (`captionFonts.registerLibraryFont`), so
  a Chinese font loads only the pieces a caption's letters use, and
  `ensureFonts(style, items)` loads them for those letters before the
  preview or the export draws. The last 8 picked sit beside the tiles
  (localStorage). Only the font's name and files cross the network; nothing
  of hers. Offline with nothing cached: the panel says so. Tried in the app
  on her copy (a caption drawn in Instrument Serif); not in an export.
  **Caption text panel** (sarah, 2026-10-18: "pick different fonts, colors,
  outlining, shadows, backgrounds and adjust how thick they are"; plain
  controls, no video behind them; word art shown on a frame). Captions tab:
  Font, Colour, Outline (on/off, colour, thickness), Shadow (colour,
  strength, softness, distance), Background (colour, opacity, roundness),
  Boldness (a stroke in the letters' own colour), then **Word art** (the
  templates, plus Neon, Glow, Gradient, 3D, Retro drop). `overlay_style`
  fields `outline` / `shadow` / `backdrop` / `thick` (`overlays.DRESS`; None
  = the template's own, width or opacity 0 = none); `overlayDraw.dress` lays
  them over the template, and a caption with no template but something set
  is drawn the template way from the look's lettering. Picking a word art
  starts it fresh (clears the four). One look for every caption, undoable,
  same drawing in preview, typing box and export. `overlayDress.test.ts`.

- **A real vlog, not a reel** (2026-12-10; sarah: "现在剪出来的视频就不是我的
  预期", then "就是不smooth 不像一个真正的vlog 各种的 music 然后font都没有美感").
  Her project was a 35 s Short paced from the popular-reels vibe: words
  flashed 0.75 s, a hospital's name over her class and a Thai restaurant's
  over "desk time", a ukulele pop-rock song at 85% over her sound at 12%,
  the title in Cozy's book serif over her friend's face. Changed:
  **the frame** (`brief.suggest_format`: a Short only with ≤ `SHORT_MAX_S`
  of footage; the setup counts the footage, `app._footage_s`, not the edit
  on the board, which after a Short capped every frame at 51 s); **each view
  once** (`select.one_view_each` / `same_view`: the same spot at any hour,
  or cos ≥ `SAME_VIEW` 0.85 anywhere; job and score decide which stays);
  **an ending that lands** (`make.END_MIN_S` vlog 1.4 / short 0.9, the
  pros' p25; `hold_ending(least=)`, tastepick offers no shorter `end_k`);
  **words to read** (`make.readable`: ≥ `READ_MIN_S` 1.5 or
  `overlays.read_time`, never into the next line); **names that are right**
  (`places.steady_name`: a name the points around it agree with; a venue
  only when ≥ `VENUE_SHARE` of the stop's shots show its kind); **a vlog's
  song** (`songs.fits_vlog` / `vlog_lean`: no club, rock, epic or occasion
  songs unless also tagged calm; calm ahead, sung behind; on her cache 14 of
  59 out) and **one song at a time** (`vlog.no_second_song`: a shot whose
  own sound is music, nobody talking, at `SONG_GAIN` 0.25); **the faces**
  (`overlayDraw`: with no template or font picked, Make's opening title is
  the Spaced chapter title and a stop line the Soft caption). Tried in the
  app on a scratch copy of her cache: a 1:23 vertical vlog, "Brighter Folk",
  "Columbia University" / "Johnny's Food Truck". Not judged by her yet; the
  song was never listened to. Also tried and dropped: growing every b-roll
  shot evenly in `vlog.fill` (scored the same). Priors throughout.
  `tests/test_one_view.py`, `tests/test_real_vlog.py`, `captionFonts.test.ts`.
  **Then the joins and the songs** (2026-12-11, sarah: "I don't like these
  transitions"; the music "isn't what's popular or what vlogs use"; and "don't
  test, just make it better", so this part was not tested or tried in the
  app). Of 5840 joins in the 104 pro vlogs (`taste/descriptions`), 95% are
  cuts; the only blends are dissolves (median 0.79 s, ~2 a video) and a few
  dips; no swipe, flash or zoom. So Cozy joins parts with a cut (was a
  0.3 s swipe); a vlog Make fades (`vlog.soft_joins`, 0.8 s) only into a
  scene ≥ `SOFT_GAP_H` 3 h later or on another day, at most `SOFT_MAX` 2;
  push-ins and the 2× ramp into the drop only for Hype / Playful shorts;
  transition sounds only when she switched them on (`defaults` `sfx` "on").
  Songs: a vlog asks the catalogues for `bed.MOODS["vlog"]` (vlog, lofi,
  chill, mellow, jazz, dreamy, bossa, coffee, chillout, acoustic; each
  returned a page that day) instead of the pace's pop / funk / ukulele, the
  pace still setting the tempo; a track tagged "vlog" leans ahead. Her
  settings' music folder pointed at VibeCut's own Openverse downloads, so
  the catalogues were never asked again; a folder inside the cache is no
  longer read as hers (`musiclib.load_setting`). Trending platform songs
  still can't go into an export (licences); her own folder or YouTube's
  Audio Library drop are the way to those.
  **Trendy vibes** (`web/backend/trendy.py`, same day; sarah: "not what Apple
  or a Mac's automatic edit makes, I want trendy", then of four offered
  "implement all and the user can select which kind of vibe they want"). The
  two-picks popup asks **Which vibe?** first: Classic vlog (the above, the
  default) or Fast montage (her Template 1's ~0.5 s cuts, flash on the drop
  and at each scene, push-ins), Digicam (camcorder frame with the date per
  part, grain, camera flashes, two shots opening on a burst of stills),
  Aesthetic cinematic (~1.4 s, speed ramps through the middle third of the
  most moving shots with the length kept, light grain, the Cinematic look)
  or Stop-motion photo dump (six shots open on four stills, half a beat
  each, the shot then playing from there so its length holds). A vibe =
  the reel grammar at its own shot length and cap (`trendy.fingerprint`,
  `fp["trend"]`; make.ops gives it the 2× into the drop, flash and pushes
  by vibe) + one turn after Make, "Vibe: <name>", of hand-made ops only
  (`trendy.ops`; in `app.REDRESS`), so Undo takes the dress off and leaves
  the cut. Remembered as `defaults` `trend` ("classic" = none); a request
  without one uses last time's. The look and "Cut it like" are hidden while
  a vibe is picked. **Not tested and not tried in the app** (her word);
  every number a prior.
- **Creative assets** (2026-12-14, branch `feature/creative-assets`, not
  merged; `web/frontend/src/creative/`, `web/backend/creative.py`,
  `design/specs/creative-assets.md`). Ten assets in five collections (NYC
  Editorial, Korean Minimal, Digital Diary, Indie Film, Playful Gen Z), each
  collection one palette, one pair of bundled faces and one way of moving.
  Drawn as pure functions of time on a Canvas (`assetDraw.drawAsset`), the
  same rule as graphicDraw / overlayDraw, so no new renderer or dependency;
  no image files (the seven-segment date, film border and marker lines are
  drawn from points). `registry.json` is what a selector reads (parameters,
  moments, use / not when, never-with, needs, rendering cost, frame shapes);
  `creative.select / check / place / for_model` is the way in. Gallery:
  `/creative-gallery.html` on the dev server (stand-in scenes, no footage);
  stills in `design/creative-assets/previews/`. **In a video since the same
  day**: one more piece of the Graphic animations layer (`graphics.py` piece
  `asset`, with `asset` + `params`; `add_graphic` / `edit_graphic {params}`;
  `POST /api/graphics {piece: "asset", asset, t, params}`), drawn by
  `graphicDraw` through `drawAsset` for preview and export, keyed by
  `assetKey`. On the board an asset has no words of its own: a line nobody
  gave is empty, and one added from the Graphics tab is filled from what the
  edit knows (`graphics.asset_words`). Nothing selects for a video by itself:
  the creative director is untouched. `select` doesn't know about captions
  already on screen. Judged on drawn scenes and synthetic clips only. Priors.
  `tests/test_creative.py`, `test_creative_board.py`, `creativeAssets.test.ts`.
- **Photos** (`web/backend/photos.py`, 2026-12-11, sarah: "Yes, add
  photos"). .jpg / .jpeg / .heic / .heif / .png are taken wherever clips are
  (drop, pickers, folder, `/api/upload`, `/api/import`; `indexer.MEDIA_EXT`).
  Each photo is made once into a still clip in `$VIBECUT_CACHE/photos/`
  (`STILL_S` 5 s, 30 fps, long side ≤ 1920, silent sound, stood upright by
  ffmpeg from the EXIF orientation) carrying its EXIF time (with its offset,
  as Apple's `creationdate`) and GPS (ISO 6709 `location`), so the index,
  Vision, scenes, places, Make and export read it as any clip; the record
  keeps the original as `photo`. HEIC goes through macOS `sips` (no HEIF in
  this ffmpeg). In Make a photo gets a slow push, in and out by turns
  (`make.stills`, `PHOTO_PUSH` 0.07); the photo-dump bursts skip stills.
  `tests/test_photos.py` (a JPEG with a built EXIF block: its time, place
  and orientation against controls). A Live Photo's .heic and .mov both come
  in; the rough cut's look-alike check is what folds them. Not tried on her
  photos or in the app.
- **The beta's first run** (2026-12-14, the private beta's brief: activation,
  first-time experience, feedback; `tests/test_beta.py`). **Home** has two
  ways to start, "Start with my clips" and "Try with sample footage"; the
  second shows only when this copy has a prepared sample (`sample.py`,
  `/api/sample`, `/api/sample/open`): a set listed in a `manifest.json`
  (the repo's `samples/`, or beside the files in `$VIBECUT_SAMPLE_DIR`),
  every file with its source and an open or team-owned licence, checked by
  sha256, read and made once by the real pipeline (`python -m
  web.backend.sample prepare`, kept as `template.json` beside the files).
  Opening it gives the visitor a project of their own from that template
  (event kind `sample`, `session.sample`); an untouched copy is handed back,
  an edited one stays and a fresh one opens. No footage is in the repo.
  **One question** before the first video (`WhatMaking.tsx`, `brief.MAKING`,
  `making` on `/api/make`): A day in my life / Travel diary / Cinematic
  recap / Talking vlog / Instagram Reel / Surprise me, or Skip; an answer is
  only picks that exist (frame, look, vibe, pace; a vlog is never squeezed
  into a Short), never over a pick made by hand. It replaced the automatic
  jump into the Story workspace on a project with no video yet; the talk
  and the picks dialog are one click away, and "Make it again" still opens
  Story. The dialog shows the server's own stages, what each finished step
  really found (`make.Job.found`: moments and the clips they come from, the
  song or none, the captions put on it; `firstRun.foundLine`) and, on a
  failure, the step (`make.Job.failed_at`), that the clips are untouched,
  and Try again. **Make it without music**: once the song search has run
  `SLOW_MUSIC_S` 8 s the dialog offers the video now (`POST
  /api/make/{jid}/skip-music`, `Job.skip_music`); the search runs on a copy
  of the plan in its own thread (`find_music` in `make.start`), so one left
  behind can't touch the video and what it fetched stays cached. Found on
  the walk-through: with a cold music cache on a busy machine the search
  was still running after 25 minutes with nothing to click.
  **Quick edits** under a made video (`quick.py`, `POST /api/quick`,
  `AfterMake.tsx`): Too slow (every non-talking shot to `FASTER` 0.72 of its
  length around its best moment), Too chaotic (holds ×`SLOWER` 1.4 inside
  the rough-cut window, busy effects and transitions off), Feels like a
  slideshow (the smoother's nudge, sound carried inside parts, stills
  shorter with a slow push), More personality / More talking (moments with
  a face / someone talking to the lens put back where they were filmed, ≤
  `ADD_MAX` 3), Less text (every other line, then the last, then all),
  Change the music (the next ranked song through the song swap), Try
  another direction (the next of the three stories, look, caption style and
  music kept). Rules only, one turn each, so one Undo; nothing to change =
  no turn and it says why, with the sentence AI Edit could try (put in its
  box, never sent). Priors throughout. **Would you actually post this?**
  after `WATCHED_S` 8 s (or 60%) has played on the Watch screen: Yes, right
  now / With a few changes / Probably not + an optional why (`POST
  /api/verdict`, event `verdict` `where: preview`, `session.verdict` until
  the next Make); the Export dialog asks the same three unless it was
  answered (`VerdictReq.answer`; the old `post` bool still lands);
  `launchlog` counts `answers`, `quick`, `make_failed`, `sample_projects`.
  **Analytics** (`analytics.py`, `analytics.ts`): one adapter to PostHog's
  capture endpoint over urllib, no SDK; off without `POSTHOG_KEY` (env or
  web/.env); the page posts its five events to `/api/analytics` and never
  talks to PostHog. `EVENTS` is the whole vocabulary: numbers, yes / no and
  short codes only, anything else dropped (`clean`); never a file name,
  path, caption, transcript, prompt, note or picture; no session replay, no
  automatic capture, no person profile, an anonymous id per install. Walked
  through in the app on drawn clips only (the clips put in through the API:
  the Browser pane can't drive a file picker); the sample's real footage, a
  PostHog key and live AI answers are the owner's. Not done: Setup's and the
  Story workspace's Make don't offer "without music" yet; a first Make that
  failed leaves the project on "Three ways to tell it" after a reload.

- **The directed cut** (2026-12-14, the beta brief: the output "feels like an
  Apple Memories slideshow"; branch `feature/creative-intelligence`; audit,
  measures and limits in `design/specs/creative-intelligence-2026-12-14.md`).
  What the audit found: Make's unit was one window per clip around its
  busiest second; the AI story editor saw one still per shot, chose no
  seconds, and was switched off by any reference, vibe or learnt style
  (`make.start`), which also switched off the vlog grammar (`is_vlog`); the
  beat fitter, taste pick and smoother then moved every window. Now:
  `reading.py` reads a clip over time (sentences with their seconds, laughs,
  movement starting and settling, looks to the lens, sharp sounds, pauses →
  `moments`); `cutplan.py` is the edit as one document (scenes → shots with
  exact in / out, what the shot's sound does, how it joins, words, `punch`,
  `hold`; the music's entry, exits, drop and level), **checked against the
  footage and carried out as written** (`check`, `settle`: a free cut may
  drift ≤ 0.2 s onto the beat, kept sound never moves; `ops`). Three writers
  of that document: a model (`cutplan.ask`, only with the AI switch and the
  price agreed; every clip as a timestamped filmstrip + events), anyone
  (`POST /api/make {cut}`, the package from `GET /api/make/package`), and
  **the rules** (`direct.py`, free, on this Mac): five *directions* —
  Personality vlog, Cinematic diary, Day in my life reel, Chaotic Gen Z vlog,
  Minimal lifestyle — each a conditional strategy (what a talk / laugh /
  action / hold moment is worth, how it opens and ends, what the music
  does), never effects at intervals: a punch-in only on a jump cut inside
  one piece of talk, a frozen frame only after a laugh, a fade only across
  hours, a burst only where a stop has the movement. They are listed in the
  Make popup's "Which vibe?" with the trendy vibes (`/api/brief/setup`
  `trends`, id `dir:<style>`, remembered like a vibe); "Classic vlog" is
  still the old Make. **References and AI work together**: a reel / vibe /
  learnt style reaches the director as principles (`cutplan.principles`) and
  bends a direction's numbers (`direct.strategy`) instead of switching the
  planner off; an AI that fails hands over to the rules and the reply says
  so. **The model director has its own price** (2026-12-15): it is another
  call than the AI editor's (every clip's filmstrip goes; no look at the
  finished cut follows), so `/api/make/estimate` gives it as `directed` /
  `directed_frames`, the popup shows and sends that one once a direction is
  picked, and Make asks the model only for a Make that agreed to it
  (`cutplan.agreed`; before, it ran under the editor's price). Agreed to
  less: the rules direct it, free, and the reply and the trace say why. A
  plan may name the shot its title sits over (`title_at_shot`; 0 = with the
  music, as before). The screening no longer reads a full stop the
  recogniser timed as a word cut in two. `knowledge.py` is an optional provider of reference research
  (`design/specs/creative-knowledge-interface.md`; the Creative Research
  Engine's seam): absent, the priors stand. A directed Make skips the taste
  pick, Smoother cuts and From your profile (they would re-cut it), and
  keeps a trace of what ran (`GET /api/make/trace`). **After the render**:
  `screening.py` watches the exported file (frames on sheets, the mix's
  loudness and Apple's classifier on it, against the timeline) and
  `POST /api/screen/revise` answers what a timeline op can (a repeated
  picture, a dead long shot, a sentence cut off, an abrupt ending) as one
  "Screening fixes" turn, one round per export. Also fixed: a clip whose
  sound failed to read once was remembered as silent for good
  (`audiomix.decode`; 24 of 42 clips of the real shoot). `tests/test_reading
  .py`, `test_cutplan.py`, `test_direct.py`, `test_knowledge.py`,
  `test_screening.py`; `design/eval/creative_eval.py` is the before / after
  on the real shoot. Not run against a live model (no credit); no frontend
  for the trace, the screening or the revision yet (API only); the popup
  hides "Cut it like" while a direction is picked, so a reference meets a
  direction only through Remix, Your style or the API. Every number is a
  prior.

- **Hosted beta** (barbie's ask, 2026-12-14; `web/backend/hosted.py`,
  `gateway.py`, `budget.py`, `sample.py`; `.replit`, `replit.nix`,
  `Dockerfile`; audit, design, settings and what isn't solved in
  `design/specs/hosted-beta-audit.md`). One switch, `VIBECUT_HOSTED=1`; off,
  nothing changes. The app keeps one open project and a lot of state in the
  process, so a hosted copy doesn't thread an owner through it: a gateway
  takes an invite code (`VIBECUT_INVITE_CODES`, a signed cookie, no
  sign-up) and runs **the app itself as one process per person**
  (`python -m web.backend --worker`, own `VIBECUT_CACHE` / `VIBECUT_EXPORTS`
  / `TMPDIR` under `<VIBECUT_DATA>/users/<id>/`, a private Unix socket), so
  another person's project, clip, export or job id doesn't exist where the
  request is answered. A worker's `hosted.Firewall` refuses any request
  that names a server file outside the person's folders (anywhere in the
  JSON or query), the desktop-only endpoints, and links unless
  `VIBECUT_LINKS=1` (never a private address); every handler that takes a
  path checks again (`hosted.own`), `board.add_audio` included. Uploads:
  streamed, in 8 MB pieces (`/api/upload/chunk`), sniffed by their first
  bytes before ffmpeg opens them (a playlist named .mp4 would make it read
  other files), capped by size, count and a quota. Every ffmpeg child is
  killed past `VIBECUT_FFMPEG_TIMEOUT_S` (`hosted.watch_children` wraps
  Popen once). Keys from the environment only; a worker gets the OpenAI key
  only with `VIBECUT_HOSTED_AI=1` (the owner's switch: the team rule is AI
  off on hosted copies), never Claude's. `oai.ask_json` holds the most a
  call could cost against a per-person and a shared ledger **before** it
  posts (`budget.hold` / `settle`; $0.50 / $5 by default). Hosted, a failed
  AI plan fails the Make (`make.AIPlanFailed`, `job.ai_failed`; nothing
  lands, "Try again, or make it without AI") instead of falling back to the
  rules, and every AI usage carries `live` / `endpoint` (`GET /api/ai/log`),
  so a stand-in can't pass for the model. `OPENAI_BASE_URL` points the calls
  elsewhere for tests. Sample clips (`sample.py`, `POST /api/sample`) are
  drawn by ffmpeg with hard-edged shapes: a plain field of colour reads as
  blurred and the rough cut drops it. `tests/test_hosted.py`,
  `tests/test_hosted_gateway.py` (the real server, two people, a stand-in
  OpenAI server). **Not deployed.** Open: Replit's published disk isn't
  durable, all workers are one OS user, Linux has none of the Mac's
  readings (Vision, sound, speech, places), no queue across people.

- **Speed: work done once** (2026-12-14, barbie's brief for the beta: "minimize
  time to first useful preview, generation latency, and cost per video";
  `web/backend/perf.py`, `design/eval/perf_bench.py`, `perf_edits.py`,
  `perf_export.py`; each writes its record to `design/eval/perf/`, on this Mac only: the repo ignores *.json). Profiled first on her
  42-clip day (4K60 HLG, 3.9 GB), AI off, $0 spent, on a Mac that was busy
  the whole time (load 40-180), so only same-process comparisons and CPU
  seconds are trusted. **What was slow**: the export (491 s for a 79 s
  video: one ffmpeg a shot, one after another, every one of 60 filmed
  frames a second scaled and graded before half were dropped); reading the
  session (every read and every edit rebuilt the stories, replayed the
  whole turn log and re-picked each caption's colour: 71 ms of CPU, 0.4 s
  under load); the same files uploaded again were read again (their id is
  path + size + time). **What changed**, all behind `VIBECUT_PERF=0`
  (= as it was): (1) `export._run` renders `export.shot_workers()` shots at
  once (half the cores, at most 4 on a Mac and 2 elsewhere;
  `VIBECUT_EXPORT_WORKERS`), reversed and steadied shots still one at a
  time; `fps=30` sits before the per-frame filters (the same frames come
  out: compared frame by frame in `tests/test_perf.py` and on a real clip);
  a stopped export kills the ffmpeg it is in. Old and new in turn on one
  edit (12 shots, 36 s): 205 s -> 85 s, ffmpeg CPU 269 -> 193 s, the same
  1,070 frames. It holds more memory while it runs (peak 0.9 -> 2.4 GB on
  the 27-shot export). (2) `perf.Memo` around `_make_proposals`,
  `_board_before`, `ink.for_board` and `seams.check`, keyed by what they
  read; `board.Session.add` plays only the new turn and the latest undo /
  redo restores the board kept from before it, when `bd.STAMP` (the
  footage and the rough cut, set by app.py) says nothing else moved; any
  other change replays everything as before. Same session JSON both ways;
  CPU per read 71 -> 9 ms, edit 100 -> 11, undo 98 -> 9. (3)
  `indexer.content_key`: a file whose content was read before under
  another path takes that reading over (`adopt`: thumbnails, samples,
  Vision, faces, sound, speech; not moments.json): six files uploaded again
  8.4 s -> 0.1 s. The key reads the head, two middle samples and the tail,
  not the whole file. (4) the same path asked for by two imports at once
  is read once (`indexer._reading`); (5) each clip is listened to
  (`sound.listen`) as soon as it is indexed instead of after all of them.
  **Not shown**: (5) and the cold read as a whole: four runs gave 63 / 148 s
  off and 145 / 49 s on, the machine's noise, so no claim. **Still slow**:
  the cold read (CPU 76 s for 42 clips: keyframe decode, the HDR tone map,
  JPEGs, per-second signals); the export's per-shot software scale and LUT
  at 4K (a GPU scale would change pixels: a decision, not done); Make's
  ~10 s is mostly the place lookups. Not built: proxies for the player,
  a progressive preview, fewer model tokens (AI stayed off; nothing
  measured). `tests/test_perf.py`. `tests/test_prefer.py` has two failing
  checks on main, before this work.

- **Connections between shots** (2026-12-17, barbie's brief "Creative
  Connection Engine": unrelated shots joined in ways that are surprising
  and visually convincing; `connections/`, CLI `python -m connections
  --footage <folder> [--render <way>] [--music <file>]`,
  `tests/test_connections.py`). A new top-level package like `taste/`;
  nothing in the app calls it yet and no screen changed. It reads only
  what the index already has, plus one small reel per shot. **Rules of the
  package**: nothing is claimed that two frames don't show (every
  connection carries the measurement, on which frames, and what it had to
  beat); a plain cut is always a candidate and wins unless a connection
  beats it by `plan.MARGIN`; only what the export can draw is called
  possible (`can` / `near` / `cannot`, and a `near` says what is drawn
  instead). **Each shot** (`shot.Rep`, `shot.describe`): objects and
  subjects (Vision labels, faces), framing from face and body boxes,
  actions and the camera's move, how it opens and closes (`flow.py`: phase
  correlation on a 3 × 3 grid, giving slide, push and turn), geometry and
  shapes (`shape.py`: evenly spaced lines with angle and spacing, lines
  running to a point, a horizon, one thing on an even ground, a rectangle
  inside the frame, a 4-direction edge picture), colours, place, anchors,
  what it leans towards, its job in a story. **Not read, and said so in
  the record**: depth (only whether lines meet), limbs (only boxes), what
  a moment means (only leanings of the measurements), per-pixel flow.
  **Shortlist** (`search.py`): every ordered pair is scored from the
  index's once-a-second samples in seven ways (lines, masses, the Vision
  vector, people, movement, colour, the same kind of thing), each ranked
  within the shoot; `BUDGET` 320 pairs + each shot's best `PER_SHOT` 3 go
  on. The same view twice never pairs (`same_view`: Make's rule, the same
  footage read twice, and a take stopped and started again within
  `CONTINUED_S` a minute on the same spot), except a photograph and its
  scene. **Close look** (`frames.reel`: 12 fps, 128 px, ≤ 45 s, cached
  beside the clip's index as `connect/reel1_*.npz`, only for shortlisted
  shots; `propose.measure` / `ideas`): each measurement must beat a plain
  floor and what 95% of ~120 random pairs of the same shoot reach
  (`propose.Null`), so what is common on a shoot is not a connection
  there. Ideas: graphic match (one frame laid on the other at a found push
  and slide), lines into lines, figure match, frame within a frame, person
  in the same place, a movement carried across, cut on a pan, cut on a
  push, travel into the next place, the photograph comes alive, colour
  bridge, contrast, and callbacks between far-apart shots of the same kind
  of thing; each with its two seconds, evidence, what has to be done, a
  fallback and what the renderer needs. **Graph** (`graph.build`,
  `Graph.top`): a kind of connection is worth less the more pairs of the
  shoot have it (`graph.COMMON`: half at a tenth of the pairs looked at),
  so what handheld footage does all the time doesn't outrank a real find. **Planner** (`plan.sequence`, beam search): six ways of
  telling (chronological, thematic, parallel, callbacks, contrasts,
  transformation), scored on worth, continuity, surprise, the energy arc
  (a song's when given), variety and the way's own rule; a kind used again
  soon is worth less and costs (`REPEAT`, `REPEAT_COST`), drawn
  transitions are held to `DRAWN_SHARE` of the joins; a connection's two
  seconds never move, only free cuts go onto a beat. **Render**
  (`render.ops` / `export`): the plan becomes ordinary board ops (one
  `choose_option` snapshot, `set_transition`, `set_shot punch`) and goes
  through the app's own export; the export can't slide a picture, push
  off-centre, morph, or swipe any way but left, and connections that would
  need those say so. **Report** (`report.write`): the top 30 with the
  before and after frames at their exact seconds, the two laid on each
  other as claimed, the measurement drawn on them, and every planned
  sequence beside the same search with plain cuts only; written under
  `out/` (ignored by git: the frames are the creator's, never commit it).
  **On the real shoot** (sarah's day, 42 clips, 50 shots, all vertical, no
  photos; this Mac, 2026-12-17): 2,362 pairs scored in 0.1 s, 310 (13%)
  looked at closely, 136 connections between 103 pairs in about 12 s once
  the reels are kept (the first read of 50 reels took minutes on a busy
  machine); by kind mostly cuts on a push (56) and on a pan (32), then
  people (14), colour (14), movement (12), graphic matches (7), lines (3:
  the staircase's steps into the crosswalk's stripes among them); 133
  drawable, 3 near. Ranked with the rarity rule, the movement and face
  matches and the staircase lead and the pushes fall to the bottom. A
  12-shot sequence used a connection at 6–8 of 11 joins, most of them cuts
  placed on the two matching frames, and exported at its planned length. Found on the way: the index holds most clips
  twice (the same file read again), and the strongest "match" was a clip
  cut to itself until `shot._one_each` kept one reading per piece of
  footage; then a window filmed twice eight seconds apart, hence the
  carried-on-take rule. **Honest limits**: that shoot is one day of
  selfies and walks, so the brief's showpieces (a plane into a bird, a
  road into another place, a photograph coming alive) are proven only on
  drawn pictures in the tests; the lines-to-a-point reader fired on none
  of the real frames (a staircase and a selfie read alike at 128 px);
  "cut on a push" is common on handheld footage and may be over-offered;
  no model names an idea (rules only, free); nothing is judged by a person
  yet beyond one look at the report's frames. Every number is a prior.

## The rule that matters most

**Do not build the fixer until the thresholds are calibrated against real
videos.** Every threshold in `grammar.py` is currently a guess. A fixer
driven by guessed thresholds will confidently make footage worse, and it
will be hard to tell that it has.

Calibration means: run the analyser over ~20 videos known to be well cut
and ~20 that aren't, and derive each threshold from that distribution.

The harness for that exists since 2026-10-11: `python calibrate.py --good …
--bad …` (files, folders, path lists, or links through yt-dlp;
`cutgrammar/calibrate.py`). It measures the first 90 s of each with
`grammar.analyze`, lays the two distributions side by side per finding,
proposes the cut point with the best balanced accuracy, shows the current
guess beside it, and writes `design/research/calibration/<date>.{json,md}`.
It changes nothing: a person moves the constant in `grammar.py` and cites
the record. Under 8 videos a side it says *thin*. `tests/test_calibrate.py`.

## Architecture

Pixels are touched exactly once. `media.load()` decodes to 48×27 RGB at
native frame rate plus mono 16 kHz audio; every later stage reads those
small arrays, never the original file. This is what makes iterating on the
rules cheap, and it is not negotiable — a change that re-decodes video per
rule is a bug even if it passes.

`media.load_index()` is the one other entry point: keyframes only (~1/s on
iPhone), decoded once at 384×216 on the hardware decoder, with the 48×27
grid derived in memory. It exists because full-rate decode of 4K60 HEVC is
~18s per 100s of footage — too slow to index a shoot. Grammar rules still
use `load()`; index mode is for shots, thumbnails (`bestframe.py`) and
storyboards, where ±1s cut accuracy is fine.

`load()` reads a file on one frame grid from start to end, also when the
file changes colour description or size at a cut (`-reinit_filter 0`;
2026-11-30). Left to rebuild its filters there, ffmpeg restarted the grid
and held the first frame after the change back to zero: VibeCut's own
export of clips from two cameras read 119 frames too long, every later cut
late. `tests/test_media_joined.py`.

```
media.load()   ffprobe metadata + tiny frames + audio
  └ shots.detect()      histogram distance, adaptive threshold
      └ features.*      motion, spectral-flux novelty, brightness
          └ grammar.*   rules, each returning a number and a verdict
              └ report  terminal / JSON
```

## How to validate

**A metric that fires on bad footage proves nothing.** It has to *move*
when the edit improves. `tests/test_discriminates.py` is the pattern:
build two fixtures that differ in exactly one respect, assert the metric
separates them and recovers the magnitude that was built in.

Every new rule ships with a discrimination test or it does not ship.

## Conventions

- Python 3.10+, numpy only. ffmpeg/ffprobe via subprocess.
- New rules go in `grammar.py` as `check_*(media, shots) -> list[Finding]`
  and get registered in `analyze()`.
- Findings carry a raw `value` and a `verdict` (`ok` / `warn` / `bad`, or
  `pending` when the reading can't support a judgement — see
  `evidence.py`). Never a verdict without the number behind it. A new rule
  declares what it needs in `grammar.NEEDS`.
- Comments explain *why a rule exists in editing terms*, not what the
  code does.

## Non-goals

- **No generative video.** The viewer sees only frames the creator
  actually filmed. This is a positioning decision, not a technical limit:
  it is what separates this from every AI video tool, and it keeps
  inference cost sane.
- **No web UI** until the measurements are trusted. An earlier prototype
  (FRAME) burned its effort on a timeline editor before the core worked.
- **No transcript dependency.** ChatCut and Descript own the talking-head
  case because transcript-as-timeline works there. Vlogs have no
  transcript spine; that absence is the whole opening.
  *Amended (user decision):* the default path still needs no transcript.
  A creator who brings their **own** narration (SRT or script) gets one
  extra proposal that follows it — the voice sets time, the words pick
  footage by label, unmatched lines stay as listed gaps. Nothing is
  transcribed, no speech model is added, and no other path depends on it.
  Don't grow it into transcript-as-timeline editing.
  *Amended again (user decision, 2026-09-25):* a **talking-head mode (口播精剪)**
  may transcribe — opt-in, never on the default path. Speech-to-text runs
  on this Mac only (Apple SpeechTranscriber via `web/backend/speech/
  vibespeech.swift`; no Python speech model, audio never leaves). It cuts
  pauses to a breath, earlier takes of repeated sentences, stumbles and
  fillers, shows every cut at a gate, then becomes a normal storyboard with
  subtitle overlays (`web/backend/talk.py`). With a key, only the transcript
  *text* goes to Claude to judge retakes. It still isn't a transcript
  editor: the words are reviewed, not typed into.

## Known limits (upgrade path, in order)

1. Thresholds are guesses — calibrate first. First record 2026-10-11
   (`design/research/calibration/2026-10-11.md`, 18 vs 18): rhythm_cv,
   cut_on_motion and jl_cuts moved; the bad side was one shoot's exports,
   so it counts as "better than a guess", not done. Everything else
   (joins, trim, reject, looks, bed, tempo) is still a prior.
2. Motion is frame-differencing, not optical flow: no direction, so the
   180° rule can't be checked.
3. No face detection: shot size and subtitle-over-face unmeasured.
4. No beat tracking: cut-to-music alignment unmeasured.
5. Shot detection misses dissolves and fades (TransNetV2 is the fix).
6. An all-HDR shoot is exported as filmed. Since 2026-11-30
   an export has one colour description on every frame and in its header
   (Status, "One colour description per export"): BT.709 SDR whenever any
   shot is SDR, HDR shots in such an edit tone-mapped as their thumbnails
   are. But an edit whose every shot is the same HDR (every real clip on
   this Mac: iPhone HLG) still comes out HLG-tagged in 8-bit H.264, with
   the look's table, the sliders and the match applied to HLG-coded pixels
   although all three are worked out on SDR pictures. **Decided
   2026-11-30 (barbie, asked "should an all-HDR shoot also come out as
   standard range?"): keep as filmed.** So don't switch it; the mismatch
   between the grade and the HLG pixels stays a known limit. If it is
   reopened: SDR for every export is one flag (`hdr_as_filmed` returning
   False sends those shots through the same tone map; not judged on real
   footage at video length), real HDR means 10-bit HEVC and the grade
   moved into that space. The rule for clips that don't say their colour
   was measured on Chromium only.
