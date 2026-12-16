# taste/ — what a good vlog looks like, measured

VibeCut cuts every video to a house style. This folder is where that style
comes from: a set of real vlogs, each marked good or ordinary, reduced to
numbers, and the per-group fingerprint derived from them.

## Two groups

- **long** — YouTube vlogs, roughly 5–30 min (`data/long-youtube.csv`)
- **short** — TikTok / Instagram Reels / Shorts vlogs, under 3 min (`data/short-reels.csv`)

A video gets in two ways: sarah sends it (her verdict counts as *good*), or a
web search finds a young day-in-my-life creator and their videos are ranked
by likes per view against the creator's own typical video, so a big channel
doesn't win for being big. Each creator gives one good and one ordinary
example. `data/candidate-creators.csv` is that list before she strikes any.

## Filling it in one run (on sarah's Mac)

    cd ~/Desktop/VibeCut/repo && git fetch -q origin claude/vlog-taste-model-i4z3mi && git checkout origin/claude/vlog-taste-model-i4z3mi -- taste/__init__.py taste/collect.py taste/measure.py && .venv/bin/python -m taste.collect

`taste/collect.py` finds each candidate creator's recent videos, reads views
and likes, adds their best (most likes per view among their better-watched)
and an ordinary one, then downloads, measures and deletes every listed row
that has a verdict. Only vlogs count: titles that say vlog, day in my life, a week in… and not GRWM, haul, Q&A, podcast. New links from the thread come in from the branch without losing what the Mac already measured. Resumable: a row's `status` says how far it got. The
Mac's safety check only lets a command typed by her download videos, which
is why this is one line she pastes rather than something Claude runs.

## How a video is measured

`python -m taste.measure <file> --id S001` → `measurements/S001.json`:
the traits "Cut it like" already learns (`cutgrammar/style.learn`: pace and
shot lengths, transitions, beat alignment, music feel, look, frame, opening,
ending, words on screen where the Mac can read them) plus integrated
loudness. No AI calls. Links are downloaded on sarah's Mac (yt-dlp), measured
and deleted; this repo keeps numbers only — never a video, a recording or a
still of someone else's work.

Known: a screen recording carries the app's buttons over the picture, and
shot detection under that chrome under-counts cuts (her Oct 17 reference
read as 4 shots in 55 s). Recordings need the chrome cropped before they
count.

## How the fingerprint is used

`fingerprints/<group>.json` (once measured): the good side's ranges per
trait and how they differ from the ordinary side. It becomes the default
recipe every video is cut to (`remix.fingerprint` / vibes) and the standard
the AI self-check judges against. Uploads land in the project's shared
folder `taste/`; the CSVs here are synced from there.

## First house style (2026-10-21)

`python -m taste.fingerprint` → `fingerprints/long.json` (18 vlogs) and
`fingerprints/short.json` (7, thin). Videos whose typical shot is held over
6 s (someone sitting and talking) are listed as `held_out`, not averaged in.
`python -m taste.scorecard measurements/V001.json --group short` scores one of
VibeCut's own exports (V001 = "Your video 2026-10-19", V002 = "As it happened
2026-10-14 18.54", both on sarah's Mac): 4 and 6 of 17 traits inside.

## Shot by shot, for the taste model (2026-10-21)

The measurements above are one number per trait. The taste model
(`taste/model.py`) learns from how an edit unfolds, so every measured
video is also written down shot by shot (`taste/describe.py`): each
shot's length and how it joins the next (cut, jump cut, dissolve, dip,
flash), how much moves, whether a face looks into the lens, whether
someone talks or laughs or music plays, Vision's top three labels, and
where words sit on screen, how big and for how long. One file per video,
`descriptions/<id>.json`.

On sarah's Mac, from the repo root, on a try-out branch that has this
branch merged in (one line):

    cd ~/Desktop/VibeCut/repo && caffeinate -i .venv/bin/python -m taste.collect --only measure --describe --ai --cap 2.50 --train

- `--describe` downloads each measured video once more at 480p (the
  first five minutes of a long one), describes it and deletes it. Rows
  measured in the same run are described from that one download. S007
  was measured with the old decoder's timing (a variable-frame-rate
  file); its description is read with the fixed one.
- `--ai --cap 2.50` asks the AI editor (`taste/editor.py`, the course's
  OpenAI key in `web/.env`) to name each shot's job (hook, setup, step,
  payoff, talk…) and the chapters, from numbered contact sheets of one
  still per shot, while the frames still exist. Its estimate is printed
  before every call and the running total after; it stops before the call
  that would pass the cap. About 3¢ a short, 3–10¢ a long vlog, so the 33
  videos measured now come to about $2 [priors; the real cost is read from
  each reply]. Leave `--ai` off and nothing paid is called.
