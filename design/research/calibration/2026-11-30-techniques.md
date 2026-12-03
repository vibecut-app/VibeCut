# Techniques read by rule, against editors' breakdowns

2026-11-30. `python -m web.backend.techniques` (`techniques.agreement()`).

**What was compared.** 101 reference vlogs in `taste/descriptions/`, each with an experienced editor's
breakdown (`taste/editor.py`: a model given contact sheets and the measurements, asked for the techniques the
video actually uses, each with the shot numbers that show it best). The rules in `techniques.read` see only
the measurements (shots, joins, voice, music, faces, laughter). A rule is scored per vlog: did it find the
technique, did the editor name it.

**Read this with care.** The limits were set on these same 101 vlogs, so the numbers flatter the rules. The
editor's list is a few techniques per video, not every one, so a rule finding more than was named is not
always wrong (low precision can be the label, not the rule). And the editor is a model's reading, not a
person's.

| Technique | Editors named it in | Rules found it in | Recall | Precision | Balanced | Used as |
| --- | --- | --- | --- | --- | --- | --- |
| Jump cuts | 90 | 81 | 0.89 | 0.99 | 0.9 | said plainly |
| The laughs stay in | 13 | 12 | 0.77 | 0.83 | 0.87 | said plainly |
| The music steps out | 58 | 49 | 0.78 | 0.92 | 0.84 | said plainly |
| Sound across the cut | 39 | 52 | 0.92 | 0.69 | 0.83 | said plainly |
| Plain cuts | 80 | 91 | 1.0 | 0.88 | 0.74 | said as "looks like" |
| A teaser to open | 37 | 27 | 0.51 | 0.7 | 0.69 | said as "looks like" |
| Say it, then show it | 46 | 40 | 0.57 | 0.65 | 0.66 | said as "looks like" |

**Tried and dropped** (balanced accuracy under 0.65, so the technique is listed as not read):

- Subtitles: 0.63
- One held shot to open: 0.6
- Signposts: 0.57
- The place's own sound: 0.57
- Punch in: 0.51

**Limits set from this** (in `techniques.py`): a jump-cut habit is 2 or more and 3% of joins; plain cuts are
the style at 80% of joins; a teaser is 3 or more opening shots each shorter than the video's usual shot; the
music is out under 0.5 heard and on at 0.5, and a drop-out lasts 4 s or more with music either side; nobody is
in the picture under a face share of 0.06. `TALK` 0.5, `ON_FACE` 0.15 and `LAUGH` 0.3 were not searched and are
priors.

**Where editors use each technique** (the shots they pointed at, against all shots; `techniques.contexts()`):

| Technique | In how many of the 101 | Shots pointed at | On |
| --- | --- | --- | --- |
| Jump cuts | 90 | 559 | talking to the camera (31%, 1.9x usual) |
| Plain cuts | 80 | 456 | arriving somewhere (30%, 2.7x usual) |
| Hands and details | 79 | 387 | a close detail (53%, 4.0x usual) |
| Wide, then close | 62 | 314 | arriving somewhere (37%, 3.4x usual), a close detail (28%, 2.1x usual) |
| The music steps out | 58 | 200 | talking to the camera (35%, 2.2x usual) |
| Getting-there shots | 56 | 210 | travelling between places (97%, 17.4x usual) |
| Say it, then show it | 46 | 261 | talking to the camera (32%, 2.0x usual), arriving somewhere (20%, 1.8x usual) |
| Signposts | 40 | 171 | a shot that carries words (22%, 24.9x usual), arriving somewhere (37%, 3.4x usual) |
| Sound across the cut | 39 | 223 | a close detail (27%, 2.0x usual), arriving somewhere (21%, 1.9x usual) |
| A teaser to open | 37 | 172 | the opening (98%, 10.3x usual) |
| Subtitles | 29 | 134 | talking to the camera (41%, 2.6x usual) |
| The place's own sound | 20 | 92 | talking to the camera (35%, 2.2x usual) |
| One held shot to open | 17 | 22 | the opening (100%, 10.6x usual) |
| Her thoughts on screen | 14 | 57 | the moment a part builds to (12%, 1.9x usual) |
| The laughs stay in | 13 | 32 | a reaction or a laugh (69%, 23.5x usual) |
| The story told in writing | 11 | 71 | arriving somewhere (18%, 1.7x usual) |
| Split screen | 9 | 21 | the opening (38%, 4.0x usual) |
| A goodbye to end | 5 | 10 | the goodbye (90%, 198.0x usual) |
| Punch in | 4 | 9 | talking to the camera (67%, 4.2x usual) |
| Freeze frame | 1 | 6 | a close detail (100%, 7.5x usual) |
| Timelapse | 1 | 1 | no kind of shot in particular |
