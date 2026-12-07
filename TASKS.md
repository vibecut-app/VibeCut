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
14. 2026-12-07 (cycle 4) A short's busy joins: a short of its own changes
   scene on a plain cut, the look's move kept for the drop
   (`make.short_scene_cuts`; pros' shorts: effects at a median 0% of joins).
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

## Next, in order
1. **The critic can't see swipes**: `taste/describe` misses 3 of 5 swipes
   in the wide export and merges the shots either side, so the critic's
   score moves with the transitions, not the edit (cycle 4: the same edits
   read -0.84 -> -1.38 short, -1.1 -> -3.29 wide once the files really had
   the joins the edit asked for). Teach the reader a whip (a sideways blend)
   before trusting the critic on joins.
2. **Wide vlog's grammar readings far from pros** (grammar_kind, grammar_role,
   order_kind). Partly Vision missing here; check on her Mac.
3. **Sound carries on phone clips**: 10 of 11 L cuts in the wide still
   become cuts (no footage past either side, or the next shot much louder).
   Make could pick windows that leave 0.5 s inside the clip.
4. **Make is not deterministic across runs** (taste pick depends on hash
   order): seed or sort it so a benchmark run repeats.
5. **Benchmark breadth**: add the protocol's cases (talking head with
   pauses, multiple speakers, dialogue + music, poor footage, corrupt
   asset, repeated clips) with legally usable footage; baselines
   (fixed-length cuts, random music) for comparison.
6. **Synthetic negatives at file level**: damage a good export the ways
   section 8.4 lists, check the critic ranks it lower (taste/ already does
   this at plan level).
7. **Candidate generation + revision**: merge or rebuild the visible
   agent's loop (branch `claude/project-thread-ejgvep`) on top of the file
   critic.
8. **Learned ranking** only after 3-6 beat the baseline on held-out
   footage.
9. CI for the test scripts (Linux; Mac-only tests skipped explicitly).
10. Replace or delete the placeholder modules (owner's decision; listed in
   `ARCHITECTURE.md`).