- `--train` retrains the model at the end (`python -m taste.model train`).
- How long: words are read with Vision's accurate recogniser (it reads
  Korean, Japanese and Chinese captions, which the fast one used for the
  measurements can't), several times slower: roughly a minute or two a
  short and several minutes a long vlog, so a few hours for the whole set
  [a guess, not yet timed; the first run took about 5 minutes a long
  vlog]. `caffeinate -i` keeps the Mac awake, but not with the lid shut;
  everything is resumable (a described video is never fetched or paid for
  again), one bad link is skipped, not fatal, and a download that fails is
  tried once more at the end of the run. A download given up on is stopped
  with everything it started (yt-dlp's own helpers and ffmpeg).
- `--cap` is for the whole set, not one run: every paid call is written
  to `descriptions/spend.jsonl` before it is sent (at the most it could
  cost) and again once its real cost is known, and a new run counts that
  first. A call is only made if its most still fits, and a video is asked
  at most once a run, so after a stop the same line can be run again and
  the total still stays under the cap.

What is kept: numbers and labels only. The words on screen are counted,
placed and dropped; what's said (English videos only, read by the Mac's
own recogniser) goes into the one AI call and is never written. The
editor's own short notes are kept, scrubbed of anything quoted. Video,
frames and sound are deleted after each video.

The descriptions and the trained model are JSON the repo keeps
(`.gitignore` lets `taste/*/*.json` through). The model file,
`taste/model/<group>.json`, is what turns the taste pick on in Make.

The first run on the Mac rebuilds the Vision helper (its source gained the
accurate `--text2` reader). If it doesn't build, the app falls back to
colours, and the collector writes no descriptions rather than ones with no
faces, labels or words — the log says so.

## How the model is built and used

- **What it learns from.** A trigram grammar over shot tokens (kind,
  length, join) and a logistic scorer trained on each real edit against
  copies the computer damaged one way (shuffled, evened rhythm, flashes,
  words on top…). Where a creator really has the habit (say, flashes), the
  damage is mirrored so the data, not the breaker, sets the weight's sign.
  The report (`model/<group>-report.md`) gives accuracy with a whole
  creator left out and with a whole kind of damage left out.
- **Roles.** The AI editor's shot jobs are distilled into a small role
  model, used only when it has at least 3 creators and beats the majority
  guess on an unseen creator by 0.1; otherwise roles stay unread.
- **Her own layer.** Her picks on the cards after Make (below) move a
  small offset held near zero (`$VIBECUT_CACHE/taste/personal.json`,
  stamped to the model it was learnt against). A pick is weighted by how
  subtle its change was (`PICK_STEP`), so one pick settles a close call
  and a strong conviction of the model takes several; a tiny change counts
  as `PICK_FLOOR`, so one pick on it can't swing bigger comparisons that
  share its features. `record_edit` (what she exported vs what Make made)
  and `record_verdict` ("would you post this?") exist but nothing in the
  app calls them yet; their weight of 1 is small beside a pick's, to be
  weighed when they are wired.
