# Reference films: how exceptional edits are built

A study of films the founder holds up as the standard, by measuring the
films themselves: every frame at the film's own frame rate, and the sound.
Nothing here is taken from a title, a thumbnail, a description or a
transcript.

**Status, 2026-12-17.** All five references are on this machine and were
read whole, picture and sound, and all five have now been viewed closely on
frames: every cut sheet of *Watchtower*, *PEN* and *KOLD*, every join of
*Gawx*, and the passages named in *In Japan*'s findings. Nobody listened to
any of them: what a sound *is* comes from a classifier.

**The close viewing overturned numbers given earlier the same day.** The cut
detector was wrong in three ways (it missed hard cuts between pictures built
alike, counted one join through a blur or a hand as several cuts, and read
animation steps as cuts). It was changed and the five were read again; the
table below is the second reading. What changed most: *KOLD* was listed with
80 shots and is 208 or more; *In Japan*'s "checked" list was short by five
cuts; most "barrages" in *Watchtower* and *Gawx* were not barrages. Where the
second reading is still wrong, the film's findings page says so, and the
viewing outranks the count.

## What is here (numbers and words only)

| File | What |
|---|---|
| `<film>/findings.md` | What holds, what doesn't, the evidence and the confidence for each claim |
| `<film>/breakdown.md` | Every shot and every cut, timestamped, with the reason each connection works |
| `<film>/reference.json` | The same, machine-readable: shots, cuts, techniques, chance rates, rhythm, sound |
| `<film>/notes.json` | What I saw on the contact sheets, by time (evidence: viewed) |
| `taxonomy.md` | 25 reusable techniques: what, why it works, the test, what it rests on |
| `recommendations.md` | What VibeCut should take from the five, by confidence |

`<film>` is `in-japan`, `watchtower-of-turkey`, `the-pen-story`,
`kold-my-year-2016`, `gawx-edit-like-a-pro`. *In Japan*'s findings also hold
the founder's six observations against the film.

## The five, side by side

| | In Japan | Watchtower | PEN Story | KOLD | Gawx |
|---|---|---|---|---|---|
| Length | 4:03 | 3:33 | 3:06 | 5:09 | 7:07 |
| Shots: counted (viewed) | 188 | 255 | 68 marks (about 9 real joins) | 182 (208 or more) | 170 (about 190) |
| Median shot | 0.92 s | 0.60 s | not a film of shots | 1.34 s (1.29 s viewed) | 1.90 s |
| Cuts on a strong hit (chance) | **21%** (14%) | **14%** (7%) | 12% (12%) | **12%** (6%) | 16% (13%) |
| Cuts on or just before the beat (a quarter by chance) | 28% | **38%** | 18% | **41%** | 29% |
| Pace follows loudness (r) | 0.45 | 0.37 | 0.24 | 0.36 | 0.15 |
| Eye stays put at the cut (chance) | **59%** (48%) | **48%** (41%) | 70% (48%) | 60% (59%) | **56%** (46%) |
| Brightness jump at the cut (chance) | **24%** (31%) | **17%** (32%) | 4% (25%) | **21%** (28%) | **13%** (20%) |
| A push carried (chance) | **14%** (9%) | **14%** (10%) | none | **5%** (2.5%) | **5%** (2%) |
| Movement carried sideways (chance) | 8% (5%) | **18%** (11%) | none | **6%** (2%) | 2% (1%) |
| Joins through a cover: counted (viewed) | 5 (5) | 24 (33) | 4 (4, not all the same four) | 3 (14) | 14, 11 of them the flare (19, all one flare) |
| Same subject, new position: counted (viewed) | 3 (1 passage) | 3 (about 12) | not meaningful | 1 (27 or more) | 9 (at least 7 are a flare frame, a screen changing or a logo; none confirmed) |
| Stepped or stop-motion time | 17% | 14% | 95% | 2% | 2% |
| Barrages of single frames: counted (viewed) | 1 (1) | 8 (5) | 2 (0) | 0 (0) | 4 (2) |

Bold = clearly different from chance (p under 0.05), in the direction shown;
for the brightness row that direction is *fewer* jumps than chance. *PEN
Story* is stop motion for 95% of its length, so its "cuts" are steps of an
animation and its rows are a description, not choices made at a join; nothing
in its column is bold for that reason. "Viewed" is my count from frames and
is the one to trust where the two differ.

