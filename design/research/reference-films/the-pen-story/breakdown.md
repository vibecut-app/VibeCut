# The PEN Story — shot-by-shot breakdown

*PENStory (Olympus). Written by `python -m filmstudy run the-pen-story` (study version 1); edit the notes file, not this page.*

> **This film is stop motion nearly throughout, so it is not made of shots.** Most of what is listed below as a cut is a larger step of the animation, and photographs that follow one another match by construction. Read the shot lengths and the counts against chance as a description of the animation, not as choices made at a join; `findings.md` says which joins are real.

## What each statement rests on

- **motion**: measured on every frame at the film's own frame rate (256 pixels across)
- **still**: measured on single frames
- **audio**: measured on the sound track (never listened to)
- **apple vision**: Apple's on-device attention model: a model's opinion, not a measurement
- **apple sound**: Apple's on-device sound classifier: a model's opinion, not a measurement
- **viewed**: a person or the analyst looked at the film's own frames on a contact sheet

Confidence on a named technique: *high* = the test is passed with room to spare on a reading that can be trusted there; *medium* = passed; *low* = near the limit, or one side of the cut is a stepped passage where frame-to-frame movement is a guess. Every limit is a first guess, not yet calibrated.

## In numbers

- 68 shots in 185.5 s: median 0.86 s, mean 2.73 s, a tenth under 0.16 s, a tenth over 7.07 s; shortest 2 frame(s), longest 13.64 s; unevenness 1.17.
- Screen time by kind of time: stop motion 175.7 s, still 8.6 s, live 1.1 s, flash 0.1 s.
- Stepped and live footage: 21 switches where the same shots in random order would give 30.4 (p of so few 0.005); stepped shots come in runs of [3, 10, 6, 1, 3, 7, 3, 1, 1, 4, 6].
- Framing: across 68 shots the eye is asked to the same place, 0.49 across and 0.45 down; 78% of shots are within a tenth of the frame of it (typical distance 0.06). *apple vision*
- Colour: 27 shots sit in threads of three or more sharing an accent colour, against 22.9 if the same shots came in random order (p 0.235). 0 shots return to a picture seen earlier.
- Distance from cuts to hits: onset strength around the cuts peaks 170 ms before the cut (strength +0.35 against +0.15 at the cut itself; p 0.116 against the same cuts slid to random places).
- Cuts against the sound. any hit: 40% of cuts within 50 ms, 38% expected by chance (z +0.5, p 0.352); strong hits: 12% of cuts within 50 ms, 12% expected by chance (z -0.1, p 0.593); low hits: too few to test; the tracked beat: 18% of cuts within 50 ms, 18% expected by chance (z +0.0, p 0.546).
- Where cuts sit in the beat (64 cuts, beat 0.529 s at 113.28 BPM): beat bunching 0.17 (p 0.175, offset +128 ms); half beat bunching 0.09 (p 0.566, offset +73 ms); third bunching 0.10 (p 0.522, offset +35 ms); quarter bunching 0.12 (p 0.378, offset -42 ms).

## Techniques found, and whether they beat chance

For the techniques read from single frames, *chance* is how often the end of one shot and the start of a shot that does **not** follow it pass the same test (800 such pairs). A technique no more common at the real cuts than that is how this film frames its shots in general, not something done at the cut.

| technique | found | high / medium / low | share of cuts | by chance | verdict |
|---|---|---|---|---|---|
| Eye held in place | 47 | 25 / 22 / 0 | 70% | 48% | above chance (p 0.000) |
| Stop motion / held cadence | 45 | 0 / 45 / 0 | | | counted, no chance rate |
| Held breath | 20 | 20 / 0 / 0 | | | counted, no chance rate |
| Stepped time against flowing time | 19 | 0 / 19 / 0 | | | counted, no chance rate |
| Held frame | 18 | 0 / 18 / 0 | | | counted, no chance rate |
| Graphic match | 12 | 1 / 7 / 4 | 18% | 2% | above chance (p 0.000) |
| Cut on a hit | 8 | 3 / 5 / 0 | 12% | 12% | not above chance (p 0.59) |
| A join made through a cover | 4 | 0 / 4 / 0 | | | counted, no chance rate |
| A colour carried from shot to shot | 4 | 0 / 0 / 4 | | | counted, no chance rate |
| Smash in light | 3 | 1 / 1 / 1 | 4% | 25% | not above chance (p 1.00) |
| Same subject, new position | 2 | 1 / 0 / 1 | 3% | 0% | above chance (p 0.003) |
| Burst | 2 | 2 / 0 / 0 | | | counted, no chance rate |
| A barrage of single frames | 2 | 0 / 2 / 0 | | | counted, no chance rate |
| Strobe | 2 | 0 / 2 / 0 | | | counted, no chance rate |
| Movement carried across the cut | 1 | 0 / 0 / 1 | 2% | 0% | not above chance (p 0.18) |
| Centred frame to centred frame | 1 | 0 / 1 / 0 | 2% | 2% | not above chance (p 0.64) |
| Flash frame | 1 | 1 / 0 / 0 | | | counted, no chance rate |

