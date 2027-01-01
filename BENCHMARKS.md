# Benchmarks

## End to end: raw clips -> Make -> export -> the file (`bench/e2e.py`)

    python -m bench.e2e --clips <folder> --format wide|tall|short --look <look> --name <n> --out bench/results [--ui]

`--ui` (since cycle 2) exports through the real app in headless Chromium
(`bench/export_ui.cjs`, Playwright from Node; build `web/frontend/dist`
first with `npx vite build`), so the browser draws the captions and the
file check judges them. Every run also scores the file with the critic
(`bench/critic.py`: the taste model on `taste/describe.from_video` of the
export, against the pros' own descriptions in `taste/descriptions`).

Headless (FastAPI TestClient, no browser). Measured **on the rendered file**:
the app's own file check (`shipcheck`), plus independently with ffmpeg:
length vs timeline, sound vs picture length, integrated loudness and true
peak (ebur128), black / frozen / silent stretches, and whether the chosen
song is in the file (its samples as the mixer places them correlated with
the file's sound per 2 s window, r >= 0.3), cut and scene-change distance
to the song's beat (and half-beat). Hard failures (any one rejects the
file): length off > 0.1 s, A/V length gap > 0.1 s, black inside the video,
true peak > -0.5 dBTP, music heard in < 80% of the video (when on),
repeated footage. Captions drawn by the browser are not in a headless file
and are reported as left out.

### Case: london (31 of sarah's iPhone Live Photo clips, HLG, 2:40 total; one file uploaded twice)

Run in the cloud sandbox (Linux, ffmpeg 6.1, 4 CPUs; no Vision / sound
classifier, no Openverse; the song library downloaded). Results
`bench/results/london-*.json`.

| Run | Before fixes (2026-12-06 first run) | After (same day) |
| --- | --- | --- |
| wide / cozy: made, exported, hard fails | yes, yes, none | yes, yes, none |
| length 54.5 s vs timeline | -0.01 s | -0.005 s |
| loudness / true peak | -14.1 LUFS / -0.7 dBTP | -14.3 LUFS / -1.1 dBTP |
| file check notes (excl. transition fallbacks) | 22 (20 clipping, 1 stray frame) | 0 |
| song in the file | 96% of windows | 89% (last window is the fade) |
| scene changes on the beat | median 143 ms off, 33% within 40 ms | median 0.3 ms, 100% within 40 ms |
| all cuts on the beat (vlog cuts inside scenes on action by design) | median 155 ms | median 17 ms, 55% |
| short / hype | — | 10 s, 10 shots, song in 100%, 3 clipping notes (song master), cuts on half-beats |
| time: index / make / export | 38 / 76 / 161 s | 1 (cached) / 67 / 156 s |

Before any of this, an export on this machine failed outright
(ffmpeg 6), and with only the composed songs reachable a Make had no music.

Cycle 2 (same day, `--ui`, results now in `bench/results/london-*.json`):

| Run | wide / cozy | short / hype |
| --- | --- | --- |
| hard fails | none (a middle run had true peak +0.4 dBFS, fixed) | none |
| length, shots, captions | 55.5 s, 24 shots, title drawn | 16.6 s (was 10 s), 20 shots, title drawn |
| loudness / true peak | -15.8 LUFS / -2.0 dBTP | -14.4 LUFS / -1.5 dBTP |
| song in the file | 82% of windows | 100% |
| scene changes on the beat | median 0.8 ms | half-beat grid, median 1.4 ms |
| file check notes (excl. transition fallbacks) | 3: quieter than its mix, a stray frame at 0:22, one clipping (song master) | 3 clipping (song master) |
| critic (pros min / median / max) | -1.1 (-3.8 / 8.1 / 18.5), above 6% of 54 | -2.4 (-10.8 / 4.4 / 13.6), above 20% of 50 |
| furthest from pros | grammar_kind, grammar_role, order_kind | lengths_on_grid 1.0 vs 0.20, far_joins_effect |
| time: make / export (UI) | 72 / 218 s | 74 / 96 s |

Cycle 3 (2026-12-07, `--ui`, `bench/results/london-*.json` now these runs):

| Run | wide / cozy | short / hype |
| --- | --- | --- |
| hard fails | none | none |
| length, shots | 55.5 s, 24 | 23.8 s, 20 |
| loudness / true peak | -14.4 LUFS / -1.4 dBTP (was -15.8 / -2.0) | -14.2 / -1.8 |
| scene changes on the beat | median 0.8 ms | median 0.3 ms, 6 of 6 within 40 ms |
| shots inside a scene | on the action (vlog) | lengths by stillness: 37% of all cuts within 40 ms of a beat |
| file check notes (excl. transition fallbacks) | 0 (was 3) | 0 (was 3) |
| critic | -1.1, above 6% of pros (unchanged) | -0.84, above 28% (was -2.4, 20%) |
| furthest from pros | grammar_kind, grammar_role, order_kind | far_joins_effect, grammar_kind, joins_effect |

Cycle 4 (2026-12-07, `--ui`, `bench/results/london-*.json` now these runs;
`transitions` in each row lists every blend, fade and fallback with the
footage it lacked, `--plan-only` stops after Make):

| Run | wide / cozy | short / hype |
| --- | --- | --- |
| hard fails | none | none |
| length, shots | 55.5 s, 24 | 23.8 s, 20 |
| loudness / true peak | -14.4 LUFS / -1.6 dBTP | -14.1 / -1.8 |
| scene changes on the beat | as cycle 3 | median 0.3 ms, 6 of 6 within 40 ms |
| picture transitions | 5 swipes drawn, 1 fell back (was 1 drawn, 5 fell back) | 0 swipes (scene changes are cuts), the drop's flash |
| sound carries | 1 L cut turned J, 10 became cuts (was 11) | 1 became a cut |
| music heard | 81.5% of 2 s windows | 100% |
| file check notes | the two fallback notes only | the one fallback note only |
| critic | -3.29, above 2% of pros (was -1.1, 6%) | -1.38, above 22% (was -0.84, 28%) |

The critic fell because its reader now sees the joins: in cycle 3 it read
16 joins in the short's file (the 5 swipes hid their cuts) and now 22; in
the wide it misses 3 of the 5 swipes and merges the shots around them,
which moves grammar_kind / grammar_role / order_kind. The edits themselves
are the same (same shots, lengths and song). Until the reader sees a
swipe, the critic is not a judge of joins (TASKS next 1).

Cycle 5 (2026-12-07): the critic's reader sees swipes (`style._wipes`).
Wide: same file as cycle 4, rescored -3.29 -> **+0.83, above 11% of pros**
(furthest: grammar_kind, grammar_role, order_kind). Short rerun with the
look's swipes back (cycle 4's plain cuts taken back): 23.8 s, -14.2 LUFS /
-1.8 dBTP, 5 swipes drawn, none fell back, scene changes 0.3 ms off the
beat, critic **-0.76, above 28%** (the same edit with plain cuts: -1.38).
File check: one note (a sound carry that became a cut). No hard fails.

