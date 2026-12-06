# Decisions

Architecture decisions with their reason. Product decisions are in
`CLAUDE.md`; this file is the engineering record.

- **2026-12-06 A song shorter than the video loops, on its bar lines.**
  Silence (or a song stopping mid-bar) is worse than repetition. The loop
  needs the track's beat grid, so `set_music` carries `grid` {bpm, phase}
  in track time (`board.MUSIC_KEYS`), and `audiomix.extend` is the only
  place it happens, so preview and export agree. A song that plays
  through still wins (`LOOP_PENALTY`). Reversible: drop `loopable` from
  `rank_from`.
- **2026-12-06 ffmpeg 6 support by feature detection**, not by pinning
  ffmpeg 7: a server image is more likely to ship 6. `export._one` asks
  ffmpeg whether `format` takes colour options.
- **2026-12-06 The mix is scaled under full scale before levelling**
  (`audiomix.safe_peak`), soft-kneed when not levelled. Hard clipping a
  sum and then normalising bakes the flat tops in.
- **2026-12-06 Clipped masters are an ingestion measurement**
  (`music.clipped_rate` in the cached features), used as a ranking
  penalty and a soft filter, never to delete a song.
- **2026-12-06 Scene changes win over phrase length** when footage is too
  short to stretch: a scene is rounded down to a whole beat. The song's
  in-point moves to a later bar instead of being clamped to 0.
- **2026-12-06 The benchmark measures the file**, not the plan: success
  is what ffmpeg and the file check read back from the export.
- **2026-12-06 The song library branch (`claude/project-thread-df9axz`,
  sarah's) is merged into this work**: it is the music bank the protocol
  asks to repair, and the cloud sandbox can reach it (GitHub) when it
  can't reach Openverse.
