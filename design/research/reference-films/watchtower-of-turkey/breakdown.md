# Watchtower of Turkey — shot-by-shot breakdown

*Leonardo Dalessandri. Written by `python -m filmstudy run watchtower-of-turkey` (study version 1); edit the notes file, not this page.*

## What each statement rests on

- **motion**: measured on every frame at the film's own frame rate (256 pixels across)
- **still**: measured on single frames
- **audio**: measured on the sound track (never listened to)
- **apple vision**: Apple's on-device attention model: a model's opinion, not a measurement
- **apple sound**: Apple's on-device sound classifier: a model's opinion, not a measurement
- **viewed**: a person or the analyst looked at the film's own frames on a contact sheet

Confidence on a named technique: *high* = the test is passed with room to spare on a reading that can be trusted there; *medium* = passed; *low* = near the limit, or one side of the cut is a stepped passage where frame-to-frame movement is a guess. Every limit is a first guess, not yet calibrated.

## In numbers

- 255 shots in 212.8 s: median 0.60 s, mean 0.83 s, a tenth under 0.24 s, a tenth over 1.68 s; shortest 1 frame(s), longest 6.36 s; unevenness 0.91.
- Screen time by kind of time: live 178.8 s, stepped 30.7 s, still 2.5 s, flash 0.8 s.
- Stepped and live footage: 67 switches where the same shots in random order would give 89.4 (p of so few 0.000); stepped shots come in runs of [1, 1, 1, 2, 1, 1, 1, 2, 1, 1, 1, 1, 1, 2, 1, 1, 2, 1, 3, 1, 1, 1, 2, 1, 2, 1, 1, 4, 1, 1, 2, 1, 8, 6].
- Framing: across 255 shots the eye is asked to the same place, 0.50 across and 0.43 down; 67% of shots are within a tenth of the frame of it (typical distance 0.07). *apple vision*
- Colour: 172 shots sit in threads of three or more sharing an accent colour, against 166.6 if the same shots came in random order (p 0.050). 3 shots return to a picture seen earlier.
- Distance from cuts to hits: onset strength around the cuts peaks 9 ms after the cut (strength +0.46 against +0.41 at the cut itself; p 0.000 against the same cuts slid to random places).
- Cuts against the sound. any hit: 36% of cuts within 50 ms, 22% expected by chance (z +4.9, p 0.000); strong hits: 14% of cuts within 50 ms, 7% expected by chance (z +3.8, p 0.001); low hits: too few to test; the tracked beat: 18% of cuts within 50 ms, 10% expected by chance (z +3.0, p 0.009).
- Where cuts sit in the beat (177 cuts, beat 0.648 s at 92.51 BPM): beat bunching 0.27 (p 0.000, offset -108 ms); half beat bunching 0.17 (p 0.006, offset -40 ms); third bunching 0.13 (p 0.055, offset -41 ms); quarter bunching 0.02 (p 0.918, offset -57 ms).

## Techniques found, and whether they beat chance

For the techniques read from single frames, *chance* is how often the end of one shot and the start of a shot that does **not** follow it pass the same test (800 such pairs). A technique no more common at the real cuts than that is how this film frames its shots in general, not something done at the cut.

| technique | found | high / medium / low | share of cuts | by chance | verdict |
|---|---|---|---|---|---|
| Eye held in place | 123 | 44 / 79 / 0 | 48% | 41% | above chance (p 0.007) |
| Stepped time (hyperlapse, timelapse) | 58 | 0 / 58 / 0 | | | counted, no chance rate |
| Stepped time against flowing time | 54 | 0 / 54 / 0 | | | counted, no chance rate |
| Movement carried across the cut | 45 | 8 / 4 / 33 | 18% | 11% | above chance (p 0.001) |
| Smash in light | 44 | 14 / 19 / 11 | 17% | 32% | not above chance (p 1.00) |
| Cut on a hit | 35 | 18 / 17 / 0 | 14% | 7% | above chance (p 0.001) |
| A push-in (or pull-out) carried through places | 35 | 5 / 1 / 29 | 14% | 10% | above chance (p 0.019) |
| A join made through a cover | 24 | 0 / 16 / 8 | | | counted, no chance rate |
| Movement reversed at the cut | 23 | 2 / 4 / 17 | 9% | 11% | not above chance (p 0.83) |
| Centred frame to centred frame | 16 | 4 / 6 / 6 | 6% | 4% | not above chance (p 0.10) |
| Dissolve, dip or fade | 16 | 0 / 16 / 0 | | | counted, no chance rate |
| Flash frame | 16 | 16 / 0 / 0 | | | counted, no chance rate |
| A colour carried from shot to shot | 16 | 0 / 0 / 16 | | | counted, no chance rate |
| Speed change inside a shot | 13 | 0 / 0 / 13 | | | counted, no chance rate |
| Held breath | 13 | 13 / 0 / 0 | | | counted, no chance rate |
| Graphic match | 11 | 2 / 1 / 8 | 4% | 3% | not above chance (p 0.25) |
| Strobe | 8 | 0 / 8 / 0 | | | counted, no chance rate |
| A barrage of single frames | 8 | 0 / 8 / 0 | | | counted, no chance rate |
| Burst | 4 | 4 / 0 / 0 | | | counted, no chance rate |
| Same subject, new position | 3 | 0 / 1 / 2 | 1% | 0% | above chance (p 0.004) |
| A chain of pushes | 2 | 0 / 2 / 0 | | | counted, no chance rate |
| Held frame | 1 | 0 / 1 / 0 | | | counted, no chance rate |

## Looked at by eye

Written by the analyst from the film's own frames on contact sheets (evidence: *viewed*). These say what is in the picture, which no measurement here can.

- **0:00.00–0:01.20** Black, then columns and a red tassel are uncovered as a dark shape slides off the lens; no cut. The pipeline's cut at 0.56 is this uncovering. Every second frame.
- **0:03.00–0:05.90** The first long hold: a woman's face in a red scarf, 2.9 s. The same woman is the last picture before black at 205.5. Frames 0.5 s apart; the cut at 5.96 frame by frame.
- **0:05.96–0:08.10** An aerial town comes out from behind a dark shape, is covered again from the other side, and white foam comes out of that dark. The town is entered and left in the dark; both joins hidden. Every second frame.
- **0:14.92** A hand slides along white cloth, and the cut goes to a book of carpets with the camera still pushing in at the same rate (1.8 then 1.4 a second, measured). The mark at 14.40 just before is a jump inside the hand shot, not a match. Frame by frame.
- **0:20.80** A red flag cloth is swept aside and a blurred page is behind it: a wipe by cloth. The pipeline marks three cuts here (20.80, 20.84, 20.88) for one join. Frame by frame.
- **0:23.48** Two eyes filling the frame, then a pier running straight to the horizon: both pictures are built around the vertical middle of the frame. Frame by frame.
- **0:35.08–0:36.44** An old man, a whip through foliage, a boy who puts his hand over the lens, four dark frames, a window with three people. The pipeline has six cuts and a strobe in the whip; two or three joins are there. Frame by frame.
- **0:39.04–0:44.40** White carried across three cuts: white ground, bare feet on white water, a white cloud. Each of the three is held about 2.6 s. Cuts frame by frame, the rest on frames 0.5 s apart.
- **0:44.40–0:45.48** A church front seen as 27 single frames, each a step further back, from the arch over the door to the whole building, then a crowded street. Stepped time here is a pull-back built from single frames. Every frame.
- **0:48.28–0:50.60** A boy looks up, a chandelier, a round woven ceiling, another boy looking up: the look and what it sees. The mark at 50.60 is a step in a zoom-out, not a cut. Frame by frame at the cuts.
- **0:54.04** A child runs across a mosque courtyard in a wide shot, and the cut goes closer on the same child still running the same way. The pipeline does not label this one same subject. Frame by frame.
- **0:54.64–0:55.60** A whip with a gull in it (11 frames of live blur), then a small flag keyring jumping about for nine frames until the flag fills the frame red, then a large flag filling the frame red and pulling back. Flag to flag. The pipeline calls this a photo burst; it is a whip and a stepped zoom. Every frame.
- **1:07.80–1:10.00** Flags strung over a street from below: the picture turns to a new angle every two frames for 0.9 s, then settles and holds 1.3 s. Fast, then held, inside one shot. Every second frame.
- **1:10.00–1:10.50** A plane small in the sky between buildings, the underside of a wing filling a white frame, and as the wing slides off a gull is behind it on the same white. The pipeline calls this a photo burst; it is a wipe by the wing and a match of flying things on white. Every frame.
- **1:16.84–1:17.60** Three views of a mosque in 19 frames, each a run of single frames stepping one way: in through an arch (4), back from a gate (3), back from a wall (12). Every frame.
- **1:20.36–1:22.44** The camera goes into a grey jacket and comes out on a hand with a ring on grey cloth; then hands, and a baker shown as detail, whole, detail. A second run of hands comes at 109-112: a fishing line, bait, fish in tubs, two hands meeting, a grill. Cuts frame by frame.
- **1:25.84** A foot seen from straight above on white ground, then a rock seen from straight above from the air: the same downward view at two sizes. Frame by frame.
- **1:38.00–1:48.00** About ten shots in a row each seen through, or wiped by, something dark close to the lens: branches, bars, cut-out shapes, passers-by, a lattice, a post, white cloth, a shoulder. At 100.52 one dark cut-out foreground is matched to another. Cuts frame by frame, the passage on frames 0.5 s apart.
- **1:43.60** A dark lattice crosses the lens and two women's faces come out of it; the cut sits in the dark pass. The pipeline's next mark, 103.68 (labelled same subject), is the same shot of the women with a post passing. Frame by frame.
- **1:54.40** A tower seen through chain-link fence, then lace: mesh to mesh. The pipeline says only that the texture changes. Frame by frame.
- **1:57.40** The camera tilts up a ruin into white sky and the cut is to birds crossing white sky. The cut is at 117.40; the pipeline's 117.32 (labelled same subject) is the ruin leaving the frame in the same shot. Frame by frame.
- **1:59.12–2:00.20** A girl, a dark body crossing for five frames, blue cloth, a boy with bags; then a dark body and a red post, and another boy. Two joins hidden in passes. The pipeline has six marks, a photo burst, a graphic match and a same subject here. Every frame for the first, frame by frame for the second.
- **2:03.08–2:04.50** Three blue things in three shots: a barrel, a fairground ride, a tarpaulin. Later (132.3-133.0) blue again four times: under water, blue lights for two frames, a blue streak, blue ceramics. Frame by frame at the cuts.
- **2:18.20–2:19.92** A tram far off, then its red side rushing past close, then seen along its length (the pipeline's photo burst here is the tram's side passing; every frame). Then four faces, four to seven frames each, each centred and each pushed in (frame by frame).
- **2:20.50–2:22.50** A boy holds an eye charm to his eye; then a blue eye bead filling the frame pulls back in steps, turning; a girl for six frames; then a tiled picture, a round patterned tile and a glass of tea from above, each starting tight on its centre and pulling back to show where it is. Four pull-backs in a row. Every second frame.
- **2:27.96–2:31.10** Fire through five shots: a flame on black, a balloon's burner, a burner close and blue, a white flare, candles, and then the whirling dancer, held 5 s. Cuts frame by frame.
- **2:42.00–3:03.00** The slow passage: two women on white terraces held 3.1 s, then landscapes cut against musicians with plain cuts and holds. Frames 0.5 s apart; cuts frame by frame.
- **3:04.16–3:04.70** A red flag swirls across the whole frame for seven frames and a pierced lamp glows out of the dark behind it. The pipeline's photo burst here is the cloth. Every frame.
- **3:07.60–3:09.76** Dough thrown on a floured table from above, with one frame in the middle of it (187.76) that is a different, white picture: a one-frame insert the pipeline calls a strobe. Then from 187.88 a real barrage: about fourteen different pictures in 48 frames, two to four frames each and each of them moving footage, mostly people in the street, with single blurred or white frames between. One is the old man from 28.8. The pipeline has the barrage as one shot and a hold. Every frame.
- **3:09.80–3:10.20** A toy tram in close-up, ten frames, then the wheels of a real tram. A small object stands in for the real thing and the cut delivers it. Frame by frame.
- **3:12.36–3:14.20** Seven faces in under two seconds, then a drum skin fills the frame and a church is behind it. Cuts frame by frame.
- **3:16.48–3:17.96** A woman with a flag in five frames, a tower in five frames each a different framing, water falling from a cupped hand, the sun coming round the hand to a white flare. Then a red brush stays near the middle of the frame for 18 frames while the poster under it changes every frame or two: stop motion, the object held and the ground swapped. Every frame.
- **3:18.00–3:19.40** Breakdancers: five cuts within the same dancers, each from a new position, washed with flare. Frame by frame.
- **3:23.76–3:25.56** The film recalled in 46 frames: about twenty pictures of one to four frames, among them lace (114.4), the written page (20.8), the birds (117.4), the valley (16.4), the gull whip (54.6), the boy's hand over the lens (36.2), the flag keyring (55.1), the running child (54.0), the hand on cloth (14.4), the portrait on the flag (19.0), the boy's eyes (22.2), and last the woman in the red scarf (3.0), who closes her eyes. The pipeline has six cuts here. Every frame.
- **3:25.60–3:32.90** A hard cut to black on her closed eyes. Black for about 1.3 s, then balloons at dusk fade up slowly out of the black with a small title over them, held until 210.3, then a title card on black until about 211.7, then black. Every eighth frame.

## Shot by shot

Times are from the start of the file. *w/s* = frame widths a second. The cut column is the cut **into** the shot.

