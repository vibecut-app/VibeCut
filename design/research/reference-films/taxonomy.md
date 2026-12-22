# Editing techniques found by the film study

*Written from `filmstudy/techniques.py`. Each technique is named only where its test holds on a film's own frames or sound. The limits are first guesses, to be calibrated across the reference films.*

## Cut on a hit

The picture changes on the same instant as a strong sound: a drum, a door, a clap.

**Why it works.** The ear confirms the eye. The cut feels caused by the sound rather than chosen by an editor, so even a hard change of place reads as intended.

**Named when** a strong onset (top third by strength) within 50 ms of the cut.

**Rests on** motion, audio. `cut_on_hit`

## Movement carried across the cut

The camera is moving the same way, at a similar speed, on both sides of the cut.

**Why it works.** The viewer's eyes are already travelling in that direction; the new shot arrives moving with them, so the change of content hides inside one continuous gesture.

**Named when** both sides move faster than 0.08 frame widths a second and their directions agree (cosine >= 0.7).

**Rests on** motion. `movement_carried`

## Movement reversed at the cut

The camera moves one way out of the cut and the opposite way into it.

**Why it works.** A deliberate collision. The reversal is felt as an accent, which is why it tends to sit on a strong beat.

**Named when** both sides moving, directions opposed (cosine <= -0.7).

**Rests on** motion. `movement_reversed`

## A push-in (or pull-out) carried through places

The outgoing shot is pushing in and the incoming shot is pushing in too, somewhere else.

**Why it works.** Scale change is the strongest motion cue there is. Keeping its sign and rate across a cut makes separate places feel like stations on one move forward.

**Named when** zoom of the same sign and at least 0.12 a second on both sides.

**Rests on** motion. `push_carried`

## Graphic match

The last frame and the first frame share a shape: the same pattern of light and dark, or the same outlines, in the same place.

**Why it works.** For a few frames the new picture is read as the old one transformed. The mind compares the two things that share the shape, which is how a cut makes a comparison without a word.

**Named when** the two frames' coarse light maps or edge maps correlate at 0.45 or more while their colours say they are different pictures.

**Rests on** still. `graphic_match`

## Eye held in place

The thing looked at before the cut and the thing to look at after it are in the same part of the frame.

**Why it works.** It takes a viewer a few frames to find the subject of a new shot. If it is already where they are looking, a shot of four frames can still be read; this is what makes very fast cutting legible.

**Named when** Apple's attention centre moves less than 0.10 of the frame across the cut.

**Rests on** still, apple vision. `eye_held`

## Leading lines carried on

Both frames have slanted lines meeting at a point (a road, a corridor, rails), and the two points are in the same place.

**Why it works.** Perspective lines pull the eye to where they meet. Two shots that meet at the same point are entered the same way, so a road can turn into a corridor without the eye leaving its track.

**Named when** a vanishing point found in both frames, less than 0.12 of the frame apart.

**Rests on** still. `lines_held`

## Centred frame to centred frame

Both frames are symmetrical about the middle.

**Why it works.** A centred, symmetrical frame has one obvious place to look. A run of them can be cut at any speed.

**Named when** left-right symmetry of 0.5 or more on both sides.

**Rests on** still. `symmetry_held`

## Whip out of the shot

The outgoing shot ends in a fast, smeared move and the cut sits inside the smear.

**Why it works.** Motion blur removes the detail a viewer would use to notice the join.

**Named when** outgoing camera speed of 1.2 frame widths a second or more with the last frames less sharp than the shot's usual.

**Rests on** motion. `whip`

## A join made through a cover

Something fills or smears the frame for a few frames (a whip, a body or a hand passing the lens, a flare) and the next shot is there when it clears.

**Why it works.** For those frames there is no picture to compare, so the change of place is not seen as a cut. What covered the lens seems to have carried the viewer.

**Named when** two or more breaks no more than five frames apart, with the frames between them less than 0.6 as sharp as the footage either side.

**Rests on** motion. `covered_join`

## Smash in light

A cut from a dark frame to a bright one, or the reverse.

**Why it works.** The pupil's own reaction makes the cut physical. Used on a downbeat it is a visual drum hit.

**Named when** mean brightness steps by 60 or more (of 255) at the cut.

**Rests on** still. `smash_light`

## Stepped time against flowing time

A cut between a passage where every frame is a separate photograph (hyperlapse, timelapse, stop motion) and footage played as filmed.

**Why it works.** Two kinds of time. Stepped footage compresses and feels mechanical; live footage breathes. Alternating them resets attention the way a change of instrument does.

**Named when** one side of the cut is a stepped or stop-motion shot and the other is live.

**Rests on** motion. `texture_switch`

## Flash frame

A shot of one or two frames.

**Why it works.** Too short to read, long enough to feel: it works as punctuation, not as a picture.

