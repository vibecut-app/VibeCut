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

## Iteration 4 — 2026-12-12 (same session, after "is this still moving")

**Built**
- Markers: drag a flag along the ruler (it sticks to cuts and the other
  markers, never to where it started) and double-click it to name it; the
  name is drawn beside the flag. Each is one undoable turn.
- Sound waves (F14) on every shot's own sound, sound strips, recorded voice
  and the music strip. `peaks.py` reads each file once from the mixer's
  decoded copy (cached), `GET /api/peaks` lays them out in edit time (speed,
  backwards, held frames). Drawn on a dB scale with the volume applied.
- **Edit it myself**: from Clips or Story, an empty timeline with no Make;
  Media's new "Add to the timeline" puts a clip after the shot under the
  playhead (the playhead moves past it, as in CapCut). A hand-built cut
  counts as an edit for where the project opens (stage.ts).
- Board: the first shot onto an empty timeline no longer writes its new
  part's id on the op, so a replay (undo, reload) keeps every later clip.
  The part is "Part 1", not "New".

**Found and fixed while running Scenario A**
- Home's "New film" dropped the picked clips (KI-13, also on main).
- A hand-built cut is one part, so the music folder said there was "no
  shape to match" and offered nothing; every track is offered now.
- A hand-built cut exported as "Your cut …"; now the video's name.

**Scenario A** (TEST_PLAN): 8 clips → 29.87 s, two markers, a caption, a
song from the folder, a fade, exported: 1080 × 1920, 30 fps, 29.867 s, with
sound and the caption in the frame. The fade became a cut (KI-10), said in
the export dialog. Synthetic footage only.

**Tests**: test_peaks (12, new), test_manual_editing (+7 for a hand-built
cut), waves.test (5), stage.test (+1); `npm test` 152 / 152; test_board,
test_length, test_day_picking, test_match pass.

**Full regression suite** (131 files, iterations 1–4 code): 10 fail, the
same cloud-only set as before (test_adjust, test_dna, test_export_colour,
test_frontdoor, test_habits, test_recent: same as main; test_remix,
test_techniques, test_voiceover_app, test_voiceover_record: need macOS).
test_tutorial passed this run. No regression.

## Iteration 5 (2026-12-13)

**Built**
- **Blends never become a plain cut for want of one side** (KI-10, G03):
  `export._spare` counts the frames each shot has past the cut, and a fade,
  dip or other blend takes them from whichever side has them (Premiere's
  start at cut / end at cut). A cut only when neither side has enough, said
  in words as before. The player's join window follows the same plan;
  the rendered-file check no longer reads an end-at-cut blend as a plain cut.
- **Colour and effect for several shots** (KI-03): the "N shots picked"
  panel has Brightness / Contrast / Saturation, Back to as filmed, and an
  effect (or none) for all of them, one turn each.
- **Drag several picked shots as one block** (B07): they keep their order and
  land together, one turn; a plain press on a picked shot keeps the group.
- **Media in a hand-built cut** (KI-12): "Not in yet", no red badge.

**Driven** (synthetic Project 3, 8 clips): the fade at the cut after a shot
starting at frame 0 now starts at the cut and ramps over 16 frames, length
still 29.867 s; brightness and VHS on 3 shots, undone; shots 2–3 dragged
before shot 8, undone.

**Tests**: test_transitions (+ start / end at cut, both sides short),
test_restyle (missing handle now dissolves from the other side),
test_manual_editing (+3 block moves), joinView.test (+2); `npm test`
154 / 154.

**Full regression suite** (133 files): 11 fail. The cloud-only ten as
before, plus test_tutorial's "clip C kept" check (1.33 s vs 1 s, limit
0.3), which fails the same on main in this container: unsteady, not this
branch. No regression.

## Iteration 6 (2026-12-13)

**Built**
- **Split and trim a sound strip** (F07): drag either end of a strip (sound
  taken off a shot, a voiceover file, a take recorded with Record) to trim
  it, never past the sound it came from; B with a strip picked, or "Split at
  the playhead" in its Audio tab, cuts it in two, each its own seconds of
  the same sound, the fades kept at the outer ends. One turn each, undoable.
  A recorded take now remembers which seconds of its file it plays (`skip`),
  read the same by the mixer, the waveforms and the narration list.
- **Captions as a subtitle file** (I09): "Save the captions as a subtitle
  file (.srt)" in the Captions tab and in the export dialog, named after the
  video; the times the video shows them, the lines as drawn.

**Driven** (Project 3): shot 2's sound taken off, its end trimmed by drag
(3.73 → 2.80 s), split at 0:05.13 with B, the second half dragged to 0:07.65;
the .srt downloaded as "Project 3.srt" with the one caption at 0:01–0:04;
exported 29.867 s.

