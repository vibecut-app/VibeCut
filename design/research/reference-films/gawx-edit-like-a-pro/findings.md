# How to Edit Like a Pro (Q&A) (Gawx Art) — findings

**Read:** the whole film, 0:00–7:07 (427.1 s, 1920×1080, 23.976 fps, picture
and sound), on 2026-12-17. The pipeline found 162 shots and 161 cuts. Viewing
the frames puts it at **about 190 shots and 189 cuts, at least**: the list
misses 46 hard cuts and carries about 18 that are not cuts (see "Where the
pipeline was wrong"). Times below are seconds from the start.

**Evidence words** as in `../in-japan/findings.md`: *measured*, *viewed*,
*model*. Confidence says how far the evidence carries.

**What was not used.** The maker talks through the film. His words were not
transcribed, read, paraphrased or used, and words on screen are not recorded:
this page is about how the film is cut, not what it says about editing. If the
advice he gives is wanted, a person has to watch it. Nobody listened to the
sound.

What was seen, by time, is in `notes.json` (34 notes).

## What was viewed

- **The whole film on frames 0.75 s apart:** 570 frames on ten sheets, all read.
- **Every cut the pipeline lists:** all 161, on 21 sheets of four frames
  before and four after, and the 38 it marked significant again on five more.
- **Every frame** of: all 20 warm-colour bursts a scratch search found (304
  frames), which is how the flare joins were counted; the sketchbook whip
  (125.6–127.1); the run out of black at 180.0–181.2; the reach at
  241.3–241.9; the opening (0–0.9); the two laptop joins (396.5–397.2,
  398.8–399.5).
- **Six frames around each** of 64 picture breaks that are not in the cut
  list, found by re-reading the film's frame-to-frame numbers: 46 are cuts,
  18 are not (a title leaving, a filmed screen changing, words changing).
- **Strips** of 70.9–74.4, 170.4–180.6, 206–210, 224–227, 289–294, 353.7–356.4,
  373–376, 383.5–390, 400–402, 412.7–416.7, 418.8–426.4, and four dark
  stretches (12.6–14.2, 53.2–54.9, 67.2–69.0, 115.4–116.6).
- **A per-pixel check** of every shot the pipeline calls a freeze.

**Not viewed closer than 0.75 s and their cut sheets:** the talking stretches
at 91–97, 148–152, 194–199, 298–304, 343–350 and 363–371, and most of the
room tour between its cuts. A cut hidden inside a whip or a dark pass there
would not have been found.

## What holds, with evidence

**1. A voice runs the film and the picture is cut to it.**
The on-device classifier hears speech in 89% of the half-seconds and music in
51% (26% in the room tour, 82% in the last part). But the maker stands or sits
talking to a camera on a tripod for only about 47 s, 11% of the film, in eight
stretches of 3.6 to 8 s: six on one hillside, one in a kitchen, one under a
tree. Everything else is pictures laid over the talk. The cuts are not tied to
the music: with the corrected cut list, 39% fall on a hit against 39% by
chance, and 16% on a strong hit against 13% (p 0.17). On the pipeline's own
list no point of the beat is favoured (p 0.42).
*Model for the speech share; measured for the hits; viewed for the screen
time. High that the cuts do not follow the music; medium for the 11%, which
was counted on frames 0.75 s apart.*

**2. One flare, used nineteen times, is the film's join.**
It is a single film-burn picture laid over the cut: a red field enters from an
edge, turns orange, then yellow, then one near-white frame, and the next
picture is under the yellow as it clears, often with a yellow band along the
top for one more frame. The cut sits under the white frame. Usually 6 to 8
frames (0.25–0.33 s); three are longer (157.62–158.24, 184.64–185.23,
334.75–335.38), two are doubles (101.94, 184.64), one is only a dim red glow
(116.1). Where: 74.45, 99.14, 101.94, 112.11, 116.1, 121.79, 145.52, 155.07,
157.62, 184.64, 199.49, 204.83, 226.98, 228.69, 246.00, 247.91, 334.75,
339.09, 371.41. (A twentieth sweep at 101.56 lies over a jump cut inside one
setup, and a leak crosses a shot with no cut at 394.1.) Eleven of the nineteen
fall between 74 and 200 s, about one every eleven seconds; none between 248
and 334. Four take the film into or out of the hillside. No sound mark was
measured at them: loudness inside the flare is the same as around it (median
+0.5 dB, as at random places), flare starts fall on a strong hit 21% against
13% (p 0.25), and the classifier names a whoosh at one of nineteen.
*Viewed, every frame of every one. High. Whether a flare marks a new
question cannot be said without his words.*

**3. A part begins with flare, word, flare.**
At 226.98 a flare; a red section word appears on the flare's pale frame and
stays 1.7 s over the new picture; at 228.69 a second flare takes the word off
and the part is under way. The same pair at 246.00 and 247.91. *Viewed, every
frame. High; it happens twice.*

**4. Point, then the thing.**
In the room tour (199.7–298) the maker points or reaches and the cut is to the
object, close: 210.13, 212.75, 219.8, 241.62, 257.0, 279.65, 283.5. Seven
times in 98 s. This is what the earlier "same subject" finding was reaching
for, and it is a different relation: the gesture is in the first shot, the
object alone in the second. *Viewed on cut sheets; 241.62 every frame. High
for 241.62, medium for the rest.*

**5. Jump cuts as progress.**
One setup, cut forward in time so the work advances: a drawing through four
cuts 7 to 14 frames apart (145.85–147.19), pages turning (124.25, 124.62), a
marker arriving (122.16), and a punch in and back out on the talking head
(6.88, 8.76). Fourteen such cuts were viewed (one, 271.73, at low confidence)
and not one was in the cut list. *Viewed on six frames around each. High.*

**6. The same layout, a new drawing, on an even count.**
102.94, 103.77, 104.60, 105.44: four cuts between pictures built alike, the
pencil sketch on the left and the finished drawing on the right, each 20
frames after the last. It is the only passage cut on an even count, and 20
frames is not the tracked beat (17 frames). At 213.88 one framed drawing cuts
to another in the same place. These are the film's real graphic matches.
*Viewed on cut sheets. High that they are there; five cuts.*

**7. A hand-made thing handed to a designed one, through a whip.**
125.75–128.5: a sketchbook in two hands, a smeared move, seven different
tilted grids of the drawings on white for one frame each, one grid held 11
frames, a page that whips off, a layout that slides off into a drawing.
*Viewed, every frame. High; once.*

**8. One person, three times in one frame.**
From 371.6 to 421.5 a locked-off shot of a table comes back eight times with
the maker in it two or three times over, a composite; the copies pop in at
374.79, come and go, and at 419.0 he is alone and looks up. Between its
returns: screen recordings of the edit itself, the opening's window, two dark
rooms. *Viewed on cut sheets, strips and four larger frames. High that it is
one person repeated; the earlier note took the copies for a second person.*

**9. Light is matched at plain cuts and thrown away at the flares.**
The pipeline finds a brightness jump at 19% of cuts against 32% by chance.
Eighteen of those 31 jumps are flare frames. Away from the flares it is 13 of
127 listed cuts, 10%. So the film keeps light level across its ordinary cuts
and saves the burst of light for the nineteen joins it wants seen.
*Measured, with the flare frames identified by viewing. Medium: the 46 missed
cuts were not tested.*

**10. Long takes are rarer than the list said.**
Once the missed cuts are in: median shot 1.7 s, mean 2.3 s, a tenth under
0.6 s, a tenth over 4.9 s, longest 9.7 s (a walk at 228.9 and a pan at
289.0). The "18.5 s hold" at 40.62 is seven shots. The one long quiet thing
is 172.09–180.18, eight seconds of near-black in which a camera is slowly
lit, ending in five close-ups of three or four frames. *Counted from the
corrected list. Medium: the count is a floor.*

## Not found, or no longer supported

- **Graphic matches above chance (was 9.3% against 3.6%, "the strongest of the
  five").** Of the 15 cuts labelled, 11 are flare frames compared with flare
  frames, 3 are inside the layout run at 126 s and 1 (258.93) is two shots of
  one wall. The real ones (finding 6) are unlabelled. The number does not
  stand.
- **Same subject from a new position (was 4 cuts).** None of the four is one:
  74.24 is the flare starting, 112.40 the flare ending, 188.44 two different
  objects, 315.19 an inset growing to full frame.
- **Barrages of single frames (was 10).** Nine are the flare. One is real
  (180.18). One real one was not reported (125.96, seven frames).
- **Held frames (was 14).** Two: the same wide hillside at 71.07 and 170.54.
  Add the end cards and the near-black reveal. The other ten are quiet
  locked-off live shots or screen recordings.
- **Dissolves.** The four viewed in the tour (206.75, 208.46, 224.77, 225.6)
  are continuous handheld shots; 31.07 reads as a hand opening a book in one
  shot (low confidence). None was seen on any sheet.
- **Cuts on hits or beats, colour threads (p 0.18), pace following loudness
  (r 0.12), stepped footage in passages:** not found, as before.
- **Eye held (59% against 47%, p 0.001).** Not settled either way: 29 of the
  95 cuts labelled are flare frames, where the attention point means nothing.
  It has to be asked again on clean frames.

## Where the pipeline was wrong

**After this was written the detector was changed and the film read again**
(2026-12-17; the rest of this section describes the first reading).
`breakdown.md` and `reference.json` are now the second reading: 170 shots
where the first had 162 and the viewing about 190.

- 27 cuts were added by the new rule; viewed on sheets, about 20 are real
  hard cuts in the dark footage and about 7 are not (a filmed screen changing
  its picture at 1:46.4 and four times around 2:47.5 to 2:48.8, a logo
  appearing over a shot at 5:10.9, one unclear in a dark room at 0:15.6). So
  about 26 of the 46 missed cuts are still missed.
- 14 joins are now one join each "through a cover"; 11 of them are the flare
  (of the 19 viewed), the other three (2:05.9, 2:50.5, 3:01.1) were not
  viewed as flares. The flare at 1:14.4, 1:52.1, 1:56.1, 3:04.6, 4:06.0 and
  5:34.8 is still read as cuts or a strobe.
- Still wrong: 22 freezes listed (2 real), 4 barrages (2 real), 9
  same-subject cuts of which at least 7 are a flare frame, a screen changing
  or the logo, 20 graphic matches (none confirmed), 8 dissolves.
- Unchanged in direction: cuts are not tied to the music (16% on a strong hit
  against 13%, p 0.17; no bunching in the beat), light jumps at 13% of cuts
  against 20% between unrelated shots, the eye held 56% against 46%
  (p 0.006).


Nothing under `filmstudy/` was changed during the viewing. What the frames
show should change:

1. **It has no idea of a flare.** Each one became two or three "cuts" one to
   six frames apart (34 of the 161 listed cuts lie inside a flare), plus a
   strobe or a burst of stills, a graphic match, a light jump and a texture
   switch (19 of 26 texture switches, 6 of 10 soft joins). Wanted: find a run
   of 4 to 18 frames where a saturated red-to-yellow-to-white field covers a
   large share of the frame, call it one join with one cut, and run every
   across-the-cut test on the last clean frame before and the first clean
   frame after.
2. **It misses hard cuts in dark, letterboxed footage: 46 here.** At these
   cuts the likeness between frames is 0.36 to 0.75, above the 0.33 the
   detector needs, although the frames either side are at 1.0 and the
   brightness jumps by 12 to 70. Black bands top and bottom (not detected,
   because the first shot fills the frame) and dark low-detail pictures keep
   unrelated frames alike. Wanted: bars read per shot and cropped, and a rule
   for an isolated break (likeness well under both neighbours with a real
   brightness change). The times are in `notes.json`.
3. **Its freeze test fires on any quiet locked-off shot.** It asks for a small
   mean change; a talking head on a tripod passes. Wanted: nearly every pair
   of frames identical pixel for pixel.
4. **Screen recordings read as stop motion** (384.13, 413.12), and a filmed
   screen whose content changes makes breaks that are not cuts (163–170,
   192–194).
5. **Dissolves are reported where a body passes the lens** in a handheld
   shot.
6. **A run of different single frames can go unreported** (125.96–126.21).
7. **Cards on black read as a fade-out** (421.55–427.1).
8. **Words over the picture are not read at all.** A scratch count of the red
   words gives 13 stretches, about 30 s on screen, 18 s of it in the
   sponsor's part.

## Seen, no test yet

- The flare join (finding 2) and flare, word, flare as a section start (3).
- Point, then the thing (4).
- Jump cuts as progress on one setup (5).
- Whip and smear joins: 125.75, 128.42, 181.0, 311.7, 315.1, 396.65, 399.15.
- An inset in the corner of a shot that grows into the next shot (315.1).
- A filmed screen as a way into other footage (163–170, 192–194, 396.7).
- One person repeated in a locked-off frame (8).
- Red words naming what is in the picture (78.8, 82.75, 319.2–324.1).
- A slow reveal out of black ending in a burst (172.09–181.0).

## Weakest points

- **The cut count is a floor.** Misses were found by looking for isolated
  breaks; a cut inside a whip pan or a dark pass leaves none.
- **The 11% on camera** was counted on frames 0.75 s apart.
- **Sound** was measured and classified, never heard. That the flares carry no
  sound mark is a measurement, and a person listening may hear one.
- **Why a flare is where it is** needs his words, which were not used.
- **The composite** in the last part is read from the same face and clothes
  appearing three times in a locked-off frame; how it was made is not known.
