# Manual editor: architecture (as found, 2026-12-12)

Read before adding an editing feature. The rule from `CLAUDE.md` stands: a
turn applies small operations to the working board; nothing regenerates it.

## The edit is a turn log

- `web/backend/board.py`: the **board** is the edit. `Session.turns` is a
  log of turns; each turn is a list of **ops** (`split`, `trim`,
  `move_shot`, `drop_shot`, `set_shot`, `set_music`, `add_overlay`, …).
  The board is rebuilt by replaying every live turn from the first.
- **Undo / redo** = toggling a turn and replaying (`Session.toggle`). So an
  op must be deterministic given the board before it; any id it makes
  (`duplicate_shot`'s key) is written back onto the op so replay is exact.
- **Persistence**: `projects.py` saves the log after every mutating request
  (app middleware). Reload = replay. New fields on an op must have a default
  that reproduces old boards exactly (example: music `fade_out` absent = the
  2 s it always was; `fade_in` absent = none).
- AI and manual edits are the **same ops**. Make writes one turn; the chat
  only emits ops; hand edits are `direct` turns. Locks (`lock_scene`) are
  enforced in `board.apply` for every op, whoever sent it.

## Time

- A board is `beats` (parts) of `shots` entries: `{id, start, end, key,
  speed?, …}`. `start` / `end` are **source seconds** of the clip.
- **Timeline time** is derived, never stored: `timeline.layout(board)` gives
  each item `seq_start` / `seq_end` (edit seconds) and `src_start` /
  `src_end`. A shot lasts `(end - start) / speed` (`board.seq_dur`).
- The picture track is **magnetic** (like iMovie / CapCut's main track):
  shots play back to back; an empty space is an explicit gap entry
  (`_gap`), made by `leave_gap` deletes or voiceover lines.
- Times are floats rounded to ms in ops; export rounds seeks to the frame
  (`export._seek`). Tests assert to 1 ms.

## Audio

- `audiomix.py` builds the whole edit's sound in numpy (48 kHz stereo):
  shots' own sound with their gain / fades / speed, J / L carries, sound
  strips taken off shots, recorded voice, the music bed (in-point, gain,
  ducks, **fade in / fade out**, sfx). The preview plays this file
  (`/api/mix/{key}`) and export muxes the same samples, so preview and
  export cannot disagree on sound.
- The music is one bed under the whole edit (`board.music`), not a clip on
  a track. Its fades are linear (`audiomix.music_fades`), each held to half
  the edit.

## Picture

- `export.py` is the only re-encode: per-shot segments (scale, colour,
  effects, transitions by xfade), joined, captions drawn by the browser's
  `overlayDraw.ts` as a PNG schedule and overlaid. The player
  (`transport.ts`) draws the same numbers with CSS / SVG filters.

## Frontend

- `App.tsx` owns selection (`selected`, plus `picked` for the other shots
  of a multi-selection), the clipboard ref, keyboard shortcuts, and
  `run(ops, label)` = POST `/api/ops` = one turn. `Timeline.tsx` draws lanes
  (Video, Captions, Audio: sound strips, voice, music). `Inspector.tsx` is
  the contextual panel (Clip / Captions / Effects / Audio / Color).

## Decisions made in iteration 1

- **Paste** lands at the cut nearest the playhead (before the shot under it
  in its first half, after it in its second half). It never splits a shot:
  the magnetic track has no overwrite, and a paste that cut a shot would be
  two changes under one key. Copy = `duplicate_shot {before | after}`,
  cut + paste = `move_shot {beat, before | after}`. Both existing ops,
  extended; no new op kind.
- **Several shots deleted at once** are several `drop_shot` ops in one turn:
  one Undo.
- **Music fades** extend `set_music` (`fade_in` joins `MUSIC_KEYS`) rather
  than a new op, so the bed stays one record.

## Open architectural questions (need sarah before building)

- **Tracks / layers (C08, D06, K04)**: picture-in-picture, overlays, masks,
  blend modes and split screen need more than one picture track. Today the
  board is one magnetic storyline plus captions / graphics / sound lanes.
  Adding stacked video tracks changes `board`, `timeline.layout`,
  `export._run` (from concat of segments to compositing) and the player
  (one or two `<video>`s to N). Options are in DEVELOPMENT_BACKLOG.md.
- **Keyframes (J01)**: one model for all animatable numbers (a property =
  constant or a list of `{t, v, ease}` in shot time), sampled by one function
  shared by the player and export. Needs deciding where shot-local time
  lives across split / speed / reverse.