## Looked at by eye

Written by the analyst from the film's own frames on contact sheets (evidence: *viewed*). These say what is in the picture, which no measurement here can.

- **0:00.00–0:00.84** A push through a real room to a desk, built from single photographs: the camera is in a new place every second frame. Viewed every frame.
- **0:00.88–0:04.40** Two hands bring up an envelope with a handwritten line on it, open it, draw out a black-and-white print and lay it on a wooden table. The hands are stop motion too: each pose is held for two frames. Viewed every frame to 1.6 s, every second frame after.
- **0:04.40–0:05.84** The print lies still on the table for 1.4 s, the only hold in the first minute. The study reads a dissolve here; on the frames it is the hand leaving and the daylight drifting between photographs, no dissolve. Viewed every frame.
- **0:05.84–0:11.80** The print comes alive. New prints are laid on top of it, each a later moment: a child in white steps out of a posed group in front of a house and walks right along a picket fence. Each new print is laid a little further right, and the camera goes with them. Viewed every second frame to 7.2 s, then on frames 0.4 s apart.
- **0:11.80–0:16.40** The row reaches the table's edge. One print stands up at the edge, the row goes over it and along the table's side; at 14.6-15.2 the prints turn from black and white to colour while the walker keeps walking; then they fan down to the floor and curve away across it. The study puts a cut at 15.48: it is the camera stepping from the fan to bare floor, not a cut. Viewed every third frame.
- **0:16.40–0:28.90** Across the floor in one unbroken row: the walker, then a child on a scooter, then a bicycle. The vehicle changes as the rider grows up; the row never stops. Seen on frames 0.4 s apart.
- **0:28.90–0:31.40** The row climbs from the floor onto a wall. On the wall several prints are joined edge to edge into one wide street, a picture larger than any one print, and the rider crosses it. Viewed every third frame.
- **0:32.24–0:35.20** The row reaches the side of a bookcase. A fast stepped sweep over real book spines (0.7 s, blurred) lands in an empty compartment where prints build the next street; the same again at 34.6-35.1. The study calls the ends of both sweeps graphic matches; to the eye they are where a sweep stops, not two pictures matched. Viewed every third frame and on the cut sheets.
- **0:38.90–0:41.50** A motorbike in the prints rides off a table top down to a floor. At 40.6-41.1 the prints change from blue-grey to warm colour in mid-ride, and the camera pulls far back until the row is a thin strip. The two dissolves the study reads here are prints being stacked under drifting light. Viewed every frame from 39.4 to 41.3.
- **0:41.52** The motorbike has ridden out of the picture and the camera has stepped further along the same strip of prints to a red van standing on it. Not a cut and not a second row: the strip is continuous. Viewed every frame.
- **0:46.40–0:51.00** The strip climbs a slanting wooden rail, so the bike rides uphill as the paper goes up; at the top the prints are fanned in a curve and the road in them bends with the fan. The way the paper is laid is the bend in the road. Viewed every third frame.
- **0:53.32** By the study's measure the picture changes every second frame up to here and every fourth frame after (about twelve pictures a second, then about six). On the frames: pairs at 0-1.6 s and 39.4-41.3 s, groups of four at 163-165 s and 178.5-180.8 s. The moment of the change is the study's, not viewed.
- **0:55.10–0:59.00** A print of two people at a lake stands upright on a small stand. Prints of water are laid flat around it, ring after ring, until water covers the table and fills the frame; then prints rise in front and the next standing print is there, a couple in a field. From flat rows to prints that stand. Viewed every third frame, four frames at large size.
- **0:59.00–1:08.28** Standing prints on a table, the room out of focus behind. At 62.4-62.7 the camera goes between two standing prints seen edge-on to reach the next scene, a wedding; from 66.4 it pushes into the wedding print until the print fills the frame and the room is gone. Viewed every third frame at 62-64.4 and from 66.4, on frames 0.4 s apart between.
- **1:08.32** A cut inside the photograph: the couple kissing in a crowd, then the same couple kissing in the same place of the frame against a patterned wall. The camera pulls back and it is a framed picture on a sideboard. One of two matched cuts between full-frame prints in the film. The study marks the eye as held here but not a match. Viewed frame by frame.
- **1:09.20–1:15.20** The frame keeps its place while the picture inside it changes: the same couple in the same pose, their clothes and the years changing. The subject is held still and time is what moves. At 74.88 the picture steps out of its frame: the print grows past the frame's edge, and four frames later it stands alone on a stand where the frame stood. No cut. Viewed every third frame at both ends and on frames 0.4 s apart between; the last step at large size.
- **1:18.36–1:19.60** A stepped move across the real room with no prints in it: a sideboard, a wall, a wire shelf of crockery, six or seven camera positions in 1.2 s, landing on a shelf where a beach print stands. The study marks four cuts here; they are steps of one move. Viewed every third frame and on the cut sheets.
- **1:19.80–1:32.40** Beach prints standing among glasses and a blue jug; a child runs to the sea; then a figure walks through reeds to a jetty, on a shelf of kitchen things. Seen on frames 0.4 s apart, the second half every third frame.
- **1:32.50–1:34.56** The dive. A print with a diving figure leaves the row; then single dark-blue prints of a swimmer are stuck on the white wall, each at a new tilt and a little further on, so the print's own tumbling across the wall is the dive. Viewed every third frame.
- **1:34.60–1:43.10** The print lands at the waterline of an aquarium that stood at the foot of the wall (its rim is in the frame before), and the camera sinks below the surface. Prints of a diver stand in the tank while real goldfish pass in front of and behind them; the fish jump from place to place, so they are in the stop motion too. The study reads a jump in light at 94.60; it is the water. Viewed every third frame to 96 s, four frames at large size, then on frames 0.4 s apart.
- **1:43.10–1:52.20** Out through the plants and the glass of the tank, past a white lamp, to a sideboard: five cut marks in 1.1 s, all steps of one move. Then three framed travel pictures among souvenirs. Inside each real frame the traveller changes pose, then the camera slides to the next frame; in the last one the figure turns and walks out of the side of the framed picture (111.6-112.2). Viewed every third frame at both ends, on frames 0.4 s apart for the middle frame.
- **1:52.30–1:58.56** A stepped move over a desk and a red cushion to a bare wall, where prints come round the corner: a man walks across a roof terrace toward an airport building. From 116.0 one print of an airliner on blue sky travels alone up the wall, across the window reveal, onto the glass, and at 117.4-118.5 hangs against the real sky above real rooftops. The print keeps its place in the frame while the room behind it jumps; that is what the study counts as a graphic match at 116.84. Viewed every third frame, every second from 115.4.
- **1:58.60–2:00.00** Real leaves of a houseplant come between the lens and the print, fill the frame out of focus (119.1-119.8) and part on a blurred print that sharpens into the next scene. The first of four joins hidden in a real thing passing the lens. Viewed every second frame.
- **2:00.00–2:04.40** A man in white walks out through glass doors in a blue-lit hall, print to print; then prints of an escalator with a small figure riding down are fanned so that they step down to a table's edge, and the camera sinks below the edge. Viewed every second frame, three frames at large size. An earlier note called the doors a train door; at large size they are the doors of a hall.
- **2:04.50–2:09.60** The second hidden join: a dark out-of-focus edge fills the frame (124.5-124.7), and out of it comes one print leaning on a white wall, a dark station with a yellow train coming in, the train blurred in the photograph itself. Then the paper subway. The train is a row of overlapping prints along a white shelf, each print one stretch of the train's side; the row is extended to the right a print at a time, so the train comes in. A man in a dark coat stands on the platform in the prints. The train stops (sharp prints, 126.4-127.5), the doors open at 127.6, he steps in at 127.8, the doors are shut at 128.0, and the train leaves: prints whose windows are smeared by motion blur, the row sliding. The camera stays level with the shelf and square to the train throughout. Viewed every second frame, eight frames at large size.
- **2:09.70–2:14.00** The third hidden join: a dark rough object crosses close to the lens (129.7-130.5). On the far side, prints of an overground train on a viaduct in a city, under a patterned cloth. The fourth: at 132.6 a wicker basket crosses the lens and its blurred weave fills the frame for 0.7 s. The study marks five cuts inside the basket (133.12-133.88); none is a cut. Viewed every second frame and on the cut sheets.
- **2:14.40–2:19.10** Prints of a man climbing a staircase, fixed to a white wall and moving up it. The passage plays twice with the same prints (134.7-136.2 and again 136.8-139.0): two flights of stairs from one set of pictures. Compared at large size.
- **2:19.60–2:26.60** Four prints stuck on a real window make one picture, two by two, with a real roof garden round them. Fireworks play inside the four; then a party, two men raising glasses, and the camera pushes in until the picture fills the frame.
- **2:26.68** The second matched cut inside the photographs: two men raising glasses at night, then two other men raising glasses under a blue sky, the glasses meeting at the same place in the frame. The camera pulls back: they stand in the basket of a balloon, and the print hangs in the room from a real turquoise balloon, which carries it up a stairwell (148.4-153.0). Viewed frame by frame at the cut, every third frame after.
- **2:33.40–2:38.60** Prints of a paraglider hang on threads down the stairwell, each lower than the last; the camera comes down with them and the last one stands on the floor. At 158.44 the print keeps its place while the camera's position jumps, the study's last graphic match. Viewed every third frame.
- **2:38.60–2:45.50** Runners in standing prints on the floor: one, then a group with numbers on their shirts. Each new print is set nearer the lens, so the runners come at the camera. The dissolve the study reads at 163.2 is a change of daylight between photographs. Viewed every third frame from 162.4 and every frame from 163.1 to 164.8; the first runners on frames 0.4 s apart.
- **2:45.50–2:50.50** The camera turns past prints seen edge-on to a man climbing stone steps in a wood. The prints climb a table's leg as he climbs and curl over the table's edge onto its top. Viewed every third frame at both ends, on frames 0.4 s apart between.
- **2:50.60–2:58.64** On the wooden table top an older man walks print to print along a picket fence to a group posed in front of a house. It is the house, the door and the fence, with the same number plate on it, of the first black-and-white print: the film opens on a group of children there and closes on a group of old people. The camera pushes in until the group fills the frame. Seen on frames 0.4 s apart to 176.4, every second frame after; the two pictures compared at large size.
- **2:58.68** Between two frames the group picture becomes the picture on the back of a camera: the same picture in the same place, a little brighter, with the camera's buttons now at the edge of the frame. There is no jump in the picture, and the study finds no cut here. Viewed every frame.
- **2:59.20–3:03.04** The pull-back shows a hand holding the camera; the hand turns it over and stands it on the table facing the lens, in steps of four frames. The camera then sits with nothing moving for 2.4 s. At 183.08 the maker's card: the only hard cut in the film to something unrelated. Viewed every frame to 180.8, every second frame after.

