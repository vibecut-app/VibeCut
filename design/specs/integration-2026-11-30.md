# Integration, 2026-11-30: one branch, what is in it, what it changed

Branch `claude/integration-story-director`, pushed on 2026-12-01 as a pull
request against `main` (not merged; merging is the owner's to do). It collects the work of the sessions that built the Story
Director brief in parallel, fixes what failed, and tightens the three places
where the pieces met badly: locks, voice, and what happens to sound when the
picture changes length.

## 1. Merge history

All on top of `origin/main` at `c801d9a` (#62). Local `main` is 24 commits
behind `origin/main` and was not touched.

| Commit | What |
| --- | --- |
| `9872e3c` | merge of `claude/competent-cohen-b5ffb4` (the Director, voiceover strips, the music pipe, the spec) into the time-range branch; 14 hunks, both voiceovers kept |
| `cac3cbb`, `aca3d55` | a stretch of time (plan item 2) |
| `f403019` | three lines matched to the sibling resolution `12f2924`, so the branches agree |
| `b898aaf` | merge of `claude/optimistic-elgamal-e92777` at `d64fc59`: Your style (plan item 3), the Director with AI, the review pass. 2 conflicts (an import line, the spec) |
| `bb8975d` | merge of `claude/lucid-chaplygin-c76e13` at `77727b4`: scenes and the lock (plan item 4). 6 files; in `api_make` the style's dress and the locked scenes' carry now run in that order |
| `0bf1fc5` | merge of `claude/competent-cohen-b5ffb4` at `e2fc3f1`: Match my clips. 3 files; a shot's Brightness / Contrast / Saturation (`tone.py`) and its match to its scene (`match.py`, entry field `tone`) are two things and both render |
| `80ce822` … `9bf049f` | the fixes and changes of sections 3 to 8 |
| `3c95d72` | merge of `origin/main` at `d59b57c` (2026-12-01), for the pull request: see below |

**Main, merged in on 2026-12-01.** While this branch was put together,
`main` took #63 to #70: the studio and its Story workspace (which replaced
the Director's dialog), a mood per part, versions of a video, the check of
the rendered file, templates, the story plan, quieter caption fonts. So the
work listed as "not in it" when this file was first written (Versions, the
rendered-file check, the later commits of `competent-cohen` and
`optimistic-elgamal`) is in now, through `main`. 22 conflict hunks in 8
files. Where the two met and something had to be decided:

- **A mood and a lock.** `main` let a part's mood land on a locked scene
  ("a lock holds the cut, not the colour"), written before the lock was
  widened here. A lock now holds a part's and a shot's mood with the rest
  of its colour (`board.ENTRY_PARTS`, `_lock_sig`); the whole video's mood
  is one per video (`board.WHOLE`), so an AI's turn may not change it while
  a scene holds its colour, and her own hand may. `tests/test_review.py`
  checks both sides: a "make this part warmer" note is refused on a scene
  locked whole and lands on one narrowed to its shots and words.
- **The lost frame, fixed twice.** `main` fixed it by starting a segment's
  time at its first frame and seeking 0.5 ms early (`SEEK_BACK`); this
  branch by writing the seek time rounded down. Kept: `main`'s time start
  and this branch's `_seek`. With both, a late seek costs a frame of
  picture, not of length, so `tests/test_export_frames.py`'s control now
  looks at which source frame a segment opens on (56 against 57).
- **The Make landing** keeps this branch's order: scene names, the style,
  locked scenes carried in, then the style's ops on the shots still there.
- **The spec's section numbers** are `main`'s: 5c the storyboard, 5d a
  stretch of time; 5e is this integration.

**Main again, the same afternoon** (`72356d5`: #71 one colour description
for an export, #73 how a reel is cut). #71 is the same fix this branch had
made for itself (`export.colour_of`, `Job.colour`), done more thoroughly
on `main`: every shot converted to BT.709 SDR, an HDR shot tone-mapped, an
untagged clip read as the browser reads it, measured in Chromium. Kept:
`main`'s, whole. This branch's own colour code is gone from `export.py`;
`media.load`'s `-reinit_filter 0` was the same line on both sides.
`tests/test_restyle.py` keeps this branch's stricter length check (the
file's own frame count and `media.load`'s, both against the timeline, no
tolerance) and its "one description, first frame to last" check, now
against `main`'s export; `tests/test_export_colour.py` (main's) checks the
colours themselves.

Looked at in the app after the first of these merges (the built frontend on a scratch
cache, synthetic clips, no key): Home, a video opened into the studio's
Edit workspace, a stretch marked with I and O and set to 2× (one turn, the
note that everything after starts earlier, Undo back to 28 s), the Scenes
cards, the Adjust tab with Colour, Mood and Match; no console errors. A
mood on a scene locked whole asked first and changed nothing, and landed
once the lock was narrowed to its shots and words (sent to `/api/ops` from
the page, not clicked). The fuller walk-through of section 10 was on the
branch before `main` came in and was not repeated. Not tried: a version's
"bring a scene across" onto a locked scene (the board refuses it like any
op that would change a locked scene; no test names it).

## 2. The canonical project state

There is one state and one way to change it.

- **The turn log is the project.** `board.Session.turns`: each turn is a list
  of ops (`board.OPS`), applied in order by `board.apply`. The board is only
  ever the replay of the log. Undo of any turn is replay without it
  (`/api/turns/{id}/toggle`). An op that can't apply is skipped and said.
- **The board** (`Session.board`) holds: `beats` (scenes; each a title and
  its shots as `{id, start, end}` in source seconds plus the shot fixes
  `board.SHOT_FX` and `tone`), `overlays`, `graphics`, `sound` (`off`,
  `strips`, `voice`), `music`, `joins`, `picture_joins`, `look`,
  `overlay_style`, `style` (a borrowed style), `locked` and `lock_parts`.
- **Time** is derived, never stored: `timeline.layout(board)` gives each
  entry its seconds in the edit (`seq_start`, `seq_end`; a shot lasts its
  source seconds over its speed).
- **The version** is `session.version` (`app._version`): the turn ids and
  which are undone, hashed. Anything computed about "the edit as it is"
  carries it and is refused when the edit has moved on (a stretch of time,
  a preview).
- **Saved with the project** (`projects.py`): the log, the clips, the brief,
  the cut overrides, exports, events, and the Director's talk
  (`project.director`), the review pass, the versions' data when that branch
  lands. **Outside the project**, per creator: defaults, habits, caption
  memory, recipes, vibes, My resources, Your style (`$VIBECUT_CACHE`).
- **Three kinds of turn**: `chat` and `check` are an AI's; `direct` is the
  creator's hand or the app acting on her standing choices. The lock treats
  them differently (section 5).

Two things are still represented twice (section 9): her voice on the board,
and the word "tone".

## 3. Test failures: what each really was

| Test | Symptom | Root cause | Fixed in |
| --- | --- | --- | --- |
| `test_restyle` | "360 vs 479 frames" | The file was 360 frames. Each shot segment kept its own file's colour tags and the join is a stream copy, so the stream changed description at a cut; ffmpeg restarts its filters at such a frame and `media.load`'s `fps=…:start_time=0` filled in again from zero. | the reader (`cutgrammar/media.py`: `-reinit_filter 0`; `tests/test_media_tags.py`), and the export (`export.colour_of`: one colour description per file). The check now compares both exports with the timeline's frame count, `LENGTH_TOL = 0`. |
| (found in the app) | an edit of 359 frames exported as 358 | A shot that leads into a blend is read from `in point − lead-in`; written to four decimals the nearest way, 1.86666… became 1.8667, after its frame. ffmpeg started one frame late and the capped segment lost its last frame. | `export._seek` rounds down (`tests/test_export_frames.py`: the same shot both ways, 64 vs 63 frames). Tolerance: 0 frames. |
| `test_story` | "the look lands as its own turn: ['check', 'direct']" | The expectation was out of date. "The look" is the AI's look at its own cut (a `check` turn); the test said it must be last. Since the vlog grammar (2026-10-19, a user decision) a tall or wide Make adds "Smoother cuts" after it. The two came from parallel branches merged on 2026-10-23. | the test: it now anchors on the Make turn, requires the check right after it with its sheets and no ops, and allows only "Smoother cuts" after. |
| `test_director` | fails some runs: "undo takes her voice out and leaves the video", once "one scene per stop" | Two things. (1) The fixture's clips came from unseeded random sources (`life`, `gradients`, `cellauto`, the noise bed), so which scene measured as the strongest and which as seen-once swapped between runs. (2) The test tapped the chip `highlight` on whichever question it had; a "seen only once" question offers `special` instead. Before the Director's AI commit an unknown chip was read as no tap and the highlight was silently lost; since then it is refused (correctly) and the test crashed. Undo, `add_voice` and `add_audio` were not at fault: the voice turn undid cleanly in every failing run. | the test: seeded sources, the chip the question offers, and a new check that a chip it doesn't offer is refused. 8 of 8 runs identical. |
| (found on the way) | a Make could say "done" before its turn was on the edit | `job.stage = "done"` was set before `on_done` took the lock and added the turn; the app reads the session the moment it hears "done". | `make.Job.landed`: `public()` says `landing` until the turn is on (`test_make`). |

## 4. Her voice: one description, three ways in

Inspected: the two implementations are different workflows, not duplicates.

| Way in | Op and where it lives | File |
| --- | --- | --- |
| **Recorded** over the finished video (Record button, `mic.py`, main #58) | `add_voice` → `sound.voice[]` | `$VIBECUT_CACHE/voice/<id>.wav` |
| **Brought** (a recording or subtitles that lead the cut, `voiceover.py`) | `add_audio` → `sound.strips[]`, `role: voice`, `source: upload` | where she dropped it |
| **Held to record**, take by take, over the picture | same, `source: take` | project `voiceover/take-…` |
| **Said to the Director** and approved | same, `source: talk` | project `narration/talk-<fact>.wav` |

What is now the same for all of them (`web/backend/narration.py`,
`tests/test_narration.py`):

- **One record** per voice, `narration.assets(board)` (also
  `session.narration`): id, kind, file, `src` (the seconds of the file it
  plays), `at` / `end` / `dur` (place in the edit), `scene` (the part under
  where it starts), gain, mute, fades. Everything in it is on the video, so
  approved.
- **One way to change any of them**: `edit_audio` / `drop_audio` by that id;
  Undo and Redo like any turn.
- **Private apart from approved.** What she says to the Director lives in
  the project's `director/` folder (`narration.private(state)`). Approving
  alone puts nothing on the video. When an approved answer is placed, the
  recording is copied to `narration/` and the board names only the copy.
  Forgetting an answer deletes the private recording, and the copy too
  unless the video is still playing it, in which case the reply says so.
- **Compatibility.** No op was removed or renamed and no stored shape
  changed. A strip saved before `source` existed is told by where its file
  lives.

Not unified, on purpose: the board still keeps two lists, and the mixer still
has two rules for music under a voice (section 9).

## 5. Locks

A lock used to hold a scene's shots, order, trims, name and words. An
every-shot effect, a colour match, a new caption style or a song change went
through it. Now (`board.py`, `tests/test_scene_lock.py`):

- **Parts** (`LOCK_PARTS`): its shots and cuts (`cuts`), her voice over it
  (`voice`), its sound (`sound`), its colour (`colour`), its words (`type`),
  its graphics (`art`), its effects and transitions (`motion`). Sound and
  voice are held by where they sit in the scene, so a scene that moves keeps
  what is over it.
- **Default: all of it.** `lock_scene {keep: [...]}` narrows a lock; the
  card shows "Locked: all of it" / "Locked: shots and words only" and one
  click switches. `["cuts", "type"]` is the lock as it was before.
- **Inside a locked scene nothing changes without her yes**, whoever asks:
  the op is refused, the turn says once which scene and which part.
  `over_lock` on an op is her yes; `/api/ops` asks first, as before.
- **What is one per video** (the look, the caption style, a borrowed style,
  one transition for every cut, the music) can't leave a scene out. An AI's
  turn may not change it while a locked scene holds that part. Her own hand
  may (picking a song is her saying so for the whole video), and so may a
  new Make, whose reply names what it kept.
- **A stretch of time** that would change a locked scene is refused before
  anything is cut (`/api/range` 409; the chat's reply is the lock, not the
  model's claim). In the app the sentence shows beside the control with
  "Change it anyway".
- **Regeneration**: `scenes.carry` was already putting locked scenes back
  into a new Make with their words, graphics, joins, sound and voice; the
  wider lock agrees with it (its tests pass unchanged).
- **Automatic refinement**: the AI's self-check, Smoother cuts, the Length
  slider, the repeat check and the beat snap were already planning around
  locks; they still do.

## 6. What moves when the picture changes length

| Layer | Behaviour |
| --- | --- |
| Captions, titles, graphics | hang off a shot or a scene: they move with it |
| A sound strip taken off a shot; her recorded voice; a voice strip | sit at a place in the edit and **stay there** (decision of 2026-10-14, "unlinked, like CapCut") |
| The music, its ducks and transition sounds | stay; the music is never moved |
| A locked scene | what is in it is held; where it sits may change, unless that would slide it out from under her voice or a sound strip, which the lock refuses |

Nothing is left to be found by ear: every turn that leaves a voice, a strip
or the music over a different picture says so in its own lines
(`board.left_behind`: "Your voice stayed where it was, so the picture under
it is different now"; "The music stayed where it was, so cuts after the
change may no longer land on its beat"). A time-range turn adds how far
everything after it moved.

The other behaviour exists and is tested but is **off by default**: an op
that carries `ripple: true` moves every strip and voice with the shot it
started over (`board.ride`), as far into that shot as it was, through a
speed change too. Turning it on by default would reverse the 2026-10-14
decision, so it is left to the owner (section 9).

## 7. Time-range editing against a real model

Not done. It was tried once, on 2026-11-30, after the cost was stated and a
yes was given in the session: the `OPENAI_API_KEY` in this shell has no
credit left ("You have no credits remaining"), so OpenAI answered none of the
eight messages and $0.00 was spent. There is no Anthropic key on this Mac.
The script now stops at the first such refusal and reports the cases as not
run, not as failed. So the state is unchanged: no model has answered a
stretch. What exists:

- `design/eval/time_range_live.py`. A dry run by default (prints the eight
  messages and their price, sends nothing). `--stand-in` runs the harness
  with played replies (9 of 9 as expected). `--spend --cap 0.50` asks the
  real model through the real chat path and writes a JSON record.
- Expected cost of one full run: **$0.13 to $0.28 on the course key**
  (`gpt-6.1-sol`), $0.32 to $0.70 on Claude Opus 5.
- It covers: the schema being accepted, a stretch inside one shot, a partial
  cut, three shots, across two scenes, sound, a caption, the no-stretch
  control, a locked scene, the stale version, Undo and Redo.

Everything said about time-range and the model elsewhere in this repo rests
on stand-in replies.

## 8. Live Director readiness

Nothing of a live mode was built. What a live assistant would need, and
whether the one editing engine already offers it:

| Need | Today | Gap |
| --- | --- | --- |
| Project version | `session.version`; refused when stale by `/api/chat` (range), `/api/range`, `/api/ops/preview` | `/api/ops` itself doesn't take a version |
| What is at a time; active scene and clip | `POST /api/moment` (shot, clip seconds, neighbours, words, frame); `GET /api/range?a=&b=` (new: pieces, scenes, words, graphics, sound, voice, locks) | none |
| Time-range mapping | `timeline.under`, `/api/range` | none |
| Selected creative layers | `session.narration`, `overlays`, `graphics`, `storyboard`, lock parts | what is selected in the UI lives in the browser only |
| Current playback time and state | the browser's `transport` / `phStore`; the review pass sends the time a note began (`/api/review/note`, `t0`) | the server never knows the playhead unless a request brings it |
| Recent playback history | not kept anywhere | to build: a small ring of (time, played / paused / scrubbed) in the browser, sent with a live request |
| Queued editing operations | the review pass queues notes and applies them later (`review.py`); a chat answer is one at a time with Stop | no general queue of ops |
| Non-destructive preview | `POST /api/ops/preview` (new: lines, skipped, locks in the way, nothing logged); `/api/moment/chat` previews a chat answer; `board.applied` | no rendered preview of a trial board (the player plays the real board only) |
| Undo and redo | `/api/turns/{id}/toggle`, any turn | none |
| Scene protection | locks, enforced in `board.apply` for every caller; `scenes.in_the_way` | none |
| One engine | everything above writes through `Session.add` and reads the same board | keep it that way: a live mode gets tools, not a state |

So the editing side is ready to be driven; the missing pieces are on the
playback side (the server learning the playhead and a short history) and a
way to watch a trial board before it is applied.

## 9. What is left

Decisions that are the owner's:

1. **Should sound and voice move with the picture by default?** The
   mechanism is there (`ripple`). Today they stay and the turn says so.
2. **One rule for music under her voice.** A recorded take ducks the music
   only where she is speaking, to 0.3; a voice strip ducks it for its whole
   length, to 0.35. Two people decided these on two branches.
3. **Spending on the live check** (section 7).

Known limits:

- The board still keeps her voice in two lists; `narration.assets` reads
  them as one, nothing writes them as one.
- "tone" names two things: `tone.py` is the Adjust sliders, the entry field
  `tone` is Match my clips' transfer.
- A locked scene does not stop an edit before it from moving it against the
  music. The turn says the music stayed.
- The profile's own turn after a Make and a style's dress are `direct`
  turns, so they may change what is one per video over a locked scene.
- A whole-video change by her own hand through a dedicated control (the
  song list, the look chip) lands without the "Change it anyway" question
  that `/api/ops` asks for a change inside a locked scene.
- The export's colour handling was not judged on real HDR footage; a shot
  across the HDR line is labelled, not converted, and the export says how
  many.
- The older scratch project used in the walk-through has captions anchored
  to the shot before the one they belong to (made before `b126dbc` fixed
  that), so they moved oddly when its scenes were reordered. Not a bug in
  the current code; not re-checked on a fresh Make.

## 10. Browser validation

In the integrated app on a scratch cache (`/tmp/vctr`), no AI key loaded.

Done with real clicks and key presses: opening a video and the editor; I and
O marks and the band; Escape; a plain ruler click leaving key marks alone;
the Scenes view; lock, narrow, widen, unlock; Speed on a stretch inside a
locked scene refused beside the control, then "Change it anyway"; Undo and
Redo from the top bar; the Director's summary → the two picks → Make my
video (a wide vlog with a teaser, scenes named from the talk, 28 s) → the
Watch screen playing; Export from the dialog.

Done by script inside the page (the tool can't do these by hand): the
Shift-drag (pointer events with Shift set), dragging a scene card (drag
events), Split and Join (their buttons clicked from script), Play.

Measured outside the browser: the exported file's frames against the
timeline (358 of 359 before the fix, 359 of 359 after).

Not validated: voiceover recording (the microphone is blocked in the pane;
`test_mic` covers the server side with a made-up take), a time-range
sentence answered by a model (no spending), anything on a phone, anything on
real footage.

Screenshots: `design/eval/2026-11-30-integration-*.jpg`,
`2026-11-30-time-range-*.jpg`.

## 11. Commands

    # the app, on a scratch cache, no AI
    cd web/frontend && npx vite build && cd ../..
    VIBECUT_CACHE=/tmp/vc/cache VIBECUT_EXPORTS=/tmp/vc/out VIBECUT_BED=0 VIBECUT_PORT=8793 \
      OPENAI_API_KEY= ANTHROPIC_API_KEY= .venv/bin/python -m web.backend      # http://127.0.0.1:8793

    # one test, every test
    .venv/bin/python tests/test_time_range.py
    for t in tests/test_*.py; do echo "$t :: $(VIBECUT_BED=0 .venv/bin/python $t 2>&1 | tail -1)"; done
    cd web/frontend && npm test && npx tsc -b

    # the live-model check (dry run; --spend needs the owner's yes)
    .venv/bin/python design/eval/time_range_live.py
    .venv/bin/python design/eval/time_range_live.py --stand-in

## 12. Test report

Every script in `tests/` run one after another on a frozen copy of the
branch (`python tests/test_x.py`, last line recorded), three times:

| When | Commit | Scripts | Pass | Not passing |
| --- | --- | --- | --- | --- |
| after the three merges, before any fix | `0bf1fc5` | 110 | 107 | `test_director` (crash, `KeyError: 'facts'`), `test_restyle` (360 vs 479 frames), `test_story` (the look's turn) |
| after the test fixes, voice, locks, ripple | `9db487a` | 112 | 112 | none |
| final code | `9bf049f` | 114 | 113 | `test_songpack`, one check ("nothing online fits: the pack's song lands instead") |
| with `main` merged in (#63–#70), 2026-12-01 | `3c95d72` | 127 | 125 | `test_recent` (an HLG clip's card picture), `test_tutorial` (two checks on a kept range) |
| with `main` merged in again (#71, #73): what the pull request holds | `424baa4` | 130 | 128 | the same two |

The two December rows were run four scripts at a time in the worktree,
with no API keys in the environment. `test_recent` and `test_tutorial` fail
the same way on `main` alone (`72356d5`) on this machine, so they came with
`main` and were not looked into here. Frontend on the merged code:
`npm test` 142 of 142, `tsc -b` clean.

About the `9bf049f` row: `test_songpack` waits 10 s for a background job, and
that run shared the machine with other test runs started by hand. It passed
in the two full runs before it and passes alone on the final code (2 of 2).
Nothing in it was changed. It is a timing limit in the test, not looked into
further.

Repeated on the final code: `test_director` 5 of 5 (and 8 of 8 right after
its fix, all asking the same questions), `test_restyle` 3 of 3, `test_story`
3 of 3. Frontend: `npm test` 129 of 129, `tsc -b` clean, `oxlint` warnings
only (none new in kind).

New test files: `test_time_range`, `test_narration`, `test_live_tools`,
`test_media_tags`, `test_export_frames`. Extended: `test_scene_lock`,
`test_director`, `test_story`, `test_restyle`, `test_make`.

Not covered by any test: a real model's answer to anything; real footage;
real HDR footage through the export; the microphone in a browser; a phone.