**Named when** a shot of two frames or fewer.

**Rests on** motion. `flash`

## Same subject, new position

Both sides of the cut show the same thing, from nearer, further or the side: a jump cut, a punch-in or a step back.

**Why it works.** The subject stays; only the viewer moves. A run of these walks toward or away from a thing in steps, which gives a single place the energy of a montage.

**Named when** the two frames' outlines correlate at 0.45 or more and their colours are close (histogram step under 0.3), so it is the same scene rather than a rhyme between two.

**Rests on** still. `same_subject`

## Stepped time (hyperlapse, timelapse)

A shot in which each frame is a new photograph of a continuing place.

**Why it works.** It travels a long way or a long time in a second while staying sharp, so it can carry geography that live footage would need half a minute for.

**Named when** inside the shot, consecutive frames are typically less alike than 0.78 after the camera's own move is removed, with no repeated frames.

**Rests on** motion. `stepped_time`

## Stop motion / held cadence

A shot whose pictures are each held for two or more frames.

**Why it works.** The stutter reads as handmade. Against smooth footage it marks the passage as a different register: a title, a joke, an object brought to life.

**Named when** at least 30% of the shot's frames repeat the one before, in runs of a regular length.

**Rests on** motion. `stop_motion`

## Held frame

A shot that is one picture, not moving.

**Why it works.** After fast cutting, stillness is the loudest thing available.

**Named when** at least 90% of the shot's frames repeat the one before.

**Rests on** motion. `freeze`

## Speed change inside a shot

The movement in a shot becomes several times faster or slower part-way through.

**Why it works.** A ramp lets one shot both show a thing and get out of it quickly; the fast part usually leads into the cut.

**Named when** camera speed in one third of a live shot is at least 4 times the speed in another, on a reading the flow can be trusted for. This cannot tell a ramp made in the edit from a camera that really sped up..

**Rests on** motion. `speed_change`

## Burst

Four or more shots in a row of half a second or less.

**Why it works.** Past a certain rate the shots stop being read one by one and are felt as a texture. It raises the pulse and makes the next long shot land.

**Named when** a run of at least four consecutive shots each 0.5 s or shorter.

**Rests on** motion. `burst`

## Held breath

A shot at least three times as long as the shots around it.

**Why it works.** Pace is only felt as change. The hold is where the film lets the viewer look.

**Named when** a shot of a second or more that is at least 3 times the usual length of its eight neighbours.

**Rests on** motion. `hold`

## Strobe

One shot interrupted by single frames of another look, back and forth.

**Why it works.** Flicker is felt in the body before it is read. Editors use it for titles and drops.

**Named when** two cuts at most 8 frames apart where the frame before the first and the frame after the second are the same picture.

**Rests on** motion. `strobe`

## A barrage of single frames

A second or two in which every frame, or every few frames, is a different photograph, usually of one subject from many angles.

**Why it works.** No single picture can be read, so the subject is felt as a whole: its texture, its scale, the fact of being surrounded by it. It is the fastest thing an edit can do, and it makes whatever follows feel calm.

**Named when** four or more cuts in a row no more than five frames apart, the frames between them as sharp as the footage around.

**Rests on** motion. `photo_burst`

## A chain of pushes

Three or more shots in a row that all push in (or all pull out).

**Why it works.** The move becomes the subject. Each location is one step deeper along the same line.

**Named when** three or more consecutive shots whose own zoom is of one sign and at least 0.12 a second.

**Rests on** motion. `push_chain`

## A colour carried from shot to shot

Three or more shots in a row, of different subjects, share one strong accent colour.

**Why it works.** Colour is read before content. A red detail in each of five shots makes them one phrase, and lets the editor change subject, scale and place without the sequence falling apart.

**Named when** three or more shots, with at most one shot between them that lacks it, whose strongest saturated colour (covering at least 3% of the frame) is the same or a neighbour on the colour wheel; held against the same shots in random order.

**Rests on** still. `colour_thread`

## Dissolve, dip or fade

One shot becomes the next over several frames.

**Why it works.** It says time has passed, or lets two pictures be seen as one for a moment.

**Named when** cutgrammar.style.transitions finds a blend, a dip to black or a flash at the join.

**Rests on** motion. `soft_join`

## The limits

| limit | value |
|---|---|
| `carry_cos` | 0.7 |
| `carry_speed` | 0.08 |
| `zoom_rate` | 0.12 |
| `shape_light` | 0.45 |
| `shape_edge` | 0.45 |
| `same_colour` | 0.3 |
| `eye_near` | 0.1 |
| `lines_near` | 0.12 |
| `whip_speed` | 1.2 |
| `whip_sharp` | 0.7 |
| `hit_near` | 0.05 |
| `light_step` | 60.0 |
| `symmetry` | 0.5 |
| `ramp_ratio` | 4.0 |