## Shot by shot

Times are from the start of the file. *w/s* = frame widths a second. The cut column is the cut **into** the shot.

| # | at | length | time | camera | frame | heard | cut into it |
|---|---|---|---|---|---|---|---|
| 0 | 0:00.00 | 5.80 s / 145 f | stop motion | holds still | eye 0.49, 0.51 | whistling, music | start |
| 1 | 0:05.80 | 9.68 s / 242 f | stop motion | holds still | eye 0.48, 0.42 | music, plucked string instrument | Graphic match (medium), Eye held in place (high) |
| 2 | 0:15.48 | 13.64 s / 341 f | stop motion | holds still | symmetrical 0.51; eye 0.49, 0.36 | music, plucked string instrument | Eye held in place (medium) |
| 3 | 0:29.12 | 0.08 s / 2 f | flash | holds still | eye 0.45, 0.46 | music, plucked string instrument | Eye held in place (high) |
| 4 | 0:29.20 | 3.04 s / 76 f | stop motion | holds still | eye 0.49, 0.41 | music, plucked string instrument | Eye held in place (high) |
| 5 | 0:32.24 | 0.72 s / 18 f | stop motion | holds still | eye 0.56, 0.32 | music, singing | Eye held in place (medium) |
| 6 | 0:32.96 | 1.84 s / 46 f | stop motion | holds still | eye 0.47, 0.50 | music, singing | Graphic match (medium), Eye held in place (high) |
| 7 | 0:34.80 | 0.36 s / 9 f | stop motion | holds still | eye 0.41, 0.44 | music, trombone | Eye held in place (medium) |
| 8 | 0:35.16 | 6.36 s / 159 f | stop motion | holds still | eye 0.51, 0.38 | music, guitar | A join made through a cover (medium) |
| 9 | 0:41.52 | 10.76 s / 269 f | stop motion | holds still | eye 0.42, 0.55 | music, guitar | Graphic match (medium), Eye held in place (medium) |
| 10 | 0:52.28 | 1.04 s / 26 f | stop motion | holds still | eye 0.47, 0.40 | music, singing | Eye held in place (high) |
| 11 | 0:53.32 | 5.68 s / 142 f | stop motion | holds still | symmetrical 0.62; eye 0.46, 0.47 | music, guitar | Movement carried across the cut (low), Same subject, new position (high), Eye held in place (high) |
| 12 | 0:59.00 | 9.32 s / 233 f | stop motion | holds still | symmetrical 0.66; eye 0.49, 0.42 | music, plucked string instrument | Cut on a hit (high), Centred frame to centred frame (medium) |
| 13 | 1:08.32 | 10.12 s / 253 f | stop motion | holds still | eye 0.42, 0.38 | music, plucked string instrument | Eye held in place (medium) |
| 14 | 1:18.44 | 0.16 s / 4 f | still | holds still | eye 0.45, 0.36 | music, singing | Eye held in place (high), Stepped time against flowing time (medium) |
| 15 | 1:18.60 | 0.16 s / 4 f | still | holds still | eye 0.42, 0.50 | music, plucked string instrument | plain cut |
| 16 | 1:18.76 | 0.64 s / 16 f | stop motion | holds still | eye 0.75, 0.39 | music, plucked string instrument | Eye held in place (medium), Stepped time against flowing time (medium) |
| 17 | 1:19.40 | 4.92 s / 123 f | stop motion | holds still | symmetrical 0.53; eye 0.45, 0.44 | music, singing | plain cut |
| 18 | 1:24.32 | 4.48 s / 112 f | stop motion | holds still | eye 0.48, 0.52 | music, guitar | Eye held in place (high) |
| 19 | 1:28.80 | 5.80 s / 145 f | stop motion | holds still | eye 0.51, 0.60 | music, guitar | Eye held in place (medium) |
| 20 | 1:34.60 | 2.76 s / 69 f | stop motion | holds still | eye 0.44, 0.53 | music, singing | Eye held in place (high), Smash in light (low) |
| 21 | 1:37.36 | 5.76 s / 144 f | stop motion | holds still | eye 0.55, 0.45 | music, singing | Graphic match (low), Eye held in place (high) |
| 22 | 1:43.12 | 0.16 s / 4 f | still | holds still | eye 0.56, 0.53 | music, singing | Eye held in place (medium), Stepped time against flowing time (medium) |
| 23 | 1:43.28 | 0.32 s / 8 f | live | holds still | eye 0.53, 0.45 | music, singing | plain cut |
| 24 | 1:43.60 | 0.48 s / 12 f | stop motion | holds still | eye 0.57, 0.36 | music, singing | Cut on a hit (high), Graphic match (medium), Eye held in place (medium), Stepped time against flowing time (medium) |
| 25 | 1:44.08 | 0.16 s / 4 f | still | holds still | eye 0.39, 0.45 | humming, music | Cut on a hit (medium), Stepped time against flowing time (medium) |
| 26 | 1:44.24 | 8.64 s / 216 f | stop motion | holds still | eye 0.52, 0.41 | music, singing | Stepped time against flowing time (medium) |
| 27 | 1:52.88 | 3.12 s / 78 f | stop motion | holds still | eye 0.48, 0.35 | speech, music | plain cut |
| 28 | 1:56.00 | 0.84 s / 21 f | stop motion | holds still | symmetrical 0.86; eye 0.51, 0.46 | music, percussion | Graphic match (low) |
| 29 | 1:56.84 | 0.20 s / 5 f | live | holds still | eye 0.51, 0.47 | music, plucked string instrument | Graphic match (medium), Eye held in place (medium), Stepped time against flowing time (medium) |
| 30 | 1:57.04 | 0.16 s / 4 f | still | holds still | eye 0.48, 0.45 | music, plucked string instrument | Eye held in place (high) |
| 31 | 1:57.20 | 0.84 s / 21 f | stop motion | holds still | symmetrical 0.69; eye 0.48, 0.48 | music, plucked string instrument | Eye held in place (high), Stepped time against flowing time (medium) |
| 32 | 1:58.04 | 0.56 s / 14 f | stop motion | holds still | eye 0.44, 0.45 | music, plucked string instrument | Eye held in place (medium), A join made through a cover (medium) |
| 33 | 1:58.60 | 0.48 s / 12 f | stop motion | holds still | eye 0.47, 0.43 | music, synthesizer | plain cut |
| 34 | 1:59.08 | 0.76 s / 19 f | stop motion | holds still | eye 0.50, 0.40 | foghorn, music | Eye held in place (high), Smash in light (medium) |
| 35 | 1:59.84 | 4.88 s / 122 f | stop motion | holds still | eye 0.60, 0.37 | music, speech | Eye held in place (medium) |
| 36 | 2:04.72 | 5.64 s / 141 f | stop motion | holds still | symmetrical 0.79; eye 0.49, 0.34 | music, plucked string instrument | A join made through a cover (medium) |
| 37 | 2:10.36 | 2.76 s / 69 f | stop motion | holds still | eye 0.57, 0.45 | music, speech | A join made through a cover (medium) |
| 38 | 2:13.12 | 0.16 s / 4 f | still | holds still | eye 0.65, 0.43 | music, synthesizer | Eye held in place (medium), Stepped time against flowing time (medium) |
| 39 | 2:13.28 | 0.28 s / 7 f | live | holds still | eye 0.59, 0.39 | music, synthesizer | Cut on a hit (medium), Eye held in place (medium) |
| 40 | 2:13.56 | 0.16 s / 4 f | still | holds still | eye 0.46, 0.44 | music, plucked string instrument | plain cut |
| 41 | 2:13.72 | 0.16 s / 4 f | still | holds still | eye 0.43, 0.41 | music, plucked string instrument | Cut on a hit (high), Eye held in place (high) |
| 42 | 2:13.88 | 2.80 s / 70 f | stop motion | holds still | symmetrical 0.79; eye 0.48, 0.38 | music, guitar | Cut on a hit (medium), Eye held in place (medium), Stepped time against flowing time (medium) |
| 43 | 2:16.68 | 2.56 s / 64 f | stop motion | holds still | symmetrical 0.55; eye 0.57, 0.39 | music, guitar | plain cut |
| 44 | 2:19.24 | 0.32 s / 8 f | stop motion | holds still | eye 0.39, 0.55 | music, guitar | plain cut |
| 45 | 2:19.56 | 0.16 s / 4 f | still | holds still | eye 0.43, 0.52 | music, guitar | Eye held in place (high), Stepped time against flowing time (medium) |
| 46 | 2:19.72 | 6.64 s / 166 f | stop motion | holds still | symmetrical 0.72; eye 0.47, 0.50 | music, singing | Cut on a hit (medium), Eye held in place (medium), Stepped time against flowing time (medium) |
| 47 | 2:26.36 | 0.32 s / 8 f | still | holds still | eye 0.48, 0.35 | music, synthesizer | Cut on a hit (medium), Graphic match (medium), Eye held in place (high), Stepped time against flowing time (medium) |
| 48 | 2:26.68 | 0.32 s / 8 f | still | holds still | eye 0.46, 0.38 | music, saxophone | Eye held in place (high) |
| 49 | 2:27.00 | 0.28 s / 7 f | still | holds still | eye 0.49, 0.29 | music, saxophone | Graphic match (low), Eye held in place (medium) |
| 50 | 2:27.28 | 3.64 s / 91 f | stop motion | holds still | eye 0.51, 0.49 | music, keyboard musical | Graphic match (low), Eye held in place (medium), Stepped time against flowing time (medium) |
| 51 | 2:30.92 | 0.16 s / 4 f | still | holds still | eye 0.50, 0.45 | music, singing | Eye held in place (high), Stepped time against flowing time (medium) |
| 52 | 2:31.08 | 0.80 s / 20 f | stop motion | holds still | eye 0.52, 0.45 | music, singing | Eye held in place (high), Stepped time against flowing time (medium) |
| 53 | 2:31.88 | 1.12 s / 28 f | stop motion | holds still | eye 0.58, 0.52 | music, singing | Eye held in place (medium) |
| 54 | 2:33.00 | 4.64 s / 116 f | stop motion | holds still | eye 0.44, 0.38 | music, singing | plain cut |
| 55 | 2:37.64 | 0.48 s / 12 f | stop motion | holds still | eye 0.53, 0.52 | humming, speech | plain cut |
| 56 | 2:38.12 | 0.32 s / 8 f | live | holds still | eye 0.50, 0.50 | music, singing | Eye held in place (high), Stepped time against flowing time (medium) |
| 57 | 2:38.44 | 0.16 s / 4 f | still | holds still | eye 0.52, 0.47 | music, singing | Graphic match (medium), Eye held in place (high) |
| 58 | 2:38.60 | 1.92 s / 48 f | stop motion | holds still | eye 0.51, 0.45 | music, plucked string instrument | Eye held in place (high), Stepped time against flowing time (medium) |
| 59 | 2:40.52 | 0.64 s / 16 f | stop motion | holds still | eye 0.46, 0.40 | speech, playing volleyball | Eye held in place (medium) |
| 60 | 2:41.16 | 4.64 s / 116 f | stop motion | holds still | eye 0.48, 0.37 | music, plucked string instrument | Eye held in place (high) |
| 61 | 2:45.80 | 4.80 s / 120 f | stop motion | holds still | eye 0.50, 0.45 | guitar, plucked string instrument | plain cut |
| 62 | 2:50.60 | 8.08 s / 202 f | stop motion | holds still | eye 0.50, 0.41 | guitar, plucked string instrument | Eye held in place (high) |
| 63 | 2:58.68 | 0.88 s / 22 f | stop motion | holds still | eye 0.50, 0.46 | guitar, plucked string instrument | Graphic match (high), Eye held in place (high) |
| 64 | 2:59.56 | 0.16 s / 4 f | still | holds still | eye 0.47, 0.46 | music, plucked string instrument | Same subject, new position (low), Eye held in place (medium), Stepped time against flowing time (medium) |
| 65 | 2:59.72 | 0.16 s / 4 f | still | holds still | eye 0.40, 0.33 | music, plucked string instrument | plain cut |
| 66 | 2:59.88 | 3.20 s / 80 f | still | holds still | eye 0.50, 0.47 | music, guitar | plain cut |
| 67 | 3:03.08 | 2.44 s / 61 f | still | holds still | symmetrical 0.75; eye 0.43, 0.47 | music, keyboard musical | Eye held in place (medium), Smash in light (high) |