Three rows of the first table are gone. *Graphic match* does not survive the
viewing in any film (in *KOLD* 61% of cuts pass the test and so do 56% of
unrelated pairs, because every frame is centred; of the cuts so named in
*Watchtower* 3 of 12 were real, in *PEN* none, in *Gawx* none). *A picture
returned to* cannot be counted on a film whose frames are all built alike
(*KOLD*: 76 listed, about 6 real). Both stay in the taxonomy as tests that
need work.

**What four or five of them share:**

- **Light is matched across the cut** in all four films that are made of
  shots: a jump in brightness is rarer at the cuts than between unrelated
  shots.
- **The eye is kept in place at the cut** in three of the four, and the
  fourth (*KOLD*) centres every frame, so it is kept in place there too, by
  framing instead of by choice.
- **The join is hidden in something that covers the picture** in four of
  five, and as a habit in two: a hand, a body or a cloth over the lens
  (*Watchtower*, 33), one film-burn flare used 19 times (*Gawx*), whips and
  blurs (*KOLD*, 14, nine of them in fifteen seconds), an object crossing the
  lens (*PEN*, 4 of its 8 real joins). This was "seen, no test yet" in the
  first reading; it is now counted (`covered_join`), though the count is
  short of the viewing in every film.
- **The same subject from a new position** was viewed in *In Japan* (once),
  *Watchtower* (about twelve cuts) and *KOLD* (27 or more). The test for it
  finds almost none of them, so this rests on viewing alone.
- **A push or a sideways move is carried across the cut** more than chance in
  four of five (it has no meaning in the fifth).

**What they do not share:** how the cuts sit against the music. *Watchtower*
and *KOLD* are cut on the beat and on its hits (about four cuts in ten on or
just before the beat, against one in four by chance); *In Japan* on strong
hits with no grid; *PEN* and *Gawx* not to the music at all. None of the five
puts every cut on a grid.

## Seen on the sheets, still no test

These were viewed and are real, but the pipeline cannot count them:

- **A rush of short pictures into one held picture** (*KOLD* 1:25.9–1:28.7;
  *Gawx* 2:06).
- **A recall of the film's earlier shots, a frame or two each, before the
  last picture** (*Watchtower* 3:23.7–3:25.8, about twenty shots in 46 frames,
  closing on the face it opened on).
- **Faces pushed in on, then pulled back from in steps** (*Watchtower*
  2:19.3–2:22.4).
- **A subject travelling across the edges of laid-out prints** (*PEN Story*
  2:04.5–2:09.6, the paper subway).
- **The same shape or bookend returned to** (*PEN*: the same house and fence
  first and last).
- **Point at a thing, then the thing** (*Gawx*, seven times).

## What is not here, on purpose

