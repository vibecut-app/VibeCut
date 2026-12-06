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

## Next, in order
1. **Captions in a headless export**: the server can't draw them (no
   drawtext; the browser draws). Either a headless browser render step in
   the export, or bundle an ffmpeg with drawtext/libass. Until then the
   benchmark can't check captions in the file.
2. **Short came out 10 s for a 60 s target** on 31 Live Photos (picker
   quota). Decide whether target length is a hard constraint for shorts;
   at minimum report the gap.
3. **Benchmark breadth**: add the protocol's cases (talking head with
   pauses, multiple speakers, dialogue + music, poor footage, corrupt
   asset, repeated clips) with legally usable footage; baselines
   (fixed-length cuts, random music) for comparison.
4. **Editorial scoring of the rendered file** (independent critic): reuse
   `taste/describe.from_video` on the export so the taste model scores the
   file, not the plan.
5. **Synthetic negatives at file level**: damage a good export the ways
   section 8.4 lists, check the critic ranks it lower (taste/ already does
   this at plan level).
6. **Candidate generation + revision**: merge or rebuild the visible
   agent's loop (branch `claude/project-thread-ejgvep`) on top of the file
   critic.
7. **Learned ranking** only after 3-6 beat the baseline on held-out
   footage.
8. CI for the test scripts (Linux; Mac-only tests skipped explicitly).
9. Replace or delete the placeholder modules (owner's decision; listed in
   `ARCHITECTURE.md`).
