# Manual editor: backlog

Ordered by dependency, foundations first. IDs point at FEATURE_MATRIX.md.
Each batch: 3–8 related items, acceptance criteria written before code
(TEST_PLAN.md), engine test + driven in the app + exported file checked.

## Done

- Iteration 1: F01 / F02 music fade handles and sliders; B05 / B06
  multi-select and select all; B15 copy / cut / paste shots; multi-delete in
  one turn; ⌘B.
- Iteration 2: B26 markers; B22 snapping switch.
- Iteration 3: speed / volume / mute for several shots at once.
- Iteration 4: marker drag and names; F14 waveforms; "Edit it myself" (an
  empty timeline, Media's "Add to the timeline"); the music folder offers
  every track to a hand-built cut; Scenario A run end to end.
- Iteration 5: KI-10 start / end at cut blends; KI-03 colour and effect for
  several shots; B07 drag several shots as a block; KI-12 Media's words.
- Iteration 6: F07 split and trim sound strips; I09 captions as .srt.
- Iteration 7: F09 slide the song; A04 photos as shots.
- Iteration 8: I08 .srt in as captions; B11 split everything at the playhead.
- Iteration 9: D02 position, size and angle of a shot's picture.

## Batch 3 (next, phase 2: everyday vlog)

- F03 fade handles on a shot's own sound, same look as the music's.
- N04 export a marked range. Needs the browser to draw captions for the range
  only (the export's caption frames come from the browser), so: a range
  board (drop_range before and after on a copy) and the same schedule cut.
- D03 a free crop box; drag the picture on the preview (D02's sliders today).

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
