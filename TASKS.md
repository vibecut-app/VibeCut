# Tasks (prioritised backlog)

Ordered by the protocol's section 15. Done items keep one line with the
date; details live in `DECISIONS.md` / `BENCHMARKS.md`.

## Done
1. 2026-12-06 Why the music bank failed: songs shorter than the video were
   never picked (`remix.rank_from` required video + 12 s), so the composed
   pack (~20 s songs) could never cover a vlog and an offline Make was
   silent; `make.music` had no fallback when nothing fitted. Fixed: a song
   with a steady beat is carried on by repeating a stretch on its bar lines
   (`audiomix.extend`), `make.music` falls back to the pack, the 127-song
   library is merged in. `tests/test_music_cover.py`.
2. 2026-12-06 Every export failed on ffmpeg 6 (Linux servers): the
   `format` filter's colour options are ffmpeg 7+. Fixed with a `scale`
   conversion where they're missing (`export._one`, `stable._colour`).
3. 2026-12-06 End-to-end benchmark on real footage (`bench/e2e.py`).
4. 2026-12-06 Crackle: the mix was hard-clipped before levelling
   (`audiomix.safe_peak`), and songs mastered into clipping are measured at
   ingestion (`music.clipped_rate`, FEATURE_VERSION 4) and rank last.
5. 2026-12-06 Scene changes off the beat on short clips (hook and scenes
   rounded to whole beats when the footage can't stretch; the song's
   in-point no longer clamped to 0).

