# In Japan (Vincent Urban, 2015) — findings

**Read:** the whole film, 0:00–4:03 (243.1 s, 1920×800, 23.976 fps, picture and
sound), on 2026-12-17. 188 shots, 187 joins: 182 hard cuts and 5 made
through a dark or covered frame. The first minute was read on its own earlier
the same day; the numbers below are the whole film's.

**Corrected the same day.** The first list had 189 cuts and I called it
checked. It was not right: viewing the other four films closely showed the
detector missing cuts between two pictures built alike, and it had missed
five here (2:08.9 a conductor near then far, 2:16.8 a snow wall to a lake,
2:40.5 a ferry to rafts, 3:17.0 a fisherman to a mountain lake, 3:23.1 one
woman to another; all five viewed). It had also counted five joins as twelve
cuts, where the picture goes dark or is lit by a strobe for a few frames
(finding 11). Every number below is from the corrected list. None of the ten
findings changed direction; several sizes moved a little. Nothing was
taken from the title, the description or what is said about the film elsewhere.

**How to read this page.** Every claim names what it rests on:
*measured* (a number from the file, with the chance rate where there is one),
*viewed* (I looked at the frames, on a cut sheet or on frames 0.75 s apart),
*model* (Apple's on-device classifier or attention model said so; an opinion).
Nobody listened to the sound. Confidence is high / medium / low and says how
far the evidence carries, not how good the idea is.

The numbers per shot and per cut are in `breakdown.md` and `reference.json`;
what was seen, by time, is in `notes.json`.

## What holds, with evidence

**1. Cuts land on the sound's strong hits, not on a beat grid.**
21% of the 187 joins fall within 50 ms of a strong hit; the same cuts slid to
random places manage 14% (p 0.010). Onset strength around the cuts peaks about
30 ms before the cut (p < 0.001). But the cuts do not bunch at any point of the beat
(beat, half, third, quarter: p 0.32 to 0.80), and only 30% of shots last a
whole or half number of beats. It is strongest in the first minute (17 of 55
cuts on a hit) and thinner later (9 of 54, 9 of 41, 6 of 39).
*Measured. High for "hits, not grid"; medium for the size of the effect.*

**2. The pace follows the loudness.**
Cuts per four seconds against the sound level: r 0.45 over the film. The
clearest single case: the level falls about 9 dB at 1:10 and the film holds a
5.5 s walk through a shop; it rises again at 1:18.7 and the cuts come back
with the train. *Measured, one case viewed. Medium.*

**3. One push carried through different places.**
A push-in or pull-out continues across the cut in 14% of cuts, against 9%
between unrelated shots (p 0.005). Two passages carry nearly all of the clear
ones, and both were viewed frame by frame:
- 1:03.5–1:10.6, the tunnel of red gates: nine cuts, every piece moving
  forward, each cut jumping further along while the forward move goes on.
- 1:18.7–1:25.5, the night ride: tracks, a tunnel, towers, a station, then
  bamboo, each new place still rushing toward the middle of the frame.

The other instances found (12 viewed) are slow drifts that happen to share a
direction; I would not call those a technique.
*Measured and viewed. High for the two passages; low for the rest.*

**4. The eye is asked to one place, and more so at the cuts.**
Across 188 shots the point the attention model picks sits at 0.50 across and
0.45 down; 72% of shots are within a tenth of the frame of it. At the cuts the
point stays put 59% of the time, against 48% between unrelated shots (p 0.002).
In the first minute alone this was not above chance; over the whole film it is.
*Model and measured. Medium: the point is a model's opinion, the comparison is
not.*

**5. Light is matched across cuts more than chance.**
A jump in brightness at the cut is *less* common than between unrelated shots:
24% against 31%. The film has both dark and bright passages, so this is a
choice of what to put next to what. *Measured. Medium.*

**6. Stepped footage comes in passages.**
17% of the screen time is stepped (hyperlapse, time-lapse, stop-go). Stepped
and flowing shots change over 48 times where the same shots in random order
would give 67 (p < 0.001); stepped shots arrive in runs of up to seven.
*Measured; several runs viewed. High.*

**7. A barrage of single frames, once, as the peak.**
At 1:26.0 the tower is shown as 30 different pictures in 40 frames, most held
for one frame, then a hard cut to a crowd. It comes straight after the night
ride of finding 3, so the fastest forward movement in the film ends in its
fastest cutting. *Viewed, every frame. High that it is there; it happens once.*

**8. Colour carries through changes of subject.**
58 shots sit in runs of three or more sharing an accent colour, against 41 if
the same shots came in random order (p 0.002). The longest is orange and red,
from 0:52 into the gates at 1:10. *Measured; the long run viewed. Medium.*

**9. Long holds mark the turns.**
12 holds (a shot three times its neighbours and at least a second). The ring
in the dark at 1:55 (5.6 s), the snow wall at 2:15 (4.2 s) and the mountain
passing from night to day at 2:55 (8.8 s) each follow a faster stretch.
*Measured; these three viewed on frames 0.75 s apart. Medium.*

**10. The same subject from a new position.**
Three cuts keep the subject and change the camera's place, against one in a
thousand by chance (p 0.002); the temple walked back in steps at 0:23–0:28 is
the viewed one. *Measured and viewed. Medium: three cuts.*

**11. Five joins made through a dark or covered frame.**
At 0:22.7 one dark frame sits between a track and a shrine; at 1:52.1 a face
fades into four near-black frames and a club is there when the light returns;
at 1:53.3 and 1:54.1 the club's own strobe light covers two changes of view;
at 3:07.4 a silhouette goes to black for five frames and opens on a window.
In each the picture is gone for one to ten frames, so no cut is seen.
*Viewed, every frame. High that they are there. Each is timed at the middle
of its cover, so its time is good to about two frames; five in a film of 187
joins is not a habit here, as it is in Watchtower of Turkey.*

## Not above chance in this film

- Graphic matches: 7 cuts, 3.7% against 2.8% (p 0.27).
- Movement carried sideways across the cut: 8.0% against 5.4% (p 0.08).
- Movement reversed at the cut: 5.3% against 4.9%.
- Centred frame to centred frame: 6.4% against 5.1%.
- No picture returns later in the film (the credits reuse pictures under a
  tint, which the reading does not count as a return).

## Where the reading is weakest

- **0:03–0:09.** Several exposures at once with quick blends. The cuts are
  soft; a hard change at 0:05.96 is not in the list. Shot counts there are a
  lower bound.
- **Movement inside stepped footage** is unreliable (the picture jumps between
  frames), so the night ride's push rates are rough; the claim rests on the
  frames.
- **Sound** was measured and classified, never heard. "A hit" is a jump in
  energy; whether it is a drum, a door or a train is not known.
- **Soft joins:** the count (10) includes flickers to black around 1:52; I
  viewed only the first three.
- **The cut list is still a detector's.** It was wrong once (see the top).
  The five added cuts and the five covered joins were viewed; the rest of the
  list was not viewed again cut by cut after the change.
- **The tracked tempo** wanders (88, 105, 131, 176 in different windows), so
  "no beat grid" could partly be a tempo the tracker lost. The hit result does
  not depend on it.
- **Two thirds of the film was seen on frames 0.75 s apart**, not cut by cut.
  The passages named above were viewed closely; the rest only that coarsely.

## The founder's six observations, held against the film

| Observation | Verdict | Evidence |
|---|---|---|
| The opening paper subway sequence | **Not in this film as described.** 0:00–0:09 is trains under a layer of angular facets. The facets are a mirrored wall that appears on its own at 3:03.7; no paper object is in any frame viewed. A paper subway sequence does exist in **The PEN Story**, at 2:00–2:12 (see that film's findings). | viewed |
| Physical objects into real footage | **Partly.** The title as a graphic, then as a rooftop sign (0:09–0:11); the tower as a skyline, then as its own metalwork in single frames (1:25.5–1:27.7). The strongest cases of this idea are in The PEN Story and KOLD. | viewed |
| Repeated zooms through different locations | **Confirmed.** The night ride at 1:18.7–1:25.5 pushes forward through five places; the gates at 1:03.5–1:10.6 do the same inside one place. 14% of cuts carry a push, 9% by chance. | measured, viewed |
| Roads and architectural lines guiding the eye | **Partly.** About a dozen of the 188 shots have a clear vanishing point (rails, the gate tunnel, arcades, corridors), and in the gates and the ride it stays mid-frame through the cuts. It is a habit of two passages, not of the film. | measured, viewed |
| Stop motion alternating with fluid movement | **Confirmed, in passages.** 17% stepped, in runs, not shot by shot. | measured, viewed |
| Environmental sound becoming musical rhythm | **Not settled.** The classifier names doors and a train before the music at 0:00–0:09 and a train horn at 2:03–2:09 where trains are on screen. No regular pulse is measured in the opening (clarity 0.05). Whether the hits are built from those sounds needs a listener. | model, measured |
