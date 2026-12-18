# My Year 2016 (KOLD) — findings

**Read:** the whole film, 0:00–5:09 (309.4 s, 1920×1012, 23.976 fps, picture
and sound), on 2026-12-17, and viewed closely the same day. Nothing was taken
from the title, the description or what is said about the film elsewhere.

**Updated 2026-12-17, after the detector was changed:** the paragraph below
describes the study's *first* reading (79 cuts). The second reading finds 181
of the 207; see "Where the pipeline was wrong" for what it now measures and
what it still misses.

**Read this first: the study's cut list for this film was wrong, and so was
everything counted from it.** The study found 79 cuts. Viewing found at least
207 hard cuts and 11 soft joins. Every one of the study's 79 is a real cut;
it missed 128 others. `breakdown.md` and `reference.json` still carry the 79
and should not be used for this film's pace, holds, returns or speed changes
until the detector is changed (see "Where the pipeline was wrong"). The
numbers on this page marked *corrected list* come from the study's own tests
rerun on the cut list as corrected by eye; that rerun is a scratch
calculation, not part of the study yet.

**How to read this page.** Every claim names what it rests on:
*measured* (a number from the file, with the chance rate where there is one),
*viewed* (I looked at the frames), *model* (Apple's on-device classifier or
attention model said so; an opinion). Nobody listened to the sound.
Confidence is high / medium / low and says how far the evidence carries.

## What was viewed

- The whole film on frames 0.75 s apart: 413 frames on 8 sheets, every one
  read.
- All 79 of the study's cuts, eight frames each.
- 133 further one-frame breaks in the study's own frame curves that it did
  not keep as cuts, six frames each: 126 are real cuts, 2 are not, 5 could not
  be told (sand over the lens at 3:42–3:44, a plane appearing at 0:56.8, stage
  lights going out at 3:37.4).
- The seven stretches still without a cut after that (45 s), on frames 0.17 s
  apart; two more cuts and the soft joins were found there.
- Every frame of 0:31.8–0:33.2, 1:05.9–1:07.1, 1:28.2–1:30.2,
  1:40.3–1:41.1, 2:10.3–2:11.7, 3:30.3–3:30.8 and 4:05.3–4:06.1; every second
  frame of 14 more passages (about 40 s), among them eight shots the study
  flagged for a change of speed.
- Twelve groups of pictures that might return, side by side, and the study's
  eight strongest "returns".

What this still is not: most of the 207 cuts were seen on six or eight frames
only, not played; no cut was heard.

## What holds, with evidence

**1. The film is cut on the beat, two beats a shot.**
The 206 hard cuts before the credits, folded on one fixed period, bunch at
0.6895 s (87.0 beats a minute; bunching 0.61 over the whole film, 0.52 to
0.77 minute by minute). The sound's own tempo, tracked without the cuts, is
87.1. 44% of the gaps between cuts are 30 to 36 frames (two beats are 33),
26% are 13 to 19 (one beat), 5% are 63 to 69 (four). The median shot is
1.29 s. The study's tests on the corrected list: within 50 ms of a tracked
beat 23% against 10% by chance (p 0.015); bunching at the beat 0.29 and the
half-beat 0.33 (both p < 0.001). It is the whole beat that carries it: folded
at half the period the bunching falls to 0.30.
*Measured on the corrected list; the cut list itself viewed. High.*
The earlier page said "long shots, cut on the half-beat, median 1.9 s". The
grid was right; the shot length and "half" were artefacts of the missing cuts.

**2. Cuts also land on hits, and the pace follows the loudness.**
29% of cuts fall within 50 ms of a hit against 17% by chance (p 0.013);
strong hits 12% against 6% (p 0.013); onset strength peaks at the cut itself
(lag −1 ms, p 0.003). Cuts per four seconds against the level: r 0.38. With
79 cuts the last three did not show. So this film is not the opposite of
In Japan; it does what In Japan does and keeps a grid as well.
*Measured on the corrected list. Medium: a hit on the beat and a beat are
hard to tell apart.*

**3. One subject is shown from several positions, cut after cut.**
At least 27 cuts keep the subject and move the camera: one waterfall in four
pictures (0:17.5–0:23.9), another in four (1:36.4–1:39.8), a man at a cliff
in five (1:52.2–1:56.1), a climb and its skyline in seven (2:35.0–2:47.3), a
crane in three (2:19.6–2:23.9), and pairs throughout (0:09.97, 0:25.3,
0:34.9, 1:04.5, 1:25.9, 1:31.9, 3:07.3, 3:12.9, 3:40.3, 4:12.8, 4:15.7,
4:23.9). The study counted none, because most of these cuts were not in its
list.
*Viewed, each on six or eight frames. High that they are there; the count is
a floor.*

