# What VibeCut should take from the reference films

Written 2026-12-17 from all five films read whole, and rewritten the same day
after all five were viewed closely and the cut detector was corrected (see
`README.md`: the first version rested on a cut list that was wrong, most of
all for *KOLD*). Each item says what was measured or viewed, in how many of
the five, how sure it is, and where it would land in the code. **Nothing here
is built.**

None of this needs generated pictures. Everything is choosing, ordering,
trimming and re-timing frames the creator filmed. And none of it is a
template: each is a rule about what goes next to what, tested against the
film's own unrelated shots.

The side-by-side table is in `README.md`.

## What the five agree on (build these first)

*The PEN Story* is left out of every count below: it is stop motion almost
throughout, so it has steps, not cuts.

**1. Match the light across a cut.** In all four films made of shots a jump
in brightness at the cut is rarer than between the film's unrelated shots
(17% against 32% in *Watchtower*, 13% against 20% in *Gawx*, 21% against 28%
in *KOLD*, 24% against 31% in *In Japan*). This is the most consistent thing
measured. VibeCut already has it for vlogs: `vlog.flow` orders a scene by the
roughness of its joins, brightness included. The montage vibes and shorts
(`trendy.py`, the reel grammar) never run it. Try: the brightness step as an
ordering term there too, inside a scene. *Where:* `trendy.ops` / `make.py`
for the reel path. *Test:* `pairs.measure`'s light step over the cuts of the
exported file, against the same file with its shots shuffled.
*Confidence: high.*

**2. Keep the eye where it was.** In three of the four the point the eye is
drawn to stays within a tenth of the frame across the cut more often than
between unrelated shots (59% against 48% in *In Japan*, 48% against 41% in
*Watchtower*, 56% against 46% in *Gawx*); the fourth, *KOLD*, centres every
frame, so the eye stays put there by framing. This is why shots of a few
frames can be read. VibeCut aims its crops shot by shot (`aim.place`). Try:
when a shot is filled or cropped, aim it so its point of interest lands where
the previous shot's was, within what the picture allows; in runs of shots
under a second, prefer clips already framed there. *Where:* `aim.py`,
`make.fill_ops`, `select.hero_score`. *Confidence: medium (the point is a
model's opinion; the comparison is not).*

**3. The same subject from a new position is a cut, not a repeat.** Viewed in
three films: the temple walked back in four steps (*In Japan*), about twelve
cuts in *Watchtower* (the running child wide then close), 27 or more in
*KOLD*. The measured test
finds almost none of these, so this rests on viewing. VibeCut's rule "each
view once" (`select.one_view_each`, `same_view`) deletes exactly this
material. Try: when two or three look-alikes of one subject differ clearly in
scale, keep them as a chain in order of scale, next to each other. *Needs
sarah's yes: it relaxes "no identical shots", which is her rule.*
*Confidence: medium (viewed in three films, not counted by a test).*

**4. Hide the join in something that covers the picture.** New in the second
reading, and the largest thing the first one missed. *Watchtower* joins 33
shots through a hand, a body, a post or a cloth passing the lens (eleven of
them in 25 seconds); *KOLD* 14 through whips and blurs (nine in fifteen
seconds); *Gawx* uses one film-burn flare 19 times as its only transition;
*In Japan* does it five times through dark frames. For VibeCut the useful
half needs nothing generated: find, in the creator's own clips, the frames
where something covers the lens or the picture smears (a hand, a turn of the
camera, walking through a doorway), and treat those as free cut points, out
of one clip on its cover and into the next on its cover. *Where:* a reading
at index time (sharpness against the clip's own, `filmstudy.cuts` has it per
frame), then `select.window` and `vlog.flow`. *Test:* `covered_join` on the
export. *Confidence: high that the films do it; the detector counts it short
(24 of 33, 3 of 14, 11 of 19), and nothing is tried on her footage. A flare
laid over a cut is an effect VibeCut could draw, but that is Gawx's one
trick, not a rule.*

## How the cut sits against the music: three ways, not one

The five do not agree, and that is the finding.

| Way | Who | What was measured |
|---|---|---|
| On the accents, no grid | *In Japan* | 21% of cuts on a strong hit (14% by chance); no bunching in the beat; three shots in ten a whole or half beat long |
| On the beat and on its hits, loosely | *Watchtower*, *KOLD* | about four cuts in ten on or just before the beat (one in four by chance; p < 0.001 in both); cuts on a strong hit at twice the chance rate in both; *KOLD*'s median shot is two beats |
| Not to the music | *PEN Story*, *Gawx* | no relation to hits or beats |

**Corrected.** The first version said *KOLD* cut on the half-beat with 1.9 s
shots, and that "a fast montage on a strict grid is none of the five". The
first half was wrong: with its 128 missed cuts found, *KOLD* is cut on the
beat at a median of 1.3 s, two beats a shot. The second half still stands,
for another reason: even the two films cut to the beat put only four cuts in
ten there. VibeCut's shorts put every cut on the half-beat (`remix.quantise`,
`make.fit_beat`). None of the five is that strict.

**5. An accents mode, and a looser grid.** Snap a cut to the nearest strong
onset of the song within about ±0.2 s, land it within a frame of the onset
(the cuts sit about 30 ms after the hit begins in *In Japan* and within 10 ms
of it in *Watchtower* and *KOLD*), and leave the cut where the action put it
when no hit is near. *Where:* `make.fit_beat`, `trendy.py`;
`filmstudy/sound.py` has the banded onsets. *Test:* the same Make both ways,
each export read by `rhythm.against_chance` and `beat_phase`. *Confidence:
high that the films differ this way; untested that it looks better on her
footage.*

