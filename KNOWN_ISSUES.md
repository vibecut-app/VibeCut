# Known issues (open)

1. **Captions are not in a headless export.** The browser draws caption
   PNGs; the server has no drawtext. A server-only path (public website,
   benchmark) exports without words.
2. **ffmpeg 6 colour**: exports now work, but colour can be off by up to
   ~10/255 on some clips (test_export_colour); exact colour needs ffmpeg
   7+. Her Mac (Homebrew) is unaffected.
3. **A short can fall far under its target length** (10 s for 60 s on 31
   Live Photos): the picker's per-session quota limits it.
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
8. **No independent editorial critic of the rendered file** yet; the file
   check is technical.
9. **AI paths never run live** (story editor, chat, Director AI, self-check).
10. Pre-existing on main: test_dna's "cut, look and music all there".
11. Every threshold not read from data is a prior (CLAUDE.md).