| # | at | length | time | camera | frame | heard | cut into it |
|---|---|---|---|---|---|---|---|
| 0 | 0:00.00 | 0.56 s / 14 f | stepped | holds still | eye 0.50, 0.43 | whoosh swoosh swish, artillery fire | start |
| 1 | 0:00.56 | 0.68 s / 17 f | live | holds still | symmetrical 0.62; eye 0.48, 0.51 | gunshot gunfire, artillery fire | Eye held in place (medium), Stepped time against flowing time (medium) |
| 2 | 0:01.24 | 0.64 s / 16 f | live | moves left (0.09 w/s) | eye 0.46, 0.46 | drawer open close, firecracker | Eye held in place (medium), Centred frame to centred frame (medium), Smash in light (low) |
| 3 | 0:01.88 | 1.16 s / 29 f | live | tilts down (0.09 w/s) | eye 0.53, 0.40 | music, zipper | Cut on a hit (medium), Eye held in place (medium) |
| 4 | 0:03.04 | 2.92 s / 73 f | live | holds still | eye 0.57, 0.45 | whispering, music | Eye held in place (medium) |
| 5 | 0:05.96 | 1.20 s / 30 f | live | rolls | eye 0.51, 0.49 | eruption, wind | Smash in light (medium) |
| 6 | 0:07.16 | 0.28 s / 7 f | stepped | moves right, pushes in, rolls (0.17 w/s, zoom +0.07/s) | eye 0.50, 0.42 | eruption, boom | Eye held in place (high), Stepped time against flowing time (medium) |
| 7 | 0:07.44 | 0.60 s / 15 f | live | tilts down, rolls (0.04 w/s) | eye 0.52, 0.43 | eruption, whoosh swoosh swish | Eye held in place (medium), Stepped time against flowing time (medium) |
| 8 | 0:08.04 | 0.40 s / 10 f | live | moves left, pulls out, rolls (0.80 w/s, zoom -0.22/s) | eye 0.48, 0.48 | music, brass instrument | plain cut |
| 9 | 0:08.44 | 1.12 s / 28 f | live | moves left, rolls (0.25 w/s) | eye 0.50, 0.43 | door, door sliding | Movement carried across the cut (low), Eye held in place (medium) |
| 10 | 0:09.56 | 2.56 s / 64 f | live | tilts up, pushes in, rolls (0.09 w/s, zoom +0.06/s) | eye 0.55, 0.46 | speech, whispering | Cut on a hit (high), Eye held in place (high), Smash in light (high) |
| 11 | 0:12.12 | 0.92 s / 23 f | live | moves right, pulls out (0.18 w/s, zoom -0.08/s) | eye 0.50, 0.39 | speech, whispering | Cut on a hit (medium), Smash in light (low) |
| 12 | 0:13.04 | 0.16 s / 4 f | stepped | tilts down, pushes in (0.20 w/s, zoom +0.82/s) | eye 0.42, 0.50 | whispering, speech | Eye held in place (high), Stepped time against flowing time (medium) |
| 13 | 0:13.20 | 0.72 s / 18 f | live | moves left, rolls (0.06 w/s) | symmetrical 0.78; eye 0.48, 0.39 | whispering, speech | Stepped time against flowing time (medium) |
| 14 | 0:13.92 | 0.48 s / 12 f | live | moves left, pushes in, rolls (0.86 w/s, zoom +0.33/s) | eye 0.39, 0.37 | power windows, door | Cut on a hit (high), A join made through a cover (medium) |
| 15 | 0:14.40 | 0.52 s / 13 f | live | tilts up, pushes in, rolls (0.71 w/s, zoom +0.90/s) | eye 0.42, 0.35 | music, door sliding | Graphic match (low) |
| 16 | 0:14.92 | 1.52 s / 38 f | live | pushes in, rolls (zoom +0.14/s) | eye 0.55, 0.45 | music, whispering | Movement carried across the cut (high), A push-in (or pull-out) carried through places (high), Smash in light (high) |
| 17 | 0:16.44 | 2.60 s / 65 f | live | moves right, rolls (0.04 w/s) | symmetrical 0.91; eye 0.50, 0.47 | whispering, music | Cut on a hit (high), Eye held in place (medium), Smash in light (medium) |
| 18 | 0:19.04 | 1.80 s / 45 f | live | tilts down, rolls (0.13 w/s) | symmetrical 0.58; eye 0.50, 0.40 | music, rail transport | Eye held in place (high), Centred frame to centred frame (high) |
| 19 | 0:20.84 | 0.52 s / 13 f | stepped | moves left, rolls (0.64 w/s) | eye 0.51, 0.36 | music, brass instrument | Cut on a hit (high), A join made through a cover (medium), Stepped time against flowing time (medium) |
| 20 | 0:21.36 | 0.40 s / 10 f | stepped | moves right, rolls (0.68 w/s) | eye 0.59, 0.51 | air horn, music | Smash in light (high) |
| 21 | 0:21.76 | 0.48 s / 12 f | live | rolls | eye 0.50, 0.44 | coin dropping, squeak | Cut on a hit (high), Graphic match (low), Stepped time against flowing time (medium) |
| 22 | 0:22.24 | 1.24 s / 31 f | live | tilts up, pushes in (0.15 w/s, zoom +0.17/s) | symmetrical 0.66; eye 0.49, 0.44 | whispering, music | Cut on a hit (high) |
| 23 | 0:23.48 | 2.68 s / 67 f | live | holds still | symmetrical 0.91; eye 0.54, 0.51 | music, piano | Centred frame to centred frame (high), Smash in light (medium) |
| 24 | 0:26.16 | 2.68 s / 67 f | live | moves right (0.09 w/s) | symmetrical 0.95; eye 0.44, 0.48 | whispering, music | Graphic match (high), Centred frame to centred frame (high) |
| 25 | 0:28.84 | 6.36 s / 159 f | live | holds still | eye 0.50, 0.45 | music, plucked string instrument | Eye held in place (medium), Smash in light (high) |
| 26 | 0:35.20 | 0.56 s / 14 f | stepped | moves left, pushes in (0.40 w/s, zoom +0.10/s) | lines meet at 0.18, 0.25; eye 0.43, 0.37 | plucked string instrument, music | Movement carried across the cut (low), Eye held in place (high), A join made through a cover (medium), Stepped time against flowing time (medium) |
| 27 | 0:35.76 | 0.04 s / 1 f | flash |  | eye 0.46, 0.50 | ukulele, plucked string instrument | Eye held in place (medium), Dissolve, dip or fade (medium) |
| 28 | 0:35.80 | 0.08 s / 2 f | flash | moves right, pulls out, rolls (0.19 w/s, zoom -0.06/s) | eye 0.53, 0.45 | ukulele, plucked string instrument | Eye held in place (medium) |
| 29 | 0:35.88 | 0.48 s / 12 f | stepped | holds still | eye 0.39, 0.35 | ukulele, plucked string instrument | Eye held in place (medium) |
| 30 | 0:36.36 | 2.68 s / 67 f | live | holds still | symmetrical 0.72; eye 0.49, 0.50 | music, guitar | A join made through a cover (medium), Stepped time against flowing time (medium), Dissolve, dip or fade (medium) |
| 31 | 0:39.04 | 2.56 s / 64 f | live | moves right (0.03 w/s) | eye 0.50, 0.41 | music, brass instrument | Smash in light (medium) |
| 32 | 0:41.60 | 2.68 s / 67 f | live | holds still | symmetrical 0.66; eye 0.49, 0.39 | music, plucked string instrument | Eye held in place (medium) |
| 33 | 0:44.28 | 1.20 s / 30 f | live | tilts down, pulls out (0.07 w/s, zoom -0.97/s) | symmetrical 0.84; eye 0.51, 0.46 | train horn, rail transport | Movement reversed at the cut (low), Eye held in place (high), Smash in light (medium), A join made through a cover (medium) |
| 34 | 0:45.48 | 1.32 s / 33 f | live | holds still | eye 0.45, 0.50 | foghorn, trombone | A push-in (or pull-out) carried through places (high), Eye held in place (medium), Centred frame to centred frame (low) |
| 35 | 0:46.80 | 1.48 s / 37 f | live | moves right, pulls out (0.04 w/s, zoom -0.05/s) | eye 0.63, 0.34 | music, brass instrument | plain cut |
| 36 | 0:48.28 | 1.08 s / 27 f | live | moves left, rolls (0.14 w/s) | eye 0.50, 0.41 | music, guitar | plain cut |
| 37 | 0:49.36 | 0.56 s / 14 f | live | tilts up, pushes in, rolls (0.23 w/s, zoom +1.87/s) | symmetrical 0.76; eye 0.53, 0.53 | music, synthesizer | Cut on a hit (medium), A push-in (or pull-out) carried through places (high) |
| 38 | 0:49.92 | 0.64 s / 16 f | stepped | tilts down, pushes in, rolls (0.64 w/s, zoom +0.03/s) | eye 0.48, 0.40 | music, keyboard musical | Movement reversed at the cut (low), A push-in (or pull-out) carried through places (low), Eye held in place (high), Stepped time against flowing time (medium) |
| 39 | 0:50.56 | 0.04 s / 1 f | flash |  | eye 0.49, 0.42 | music, synthesizer | Eye held in place (high) |
| 40 | 0:50.60 | 1.36 s / 34 f | live | holds still | eye 0.41, 0.44 | music, keyboard musical | Eye held in place (medium) |
| 41 | 0:51.96 | 1.28 s / 32 f | live | rolls | eye 0.50, 0.41 | music, piano | Cut on a hit (medium) |
| 42 | 0:53.24 | 0.80 s / 20 f | live | moves right (0.22 w/s) | eye 0.49, 0.47 | music, train | plain cut |
| 43 | 0:54.04 | 0.60 s / 15 f | live | moves right (0.37 w/s) | eye 0.49, 0.26 | music, brass instrument | Movement carried across the cut (high) |
| 44 | 0:54.64 | 0.64 s / 16 f | stepped | moves right, rolls (0.31 w/s) | eye 0.58, 0.53 | music, guitar | Cut on a hit (medium), Movement carried across the cut (low), Stepped time against flowing time (medium) |
| 45 | 0:55.28 | 1.52 s / 38 f | stepped | pulls out, rolls (zoom -1.72/s) | eye 0.52, 0.58 | music, guitar | Movement carried across the cut (low), Eye held in place (medium), A join made through a cover (medium) |
| 46 | 0:56.80 | 0.04 s / 1 f | flash |  | eye 0.51, 0.50 | music, violin fiddle | plain cut |
| 47 | 0:56.84 | 0.96 s / 24 f | live | moves right, rolls (0.19 w/s) | symmetrical 0.97; eye 0.58, 0.47 | music, violin fiddle | Eye held in place (medium), Smash in light (low) |
| 48 | 0:57.80 | 0.60 s / 15 f | live | moves left, rolls (0.98 w/s) | eye 0.45, 0.33 | music, orchestra | Movement carried across the cut (high) |
| 49 | 0:58.40 | 0.64 s / 16 f | live | tilts up, rolls (0.24 w/s) | eye 0.59, 0.29 | music, brass instrument | Movement carried across the cut (high) |
| 50 | 0:59.04 | 0.72 s / 18 f | live | moves left, pulls out (0.66 w/s, zoom -0.06/s) | eye 0.45, 0.38 | music, brass instrument | plain cut |
| 51 | 0:59.76 | 1.28 s / 32 f | live | moves right, pushes in, rolls (0.20 w/s, zoom +0.04/s) | symmetrical 0.56; eye 0.52, 0.50 | music, wind instrument | Eye held in place (medium) |
| 52 | 1:01.04 | 1.08 s / 27 f | live | tilts down, pushes in, rolls (0.08 w/s, zoom +0.08/s) | symmetrical 0.74; eye 0.50, 0.41 | music, violin fiddle | Movement carried across the cut (low), Eye held in place (high) |
| 53 | 1:02.12 | 0.84 s / 21 f | live | moves right, pushes in, rolls (0.10 w/s, zoom +0.93/s) | symmetrical 0.68; eye 0.52, 0.51 | music, bowed string instrument | Eye held in place (medium), Centred frame to centred frame (medium) |
| 54 | 1:02.96 | 0.72 s / 18 f | live | tilts up, pushes in (0.14 w/s, zoom +0.07/s) | eye 0.52, 0.36 | music, wind instrument | plain cut |
| 55 | 1:03.68 | 0.52 s / 13 f | live | tilts up, pulls out, rolls (0.11 w/s, zoom -0.05/s) | eye 0.28, 0.43 | brass instrument, music | Movement carried across the cut (medium) |
| 56 | 1:04.20 | 0.48 s / 12 f | live | holds still | eye 0.47, 0.33 | music, saxophone | Cut on a hit (high) |
| 57 | 1:04.68 | 0.24 s / 6 f | live | tilts up, rolls (0.24 w/s) | eye 0.48, 0.55 | music, saxophone | plain cut |
| 58 | 1:04.92 | 0.12 s / 3 f | live | moves left, pulls out, rolls (0.64 w/s, zoom -0.20/s) | eye 0.48, 0.59 | music, saxophone | Same subject, new position (low), Eye held in place (medium) |
| 59 | 1:05.04 | 0.32 s / 8 f | live | moves right, rolls (0.39 w/s) | eye 0.52, 0.50 | glass clink, music | Cut on a hit (medium), Movement reversed at the cut (low) |
| 60 | 1:05.36 | 0.80 s / 20 f | live | tilts up, pushes in (0.79 w/s, zoom +0.09/s) | eye 0.49, 0.41 | music, keyboard musical | Eye held in place (medium) |
| 61 | 1:06.16 | 0.48 s / 12 f | live | moves right, pulls out, rolls (0.47 w/s, zoom -0.16/s) | eye 0.66, 0.37 | music, plucked string instrument | A join made through a cover (low) |
| 62 | 1:06.64 | 0.92 s / 23 f | live | moves left, pushes in (0.07 w/s, zoom +0.31/s) | eye 0.48, 0.43 | music, plucked string instrument | plain cut |
| 63 | 1:07.56 | 0.24 s / 6 f | live | tilts down, pushes in, rolls (0.33 w/s, zoom +0.08/s) | symmetrical 0.56; eye 0.51, 0.40 | music, firecracker | Cut on a hit (high), Eye held in place (medium) |
| 64 | 1:07.80 | 0.60 s / 15 f | stepped | tilts up, pushes in, rolls (0.37 w/s, zoom +0.18/s) | eye 0.47, 0.51 | music, firecracker | Eye held in place (high), Stepped time against flowing time (medium) |
| 65 | 1:08.40 | 1.84 s / 46 f | live | holds still | eye 0.50, 0.45 | music, water | Movement carried across the cut (low), Eye held in place (medium), Stepped time against flowing time (medium) |
| 66 | 1:10.24 | 0.56 s / 14 f | stepped | tilts down, pushes in, rolls (0.37 w/s, zoom +0.67/s) | symmetrical 0.73; lines meet at 0.55, 0.51; eye 0.49, 0.46 | snoring, music | Movement reversed at the cut (low), A push-in (or pull-out) carried through places (low), Smash in light (high), A join made through a cover (medium), Stepped time against flowing time (medium) |
| 67 | 1:10.80 | 1.96 s / 49 f | live | moves left, pulls out, rolls (0.08 w/s, zoom -0.03/s) | eye 0.51, 0.48 | music, brass instrument | Movement reversed at the cut (low), Smash in light (high), Stepped time against flowing time (medium) |
| 68 | 1:12.76 | 1.32 s / 33 f | live | rolls | eye 0.69, 0.27 | music, bowed string instrument | Cut on a hit (high) |
| 69 | 1:14.08 | 1.04 s / 26 f | live | moves right, pulls out, rolls (0.14 w/s, zoom -0.04/s) | eye 0.52, 0.41 | music, violin fiddle | Cut on a hit (high), Eye held in place (medium), Smash in light (high) |
| 70 | 1:15.12 | 0.64 s / 16 f | live | tilts down, pulls out, rolls (0.29 w/s, zoom -0.12/s) | eye 0.48, 0.46 | saxophone, wind instrument | Movement carried across the cut (low), Eye held in place (medium), Dissolve, dip or fade (medium) |
| 71 | 1:15.76 | 1.24 s / 31 f | live | pulls out (zoom -1.34/s) | symmetrical 0.85; eye 0.51, 0.54 | music, bowed string instrument | Eye held in place (medium), Smash in light (low) |
| 72 | 1:17.00 | 0.60 s / 15 f | live | tilts down, pulls out (0.17 w/s, zoom -1.48/s) | symmetrical 0.82; eye 0.48, 0.46 | music, bowed string instrument | Movement carried across the cut (low), A push-in (or pull-out) carried through places (low), Eye held in place (medium), Dissolve, dip or fade (medium) |
| 73 | 1:17.60 | 1.08 s / 27 f | live | moves left, pulls out, rolls (0.31 w/s, zoom -0.36/s) | lines meet at 0.15, 0.66; eye 0.55, 0.51 | music, bowed string instrument | A push-in (or pull-out) carried through places (low), Smash in light (low) |
| 74 | 1:18.68 | 0.68 s / 17 f | live | moves right, pulls out, rolls (0.12 w/s, zoom -0.08/s) | eye 0.61, 0.39 | music, bowed string instrument | Movement reversed at the cut (low) |
| 75 | 1:19.36 | 1.04 s / 26 f | live | tilts down, pulls out, rolls (0.04 w/s, zoom -0.13/s) | eye 0.37, 0.32 | music, bowed string instrument | A push-in (or pull-out) carried through places (low) |
| 76 | 1:20.40 | 0.76 s / 19 f | live | moves right, pulls out, rolls (0.69 w/s, zoom -0.40/s) | eye 0.33, 0.49 | music, fly buzz | A join made through a cover (medium) |
| 77 | 1:21.16 | 0.64 s / 16 f | live | moves left, rolls (0.28 w/s) | symmetrical 0.50; eye 0.48, 0.52 | saxophone, music | Cut on a hit (medium), A push-in (or pull-out) carried through places (low) |
| 78 | 1:21.80 | 0.64 s / 16 f | live | moves right, rolls (0.11 w/s) | eye 0.61, 0.37 | music, saxophone | Movement reversed at the cut (low), Smash in light (medium), Dissolve, dip or fade (medium) |
| 79 | 1:22.44 | 0.76 s / 19 f | live | moves left (0.10 w/s) | symmetrical 0.94; eye 0.53, 0.43 | music, orchestra | Cut on a hit (medium), Eye held in place (medium) |
| 80 | 1:23.20 | 0.40 s / 10 f | live | tilts down, pulls out, rolls (0.21 w/s, zoom -0.15/s) | symmetrical 0.61; eye 0.51, 0.35 | music, bowed string instrument | Eye held in place (medium), Smash in light (low), Dissolve, dip or fade (medium) |
| 81 | 1:23.60 | 0.48 s / 12 f | stepped | moves right, pushes in, rolls (0.18 w/s, zoom +0.56/s) | symmetrical 0.50; eye 0.50, 0.51 | music, orchestra | Eye held in place (medium), Stepped time against flowing time (medium) |
| 82 | 1:24.08 | 1.76 s / 44 f | live | tilts up, pushes in, rolls (0.42 w/s, zoom +0.06/s) | eye 0.63, 0.43 | music, brass instrument | Eye held in place (medium), Stepped time against flowing time (medium) |
| 83 | 1:25.84 | 1.84 s / 46 f | live | tilts down, rolls (0.04 w/s) | eye 0.49, 0.47 | music, keyboard musical | A push-in (or pull-out) carried through places (low), Eye held in place (medium) |
| 84 | 1:27.68 | 0.88 s / 22 f | live | moves right, pushes in (0.04 w/s, zoom +0.09/s) | symmetrical 0.84; eye 0.48, 0.40 | music, piano | Eye held in place (medium), Smash in light (medium) |
| 85 | 1:28.56 | 0.60 s / 15 f | live | moves left, pushes in, rolls (0.37 w/s, zoom +1.46/s) | eye 0.45, 0.41 | music, piano | plain cut |
| 86 | 1:29.16 | 0.88 s / 22 f | live | tilts up, pulls out, rolls (0.05 w/s, zoom -0.04/s) | eye 0.53, 0.31 | music, piano | Eye held in place (medium), Smash in light (medium), Dissolve, dip or fade (medium) |
| 87 | 1:30.04 | 0.88 s / 22 f | live | tilts up (0.12 w/s) | eye 0.44, 0.39 | music, piano | Eye held in place (high) |
| 88 | 1:30.92 | 1.56 s / 39 f | live | tilts up, pushes in, rolls (0.06 w/s, zoom +0.15/s) | symmetrical 0.96; eye 0.45, 0.36 | music, guitar | Movement carried across the cut (medium), Eye held in place (high) |
| 89 | 1:32.48 | 1.04 s / 26 f | live | moves right (0.05 w/s) | symmetrical 0.52; eye 0.66, 0.55 | music, brass instrument | plain cut |
| 90 | 1:33.52 | 1.24 s / 31 f | live | pushes in (zoom +0.06/s) | symmetrical 0.52; eye 0.49, 0.44 | music, plucked string instrument | Cut on a hit (high), Centred frame to centred frame (low), Smash in light (medium) |
| 91 | 1:34.76 | 1.36 s / 34 f | live | holds still | symmetrical 0.65; eye 0.57, 0.40 | music, guitar | Eye held in place (medium) |
| 92 | 1:36.12 | 0.60 s / 15 f | live | tilts up (0.34 w/s) | eye 0.39, 0.35 | music, piano | Cut on a hit (high), Eye held in place (medium) |
| 93 | 1:36.72 | 1.28 s / 32 f | live | tilts up, pulls out (0.18 w/s, zoom -0.78/s) | symmetrical 0.57; eye 0.58, 0.62 | music, piano | Movement carried across the cut (high), Graphic match (low), Eye held in place (medium), Centred frame to centred frame (medium), Dissolve, dip or fade (medium) |
| 94 | 1:38.00 | 0.68 s / 17 f | live | pulls out, rolls (zoom -0.07/s) | eye 0.63, 0.29 | music, brass instrument | plain cut |
| 95 | 1:38.68 | 0.48 s / 12 f | live | moves left, pulls out, rolls (1.18 w/s, zoom -0.05/s) | eye 0.46, 0.39 | piano, music | Smash in light (low) |
| 96 | 1:39.16 | 0.36 s / 9 f | stepped | moves left, rolls (0.26 w/s) | eye 0.38, 0.54 | piano, music | Movement carried across the cut (low), Stepped time against flowing time (medium) |
| 97 | 1:39.52 | 1.00 s / 25 f | live | moves left, pushes in, rolls (0.38 w/s, zoom +0.13/s) | eye 0.53, 0.43 | music, guitar | Movement carried across the cut (low), Stepped time against flowing time (medium) |
| 98 | 1:40.52 | 0.92 s / 23 f | stepped | tilts up, rolls (0.07 w/s) | symmetrical 0.61; eye 0.47, 0.47 | wind instrument, music | Graphic match (high), Eye held in place (high), Stepped time against flowing time (medium) |
| 99 | 1:41.44 | 1.04 s / 26 f | live | moves left (0.11 w/s) | eye 0.50, 0.40 | music, wind instrument | Stepped time against flowing time (medium), Dissolve, dip or fade (medium) |
| 100 | 1:42.48 | 0.64 s / 16 f | stepped | moves left, pushes in, rolls (0.36 w/s, zoom +0.35/s) | symmetrical 0.66; eye 0.41, 0.25 | music, rail transport | Movement carried across the cut (low), Eye held in place (medium), A join made through a cover (low), Stepped time against flowing time (medium) |
| 101 | 1:43.12 | 0.48 s / 12 f | stepped | moves left, pulls out, rolls (0.40 w/s, zoom -0.12/s) | eye 0.44, 0.55 | music, wind instrument | Movement carried across the cut (low) |
| 102 | 1:43.60 | 0.08 s / 2 f | flash | moves left, pushes in, rolls (0.63 w/s, zoom +1.14/s) | eye 0.39, 0.41 | music, wind instrument | Movement carried across the cut (low) |
| 103 | 1:43.68 | 0.76 s / 19 f | live | moves right, pulls out (0.33 w/s, zoom -0.13/s) | eye 0.40, 0.30 | music, wind instrument | Movement reversed at the cut (low), Same subject, new position (medium), Eye held in place (high) |
| 104 | 1:44.44 | 3.36 s / 84 f | live | moves right, rolls (0.09 w/s) | lines meet at 0.49, 0.44; eye 0.40, 0.50 | music, saxophone | plain cut |
| 105 | 1:47.80 | 1.24 s / 31 f | stepped | moves right, pulls out, rolls (0.20 w/s, zoom -0.92/s) | symmetrical 0.52; eye 0.44, 0.39 | music, plucked string instrument | Eye held in place (medium), Stepped time against flowing time (medium) |
| 106 | 1:49.04 | 0.68 s / 17 f | live | moves right, pushes in, rolls (0.39 w/s, zoom +0.19/s) | symmetrical 0.56; eye 0.58, 0.48 | music, plucked string instrument | Movement carried across the cut (low), Stepped time against flowing time (medium) |
| 107 | 1:49.72 | 0.44 s / 11 f | live | tilts up, pulls out, rolls (1.01 w/s, zoom -0.21/s) | eye 0.39, 0.46 | music, brass instrument | Eye held in place (medium), Smash in light (medium) |
| 108 | 1:50.16 | 0.48 s / 12 f | live | moves right, pushes in, rolls (0.23 w/s, zoom +0.38/s) | eye 0.52, 0.46 | music, brass instrument | Movement carried across the cut (high) |
| 109 | 1:50.64 | 0.80 s / 20 f | live | moves left, pushes in, rolls (0.14 w/s, zoom +0.12/s) | eye 0.46, 0.60 | music, piano | Smash in light (high) |
| 110 | 1:51.44 | 1.92 s / 48 f | live | moves right, rolls (0.20 w/s) | eye 0.49, 0.49 | music, brass instrument | Eye held in place (high), Smash in light (high) |
| 111 | 1:53.36 | 1.04 s / 26 f | stepped | moves right, pulls out (0.06 w/s, zoom -0.11/s) | symmetrical 0.61; lines meet at 0.43, 0.48; eye 0.48, 0.52 | music, brass instrument | A join made through a cover (medium), Stepped time against flowing time (medium), Dissolve, dip or fade (medium) |
| 112 | 1:54.40 | 0.72 s / 18 f | live | moves right, pulls out, rolls (0.43 w/s, zoom -0.05/s) | eye 0.45, 0.47 | music, brass instrument | Stepped time against flowing time (medium) |
| 113 | 1:55.12 | 0.36 s / 9 f | live | moves right, pushes in, rolls (0.49 w/s, zoom +0.55/s) | eye 0.65, 0.33 | music, air horn | Movement carried across the cut (low), A join made through a cover (low) |
| 114 | 1:55.48 | 0.32 s / 8 f | stepped | moves right, pulls out, rolls (0.61 w/s, zoom -0.57/s) | eye 0.47, 0.47 | music, air horn | Movement carried across the cut (low), Stepped time against flowing time (medium) |
| 115 | 1:55.80 | 0.16 s / 4 f | stepped | moves left, pushes in, rolls (0.86 w/s, zoom +0.65/s) | eye 0.50, 0.43 | rail transport, train | Movement reversed at the cut (low), Smash in light (medium) |
| 116 | 1:55.96 | 1.40 s / 35 f | live | moves left, rolls (0.36 w/s) | symmetrical 0.90; eye 0.45, 0.55 | music, wind instrument | Stepped time against flowing time (medium) |
| 117 | 1:57.36 | 0.28 s / 7 f | stepped | tilts up, pushes in, rolls (0.43 w/s, zoom +0.39/s) | eye 0.44, 0.45 | music, violin fiddle | Eye held in place (medium), A join made through a cover (medium), Stepped time against flowing time (medium) |
| 118 | 1:57.64 | 1.00 s / 25 f | live | tilts down, pulls out, rolls (0.15 w/s, zoom -0.74/s) | symmetrical 0.84; eye 0.50, 0.59 | music, violin fiddle | Movement reversed at the cut (low), Same subject, new position (low), Eye held in place (medium), Stepped time against flowing time (medium) |
| 119 | 1:58.64 | 0.72 s / 18 f | stepped | moves left (0.21 w/s) | eye 0.45, 0.42 | music, bowed string instrument | Cut on a hit (medium), Stepped time against flowing time (medium) |
| 120 | 1:59.36 | 0.72 s / 18 f | stepped | tilts up (0.13 w/s) | eye 0.42, 0.39 | music, bowed string instrument | A join made through a cover (medium), Dissolve, dip or fade (medium) |
| 121 | 2:00.08 | 0.64 s / 16 f | stepped | moves right, pushes in, rolls (0.28 w/s, zoom +0.42/s) | eye 0.47, 0.31 | violin fiddle, music | Cut on a hit (high), A join made through a cover (low) |
| 122 | 2:00.72 | 1.00 s / 25 f | live | moves right, pushes in, rolls (0.07 w/s, zoom +0.05/s) | eye 0.50, 0.36 | music, bowed string instrument | Cut on a hit (medium), Eye held in place (medium), Stepped time against flowing time (medium) |
| 123 | 2:01.72 | 0.80 s / 20 f | live | moves right, pushes in (0.08 w/s, zoom +1.73/s) | eye 0.47, 0.47 | music, violin fiddle | Movement carried across the cut (low) |
| 124 | 2:02.52 | 0.56 s / 14 f | stepped | moves left, pulls out, rolls (0.27 w/s, zoom -0.17/s) | eye 0.50, 0.57 | music, wind instrument | Eye held in place (high), Stepped time against flowing time (medium) |
| 125 | 2:03.08 | 0.88 s / 22 f | live | tilts down, pulls out, rolls (0.62 w/s, zoom -0.22/s) | eye 0.40, 0.40 | music, violin fiddle | Stepped time against flowing time (medium) |
| 126 | 2:03.96 | 0.60 s / 15 f | live | tilts down (0.88 w/s) | eye 0.55, 0.27 | music, bowed string instrument | Movement carried across the cut (high) |
| 127 | 2:04.56 | 0.60 s / 15 f | live | tilts up, pushes in, rolls (0.18 w/s, zoom +0.30/s) | eye 0.52, 0.50 | music, violin fiddle | Movement carried across the cut (low), Dissolve, dip or fade (medium) |
| 128 | 2:05.16 | 0.60 s / 15 f | stepped | moves right, pulls out, rolls (0.36 w/s, zoom -0.41/s) | eye 0.48, 0.49 | violin fiddle, harmonica | Stepped time against flowing time (medium) |
| 129 | 2:05.76 | 0.04 s / 1 f | flash |  | eye 0.56, 0.46 | violin fiddle, bowed string instrument | plain cut |
| 130 | 2:05.80 | 0.76 s / 19 f | live | moves left, pulls out, rolls (0.48 w/s, zoom -0.45/s) | symmetrical 0.86; eye 0.57, 0.44 | violin fiddle, bowed string instrument | Eye held in place (medium) |
| 131 | 2:06.56 | 0.44 s / 11 f | live | tilts up, pushes in, rolls (0.18 w/s, zoom +0.07/s) | symmetrical 0.55; eye 0.49, 0.39 | music, violin fiddle | Eye held in place (medium), Smash in light (medium) |
| 132 | 2:07.00 | 0.76 s / 19 f | live | moves left, pushes in, rolls (0.20 w/s, zoom +0.32/s) | eye 0.52, 0.28 | music, violin fiddle | Eye held in place (medium) |
| 133 | 2:07.76 | 0.16 s / 4 f | stepped | moves left, pulls out, rolls (0.20 w/s, zoom -1.11/s) | eye 0.58, 0.41 | music, violin fiddle | Movement carried across the cut (low), Eye held in place (medium), Stepped time against flowing time (medium) |
| 134 | 2:07.92 | 0.56 s / 14 f | live | moves left, rolls (0.48 w/s) | eye 0.57, 0.32 | music, violin fiddle | Cut on a hit (high), Movement carried across the cut (low), Stepped time against flowing time (medium) |
| 135 | 2:08.48 | 1.16 s / 29 f | live | moves left, rolls (0.10 w/s) | eye 0.56, 0.47 | music, violin fiddle | plain cut |
| 136 | 2:09.64 | 0.24 s / 6 f | live | tilts down, pushes in, rolls (0.24 w/s, zoom +0.46/s) | eye 0.41, 0.47 | music, harmonica | Eye held in place (medium) |
| 137 | 2:09.88 | 0.36 s / 9 f | live | tilts down, pulls out, rolls (0.51 w/s, zoom -0.08/s) | eye 0.41, 0.34 | music, harmonica | Eye held in place (high) |
| 138 | 2:10.24 | 0.52 s / 13 f | live | tilts down, pushes in, rolls (0.31 w/s, zoom +0.15/s) | eye 0.42, 0.48 | harmonica, music | Movement carried across the cut (low), Eye held in place (high), A join made through a cover (medium) |
| 139 | 2:10.76 | 0.24 s / 6 f | stepped | moves right, rolls (0.80 w/s) | eye 0.45, 0.50 | music, bowed string instrument | Movement reversed at the cut (low), Eye held in place (medium), Stepped time against flowing time (medium) |
| 140 | 2:11.00 | 0.56 s / 14 f | stepped | moves left, pulls out, rolls (0.14 w/s, zoom -0.22/s) | eye 0.49, 0.37 | music, bowed string instrument | Movement reversed at the cut (low) |
| 141 | 2:11.56 | 0.04 s / 1 f | flash |  | eye 0.49, 0.46 | music, violin fiddle | Eye held in place (medium) |
| 142 | 2:11.60 | 0.32 s / 8 f | stepped | tilts down, pushes in, rolls (0.22 w/s, zoom +0.37/s) | eye 0.53, 0.36 | music, violin fiddle | plain cut |
| 143 | 2:11.92 | 0.40 s / 10 f | live | tilts down (0.92 w/s) | eye 0.51, 0.53 | music, violin fiddle | Movement carried across the cut (low), Stepped time against flowing time (medium) |
| 144 | 2:12.32 | 0.52 s / 13 f | live | tilts down, pushes in, rolls (0.44 w/s, zoom +0.18/s) | eye 0.49, 0.35 | music, bowed string instrument | Movement carried across the cut (low), Eye held in place (high) |
| 145 | 2:12.84 | 0.08 s / 2 f | flash | moves left, pulls out, rolls (0.48 w/s, zoom -1.27/s) | eye 0.48, 0.61 | music, violin fiddle | plain cut |
| 146 | 2:12.92 | 0.04 s / 1 f | flash |  | eye 0.52, 0.53 | music, violin fiddle | Eye held in place (medium) |
| 147 | 2:12.96 | 0.68 s / 17 f | stepped | moves right, pushes in, rolls (0.45 w/s, zoom +0.25/s) | eye 0.51, 0.53 | music, violin fiddle | plain cut |
| 148 | 2:13.64 | 0.84 s / 21 f | stepped | moves left, pushes in, rolls (0.33 w/s, zoom +0.06/s) | eye 0.40, 0.34 | music, bowed string instrument | Movement reversed at the cut (low), A push-in (or pull-out) carried through places (low), Dissolve, dip or fade (medium) |
| 149 | 2:14.48 | 0.52 s / 13 f | live | tilts down (0.14 w/s) | eye 0.51, 0.38 | music, bowed string instrument | Eye held in place (medium), Stepped time against flowing time (medium) |
| 150 | 2:15.00 | 0.44 s / 11 f | live | moves left, pushes in (0.10 w/s, zoom +0.13/s) | eye 0.50, 0.32 | music, violin fiddle | Cut on a hit (medium), Movement carried across the cut (medium) |
| 151 | 2:15.44 | 0.28 s / 7 f | live | tilts up, pulls out, rolls (0.40 w/s, zoom -1.47/s) | eye 0.43, 0.52 | music, percussion | plain cut |
| 152 | 2:15.72 | 0.40 s / 10 f | stepped | moves left, pulls out, rolls (0.31 w/s, zoom -0.20/s) | eye 0.49, 0.47 | music, accordion | A push-in (or pull-out) carried through places (low), A join made through a cover (medium), Stepped time against flowing time (medium) |
| 153 | 2:16.12 | 0.56 s / 14 f | live | moves left, pushes in, rolls (0.12 w/s, zoom +0.05/s) | eye 0.47, 0.41 | music, orchestra | Stepped time against flowing time (medium) |
| 154 | 2:16.68 | 0.48 s / 12 f | live | moves right, pulls out, rolls (0.15 w/s, zoom -0.27/s) | eye 0.54, 0.41 | music, plucked string instrument | Movement reversed at the cut (low), Eye held in place (medium) |
| 155 | 2:17.16 | 0.44 s / 11 f | live | moves left, pushes in (0.13 w/s, zoom +0.05/s) | eye 0.55, 0.54 | music, brass instrument | Eye held in place (medium) |
| 156 | 2:17.60 | 0.68 s / 17 f | live | tilts up, pushes in, rolls (0.74 w/s, zoom +0.92/s) | eye 0.56, 0.37 | music, bowed string instrument | Cut on a hit (high) |
| 157 | 2:18.28 | 0.56 s / 14 f | stepped | moves right, pulls out (0.35 w/s, zoom -0.68/s) | eye 0.56, 0.54 | music, accordion | Eye held in place (high), A join made through a cover (medium), Stepped time against flowing time (medium) |
| 158 | 2:18.84 | 0.64 s / 16 f | live | tilts down, pushes in, rolls (0.11 w/s, zoom +1.56/s) | eye 0.52, 0.29 | music, brass instrument | A push-in (or pull-out) carried through places (low), Stepped time against flowing time (medium) |
| 159 | 2:19.48 | 0.44 s / 11 f | live | tilts up, pushes in, rolls (0.18 w/s, zoom +2.20/s) | symmetrical 0.58; eye 0.48, 0.44 | music, plucked string instrument | Movement reversed at the cut (medium), A push-in (or pull-out) carried through places (high), A join made through a cover (low) |
| 160 | 2:19.92 | 0.68 s / 17 f | live | moves left, pushes in, rolls (0.05 w/s, zoom +0.63/s) | eye 0.40, 0.49 | music, sitar | A push-in (or pull-out) carried through places (high), Eye held in place (high) |
| 161 | 2:20.60 | 0.08 s / 2 f | flash | tilts up, pulls out, rolls (0.55 w/s, zoom -2.87/s) | eye 0.45, 0.50 | music, bowed string instrument | Movement carried across the cut (low), Eye held in place (high) |
| 162 | 2:20.68 | 0.32 s / 8 f | stepped | tilts down, pulls out, rolls (0.25 w/s, zoom -1.14/s) | eye 0.49, 0.46 | music, bowed string instrument | A push-in (or pull-out) carried through places (low), Eye held in place (high) |
| 163 | 2:21.00 | 0.44 s / 11 f | stepped | moves right, pulls out, rolls (0.35 w/s, zoom -0.55/s) | eye 0.69, 0.29 | music, bowed string instrument | A push-in (or pull-out) carried through places (low) |
| 164 | 2:21.44 | 0.36 s / 9 f | stepped | tilts down, pulls out, rolls (0.09 w/s, zoom -2.41/s) | eye 0.49, 0.58 | music, accordion | A push-in (or pull-out) carried through places (low) |
| 165 | 2:21.80 | 0.36 s / 9 f | stepped | tilts down, pulls out, rolls (0.14 w/s, zoom -0.32/s) | symmetrical 0.96; eye 0.48, 0.38 | music, violin fiddle | A push-in (or pull-out) carried through places (low), Graphic match (low), Centred frame to centred frame (high) |
| 166 | 2:22.16 | 0.60 s / 15 f | live | pulls out (zoom -0.18/s) | symmetrical 0.53; eye 0.46, 0.48 | music, violin fiddle | A push-in (or pull-out) carried through places (low), Eye held in place (medium), Smash in light (medium), Stepped time against flowing time (medium) |
| 167 | 2:22.76 | 0.64 s / 16 f | stepped | tilts down, pulls out, rolls (0.26 w/s, zoom -0.84/s) | eye 0.51, 0.36 | music, bowed string instrument | Cut on a hit (high), Eye held in place (medium), Stepped time against flowing time (medium) |
| 168 | 2:23.40 | 0.28 s / 7 f | live | tilts down, pulls out (0.14 w/s, zoom -3.42/s) | eye 0.51, 0.31 | music, violin fiddle | Movement carried across the cut (low), A push-in (or pull-out) carried through places (low), Stepped time against flowing time (medium) |
| 169 | 2:23.68 | 0.36 s / 9 f | live | moves right, rolls (0.35 w/s) | eye 0.52, 0.30 | music, bowed string instrument | Eye held in place (high) |
| 170 | 2:24.04 | 0.68 s / 17 f | live | tilts down, pushes in, rolls (0.49 w/s, zoom +0.05/s) | eye 0.47, 0.39 | music, keyboard musical | plain cut |
| 171 | 2:24.72 | 0.56 s / 14 f | live | tilts up, pushes in, rolls (0.68 w/s, zoom +0.22/s) | eye 0.49, 0.56 | music, violin fiddle | Movement reversed at the cut (low), A push-in (or pull-out) carried through places (low), Eye held in place (medium) |
| 172 | 2:25.28 | 0.40 s / 10 f | live | moves right, pulls out, rolls (0.09 w/s, zoom -0.33/s) | eye 0.57, 0.32 | music, violin fiddle | Eye held in place (medium) |
| 173 | 2:25.68 | 0.44 s / 11 f | live | tilts up, pulls out, rolls (0.10 w/s, zoom -0.03/s) | eye 0.57, 0.36 | saxophone, music | Eye held in place (high) |
| 174 | 2:26.12 | 0.56 s / 14 f | live | holds still | eye 0.46, 0.40 | music, saxophone | plain cut |
| 175 | 2:26.68 | 0.48 s / 12 f | live | tilts up, pushes in, rolls (0.12 w/s, zoom +0.08/s) | eye 0.31, 0.44 | music, plucked string instrument | plain cut |
| 176 | 2:27.16 | 0.80 s / 20 f | live | tilts down (0.03 w/s) | eye 0.55, 0.47 | music, brass instrument | plain cut |
| 177 | 2:27.96 | 1.00 s / 25 f | live | moves left, rolls (0.04 w/s) | eye 0.54, 0.49 | music, guitar | Smash in light (low) |
| 178 | 2:28.96 | 0.60 s / 15 f | live | moves right, rolls (0.12 w/s) | eye 0.48, 0.43 | music, keyboard musical | Graphic match (low) |
| 179 | 2:29.56 | 0.08 s / 2 f | flash | holds still | eye 0.44, 0.53 | trombone, music | Eye held in place (high), Smash in light (high) |
| 180 | 2:29.64 | 1.44 s / 36 f | live | tilts up, rolls (0.04 w/s) | eye 0.48, 0.48 | music, trombone | Eye held in place (medium) |
| 181 | 2:31.08 | 2.64 s / 66 f | live | moves left, pushes in, rolls (0.25 w/s, zoom +0.29/s) | symmetrical 0.61; eye 0.39, 0.38 | music, piano | Cut on a hit (medium) |
| 182 | 2:33.72 | 0.04 s / 1 f | flash |  | eye 0.44, 0.37 | music, piano | Eye held in place (medium) |
| 183 | 2:33.76 | 2.56 s / 64 f | live | pushes in (zoom +0.28/s) | eye 0.51, 0.47 | piano, music | plain cut |
| 184 | 2:36.32 | 1.52 s / 38 f | live | moves right, pushes in (0.08 w/s, zoom +0.10/s) | eye 0.34, 0.34 | music, piano | plain cut |
| 185 | 2:37.84 | 1.24 s / 31 f | live | moves right (0.04 w/s) | eye 0.50, 0.38 | music, piano | plain cut |
| 186 | 2:39.08 | 1.00 s / 25 f | live | moves right, pushes in, rolls (0.31 w/s, zoom +1.52/s) | eye 0.54, 0.50 | music, piano | A push-in (or pull-out) carried through places (low), Smash in light (medium) |
| 187 | 2:40.08 | 0.96 s / 24 f | live | moves right, pulls out, rolls (0.38 w/s, zoom -0.27/s) | eye 0.52, 0.33 | music, piano | Dissolve, dip or fade (medium) |
| 188 | 2:41.04 | 1.00 s / 25 f | live | moves right, pushes in, rolls (0.19 w/s, zoom +0.23/s) | symmetrical 0.92; eye 0.53, 0.42 | piano, music | Eye held in place (medium), A join made through a cover (medium), Dissolve, dip or fade (medium) |
| 189 | 2:42.04 | 3.12 s / 78 f | live | holds still | eye 0.51, 0.41 | music, piano | Eye held in place (high) |
| 190 | 2:45.16 | 2.28 s / 57 f | live | moves left, rolls (0.25 w/s) | symmetrical 0.94; eye 0.53, 0.38 | music, bowed string instrument | Movement carried across the cut (high), Eye held in place (high) |
| 191 | 2:47.44 | 1.08 s / 27 f | live | moves right, rolls (0.02 w/s) | symmetrical 0.55; eye 0.45, 0.31 | music, wind instrument | Movement reversed at the cut (high), Graphic match (low), Eye held in place (high), Centred frame to centred frame (medium) |
| 192 | 2:48.52 | 1.16 s / 29 f | live | moves left, pushes in, rolls (0.15 w/s, zoom +0.18/s) | eye 0.54, 0.46 | music, bowed string instrument | plain cut |
| 193 | 2:49.68 | 2.48 s / 62 f | live | holds still | eye 0.53, 0.57 | music, wind instrument | plain cut |
| 194 | 2:52.16 | 1.04 s / 26 f | live | holds still | eye 0.52, 0.29 | music, bowed string instrument | plain cut |
| 195 | 2:53.20 | 0.76 s / 19 f | live | tilts up, rolls (0.13 w/s) | eye 0.36, 0.49 | music, violin fiddle | plain cut |
| 196 | 2:53.96 | 1.40 s / 35 f | live | moves left (0.09 w/s) | symmetrical 0.68; eye 0.53, 0.49 | music, wind instrument | Movement carried across the cut (medium) |
| 197 | 2:55.36 | 1.52 s / 38 f | live | tilts down (0.06 w/s) | eye 0.58, 0.34 | piano, music | plain cut |
| 198 | 2:56.88 | 1.48 s / 37 f | live | moves left, pulls out (0.07 w/s, zoom -0.22/s) | eye 0.46, 0.43 | music, piano | plain cut |
| 199 | 2:58.36 | 1.88 s / 47 f | live | holds still | symmetrical 0.67; eye 0.54, 0.43 | music, piano | Eye held in place (high) |
| 200 | 3:00.24 | 1.96 s / 49 f | live | moves left, pulls out, rolls (0.18 w/s, zoom -0.08/s) | symmetrical 0.98; eye 0.52, 0.50 | rail transport, music | Eye held in place (medium), Centred frame to centred frame (medium) |
| 201 | 3:02.20 | 1.20 s / 30 f | live | moves left, rolls (0.22 w/s) | eye 0.43, 0.37 | speech, basketball bounce | A push-in (or pull-out) carried through places (low) |
| 202 | 3:03.40 | 1.00 s / 25 f | live | tilts up, pushes in, rolls (0.44 w/s, zoom +0.05/s) | eye 0.44, 0.37 | air horn, music | Smash in light (medium), A join made through a cover (low) |
| 203 | 3:04.40 | 0.76 s / 19 f | stepped | moves right, pushes in, rolls (0.45 w/s, zoom +0.12/s) | eye 0.55, 0.44 | music, brass instrument | Movement carried across the cut (low), A push-in (or pull-out) carried through places (low), Eye held in place (high), Smash in light (high), A join made through a cover (low), Stepped time against flowing time (medium), Dissolve, dip or fade (medium) |
| 204 | 3:05.16 | 0.72 s / 18 f | live | moves left, pushes in, rolls (0.23 w/s, zoom +0.24/s) | eye 0.44, 0.39 | music, church bell | Cut on a hit (medium), Eye held in place (medium), Stepped time against flowing time (medium) |
| 205 | 3:05.88 | 0.44 s / 11 f | live | tilts down, pulls out, rolls (0.92 w/s, zoom -0.18/s) | eye 0.54, 0.41 | music, orchestra | Eye held in place (medium), Smash in light (low), A join made through a cover (medium) |
| 206 | 3:06.32 | 0.40 s / 10 f | live | tilts up, pulls out, rolls (0.09 w/s, zoom -0.19/s) | eye 0.53, 0.42 | music, orchestra | Movement reversed at the cut (medium), Eye held in place (high) |
| 207 | 3:06.72 | 0.28 s / 7 f | live | moves left, pushes in, rolls (0.18 w/s, zoom +0.03/s) | eye 0.50, 0.48 | music, orchestra | Eye held in place (medium) |
| 208 | 3:07.00 | 0.88 s / 22 f | live | moves left, pushes in (0.10 w/s, zoom +0.03/s) | eye 0.47, 0.51 | music, brass instrument | Eye held in place (medium) |
| 209 | 3:07.88 | 1.92 s / 48 f | stepped | moves right, pulls out, rolls (0.36 w/s, zoom -0.06/s) | eye 0.53, 0.30 | music, orchestra | Graphic match (low), Eye held in place (medium), Centred frame to centred frame (low), Stepped time against flowing time (medium) |
| 210 | 3:09.80 | 0.32 s / 8 f | stepped | tilts up, pulls out, rolls (0.38 w/s, zoom -0.17/s) | symmetrical 0.57; eye 0.46, 0.37 | music, orchestra | A push-in (or pull-out) carried through places (low) |
| 211 | 3:10.12 | 0.92 s / 23 f | live | tilts up, pushes in, rolls (0.41 w/s, zoom +0.23/s) | eye 0.47, 0.38 | music, orchestra | Movement carried across the cut (low), Eye held in place (high), Stepped time against flowing time (medium) |
| 212 | 3:11.04 | 0.40 s / 10 f | live | moves left, pulls out, rolls (0.23 w/s, zoom -0.03/s) | eye 0.47, 0.60 | music, orchestra | plain cut |
| 213 | 3:11.44 | 0.40 s / 10 f | live | moves right, pushes in, rolls (0.15 w/s, zoom +0.17/s) | eye 0.57, 0.24 | music, orchestra | Movement reversed at the cut (medium) |
| 214 | 3:11.84 | 0.52 s / 13 f | live | holds still | eye 0.45, 0.39 | music, orchestra | plain cut |
| 215 | 3:12.36 | 0.16 s / 4 f | live | tilts up, pulls out (0.49 w/s, zoom -0.80/s) | symmetrical 0.53; eye 0.47, 0.36 | music, trombone | Cut on a hit (high) |
| 216 | 3:12.52 | 0.16 s / 4 f | live | tilts up, pulls out (0.81 w/s, zoom -3.43/s) | eye 0.46, 0.24 | music, brass instrument | Movement carried across the cut (low), A push-in (or pull-out) carried through places (low) |
| 217 | 3:12.68 | 0.28 s / 7 f | live | moves right (0.14 w/s) | eye 0.44, 0.46 | music, brass instrument | Eye held in place (medium) |
| 218 | 3:12.96 | 0.28 s / 7 f | live | tilts up, pushes in, rolls (0.21 w/s, zoom +0.75/s) | eye 0.54, 0.42 | music, brass instrument | Smash in light (medium) |
| 219 | 3:13.24 | 0.32 s / 8 f | live | moves left, pushes in (0.15 w/s, zoom +0.13/s) | eye 0.40, 0.38 | music, orchestra | A push-in (or pull-out) carried through places (low) |
| 220 | 3:13.56 | 0.32 s / 8 f | live | tilts down, pulls out (0.08 w/s, zoom -0.89/s) | eye 0.54, 0.35 | music, brass instrument | Smash in light (medium) |
| 221 | 3:13.88 | 0.36 s / 9 f | live | moves left, pushes in, rolls (0.07 w/s, zoom +0.96/s) | eye 0.47, 0.41 | music, brass instrument | Eye held in place (medium), Smash in light (high) |
| 222 | 3:14.24 | 0.36 s / 9 f | stepped | moves left, pushes in, rolls (0.16 w/s, zoom +1.87/s) | eye 0.49, 0.38 | music, brass instrument | A push-in (or pull-out) carried through places (low), Eye held in place (high), A join made through a cover (low), Stepped time against flowing time (medium) |
| 223 | 3:14.60 | 0.04 s / 1 f | flash |  | eye 0.53, 0.44 | music, brass instrument | Cut on a hit (medium), Eye held in place (high) |
| 224 | 3:14.64 | 0.04 s / 1 f | flash |  | eye 0.53, 0.43 | music, brass instrument | Cut on a hit (high), Eye held in place (high) |
| 225 | 3:14.68 | 0.32 s / 8 f | stepped | tilts up, pushes in, rolls (0.37 w/s, zoom +2.25/s) | symmetrical 0.54; eye 0.50, 0.27 | music, brass instrument | Cut on a hit (medium), Eye held in place (medium) |
| 226 | 3:15.00 | 0.24 s / 6 f | stepped | moves left, pushes in, rolls (0.38 w/s, zoom +2.47/s) | eye 0.50, 0.47 | music, brass instrument | Cut on a hit (medium), A push-in (or pull-out) carried through places (low) |
| 227 | 3:15.24 | 0.28 s / 7 f | stepped | moves left, pushes in, rolls (0.37 w/s, zoom +0.15/s) | eye 0.58, 0.42 | music, orchestra | Cut on a hit (medium), Movement carried across the cut (low), A push-in (or pull-out) carried through places (low), Eye held in place (high) |
| 228 | 3:15.52 | 0.60 s / 15 f | stepped | moves left, pulls out, rolls (0.24 w/s, zoom -0.61/s) | eye 0.49, 0.60 | music, orchestra | Movement carried across the cut (low), Eye held in place (medium), Centred frame to centred frame (low) |
| 229 | 3:16.12 | 0.48 s / 12 f | stepped | moves left, pulls out, rolls (0.29 w/s, zoom -0.11/s) | eye 0.37, 0.55 | music, saxophone | A push-in (or pull-out) carried through places (low), Smash in light (high) |
| 230 | 3:16.60 | 0.32 s / 8 f | stepped | moves left, pulls out, rolls (0.30 w/s, zoom -0.05/s) | eye 0.53, 0.54 | music, orchestra | plain cut |
| 231 | 3:16.92 | 0.36 s / 9 f | stepped | tilts up, pulls out, rolls (0.36 w/s, zoom -0.05/s) | eye 0.45, 0.59 | music, orchestra | Eye held in place (high) |
| 232 | 3:17.28 | 0.72 s / 18 f | stepped | tilts down, pulls out, rolls (0.35 w/s, zoom -0.41/s) | eye 0.43, 0.44 | music, brass instrument | plain cut |
| 233 | 3:18.00 | 0.28 s / 7 f | live | moves right, pushes in, rolls (0.23 w/s, zoom +2.42/s) | eye 0.51, 0.40 | music, orchestra | Movement reversed at the cut (low), Eye held in place (medium), Centred frame to centred frame (low), Stepped time against flowing time (medium) |
| 234 | 3:18.28 | 0.28 s / 7 f | live | moves left, rolls (0.03 w/s) | symmetrical 0.57; eye 0.57, 0.51 | music, saxophone | Eye held in place (medium) |
| 235 | 3:18.56 | 0.32 s / 8 f | live | moves right, rolls (0.15 w/s) | eye 0.48, 0.47 | music, bowed string instrument | Graphic match (medium), Eye held in place (medium) |
| 236 | 3:18.88 | 0.60 s / 15 f | live | moves left (0.11 w/s) | eye 0.53, 0.46 | music, bowed string instrument | Movement reversed at the cut (high), Eye held in place (high) |
| 237 | 3:19.48 | 0.40 s / 10 f | live | moves right, pulls out, rolls (0.33 w/s, zoom -0.76/s) | eye 0.50, 0.44 | music, brass instrument | Movement reversed at the cut (low) |
| 238 | 3:19.88 | 0.52 s / 13 f | live | moves right, pulls out, rolls (0.52 w/s, zoom -0.19/s) | eye 0.49, 0.42 | music, brass instrument | Movement carried across the cut (low), A push-in (or pull-out) carried through places (low), Eye held in place (medium), Smash in light (low) |
| 239 | 3:20.40 | 0.48 s / 12 f | live | tilts down, pulls out (0.18 w/s, zoom -0.12/s) | symmetrical 0.92; eye 0.46, 0.47 | music, brass instrument | Movement reversed at the cut (medium), A push-in (or pull-out) carried through places (medium), Centred frame to centred frame (medium), Smash in light (low) |
| 240 | 3:20.88 | 0.40 s / 10 f | live | tilts up, pulls out, rolls (0.04 w/s, zoom -0.08/s) | symmetrical 0.51; eye 0.45, 0.48 | music, brass instrument | Centred frame to centred frame (low) |
| 241 | 3:21.28 | 0.44 s / 11 f | live | tilts down, pushes in, rolls (0.46 w/s, zoom +0.24/s) | eye 0.59, 0.43 | orchestra, music | plain cut |
| 242 | 3:21.72 | 0.64 s / 16 f | live | tilts down, pulls out, rolls (0.84 w/s, zoom -0.05/s) | eye 0.50, 0.41 | music, brass instrument | Movement carried across the cut (low), Eye held in place (medium) |
| 243 | 3:22.36 | 0.36 s / 9 f | live | pulls out, rolls (zoom -0.03/s) | eye 0.48, 0.37 | music, orchestra | Eye held in place (high) |
| 244 | 3:22.72 | 0.76 s / 19 f | live | tilts up, pulls out, rolls (0.27 w/s, zoom -0.20/s) | eye 0.49, 0.43 | music, brass instrument | Eye held in place (medium) |
| 245 | 3:23.48 | 0.04 s / 1 f | flash |  | eye 0.48, 0.37 | music, brass instrument | plain cut |
| 246 | 3:23.52 | 0.04 s / 1 f | flash |  | eye 0.47, 0.44 | brass instrument, trombone | Eye held in place (medium) |
| 247 | 3:23.56 | 0.24 s / 6 f | stepped | tilts down, pulls out, rolls (0.48 w/s, zoom -1.29/s) | eye 0.55, 0.51 | brass instrument, trombone | plain cut |
| 248 | 3:23.80 | 0.60 s / 15 f | stepped | tilts up, pulls out (0.20 w/s, zoom -0.18/s) | eye 0.52, 0.41 | brass instrument, trombone | A push-in (or pull-out) carried through places (low), Eye held in place (medium) |
| 249 | 3:24.40 | 0.32 s / 8 f | stepped | tilts up, pushes in, rolls (0.38 w/s, zoom +0.91/s) | eye 0.38, 0.35 | music, brass instrument | Eye held in place (high), Smash in light (medium) |
| 250 | 3:24.72 | 0.20 s / 5 f | stepped | moves right, pushes in (0.19 w/s, zoom +0.09/s) | eye 0.42, 0.32 | music, piano | plain cut |
| 251 | 3:24.92 | 0.44 s / 11 f | stepped | tilts down, pushes in, rolls (0.26 w/s, zoom +0.40/s) | symmetrical 0.55; eye 0.51, 0.25 | music, piano | Movement carried across the cut (low), Graphic match (low), Eye held in place (high) |
| 252 | 3:25.36 | 0.24 s / 6 f | stepped | tilts down, pulls out, rolls (0.23 w/s, zoom -0.15/s) | symmetrical 0.71; eye 0.51, 0.42 | trombone, music | Eye held in place (medium) |
| 253 | 3:25.60 | 4.72 s / 118 f | live | holds still | symmetrical 0.53; eye 0.51, 0.45 | music, fire crackle | Eye held in place (high), Smash in light (high), Stepped time against flowing time (medium) |
| 254 | 3:30.32 | 2.48 s / 62 f | still | holds still | symmetrical 0.89; eye 0.46, 0.47 | fire, fire crackle | Eye held in place (high), Smash in light (medium) |