**4. In the fast passages the cut is hidden in something.**
Fourteen joins viewed are not plain cuts but sit inside: a body or object
crossing the lens (0:26.6, 0:32.2, 1:30.1, 1:36.3, 1:40.9 a cloth thrown over
the lens, 1:58.3 and 1:59.1 a passing train), a whip (0:28.1, 1:29.5, 1:40.3,
1:43.1), a twisting blur (1:30.6, 1:33.3), or two frames of an unrelated blur
(1:39.8). They cluster: nine of the fourteen are in 1:29–1:44, where the film
is at its fastest (16 cuts in ten seconds).
*Viewed, most on every frame or every second frame. High.*

**5. Moves speed up into the cut.**
Seven shots viewed closely are still or slow through their middle and fast in
their last few frames: 0:26.2–0:26.6, 0:27.8–0:28.1, 0:39.1–0:41.7,
0:48.6–0:50.1, 1:28.2–1:28.7, 2:05.2–2:06.6, 2:38.8–2:40.5. In one (0:39.1)
the first 1.3 s is all but frozen and the last second is fast, which a camera
cannot do by itself; that one is a change of speed made in the edit. For the
others an accelerating pan or tilt would look the same.
*Viewed. High that the movement accelerates into the cut; medium that it is a
speed ramp, one clear case.*
The study's 11 "speed changes" are not this: nine of its eleven shots are
several shots read as one, and two it flagged (1:37.6, 1:38.4) show no change
of speed on the frames.

**6. A picture in the hand as the door into footage, once.**
1:24.7 hands drawing; 1:25.9 the finished drawing held up; the camera rushes
into it as the picture burns toward white with a colour-fringed zoom blur,
and comes out at 1:28.7 in a night scene still rushing forward and still
fringed. *Viewed, every frame. High that it is there; it happens once.*

**7. Three joins are built, not cut.**
- 1:06.0–1:06.7: a thin bright arc is drawn across a sunset; it is the roof
  edge of the tower in the next picture, which fades in under it and keeps the
  sunset as its sky.
- 2:10.5–2:11.5: a figure stands still on a roof while the city under it is
  replaced by sea and cloud.
- 3:17.6–3:18.9: a round plaza seen from straight above becomes a round rock
  in surf, by a dissolve.
Also white as the join (1:28.6, 2:51.4, 4:05.8) and a dip through dark
(1:31.5, 1:43.7, 2:57–2:58.5).
*Viewed, the three on every frame or every second frame. High.*

**8. A handful of pictures repeat as kinds, and a few shots really return.**
Kinds, each in a different place: feet hanging over an edge seen from the
wearer's eyes, eight times (0:58.3, 1:53.7, 2:02.2, 2:06.6, 2:19.6, 3:01.7,
3:04.5, 4:21.1); a figure with arms spread, five times (0:50.1, 1:02.5,
1:21.9, 1:52.2, 3:30.0); a dark figure against a bright horizon, four times;
a small picture inside black, four times (0:14.7, 0:17.1, 0:28.1, 0:48.6).
Real returns: the orange-edged tower three times from three sides (0:00.5,
1:06.6, 4:28.1, the last under the credits); the hand over the city
(0:55.4 and 3:59.1); the man on the bridge (3:08.2 from behind, 3:47.9 toward
the camera); the cliff with yellow trees (3:21.7, 3:49.1) and the jump off it
picked up 29 s later (3:50.6); the large spotted fish (2:48.7, 4:11.5).
*Viewed side by side. High.*
The study's "22 returns" is not this. Of its eight strongest, seven pair
unrelated pictures (the middle frames of shots that were really several
shots); the eighth pairs two different pictures of dunes.

**9. Every picture has its subject in the middle.**
86% of the study's shots have the eye within a tenth of the frame of one
point (0.50 across, 0.46 down). On the sheets this is one thing over and
over: a small figure, a landmark or a vanishing road in the middle of a wide,
dark-edged picture. That is also why the detector failed: pictures with one
layout look "the same" to a test of layout.
*Model and viewed. Medium for the number (it is per study shot, and those
are wrong); high for the habit.*

**10. The shape of the whole.**
0:00–0:24 titles over six slow pictures. 0:24–1:28 two beats a shot. 1:29–1:44
the fastest stretch, joined by whips and blurs. 2:02–2:47 the strictest
two-beat run. 2:47–3:00 underwater, one colour. 3:31–3:48 dark: hands, a drum,
fire, a stage, fireworks, one beat a shot. 3:48–4:27 the returns. 4:28 the
tower for 21.9 s under the credits; a coda after them at 5:03.
*Viewed; cuts per ten seconds measured on the corrected list (3 to 16).*

## Not found, or not known

- Stepped footage and barrages of single frames: none seen.
- Whether light is matched across the cut, whether the eye is held more than
  chance, graphic matches against chance: **not known for this film.** The
  study's figures (eye held 61% against 60%, graphic matches 18% against 36%)
  are from 79 of the 207 cuts, and its chance rates come from pairs of
  "shots" that were often several shots. They have to be measured again on
  the right list. Viewed, three cuts match shape or light plainly (2:07.4 two
  dark figures at the left edge of two sunsets, 2:17.0 a boulder then a cliff
  of the same outline, 3:46.6 orange fireworks into orange flames).