- **In Make** (`web/backend/tastepick.py`, rules path only, not the AI
  story editor's chapters): today's edit and up to 8 one-change versions
  (held opening, runner-up hook, rhythm by role, ending held 1 or 3 beats,
  strongest last, wide first, filming order) are described with
  `describe.from_board` (no rendering) and scored; another version wins
  only if it beats today's by `MIN_GAIN`. Then each other part of the
  video (opening, rhythm, order, ending) is tried on top of the winner and
  kept if it gains `MIN_GAIN` too, so a taste she showed in one part can
  reach a video whose best change is elsewhere. The choice is in
  `job.result["taste_pick"]` and one sentence of the reply. Off until
  `model/<group>.json` exists; `VIBECUT_TASTE=0` turns it off.
- **Which do you like better?** (`web/backend/prefer.py`,
  `PreferCards.tsx`; sarah, 2026-10-21.) Under the made video, up to 3
  cards, one per part the model was least sure of, in the order the video
  plays. Each plays the same few seconds of two versions that differ in
  that part only (from the shot before the change, at most 8 s, with the
  sound export would write). Her pick is kept as a pair and refits her
  layer at once; while the video is as Make left it, the picked version
  lands as one undoable turn ("You picked a version"), and after a hand
  edit it only teaches. What the app puts on by itself after Make (a
  profile's captions or transition, `app.REDRESS`) isn't an edit: the
  picked version gets it too. An Undo of a pick cuts the next card again
  from the version on screen. "Can't tell" keeps nothing. Cards live in
  memory: a restart, another project or Make again clears them.
- **Fixed on the way.** `media.load` decodes on the nominal frame-rate grid
  (variable-frame-rate files were stretched about 2×, S007);
  `shots.jump_cuts` finds jump cuts inside a "shot"; Vision `--text2` reads
  captions accurately, CJK included.
- Every token threshold and every L2 strength is a prior. Tests:
  `test_taste_describe`, `test_taste_model`, `test_taste_editor`,
  `test_tastepick`, `test_prefer`, `test_media_vfr`, `test_jump_cuts`, `test_taste_collect`.

## First training (2026-10-21, on sarah's Mac)

31 videos described (23 long by 8 creators, 8 shorts by 4); the AI editor
read all 31 for $1.39 of the course key. L005 and L009 didn't download and
wait for the next run. Reports: `model/long-report.md`, `model/short-report.md`.

- **Long vlogs**: on a creator it never saw, it tells the real edit from a
  damaged copy 91% of the time. On a kind of damage it was never shown,
  only 29%: it knows the mistakes it was taught, not editing in general.
  Every change Make tries is one of those taught mistakes undone (rhythm,
  opening, ending, order), so the 91% is the number that matters there.
  The story-job model names a new creator's shots right 52% of the time,
  against 29% for always guessing the commonest job.
- **Shorts**: 66% on an unseen creator, from 4 creators, and no story-job
  model. Below `tastepick.MIN_LOCO` (75%), so Make doesn't let it choose:
  shorts stay as the rules cut them until more shorts are learnt.
- Strongest signals (long): music under as much of it as the good edits,
  words rarely at the top, neighbouring shots' lengths changing gradually,
  a varied rhythm, talk broken up by cutaways, few capitals, no repeats.

## Second training (2026-10-21, more shorts)

sarah: "lets train a few more short vlogs?". 13 more short-vlog creators
were listed (`data/candidate-creators.csv`); the run on her Mac found vlogs
for 9 of them (4 had none among their recent videos), read 26 shorts plus
the two long vlogs left over, and spent $0.89 (the set's total is $2.28 of
the $2.50 cap). Looking at what was read, 7 weren't vlogs (a sports
highlight, interviews, a skit, two one-shot clips, a sit-down Q&A): marked
`not a vlog` and left out, and Katie Feeney dropped as a creator. Retrained
without them (training here reproduces the Mac's to 1e-8):

- **Shorts**: 85% on an unseen creator, from 28 shorts by 12 creators (was
  66% from 8 by 4). Past `MIN_LOCO`, so Make now lets it choose for shorts
  too. Still no story-job model for shorts (55% against 50% guessing).
- **Long vlogs**: 90% on an unseen creator (24 by 8).


## The mistakes it was blind to (2026-10-23)

sarah tapped "Build it" on teaching the model the mistakes it missed: an
opening or ending cut short, a talk with its cutaways taken out, a few
shots swapped with the next one. Only how an edit is read changed
(`features_of`, `FAR`); the damages, pairs, folds, data and L2 are as they
were. Five ways were tried side by side, then the result was reviewed for
readings that only catch a damage the way the computer makes it. New
readings, each with a discrimination check in `test_taste_model`:

- `longest_hold` (both ways): the longest shot inside the edit against the
  others' 90th percentile (`INNER_Q`) -- one take left running.
- `talk_longest` (both ways): the longest talking shot against the other
  talking shots' median; the last shot is the ending's.
- `flow_seen`: how unlike neighbouring shots' labels are, against two
  shots at random.
- `continuity`: how much each shot follows on from the one before -- the
  labels they share (the video's common ones counting least), the look,
  the movement out of one against the movement into the next (cut on
  action), how busy -- against two shots at random. Never the joins'
  kinds, which stay put when shots move.
- `music_under_talk` (both ways): music share times voice share.

A reel's shot under `OWN_FRAME_S` 0.5 s has no still of its own at two
frames a second, so its labels and look aren't read (they may be its
neighbour's); a board's are always its own.

8-seed means, before → after (unseen creator / damage never shown):

| | long (24 / 8 creators) | shorts (28 / 12) |
| --- | --- | --- |
| overall | 89.5% → 93.0% / 27.6% → 34.2% | 84.5% → 85.1% / 24.5% → 23.3% |
| a few shots swapped | 68% → 89% / 65% → 84% | 63% → 70% / 62% → 66% |
| cutaways taken out of a talk | 47% → 78% / 12% → 18% | 80% → 85% / 78% → 70% |
| opening cut short | 11% → 14% / 9% → 9% | 10% → 9% / 5% → 4% |
| ending cut short | (long vlogs stop at 5 min) | 30% → 27% / 23% → 23% |

Swaps read again the way the reel's reader would read the swapped video
(sound and faces blurred over the new neighbours): long 63% → 85%, shorts
61% → 64%. Openings dragged 1.5–4× are caught as before. On shorts
`permute_durations` lost 4 points and the endings 2–3.

Still blind: a cold opening or ending. Half the good long vlogs open on a
shot of ordinary length (median 0.99× the typical shot; shorts 1.2×), so
the good edits don't say a held one is better, and any reading that does
says it on its own authority.

Tried and dropped: `ends_beat`, a bump peaking at 1.6× the typical shot,
caught cold openings only at the damage's exact target (cut to 1.0×; at
1.3× not), preferred openings dragged 1.5–2× over the creator's own, and
gave Make's "hold the opening" (1.6×) a fixed lead. `flow_heard` /
`flow_who` (voice, laughs, faces from one shot to the next): sound and
faces are read a second at a time, so a short shot carries its
neighbours' readings and moves with them in a swap; read again, the gain
was gone. Also the grammar's log-probability of the first and last
shots; the opening against its kind, its music, a regression on its
readings, or caption reading speed; counting cutaways that break the talk
(it counts exactly what the damage takes out).

## Third training (2026-10-24, more creators)

sarah: "lets do a little more training ... explore more vloggers other than
the ones we had to avoid overfitting", then "a bit more us centric". 20 new
creators, mostly American and in other kinds of vlog (hiking, road trips,
trucking, RV and van life, family, pregnancy), went into
`data/candidate-creators.csv`; the run on her Mac read 45 new videos for
$1.50 of the course key ($3.78 of the $5.00 cap in all). 10 long downloads
timed out and are `failed`, so the next run tries them again. Of the 45, 10
weren't vlogs (a storytime, outfit styling, a haul, two sponsored pitches, a
getting-ready routine, a Q&A, advice to camera, a hairstyle tutorial posted
twice): marked `not a vlog` and left out.

8-seed means, unseen creator / damage never shown:

| | long | shorts |
| --- | --- | --- |
| before (24 by 8 / 28 by 12) | 93.0% / 34.2% | 85.1% / 23.3% |
| after (50 by 20 / 37 by 17) | 91.9% / 34.0% | 86.7% / 25.7% |
| the creators it had before (seed 0) | 93.0% → 94.5% | 83.9% → 85.7% |
| the new creators (seed 0) | 91.4% | 87.8% |

So more creators made it better on the ones it already knew; long's overall
number dips because the test now covers 20 creators and the new ones are
further from the old (near-silent hiking films, trucking days). On long,
a cold opening is caught 14% → 34% of the time; swapped shots 89% → 78%
and talk left running 78% → 72%. Story jobs on long: 48% against 28% for
guessing the commonest. At seed 0 the saved models read 93% / 87%, as the
Mac's own retrain did with the non-vlogs still in.

## Where pros cut in and out (2026-11-19, `cuts.py`)

sarah: "Do the MIT learn to cut". Make keeps a few seconds of each clip and
today puts its busiest second mid-window (`select.window`), a guess. The
method of Learning to Cut (Pardo et al., ICCV 2021, MIT; method only, see
NOTICE): each real cut in a pro's vlog is a decision, and the other moments
they could have cut at are the negatives -- for the cut out of a shot, its
earlier moments; for the cut into the next, its later ones. A conditional
logit per side (numpy, Newton) learns to rank the pro's moment first.

It reads only what a phone clip has at Make time, so what it learns can be
asked of a clip: voiced intervals at 10 ms (gated by the classifier's
voice), laughter once a second, movement / subject / edge once a second
(signals' own definitions). Nothing says where in the shot a moment sits:
a cut out is read looking back only, in the shot's second half; a cut in
looking ahead only, in its first half (a late cut-in candidate reading
ahead would read the run-up to the pro's cut out); nothing within 50 ms of
the cut; a candidate without room for a reading is dropped, else that
reading is left out for the whole cut. On made-up edits where nothing
marks the cuts it ranks at chance (`tests/test_cuts.py`).

Decided by rank, not "top hit": how often the pro's moment beats a moment
more than 0.3 s away (50% = no idea). The pro's moment is always at an end
of the candidates and the top of a smooth curve lands at an end more often
than chance, so "top within 0.3 s" flatters any scorer by ~4 points on that
made-up set; it is reported, never used. Gate (`wins`): beats the better of
the rule's two readings (busiest second; busiest and never mid-word) on
creators it never saw, the bootstrap's low end above zero, 8+ creators,
200+ cuts, per side. Only a trusted side is used, and in Make only to move
the rule's window by up to `NUDGE` 1 s (`place`): the rule still picks the
part of the clip, the scorer the exact cut.

**First run, 2026-11-19** (her Mac, `model/cuts-report.md`; 87 vlogs, 32
creators, ~1,440 cuts a side). Cut out: the pro's moment beats one more
than 0.3 s away 56.9% of the time for the scorer, 49.9% for the busiest
second (chance: what Make did), 54.6% for busiest and never mid-word;
+2.3 points over the better rule (+0.6 to +4.0), so **trusted**. It leans
on a clear subject still in frame (+0.45), not mid-word (-0.38) and less
talk in the last second (-0.30). Cut in: 56.0% vs 55.4%, +0.6 (-2.4 to
+3.4), not trusted; it would lean on talk just starting and movement.
Shorts alone are too few to tell (161 cuts out: -0.2). So
`select.window` now slides the rule's window up to 1 s so it ends where
the pros would cut out (same length; the cut in moves with it), only for a
clip the voice classifier has read (the scorer learnt gated words; the
level alone reads music as talk). `VIBECUT_CUTS=0` gives the rule back.
The records (`cuts/*.json`) stay on her Mac (git ignores .json there), so
retraining runs there.

On her Mac (fetches each measured vlog again, keeps numbers, deletes it,
then tests and fits; free):

    cd ~/Desktop/VibeCut/repo && caffeinate -i .venv/bin/python -m taste.collect --only cuts

→ `cuts/<id>.json` (cut times, each shot's own stretch and once-a-second
readings, voiced intervals, laughter, a 10 Hz movement and level curve kept
for looking into later; no frame, word or sound), `model/cuts.json` and
`model/cuts-report.md`. `python -m taste.cuts train` reruns the test.
Known: a pro's mix carries music and J / L cuts a phone clip doesn't; the
picture is read once a second, so below a second only the words can tell
moments apart.

## Where in a clip editors cut, from screen recordings (2026-11-24, `tutorial.py`)

sarah: "vibecut needs to learn and imitate how humans edit", then, of the
"edit my vlog with me" videos, "build 1". A finished vlog shows only what
was kept. A screen recording of the editor at work also shows the raw clips
playing in the editor's preview window before they were cut. Matching each
shot of the finished vlog back to where its footage played (`pairs.align`,
the raw-clip matcher) gives, for every clip they looked at, the seconds
they kept and the seconds around them they left out. That is Make's own
choice for every phone clip.

Reading a recording (`read_video`, free, picture only):

- **The viewers** (record version 3, 2026-11-29). The screen at 2 fps,
  grey, 192 px wide. A viewer is where a picture changes all at once (a
  cut, a moving camera) inside a frame that stays put: a rectangle of
  changed blocks, a quiet ring around it. A host talking changes their
  outline, a cut to another scene the whole screen, a timeline strip a
  band too wide, a mouse or face cam a scatter. A shot with a still sky
  changes only part of its viewer, so a viewer is the rectangle the most
  change fits inside; its edges come from how often each row and column
  changes. Up to three: a source and a program viewer side by side are
  read separately, in one decode. Each viewer's screen is the editor's
  screen as it looks while that viewer plays, so "away" (the host, the
  vlog full screen, another app) is measured per viewer. Before this, the
  screen was "whatever the recording shows most", and on sarah's first
  run (T001, T002) that was the host on camera.
- **Playbacks.** Each viewer at 10 fps, 48 x 27, cut into runs of one clip
  playing: no cut, no pause (a mouse over a paused clip doesn't count as
  play), no time away. The timeline playing through is back-to-back
  playbacks in one viewer.
- **The finished vlog.** It is the posted vlog when the list links it, or
  when the tutorial's description does ("watch the final vlog here", 成片,
  上期; `collect.final_link`, read with yt-dlp without the video).
  Otherwise it is whichever stretch away from the editor the playbacks
  explain best, or one of the two longest 20 s+ runs of the timeline
  playing through. The host talking before or after it is trimmed off: it
  counts from the first shot found to the last, which must explain 30% of
  its seconds. A wrong link only competes with the recording's stretches.
- **The match.** Each shot is placed in the playback that showed the most
  of its clip. The recording's own speed-up comes from what most shots
  agree on. A shot the editor sped up or slowed is marked, as is a shot
  the recording's edge clipped.

- **Looks** (record version 2, 2026-11-29). Every other playback is
  placed on a kept clip's own clock, so each clip carries every time it
  played and which seconds showed: on its own (a look at the clip), or
  straight on from the shot before across a cut (the timeline playing
  through, the editor watching the edit back). A playback no kept clip
  explains is a clip left out; a second look at one joins it.

The record (`tutorials/<id>.json`, stays on her Mac) holds numbers only:
where the preview sits, each clip played (its seconds on the clip's own
clock), every look at it, the windows kept, once-a-second movement /
subject / edge as Make's index reads a clip, the clips played and dropped,
and when everything played.

**How they worked** (`habits`, in the report, descriptive only): how many
times a kept clip was played on its own, how many sessions watch the
timeline back, the share of the vlog's neighbouring shots that keep the
order the clips were first played in (the rest were moved), how often the
vlog opens on a clip from the second half of what was played, clips used
twice, and how far Make's rule would start its window from the editor's.
The order is the order of first looks, not of filming: an editor who
places each clip as they look at it reads as "in order" whatever they did.

**The replay** (`replay.py`; sarah: "i want to see the cuts in motion").
`python -m taste.tutorial show [<id> …]` writes `tutorials/replay.html`
(ignored by git, stays on the Mac): three lanes, the recording on top,
each clip on its own clock (lighting up as it plays, look by look), the
finished vlog at the bottom, filled shot by shot as the kept parts fly
down into it. Make's rule's window for the same length sits dashed beside
the editor's, the learnt scorer's dotted once it's trusted, and a "watch at
3:42" link opens the creator's own video at the moment the clip was first
played. Numbers only: nothing of the recording is drawn.

**Learning.** Each kept window is a choice among the clip's other windows
of its length, ranked by a conditional logit on movement, subject and edge
around the cut in, the cut out and inside it. It is tested leave-one-creator-out
against Make's rule (`select.window`), the clip's middle and chance.

Where a window sits is never read, nor how far it is from the rule's. A
playback starts where the editor clicked, so an editor who scrubbed to the
part they wanted and pressed play makes both rules look bad: on made-up
records like that the rule scored 21% and the middle 1%. Against the rule
alone, a scorer that knew nothing would have been trusted at +32 points.

A window is learnt from only with 1.5 s of the clip before it and 1 s after
(`ROOM`), so every reading around it exists. Before that, windows at a
playback's start were told apart by what was missing: 55% on made-up records
with nothing to learn. Now windows placed at random, at the playback's
start, or a beat after it all score within 2 points of chance, and none is
trusted. A planted habit ("cut in as the camera settles") is found at 100%
(`tests/test_tutorial.py`).

Gate (`wins`): it must beat the best of rule, middle and chance on unseen
creators, with the bootstrap's low end above zero, 8+ creators and 200+
choices. Once trusted, `select.window` lets it pick which part of the
clip (`place`, among the windows it can read whole), then the cut-out
scorer nudges the end. `VIBECUT_CUTS=0` gives both back to the rule.

**The list** (`data/tutorials.csv`, 2026-11-24): 44 recordings by 43
creators: 32 on YouTube (English, Korean, Japanese) and 12 on Bilibili;
Final Cut, Premiere, DaVinci, CapCut / 剪映, LumaFusion, iMovie, VLLO,
Vegas, Filmora. 2026-11-29: two link their finished vlog (T004, T036,
found on the creator's site or by the description), and T003 is gone (the
video it edits is a how-to, not a vlog); 43 left. Xiaohongshu is missing: its
pages refuse readers and yt-dlp needs a signed-in cookie there. Not
listed: a talking-head edit (not a vlog), the 剪映 app's own account, and
a YouTube copy of a Bilibili recording.

On her Mac (fetches each recording at 480p without sound, the first hour,
reads it, deletes it, then tests and fits; free):

    cd ~/Desktop/VibeCut/repo && caffeinate -i .venv/bin/python -m taste.collect --only tutorials

→ `tutorials/<id>.json`, `model/tutorials.json`, `model/tutorials-report.md`.
`python -m taste.tutorial train` reruns the test; `python -m taste.tutorial
show` draws the replay. Known: many recordings
skim clips rather than play them, or never show the finished vlog, and
those give nothing. The picture is read once a second on the clip's clock,
as in Make, so the scorer can't place a window more finely than its readings.

## A network that keeps learning (2026-12-03, `net.py`, `eye.py`, `review.py`, `nightly.py`)

sarah, 2026-12-03: a model "that actively searches ... and then learns",
by gradient descent, with metrics that improve and can be tuned; "once in a
while it asks me (admin) which videos they scored as high to be actually
good"; and "I don't think our own trained model would be good enough on a
small sample size". So the picture is read by a public image model already
trained on millions of pictures, and only a small judge on top learns from
our pairs. No public model judges an edit (the research thread looked).

**The eye** (`eye.py`): Google's SigLIP 2 (base, patch 16, 224 px,
Apache-2.0, ~375 MB, downloaded once). For each shot of a description, 3
stills from one ffmpeg decode at 4 fps become one vector of 768 numbers,
saved as `taste/eyes/<id>.npz` (float16, the model's name). It never scores
anything. Runs on her Mac while the collector has the video (PyTorch +
transformers, Apple's GPU); numbers only, the video is deleted as before.
`python -m taste.eye check` says whether it can run.

**The judge** (`net.py`, numpy): each shot is ~40 readings (length, join,
movement, face, voice, music, laugh, words, labels...) plus the eye's 32 main
directions (`eye_dims`, PCA on the training shots; NaN + "no picture" when a
video has none), with the change to the next shot. A shared layer reads
every shot (`shot_units`), the video is its mean and max, a second layer
adds the 54 readings of today's model (`video_units`), and a straight path
on those readings keeps today's model inside it. About 3,000 weights at 16
+ 16 without the eye. Trained by Adam on pairs (better over worse, logistic
loss), with dropout, L2 and `seeds` networks averaged. Pairs, each with a
weight in `net-settings.json`:

| Pair | Where from | Weight |
| --- | --- | --- |
| broken | a pro's real cut over a copy the computer broke | 1 |
| likes | a creator's vlog with more likes per view over their other one (≥ 1.15×) | 1 |
| ordinary | a creator's best over their own weakest (collector: verdict `ordinary`) | 1 |
| small | a pro's vlog over a small account's (search: verdict `small`) | 0.5 |
| admin | what she marked Good over what she marked Not good | 3 |
| picks | the version she picked on the cards after Make | 2 |
| made | a pro's cut over one VibeCut made | 1 |

**Rounds**: `python -m taste.net train` tests on creators it never saw
(`folds` creator-grouped folds), against today's linear model on the same
folds, plus damage it was never shown; then trains on everything and saves
`taste/model/<group>-net.json`. Each round is `taste/rounds/<group>-NNN.json`
and a plain-words `<group>-latest.md` with the change since the last round.
Change a knob in `net-settings.json`, train, and the scorecard says whether
it helped. Make doesn't use the network yet: once it beats today's model on
her marks it takes over in `tastepick.py`.

Round one (2026-12-03, no eye yet): level with today's model where today's
is good, a little better on damage it never saw, both still under a coin
toss there.

| | long: network | long: today | shorts: network | shorts: today |
| --- | --- | --- | --- | --- |
| real cut over a broken copy | 91% | 93% | 85% | 85% |
| breakage never shown | 48% | 40% | 45% | 38% |
| better liked of a creator's two (37 / 18 pairs) | 54% | 57% | 72% | 56% |

**Collecting by itself** (`collect.py`): `--search` reads YouTube's search
(a few of `QUERIES` a day, in turn): a channel over 100k followers is a new
creator to learn from, a vlog from one under 5k is a `small` row; nothing
is downloaded to decide. Each creator discovered also gets their weakest
recent vlog listed as `ordinary` (`weakest`: fewest likes per view among
those watched ≥ 0.3 of the middle one); `--only ordinary` lists it for
creators found before. `--eye` reads the eye while a video is downloaded;
`--only eye` catches up on vlogs described before.

**Every night** (`nightly.py`, launchd at 02:30 on her Mac): sync, search,
discover, weaker vlogs, download + measure + describe + eye (new downloads
stop after 5 h), the eye's backlog (40 a night), a training round for both
groups, the review queue. Keeps the Mac awake while it works, never two at
once, a step that fails never loses the others; logs in
`taste/nightly/<date>.log`. `install` / `uninstall` / `status`.

**Her review** (`review.py`, the app's Profile › Teach the taste model,
`#/taste-review`, `/api/taste/review`): after each round, the 8 vlogs it
rates highest per group that she hasn't answered, and the 2 nearest the
line between the pros and the rest (they teach it most). The platform's own
thumbnail and link; Good / Not good / Can't tell (never learnt from). Her
marks are `taste/review/marks.csv`, on her Mac only like the eye's numbers
and the logs (`.gitignore`); the next round learns from them at weight 3 and
says how often it agrees with her on creators it never saw.

Free: the eye, the judge, the collector and the review run on her Mac with
no AI call. `tests/test_taste_net.py`.

## A paid teacher, pilot first (2026-12-07, `teacher.py`)

sarah, 2026-12-07: "Use open ai key pilot first" (her own OpenAI key in
web/.env, not the course key). Before a model labels pairs the judge can't
label itself, it has to pass a question whose answer is known: shown a
stretch of a pro's real vlog (its first 32 shots, `window`) and the same
stretch damaged by one of model.py's breakers, does it pick the real one?
One request a question: for cut A and cut B the AI editor's numbered
contact sheets (a still from the middle of each shot, its length under it;
the damaged cut's stills moved with its shots through `_src`) and the list
of what was measured per shot. Which side is real is drawn at random; the
prompt only asks which is better edited (`SYSTEM`), and the answer is A /
B / can't tell, how sure, what differed, a why of at most 30 words. Only
damage the stills and the list can show is asked about (`KINDS`: order,
lengths, opening, ending, a repeated shot, talk left running, joins); the
stills carry the creator's own words and no sound is sent, so the words
and music breakers are left out. One vlog per creator, long and short in
turn, five damages each, the least used first (`plan`).

On her Mac: each vlog is fetched (480p, a long one's first five minutes),
its stills taken, its questions asked, and the video and stills deleted.
Kept in `taste/teacher/` (not committed): the answers and a ledger of what
each call cost, written before it is sent at its most and after at its
real cost; the cap ($3) is for the whole pilot, earlier runs included, and
a call is made only when its most still fits. It asks "Type yes" in
Terminal first. `report` says how often it picked the real cut, by damage,
group and side. About 3.4¢ a question on gpt-6.1-sol, about $1.70 for the
50. The full run (pairs only a teacher can label) is priced after she has
seen the pilot. `repeat_shot` now carries `_src`, so the eye and the
teacher see the repeated picture. `tests/test_taste_teacher.py`.

    ../repo/.venv/bin/python -m taste.teacher pilot --env ../repo/web/.env
    ../repo/.venv/bin/python -m taste.teacher report

**What the pilot showed** (her run, 2026-12-07): the real cut picked in 37
of 45 (82%), can't tell 0; $0.78 in all, $0.017 a question (half the
estimate). By damage: order 7/8, lengths 7/8, opening 5/10, ending 3/4,
repeat 5/5, talk 3/3, joins 7/7; long 17/20, shorts 20/25. Sure answers
were all right (high 34/34; medium 3 of 9, low 0 of 2). It leaned to the
first cut shown (real as A 21/23, as B 16/22). The network, on damage
kinds it was never shown, scores 51–58%; the teacher was shown none.

### The full run: two real vlogs (`teacher_pairs.py`)

The damaged copies teach the network for free; what it can't learn from
them is which of two *real* edits is better. So the full run shows the
opening stretch of two different vlogs of one kind (`window`, the pilot's
sheets and list) and asks which is better edited, judging only what the
editor did with the footage (`SYSTEM`). Every pair is asked twice, the
two swapped (the lean to A), and becomes a lesson only when both answers
pick the same vlog, both sure (`KEEP_SURE` high; `labels`). Pairs, long
and short in turn, the kinds in turn (`CYCLE`): a pro against a weaker
vlog (the creator's weakest, a small account's; the pro expected, so it
also checks the teacher), two vlogs of one creator, two pros of two; no
vlog in more than `max_uses` pairs. The order is fixed by the seed and
not by how many are asked, so 500 pairs are the first half of 1,000 and a
second run carries on. On her Mac each vlog is fetched once, its stills
taken and the video deleted at once; the stills sit in one temporary
folder while the questions are asked (`WORKERS` 3 at a time) and are
deleted when the run ends, however it ends. Its own answers
(`teacher/pairs.jsonl`) and ledger (`pairs-spend.jsonl`), one cap over
every run of it; the price line is read from what questions really cost.
A rate limit (OpenAI's 429, never charged) is waited out
(`RETRIES`, `WAIT_MIN`–`WAIT_MAX`); an empty budget stops the run.

In the network the lessons are task `teacher` (weight 1): pairs of the
two stretches the teacher saw, each counted as its creator's for the
folds. `python -m taste.net compare teacher` runs the same round twice,
once only tested on the lessons and once learning from them, so whether
they help is read on the other rows, on creators never seen. Priced
2026-12-07 at the pilot's $0.017: 500 pairs (1,000 questions) about $17,
cap $25; 1,000 pairs about $34, cap $45. She asked for something that
spends half as much and picked **Half price** (2026-12-07): the same model
on OpenAI's slower "flex" lane (`--flex`, `service_tier: flex`), half the
price per token, so 500 pairs about $8.50, cap $13. Answers may take
minutes (`oai.FLEX_TIMEOUT_S`), a busy model turns a question away for
free and it is asked again for up to about an hour
(`teacher.FLEX_RETRIES`); each answer keeps the lane it was served on and
is priced by it. Cheaper models (gpt-6.1-terra at half, gpt-6-luna at a
twentieth) were offered as a 20-question test and not taken: nobody has
checked they can judge editing. `tests/test_taste_teacher_pairs.py`.

    ../repo/.venv/bin/python -m taste.teacher pairs --pairs 500 --cap 13 --flex --env ../repo/web/.env
    ../repo/.venv/bin/python -m taste.teacher pairs-report
    ../repo/.venv/bin/python -m taste.net compare teacher