## Why the connections work

Each cut that carries something, with the measurements that put it under its names. The reason is the craft argument for the technique; the numbers are what was measured at this cut.

- **0:00.56** (into shot 1; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live.
- **0:01.24** (into shot 2; confidence low/medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.66, 0.76); the light jumps from 97 to 166 (of 255): a hit for the eye.
- **0:01.88** (into shot 3; confidence medium). This cut works because it lands 39 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **0:03.04** (into shot 4; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **0:05.96** (into shot 5; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 123 to 33 (of 255): a hit for the eye.
- **0:07.16** (into shot 6; confidence high/medium). This cut works because attention stays where it was (0.01 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **0:07.44** (into shot 7; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live.
- **0:08.44** (into shot 9; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.81; 0.16 then 0.20 frame widths a second), so the eye keeps moving; attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **0:09.56** (into shot 10; confidence high). This cut works because it lands 21 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.03 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 44 to 178 (of 255): a hit for the eye.
- **0:12.12** (into shot 11; confidence low/medium). This cut works because it lands 46 ms before a high-band hit, so the sound seems to cause it. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 178 to 112 (of 255): a hit for the eye.
- **0:13.04** (into shot 12; confidence high/medium). This cut works because attention stays where it was (0.01 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **0:13.20** (into shot 13; confidence medium). This cut works because time changes kind, from stepped to live.
- **0:13.92** (into shot 14; confidence high/medium). This cut works because it lands 22 ms before a high-band hit, so the sound seems to cause it; the frame is covered or smeared for 1 frames (sharpness 0.28 of the footage around) and the new shot is there when it clears.
- **0:14.40** (into shot 15; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.55, outlines -0.12), so the new picture is first read as the old one changed.
- **0:14.92** (into shot 16; confidence high). This cut works because the camera is travelling the same way on both sides (agreement 0.97; 0.72 then 0.13 frame widths a second), so the eye keeps moving; the push in continues through the cut (+1.83 then +1.44 a second), so two places read as one move. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 156 to 59 (of 255): a hit for the eye.
- **0:16.44** (into shot 17; confidence high/medium). This cut works because it lands 4 ms after a high-band hit, so the sound seems to cause it; attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 75 to 145 (of 255): a hit for the eye.
- **0:19.04** (into shot 18; confidence high). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.91, 0.75).
- **0:20.84** (into shot 19; confidence high/medium). This cut works because it lands 6 ms before a high-band hit, so the sound seems to cause it; the frame is covered or smeared for 2 frames (sharpness 0.13 of the footage around) and the new shot is there when it clears; time changes kind, from live to stepped.
- **0:21.36** (into shot 20; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 153 to 34 (of 255): a hit for the eye.
- **0:21.76** (into shot 21; confidence high/low/medium). This cut works because it lands 16 ms after a high-band hit, so the sound seems to cause it; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.46, outlines 0.10), so the new picture is first read as the old one changed.
- **0:22.24** (into shot 22; confidence high). This cut works because it lands 3 ms before a high-band hit, so the sound seems to cause it.
- **0:23.48** (into shot 23; confidence high/medium). Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.79, 0.89); the light jumps from 76 to 160 (of 255): a hit for the eye.
- **0:26.16** (into shot 24; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.83, outlines 0.44), so the new picture is first read as the old one changed; both frames are centred and symmetrical (0.91, 0.97).
- **0:28.84** (into shot 25; confidence high/medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 194 to 65 (of 255): a hit for the eye.
- **0:35.20** (into shot 26; confidence high/low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.97; 0.24 then 0.25 frame widths a second), so the eye keeps moving; attention stays where it was (0.02 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 7 frames (sharpness 0.24 of the footage around) and the new shot is there when it clears; time changes kind, from live to stepped.
- **0:35.76** (into shot 27; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **0:35.80** (into shot 28; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **0:35.88** (into shot 29; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **0:36.36** (into shot 30; confidence medium). This cut works because the frame is covered or smeared for 4 frames (sharpness 0.05 of the footage around) and the new shot is there when it clears; time changes kind, from stepped to live.
- **0:39.04** (into shot 31; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 133 to 207 (of 255): a hit for the eye.
- **0:41.60** (into shot 32; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **0:44.28** (into shot 33; confidence high/low/medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 6 frames (sharpness 0.09 of the footage around) and the new shot is there when it clears. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.97): a collision, felt as an accent; the light jumps from 222 to 132 (of 255): a hit for the eye.
- **0:45.48** (into shot 34; confidence high/low/medium). This cut works because the push out continues through the cut (-1.57 then -0.25 a second), so two places read as one move; attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.85, 0.50).
- **0:49.36** (into shot 37; confidence high/medium). This cut works because it lands 41 ms before a mid-band hit, so the sound seems to cause it; the push in continues through the cut (+0.80 then +2.35 a second), so two places read as one move.
- **0:49.92** (into shot 38; confidence high/low/medium). This cut works because the push in continues through the cut (+1.44 then +0.22 a second), so two places read as one move; attention stays where it was (0.05 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.99): a collision, felt as an accent.
- **0:50.56** (into shot 39; confidence high). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **0:50.60** (into shot 40; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **0:51.96** (into shot 41; confidence medium). This cut works because it lands 35 ms before a mid-band hit, so the sound seems to cause it.
- **0:54.04** (into shot 43; confidence high). This cut works because the camera is travelling the same way on both sides (agreement 1.00; 0.23 then 0.38 frame widths a second), so the eye keeps moving.
- **0:54.64** (into shot 44; confidence low/medium). This cut works because it lands 41 ms after a high-band hit, so the sound seems to cause it; the camera is travelling the same way on both sides (agreement 0.98; 0.35 then 0.29 frame widths a second), so the eye keeps moving; time changes kind, from live to stepped.
- **0:55.28** (into shot 45; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.85; 0.18 then 0.45 frame widths a second), so the eye keeps moving; attention stays where it was (0.09 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 11 frames (sharpness 0.31 of the footage around) and the new shot is there when it clears.
- **0:56.84** (into shot 47; confidence low/medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 84 to 145 (of 255): a hit for the eye.
- **0:57.80** (into shot 48; confidence high). This cut works because the camera is travelling the same way on both sides (agreement 0.99; 0.19 then 0.89 frame widths a second), so the eye keeps moving.
- **0:58.40** (into shot 49; confidence high). This cut works because the camera is travelling the same way on both sides (agreement 0.98; 1.11 then 0.98 frame widths a second), so the eye keeps moving.
- **0:59.76** (into shot 51; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **1:01.04** (into shot 52; confidence high/low). This cut works because the camera is travelling the same way on both sides (agreement 0.78; 0.40 then 0.19 frame widths a second), so the eye keeps moving; attention stays where it was (0.01 of the frame apart), so the new subject is found at once.
- **1:02.12** (into shot 53; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.79, 0.58).
- **1:03.68** (into shot 55; confidence medium). This cut works because the camera is travelling the same way on both sides (agreement 0.95; 0.12 then 0.11 frame widths a second), so the eye keeps moving.
- **1:04.20** (into shot 56; confidence high). This cut works because it lands 13 ms after a high-band hit, so the sound seems to cause it.
- **1:04.92** (into shot 58; confidence low/medium). This cut works because it stays on the same subject from a new position (outlines 0.47, colour step 0.24): the viewer moves, the subject does not; attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **1:05.04** (into shot 59; confidence low/medium). This cut works because it lands 44 ms after a high-band hit, so the sound seems to cause it. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.71): a collision, felt as an accent.
- **1:05.36** (into shot 60; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **1:06.16** (into shot 61; confidence low). This cut works because the frame is covered or smeared for 2 frames (sharpness 0.59 of the footage around) and the new shot is there when it clears.
- **1:07.56** (into shot 63; confidence high/medium). This cut works because it lands 20 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **1:07.80** (into shot 64; confidence high/medium). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **1:08.40** (into shot 65; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.83; 0.25 then 0.28 frame widths a second), so the eye keeps moving; attention stays where it was (0.09 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live.
- **1:10.24** (into shot 66; confidence high/low/medium). This cut works because the push in continues through the cut (+0.18 then +1.58 a second), so two places read as one move; the frame is covered or smeared for 9 frames (sharpness 0.26 of the footage around) and the new shot is there when it clears; time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.85): a collision, felt as an accent; the light jumps from 100 to 242 (of 255): a hit for the eye.
- **1:10.80** (into shot 67; confidence high/low/medium). This cut works because time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.95): a collision, felt as an accent; the light jumps from 236 to 138 (of 255): a hit for the eye.
- **1:12.76** (into shot 68; confidence high). This cut works because it lands 18 ms before a high-band hit, so the sound seems to cause it.
- **1:14.08** (into shot 69; confidence high/medium). This cut works because it lands 25 ms after a high-band hit, so the sound seems to cause it; attention stays where it was (0.06 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 210 to 98 (of 255): a hit for the eye.
- **1:15.12** (into shot 70; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.83; 0.14 then 0.39 frame widths a second), so the eye keeps moving; attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **1:15.76** (into shot 71; confidence low/medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 63 to 131 (of 255): a hit for the eye.
- **1:17.00** (into shot 72; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 1.00; 0.32 then 0.09 frame widths a second), so the eye keeps moving; the push out continues through the cut (-1.60 then -1.63 a second), so two places read as one move; attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **1:17.60** (into shot 73; confidence low). This cut works because the push out continues through the cut (-1.50 then -1.17 a second), so two places read as one move. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 141 to 74 (of 255): a hit for the eye.
- **1:18.68** (into shot 74; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.99): a collision, felt as an accent.
- **1:19.36** (into shot 75; confidence low). This cut works because the push out continues through the cut (-0.22 then -0.12 a second), so two places read as one move.
- **1:20.40** (into shot 76; confidence medium). This cut works because the frame is covered or smeared for 3 frames (sharpness 0.16 of the footage around) and the new shot is there when it clears.
- **1:21.16** (into shot 77; confidence low/medium). This cut works because it lands 39 ms before a high-band hit, so the sound seems to cause it; the push out continues through the cut (-0.51 then -0.50 a second), so two places read as one move.
- **1:21.80** (into shot 78; confidence low/medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.87): a collision, felt as an accent; the light jumps from 55 to 130 (of 255): a hit for the eye.
- **1:22.44** (into shot 79; confidence medium). This cut works because it lands 46 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **1:23.20** (into shot 80; confidence low/medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 124 to 189 (of 255): a hit for the eye.
- **1:23.60** (into shot 81; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **1:24.08** (into shot 82; confidence medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live.
- **1:25.84** (into shot 83; confidence low/medium). This cut works because the push out continues through the cut (-1.72 then -0.62 a second), so two places read as one move; attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **1:27.68** (into shot 84; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 155 to 76 (of 255): a hit for the eye.
- **1:29.16** (into shot 86; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 147 to 63 (of 255): a hit for the eye.
- **1:30.04** (into shot 87; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **1:30.92** (into shot 88; confidence high/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.94; 0.27 then 0.08 frame widths a second), so the eye keeps moving; attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **1:33.52** (into shot 90; confidence high/low/medium). This cut works because it lands 21 ms before a high-band hit, so the sound seems to cause it. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.55, 0.55); the light jumps from 127 to 46 (of 255): a hit for the eye.
- **1:34.76** (into shot 91; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **1:36.12** (into shot 92; confidence high/medium). This cut works because it lands 25 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **1:36.72** (into shot 93; confidence high/low/medium). This cut works because the camera is travelling the same way on both sides (agreement 1.00; 0.35 then 0.28 frame widths a second), so the eye keeps moving; attention stays where it was (0.06 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.47, outlines 0.04), so the new picture is first read as the old one changed; both frames are centred and symmetrical (0.60, 0.76).
- **1:38.68** (into shot 95; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 129 to 63 (of 255): a hit for the eye.
- **1:39.16** (into shot 96; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.96; 1.26 then 0.23 frame widths a second), so the eye keeps moving; time changes kind, from live to stepped.
- **1:39.52** (into shot 97; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.88; 0.25 then 0.43 frame widths a second), so the eye keeps moving; time changes kind, from stepped to live.
- **1:40.52** (into shot 98; confidence high/medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.71, outlines 0.59), so the new picture is first read as the old one changed.
- **1:41.44** (into shot 99; confidence medium). This cut works because time changes kind, from stepped to live.
- **1:42.48** (into shot 100; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 1.00; 0.12 then 0.59 frame widths a second), so the eye keeps moving; attention stays where it was (0.09 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 5 frames (sharpness 0.50 of the footage around) and the new shot is there when it clears; time changes kind, from live to stepped.
- **1:43.12** (into shot 101; confidence low). This cut works because the camera is travelling the same way on both sides (agreement 0.99; 0.17 then 0.28 frame widths a second), so the eye keeps moving.
- **1:43.60** (into shot 102; confidence low). This cut works because the camera is travelling the same way on both sides (agreement 0.99; 0.42 then 0.64 frame widths a second), so the eye keeps moving.
- **1:43.68** (into shot 103; confidence high/low/medium). This cut works because it stays on the same subject from a new position (outlines 0.54, colour step 0.20): the viewer moves, the subject does not; attention stays where it was (0.03 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.95): a collision, felt as an accent.
- **1:47.80** (into shot 105; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **1:49.04** (into shot 106; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.99; 0.14 then 0.24 frame widths a second), so the eye keeps moving; time changes kind, from stepped to live.
- **1:49.72** (into shot 107; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 145 to 69 (of 255): a hit for the eye.
- **1:50.16** (into shot 108; confidence high). This cut works because the camera is travelling the same way on both sides (agreement 0.97; 0.90 then 0.15 frame widths a second), so the eye keeps moving.
- **1:50.64** (into shot 109; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 94 to 214 (of 255): a hit for the eye.
- **1:51.44** (into shot 110; confidence high). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 196 to 89 (of 255): a hit for the eye.
- **1:53.36** (into shot 111; confidence medium). This cut works because the frame is covered or smeared for 3 frames (sharpness 0.00 of the footage around) and the new shot is there when it clears; time changes kind, from live to stepped.
- **1:54.40** (into shot 112; confidence medium). This cut works because time changes kind, from stepped to live.
- **1:55.12** (into shot 113; confidence low). This cut works because the camera is travelling the same way on both sides (agreement 0.95; 0.80 then 0.51 frame widths a second), so the eye keeps moving; the frame is covered or smeared for 1 frames (sharpness 0.53 of the footage around) and the new shot is there when it clears.
- **1:55.48** (into shot 114; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.85; 0.49 then 0.46 frame widths a second), so the eye keeps moving; time changes kind, from live to stepped.
- **1:55.80** (into shot 115; confidence low/medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.89): a collision, felt as an accent; the light jumps from 39 to 110 (of 255): a hit for the eye.
- **1:55.96** (into shot 116; confidence medium). This cut works because time changes kind, from stepped to live.
- **1:57.36** (into shot 117; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 2 frames (sharpness 0.29 of the footage around) and the new shot is there when it clears; time changes kind, from live to stepped.
- **1:57.64** (into shot 118; confidence low/medium). This cut works because it stays on the same subject from a new position (outlines 0.47, colour step 0.21): the viewer moves, the subject does not; attention stays where it was (0.08 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.89): a collision, felt as an accent.
- **1:58.64** (into shot 119; confidence medium). This cut works because it lands 44 ms before a high-band hit, so the sound seems to cause it; time changes kind, from live to stepped.
- **1:59.36** (into shot 120; confidence medium). This cut works because the frame is covered or smeared for 8 frames (sharpness 0.10 of the footage around) and the new shot is there when it clears.
- **2:00.08** (into shot 121; confidence high/low). This cut works because it lands 20 ms before a high-band hit, so the sound seems to cause it; the frame is covered or smeared for 3 frames (sharpness 0.52 of the footage around) and the new shot is there when it clears.
- **2:00.72** (into shot 122; confidence medium). This cut works because it lands 39 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.08 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live.
- **2:01.72** (into shot 123; confidence low). This cut works because the camera is travelling the same way on both sides (agreement 0.98; 0.13 then 1.46 frame widths a second), so the eye keeps moving.
- **2:02.52** (into shot 124; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **2:03.08** (into shot 125; confidence medium). This cut works because time changes kind, from stepped to live.
- **2:03.96** (into shot 126; confidence high). This cut works because the camera is travelling the same way on both sides (agreement 0.99; 0.92 then 1.06 frame widths a second), so the eye keeps moving.
- **2:04.56** (into shot 127; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.99; 0.76 then 0.82 frame widths a second), so the eye keeps moving.
- **2:05.16** (into shot 128; confidence medium). This cut works because time changes kind, from live to stepped.
- **2:05.80** (into shot 130; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **2:06.56** (into shot 131; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 172 to 87 (of 255): a hit for the eye.
- **2:07.00** (into shot 132; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **2:07.76** (into shot 133; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 1.00; 0.23 then 0.15 frame widths a second), so the eye keeps moving; attention stays where it was (0.09 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **2:07.92** (into shot 134; confidence high/low/medium). This cut works because it lands 7 ms after a high-band hit, so the sound seems to cause it; the camera is travelling the same way on both sides (agreement 1.00; 0.15 then 1.05 frame widths a second), so the eye keeps moving; time changes kind, from stepped to live.
- **2:09.64** (into shot 136; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **2:09.88** (into shot 137; confidence high). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **2:10.24** (into shot 138; confidence high/low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.88; 0.46 then 0.22 frame widths a second), so the eye keeps moving; attention stays where it was (0.01 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 1 frames (sharpness 0.36 of the footage around) and the new shot is there when it clears.
- **2:10.76** (into shot 139; confidence low/medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.96): a collision, felt as an accent.
- **2:11.00** (into shot 140; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.80): a collision, felt as an accent.
- **2:11.56** (into shot 141; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **2:11.92** (into shot 143; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 1.00; 0.12 then 0.81 frame widths a second), so the eye keeps moving; time changes kind, from stepped to live.
- **2:12.32** (into shot 144; confidence high/low). This cut works because the camera is travelling the same way on both sides (agreement 0.91; 1.01 then 0.38 frame widths a second), so the eye keeps moving; attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **2:12.92** (into shot 146; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **2:13.64** (into shot 148; confidence low/medium). This cut works because the push in continues through the cut (+0.28 then +0.12 a second), so two places read as one move. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.80): a collision, felt as an accent.
- **2:14.48** (into shot 149; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live.
- **2:15.00** (into shot 150; confidence medium). This cut works because it lands 26 ms before a high-band hit, so the sound seems to cause it; the camera is travelling the same way on both sides (agreement 0.93; 0.36 then 0.14 frame widths a second), so the eye keeps moving.
- **2:15.72** (into shot 152; confidence low/medium). This cut works because the push out continues through the cut (-1.47 then -0.32 a second), so two places read as one move; the frame is covered or smeared for 1 frames (sharpness 0.34 of the footage around) and the new shot is there when it clears; time changes kind, from live to stepped.
- **2:16.12** (into shot 153; confidence medium). This cut works because time changes kind, from stepped to live.
- **2:16.68** (into shot 154; confidence low/medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.87): a collision, felt as an accent.
- **2:17.16** (into shot 155; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **2:17.60** (into shot 156; confidence high). This cut works because it lands 20 ms before a high-band hit, so the sound seems to cause it.
- **2:18.28** (into shot 157; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 5 frames (sharpness 0.34 of the footage around) and the new shot is there when it clears; time changes kind, from live to stepped.
- **2:18.84** (into shot 158; confidence low/medium). This cut works because the push in continues through the cut (+0.48 then +1.59 a second), so two places read as one move; time changes kind, from stepped to live.
- **2:19.48** (into shot 159; confidence high/low/medium). This cut works because the push in continues through the cut (+1.55 then +2.04 a second), so two places read as one move; the frame is covered or smeared for 8 frames (sharpness 0.55 of the footage around) and the new shot is there when it clears. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.84): a collision, felt as an accent.
- **2:19.92** (into shot 160; confidence high). This cut works because the push in continues through the cut (+2.04 then +1.93 a second), so two places read as one move; attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **2:20.60** (into shot 161; confidence high/low). This cut works because the camera is travelling the same way on both sides (agreement 0.83; 0.18 then 0.55 frame widths a second), so the eye keeps moving; attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **2:20.68** (into shot 162; confidence high/low). This cut works because the push out continues through the cut (-2.87 then -1.36 a second), so two places read as one move; attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **2:21.00** (into shot 163; confidence low). This cut works because the push out continues through the cut (-0.80 then -0.55 a second), so two places read as one move.
- **2:21.44** (into shot 164; confidence low). This cut works because the push out continues through the cut (-0.88 then -1.23 a second), so two places read as one move.
- **2:21.80** (into shot 165; confidence high/low). This cut works because the push out continues through the cut (-3.67 then -1.14 a second), so two places read as one move. Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.47, outlines -0.08), so the new picture is first read as the old one changed; both frames are centred and symmetrical (0.81, 0.83).
- **2:22.16** (into shot 166; confidence low/medium). This cut works because the push out continues through the cut (-2.02 then -0.44 a second), so two places read as one move; attention stays where it was (0.08 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 143 to 54 (of 255): a hit for the eye.
- **2:22.76** (into shot 167; confidence high/medium). This cut works because it lands 21 ms after a high-band hit, so the sound seems to cause it; attention stays where it was (0.10 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **2:23.40** (into shot 168; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.77; 0.23 then 0.14 frame widths a second), so the eye keeps moving; the push out continues through the cut (-0.80 then -3.42 a second), so two places read as one move; time changes kind, from stepped to live.
- **2:23.68** (into shot 169; confidence high). This cut works because attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **2:24.72** (into shot 171; confidence low/medium). This cut works because the push in continues through the cut (+0.12 then +0.44 a second), so two places read as one move; attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.96): a collision, felt as an accent.
- **2:25.28** (into shot 172; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **2:25.68** (into shot 173; confidence high). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **2:27.96** (into shot 177; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 106 to 38 (of 255): a hit for the eye.
- **2:28.96** (into shot 178; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.56, outlines 0.15), so the new picture is first read as the old one changed.
- **2:29.56** (into shot 179; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 160 to 60 (of 255): a hit for the eye.
- **2:29.64** (into shot 180; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **2:31.08** (into shot 181; confidence medium). This cut works because it lands 30 ms before a mid-band hit, so the sound seems to cause it.
- **2:33.72** (into shot 182; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **2:39.08** (into shot 186; confidence low/medium). This cut works because the push in continues through the cut (+0.13 then +2.54 a second), so two places read as one move. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 134 to 64 (of 255): a hit for the eye.
- **2:40.08** (into shot 187; confidence medium). 
- **2:41.04** (into shot 188; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 1 frames (sharpness 0.09 of the footage around) and the new shot is there when it clears.
- **2:42.04** (into shot 189; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **2:45.16** (into shot 190; confidence high). This cut works because the camera is travelling the same way on both sides (agreement 1.00; 0.10 then 0.26 frame widths a second), so the eye keeps moving; attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **2:47.44** (into shot 191; confidence high/low/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.99): a collision, felt as an accent; the two frames share a shape (light map 0.60, outlines 0.15), so the new picture is first read as the old one changed; both frames are centred and symmetrical (0.85, 0.59).
- **2:53.96** (into shot 196; confidence medium). This cut works because the camera is travelling the same way on both sides (agreement 0.93; 0.24 then 0.09 frame widths a second), so the eye keeps moving.
- **2:58.36** (into shot 199; confidence high). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **3:00.24** (into shot 200; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.66, 0.96).
- **3:02.20** (into shot 201; confidence low). This cut works because the push out continues through the cut (-0.69 then -0.13 a second), so two places read as one move.
- **3:03.40** (into shot 202; confidence low/medium). This cut works because the frame is covered or smeared for 2 frames (sharpness 0.44 of the footage around) and the new shot is there when it clears. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 212 to 132 (of 255): a hit for the eye.
- **3:04.40** (into shot 203; confidence high/low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.87; 0.20 then 0.32 frame widths a second), so the eye keeps moving; the push in continues through the cut (+0.40 then +0.18 a second), so two places read as one move; attention stays where it was (0.02 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 9 frames (sharpness 0.50 of the footage around) and the new shot is there when it clears; time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 140 to 50 (of 255): a hit for the eye.
- **3:05.16** (into shot 204; confidence medium). This cut works because it lands 32 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.08 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live.
- **3:05.88** (into shot 205; confidence low/medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 5 frames (sharpness 0.37 of the footage around) and the new shot is there when it clears. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 161 to 100 (of 255): a hit for the eye.
- **3:06.32** (into shot 206; confidence high/medium). This cut works because attention stays where it was (0.01 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.84): a collision, felt as an accent.
- **3:06.72** (into shot 207; confidence medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **3:07.00** (into shot 208; confidence medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **3:07.88** (into shot 209; confidence low/medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.49, outlines -0.06), so the new picture is first read as the old one changed; both frames are centred and symmetrical (0.51, 0.64).
- **3:09.80** (into shot 210; confidence low). This cut works because the push out continues through the cut (-0.15 then -0.19 a second), so two places read as one move.
- **3:10.12** (into shot 211; confidence high/low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.98; 0.11 then 0.32 frame widths a second), so the eye keeps moving; attention stays where it was (0.04 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live.
- **3:11.44** (into shot 213; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.93): a collision, felt as an accent.
- **3:12.36** (into shot 215; confidence high). This cut works because it lands 6 ms before a high-band hit, so the sound seems to cause it.
- **3:12.52** (into shot 216; confidence low). This cut works because the camera is travelling the same way on both sides (agreement 0.98; 0.45 then 0.81 frame widths a second), so the eye keeps moving; the push out continues through the cut (-0.80 then -3.43 a second), so two places read as one move.
- **3:12.68** (into shot 217; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **3:12.96** (into shot 218; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 125 to 42 (of 255): a hit for the eye.
- **3:13.24** (into shot 219; confidence low). This cut works because the push in continues through the cut (+0.75 then +0.13 a second), so two places read as one move.
- **3:13.56** (into shot 220; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 59 to 144 (of 255): a hit for the eye.
- **3:13.88** (into shot 221; confidence high/medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 147 to 42 (of 255): a hit for the eye.
- **3:14.24** (into shot 222; confidence high/low/medium). This cut works because the push in continues through the cut (+1.62 then +2.08 a second), so two places read as one move; attention stays where it was (0.04 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 1 frames (sharpness 0.52 of the footage around) and the new shot is there when it clears; time changes kind, from live to stepped.
- **3:14.60** (into shot 223; confidence high/medium). This cut works because it lands 41 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **3:14.64** (into shot 224; confidence high). This cut works because it lands 1 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.01 of the frame apart), so the new subject is found at once.
- **3:14.68** (into shot 225; confidence medium). This cut works because it lands 39 ms after a high-band hit, so the sound seems to cause it; attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **3:15.00** (into shot 226; confidence low/medium). This cut works because it lands 30 ms after a high-band hit, so the sound seems to cause it; the push in continues through the cut (+2.77 then +2.47 a second), so two places read as one move.
- **3:15.24** (into shot 227; confidence high/low/medium). This cut works because it lands 39 ms before a high-band hit, so the sound seems to cause it; the camera is travelling the same way on both sides (agreement 0.90; 0.34 then 0.36 frame widths a second), so the eye keeps moving; the push in continues through the cut (+2.47 then +0.15 a second), so two places read as one move; attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **3:15.52** (into shot 228; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.99; 0.36 then 0.11 frame widths a second), so the eye keeps moving; attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.53, 0.57).
- **3:16.12** (into shot 229; confidence high/low). This cut works because the push out continues through the cut (-0.94 then -0.29 a second), so two places read as one move. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 100 to 199 (of 255): a hit for the eye.
- **3:16.92** (into shot 231; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **3:18.00** (into shot 233; confidence low/medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.97): a collision, felt as an accent; both frames are centred and symmetrical (0.54, 0.59).
- **3:18.28** (into shot 234; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **3:18.56** (into shot 235; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.47, outlines 0.29), so the new picture is first read as the old one changed.
- **3:18.88** (into shot 236; confidence high). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.96): a collision, felt as an accent.
- **3:19.48** (into shot 237; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.95): a collision, felt as an accent.
- **3:19.88** (into shot 238; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 0.89; 0.31 then 0.66 frame widths a second), so the eye keeps moving; the push out continues through the cut (-0.99 then -0.20 a second), so two places read as one move; attention stays where it was (0.10 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 101 to 167 (of 255): a hit for the eye.
- **3:20.40** (into shot 239; confidence low/medium). This cut works because the push out continues through the cut (-0.18 then -1.12 a second), so two places read as one move. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.94): a collision, felt as an accent; both frames are centred and symmetrical (0.67, 0.87); the light jumps from 174 to 108 (of 255): a hit for the eye.
- **3:20.88** (into shot 240; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.87, 0.53).
- **3:21.72** (into shot 242; confidence low/medium). This cut works because the camera is travelling the same way on both sides (agreement 1.00; 0.33 then 1.18 frame widths a second), so the eye keeps moving; attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **3:22.36** (into shot 243; confidence high). This cut works because attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **3:22.72** (into shot 244; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **3:23.52** (into shot 246; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **3:23.80** (into shot 248; confidence low/medium). This cut works because the push out continues through the cut (-1.29 then -0.29 a second), so two places read as one move; attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **3:24.40** (into shot 249; confidence high/medium). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 216 to 143 (of 255): a hit for the eye.
- **3:24.92** (into shot 251; confidence high/low). This cut works because the camera is travelling the same way on both sides (agreement 0.90; 0.19 then 0.13 frame widths a second), so the eye keeps moving; attention stays where it was (0.04 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.53, outlines 0.19), so the new picture is first read as the old one changed.
- **3:25.36** (into shot 252; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **3:25.60** (into shot 253; confidence high/medium). This cut works because attention stays where it was (0.01 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 124 to 0 (of 255): a hit for the eye.
- **3:30.32** (into shot 254; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 82 to 1 (of 255): a hit for the eye.

40 of 254 cuts carry nothing that was measured: 0:08.04, 0:46.80, 0:48.28, 0:53.24, 0:56.80, 0:59.04, 1:02.96, 1:04.68, 1:06.64, 1:28.56, 1:32.48, 1:38.00, 1:44.44, 2:05.76, 2:08.48, 2:11.60, 2:12.84, 2:12.96, 2:15.44, 2:24.04, 2:26.12, 2:26.68, 2:27.16, 2:33.76, 2:36.32, 2:37.84, 2:48.52, 2:49.68, 2:52.16, 2:53.20, 2:55.36, 2:56.88, 3:11.04, 3:11.84, 3:16.60, 3:17.28, 3:21.28, 3:23.48, 3:23.56, 3:24.72.

## Passages

- **0:08.44** shot 9: movement 4.0× faster early in the shot (low confidence: a ramp or a real change of speed).
- **0:12.12** shot 11: movement 10.6× faster late in the shot (low confidence: a ramp or a real change of speed).
- **0:13.20** shot 13: movement 5.6× faster early in the shot (low confidence: a ramp or a real change of speed).
- **0:46.80** shot 35: movement 8.4× faster early in the shot (low confidence: a ramp or a real change of speed).
- **0:50.60** shot 40: movement 5.5× faster early in the shot (low confidence: a ramp or a real change of speed).
- **0:56.84** shot 47: movement 9.9× faster early in the shot (low confidence: a ramp or a real change of speed).
- **1:12.76** shot 68: movement 5.8× faster late in the shot (low confidence: a ramp or a real change of speed).
- **1:19.36** shot 75: movement 4.1× faster late in the shot (low confidence: a ramp or a real change of speed).
- **1:22.44** shot 79: movement 5.0× faster late in the shot (low confidence: a ramp or a real change of speed).
- **1:25.84** shot 83: movement 10.3× faster early in the shot (low confidence: a ramp or a real change of speed).
- **1:44.44** shot 104: movement 5.7× faster late in the shot (low confidence: a ramp or a real change of speed).
- **2:27.96** shot 177: movement 18.3× faster early in the shot (low confidence: a ramp or a real change of speed).
- **2:56.88** shot 198: movement 4.4× faster early in the shot (low confidence: a ramp or a real change of speed).
- **0:03.04** held breath: 2.92 s, 4.71× the shots around it.
- **0:09.56** held breath: 2.56 s, 4.74× the shots around it.
- **0:16.44** held breath: 2.60 s, 5.0× the shots around it.
- **0:19.04** held breath: 1.80 s, 3.46× the shots around it.
- **0:23.48** held breath: 2.68 s, 4.96× the shots around it.
- **0:26.16** held breath: 2.68 s, 5.15× the shots around it.
- **0:28.84** held breath: 6.36 s, 12.23× the shots around it.
- **0:36.36** held breath: 2.68 s, 3.05× the shots around it.
- **1:04.20** burst: 4 shots averaging 0.29 s.
- **1:44.44** held breath: 3.36 s, 6.0× the shots around it.
- **1:51.44** held breath: 1.92 s, 3.31× the shots around it.
- **2:20.60** burst: 5 shots averaging 0.31 s.
- **3:07.88** held breath: 1.92 s, 4.8× the shots around it.
- **3:12.36** burst: 13 shots averaging 0.24 s.
- **3:24.40** burst: 4 shots averaging 0.30 s.
- **3:25.60** held breath: 4.72 s, 14.75× the shots around it.
- **3:30.32** held breath: 2.48 s, 7.29× the shots around it.
- **0:35.40** strobe: 8 frames of another look inside one shot.
- **0:44.24** strobe: 3 frames of another look inside one shot.
- **1:23.60** a barrage of single frames: 5 changes of picture in 12 frames.
- **1:56.12** strobe: 5 frames of another look inside one shot.
- **2:11.68** strobe: 1 frames of another look inside one shot.
- **2:21.80** a barrage of single frames: 5 changes of picture in 9 frames.
- **3:04.04** strobe: 1 frames of another look inside one shot.
- **3:05.84** strobe: 1 frames of another look inside one shot.
- **3:07.76** strobe: 1 frames of another look inside one shot.
- **3:07.88** a barrage of single frames: 23 changes of picture in 48 frames.
- **3:15.24** a barrage of single frames: 4 changes of picture in 7 frames.
- **3:16.60** a barrage of single frames: 6 changes of picture in 8 frames.
- **3:17.28** a barrage of single frames: 12 changes of picture in 18 frames.
- **3:23.80** a barrage of single frames: 9 changes of picture in 15 frames.
- **3:24.48** strobe: 21 frames of another look inside one shot.
- **3:25.36** a barrage of single frames: 4 changes of picture in 6 frames.
- **2:18.84** chain of 3 pushes in (shots 158–160; rates [1.5567, 2.1951, 0.6313]).
- **2:22.16** chain of 3 pushes out (shots 166–168; rates [-0.1763, -0.8386, -3.4162]).
- **0:00.56** orange carried through 4 of 5 shots (shots 1–5; low confidence).
- **0:08.04** red carried through 4 of 5 shots (shots 8–12; low confidence).
- **0:14.92** red carried through 3 of 3 shots (shots 16–18; low confidence).
- **0:21.76** red carried through 9 of 10 shots (shots 21–30; low confidence).
- **0:48.28** orange carried through 22 of 33 shots (shots 36–68; low confidence).
- **1:17.00** red carried through 16 of 20 shots (shots 72–91; low confidence).
- **1:40.52** red carried through 12 of 14 shots (shots 98–111; low confidence).
- **1:55.80** red carried through 9 of 10 shots (shots 115–124; low confidence).
- **2:06.56** red carried through 12 of 13 shots (shots 131–143; low confidence).
- **2:12.32** cyan carried through 3 of 3 shots (shots 144–146; low confidence).
- **2:12.96** red carried through 16 of 17 shots (shots 147–163; low confidence).
- **2:21.44** cyan carried through 3 of 4 shots (shots 164–167; low confidence).
- **2:23.40** red carried through 18 of 20 shots (shots 168–187; low confidence).
- **2:45.16** red carried through 3 of 3 shots (shots 190–192; low confidence).
- **2:53.20** red carried through 32 of 39 shots (shots 195–233; low confidence).
- **3:20.40** red carried through 6 of 6 shots (shots 239–244; low confidence).