- Colour runs: the study found none above chance (p 0.20) on the wrong list.
  Viewed, two are plain: teal underwater at 2:47–3:00 (seven pictures) and
  orange fire and fireworks at 3:33–3:48.

## Where the pipeline was wrong

**After this was written the detector was changed and the film read again**
(2026-12-17; the rest of this section describes the first reading).
`breakdown.md` and `reference.json` are now the second reading: 181 joins
where the first had 79. Of the 207 hard cuts viewed, 182 are within two frames of
a listed join and 25 are still missed, 15 of them in the stretch of whips and
blurs between 1:29 and 2:00; one listed cut (3:43.1) is doubtful. Only 3 joins are
marked as made through a cover where 14 were viewed.

What the second reading measures, against the corrected-by-eye figures above:
median shot 1.34 s (1.29 s by eye), two beats; 41% of cuts on or just before
the beat where a quarter would be by chance, and the off-beat a little above
chance (17% against 12.5%), so "on the beat, loosely" is the fair
description, not "on the half-beat"; 12% of cuts on a strong hit against 6%
(p 0.016); a light jump at 21% of cuts against 28% between unrelated shots;
a push carried 5% against 2.5% (p 0.04) and a sideways move 6% against 2%
(p 0.002); pace against loudness r 0.36.

Three tests still say nothing true about this film, because nearly every
frame is centred and graded alike: graphic match (61% of cuts pass, and so do
56% of unrelated pairs), eye held (60% against 59%) and returns (76 listed;
about 6 viewed). Same subject from a new position is counted once where 27 or
more were viewed. Take those four from the viewing, not from the files.


1. **128 of 207 hard cuts missed.** 99 never became candidates: across a
   real cut the layout likeness stayed between 0.33 and 0.92 (the test needs
   under 0.33, or under 0.62 with a colour change of 0.5), because the
   pictures share one layout and one grade. 29 were candidates and were
   thrown out by the look across the cut (frames a few apart were "still
   alike", 0.5 or more) for the same reason.
   *What would fix it here:* a candidate that is an isolated one-frame break
   whatever its level: the step's likeness at least 0.1 under both
   neighbours, its colour change at least 0.15 and three times both
   neighbours'. On this film's own curves that rule finds 116 of the 128
   with one doubtful extra (3:43.1), and it must skip the look-across test,
   which is what rejects them now. Not tried on the other four films.
2. **1:48.98, called a strobe.** It is an eight-frame shot of a face between
   two other shots; both of its cuts are real.
3. **Shots that are several shots:** 42 of the study's 80. The worst:
   2:01.8–2:17.0 (fourteen), 2:37.5–2:59.7 (thirteen or more; reported as the
   longest shot, 22.3 s), 3:05.3–3:16.4 (nine), 0:54.2–1:04.5 (eight),
   2:17.0–2:29.4 (eight), 3:47.9–3:59.1 (eight).
4. **Holds and the longest shot:** the real long shots are the tower under
   the credits (21.9 s), two flights over the same tower (5.6 and 5.4 s) and
   the opening (5.5 s). Nothing else runs past 3.5 s.
5. **Speed changes:** 9 of 11 are merged shots (see 5 above).
6. **Returns:** 7 of the 8 strongest are wrong, 1 is a look-alike (see 8).
7. **Soft joins:** the list of 15 is mostly right where checked (0:12.4,
   1:31.5, 1:43.7, 2:57, 3:18.2, 3:38.2, 3:51.9, 3:53.4 viewed). It lists
   1:16.5 and 1:33.7 as dissolves; the first is inside one drone shot and the
   second is a twisting blur. It does not have the line-led join at 1:06 or
   the swap at 2:10.5.
8. **Not errors:** all 79 cuts the study did find are real. 0:32.16 and
   0:32.20 are one join (an object crossing the lens), as are 1:36.26 and
   1:36.39 (a pass through dark).

## Seen, with no test yet

- A cut hidden in something crossing the lens (finding 4): seven here.
- A twisting blur as the join: two here.
- A move that accelerates into the cut (finding 5): seven viewed; the count
  for the film is not known.
- The outline of the next picture drawn over this one (1:06.0).
- The world swapped around a held figure (2:10.5).
- A dissolve matched on a shape (3:18).
- One action carried across two places: a fall begun on a rock and finished
  off a platform (3:28.7–3:30.9), a jump off a cliff finished under water
  (3:51.7).
- A kind of picture repeated in different places (feet over an edge, arms
  spread).

## Weakest points

- The corrected cut list was made by one viewer from six frames a cut. A cut
  between two near-identical pictures, or one inside a blur, can still be
  missing; soft joins were found by looking, not by a test.
- The beat result was computed outside the study, on that list. The fold on a
  fixed period searched 500 periods; it is trusted because it lands on the
  tempo the sound gives by itself.
- The eye, light and graphic-match numbers are open (see "Not known").
- A fifth of the half-seconds are not heard as music by the classifier; what
  is there instead is not known.
- This is a 1080p copy; nothing here depends on that.
