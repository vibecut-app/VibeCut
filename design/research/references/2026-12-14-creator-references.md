# Creator references, measured (2026-12-14)

Numbers are in `2026-12-14-creator-references.json`. This note says what they are and how far to trust them.

## What was measured

Six public YouTube videos: the three the founder gave, and three found by search. Each was read with the repo's own readers (`media.load`, `taste/describe.from_video`, `style.py`, `techniques.read`, the on-device sound classifier and Vision). A scratch script, `measure_refs.py`, only adds arithmetic on top (percentiles, runs of quick shots, shares of seconds). Nothing of the videos is kept: no frames, sound, titles or on-screen words.

**The big limit.** YouTube refused every long video part-way (HTTP 403 after the first 3–4 MB; the yt-dlp on this Mac is six months old). So the four long videos are measured on their **opening 45–72 seconds only** (`partial: true`). Only the two shorts were read whole. Two more long videos gave no bytes at all. Read every long-video number as "how it opens", not "how it is cut".

## Per video

**edUaLEaKk8s** (founder, wide, 16 min, first 55 s read; personality_vlog). Opens on a burst: 8 shots in the first 5 seconds, runs of up to 14 shots under a second, median 0.57 s, words on screen from 1.5 s, music from second 0. Then it stops dead on one 23-second talk to camera with the music out (the one music drop-out found). All plain cuts. A face is on screen 89% of the time.

**_dLebr6lcoA** (founder, wide, 6.5 min, first 72 s read; personality_vlog). Slower and steadier: median 2.3 s, talk shots about 3.9 s, b-roll about 1.6 s, 11 jump cuts in 21 joins. Music sits under 83% of the talking. Subtitles are on 98% of the time, low in the frame, small (5% of height). One dip to black. The opening moves 2.6 times more than the rest.

**n7-R7cCDbg8** (founder, tall short, 56 s, read whole; day_reel). 61 shots, median 0.63 s, 70% under a second, five bursts. A voice runs the whole way; it is heard over 21 shots with nobody talking in them (voiceover over b-roll), and 25 joins are jump cuts. Music only 16% of the time, entering at 8 s. Text is rare (9%). Ends on a 0.4 s shot, no fade, voice to the end.

**xntz2BlTA7Y** (search: college week vlog, wide, 14 min, first 53 s read; personality_vlog). 10 shots in the first 5 seconds, then talk at about 2.6 s a shot with 14 jump cuts; b-roll about 0.5 s. Voice 83% of the time, music under only a quarter of it, with the music coming and going (7 gaps).

**faC4p0SH7I4** (search: cinematic travel film, wide, 10 min, first 45 s read; cinematic_diary). Seven shots, median 4.7 s, none under a second, 43% over five. First cut at 4.7 s. Music 72%, almost no voice, no face. Words in capitals, mid-frame, twice. All plain cuts.

**nD-xgKCM0P0** (search: fashion transition short, 12 s, read whole; day_reel as the closest label). 16 shots, median 0.45 s, an opening run of 11 quick shots, then holds of about 1.7 s. Music only (132 BPM, 60% of cuts on the beat), and 27% of joins are white flashes. A weak reference: very short, almost no views.

## By kind

| kind | n (whole) | median shot | under 1 s | over 5 s | voice | music | music under voice | talk shot | b-roll shot | face on screen |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| personality_vlog | 3 (0) | 0.67 s | 66% | 10% | 75% | 54% | 25% | 3.9 s | 0.57 s | 95% |
| day_reel | 2 (2) | 0.54 s | 70% | 1% | 54% | 54% | 58% | 0.77 s | 0.53 s | 34% |
| cinematic_diary | 1 (0) | 4.67 s | 0% | 43% | 11% | 72% | 0% | none | 4.67 s | 0% |
| chaotic_genz | 0 | | | | | | | | | |
| minimal_lifestyle | 0 | | | | | | | | | |

## What could not be measured, or should not be trusted

- **The body and ending of every long video.** Endings are null for all four. The personality-vlog shot numbers are dominated by opening teasers, so the 0.67 s median is not how those vlogs are cut after the first minute.
- **Chaotic Gen Z and quiet Korean/Japanese lifestyle**: both picks were refused outright. An NYC day-in-my-life was not attempted once the long downloads were failing.
- **Punch-ins / zooms**: the repo's rule agreed with editors 51% of the time, so it is not used.
- **How long each subtitle line holds** on the subtitled video: the reader sees one unbroken run of text.
- **Words on screen** include any text in the picture (signs, logos), not only captions; the big text size on the first video (15% of height) is probably that or a title card.
- **Cuts on the beat** came back for only two videos; the reader needs a steady tempo.
- **Kinds** are judged from the numbers and the search term, by one reader. The three "personality" videos differ a lot from each other.
- The classifier hears a song with a vocal as "singing", not voice (the fashion short reads singing on every second).
- Every threshold (voice 0.45, music 0.5, talk = voice and a face) is the repo's prior, uncalibrated. With one to three videos a kind, the medians are examples, not a distribution.

## To get the real thing

Update yt-dlp on this Mac (needs the owner's yes: it is an install), then rerun `measure_refs.py` on the same ids with the whole first five minutes. The script resumes and skips what is already in its output file.