Cycle 6 (2026-12-07): the critic also reports the taste network
(`net`). Short (cycle 5 file): old -0.76 (above 28% of pros), network
-2.52 (12%). Wide (cycle 4 file): old +0.83 (11%), network +3.8 (6%).

Cycle 7 (2026-12-07): repeatability. `--plan-only` under three hash
seeds: short `841cc140f475`, wide `1c3d600b0251` every time; two exports
of the short byte-identical (file md5 `0e6a55c5…`). A run's `edit_sig`
names its edit, so a change in a later cycle shows as a new signature.

Cycle 8 (2026-12-07): damaged copies (`python -m bench.negatives`,
results `bench/results/negatives-{short,wide}.json`). File check: 8 of 8
damages reported on both, the clean files no new notes. Critic: short
clean -0.72, no damage lower; wide clean 3.04, black -0.13, repeat 1.05,
stuck 1.12, late cuts 1.89, the four sound damages 3.04 (unchanged).

Cycle 9 (2026-12-07): baselines, same export path (no captions), critic /
network: short Make -0.72 / -2.45, even cut 0.36 / -1.13, other song
-0.55 / -1.95; wide Make 3.04 / 5.01, even cut 6.53 / 5.34, other song
2.67 / 4.38, Make without the teaser 2.64 / 5.54 (music heard 78%: a
hard fail), Make with the scene grammar (`VIBECUT_BEATS=0`) 7.74 / 6.9.
No hard fails otherwise; all at -14 LUFS. `bench/results/baselines.json`.

Cycle 10 (2026-12-07): the beat sheet's order inside a chapter, wide,
critic / network (every row now records `sequence`: each shot's filming
position, scene and hold). Beat sheet as is 3.04 / 5.01; the whole chapter
free for `vlog.flow` 2.93 / 5.2; without the payoff's long hold 3.04 / 5.01
(the same edit: no payoff here was held past its own length); each chapter
in filming order 2.7 / 6.02; opening on its first-filmed moment, steps as
filmed, payoff last 3.22 / 5.48. None beats the even cut (6.53) or the scene
grammar (7.74). The scene grammar's edit is nearly the filming-order one;
what separates them on the critic is `rhythm_alternation` and `continuity`
read on the reader's own shots, which split some Live Photos into 0.2-0.6 s
pieces: the gap sits in a few lengths, not in the order.
`bench/results/beat-order.json`.

