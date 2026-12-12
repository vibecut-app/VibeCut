# Manual editor: backlog

Ordered by dependency, foundations first. IDs point at FEATURE_MATRIX.md.
Each batch: 3–8 related items, acceptance criteria written before code
(TEST_PLAN.md), engine test + driven in the app + exported file checked.

## Done

- Iteration 1: F01 / F02 music fade handles and sliders; B05 / B06
  multi-select and select all; B15 copy / cut / paste shots; multi-delete in
  one turn.

## Batch 2 (next, phase 1 / 2 foundations)

1. B26 **Markers**: M adds one at the playhead (board state, one turn),
   drawn on the ruler, ⇧M / ⌥M jump next / previous, snapping target,
   rename / delete. Persisted in the log.
2. B22 **Snapping switch**: S toggles, a visible magnet button in the
   timeline bar, remembered in this browser.
3. KI-03 **Several shots in the inspector**: the panel exists (Delete /
   Copy / Cut); add speed, volume, mute, colour, effect for all in one turn.
4. B07 **Drag several shots at once** (they move as a block).
5. F14 **Waveforms** on shots' sound, strips and the music strip (cached
   peaks per clip, one request).

## Batch 3 (phase 2: everyday vlog)

- F07 split / trim / duplicate a sound strip, with the same keys as shots.
- F09 drag the song's start (slip the music under the edit).
- F03 fade handles on a shot's own sound, same look as the music's.
- I09 export captions as .srt; I08 import .srt as captions (not only as a
  voiceover script).
- A04 photos as shots (held frames from an image file).
- N04 export a marked range.
- B11 split every selected shot at the playhead.
- D02 / D03 free position, scale, rotation and crop of a shot.

## Phase 3+ (needs design notes first)

- J01 keyframes (one model; preview and export from one sampler).
- F12 fade curves, F13 volume envelope (after J01).
- C08 tracks / layers → D06 PiP, overlays, opacity, K04 masks and keys.
  **Architectural: ask sarah.** Options: (a) a second "overlay track" of
  shots with position / scale / opacity, composited in export over the
  main storyline (smallest change, covers PiP and overlays); (b) general N
  video tracks like Premiere (largest change: board, layout, export, player);
  (c) keep one track, no PiP. Recommendation: (a).
- K03 effect stacking. H04 more colour sliders (exposure, temperature,
  highlights / shadows). E05 user speed ramps.

## Phase 4–5

Roll / slide edits, overwrite, nested sequences, EQ / compressor / pan,
LUT import, curves / wheels / scopes, proxies, export settings. Evaluate
each against the research before building.