6. 2026-12-06 (cycle 2) Short came out 10 s: the picker's score floor and
   look-alike lines were set for Vision's embeddings, so on a colour
   histogram (no Vision) most shots read as repeats and as weak.
   `select.floor_of` (floor = min(prior, the shoot's 25th percentile)),
   `select.same_line` (histograms need 0.95 to count as the same).
   Now 16.6 s, 20 shots, music 100%. `tests/test_picker_floor.py`.
7. 2026-12-06 (cycle 2) Captions in the benchmark's exports: `--ui` drives
   the real app's Export in headless Chromium (`bench/export_ui.cjs`), so
   the browser draws the captions as for her.
8. 2026-12-06 (cycle 2) File critic: `bench/critic.py` scores the rendered
   file with the taste model against the pros' own descriptions and names
   the readings furthest from them.
9. 2026-12-06 (cycle 2) 4:3 clips in a 9:16 short left 25% bars
   (`make.bars_share`, FILL_BARS); a caption "night time" over three weeks
   (`make.stop_hour`); a title flashed for 1.1 s (held for its reading time
   + READ_PAD); the exported AAC peaking past full scale
   (`audiomix.ship_peak` measures the file and re-encodes the sound lower);
   the file check's false "flash of black" on a dark shot (DARK_FILMED) and
   its "past full scale" reading the safety-scaled mix (reads the raw mix).

10. 2026-12-07 (cycle 3) A short's cuts were a metronome (critic: 100% of
   lengths on the half-beat grid vs pros' 20%): `make.loosen` puts the hook
   and every scene change on the beat (counted from the drop) and lets the
   shots inside take lengths by how still they are. Critic -2.4 -> -0.84.
   `tests/test_loosen.py`. A copied reel keeps the grid.
11. 2026-12-07 (cycle 3) Loudness: our own level (`audiomix.level_buf`:
   measure, one gain, a lookahead limiter with hold), replacing ffmpeg's
   one-pass loudnorm. Both benchmarks -14.2 / -14.4 LUFS, -1.8 / -1.4 dBTP.
12. 2026-12-07 (cycle 3) The file check's false notes: a whip pan's last
   frames called "a stray frame" (`rendered.cut_side`), and rounded bass
   crests of a loud mix called "cut off flat" (`rendered._plateaus`,
   FLAT_HIGH / FLAT_SPAN). `tests/test_cut_side.py`, `tests/test_flat_tops.py`.

13. 2026-12-07 (cycle 4) Transitions that came out as plain cuts: phone
   clips (Live Photos, 3 s) are used to their last frame, so a blend centred
   on the cut found no footage: 5 of 6 of the wide's scene-change swipes
   fell back. A blend now leans to the side that has footage
   (`export._handles`; the run joins on either handle). Wide: 1 of 6 falls
   back (3 frames short). `tests/test_transitions.py`, `test_restyle.py`.
14. 2026-12-07 (cycle 4, taken back in cycle 5) A short changed scene on a
   plain cut (`make.short_scene_cuts`). The reading behind it was wrong: the
   critic's "effects" were the drop's flash, the swipes were never seen.
   With the reader fixed (17) the same edit scored -0.76 with its swipes and
   -1.38 without, so the look's swipes are back.
15. 2026-12-07 (cycle 4) Sound across the cut: an L cut with no footage past
   it turns into a J cut when the next shot has footage before its in point
   and isn't more than 6 dB louder (`audiomix.plan`, `SWAP_LOUDER_DB`);
   else a cut, said. `tests/test_audiomix.py`.
16. 2026-12-07 (cycle 4) A file 1.3 dB quiet: one burst of wind noise rang
   1.7 dB over in AAC and `ship_peak` turned the whole file down. It now
   dips only the 50 ms windows that overshoot (`_overshoot`), whole
   turn-down kept as the backstop. Wide back to -14.4 LUFS.
   `tests/test_loudness.py`. Also: a lone level crest is no longer called
   "cut off flat" (`rendered.FLAT_NEAR_S`), and test_loudness's bass check,
   committed failing in cycle 3, now asserts only what its fixture shows.
17. 2026-12-07 (cycle 5) The critic's reader didn't see a swipe
   (`style._wipes`: the first picture slid out, the second in, the split
   travelling one way across). On the wide export all 5 swipes found at
   their cuts, no new joins; the cycle-3 short with swipes now reads the
   same join times as the cycle-4 one without. Read as a cut, as
   `describe.from_board` reads one. `tests/test_wipes.py`.
18. 2026-12-07 (cycle 6) The taste network (branch
   `claude/vlog-taste-model-i4z3mi`, merged here) and its honest test.
   Its "damage it was never shown" test split opposite damages (words up /
   words down, music off / on, a held opening cut / held longer) across the
   groups, so each held-out half had been taught backwards: 48% / 40%.
   Opposites are now held out together (`net.DAMAGE_FAMILIES`,
   `tests/test_damage_groups.py`). Round 2 on unseen creators: long vlogs,
   network 91% / old scorer 93% on known damage, 58% / 53% on new damage;
   shorts 85% / 85%, 51% / 51%. Round 3 (`typical`: each reading's distance
   from the pros' middle as more inputs) didn't help (53% / 52%), off;
   round 4 = round 2. The critic reports both (`bench/critic.py` `net`).
19. 2026-12-07 (cycle 7) Is Make repeatable? Yes. `bench.e2e --plan-only`
   (fixed: its new `edit_sig` row crashed on a shadowed import, which is
   why the first seeded runs wrote nothing) gave the same edit under
   PYTHONHASHSEED 1, 2, 3 for the short (`841cc140f475`, 20 shots) and the
   wide (`1c3d600b0251`, 24 shots); two full exports of the short were
   byte-identical. The "differs run to run" seen in test_make came from its
   clips: ffmpeg's `anoisesrc` and `life` draw a new random seed each run.
   13 test files now pass `seed=7`; test_make's whole output is the same on
   two runs.
20. 2026-12-07 (cycle 8) Damaged files (`bench/negatives.py`: the
   benchmark's export, then 8 copies each damaged one way). First pass on
   the short: the file check missed 1 s of black over a night shot (the
   clip was 60% dark, so the black was excused as the clip's own) and a
   1.5 s stretch pasted from an earlier shot (no such check). Now a night
   only excuses black while the file keeps 10% of its light, and
   `rendered.repeats` finds a picture shown twice where the edit has
   another clip. File check: 8 of 8 on the short and the wide, nothing new
   on either clean file. Tests in test_shipcheck (a graded night stays
   clean, a painted one is found; a pasted second is found).
21. 2026-12-07 (cycle 9) Baselines (`bench.e2e --baseline even|song`,
   `bench/results/baselines.json`). Make beats another song at a random
   point (short -0.72 vs -0.55 is a tie; wide 3.04 vs 2.67) but **loses to
   its own shots cut even and in filming order** on both judges: short
   0.36 vs -0.72 (critic), wide 6.53 vs 3.04 (critic) and 5.34 vs 5.01
   (network). The wide gap is two readings: lengths that jump between
   neighbours (rhythm_alternation 0.69 vs 0.55) and shots that don't follow
   on (continuity 0.21 vs 0.34). Teaser off: 2.64, not the cause
   (`VIBECUT_TEASER=0`, new). Beat sheet off (`VIBECUT_BEATS=0`, the scene
   grammar): **7.74, above 46% of pros, network 6.9**, ahead of both. The
   beat sheet won on her 115-clip shoot (-9.1 vs -12.1, 2026-11-10), so
   the default stays until more shoots decide (DECISIONS).

22. 2026-12-07 (cycle 10) The beat sheet's order inside a chapter: four
   orders tried, none near the even cut; the order isn't the gap.
23. 2026-12-07 (cycle 11) The critic's short pieces are real: one London
   clip is a montage. Slack to the length or a phrase is now shared across
   a scene's shots (`vlog._spread`); the montage reader (`inner.py`) is off
   by default, both judges scored it lower. `bench.e2e` runs one at a time.
24. 2026-12-07 (cycle 12) Why the short loses to its own even cut (-0.72
   vs 0.36): the readings that separate them are the reader's run of short
   pieces inside the first clip (`run_then_hold` 1.0 vs pros 0.17), which
   Make can't see without the montage reader, and the opening hold, which
   at ~1.6 s sits inside the pros' middle half (0.85-1.87 s). No change
   with a reason behind it, so none made. `python -m bench.compare` runs
   beat sheet / scene grammar / even cut on any shoot in one command, in a
   scratch cache, for her Mac.
25. 2026-12-07 (cycle 13) The critic reads the pros like for like (only
   the readings the file has): `grammar_role` was no gap at all,
   `grammar_kind` half of one. Separating held shots in a scene
   (`vlog.alternate`) scored lower; off (VIBECUT_ALTERNATE=1).
26. 2026-12-07 (cycle 14) `tests/run_all.py` and a GitHub check on every
   PR: 131 pass on Linux, Mac-only tests skipped by name with the reason.
   Fixed: importing the exporter ran ffmpeg. Cycle 15 adds the frontend:
   142 `src/*.test.ts` (node --test), `tsc -b` and the Vite build.
27. 2026-12-07 (cycle 18) The plan is read as the file is: each clip's
   frame-rate motion and its own cuts (`inner.reading`, read once per clip
   at Make, kept on disk; `VIBECUT_FINE=0` = the index's reading), so the
   taste pick and the editor pass score motion the viewer sees. The
   benchmark row now carries `critic.board_vs_file` (the plan's reading
   beside the file's). Editor pass re-measured: still a small loss, off.
28. 2026-12-07 (cycle 19) The plan is drawn as the file shows it (crop at
   its aim, bars, blends, swipes, fades) and read by the file's own reader,
   so shot splits and joins match the file. Make's taste pick improved on
   it (scene grammar 8.35 -> 9.58, beat sheet 3.28 -> 4.90), and the editor
   pass, given time, now raises the file on both judges (scene grammar
   9.58 -> 11.15, beat sheet 4.90 -> 7.76) but takes 76-111 s. Still off.
29. 2026-12-07 (cycle 20) The file reader remembers each window's verdict
   by its pixels (`style._SEEN`; exact, `tests/test_reader_memo.py`): a
   re-read of a changed edit 1.35 -> 0.36 s. The editor pass is on by
   default again (`BUDGET_S` 15 s): scene grammar 9.58 -> 10.60, beat sheet
   4.90 -> 6.36, Make +6 / +17 s. test_make and test_story pin it off (they
   test Make's own turns; test_agent tests the pass).

30. 2026-12-07 (cycle 21) The editor pass trims and extends by whole beats
   and keeps no change that moves a later scene change off the beat
   (`agent.keeps_grid`): its half-beat trims had taken the scene changes
   off the beat on the short (100% -> 50%), the tall vlog (100% -> 33%) and
   the wide beat sheet (100% -> 50%). Measured on every format: the file
   rises on both judges (short 1.86 -> 4.32, network 4.35 -> 4.97; tall
   4.14 -> 5.74, 6.04 -> 6.92; wide scene grammar 9.58 -> 12.02, 8.91 ->
   10.34; beat sheet 4.90 -> 6.71, 6.45 -> 7.66), scene changes stay on the
   beat. The benchmark's music gate leaves out windows where the music
   steps out on purpose (`heard_where_meant`, `tests/test_music_heard.py`).

31. 2026-12-07 (cycle 22) A loud place is turned down to the rest of the
   edit (`vlog.place_levels`): London's clips' own sound spans 34 dB, and
   the song was buried under the street (music gate 78.6%). Now heard in
   96-100% everywhere, no hard fails. The judges read the same edits lower
   because they can now hear the beat (KNOWN_ISSUES 27).
32. 2026-12-07 (cycle 23) Why a vlog's lengths sit on the beat: the teaser's
    glimpses, each a whole number of beats. `vlog.loosen_teaser` (glimpses
    quicken into the drop, off the half-beat grid, the teaser whole beats in
    all) built and tested (`tests/test_loosen_teaser.py`), off by default:
    it lost on the beat sheet and tall (critic's alternation reading).
33. 2026-12-07 (cycle 24) The critic's grid reading counts lengths above
    chance (pros' tempo goes unread, so they were measured on a coarser
    grid than our heard beat); both judges retrained, level; a test in
    `tests/test_taste_model.py`.
34. 2026-12-07 (cycle 25) A vlog's holds follow movement read at frame
    rate (`vlog.read_motion`, ranked onto the index's scale; the clips are
    read before planning instead of after). London rose on every format and
    both judges but tall's network (level). `tests/test_fine_hold.py`.
35. 2026-12-07 (cycle 26) Jump cuts at Make (`vlog.jump_cuts`,
    `remix.pieces_of`): built and tested (`tests/test_jump_cuts.py`), off
    by default (`VIBECUT_JUMP=1`): the file read them, both judges fell.

## Next, in order
1. **Jump cuts, where the pros use them** (cycle 26): built, off. On
   London's b-roll the file read them but both judges fell; the pros' 19%
   is probably mostly talk (a sentence cut to a sentence), which London
   hasn't got. Cycle 27 measured it: about half the pros' jumps are on
   quiet b-roll, as quick runs; runs on London lost too (KNOWN_ISSUES 29).
   Needs another shoot. Lengths are footage-bound on London (cycle 25).
1. **The editor pass on more shoots** (cycle 22+): on since cycle 20 and
   measured on every format, but on one shoot (London). Check it on vs off
   with `bench.compare` on her Mac shoots. Also the music under loud phone
   sound (KNOWN_ISSUES 26) on a shoot with more than one loud place.
1. **Taste network on her Mac**: the eye (SigLIP 2), the search collector
   and "ordinary" vlogs need YouTube and Hugging Face, which this sandbox
   can't reach. One run there (`caffeinate -i .venv/bin/python -m
   taste.collect --search --eye`, then `python -m taste.net train`) gives
   the network pictures and real weaker vlogs to learn from; until it beats
   the old scorer on unseen creators the old one stays in Make.
2. **Wide vlog's grammar readings far from pros**: cycle 13 found half of it
   was the critic reading the pros with more than the file had (fixed);
   `grammar_kind` 0.59 vs 1.28 remains. Holding fewer shots in a row
   scored lower. Cycle 16: what's left is which shots are held (ours hold
   mid-motion shots, pros hold every kind alike), on 31 shots: not
   separable from chance on one shoot; wait for a second shoot (item 0).
3. **Sound carries on phone clips**: 10 of 11 L cuts in the wide still
   become cuts (no footage past either side, or the next shot much louder).
   Make could pick windows that leave 0.5 s inside the clip. Cycle 30:
   on London every shot already starts at its clip's first frame (fill
   uses all it has), so sliding the window (`vlog.leave_tails`,
   `VIBECUT_TAILS=1`) moved nothing, and shortening shots for the room
   (`VIBECUT_TAIL_TRIM=1`) lost on both judges (7.57 -> 5.11, 8.09 ->
   6.30). Both off; try sliding on a shoot with longer clips.
4. **Benchmark breadth**: cycle 28 added `bench/cases.py` (the shoot with
   a cut-off / empty / fake clip, byte-identical copies, half the clips
   three stops under, four clips, every clip 0.8 s); all five now make and
   export with no hard fails. Still missing: talking head with pauses,
   multiple speakers, dialogue + music (need footage with talk). The
   0.8 s clips now make 22 s (cycle 29); four clips use all four since cycle 31
   (9.1 s of 14.2 s; a longer hook lost, cycle 32).
0. **Beat sheet or scene grammar?** Cycle 9: on the London shoot the
   scene grammar beats the beat sheet (7.74 vs 3.04) and a plain even cut
   (6.53); on her 115-clip shoot the beat sheet won. Run
   `design/eval/beats_eval.py` and the baselines on more shoots (her Mac),
   then pick. Cycle 10 tried the beat sheet's order inside a chapter
   (filming order, flow over the whole chapter, no long payoff): none came
   near the even cut, so on this shoot the order isn't the gap; the
   critic's difference sits in a few shot lengths as its reader splits
   them. A second shoot is what decides, and only her Mac has one.
   Cycle 11: with slack shared across shots the scene grammar reached
   8.35 / 7.49 (beat sheet 3.14 / 5.02, even cut 6.04 / 5.63).
   Cycle 12: on her Mac, `.venv/bin/python -m bench.compare --clips
   <a shoot folder> --format wide` prints the three side by side (about
   15 min a shoot, nothing spent, her projects untouched).
5. **The critic doesn't reliably see broken files** (cycle 8): on the
   short none of 8 damaged copies scored lower; on the wide only the 4
   picture damages did. Either teach it on damaged files
   (taste/ damages plans, not files) or keep it to style and let the file
   check gate damage. Decision recorded in DECISIONS.md: the latter, for now.
6. **Candidate generation + revision**: the visible agent's loop is merged
   (cycle 17) but off: it judges its changes on the plan's reading
   (`describe.from_board`), which rose while the rendered file's score fell.
   Next: find where the two readings disagree on the same edit (the board
   vs the file the export wrote), then judge the pass's changes on that.
7. **Learned ranking** only after 3-5 beat the baseline on held-out
   footage.
8. CI: done (cycle 14-15: Python scripts, frontend tests, type check and build on every PR).
9. Replace or delete the placeholder modules (owner's decision; listed in
   `ARCHITECTURE.md`).