Cycle 11 (2026-12-07): the reader's short pieces were not false. One London
clip (78e8baa9, 14.3 s) is already a montage, 20 hard cuts, and Make's 2.9 s
window on it carries six of them. Wide, critic / network, every row one run
at a time (two overlapping runs had written one file and both measured it;
`bench.e2e` now takes a lock): kept, spare seconds shared across a scene's
shots (`vlog._spread`, `fill` in rounds) 3.14 / 5.02 (was 3.04 / 5.01);
windows inside one piece of a montage -2.43 / 1.4 (a 2 s shortfall made a
scene round up a 9 s phrase, held 7 s on one shot), plus half-phrase rounding
0.64 / 3.61, ends only moved off slivers under 0.5 s 1.83 / 4.46,
half-phrase rounding without the montage rule 2.85 / 5.06: none kept. Even
cut 6.04 / 5.63, scene grammar 8.35 / 7.49 (best yet), short -0.72 / -2.45
and its even cut 0.36 / -1.13 (both unchanged). No hard fails.
`bench/results/cycle11.json`.

Cycle 12 (2026-12-07): the short's loss to its own even cut (-0.72 vs 0.36)
sits in the reader's run of short pieces inside the first clip
(`run_then_hold` 1.0 vs the pros' 0.17) and the opening hold (~1.6 s, inside
the pros' middle half 0.85-1.87 s); nothing in Make to change for it.
`python -m bench.compare --clips <folder> --format wide` runs beat sheet,
scene grammar and even cut one after another in a scratch cache and prints
them side by side. On London it gave the cycle 11 numbers again (8.35 /
3.14 / 6.04, network 7.49 / 5.02 / 5.63, no hard fails), so a second shoot
on her Mac is one command. `bench/results/compare-london-wide.json`.

Cycle 13 (2026-12-07): the wide vlog's "grammar" readings were half an
artefact. The file is read here with motion only; the pros were read on her
Mac with faces, sound and story jobs, so `grammar_kind` and `grammar_role`
were read against different grammars on the two sides. `bench/critic.py` now
also reads the pros with only the file's readings (`like_for_like`): the
pros' middle for `grammar_kind` falls 1.78 -> 1.28, `grammar_role` 1.85 ->
0.01 (ours, 0.87, is above it: no gap), and the scene grammar is above 63%
of pros (52% read in full; beat sheet 19%, even cut 44%). The score is the
same; `furthest` now uses the like-for-like pros. What remains is real:
`grammar_kind` 0.59 vs 1.28, with held shots in a row in one scene (2.2,
3.6, 4.0, 6.5 s). Taking the seconds off the second of two held shots
(`vlog.alternate`, VIBECUT_ALTERNATE=1; London's Live Photos are used
whole, so the scene shortens by whole beats) scored lower: 6.85 / network
6.58 vs 8.35 / 7.49, `grammar_kind` 0.54. Off. `bench/results/cycle13.json`.

Not yet measured: other baselines (random cuts), the other case
types of the protocol's section 13.

## Judgement, without rendering: seven questions (`bench/quality.py`, `bench/hard.py`)

`python -m bench.hard --seeds 8` makes five kinds of hard day as readings
(no video, about 0.2 s a Make), runs Make and five simple editors on each,
and reads every cut for story, feeling, variety, pacing, sound, selection
and the fixes an editor would still make; each 0 to 1 with its counts,
never added up. `quality.read(cut, clips, truth)` does the same for any
shoot in the index, against any hand edit of it. Each question has a pair of
cuts it must tell apart (`tests/test_quality.py`).

2026-12-31, tall, before -> after that day's changes (6 to 8 shoots a case):

| hard day | laughs heard whole | speech not cut into | must-have clips |
| --- | --- | --- | --- |
| friends laughing, shaky | 0.00 -> 0.94 | 0.39 -> 0.96 | 1.00 -> 1.00 |
| twenty views of one beach | - | - | 0.90 -> 1.00 |
| a dark evening | 0.25 -> 1.00 | 1.00 -> 1.00 | 0.94 -> 1.00 |
| sentences longer than a shot | - | 0.79 -> 0.96 | 1.00 -> 1.00 |
| one room all afternoon | 0.12 -> 1.00 | 0.69 -> 1.00 | 0.62 -> 1.00 |

The laugh and speech columns measure what `ears.py` aims at, so they say it
does its job, not that people like it. `story` falls with the beat sheet's
reordering inside a chapter; it is a reading, not a fault.

`python -m bench.critic_audit --labels <pairs.jsonl>` sets the critic beside
an outside judge on creators it never saw (labels stay on the Mac).

## Test suite (scripts, `python tests/test_x.py`)

2026-12-07 (cycle 14): `python tests/run_all.py [-j N] [names]` runs every
script in parallel with a time limit; a test that needs what the machine
lacks (swiftc, `say`, Vision, ffmpeg 7's colour readings) is skipped by name
with the reason, only when that thing is really missing, and a known failure
(test_dna) is reported without failing the suite. Here (Linux, ffmpeg 6.1,
8 at a time): **131 passed, 0 failed, 1 known, 11 skipped, 538 s**. The run
found one real fault: importing `export` probed ffmpeg (cycle 1's `ONE`),
so `taste.describe.from_board`, which must run nothing, ran it
(test_taste_describe); `ONE` is now worked out on first use. GitHub runs
the same on every pull request (`.github/workflows/tests.yml`, Ubuntu
24.04, free on a public repository). Cycle 15 adds a frontend job: the 142
`src/*.test.ts` through `npm test` (all pass here, 1 s), then `npm run build`
(`tsc -b` and Vite; clean on a fresh checkout). First GitHub runs: the caption
helper needs macOS, not only swiftc (Ubuntu has swiftc, no AppKit), and
test_songpack waited 10 s for a job a busy runner took longer over (now 60),
and test_tutorial failed one run in four: its made-up screen recording came
out different every run (ffmpeg 6's `gradients` isn't repeatable even with a
seed; KNOWN_ISSUES 24), now a fixed colour wash, the same file every run.

2026-12-06 on Linux: 131 scripts (cycle 2 adds test_picker_floor, test_stop_hour and checks in test_loudness, test_fill_aim, test_remix, test_teaser, test_make); 104 passed on main as cloned (+ the music
branch); after the fixes 117 pass. The 14 that fail here: Mac-only helpers
(`swiftc`, `say`, Vision: test_frontdoor, test_remix, test_voiceover_app,
test_voiceover_record, test_habits, test_techniques), ffmpeg 6 behaviour
(test_export_colour, test_media_joined, test_media_tags controls,
test_adjust's colour readback, test_moods small drift, test_taste_describe),
and test_dna ("the cut, the look and the music are all there", failing on
main before this work).

**Cycle 18 (2026-12-07): the plan beside its file.** Every row's critic now
carries `board_vs_file`: the edit as Make's taste pick and the editor pass
read it (`describe.from_board`) beside the rendered file, like for like
(only the readings both have; words and music left out when the file's
reader can't see them), with the readings that differ most. On London's
scene grammar the plan read 4.43 and the file 8.35 because the plan's
motion was the index's once-a-second reading; read with each clip's
frame-rate motion and own cuts it reads 9.2. Wide, London, cozy:

| run | critic | network | shots | length |
| --- | --- | --- | --- | --- |
| scene grammar | 8.35 | 7.49 | 24 | 57.8 s |
| scene grammar + editor pass | 7.43 | 7.64 | 24 | 56.4 s |
| beat sheet (default) | 3.28 | 4.77 | 24 | 54.6 s |
| beat sheet + editor pass | 2.62 | 1.96 | 25 | 55.2 s |

No hard fails; the only file-check notes are the known fall-backs (1 swipe,
7 sound carries became cuts). The scene grammar made the same edit as
before (edit_sig 24ed53dd2ddb); the beat sheet's taste pick chose another
version with the new reading (3.14 -> 3.28 critic, 5.02 -> 4.77 network).

**Cycle 19 (2026-12-07): the plan read by the file's own reader.** The plan
is drawn at 48x27 as the file shows it (each shot's crop at its aim or its
bars, the blends, swipes and fades) and read with `joins_of` / `_motion`,
as `from_video` reads a file, so Make's taste pick and the editor pass see
the shots the viewer sees. Wide, London, cozy:

| run | critic | network | plan (like for like) | Make |
| --- | --- | --- | --- | --- |
| scene grammar | 9.58 | 8.91 | 8.72 | 92 s |
| + editor pass (6 s budget) | 9.58 | 8.91 | 8.72 | 97 s |
| + editor pass (120 s budget) | 11.15 | 10.04 | 11.05 | 169 s |
| beat sheet (default) | 4.90 | 6.45 | 3.20 | 78 s |
| + editor pass (6 s budget) | 5.02 | 6.74 | 3.79 | 81 s |
| + editor pass (120 s budget) | 7.76 | 7.74 | 7.28 | 191 s |

No hard fails. The taste pick alone gained 1.2 (scene grammar) and 1.6
(beat sheet) over cycle 18. The editor pass, for the first time, raises the
file on both judges, but reading a plan now takes about 1.3 s, so at its
6 s budget it tries about four changes; given time it used 76 and 111 s.
The 120 s rows were run with the budget raised in the process, not by a
switch.

**Cycle 20 (2026-12-07): the editor pass on by default.** The swipe and
dissolve finders remember each window's verdict by its pixels, so a re-read
of an edit changed in one shot takes 0.36 s instead of 1.35 s, with the
same answer (Make without the pass made the same edits and scores as cycle
19). Wide, London, cozy:

| run | critic | network | Make |
| --- | --- | --- | --- |
| scene grammar, pass off | 9.58 | 8.91 | 86 s |
| scene grammar, pass 6 s | 9.58 | 8.91 | 89 s |
| scene grammar, pass 15 s (default) | 10.60 | 9.48 | 93 s |
| beat sheet, pass off | 4.90 | 6.45 | 67 s |
| beat sheet, pass 6 s | 5.82 | 7.02 | 70 s |
| beat sheet, pass 15 s (default) | 6.36 | 7.83 | 84 s |

No hard fails. With 120 s (cycle 19) it went further (11.15 / 7.76).

**Cycle 21 (2026-12-07): the pass on every format, on the beat.** The
pass trimmed by half-beats, so every later scene change left the beat (the
row's `scene_changes_on_beat` 1.0 -> 0.5 on the short, 0.33 on the tall,
0.5 on the wide beat sheet). It now trims by whole beats and refuses any
change that moves a scene change off the beat. London, cozy, pass 15 s:

| run | critic | network | scene changes on beat | Make |
| --- | --- | --- | --- | --- |
| short, off | 1.86 | 4.35 | 100% | 62 s |
| short, on (half-beats) | 3.81 | 4.00 | 50% | 79 s |
| short, on (whole beats) | 4.32 | 4.97 | 100% | 78 s |
| tall, off | 4.14 | 6.04 | 100% | 76 s |
| tall, on (half-beats) | 5.35 | 6.02 | 33% | 87 s |
| tall, on (whole beats) | 5.74 | 6.92 | 100% | 88 s |
| wide scene grammar, off | 9.58 | 8.91 | 100% | 86 s |
| wide scene grammar, on (whole beats) | 12.02 | 10.34 | 100% | 95 s |
| wide beat sheet, off | 4.90 | 6.45 | 100% | 69 s |
| wide beat sheet, on (whole beats) | 6.71 | 7.66 | 100% | 82-87 s |

One hard fail: the wide beat sheet with the pass hears the music in 78.6%
of 2 s windows against the gate's 80% (off: 81.5%); the song is there under
loud street sound (KNOWN_ISSUES 26). The gate now counts only windows where
the music should play (`heard_where_meant`); on London nothing is stepped
out, so the number is the same.

**Cycle 22 (2026-12-07): loud places turned down.** London's clips' own
sound spans 34 dB; a vlog Make now brings loud places down to the edit's
middle + 3 dB (talk untouched, nothing turned up). Pass on (15 s), cozy:

| run | critic | network | music heard | lengths on beat | hard fails |
| --- | --- | --- | --- | --- | --- |
| wide beat sheet, cycle 21 | 6.71 | 7.66 | 78.6% | 0.22 | music gate |
| wide beat sheet, cycle 22 (same edit) | 6.19 | 7.11 | 100% | 0.31 | none |
| wide scene grammar, cycle 21 | 12.02 | 10.34 | 89.3% | 0.10 | none |
| wide scene grammar, cycle 22 | 10.79 | 8.76 | 100% | 0.41 | none |
| tall, cycle 21 | 5.74 | 6.92 | 85.2% | 0.16 | none |
| tall, cycle 22 (same edit) | 4.96 | 6.11 | 96.3% | 0.32 | none |

On the two runs with the same edit only two readings moved: the reader now
finds the beat (`cuts_on_beat` from unread to 0.33-0.42) and with it more
lengths on the grid. The lower score is the judges hearing what was there
(KNOWN_ISSUES 27), not the sound getting worse.

**Cycle 23 (2026-12-07): a teaser off the beat, tried.** The extra lengths
on the grid were the teaser's glimpses (all 1.17 s = two beats at 102.7
BPM). `vlog.loosen_teaser` keeps the teaser whole beats in all and lets the
glimpses quicken (1.53, 1.25, 1.05, 0.84 s). Pass on (15 s), cozy, against
cycle 22:

| run | critic | network | lengths on beat | hard fails |
| --- | --- | --- | --- | --- |
| wide beat sheet, cycle 22 | 6.19 | 7.11 | 0.31 | none |
| wide beat sheet, loosened teaser | 4.83 | 6.52 | 0.25 | none |
| wide beat sheet, pass off, grid teaser | 4.07 | 5.23 | | none |
| wide beat sheet, pass off, loosened teaser | 3.47 | 5.17 | | none |
| wide scene grammar, cycle 22 | 10.79 | 8.76 | 0.41 | none |
| wide scene grammar, loosened teaser | 10.80 | 9.65 | 0.14 | none |
| tall, cycle 22 | 4.96 | 6.11 | 0.32 | none |
| tall, loosened teaser | 0.86 | 3.16 | 0.23 | none |

The grid reading improved everywhere (+0.3 to +1.3 on the critic); the
alternation reading fell more (-1.0 to -2.0: even glimpses add nothing to
the swing between neighbours, quickening ones do), and with the pass on the
pass's own moves diverged (tall: 4 changes kept before, 2 after). A first
try with lengths by stillness swung quick / held / quick and did no better
(beat sheet 5.27, scenes 10.66). Off by default (`VIBECUT_TEASE_LOOSE=1`).

**Cycle 24 (2026-12-07): the critic's grid reading, above chance.** The
pros' tempo is read for 2 of 54 long vlogs, so their lengths were held to
the 0.5 s grid (chance 16%) while ours, once the song was heard (cycle 22),
were held to its 0.29 s half-beat (chance 27%). `lengths_on_grid` is now the
share above chance and both judges were retrained (critic long 93% / 35%,
short 87% / 26%; network round 5 91% / 56%, 85% / 51%; level). The same
files, re-scored:

| file | critic before | critic now | network now |
| --- | --- | --- | --- |
| wide beat sheet, cycle 22 | 6.19 | 6.73 | 7.65 |
| wide beat sheet, loosened teaser | 4.83 | 5.37 | 6.91 |
| wide scene grammar, cycle 22 | 10.79 | 11.33 | 8.37 |
| wide scene grammar, loosened teaser | 10.80 | 11.34 | 9.25 |
| tall, cycle 22 | 4.96 | 5.49 | 7.30 |
| tall, loosened teaser | 0.86 | 1.39 | 4.29 |

From here on, numbers are on the new judges; compare like for like.
A fresh default Make (wide beat sheet, pass on) with the new judges made
the cycle 22 edit again (same moves kept) and read 6.73 / 7.65, music heard
96%, no hard fails. Full suite: 136 passed; `test_bed` failed once while a
benchmark ran beside it and passed alone (timing under load).

**Cycle 25 (2026-12-07): holds read at frame rate.** The critic's biggest
gaps on the cycle 24 wide beat sheet were even lengths (rhythm_spread 0.60
vs the pros' 0.86, -1.26) and few jump cuts (3% vs 19%, -0.82). The holds
followed the index's once-a-second movement; now the frame-rate reading,
ranked onto the same scale (`vlog.read_motion`). Pass on, 15 s, cozy:

| run | cycle 24 critic / network | cycle 25 critic / network | plan read like the file |
| --- | --- | --- | --- |
| wide beat sheet | 6.73 / 7.65 | 7.57 / 8.09 | 7.78 |
| wide scene grammar | 11.33 / 8.37 | 12.48 / 8.53 | 12.39 |
| tall | 5.49 / 7.30 | 6.20 / 7.24 | 6.73 |

Tried beside it, on the wide beat sheet: a longer rest (`REST` 4) and a
wider stillness range (1.7 / 0.35) on the index's reading made the same
file (6.73 / 7.65); filling to the promised length by stillness instead of
evenly made the same file as without it (London's fill uses every second
there is), dropped; a fill cap of 8 s instead of 5 s lost (3.79 / 5.30).
Make 83-89 s (the clips are read before planning now, not after). Full
suite: 137 passed; `test_review` failed once beside the suite and passed
twice alone.

**Cycle 26 (2026-12-07): jump cuts at Make, tried.** Wide beat sheet,
pass on, against cycle 25's 7.57 / 8.09:

| run | jumps read in the file | critic | network |
| --- | --- | --- | --- |
| default (jumps off) | 3% | 7.57 | 8.09 |
| jumps from the rough cut's window, camera under BUSY (1 shot) | 3% (read as a cut) | 7.35 | 7.79 |
| jumps from the whole clip, still camera (2 shots) | 9% | 6.96 | 6.19 |

Off by default (`VIBECUT_JUMP=1`). The default Make made the cycle 25 edit
again (7.57 / 8.09). Make tests pass (test_make, test_vlog, test_beats,
test_teaser, test_tastepick, test_agent).

Also found: cycle 25's default wide beat sheet failed the true-peak gate
(+0.2 dBFS; the cycle 25 report missed it). With the peak guard measuring
again after each turn-down the same edit shipped at -1.4 dBTP and -14.6
LUFS, no hard fails, 7.57 / 8.09 (a first try with a 0.2 dB margin a step
came out at -2.2 dBTP and -16.2 LUFS: too quiet). Full suite: 139 passed.

**Cycle 27 (2026-12-07): where the pros' jump cuts sit, and jump runs.**
From `taste/descriptions` (104 vlogs, 1,838 jump joins; 29% of long
vlogs' joins, 36% of shorts'): 44% have talk on both sides, 56% don't, 28%
neither talk nor a face. Quiet b-roll jumps sit on 0.9 s pieces (median;
other quiet cuts 1.8 s), runs of 2-5 in 79 of 211 runs. Tried on London,
wide beat sheet, pass on (no hard fails in either run):

| run | critic | network |
| --- | --- | --- |
| default (cycle 26) | 7.57 | 8.09 |
| jump runs, 2-4 equal pieces over the whole take (3 takes) | 4.71 | 3.41 |
| jump runs, at most 3, long and short by turns | 4.34 | 4.84 |

Off (`VIBECUT_JUMP=2`). Default path unchanged (test_vlog, test_beats,
test_fine_hold, test_jump_cuts pass).

**Cycle 28 (2026-12-08): hard cases.** `python -m bench.cases --clips
<shoot> --out <dir>` builds five folders from the shoot, each with one thing
wrong; then `bench.e2e` on each. London, wide, cozy, pass on (own cache):

| case | clips | shots | length | hard fails | critic |
| --- | --- | --- | --- | --- | --- |
| corrupt (+ cut-off, empty, text as .mov) | 34 | 24 | 55.8 s | none | 8.06 |
| repeated (+ 5 byte-identical copies) | 36 | 26 | 64.3 s | none, 0 identical files used | 2.50 |
| dark (half the clips 3 stops under) | 31 | 23 | 55.6 s | none | 11.65 |
| few (4 clips) | 4 | 3 | 8.5 s | none | -1.84 |
| slivers (every clip 0.8 s), before | 31 | - | - | Make failed | |
| slivers, after the quick-shot fallback | 31 | 10 | 8.5 s | none | 1.34 |

Loudness -14.0 to -14.7 LUFS, true peak -1.3 to -3.1 dBTP throughout.

**Cycle 29 (2026-12-08): the all-short shoot.** slivers, wide, pass on:
10 shots / 8.5 s (critic 1.34) -> 26 shots / 22.1 s of the 28 s asked
(critic 4.46), -14.1 LUFS, -1.9 dBTP, no hard fails. Its teaser shows 3
glimpses' seconds again (`teaser_seconds_again`, now counted apart from
`same_seconds_twice`: a preview of a later shot, `make.teaser`'s middle
when a clip has no seconds to spare). London's default path is unchanged
(the fallback only runs when the vlog plan is empty; London had no teaser
repeats), so its baselines stand.

**Cycle 30 (2026-12-08): room for sound to carry.** London, wide beat
sheet, pass on: sliding windows earlier (`VIBECUT_TAILS=1`) made the same
edit (70405083cdd7, 7.57 / 8.09); shortening shots for the room
(`VIBECUT_TAIL_TRIM=1`) 5.11 / 6.30, -14.1 LUFS, -1.7 dBTP, no hard
fails. Both off; the default is unchanged.

**Cycle 31 (2026-12-08): the four-clip shoot.** bench/cases few, wide,
pass on. The beat sheet seated 4 but stopped at the quality floor, so a
usable clip (2.2 s) was left out. With no floor on a shoot of 5 moments
or fewer (`select.THIN_SHOTS`): 3 shots / 8.5 s -> 4 / 9.1 s, -14.1 LUFS,
-2.1 dBTP, no hard fails. The critic reads a wide export as a long vlog:
-1.84 / net -1.83 -> -15.05 / -6.60 (three or four joins make its
sequence readings swing: grammar_kind alone is -9.75). Read as what a 9 s
video is, a short (`bench.critic --format short`): -1.83 / -0.74 ->
0.35 / -0.63, better on both. Kept. London has 31 moments, so its path
and baselines are untouched.

**Cycle 32 (2026-12-08): a longer opening on a thin shoot.** Same case.
With every body shot already whole, `vlog.fill` held the hook longer
(`VIBECUT_FILL_HOOK=1`): 3.0 -> 4.85 s, 9.1 -> 10.4 s, no hard fails,
-14.1 LUFS, -2.3 dBTP; read as a short 0.35 / -0.63 -> 0.12 / -1.11,
lower on both judges. Off. (Found on the way: two edits within one second
of the same size left Python's cached bytecode stale, so a probe ran old
code; clear `__pycache__` after a quick toggle.)

**Cycle 33 (2026-12-08): the hard cases as vertical vlogs** (tall, cozy,
pass on; they had only been run wide):

| case | shots | length | LUFS | dBTP | hard fails | critic / net |
| --- | --- | --- | --- | --- | --- | --- |
| corrupt | 24 | 54.3 s | -14.1 | -1.2 | none | 6.60 / 7.91 |
| repeated | 26 | 64.3 s | -14.2 | -1.2 | none, 0 identical files | 4.00 / 5.81 |
| dark, before | 24 | 54.3 s | -16.4 | -2.8 | none | 7.71 / 10.19 |
| dark, after the peak guard fix | 24 | 54.3 s | -14.2 | -1.3 | none | 7.71 / 10.19 |
| few | 4 | 10.9 s | -14.1 | -1.9 | none | -12.63 / -8.49 |
| slivers | 26 | 22.0 s | -14.2 | -1.9 | none, 3 teaser glimpses | -1.05 / -6.25 |

The dark file was 2.3 dB under its mix: the peak guard turned it down
whole after its first dip moved the AAC's ringing (KNOWN_ISSUES 33); now
it dips the new spot. London wide beat sheet after the fix: -14.6 LUFS,
-1.5 dBTP, no hard fails, 6.93 / 7.71; the same first cut as cycle 30,
but the editor pass got 31 tries in its 15 s instead of 57 (the sandbox
is slower since a restart), so it kept 2 changes instead of 3
(KNOWN_ISSUES 34). The guard doesn't touch the edit.

**Cycle 34 (2026-12-08): the editor pass by tries, not seconds.** With
`VIBECUT_AGENT_TRIES=57` the pass stops after 57 changes read, however
long they take. London, wide beat sheet, pass on: the same first cut
(-6.46 on the plan), 57 tries in 24.1 s, the same 3 changes and the same
edit as cycle 30 (70405083cdd7): 7.54 / 8.10 (cycle 30: 7.57 / 8.09; the
file is now -14.2 LUFS, -1.3 dBTP after cycle 33's peak guard, was -14.6),
no hard fails. **From here, benchmark runs with the pass on set
`VIBECUT_AGENT_TRIES=57`**; the baselines stand.

**Cycle 35 (2026-12-08): the other two baselines, by tries.** With
`VIBECUT_AGENT_TRIES=57`: London wide on the scene grammar
(`VIBECUT_BEATS=0`) 12.48 / 8.53 (plan 12.39, Make 114 s) and London tall
6.20 / 7.24 (plan 6.73, Make 112 s), both exactly the earlier numbers, no
hard fails. All three London baselines now reproduce by tries.

**Cycle 36 (2026-12-08): the hard cases as shorts.** `bench.e2e
--format short` on the five hard cases (`VIBECUT_AGENT_TRIES=57`, cache
`/tmp/bench/cache_cases`): no hard fails on any. corrupt and repeated make
the same edit (e622e07ccad4: 20 shots, 19.9 s, critic 4.35, -14.1 LUFS,
-1.9 dBTP; the broken file and the copies are left out); dark 16 shots,
19.8 s, 3.39, -14.1 LUFS; few 5 shots, 5.9 s, -0.29, -14.0 LUFS (four
clips is all there is); slivers 20 shots, 14.7 s, -0.51, -14.2 LUFS, the
file check's two notes are the expected ones (3 swipes and 3 sound carries
fell back to cuts: the slivers have no footage past the cut). Every scene
change on the beat (100% within 40 ms) in all five.

**Cycle 39 (2026-12-08): London after the repeat and declip changes.**
Wide beat sheet with `VIBECUT_AGENT_TRIES=57`: 7.54 / 8.10, -14.2 LUFS,
-1.3 dBTP, no hard fails, the same as cycle 34. Its song isn't a clipped
master, so the cycle 38 mend leaves it alone.

**Cycle 40 (2026-12-08): the hard cases wide, scene grammar.** With
`VIBECUT_BEATS=0` and `VIBECUT_AGENT_TRIES=57` (cache `cache_cases`):
corrupt 24 shots, critic 12.48; dark 19 shots, 6.45; few 4 shots, -22.72
(four clips is all there is); slivers 26 shots, -2.91; each -14.0 to
-14.2 LUFS, peaks <= -1.1 dBTP, no hard fails. repeated failed: a byte copy
sat beside its original (KNOWN_ISSUES 35). After the fix it makes the
corrupt case's edit (24 shots, 12.48, -14.2 LUFS, no hard fails).

**Cycle 41 (2026-12-08): the hard cases tall, scene grammar.** No hard
fails. corrupt and repeated make the same edit (23 shots, critic 11.74;
the broken file and the copies left out, cycle 40's fix holding in tall
too); dark 19 shots, 2.57; few 4 shots, -23.68; slivers 26 shots, -1.22.
All -14.0 to -14.1 LUFS, peaks <= -1.3 dBTP. The hard cases are now clean
in every format and both grammars.

**Cycle 42 (2026-12-08): the London short, by tries.** With
`VIBECUT_AGENT_TRIES=57`: 20 shots, 19.9 s, critic 4.35 / network 5.07
(cycle 21's by-time run: 4.32 / 4.97), -14.1 LUFS, -1.9 dBTP, every scene
change on the beat, ship check clean, no hard fails. It is edit
e622e07ccad4, the same as the corrupt and repeated cases' shorts (cycle
36), which are London with a broken file and copies added: those are left
out, so the edit is unchanged. Baselines by tries: wide beat sheet 7.54 /
8.10, wide scenes 12.48 / 8.53, tall 6.20 / 7.24, short 4.35 / 5.07.

**Cycle 43 (2026-12-08): London after the byte-copy rule.** London holds
two identical uploads; since cycle 40 one is left out of the rough cut.
Wide with the scene grammar (b8955746505a) 12.48 / 8.53 and tall
(f7e9f7da8e5d) 6.20 / 7.24, exactly the earlier baselines, -14.2 LUFS, no
hard fails: the two never both reached an edit before either. With cycle 39
(wide beat sheet) and 42 (short), every London baseline holds after cycles
37-40.

## Today's pipeline against a corrected one (`bench/baseline.py`, 2027-01-01)

    python -m bench.baseline run --tree <checkout of main> --clips <folder> --plan plan.json --name before --out <dir>
    python -m bench.baseline run --clips <folder> --plan plan.json --name after --out <dir>
    python -m bench.baseline compare <dir>/before.json <dir>/after.json
    python -m bench.baseline fields --clips <folder> --plan plan.json --name fields --out <dir>

The same clips and the same AI plan through two checkouts, each step's
changes read off the edit before and after it, never off what the step
says. No paid call is possible: the plan is replayed from a file (`plan`
makes one from a video already planned by AI) and every other request
raises. `fields` changes one thing the planner said at a time and lists
what the export is given that moved. Plans and results hold the creator's
file names and lines: keep them out of the repository.

First use, 24 real clips, a real plan of 21 shots / 36.1 s, run on Linux
(as the hosted copy): main delivers 8 shots / 13.6 s, 13 taken by the
"same picture" check; the branch delivers 21 / 36.1 s, none taken.
