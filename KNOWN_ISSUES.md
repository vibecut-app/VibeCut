# Known issues (open)

1. **Captions need a browser to export.** The browser draws caption
   PNGs; the server has no drawtext. The benchmark drives a headless
   Chromium (`--ui`); a server-only path without one exports no words.
2. **ffmpeg 6 colour**: exports now work, but colour can be off by up to
   ~10/255 on some clips (test_export_colour); exact colour needs ffmpeg
   7+. Her Mac (Homebrew) is unaffected.
3. **A short of a thin, mixed shoot is ~17 s, not 60** (31 Live Photos
   over three weeks): the short's pace (0.7-1.2 s a shot) and look-alike
   rules leave that much; stretching shots to fill was tried and rejected
   (EXPERIMENTS).
4. **Song masters with clipping** still crackle slightly when chosen
   (3 notes on the short); they now rank last but aren't excluded when
   nothing else fits.
5. **A looped song** repeats a stretch on its bar lines; musically fine for
   beds, audibly repetitive for songs with lyrics or a strong melody over
   long videos. Looping is a fallback, penalised in ranking.
6. **Placeholder modules** in live paths: `vibes.py` stores a
   `deep_learn.from_style` "blueprint" with fixed values. Others unused.
7. **Mac-only readings** (faces, labels, sound classes, speech, places):
   on Linux the rules fall back; a hosted version picks worse moments.
8. **The file critic is the taste model** (`bench/critic.py`), trained on
   87 pro vlogs vs damaged copies: a first measure, not a judge of beauty.
   On Linux it reads without Vision, which lowers label-based readings.
9. **AI paths never run live** (story editor, chat, Director AI, self-check).
10. Pre-existing on main: test_dna's "cut, look and music all there".
11. Every threshold not read from data is a prior (CLAUDE.md).
12. **Make differs run to run**: the taste pick's variants depend on hash
    order, so the same clips can end on a different shot (test_make
    checks what the reply promises instead of one ending).
13. **A hot song costs loudness**: when the encoded file peaks past -1
    dBTP the sound is turned down whole (`audiomix.ship_peak`); the wide
    benchmark came out -15.8 LUFS, and the file check says the file is
    quieter than its mix.
14. **Shorts cut on the grid too evenly** and the wide vlog's grammar
    readings sit far from pros' (critic; see TASKS).
15. **One stray frame at one cut** (wide benchmark, shot 11 to 12), not yet
    traced.