**Tests**: test_extract_audio (+10: split sounds as before, the piece moves
alone, trims clamp to the source, a take's skip), test_srt (5, new);
test_mic, test_peaks, test_narration, test_scene_lock, test_board pass;
`npm test` 154 / 154.

**Full regression suite** (134 files): 11 fail, the same set as iteration
5 (cloud-only, or failing on main too). No regression.

## Iteration 7 (2026-12-13)

**Built**
- **Slide the song** (F09): drag the music strip sideways to choose which
  part of the song plays under the edit (Premiere's slip). One undoable
  turn; the cuts stay where they are and the reply says so, and says when
  the song now ends before the video.
- **Photos as shots** (A04): .jpg / .png / .heic are taken wherever clips
  are (drop, Add clips, Add a folder). Each becomes a 6 s still clip once at
  import (`photos.py`: long side ≤ 2160, silent sound, the photo's own
  time), then is read, kept, trimmed, cut and exported like any clip, with
  nothing new in the board or the export. A Live Photo's still beside its
  video is left out, so a Live Photo comes once. Media shows the photo's name.

**Driven** (Project 3): the song slid from 0 to 4.3 s by drag; a portrait
photo added from Media at the end and exported: 35.867 s, the photo in its
last 6 s, fitted in the 9:16 frame.

**Tests**: test_photos (11, new), drop.test (Live Photo pairs),
test_manual_editing (+4 slide checks); `npm test` 155 / 155.

**Full regression suite** (135 files): 11 fail, the same cloud-only set as
iterations 5–6. No regression.

**Open**: KI-15 (a photo held at most 6 s; EXIF rotation and HEIC untried on
real phone photos).

## Iteration 8 (2026-12-13)

**Built**
- **Captions from a subtitle file** (I08): Captions tab, "Add captions from a
  subtitle file (.srt)": each timed line becomes a caption at its time and
  length, one undoable turn; lines after the video's end are left out and
  the reply says how many; a file with no times is refused.
- **Split all** (B11): ⇧B / ⇧⌘K, or "Split all" in the timeline bar once
  the edit has sound strips: the shot and every sound strip or recorded take
  under the playhead, in one turn (Premiere's Add Edit to All Tracks).
- The edit history now says "Split a sound strip in two" / "Trimmed a sound
  strip to 1.50s" (it said "Took a shot's sound off" for a split).

**Driven** (Project 3): trip.srt in (2 captions, 1 after the end left out);
Split all at 0:04.50: 9 → 10 shots and 2 → 3 strips in one turn.

**Not done**: N04 export a marked range, moved to the backlog with what it
needs (the export's caption frames are drawn by the browser for the whole
timeline).

**Tests**: test_srt (+3), test_extract_audio (+2 history lines);
`npm test` 155 / 155. Full suite: the same 11 cloud-only failures.

## Iteration 9 (2026-12-13)

**Built**
- **Position, size and angle** (D02, CapCut's Transform / Premiere's
  Motion): Clip tab, Size 10–400 %, Left / right, Up / down, Angle −180–180°,
  Back to as filmed; each one undoable turn. A board field on the shot
  (`transform`), so it survives cuts and travels with Copy / Paste settings.
  Export sizes and turns the fitted picture about its centre, lays it on
  black and moves it by shares of the frame; the player draws the same as
  CSS. A turned picture keeps its size and runs past the frame, as in CapCut.

**Driven** (Project 3): shot 1 at 25 % and 20 % right with the sliders; the
preview and the exported frame both put its centre at 0.70 of the width.

**Tests**: test_transform (6, new: placed, turned, plain = none, limits),
sequence.test (+1); `npm test` 156 / 156. Full suite (136 files): the same
11 cloud-only failures. No regression.

## Iteration 10 (2026-12-13): size and move a shot on the preview

sarah, on her Mac: "why cant i adjust expanding or shrinking the frame of the
video?" The sliders from iteration 9 were in the Clip tab only; nothing on the
picture moved.

**Built**
- **Handles on the preview** (D02, CapCut's Transform box): with a shot
  clicked and the playhead on it, paused, its picture has a box with four
  corners. Drag a corner to make it bigger or smaller (the size follows the
  corner's distance from the centre, 10–400 %, snaps to its own size, the % is
  shown while dragging); drag the picture to move it (snaps to the middle
  lines). The video follows the hand; one undoable turn when let go, the same
  `transform` the sliders set. A click on a caption still picks the caption.
  `placeView.ts` (geometry), `Player.tsx`, App passes the clicked shot.

**Fixed**
- **Back to as filmed did nothing** (bug since iteration 9): the board drops
  null fields from an op before applying it, and `transform` wasn't among the
  fields where null means "none". Now it is; the History line says what changed.

**Driven** (Project 3): shot 2's corner pulled halfway in = 50 %, then the
picture dragged right and up (x 0.43, y −0.08); the video's CSS and the board
agree; Back to as filmed cleared it; a caption click on the preview picks the
caption.

**Tests**: placeView.test (5, new), test_transform (+2: null clears it, History
line); `npm test` 161 / 161; test_manual_editing, test_board, test_clip_tools,
test_shot_fixes, test_effects, test_match pass.
