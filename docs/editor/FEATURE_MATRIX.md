# Manual editor: feature matrix

The source of truth for what VibeCut's manual editor can do, against
iMovie (simplicity), CapCut (creator workflows) and Premiere Pro
(precision). Research behind each row: `COMPETITOR_RESEARCH.md`. How the
engine works: `ARCHITECTURE.md`. Update a row only with evidence.

**Statuses**: NOT_STARTED · PARTIAL · IMPLEMENTED_UNTESTED · TEST_FAILED ·
FUNCTIONALLY_VERIFIED (engine tests pass: timeline state, undo, export where
it applies) · UX_VERIFIED (also driven through the real UI in a browser) ·
COMPLETE (all of `TEST_PLAN.md`'s definition of done, incl. save / reload,
preview = export, edge cases) · BLOCKED.

**Priority**: P1 foundations (phase 1), P2 everyday vlog (phase 2), P3
creative (phase 3), P4 professional (phase 4), P5 extended.

**Reference**: iM = iMovie, CC = CapCut, PR = Premiere Pro (the app that
does it most intuitively first).

Audit of 2026-12-12 (iteration 1). Rows marked *audit* were read from the
code and its existing tests, not re-driven through the UI this iteration;
their status is the honest ceiling the existing tests support.

## A. Media management

