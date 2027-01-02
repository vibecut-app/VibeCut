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
- **2026-12-06 Picker lines follow what the vector is**: Vision's
  embeddings and the colour histogram (no Vision) get different "same
  shot" lines (0.95 for histograms, measured: unrelated pairs median 0.74,
  p90 0.93, near pairs 0.98); the score floor is never above the shoot's
  own 25th percentile, so a shoot is never mostly "too weak".
- **2026-12-06 The shipped file's peak is measured, not the mix's**: AAC
  rings past a mix kept at -1.5 dBTP, so after encoding, a file past -1
  dBTP is re-encoded lower. Quieter beats crackle; two-pass levelling is
  the next step.
- **2026-12-06 The benchmark exports through the real app** in a headless
  browser, so captions are checked as she would get them; no server-side
  text renderer was added (CLAUDE.md: don't move text rendering server-side).
- **2026-12-06 A title is held for its reading time** past a short hook,
  and its date line only when the clips are all one day; a caption names a
  time of day only when its shots share one day and one time of day.
- **2026-12-07 A short of her own is not cut on a metronome**: the hook
  and scene changes land on the beat counted from the drop; the shots
  inside take lengths by what they show (`make.loosen`). This replaces the
  2026-10-18 prior "filler on the half-beat grid" for Make's shorts, on the
  critic's reading of 50 pro shorts (20% of lengths on the grid); a copied
  reel keeps every cut on the grid, and `VIBECUT_LOOSE=0` is the old cut.
- **2026-12-07 VibeCut levels its own mix** (numpy limiter, ffmpeg only to
  measure), replacing ffmpeg's one-pass loudnorm; the file's own peak is
  still measured after encoding as a backstop.
- **2026-12-07 A blend may lean to one side of its cut**: when one shot has
  no footage past the cut, the other side takes the whole blend (it then
  starts or ends on the cut) rather than becoming a cut. Under 4 frames in
  all it stays a cut and says so.
- **2026-12-07 (cycle 5) Taken back: a short changing scene on a plain cut**
  (cycle 4). It rested on a misreading (the critic never saw the swipes);
  read properly, the same short scored better with them. A look's
  transitions stay as the look sets them.
- **2026-12-07 The shipped file's overshoot is dipped where it happens**,
  not taken off the whole file (replaces 2026-12-06's "re-encoded lower").
- **2026-12-07 A swipe is read as a cut at its middle** (`style._wipes`),
  in the file reader as on the board (`describe.READ_BLENDS`), so a
  reference reel's slides and our exports read alike. A whip pan that ends
  on a new picture reads as one too.
- **2026-12-07 The old 54-number scorer stays the critic and stays in Make**;
  the taste network is reported beside it. Neither beat the other clearly
  on unseen creators (long: 91 vs 93 known, 58 vs 53 new damage; shorts
  level). The network's own rule (sarah, 12-03) stands: it takes over once
  it beats today's model on her marks.
- **2026-12-07 The file check, not the critic, gates a damaged file.** On 8
  damaged copies of the benchmark short the critic never scored lower (on
  the wide, only the picture damages) (it
  reads style: pace, order, joins), so a benchmark "pass" needs the file
  check clean; the critic's number only ranks edits that are whole. Teaching
  the critic damaged files is open (TASKS).
- **2026-12-07 The beat sheet stays the default for now**, although on the
  London benchmark the scene grammar (`VIBECUT_BEATS=0`) scored 7.74 against
  3.04, and a plain even cut 6.53 (cycle 9). The beat sheet was chosen on
  her 115-clip shoot, where it scored -9.1 against -12.1; one 31-clip
  shoot of Live Photos doesn't overturn that. Decide on more shoots
  (TASKS next 0).
- **2026-12-07 (cycle 18) A plan is read with each clip's frame-rate
  motion.** This is a second decode per clip (`media.load` at 48x27), against
  the rule that pixels are touched once, taken because the index's
  once-a-second motion didn't rank shots the way the file's reader (the one
  the pros were read with) does, and Make's taste pick and the editor pass
  choose by it. Read once per clip at Make and kept on disk (shared with the
  montage cuts' cache), so a later Make costs nothing; `VIBECUT_FINE=0`
  turns it off. The editor pass stays off: closer, still a loss.
- **2026-12-07 (cycle 19) Each clip's frames are kept small on disk
  (`inner_frames.npz`, short side 32, every frame)** so a plan can be drawn
  as the file will show it, crop and all, without decoding again: about
  0.45 MB for a 3 s Live Photo, so roughly 3 MB a minute of footage. The
  editor pass stays off although it now raises the file: at its budget it
  barely tries anything, and with time it adds 1.5-2 minutes to a Make.
  Make it fast first (TASKS next 0).
- **2026-12-07 (cycle 20) The editor pass is on by default, with 15 s.** At
  15 s it raised the London file on both judges in both grammars and added
  6-17 s to a Make; at 6 s it barely tried. One shoot is thin evidence, but
  the pass only keeps a change the file's own reader scores higher, it is
  one undoable turn, and `VIBECUT_AGENT=0` turns it off.
- **2026-12-07 (cycle 21) The editor pass keeps the scene changes on the
  beat.** It trims by whole beats and keeps no change that moves a later
  scene change off its beat, on every format. It stays on for shorts and
  vlogs alike: on London it raised the file on both judges in all four
  cases. The benchmark's music gate leaves out stretches where the edit
  steps the music out on purpose; its 0.3 / 80% limits are unchanged.
- **2026-12-07 (cycle 22) A vlog's loud places are turned down to the
  rest, and kept on although both judges read lower.** On the two runs with
  an unchanged edit the only readings that moved were the beat the reader
  could now hear and the lengths it then found on it: the judges were
  flattered by music too buried to hear. A 30 dB jump at a cut is one of the
  amateur tells the product promises to remove, and the song is now in the
  file where it should be. The cuts sitting on the beat are the next fix
  (TASKS next 0). `VIBECUT_PLACE=0` turns it off.
- **2026-12-07 (cycle 23) A vlog's teaser keeps its whole-beat glimpses.**
  Loosening them (`vlog.loosen_teaser`) lowered the share of lengths on the
  grid as asked, but lost on the default grammar (beat sheet, pass on and
  off) and on tall, winning only on the scene grammar. The switch stays
  (`VIBECUT_TEASE_LOOSE=1`) until the pros' own teasers say whether their
  glimpses are even.
- **2026-12-07 (cycle 24) The critic reads lengths on the beat above
  chance.** A raw share compared our heard beat (27% chance) with pros
  measured on the blind 0.5 s grid (16%). Changing a judge moves every
  past number, so the cycle 22/23 files were re-scored with it (BENCHMARKS)
  and the old model is in git. The teaser stays as it is.
- **2026-12-07 (cycle 25) A vlog's holds read movement at frame rate.**
  The clips are now read (inner.py) before planning, every vlog Make, not
  only when the taste pick or the pass will run; the same read, so no new
  cost on a Make that runs either (all of them by default). Ranked onto the
  index's scale so the thresholds keep their meaning.
- **2026-12-07 (cycle 26) Jump cuts at Make stay off.** Built so the
  switch can be tried on a shoot with talk; on London's b-roll both judges
  scored them lower even where the file read them.
- **2026-12-07 (cycle 27) Jump runs stay off too.** The pros' quiet jumps
  are quick runs inside a long take; on London's five long takes such runs
  scored far lower on both judges. The default Make is unchanged; the
  switch (`VIBECUT_JUMP=2`) waits for a shoot with more long takes.
- **2026-12-08 (cycle 31) A thin shoot has no quality floor.** With 5
  usable moments or fewer, every one of them plays: the video is short of
  any length anyway, and the floor only took out a clip she filmed. A
  9 s export is judged as a short (it scored better that way on both
  judges); read as a long vlog it scored lower, which a three-join video
  can't fairly be judged on. Shoots of 6 or more keep the floor.
- **2026-12-31 (editing R&D) Four rules kept, each with its own switch.**
  Shake measured from 20 to 40 where the whole clip moves; every stop before a second look at one; a
  laugh kept whole; a sentence not cut into. Five others were tried and
  dropped (EXPERIMENTS). The taste model and its weights are unchanged, and
  so is the beat sheet as the default, though the scene grammar agrees more
  with the one hand edit we have.
- **2026-12-31 No more paid teacher labels as they are.** The judge mostly
  prefers the cut with more shots a minute; pairs would have to be matched
  on pace first, and people's answers are worth more.
- **2027-01-01 Off the Mac, colours alone never call two clips the same.**
  A colour histogram says how much of each colour there is, not where. The
  one rule is now `web/backend/lookalike.py`: same colours, filmed close
  together, and light and dark in the same places; no layout to read = not
  the same. It misses most real retakes (23 of 26 on her Mac, against
  Apple's print) and that is the side chosen: a shot seen twice costs less
  than a clip lost. Replaces the 2026-12-31 histogram line (16 of the 32
  pairs it caught were clearly different). Vision's own rule is unchanged.
- **2027-01-02 Intention lives on the board, not in a plan beside it**
  (`web/backend/intent.py`). The AI editor, a cut plan and the rules write
  the same few fields on `board.intent`, `beat.intent` and `entry.intent`; a
  field exists only if something reads it (`CONSUMERS`, checked by
  `tests/test_intent.py`). Absent = nobody decided it, and the old behaviour.
- **2027-01-02 Protection is checked where every change lands** (`Session._play`
  -> `intent.screen`), by comparing the board before and after, not in each
  feature: a new automatic step is held without knowing about it. Steps that
  search (editor pass, Smoother cuts, length) also plan around it, so they
  spend their tries elsewhere.
- **2027-01-02 Who did it decides what may change** (`Turn.by`): impossible >
  her hand > what she asked for in general (profile, a tool) > the plan's
  protected moments, opening, ending > its guidance > an automatic step's
  wish. Turns saved before this have no `by`: not held, not marked, so they
  replay to the same board.
- **2027-01-02 Silence is named by shot, not by second**: the plan says which
  shots play without the song and `intent.mix` works out the seconds each
  time, for preview and export alike, so a pause stays on its shot when an
  earlier one is trimmed.
- **2027-01-02 Few words is the default** (`intent.fewer`): about one line
  every 15 s, lines that tell a time, a place or her own words first, stock
  phrases never. Reversible: a plan's `words: some`, or `FEW_EVERY_S`.
