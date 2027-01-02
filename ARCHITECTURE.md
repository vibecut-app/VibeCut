# Architecture (as it runs, 2026-12-06)

Read with `CLAUDE.md` (product decisions) and `KNOWN_ISSUES.md`. This file
is the map: where a video goes from raw clips to a rendered file, and the
state of each part as audited on 2026-12-06 (protocol "Phase Zero").

## The path from raw footage to a file

```
clips (.mov/.mp4)                       POST /api/import
 └ indexer.py      media.load_index(): keyframes at 384x216, 48x27 grid,
                    thumbnails, best frame, faces / labels / sound (Mac Swift
                    helpers only), cached per clip under $VIBECUT_CACHE
 └ workflow / cut  rough cut: reject.py + trim.py -> kept windows (the "pool")
 └ /api/make       make.py, one background job:
     brief          two picks (frame, look) -> length (brief.length_for)
     fingerprint    house.py / PRIOR / a reel or recipe's numbers
     plan           select.py picks moments; beats.py (tall/wide) plans
                    chapters setup -> steps -> payoff; vlog.py orders scenes
     music          bed.candidates: own folder > free catalogues + song
                    library > composed pack; remix.rank_from ranks;
                    make.fit_beat puts scene changes on phrases / beats
     words          make.plain_lines / caption memory / (key) the writer
     tastepick      taste model weighs one-change versions (taste/)
     -> ONE turn of board ops (board.py): choose_option snapshot, set_music,
        set_look, overlays, fills, pushes ... (undoable, replayable)
 └ timeline.layout(board)   the single source of truth for edit time
 └ /api/export     export.py: each shot rendered by ffmpeg (seek, scale,
                    colour to one description, fit/aim, colour, effects),
                    joined by stream copy, captions drawn by the BROWSER as
                    PNG frames (ffmpeg here has no drawtext), sound from
                    audiomix.render (the same numpy mixer the preview plays)
 └ /api/export/{id}/check   shipcheck.py + cutgrammar/rendered.py: reads
                    the rendered file once and holds it against the plan
```

`bench/e2e.py` drives exactly this path headless and measures the file
independently (see `BENCHMARKS.md`).

## Why the edit is the way it is (2027-01-02)

```
AI editor (editorial.py) -+
cut plan (cutplan.py)    -+-> checks against the files -> ONE board
free rules (beats/vlog)  -+                                | board.intent  the video
                                                           | beat.intent   a scene
   song search, tempo, in-point  <-- feel, like, enters ---+ entry.intent  a shot
   mixer (preview = export)      <-- silences, level ------+
   captions                      <-- how many, where not --+
   self-check                    <-- the whole brief ------+
                                                           |
every later turn -> who is it (Turn.by) -> intent.screen --+--> lands, or is refused with a reason
   (beat, Smoother cuts, editor pass, self-check,          |
    profile, tools, her hand)                              +--> GET /api/intent: storyboard + every change
```

One vocabulary, three writers, one gate. `web/backend/intent.py` holds the
fields, who reads each (`CONSUMERS`), the order of authority and the record.

## Component status (audit 2026-12-06)

Verified = exercised end to end on real footage in `bench/e2e.py`, or by a
discrimination test on synthetic media that passes here.

| Component | Status | Evidence |
| --- | --- | --- |
| Import / index (Linux) | Working, verified on 31 real clips | bench: 31/31 indexed |
| Faces, labels, sound classes, speech, places | **Mac only** (Swift helpers); on Linux these readings are absent and the rules fall back | test_habits / test_techniques / test_remix fail off-Mac |
| Rough cut (reject / trim) | Working, insufficiently tested; thresholds are priors | 31 kept, 160 s -> 91 s |
| Make (rules path) | Working, verified on real footage (wide + short) | bench |
| Beat / phrase fitting | Fixed 2026-12-06; verified on the file | scene changes 0.3 ms median off beat |
| Music bank: library (127 songs) | Working, verified: downloads, analyses, picked, in the file | bench: song correlates in 89-100% of the file |
| Music bank: Openverse / ccMixter | Working on her Mac; **blocked** in the cloud sandbox | proxy 403 |
| Music bank: composed pack | Working; now usable (songs loop) | test_music_cover |
| Song ranking | Rule-based (tempo, energy shape, tags, timbre, clipped master); learned chooser untrained | test_songs, test_musicfit |
| Mixer / loudness | Working, verified on the file: -14.3 LUFS, true peak -1.1 dBTP | bench |
| Export (ffmpeg 7+, Mac) | Working | suite |
| Export (ffmpeg 6, Linux) | **Was broken (every export), fixed 2026-12-06**; colour within ~10/255, not exact | test_export passes, test_export_colour fails |
| Captions in export | Drawn by the browser only: a headless export has none | bench reports them as left out |
| Rendered-file check (shipcheck) | Working, verified (found real defects) | bench |
| Taste model / tastepick | Working (logistic, 54 numbers); trained on her Mac | test_taste_model |
| Learned song chooser (taste/musicfit) | Built, **untrained** (collector output pending) | — |
| AI paths (story editor, chat, Director AI, self-check) | Partially implemented: stand-in tested only, never run live | CLAUDE.md |
| `deep_learn.py`, `emotional_analysis.py`, `moment_detector.py`, `graphics_finder.py`, `animation_generator.py`, `intelligent_editing.py`, `apply_*`, `smart_graphics.py`, `series_learner.py`, `script_generator.py`, `platform_adapter.py`, `LearnVibe.tsx`, `BlueprintViewer.tsx` | **Placeholder** (fixed values). `vibes.py` calls `deep_learn.from_style` when a vibe is learnt, so its "blueprint" is not a measurement | grep, spec section 15 |
| Independent critic (editorial) | Missing as a separate agent; shipcheck is technical only; taste model scores plans, not files | — |
| Candidate generation + revision loop | Partial: tastepick weighs one-change versions; the visible-agent branch (unmerged) does up to 5 checked changes | — |
| Preference pairs store | Partial: prefer.py pairs from her picks; no unified store with provenance | — |
| CI | Missing: tests are scripts run by hand | — |

## Where the agents of the protocol map

| Protocol agent | Here |
| --- | --- |
| Orchestrator | `make.start` job + `app.py` endpoints (no separate process) |
| Footage analysis | `indexer.py`, `cutgrammar/`, Swift helpers |
| Music | `bed.py`, `remix.rank_from`, `cutgrammar/music.py`, `songlibrary.py` |
| Editorial | `select.py`, `beats.py`, `vlog.py`, `make.py`, `story.py` (AI) |
| Execution | `board.py` (ops), `timeline.py`, `export.py`, `audiomix.py` |
| Critic | `shipcheck.py` + `rendered.py` (technical), `taste/` (plan-level), `bench/e2e.py` (independent file measures) |
| Learning | `taste/`, `prefer.py`, `habits.py`, `captionmem.py` |
| Testing | `tests/` (scripts), `bench/` |