| ID | Feature | Ref | Status | Where / evidence | Notes |
| --- | --- | --- | --- | --- | --- |
| A01 | Import videos (files, many) | iM | UX_VERIFIED | `/api/import`, `/api/upload`; test_projects, test_frontdoor; iteration 4: Home "New film" → 8 files → Create film, driven (it had been broken: the picked files vanished, fixed in Projects.tsx) | .mp4 / .mov only |
| A02 | Import a folder | iM | FUNCTIONALLY_VERIFIED | `/api/import {folder}`; driven in iteration 1 (8 clips) | |
| A03 | Drag-and-drop import | CC | IMPLEMENTED_UNTESTED | Home / Footage drop (`drop.ts`) | not driven headless |
| A04 | **Import photos** (.jpg / .png / .heic) | CC | FUNCTIONALLY_VERIFIED | iteration 7: `photos.py` makes a 6 s still clip once at import (long side ≤ 2160, silent sound, the photo's time), then it is a clip like any other; a Live Photo's still beside its video is left out (folder and drop); Media shows the photo's name; test_photos (11), drop.test; driven: a photo added from Media and exported (35.87 s, the photo in its last 6 s) | held at most 6 s (a held frame goes further); EXIF rotation and HEIC on the Mac not yet tried (KI-15) |
| A05 | Import audio (music / SFX / voice files) | CC | PARTIAL | music folder (iteration 4: every track of the folder is offered when none can be matched to the edit, so a hand-built cut can use its own song; driven), YouTube library drop, voiceover upload | no general "add audio file to the timeline" |
| A06 | Thumbnails, source preview | iM | FUNCTIONALLY_VERIFIED | indexer, Shelf plays a clip in place (*audit*) | |
| A07 | Search / filter / sort media | CC | PARTIAL | All / Kept / Left out tabs | no search, no sort by name / date / length (P2) |
| A08 | Rename / collections | PR | NOT_STARTED | — | P5 |
| A09 | Missing media + relink | PR | PARTIAL | import_errors listed, retry; recent.py falls back | no relink to a new path (P2) |
| A10 | Replace source media of a shot | iM | FUNCTIONALLY_VERIFIED | `swap_shot`, Inspector "Replace" (*audit*) | keeps slot length |
| A11 | Media info (resolution, length, fps) | PR | PARTIAL | length shown | resolution / fps not shown (P2) |
| A12 | Proxies / optimized media | PR | PARTIAL | 540p reversed / steady renders, index frames | no general proxy (P4) |

## B. Essential timeline editing

| ID | Feature | Ref | Status | Where / evidence | Notes |
| --- | --- | --- | --- | --- | --- |
| B01 | **Add clips to the timeline (drag from Media, or "Add to the timeline")** | CC | UX_VERIFIED | `add_shot`, `insertShot`, App `addClip`; iteration 4: "Edit it myself" opens an empty timeline from Clips or Story, Media's "Add to the timeline" puts a clip after the shot under the playhead and moves the playhead past it; 8 clips driven, reload keeps them; test_manual_editing (replay, undo the first, several in one turn) | one shot of a clip once (no identical shots rule) |
| B02 | Remove a clip (closes the gap) | CC | UX_VERIFIED | `drop_shot`; iteration 1 driven | |
| B03 | Lift (leave a gap) | PR | FUNCTIONALLY_VERIFIED | `drop_shot leave_gap`, ⌥Delete (*audit*) | |
| B04 | Select one clip | iM | UX_VERIFIED | click; viewfinder brackets | |
| B05 | **Select several clips (⌘-click, ⇧-click)** | PR | UX_VERIFIED | iteration 1: `Timeline selectedMany`, App `picked`, "N shots picked" panel with speed / volume / mute for all (iteration 3, driven: 3 shots at 2× = 8.0 → 6.8 s, undo); iteration 5: brightness / contrast / saturation, Back to as filmed and an effect for all of them, driven (VHS on 3, undone) | |
| B06 | **Select all / none (⌘A / ⇧⌘A)** | PR | UX_VERIFIED | iteration 1, driven | shots only, not captions / audio |
| B07 | Move / rearrange by drag, **several picked shots as one block** | CC | UX_VERIFIED | `move_shot`; iteration 5: dragging a picked shot moves every picked shot together, in their order, one turn; driven: shots 2–3 dragged before shot 8, undone; test_manual_editing (3 block checks) | |
| B08 | Trim start / end by dragging edges | iM | FUNCTIONALLY_VERIFIED | `trim`, `onTrimEdge`; test_manual_editing (7 s from 10 s, restore) | |
| B09 | Restore trimmed footage | iM | FUNCTIONALLY_VERIFIED | drag back to `src_min/src_max`; test_manual_editing | |
| B10 | Split at playhead (B / ⌘K, Split button) | iM | FUNCTIONALLY_VERIFIED | `split`; test_manual_editing (4 + 6 s, undo / redo); B / ⌘B / ⌘K driven | |
| B11 | **Split across tracks** (the shot and every sound strip under the playhead) | PR | UX_VERIFIED | iteration 8: ⇧B / ⇧⌘K and "Split all" in the timeline bar (shown once there are sound strips), one turn; driven at 0:04.50: 9 → 10 shots, 2 → 3 strips | captions aren't split (they hang off shots) |
| B12 | Delete a marked section (I / O, Delete) | PR | FUNCTIONALLY_VERIFIED | `drop_range`; test_time_range (*audit*) | |
| B13 | Trim to playhead (Q / W, ⌥ = leave gap) | PR | FUNCTIONALLY_VERIFIED | `trimToPlayhead` (*audit*) | |
| B14 | Duplicate (⌘D) | CC | FUNCTIONALLY_VERIFIED | `duplicate_shot`; test_clip_tools | |
| B15 | **Copy / cut / paste clips (⌘C / ⌘X / ⌘V)** | iM | UX_VERIFIED | iteration 1: `duplicate_shot before/after`, `move_shot after`; test_manual_editing + driven | pastes at the cut nearest the playhead, never splits (see ARCHITECTURE) |
| B16 | Insert between clips | iM | FUNCTIONALLY_VERIFIED | drop on timeline at index (*audit*) | |
| B17 | Overwrite edit | PR | NOT_STARTED | — | P4 (magnetic storyline has no overwrite) |
| B18 | Ripple delete | PR | FUNCTIONALLY_VERIFIED | default Delete closes the gap | |
| B19 | Close gaps / insert gaps | PR | PARTIAL | gaps exist (`leave_gap`), deleting a gap closes it | no "insert gap" command (P2) |
| B20 | Numeric duration / trim | PR | FUNCTIONALLY_VERIFIED | Inspector trim fields, `,` `.` frame / second / beat nudges (*audit*) | |
| B21 | Frame stepping, edit-point navigation | PR | FUNCTIONALLY_VERIFIED | ← → frame, ↑ ↓ cut, ⌥← → snap targets (*audit*) | |
| B22 | Snapping (playhead, edges, beats, markers) + **on / off switch (S, magnet button)** | CC | UX_VERIFIED | `snap.ts`, test_timeline; iteration 2: switch driven, remembered after reload; ⌥ flips it for one drag | caption / strip drags follow it too |
| B23 | Magnetic timeline on / off | CC | PARTIAL | always magnetic; ⌥ variants leave gaps | P2 |
| B24 | Zoom in / out / fit, scroll | PR | FUNCTIONALLY_VERIFIED | ⌘= ⌘− ⇧Z, pinch (*audit*) | |
| B25 | Resize panels | CC | FUNCTIONALLY_VERIFIED | every border drags (`Split.tsx`) | |
| B26 | **Markers**: M adds / removes, ⇧M / ⇧⌘M next / previous, click to go, snap target, **drag to move, double-click to name** | PR | UX_VERIFIED | iteration 2: `add_marker` / `edit_marker` / `drop_marker`, `timeline.build markers`; iteration 4: flag drag (snaps to cuts and the other markers, not to itself) and naming box, driven: dragged 2.8 → 3.2 s (the cut), named "drop", both undone; test_manual_editing (9 checks) | no marker colours or notes (P4) |
| B27 | Undo / redo (⌘Z / ⇧⌘Z) | all | UX_VERIFIED | turn log replay (`board.Session`); driven in iteration 1 | |
| B28 | Save / reload | all | FUNCTIONALLY_VERIFIED | autosave after every change (`projects.py`); iteration 1: server restarted, every turn and the fades came back | |

## C. Advanced timeline

| ID | Feature | Ref | Status | Notes |
| --- | --- | --- | --- | --- |
| C01 | Ripple trim | PR | FUNCTIONALLY_VERIFIED | edge drags ripple by default |
| C02 | Rolling edit | PR | NOT_STARTED | P4 |
| C03 | Slip edit | PR | PARTIAL | the Inspector's trim bar moves the window; no slip drag on the timeline (P4) |
| C04 | Slide edit | PR | NOT_STARTED | P4 |
| C05 | Rate stretch | PR | PARTIAL | speed slider; no drag-to-stretch (P4) |
| C06 | Linked A/V, link / unlink | PR | PARTIAL | sound rides with its shot; "Take the sound off" unlinks (`extract_audio`) |
| C07 | Group / compound / nested sequences, multiple sequences | PR | PARTIAL | Versions of a video ≈ sequences; no nesting (P4) |
| C08 | Tracks: add / remove / reorder / lock / hide / mute / solo | PR | NOT_STARTED | one picture track; audio rows fixed. Architectural, see ARCHITECTURE "Tracks" (needs her decision before building) |
| C09 | Scene lock (sync lock-like) | — | FUNCTIONALLY_VERIFIED | `lock_scene`; test_scene_lock |
| C10 | J / L cuts | PR | FUNCTIONALLY_VERIFIED | `set_join carry_in / carry_out`; test_audiomix |
| C11 | Source in / out (I / O) on the timeline | PR | FUNCTIONALLY_VERIFIED | marks; no source monitor (P4) |
| C12 | Timecode entry | PR | FUNCTIONALLY_VERIFIED | time box takes 21.3 / 0:21.3 / 00:00:21:09 |

## D. Transform

| ID | Feature | Ref | Status | Notes |
| --- | --- | --- | --- | --- |
| D01 | Rotate (90°), mirror, fit / fill | iM | FUNCTIONALLY_VERIFIED | test_shot_fixes |
| D02 | **Position / scale / free rotation of video** | CC | UX_VERIFIED | iteration 9: `set_shot transform {x, y, scale, angle}` (board, kept through cuts, Copy / Paste settings), `export._placed` (sized and turned about the centre, laid on black, moved by shares of the frame), the player's CSS from `placeCss`; Clip tab: Size 10–400%, Left / right, Up / down, Angle, Back to as filmed; iteration 10: on the preview, drag the clicked shot's picture to move it, drag a corner to size it (snaps to the middle and to its own size), one turn when let go; test_transform (7), placeView.test (5), sequence.test; driven: shot 1 at 25%, 20% right, preview and export agree (centre at 0.70 of the width in both); shot 2 sized to 50% and moved by its corner / body on the preview | no free rotation handle on the preview (Angle slider only); no keyframes |
| D03 | Crop | iM | PARTIAL | fill crops to frame; no free crop box (P2) |
| D04 | Aspect ratio (9:16, 16:9, wide vlog) | CC | FUNCTIONALLY_VERIFIED | frame chip; test_format | 1:1 not built |
| D05 | Background blur | CC | FUNCTIONALLY_VERIFIED | `backdrop: blur`; test_fill_aim |
| D06 | Opacity, background colour, PiP, overlays, split screen, layer order | CC | NOT_STARTED | needs more than one picture track (C08) |
| D07 | Safe-area guides | CC | PARTIAL | captions kept in the safe area; no visible guide toggle |

## E. Speed and timing

| ID | Feature | Status | Notes |
| --- | --- | --- | --- |
| E01 | Speed ¼×–4×, presets, numeric | FUNCTIONALLY_VERIFIED | test_shot_fixes |
| E02 | Pitch kept at speed | FUNCTIONALLY_VERIFIED | atempo |
| E03 | Reverse | FUNCTIONALLY_VERIFIED | test_clip_tools |
| E04 | Freeze / hold frame | FUNCTIONALLY_VERIFIED | test_clip_tools |
| E05 | Speed ramps / time remapping | PARTIAL | Make's ramp into the drop (split + speed); no user ramp curve (P3) |

## F. Audio

| ID | Feature | Ref | Status | Where / evidence | Notes |
| --- | --- | --- | --- | --- | --- |
| F01 | **Music fade in / out, drag handles on the strip** | iM | UX_VERIFIED | iteration 1: `set_music fade_in / fade_out`, `audiomix.music_fades`, Timeline `[data-fade]`; test_manual_editing (envelope in the mix and the exported file), driven: drag, undo, redo, restart | linear only (F12) |
| F02 | **Music fade numeric (Audio tab sliders)** | PR | UX_VERIFIED | iteration 1: `/api/music/fades`, held to half the edit | |
| F03 | Clip volume, fades, mute | iM | FUNCTIONALLY_VERIFIED | `set_shot gain / fade_in / fade_out / mute`; test_shot_fixes | sliders, no handles on the shot (P2) |
| F04 | Music volume | iM | FUNCTIONALLY_VERIFIED | test_clip_tools | |
| F05 | Detach / extract audio | iM | FUNCTIONALLY_VERIFIED | `extract_audio`; test_extract_audio | |
| F06 | Move / level / fade / delete a sound strip | CC | FUNCTIONALLY_VERIFIED | `edit_audio`, `drop_audio` | |
| F07 | **Split / trim a sound strip** (taken off a shot, a voiceover file, a recorded take) | CC | UX_VERIFIED | iteration 6: `split_audio {audio, at}` (B with a strip picked, or Split at the playhead in its Audio tab); `edit_audio {from_at, to_at}` from dragging either end, never past the sound it came from (`min`/`max`, a take's `skip`/`len`); the mixer, waves and narration read a take's own seconds; test_extract_audio (+10); driven: shot 2's sound trimmed, split, the second half moved 2.5 s later | duplicate a strip not yet |
| F08 | Replace music, songs to swap | CC | FUNCTIONALLY_VERIFIED | `/api/music/swap`; test_songs |
| F09 | Music start point (slide the song) / trim / loop | CC | PARTIAL | iteration 7: drag the music strip sideways to choose which part of the song plays (`/api/music/start`, one turn, cuts stay, says when the song ends first); driven: 0 → 4.3 s; test_manual_editing (+4). No loop, no music trim at the end other than the fade |
| F10 | Voiceover recording | iM | FUNCTIONALLY_VERIFIED | `add_voice`; test_mic | |
| F11 | Ducking under voice (auto + manual) | iM | PARTIAL | automatic under talk and voice; no manual duck range (P3) |
| F12 | Fade curves (linear / equal power / S) | PR | NOT_STARTED | P3 |
| F13 | Volume keyframes / envelope | PR | NOT_STARTED | P3 (wants a general keyframe model, J01) |
| F14 | **Waveforms on the timeline** (shots, sound strips, recorded voice, music) | iM | UX_VERIFIED | iteration 4: `peaks.py` (one pass per file, cached .npy beside the mixer's audio, sliced per request in edit time: speed, backwards, held frames), `GET /api/peaks`, `waves.ts` (dB scale, volume included, muted = none); test_peaks (12), waves.test (5); driven on 8 clips | refetched when the edit changes, not while an edge is dragged |
| F15 | Level meters, clipping warning | PR | PARTIAL | the rendered-file check reports clipping after export; no live meter (P3) |
| F16 | Normalize / -14 LUFS | CC | FUNCTIONALLY_VERIFIED | `level`; test_loudness |
| F17 | Pan, EQ, compressor, limiter | PR | NOT_STARTED | P4 |
| F18 | Several audio tracks, solo / mute a track | PR | NOT_STARTED | tied to C08 |
| F19 | Audio crossfade at a cut | PR | FUNCTIONALLY_VERIFIED | dissolves crossfade; 15 ms micro-fades at every join |

## G. Transitions

| ID | Feature | Status | Notes |
| --- | --- | --- | --- |
| G01 | Cut, fade, dip, flash, zoom, slide, blur, light leak, swipe | FUNCTIONALLY_VERIFIED | test_transitions (each really at its cut) |
| G02 | Duration per cut, every cut at once | FUNCTIONALLY_VERIFIED | `set_transition {shot | all, dur}` |
| G03 | Not enough footage past the cut: **start at cut / end at cut** | FUNCTIONALLY_VERIFIED | iteration 5 (`export._spare`): the blend takes its frames from whichever side has them, as Premiere's alignment; a cut only when neither side has enough, said in words; player matches (joinView); test_transitions, test_restyle, joinView.test; exported on Scenario A: the fade starts at the cut and ramps over 16 frames |
| G04 | Direction, fade to white / any colour, wipes, push | PARTIAL | flash = white dip; no colour pick, no wipes / push (P3) |
| G05 | Drag a transition onto a cut | NOT_STARTED | click the dot between shots instead (P3) |

## H. Colour

| ID | Feature | Status | Notes |
| --- | --- | --- | --- |
| H01 | Brightness / contrast / saturation, per shot or all | FUNCTIONALLY_VERIFIED | test_adjust (preview and export within 1/255) |
| H02 | Looks (filters), match clips, mood per part | FUNCTIONALLY_VERIFIED | test_looks, test_match, test_moods |
| H03 | Copy / paste colour (⌥⌘C / ⌥⌘V) | FUNCTIONALLY_VERIFIED | copies all shot settings |
| H04 | Exposure, highlights, shadows, whites, blacks, temperature, tint, vibrance, sharpness, vignette | PARTIAL | warmth via mood; vignette is an effect; rest NOT_STARTED (P2/P3) |
| H05 | LUT import, curves, wheels, scopes, before / after | NOT_STARTED | P4 |

## I. Text and captions

| ID | Feature | Status | Notes |
| --- | --- | --- | --- |
| I01 | Add / edit / delete captions and titles, typed on the picture | FUNCTIONALLY_VERIFIED | test_overlays |
| I02 | Font, colour, outline, shadow, background, boldness, word art | FUNCTIONALLY_VERIFIED | one style per video |
| I03 | Position, size (drag on the picture) | FUNCTIONALLY_VERIFIED | `place` |
| I04 | Start / end on the timeline (drag both ends) | FUNCTIONALLY_VERIFIED | |
| I05 | Entrance animations | FUNCTIONALLY_VERIFIED | test_caption_templates |
| I06 | Rotate text, letter / line spacing, exit animation, per-caption style | NOT_STARTED | P3 |
| I07 | Subtitles from speech, words to check | FUNCTIONALLY_VERIFIED (macOS) | test_subtitles_switch |
| I08 | **Import SRT as captions** | FUNCTIONALLY_VERIFIED | iteration 8: `POST /api/captions/srt` (Captions tab: Add captions from a subtitle file), each cue a caption at its time and length on the shot under it, one turn, cues past the end left out and said; test_srt (+3); driven: trip.srt → 2 captions, 1 left out. Also still a voiceover script |
| I09 | **Export captions as .srt** | FUNCTIONALLY_VERIFIED | iteration 6: `overlays.srt`, `GET /api/captions.srt` (named after the video), a button in the Captions tab and after export; times as shown, cut at the video's end, place name above its line; test_srt (5); downloaded on Project 3: one caption 0:01–0:04 as on the timeline |
| I10 | Graphics (title card, map, clock, stickers…) | FUNCTIONALLY_VERIFIED | test_graphics |

## J. Keyframes

| ID | Feature | Status | Notes |
| --- | --- | --- | --- |
| J01 | General keyframe model (position, scale, rotation, opacity, volume, effect params), easing | NOT_STARTED | P3. Needs a design note first (ARCHITECTURE "Keyframes") |

## K. Effects and compositing

| ID | Feature | Status | Notes |
| --- | --- | --- | --- |
| K01 | 14 effects, strength, every shot | FUNCTIONALLY_VERIFIED | test_effects |
| K02 | Stabilise | FUNCTIONALLY_VERIFIED | test_adjust (one pan check fails on this container's ffmpeg, KI-01) |
| K03 | Effect stacking, reorder, enable / disable | NOT_STARTED | one effect per shot (P3) |
| K04 | Masks, blend modes, chroma key, adjustment layers | NOT_STARTED | need layers (C08) |

## L. Playback

| ID | Feature | Status | Notes |
| --- | --- | --- | --- |
| L01 | Play / pause, J K L shuttle, seek, scrub, frame step | FUNCTIONALLY_VERIFIED | transport.ts |
| L02 | Gapless cuts, dissolves as exported | FUNCTIONALLY_VERIFIED | two-video player |
| L03 | Preview sound = export sound | FUNCTIONALLY_VERIFIED | one mixer (`audiomix`) for both |
| L04 | Full screen | FUNCTIONALLY_VERIFIED | |
| L05 | Loop / play a range, playback speed menu, preview zoom / quality | PARTIAL | J/L speeds; no loop toggle (P2) |
| L06 | Audio scrubbing | NOT_STARTED | P3 |

## M. Projects

| ID | Feature | Status | Notes |
| --- | --- | --- | --- |
| M01 | Create (Project N), open, rename, delete with confirm | FUNCTIONALLY_VERIFIED | test_projects |
| M02 | Autosave, survives restart | FUNCTIONALLY_VERIFIED | iteration 1 restart |
| M03 | Versions (duplicate a project, restore before a step) | FUNCTIONALLY_VERIFIED | test_versions |
| M04 | Non-destructive, original footage untouched | FUNCTIONALLY_VERIFIED | by design: the board is a list of ops over source seconds |
| M05 | Empty manual project without Make | PARTIAL | a project needs clips; the timeline is filled by Make or by dragging clips in (to verify end-to-end, batch 2) |

## N. Export

| ID | Feature | Status | Notes |
| --- | --- | --- | --- |
| N01 | Export the whole edit, progress, cancel | FUNCTIONALLY_VERIFIED | test_export, test_export_frames |
| N02 | One colour description, exact length to the frame | FUNCTIONALLY_VERIFIED | test_export_colour |
| N03 | Check of the rendered file | FUNCTIONALLY_VERIFIED | test_shipcheck |
| N04 | Export a range, audio only, a single clip | NOT_STARTED | P2 |
| N05 | Resolution / fps / bitrate / format choices | PARTIAL | frame only; 1080p H.264 (P4) |

## Coverage count (iteration 1)

Counted from the rows above, not estimated (`grep -E '^\| [A-N][0-9]{2} '`):
124 rows. After iteration 4: UX_VERIFIED 13, FUNCTIONALLY_VERIFIED 63 (most
from earlier tests, read in the audit, not re-driven), IMPLEMENTED_UNTESTED 1,
PARTIAL 24, NOT_STARTED 22, COMPLETE 0. A row is one feature or a small family of them,
so these are counts of rows, not a share of "parity".