## Why the connections work

Each cut that carries something, with the measurements that put it under its names. The reason is the craft argument for the technique; the numbers are what was measured at this cut.

- **0:05.80** (into shot 1; confidence high/medium). This cut works because the two frames share a shape (light map 0.29, outlines 0.83), so the new picture is first read as the old one changed; attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **0:15.48** (into shot 2; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **0:29.12** (into shot 3; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **0:29.20** (into shot 4; confidence high). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **0:32.24** (into shot 5; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **0:32.96** (into shot 6; confidence high/medium). This cut works because the two frames share a shape (light map 0.27, outlines 0.47), so the new picture is first read as the old one changed; attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **0:34.80** (into shot 7; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **0:35.16** (into shot 8; confidence medium). This cut works because the frame is covered or smeared for 2 frames (sharpness 0.19 of the footage around) and the new shot is there when it clears.
- **0:41.52** (into shot 9; confidence medium). This cut works because the two frames share a shape (light map 0.53, outlines 0.40), so the new picture is first read as the old one changed; attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **0:52.28** (into shot 10; confidence high). This cut works because attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **0:53.32** (into shot 11; confidence high/low). This cut works because it stays on the same subject from a new position (outlines 0.69, colour step 0.09): the viewer moves, the subject does not; attention stays where it was (0.02 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 1.00; 0.17 then 0.13 frame widths a second), so the eye keeps moving.
- **0:59.00** (into shot 12; confidence high/medium). Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 21 ms after a high-band hit, so the sound seems to cause it; both frames are centred and symmetrical (0.73, 0.80).
- **1:08.32** (into shot 13; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **1:18.44** (into shot 14; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once; time changes kind, from stop motion to still.
- **1:18.76** (into shot 16; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once; time changes kind, from still to stop motion.
- **1:24.32** (into shot 18; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **1:28.80** (into shot 19; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **1:34.60** (into shot 20; confidence high/low). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 190 to 127 (of 255): a hit for the eye.
- **1:37.36** (into shot 21; confidence high/low). This cut works because the two frames share a shape (light map 0.48, outlines -0.00), so the new picture is first read as the old one changed; attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **1:43.12** (into shot 22; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once; time changes kind, from stop motion to still.
- **1:43.60** (into shot 24; confidence high/medium). This cut works because the two frames share a shape (light map 0.32, outlines 0.51), so the new picture is first read as the old one changed; attention stays where it was (0.09 of the frame apart), so the new subject is found at once; time changes kind, from live to stop motion. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 12 ms after a high-band hit, so the sound seems to cause it.
- **1:44.08** (into shot 25; confidence medium). This cut works because time changes kind, from stop motion to still. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 37 ms before a high-band hit, so the sound seems to cause it.
- **1:44.24** (into shot 26; confidence medium). This cut works because time changes kind, from still to stop motion.
- **1:56.00** (into shot 28; confidence low). This cut works because the two frames share a shape (light map 0.53, outlines 0.08), so the new picture is first read as the old one changed.
- **1:56.84** (into shot 29; confidence medium). This cut works because the two frames share a shape (light map -0.20, outlines 0.47), so the new picture is first read as the old one changed; attention stays where it was (0.05 of the frame apart), so the new subject is found at once; time changes kind, from stop motion to live.
- **1:57.04** (into shot 30; confidence high). This cut works because attention stays where it was (0.01 of the frame apart), so the new subject is found at once.
- **1:57.20** (into shot 31; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once; time changes kind, from still to stop motion.
- **1:58.04** (into shot 32; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 11 frames (sharpness 0.36 of the footage around) and the new shot is there when it clears.
- **1:59.08** (into shot 34; confidence high/medium). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 140 to 52 (of 255): a hit for the eye.
- **1:59.84** (into shot 35; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **2:04.72** (into shot 36; confidence medium). This cut works because the frame is covered or smeared for 4 frames (sharpness 0.37 of the footage around) and the new shot is there when it clears.
- **2:10.36** (into shot 37; confidence medium). This cut works because the frame is covered or smeared for 9 frames (sharpness 0.18 of the footage around) and the new shot is there when it clears.
- **2:13.12** (into shot 38; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once; time changes kind, from stop motion to still.
- **2:13.28** (into shot 39; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 40 ms before a high-band hit, so the sound seems to cause it.
- **2:13.72** (into shot 41; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 1 ms after a high-band hit, so the sound seems to cause it.
- **2:13.88** (into shot 42; confidence medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once; time changes kind, from still to stop motion. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 31 ms after a high-band hit, so the sound seems to cause it.
- **2:19.56** (into shot 45; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once; time changes kind, from stop motion to still.
- **2:19.72** (into shot 46; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once; time changes kind, from still to stop motion. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 34 ms after a high-band hit, so the sound seems to cause it.
- **2:26.36** (into shot 47; confidence high/medium). This cut works because the two frames share a shape (light map 0.48, outlines 0.30), so the new picture is first read as the old one changed; attention stays where it was (0.02 of the frame apart), so the new subject is found at once; time changes kind, from stop motion to still. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 29 ms after a high-band hit, so the sound seems to cause it.
- **2:26.68** (into shot 48; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **2:27.00** (into shot 49; confidence low/medium). This cut works because the two frames share a shape (light map 0.49, outlines 0.08), so the new picture is first read as the old one changed; attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **2:27.28** (into shot 50; confidence low/medium). This cut works because the two frames share a shape (light map 0.66, outlines 0.15), so the new picture is first read as the old one changed; attention stays where it was (0.06 of the frame apart), so the new subject is found at once; time changes kind, from still to stop motion.
- **2:30.92** (into shot 51; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once; time changes kind, from stop motion to still.
- **2:31.08** (into shot 52; confidence high/medium). This cut works because attention stays where it was (0.00 of the frame apart), so the new subject is found at once; time changes kind, from still to stop motion.
- **2:31.88** (into shot 53; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **2:38.12** (into shot 56; confidence high/medium). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once; time changes kind, from stop motion to live.
- **2:38.44** (into shot 57; confidence high/medium). This cut works because the two frames share a shape (light map 0.41, outlines 0.50), so the new picture is first read as the old one changed; attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **2:38.60** (into shot 58; confidence high/medium). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once; time changes kind, from still to stop motion.
- **2:40.52** (into shot 59; confidence medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **2:41.16** (into shot 60; confidence high). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **2:50.60** (into shot 62; confidence high). This cut works because attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **2:58.68** (into shot 63; confidence high). This cut works because the two frames share a shape (light map 0.76, outlines 0.53), so the new picture is first read as the old one changed; attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **2:59.56** (into shot 64; confidence low/medium). This cut works because it stays on the same subject from a new position (outlines 0.45, colour step 0.29): the viewer moves, the subject does not; attention stays where it was (0.05 of the frame apart), so the new subject is found at once; time changes kind, from stop motion to still.
- **3:03.08** (into shot 67; confidence high/medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 109 to 4 (of 255): a hit for the eye.

13 of 67 cuts carry nothing that was measured: 1:18.60, 1:19.40, 1:43.28, 1:52.88, 1:58.60, 2:13.56, 2:16.68, 2:19.24, 2:33.00, 2:37.64, 2:45.80, 2:59.72, 2:59.88.

## Passages

- **0:05.80** held breath: 9.68 s, 3.18× the shots around it.
- **0:15.48** held breath: 13.64 s, 5.59× the shots around it.
- **1:08.32** held breath: 10.12 s, 3.4× the shots around it.
- **1:28.80** held breath: 5.80 s, 3.41× the shots around it.
- **1:37.36** held breath: 5.76 s, 3.56× the shots around it.
- **1:43.12** burst: 4 shots averaging 0.28 s.
- **1:44.24** held breath: 8.64 s, 33.23× the shots around it.
- **1:52.88** held breath: 3.12 s, 7.8× the shots around it.
- **1:59.84** held breath: 4.88 s, 7.39× the shots around it.
- **2:04.72** held breath: 5.64 s, 10.85× the shots around it.
- **2:10.36** held breath: 2.76 s, 7.26× the shots around it.
- **2:13.12** burst: 4 shots averaging 0.19 s.
- **2:13.88** held breath: 2.80 s, 12.73× the shots around it.
- **2:16.68** held breath: 2.56 s, 8.53× the shots around it.
- **2:19.72** held breath: 6.64 s, 20.75× the shots around it.
- **2:27.28** held breath: 3.64 s, 6.5× the shots around it.
- **2:33.00** held breath: 4.64 s, 7.25× the shots around it.
- **2:41.16** held breath: 4.64 s, 6.11× the shots around it.
- **2:45.80** held breath: 4.80 s, 6.32× the shots around it.
- **2:50.60** held breath: 8.08 s, 5.77× the shots around it.
- **2:59.88** held breath: 3.20 s, 3.64× the shots around it.
- **3:03.08** held breath: 2.44 s, 4.69× the shots around it.
- **0:32.24** a barrage of single frames: 11 changes of picture in 18 frames.
- **1:18.92** strobe: 4 frames of another look inside one shot.
- **1:36.40** strobe: 8 frames of another look inside one shot.
- **1:59.08** a barrage of single frames: 6 changes of picture in 19 frames.
- **0:52.28** orange carried through 13 of 16 shots (shots 10–25; low confidence).
- **1:44.24** cyan carried through 8 of 10 shots (shots 26–35; low confidence).
- **2:26.68** azure carried through 3 of 4 shots (shots 48–51; low confidence).
- **2:59.56** red carried through 3 of 3 shots (shots 64–66; low confidence).