**6. Let the pace follow the song's loudness, in the music-led vibes.** Cuts
per four seconds track the level at r 0.45 (*In Japan*), 0.37 (*Watchtower*)
and 0.36 (*KOLD*), the three films driven by their music; not in the other
two. VibeCut holds one target shot length for a whole video. Try: shorter
shots where the song is loud, longer where it drops, with the film's spread
as the range (a tenth of shots under 0.2 to 0.7 s, a tenth over 1.7 to 2.8 s).
*Where:* `make.fingerprint`, `trendy.fingerprint`. *Confidence: medium.*

## Worth building, with care

**7. Chain pushes in one direction; never alternate.** *In Japan*'s two
strongest passages are one forward push carried through cut after cut (the
gates, the night ride). A push carried across the cut beats chance in all
four films made of shots (14% against 9%, 14% against 10%, 5% against 2.5%,
5% against 2%); a movement *reversed* at the cut beats chance in none.
*Watchtower* also pushes in on four faces in a row and then pulls back in
four steps. VibeCut's `make.punches` gives each bar's first shot a push in
and out by turns. Try: inside a run, every push the same way, and a run of
clips that already move forward placed together (`cutgrammar/flow.py` gives
the sign and rate of a zoom per clip). *Where:* `make.punches`, `vlog.flow`.
*Confidence: medium to high (four films measured, two passages viewed).*

**8. A barrage of single frames as the peak, then a held shot.** Rarer than
the first version said: *In Japan* has one, *Watchtower* five (all in its
last half minute, the last a recall of about twenty earlier shots in 46 frames
before the closing face), *Gawx* two, *KOLD* one rush into a held drawing.
The first count (13, 10 and 3) was mostly joins through a cover and animation
steps. So it is an ending or a peak, used once or a handful of times, not a
texture. VibeCut's photo-dump vibe opens shots on four stills of half a beat
each, which is ten times slower. Stills from the creator's own clips (every
Nth frame, or the index's samples) would do it; the board's shortest shot is
about 0.7 s, so it needs the server-side render a template uses. The recall
is the more usable half: at the end, one or two frames each of shots the
video already showed, then the last shot held. *Where:* `trendy.py`,
`templates.render`. *Confidence: medium (viewed frame by frame in three
films).*

**9. Stepped time in passages.** 17% of *In Japan* and 14% of *Watchtower*
is stepped footage, and in both it comes in runs, not shot by shot
(p < 0.001 in each). A creator's ordinary clip can be played as stepped time
by keeping every Nth frame. The lesson is the grouping: two to seven stepped
shots together, then back to live. *Where:* a trendy vibe. *Confidence:
high for the grouping; the proportions are two films.*

**10. Order b-roll by colour.** Shots sharing an accent colour sit together
more than chance in *In Japan* (58 against 41, p 0.002), *KOLD* (59 against
40, p < 0.001) and *Gawx* (68 against 56, p 0.011); *Watchtower* is at the
edge (p 0.05). Viewed in *Watchtower* as runs of one kind of thing or one
colour. Add the accent (`filmstudy.motifs.accent`) as one more term in
`vlog.flow`. *Confidence: medium.*

**11. Close on the picture the video opened on.** *Watchtower* ends on the
face it opens on; *PEN* opens and closes at the same house and fence; *KOLD*
comes back to its opening subject and holds it under the credits. Three of
five, each viewed. (The first version's "22 returns" in *KOLD* was an
artefact of merged shots; the return test cannot be trusted on a film whose
frames are all built alike.) VibeCut's "each view once" forbids it. As an
opening-and-ending pair only: the ending's shot may be a second moment of the
opening's clip. *Needs sarah's yes, as item 3.* *Confidence: medium that the
films do it; one pair per film.*

**12. Direction for the cut checker; the new shot detector.** As before:
`cutgrammar/flow.py` gives the camera's direction, speed, zoom and roll per
frame (known limit 2), which makes a carried or reversed move checkable in
`joins.py`. `style.learn` would read fast reference reels more truly on the
camera-compensated detector, but that detector was wrong on these five until
it was viewed against frames; put it behind a test on the calibration set
before anything reads a reel with it.

## Wait

- **A rush of short pictures into one held picture; faces pushed in on, then
  stepped back from.** Seen (see "Seen on the sheets" in the README), not
  counted. Build the test first: without a count there is no telling a
  signature from two lucky cuts.
- **Physical objects into footage; a subject travelling across laid-out
  prints.** This is *The PEN Story*'s whole method and it is made in the
  shooting, not the edit. Nothing to automate; at most a suggestion to the
  creator of what to film.
- **Environmental sound as rhythm.** Not settled in any of the five. It has
  to be heard by a person first.
- **Graphic matches.** No film's graphic-match count survived the viewing.
  Do not build on it.

## About the pipeline itself

- Run `python -m filmstudy run <slug> --file <export>` on VibeCut's *own
  exports*: the same report on a Make beside a reference says in numbers
  where the two differ (hits, grid, light at the cuts, the eye, pace
  spread). That is the cheapest honest use of this work, and the test for
  every item above.
- Every limit in `filmstudy/techniques.py` is a first guess. Five films will
  not calibrate them; the chance comparison is what keeps the counts honest
  in the meantime.
- All five have now been viewed closely, and the viewing changed the numbers
  once. Before anything is built on an item above, the claim it rests on
  should be looked at on the film's frames again (the viewer shows every
  join), not taken from the count.
