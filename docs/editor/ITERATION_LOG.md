# Manual editor: iteration log

## Iteration 1 — 2026-12-12 (cloud session)

**Researched**: iMovie, CapCut Desktop, Premiere Pro official docs
(COMPETITOR_RESEARCH.md; none of the apps was run). Audit of the editing
engine (ARCHITECTURE.md) and 124-row feature matrix.

**Built**
- Music fade in / fade out: two handles on the music strip (drag, value
  shown while held), the same as sliders in the Audio tab, one undoable turn
  each (`/api/music/fades`, `set_music fade_in / fade_out`), mixed by
  `audiomix.music_fades` for preview and export alike; each fade held to
  half the edit; older edits keep their 2 s fade out exactly.
- Several shots picked: ⌘ / Ctrl-click adds or removes one, ⇧-click picks
  everything in between, ⌘A all, ⇧⌘A none, Escape none. Delete removes them
  all as one turn (⌥Delete leaves the spaces).
- Copy / cut / paste shots: ⌘C / ⌘X, then ⌘V at the cut nearest the
  playhead. Built on `duplicate_shot {before | after}` and
  `move_shot {after}` (new `after` in `_insert_at`).
- ⌘B splits too (iMovie / CapCut's key). With several shots picked the
  inspector says "N shots picked" with Delete / Copy / Cut (driven: three
  ⌘-clicked shots cut and pasted to the start in one turn).
- Keyboard sheet (`?`) lists the new keys.

**Tests**
- New `tests/test_manual_editing.py`: 33 checks, all pass (split 10 s at
  4 s; trim and restore; fade envelope at 0 / 1 / 2 / 6.9 / 8.5 / 10 s in
  the mix and in an exported mp4; undo / redo; API clamp and refusal;
  multi-delete one turn; paste before / after, cut-paste, bad target).
- Frontend `npm test`: 146 / 146 pass. `vite build` ok.
- Full Python suite (133 files, ffmpeg 9 static in /tmp/ffbin because the
  container's ffmpeg 6.1 lacks an option the export uses): see the results
  line below; every failure was re-run on a clean main checkout.
- Driven in the app (Playwright, scratch cache, 8 synthetic clips):
  fade-in handle dragged → 0.3 s turn; fade-out → 3.2 s; Audio tab shows
  both sliders; ⌘Z → 3.0, ⇧⌘Z → 3.2; ⌘-click two shots + Delete → 7 → 5
  shots "You deleted 2 shots", ⌘Z → 7; ⇧-click 4 → Delete → ⌘Z; ⌘C / ⌘V
  → copy after shot 2; ⌘X, ↓×4, ⌘V → "You moved a shot before shot 5", ⌘Z
  → the exact order back. Server restarted: fades and all turns came back.

**Usability notes (agent review, not user research)**: fade handles are
found where iMovie puts them (the strip's top corners) and show their value
while dragged; Delete on 4 picked shots takes 2 actions (⇧-click, Delete)
against 2 in Premiere / CapCut. Gap: the inspector doesn't say "4 shots"
(KI-03, half fixed the same iteration).

**Next**: batch 2 in DEVELOPMENT_BACKLOG.md (markers, snapping switch,
multi-shot inspector, block drag, ⌘B, waveforms), then scenario A (a 30 s
manual vlog from 8 clips without AI) end to end.

## Iteration 2 — 2026-12-12 (same session)

**Built**
- Markers: M adds one at the playhead (on a marker, M takes it away), a
  small optical-blue flag on the ruler, click = the playhead goes there,
  ⇧M / ⇧⌘M next / previous (Premiere's keys). Board ops `add_marker`,
  `edit_marker`, `drop_marker` (edit time, like a sequence marker: moving
  shots leaves them); markers are the strongest snap target.
- Snapping switch: S or the magnet button in the timeline bar (always
  visible now, it was hidden under 2xl widths); remembered in this browser;
  ⌥ flips it for one drag either way.

**Tests**: test_manual_editing 41 checks pass (9 new for markers: one turn,
words, snap target, order, a split leaves them, move, delete, undo, bad id).
`npm test` 146 / 146. Driven: two markers added with M at 2.8 / 5.4 s;
⇧M from the start lands on 00:00:02:24 (2.8 s); M on it removes it; ⌘Z
brings it back; S → "Snapping off", still off after a reload, click → on.

**Regression suite (iteration 1 + 2 code)**: 112 of 133 files run, 8 fail,
each also failing (same count of failed checks) on a clean main checkout in
this container, or needing a Mac (swiftc / Vision / Apple's sound reader):
test_adjust, test_dna, test_export_colour, test_frontdoor, test_habits,
test_recent, test_remix, test_techniques. No regression found.

## Iteration 3 — 2026-12-12 (same session)

**Built**: with several shots picked, the inspector sets speed (0.5× / 1× /
2× / 4×), volume and mute / sound on for all of them, one turn each.
**Driven**: ⇧-click shots 4–6, 2× → "You set 3 shots to 2× speed", the edit
8.0 → 6.8 s (0.4 + 1.6 + 0.4 s halved); Mute → those three muted; ⌘Z twice
→ back to 8.0 s, all 1×. `vite build`, `tsc -b` clean.

**Full regression suite, finished** (131 files, iterations 1–3 code): 11
fail. Each was compared with a clean main checkout in the same container
or needs macOS: test_adjust, test_dna, test_export_colour, test_frontdoor,
test_habits, test_recent (same failed-check counts as main); test_remix,
test_techniques, test_voiceover_app, test_voiceover_record (swiftc / Apple
sound reader / `say`); test_tutorial (unsteady: 22 failed checks on main
too). No regression from this work.