The films, every frame of them, the contact sheets and the viewer live in
a private folder outside the repository: `$VIBECUT_REFERENCE_DIR`, else
`out/reference-films/` in the checkout (git-ignored). One folder a film:

    <slug>/source/film.mp4        the film
    <slug>/study/analysis.json    everything, with per-frame curves
    <slug>/study/sheets/*.jpg     four frames either side of every cut
    <slug>/study/viewer.html      the interactive viewer

Nothing in the product reads that folder. The notes describe pictures; they
do not quote words on screen or anything said.

## How the films were got

`python -m filmstudy fetch <slug>` (yt-dlp, into the private folder). The
system's yt-dlp (2026.06) was refused part-way on every film; 2026.12.12,
installed in its own folder (`out/tools/ytdlp-venv`, git-ignored), got them.
*Watchtower of Turkey* is 720p (the 1080p file was refused twice) and *The
PEN Story* is 480p (the largest offered).

## Running it

    python -m filmstudy list                 # the films and what is on this machine
    python -m filmstudy run in-japan         # study it (about 20 s a minute of film)
    python -m filmstudy view in-japan        # the viewer, on this machine only (port 8799)
    python -m filmstudy taxonomy             # rewrite taxonomy.md
    .venv/bin/python tests/test_filmstudy.py

The viewer plays the film beside one timeline (shots coloured by kind of
time, cuts, camera movement, sound level, hits, beats), steps frame by
frame, loops a cut, and for the cut under the playhead shows what was
measured, the techniques named and why. Any technique can be picked to
jump through its instances.

## How it reads a film

One decode at 256 pixels across at the native frame rate (`filmstudy/read.py`);
every later stage reads those arrays.

| Step | Where | How |
|---|---|---|
| Camera movement | `cutgrammar/flow.py` | Phase correlation on the frame and on a 7×3 grid of cells; a shift + zoom + roll model fitted robustly; what the model can't explain is local motion. Gives direction, which `features.motion` never had |
| Cuts | `filmstudy/cuts.py` | "Is it still the same picture once the camera's move is taken out?", confirmed a few frames across; or a change that happens once in footage that holds either side (a cut between two pictures built alike). A flicker inside one shot is a strobe, not two cuts; marks a few frames apart with soft frames between them are one join through a cover |
| Kinds of time | `cuts.texture` | live / stepped (a new photograph each frame) / stop motion (pictures held) / still / flash |
| Each cut, both sides | `filmstudy/pairs.py` | movement and zoom out against in, the two frames as shapes, where their lines meet, where the eye is, the light step, blur, the nearest hit and beat |
| Composition | `filmstudy/lines.py` | symmetry, line direction, vanishing point |
| Sound | `filmstudy/sound.py` | level, hits in three bands, tempo, beats, silences, steps |
| Rhythm | `filmstudy/rhythm.py` | shot-length distribution, bursts and holds, cuts against hits (by sliding the cut list), cuts in the beat, the distance from cut to hit |
| Motifs | `filmstudy/motifs.py` | a colour carried through shots, a picture returned to |
| Names | `filmstudy/techniques.py` | the taxonomy, and which cut passes which test |
| Apple's readers | `filmstudy/hear/` | sound names and attention, on the Mac; marked as a model's opinion |

**Chance.** A technique found at a cut is also asked of 800 pairs of shots
that were never joined. What is no more common at the real cuts is reported
as the film's habit, not as a choice made at the cut. Most of what a quick
look would call "match cuts" in the first minute fails this.

**On the existing detector.** On the first minute of *In Japan*
`cutgrammar.shots.detect` finds 53 shots against 56. Held against the contact
sheets, it misses about ten cuts (it refuses shots under 0.4 s and does not
allow for camera movement) and marks several changes inside a shot (a strobe,
a screen's own picture changing). The new one is not right everywhere either:
in the layered train passage (0:03–0:09) it misses at least one hard change
(0:05.96) that the old one finds.

**A barrage of single frames** (four or more cuts no more than five frames
apart, the frames between them as sharp as the footage around) is kept as one
passage with its count, not as that many shots: counted singly, the 1.7 s at
1:26 of *In Japan* would be 30 of the film's shots and its median shot a
fiction.

**What the second reading changed in the detector, and what it still gets
wrong** (each pinned or stated in `tests/test_filmstudy.py`):

- *Added:* a hard cut between two pictures built alike. Across such a cut
  the frames stay 0.35 to 0.9 alike, so the first rule never fired; the new
  one asks for a change that stands alone in six frames of holding footage
  either side, with a colour change three times anything near it. It found 5
  more cuts in *In Japan*, 4 in *Watchtower*, 103 of the 128 missed in *KOLD*
  (one doubtful extra) and 27 in *Gawx* (about 20 real).
- *Added:* marks a few frames apart with frames between them under 0.6 as
  sharp as the footage around are one join through a cover. The two sides are
  then measured on the clean frames before and after it, not on the cover.
- *Added:* a film that is stop motion for 60% of its length or more is
  flagged, and its breakdown says its cuts are steps.
- *Still wrong:* about 25 cuts inside whips and blurs in *KOLD* and about 20
  in dark footage in *Gawx* are missed. A filmed screen changing its picture,
  and a logo appearing over a shot, are read as cuts (about 7 in *Gawx*). A
  covered join is timed at the middle of its cover, a frame or two off the
  true change. Three of *Watchtower*'s eight listed barrages are not barrages
  (a smeared rush, a stepped pull-back, a background swapped behind a face).
  The freeze test fires on quiet locked-off shots (*Gawx*: 22 listed, 2
  real). Some dissolves are false. The same-subject and return tests are as
  said above.

## Limits

- Five films. Every limit in `filmstudy/techniques.py` is a first guess; the
  chance comparison keeps the counts honest only where the cut list is right,
  and the cut list was wrong once already.
- The detector's new rules were chosen on these same five films and checked
  on the same frames; they are not tested on a film they have not seen.
- Movement is unreliable inside stepped footage; those readings carry low
  confidence and the claims about them rest on the sheets.
- On soft footage with no fine detail a zoom's rate reads low (pinned in
  the tests).
- A speed ramp made in the edit can't be told from a camera that sped up.
- What a picture *shows* comes only from my looking at sheets. I cannot
  listen: what the sound *is* comes from a classifier, and it is often wrong
  about what it names.
- A match between two *different* objects of the same shape is only caught
  as a coarse light or outline map; subtle ones will be missed.
- Single frames that share one palette are caught less surely than ones that
  change colour.
- Graphics and screen recordings changing are read as cuts.
