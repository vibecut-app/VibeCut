# In Japan - 2015 — shot-by-shot breakdown

*Vincent Urban. Written by `python -m filmstudy run in-japan` (study version 1); edit the notes file, not this page.*

## What each statement rests on

- **motion**: measured on every frame at the film's own frame rate (256 pixels across)
- **still**: measured on single frames
- **audio**: measured on the sound track (never listened to)
- **apple vision**: Apple's on-device attention model: a model's opinion, not a measurement
- **apple sound**: Apple's on-device sound classifier: a model's opinion, not a measurement
- **viewed**: a person or the analyst looked at the film's own frames on a contact sheet

Confidence on a named technique: *high* = the test is passed with room to spare on a reading that can be trusted there; *medium* = passed; *low* = near the limit, or one side of the cut is a stepped passage where frame-to-frame movement is a guess. Every limit is a first guess, not yet calibrated.

## In numbers

- 188 shots in 243.0 s: median 0.92 s, mean 1.29 s, a tenth under 0.41 s, a tenth over 2.06 s; shortest 1 frame(s), longest 19.94 s; unevenness 1.33.
- Screen time by kind of time: live 192.4 s, stepped 40.8 s, still 8.0 s, stop motion 1.5 s, flash 0.3 s.
- Stepped and live footage: 48 switches where the same shots in random order would give 67.4 (p of so few 0.000); stepped shots come in runs of [4, 1, 2, 2, 2, 3, 1, 1, 7, 2, 3, 1, 1, 1, 2, 1, 2, 2, 1, 1, 1, 1, 1, 1].
- Framing: across 188 shots the eye is asked to the same place, 0.50 across and 0.45 down; 72% of shots are within a tenth of the frame of it (typical distance 0.06). *apple vision*
- Colour: 58 shots sit in threads of three or more sharing an accent colour, against 40.7 if the same shots came in random order (p 0.002). 0 shots return to a picture seen earlier.
- Distance from cuts to hits: onset strength around the cuts peaks 31 ms before the cut (strength +0.34 against +0.14 at the cut itself; p 0.000 against the same cuts slid to random places).
- Cuts against the sound. any hit: 45% of cuts within 50 ms, 42% expected by chance (z +0.8, p 0.238); strong hits: 21% of cuts within 50 ms, 14% expected by chance (z +2.5, p 0.010); low hits: too few to test; the tracked beat: 19% of cuts within 50 ms, 14% expected by chance (z +2.1, p 0.033).
- Where cuts sit in the beat (151 cuts, beat 0.569 s at 105.54 BPM): beat bunching 0.08 (p 0.398, offset +63 ms); half beat bunching 0.07 (p 0.526, offset +26 ms); third bunching 0.09 (p 0.317, offset -5 ms); quarter bunching 0.04 (p 0.804, offset +18 ms).

## Techniques found, and whether they beat chance

For the techniques read from single frames, *chance* is how often the end of one shot and the start of a shot that does **not** follow it pass the same test (800 such pairs). A technique no more common at the real cuts than that is how this film frames its shots in general, not something done at the cut.

| technique | found | high / medium / low | share of cuts | by chance | verdict |
|---|---|---|---|---|---|
| Eye held in place | 110 | 41 / 69 / 0 | 59% | 48% | above chance (p 0.002) |
| Smash in light | 45 | 15 / 19 / 11 | 24% | 31% | not above chance (p 0.98) |
| Stepped time against flowing time | 44 | 0 / 44 / 0 | | | counted, no chance rate |
| Stepped time (hyperlapse, timelapse) | 42 | 0 / 42 / 0 | | | counted, no chance rate |
| Cut on a hit | 41 | 29 / 12 / 0 | 21% | 14% | above chance (p 0.010) |
| A push-in (or pull-out) carried through places | 27 | 0 / 0 / 27 | 14% | 8% | above chance (p 0.005) |
| Movement carried across the cut | 15 | 2 / 2 / 11 | 8% | 5% | not above chance (p 0.08) |
| Centred frame to centred frame | 12 | 3 / 7 / 2 | 6% | 5% | not above chance (p 0.25) |
| Held breath | 12 | 12 / 0 / 0 | | | counted, no chance rate |
| A colour carried from shot to shot | 11 | 0 / 11 / 0 | | | counted, no chance rate |
| Movement reversed at the cut | 10 | 2 / 2 / 6 | 5% | 5% | not above chance (p 0.43) |
| Dissolve, dip or fade | 10 | 0 / 10 / 0 | | | counted, no chance rate |
| Speed change inside a shot | 9 | 0 / 0 / 9 | | | counted, no chance rate |
| Graphic match | 7 | 0 / 3 / 4 | 4% | 3% | not above chance (p 0.27) |
| Flash frame | 6 | 6 / 0 / 0 | | | counted, no chance rate |
| A join made through a cover | 5 | 0 / 4 / 1 | | | counted, no chance rate |
| Held frame | 4 | 0 / 4 / 0 | | | counted, no chance rate |
| Strobe | 4 | 0 / 4 / 0 | | | counted, no chance rate |
| Same subject, new position | 3 | 0 / 3 / 0 | 2% | 0% | above chance (p 0.002) |
| Stop motion / held cadence | 2 | 0 / 2 / 0 | | | counted, no chance rate |
| Leading lines carried on | 1 | 0 / 1 / 0 | 0% | 0% | not above chance (p 0.21) |
| A barrage of single frames | 1 | 0 / 1 / 0 | | | counted, no chance rate |
| A chain of pushes | 1 | 0 / 1 / 0 | | | counted, no chance rate |

## Looked at by eye

Written by the analyst from the film's own frames on contact sheets (evidence: *viewed*). These say what is in the picture, which no measurement here can.

- **0:00.00–0:03.25** A view from a platform through the windows of a standing train, held 3.25 s with a few repeated frames around 2.0-2.3 s. The sound classifier hears sliding doors and a train here, before any music is certain.
- **0:03.25–0:09.26** Trains and train doors under a layer of triangular facets (the picture looks multiply exposed and broken into angular shards). White carriage doors alternate with dark interiors, so the light jumps at most cuts. No physical paper object is visible in these frames. This passage is several exposures at once with quick blends, so its cuts are soft: the shot count here is a lower bound (a hard change at 5.96 s is not in the list).
- **0:09.26–0:10.51** The title, large italic capitals over a wall of yellow lights, flickering against a blue version of itself for single frames (a strobe, 10 frames at 9.68 s).
- **0:10.55–0:12.35** The same title as a lit sign on a rooftop at night, the camera pulling out and turning: the title was put into the world, then left behind.
- **0:12.35–0:15.93** A blue screen with a map and a cartoon figure, then down from it.
- **0:15.93–0:19.31** Faces, centred: eyes in close-up, a woman in white make-up from the front and in profile (held frames), dancers in a parade.
- **0:19.31–0:23.77** A train conductor pointing, gauges, then rails seen from the front of a funicular with the lines meeting at the top of the frame (stepped).
- **0:23.77–0:28.45** One place in five steps back. Stone figures, then a red-lit temple gate at night seen close, then from further off, then from inside the shopping arcade that leads to it, then from further down the arcade. Every shot pulls out, the gate stays in the middle, and the arcade's roof lines meet on it. Four of these shots are stepped (a new photograph each frame).
- **0:28.45–0:32.24** A person from behind as a black shape against the lit arcade, a dancer's shadow on a blue wall, trainers stepping (their colour changes frame to frame), a dancer's hands.
- **0:32.24–0:38.66** Daylight: a man clapping and laughing, dancers lit pink, then a crowd in black dancing, held 2.84 s.
- **0:38.66–0:42.54** Kendo, details before the room: men seated and bowing, a hand tightening a strap, a glove, the tip of a bamboo sword, a mask filling the frame, and only then the two fencers seen wide. The two cuts into and out of the mask reverse the camera's direction (0:41.00, 0:41.71).
- **0:42.54–0:49.05** Neon. An animated billboard, then two different streets of signs seen from below with the camera sweeping the same way at the same speed across the cut at 46.34 s (0.87 then 0.91 frame widths a second), a man looking up, a dense street of signs (stepped).
- **0:49.05–0:51.88** From the brightest, busiest street straight to a dark bamboo forest with one shaft of light, held 2.84 s. The picture goes from mean brightness 56 to 27 (of 255) and from 0.15 frame widths a second of movement to none, while the sound gets 5 dB louder, not quieter: the stillness is in the picture only.
- **0:51.88–1:01.19** A red thread through different subjects: a stone fox with a red bib, a stone guardian, small red gates with fox figures in red, large red gates, a red-painted guardian figure, then monks in orange on a bridge from far, nearer, and from behind. The subject changes at every cut; the colour does not.
- **1:01.50–1:03.50** A patterned ceiling lantern seen from below, turning in steps, then a cut straight into the red gates. Seen on frames 0.75 s apart and on the cut sheet.
- **1:03.50–1:10.60** A tunnel of red gates. Nine cuts viewed frame by frame: every piece moves forward through the gates, and each cut jumps further along the same tunnel while the forward movement goes on (pieces of 4 to 40 frames). The vanishing point stays near the middle of the frame through every jump.
- **1:10.60–1:18.70** Feet walking, seen from above, then one 5.5 s shot of a person walking through a shop in stop-go steps. The sound falls about 9 dB here (from -13 to -22 dB) and rises again at the cut to the train.
- **1:18.70–1:25.50** A forward rush at night from the front of a train: tracks, streaks of a tunnel, towers, a station, then dark bamboo with a zoom streak. Four cuts viewed: each new place keeps rushing forward toward the middle of the frame. This is the clearest case of one push carried through different locations.
- **1:25.50–1:27.70** A tower in a night skyline, then 30 changes of picture in 40 frames (1.7 s): close views of the tower's orange lattice from many angles, most held one frame. Every frame viewed. It ends on a hard cut to a crowd under umbrellas.
- **1:27.70–1:45.90** Night city in rain, a street performer, masked people, a neon canal, a bridge at dusk, a red pagoda against sky. Seen on frames 0.75 s apart only.
- **1:45.90–1:54.60** A sumo hall from above, then the wrestlers close; stage dancers; a shouting face in the dark. Between 112 and 114 s the picture flickers to black several times (the detector reads a strobe of 24 frames).
- **1:55.00–2:01.00** A hand with a ring in near darkness, held 5.6 s, then a man's face lit warm from the side, then a taxi sign. The slowest passage of the middle of the film.
- **2:02.00–2:09.50** A railway signal against wires, a train passing, empty seats, a conductor. The sound classifier names a train horn and rail sounds in this same stretch (a model's opinion; nobody listened).
- **2:09.70–2:48.00** Forest, a wall of snow with two small walkers (held 4.2 s), sunset, mist over forest, a shrine in a pond, graves, a domed ruin at dusk, people praying, a statue against the sky, a gate in the sea, a gate with the sun behind it. Seen on frames 0.75 s apart only.
- **2:48.00–3:03.70** A waterfall with onlookers, steam, a snow mountain, then a mountain across water passing from night into day in one 8.8 s shot, then a city passing from dusk into night.
- **3:03.70–3:09.50** A man in silhouette before a wall of angular mirrored facets, then a figure with raised arms against paper screens. The facets are the same angular shards that lie over the trains at 0:03-0:09, so the opening's layer is very likely this wall laid over the train pictures. The cut into it comes off a fast push toward a night skyline (3.1 a second).
- **3:09.90–3:36.10** Daylight street life in quick shots: a pigeon taking off (the cut lands on the take-off and on a hit), a crossing, a lantern, faces, festival dancers, drummers, a woman smiling in a kimono. 9 to 11 cuts every ten seconds, ending in a strobe of 9 frames at 3:36.
- **3:36.70–4:03.10** Sunset, then the credits over slowed, blue-tinted pictures from earlier in the film, read as one 19.9 s passage; a closing card held 6.3 s; the sound fades from 4:00.

## Shot by shot

Times are from the start of the file. *w/s* = frame widths a second. The cut column is the cut **into** the shot.

| # | at | length | time | camera | frame | heard | cut into it |
|---|---|---|---|---|---|---|---|
| 0 | 0:00.00 | 3.25 s / 78 f | live | holds still | eye 0.40, 0.46 | door, music | start |
| 1 | 0:03.25 | 1.46 s / 35 f | live | moves left, pulls out, rolls (0.09 w/s, zoom -0.04/s) | symmetrical 0.55; eye 0.52, 0.36 | gunshot gunfire, fowl | Cut on a hit (high) |
| 2 | 0:04.71 | 0.58 s / 14 f | live | moves right, rolls (0.05 w/s) | eye 0.49, 0.45 | air horn, truck | Eye held in place (medium), Centred frame to centred frame (medium), Smash in light (high) |
| 3 | 0:05.30 | 2.08 s / 50 f | stepped | holds still | symmetrical 0.70; eye 0.51, 0.46 | music, speech | Eye held in place (medium), Smash in light (high), Stepped time against flowing time (medium) |
| 4 | 0:07.38 | 0.38 s / 9 f | stepped | moves left, rolls (0.06 w/s) | eye 0.49, 0.49 | trombone, brass instrument | Graphic match (low), Smash in light (high) |
| 5 | 0:07.76 | 1.50 s / 36 f | stepped | holds still | symmetrical 0.80; eye 0.49, 0.46 | music, firecracker | Eye held in place (medium) |
| 6 | 0:09.26 | 1.25 s / 30 f | stepped | holds still | symmetrical 0.69; eye 0.52, 0.39 | music, guitar | Graphic match (low), Eye held in place (medium), Smash in light (high) |
| 7 | 0:10.51 | 0.04 s / 1 f | flash |  | symmetrical 0.50; eye 0.40, 0.49 | plucked string instrument, guitar | Cut on a hit (medium), Centred frame to centred frame (low) |
| 8 | 0:10.55 | 1.79 s / 43 f | live | moves right, pulls out, rolls (0.06 w/s, zoom -0.42/s) | eye 0.54, 0.47 | music, plucked string instrument | Cut on a hit (high), Eye held in place (medium) |
| 9 | 0:12.35 | 1.79 s / 43 f | live | moves right, pushes in, rolls (0.23 w/s, zoom +0.20/s) | eye 0.49, 0.48 | music, keyboard musical | Cut on a hit (high) |
| 10 | 0:14.14 | 0.04 s / 1 f | flash |  | eye 0.53, 0.30 | guitar, music | Cut on a hit (medium) |
| 11 | 0:14.18 | 1.75 s / 42 f | live | tilts down, pulls out (0.17 w/s, zoom -0.05/s) | eye 0.59, 0.36 | music, guitar | Cut on a hit (high), Eye held in place (medium) |
| 12 | 0:15.93 | 0.71 s / 17 f | live | holds still | symmetrical 0.93; eye 0.50, 0.51 | guitar, plucked string instrument | Smash in light (medium) |
| 13 | 0:16.64 | 0.58 s / 14 f | still | holds still | symmetrical 0.55; eye 0.50, 0.46 | music, saxophone | Eye held in place (high), Centred frame to centred frame (low) |
| 14 | 0:17.23 | 0.38 s / 9 f | still | holds still | eye 0.53, 0.49 | fly buzz, music | Eye held in place (medium) |
| 15 | 0:17.60 | 0.63 s / 15 f | live | moves left (0.06 w/s) | eye 0.45, 0.34 | saxophone, wind instrument | Smash in light (medium) |
| 16 | 0:18.23 | 1.08 s / 26 f | stepped | moves left, pulls out, rolls (0.18 w/s, zoom -0.31/s) | eye 0.52, 0.42 | music, guitar | Eye held in place (medium), Stepped time against flowing time (medium) |
| 17 | 0:19.31 | 1.58 s / 38 f | live | tilts up, pushes in (0.08 w/s, zoom +0.09/s) | eye 0.58, 0.34 | music, plucked string instrument | Smash in light (low), Stepped time against flowing time (medium) |
| 18 | 0:20.90 | 0.67 s / 16 f | live | moves right, rolls (0.12 w/s) | eye 0.51, 0.36 | music, brass instrument | Eye held in place (high) |
| 19 | 0:21.56 | 0.75 s / 18 f | stepped | tilts up, pulls out, rolls (0.19 w/s, zoom -0.21/s) | eye 0.52, 0.34 | music, saxophone | Cut on a hit (high), Eye held in place (high), Stepped time against flowing time (medium) |
| 20 | 0:22.31 | 0.38 s / 9 f | stepped | tilts up, pushes in, rolls (0.17 w/s, zoom +0.08/s) | lines meet at 0.53, -0.06; eye 0.58, 0.33 | saxophone, music | Cut on a hit (medium), Eye held in place (high) |
| 21 | 0:22.69 | 1.08 s / 26 f | live | tilts down, pushes in, rolls (0.18 w/s, zoom +1.87/s) | eye 0.50, 0.53 | music, guitar | A push-in (or pull-out) carried through places (low), Eye held in place (high), A join made through a cover (medium), Stepped time against flowing time (medium) |
| 22 | 0:23.77 | 1.17 s / 28 f | stepped | tilts up, pulls out (0.12 w/s, zoom -0.81/s) | eye 0.48, 0.59 | music, guitar | Eye held in place (medium), Stepped time against flowing time (medium) |
| 23 | 0:24.94 | 1.54 s / 37 f | stepped | pulls out (zoom -1.15/s) | symmetrical 0.84; eye 0.53, 0.40 | music, guitar | A push-in (or pull-out) carried through places (low) |
| 24 | 0:26.48 | 0.96 s / 23 f | live | tilts up, pulls out (0.07 w/s, zoom -0.86/s) | symmetrical 0.79; eye 0.51, 0.43 | music, guitar | A push-in (or pull-out) carried through places (low), Same subject, new position (medium), Eye held in place (high), Stepped time against flowing time (medium) |
| 25 | 0:27.44 | 0.38 s / 9 f | stepped | tilts up, pulls out, rolls (0.20 w/s, zoom -0.53/s) | eye 0.60, 0.46 | music, guitar | A push-in (or pull-out) carried through places (low), Eye held in place (high), Stepped time against flowing time (medium) |
| 26 | 0:27.82 | 0.63 s / 15 f | stepped | moves left, pulls out, rolls (0.15 w/s, zoom -0.32/s) | symmetrical 0.55; lines meet at 0.52, 0.58; eye 0.43, 0.47 | music, guitar | Cut on a hit (high), Movement carried across the cut (low), A push-in (or pull-out) carried through places (low), Leading lines carried on (medium) |
| 27 | 0:28.45 | 1.21 s / 29 f | live | tilts down, pulls out (0.07 w/s, zoom -0.08/s) | symmetrical 0.77; eye 0.53, 0.46 | music, guitar | Eye held in place (medium), Centred frame to centred frame (medium), Stepped time against flowing time (medium) |
| 28 | 0:29.66 | 0.71 s / 17 f | stop motion | moves right (0.22 w/s) | eye 0.52, 0.42 | music, guitar | Cut on a hit (high), Eye held in place (medium), Smash in light (medium), Stepped time against flowing time (medium) |
| 29 | 0:30.36 | 0.46 s / 11 f | stepped | moves right, pushes in, rolls (0.08 w/s, zoom +0.05/s) | eye 0.53, 0.29 | music, guitar | plain cut |
| 30 | 0:30.82 | 1.42 s / 34 f | stepped | tilts up, pushes in (0.28 w/s, zoom +0.11/s) | eye 0.38, 0.43 | music, guitar | Movement carried across the cut (low) |
| 31 | 0:32.24 | 2.13 s / 51 f | live | moves right, pushes in, rolls (0.21 w/s, zoom +0.11/s) | eye 0.65, 0.39 | singing, baby crying | Smash in light (low), Stepped time against flowing time (medium) |
| 32 | 0:34.37 | 0.83 s / 20 f | live | moves left, rolls (0.17 w/s) | eye 0.46, 0.40 | music, baby laughter | Movement carried across the cut (high), Eye held in place (medium) |
| 33 | 0:35.20 | 2.84 s / 68 f | live | holds still | symmetrical 0.61; eye 0.50, 0.31 | music, plucked string instrument | Eye held in place (high) |
| 34 | 0:38.04 | 0.63 s / 15 f | stepped | moves left, pushes in, rolls (0.32 w/s, zoom +0.05/s) | eye 0.50, 0.41 | music, saxophone | Cut on a hit (high), Stepped time against flowing time (medium) |
| 35 | 0:38.66 | 0.96 s / 23 f | live | moves left, pulls out, rolls (0.18 w/s, zoom -0.20/s) | eye 0.51, 0.40 | music, guitar | Stepped time against flowing time (medium) |
| 36 | 0:39.62 | 0.75 s / 18 f | live | holds still | eye 0.49, 0.40 | music, guitar | plain cut |
| 37 | 0:40.37 | 0.63 s / 15 f | live | moves left, pulls out (0.12 w/s, zoom -0.11/s) | eye 0.55, 0.29 | guitar, music | plain cut |
| 38 | 0:41.00 | 0.71 s / 17 f | live | tilts down, rolls (0.41 w/s) | eye 0.47, 0.37 | music, guitar | Cut on a hit (high), Movement reversed at the cut (medium), Eye held in place (high) |
| 39 | 0:41.71 | 0.83 s / 20 f | live | tilts up (0.13 w/s) | eye 0.51, 0.37 | music, screaming | Movement reversed at the cut (medium), Eye held in place (medium) |
| 40 | 0:42.54 | 0.75 s / 18 f | live | moves right, pushes in (0.13 w/s, zoom +0.14/s) | symmetrical 0.50; eye 0.51, 0.46 | music, brass instrument | plain cut |
| 41 | 0:43.29 | 3.04 s / 73 f | live | moves left, pulls out, rolls (0.77 w/s, zoom -0.04/s) | eye 0.47, 0.55 | music, plucked string instrument | Eye held in place (high) |
| 42 | 0:46.34 | 1.00 s / 24 f | live | moves left, pulls out, rolls (0.69 w/s, zoom -0.09/s) | eye 0.49, 0.47 | music, plucked string instrument | Movement carried across the cut (low), Eye held in place (medium) |
| 43 | 0:47.34 | 1.71 s / 41 f | stepped | moves left, pushes in, rolls (0.09 w/s, zoom +0.75/s) | eye 0.51, 0.51 | music, saxophone | Cut on a hit (high), Movement carried across the cut (low), Eye held in place (medium), Stepped time against flowing time (medium) |
| 44 | 0:49.05 | 2.84 s / 68 f | live | holds still | symmetrical 0.88; eye 0.51, 0.41 | music, saxophone | Stepped time against flowing time (medium) |
| 45 | 0:51.88 | 0.92 s / 22 f | live | moves right, pulls out (0.03 w/s, zoom -0.08/s) | eye 0.54, 0.40 | music, guitar | Cut on a hit (high), Eye held in place (high) |
| 46 | 0:52.80 | 0.88 s / 21 f | live | holds still | eye 0.43, 0.39 | music, percussion | Cut on a hit (high) |
| 47 | 0:53.68 | 1.00 s / 24 f | live | pulls out (zoom -0.08/s) | eye 0.50, 0.45 | music, brass instrument | Cut on a hit (medium), Eye held in place (medium) |
| 48 | 0:54.68 | 1.75 s / 42 f | live | moves left, pushes in, rolls (0.38 w/s, zoom +0.04/s) | symmetrical 0.68; eye 0.47, 0.54 | music, skateboard | Eye held in place (medium) |
| 49 | 0:56.43 | 0.75 s / 18 f | live | moves left, pushes in (0.03 w/s, zoom +0.19/s) | eye 0.53, 0.38 | music, brass instrument | Cut on a hit (high) |
| 50 | 0:57.18 | 0.67 s / 16 f | live | pushes in (zoom +0.09/s) | eye 0.49, 0.44 | music, saxophone | Eye held in place (medium) |
| 51 | 0:57.85 | 0.83 s / 20 f | live | tilts up, pushes in, rolls (0.18 w/s, zoom +0.32/s) | eye 0.62, 0.37 | music, brass instrument | plain cut |
| 52 | 0:58.68 | 0.79 s / 19 f | live | holds still | symmetrical 0.58; eye 0.52, 0.47 | music, brass instrument | plain cut |
| 53 | 0:59.48 | 1.17 s / 28 f | live | moves right (0.11 w/s) | eye 0.48, 0.54 | music, brass instrument | Eye held in place (high) |
| 54 | 1:00.64 | 0.79 s / 19 f | live | pulls out (zoom -0.11/s) | eye 0.55, 0.39 | music, typewriter | plain cut |
| 55 | 1:01.44 | 2.08 s / 50 f | live | moves left, pushes in, rolls (0.28 w/s, zoom +0.06/s) | symmetrical 0.78; eye 0.51, 0.40 | music, brass instrument | plain cut |
| 56 | 1:03.52 | 0.04 s / 1 f | flash |  | eye 0.46, 0.46 | music, gunshot gunfire | Eye held in place (high) |
| 57 | 1:03.56 | 0.83 s / 20 f | stepped | moves left, pushes in, rolls (0.18 w/s, zoom +0.95/s) | symmetrical 0.53; eye 0.49, 0.49 | music, gunshot gunfire | Eye held in place (medium) |
| 58 | 1:04.40 | 0.25 s / 6 f | stepped | tilts up, pushes in, rolls (0.35 w/s, zoom +0.85/s) | eye 0.49, 0.49 | music, percussion | Cut on a hit (high), A push-in (or pull-out) carried through places (low), Eye held in place (medium) |
| 59 | 1:04.65 | 0.17 s / 4 f | stepped | moves right, pushes in, rolls (0.10 w/s, zoom +2.30/s) | eye 0.47, 0.49 | music, door | Cut on a hit (medium), A push-in (or pull-out) carried through places (low), Eye held in place (high) |
| 60 | 1:04.81 | 1.63 s / 39 f | stepped | moves right, pushes in, rolls (0.34 w/s, zoom +1.57/s) | eye 0.52, 0.50 | music, trombone | A push-in (or pull-out) carried through places (low), Eye held in place (high) |
| 61 | 1:06.44 | 0.46 s / 11 f | stepped | moves right, pushes in (0.46 w/s, zoom +1.98/s) | eye 0.48, 0.51 | music, brass instrument | Cut on a hit (high), Movement carried across the cut (low), A push-in (or pull-out) carried through places (low), Eye held in place (high) |
| 62 | 1:06.90 | 1.08 s / 26 f | stepped | moves right, pushes in, rolls (0.46 w/s, zoom +0.77/s) | eye 0.48, 0.41 | music, brass instrument | Movement reversed at the cut (low), A push-in (or pull-out) carried through places (low), Eye held in place (medium) |
| 63 | 1:07.98 | 0.63 s / 15 f | stepped | moves left, pushes in, rolls (0.22 w/s, zoom +1.18/s) | symmetrical 0.67; eye 0.51, 0.55 | trombone, music | Cut on a hit (medium), A push-in (or pull-out) carried through places (low) |
| 64 | 1:08.61 | 0.08 s / 2 f | flash | moves left, pushes in, rolls (0.99 w/s, zoom +2.67/s) | eye 0.46, 0.51 | music, fly buzz | Movement carried across the cut (low), A push-in (or pull-out) carried through places (low), Eye held in place (high) |
| 65 | 1:08.69 | 0.25 s / 6 f | stepped | tilts down, pushes in, rolls (0.28 w/s, zoom +2.00/s) | eye 0.50, 0.46 | music, fly buzz | A push-in (or pull-out) carried through places (low), Eye held in place (medium) |
| 66 | 1:08.94 | 0.42 s / 10 f | stepped | moves right, pushes in, rolls (0.24 w/s, zoom +0.71/s) | eye 0.51, 0.46 | music, fly buzz | A push-in (or pull-out) carried through places (low), Eye held in place (high) |
| 67 | 1:09.36 | 3.79 s / 91 f | live | tilts up, pushes in, rolls (0.65 w/s, zoom +0.32/s) | eye 0.49, 0.46 | music, brass instrument | Movement carried across the cut (low), A push-in (or pull-out) carried through places (low), Eye held in place (high), Stepped time against flowing time (medium) |
| 68 | 1:13.16 | 5.55 s / 133 f | live | holds still | eye 0.52, 0.45 | music, saxophone | Cut on a hit (medium) |
| 69 | 1:18.70 | 2.63 s / 63 f | stepped | moves left, pushes in, rolls (0.14 w/s, zoom +0.19/s) | eye 0.48, 0.53 | music, saxophone | Cut on a hit (high), Eye held in place (medium), Smash in light (medium), Stepped time against flowing time (medium) |
| 70 | 1:21.33 | 2.54 s / 61 f | stepped | tilts down, pushes in, rolls (0.23 w/s, zoom +1.18/s) | eye 0.53, 0.48 | music, plucked string instrument | A push-in (or pull-out) carried through places (low), Eye held in place (medium) |
| 71 | 1:23.88 | 1.63 s / 39 f | stepped | moves right, pushes in, rolls (0.24 w/s, zoom +0.45/s) | lines meet at 0.50, -0.11; eye 0.46, 0.47 | music, sewing machine | Movement reversed at the cut (low), A push-in (or pull-out) carried through places (low), Smash in light (high) |
| 72 | 1:25.50 | 0.54 s / 13 f | live | moves right (0.08 w/s) | eye 0.52, 0.56 | music, skateboard | Movement carried across the cut (low), Stepped time against flowing time (medium) |
| 73 | 1:26.04 | 1.67 s / 40 f | stepped | holds still | symmetrical 0.92; eye 0.49, 0.47 | music, brass instrument | Same subject, new position (medium), Eye held in place (medium), Stepped time against flowing time (medium) |
| 74 | 1:27.71 | 0.75 s / 18 f | live | tilts up, pulls out, rolls (0.11 w/s, zoom -0.10/s) | eye 0.49, 0.47 | music, zipper | Eye held in place (high), Stepped time against flowing time (medium) |
| 75 | 1:28.46 | 0.63 s / 15 f | live | holds still | eye 0.56, 0.49 | music, saxophone | Cut on a hit (high), Eye held in place (high) |
| 76 | 1:29.09 | 1.58 s / 38 f | live | holds still | eye 0.52, 0.48 | music, fly buzz | Eye held in place (high) |
| 77 | 1:30.67 | 1.50 s / 36 f | live | holds still | eye 0.48, 0.59 | music, guitar | plain cut |
| 78 | 1:32.17 | 0.88 s / 21 f | live | holds still | symmetrical 0.93; eye 0.47, 0.63 | fly buzz, bee buzz | Graphic match (medium), Eye held in place (medium), Smash in light (high) |
| 79 | 1:33.05 | 0.67 s / 16 f | live | moves right (0.17 w/s) | eye 0.46, 0.36 | music, guitar | plain cut |
| 80 | 1:33.72 | 2.08 s / 50 f | live | moves left, pushes in, rolls (0.21 w/s, zoom +0.14/s) | eye 0.41, 0.46 | music, plucked string instrument | plain cut |
| 81 | 1:35.80 | 0.96 s / 23 f | live | moves right (0.58 w/s) | eye 0.44, 0.40 | music, guitar | Movement carried across the cut (high) |
| 82 | 1:36.76 | 0.79 s / 19 f | live | moves right, pushes in (0.04 w/s, zoom +0.03/s) | eye 0.47, 0.33 | music, brass instrument | plain cut |
| 83 | 1:37.56 | 0.88 s / 21 f | live | moves left, pushes in, rolls (0.56 w/s, zoom +0.23/s) | eye 0.52, 0.44 | music, truck | plain cut |
| 84 | 1:38.43 | 1.58 s / 38 f | live | pushes in, rolls (zoom +0.03/s) | eye 0.49, 0.49 | music, keyboard musical | plain cut |
| 85 | 1:40.02 | 0.33 s / 8 f | stepped | moves right, pushes in, rolls (1.24 w/s, zoom +0.87/s) | eye 0.56, 0.51 | fly buzz, music | Eye held in place (medium), Stepped time against flowing time (medium) |
| 86 | 1:40.35 | 2.00 s / 48 f | live | tilts up, pushes in (0.06 w/s, zoom +0.24/s) | symmetrical 0.84; eye 0.52, 0.44 | music, plucked string instrument | A push-in (or pull-out) carried through places (low), Smash in light (low), Stepped time against flowing time (medium) |
| 87 | 1:42.35 | 0.67 s / 16 f | still | moves right, rolls (0.03 w/s) | symmetrical 0.67; lines meet at 0.51, 0.99; eye 0.50, 0.43 | music, plucked string instrument | Cut on a hit (high), Eye held in place (medium), Centred frame to centred frame (medium), Smash in light (medium), Dissolve, dip or fade (medium) |
| 88 | 1:43.02 | 1.00 s / 24 f | live | holds still | symmetrical 0.85; lines meet at 0.57, 0.19; eye 0.50, 0.41 | music, plucked string instrument | Eye held in place (high), Centred frame to centred frame (medium), Dissolve, dip or fade (medium) |
| 89 | 1:44.02 | 1.92 s / 46 f | live | pulls out, rolls (zoom -0.12/s) | eye 0.49, 0.43 | music, plucked string instrument | Eye held in place (high), Smash in light (low) |
| 90 | 1:45.94 | 1.67 s / 40 f | stepped | moves left, pulls out, rolls (0.47 w/s, zoom -0.06/s) | symmetrical 0.84; lines meet at 0.55, 0.43; eye 0.52, 0.51 | music, insect | A push-in (or pull-out) carried through places (low), Centred frame to centred frame (high), Smash in light (medium), Stepped time against flowing time (medium) |
| 91 | 1:47.61 | 0.63 s / 15 f | live | holds still | eye 0.56, 0.33 | air horn, truck | Stepped time against flowing time (medium) |
| 92 | 1:48.23 | 1.08 s / 26 f | live | holds still | eye 0.51, 0.37 | music, trombone | Eye held in place (medium) |
| 93 | 1:49.32 | 0.75 s / 18 f | live | moves left (0.15 w/s) | eye 0.53, 0.38 | fly buzz, insect | Eye held in place (high) |
| 94 | 1:50.07 | 0.63 s / 15 f | live | tilts up, pushes in, rolls (0.06 w/s, zoom +0.08/s) | eye 0.39, 0.30 | music, percussion | plain cut |
| 95 | 1:50.69 | 0.46 s / 11 f | live | holds still | eye 0.51, 0.44 | music, sitar | plain cut |
| 96 | 1:51.15 | 0.63 s / 15 f | live | moves left, pushes in, rolls (0.08 w/s, zoom +0.06/s) | eye 0.47, 0.31 | music, wind instrument | plain cut |
| 97 | 1:51.78 | 0.33 s / 8 f | live | moves right, pushes in (0.45 w/s, zoom +0.41/s) | eye 0.59, 0.45 | saxophone, music | A push-in (or pull-out) carried through places (low) |
| 98 | 1:52.11 | 0.67 s / 16 f | live | moves left, rolls (0.16 w/s) | eye 0.47, 0.33 | music, saxophone | Movement carried across the cut (low), A join made through a cover (medium), Dissolve, dip or fade (medium) |
| 99 | 1:52.78 | 0.50 s / 12 f | stepped | tilts down, pushes in, rolls (0.30 w/s, zoom +0.23/s) | eye 0.53, 0.36 | music, guitar | Stepped time against flowing time (medium) |
| 100 | 1:53.28 | 0.83 s / 20 f | stepped | tilts down, pulls out (0.11 w/s, zoom -0.08/s) | lines meet at 0.21, 0.33; eye 0.49, 0.47 | music, brass instrument | Eye held in place (medium), Smash in light (high), A join made through a cover (low), Dissolve, dip or fade (medium) |
| 101 | 1:54.11 | 0.71 s / 17 f | live | tilts down, pushes in, rolls (0.10 w/s, zoom +0.04/s) | eye 0.53, 0.53 | music, trombone | A join made through a cover (medium), Stepped time against flowing time (medium), Dissolve, dip or fade (medium) |
| 102 | 1:54.82 | 0.21 s / 5 f | stepped | moves right, pushes in, rolls (0.15 w/s, zoom +0.12/s) | eye 0.53, 0.49 | music, saxophone | Graphic match (medium), Eye held in place (medium), Stepped time against flowing time (medium) |
| 103 | 1:55.03 | 5.59 s / 134 f | live | holds still | eye 0.67, 0.44 | music, duck quack | Stepped time against flowing time (medium) |
| 104 | 2:00.62 | 1.63 s / 39 f | live | holds still | symmetrical 0.66; eye 0.51, 0.42 | music, brass instrument | Cut on a hit (high) |
| 105 | 2:02.25 | 1.63 s / 39 f | live | holds still | eye 0.53, 0.55 | music, air horn | Smash in light (high) |
| 106 | 2:03.87 | 2.00 s / 48 f | live | moves left (0.02 w/s) | eye 0.51, 0.42 | music, trombone | Smash in light (medium) |
| 107 | 2:05.88 | 1.42 s / 34 f | live | holds still | eye 0.49, 0.37 | music, trombone | Eye held in place (medium) |
| 108 | 2:07.29 | 0.88 s / 21 f | live | pulls out, rolls (zoom -0.07/s) | eye 0.54, 0.45 | air horn, music | Eye held in place (medium), Smash in light (low) |
| 109 | 2:08.17 | 0.75 s / 18 f | live | holds still | eye 0.61, 0.39 | music, trombone | plain cut |
| 110 | 2:08.92 | 0.63 s / 15 f | live | tilts down (0.06 w/s) | eye 0.51, 0.32 | music, truck | Eye held in place (medium) |
| 111 | 2:09.55 | 0.25 s / 6 f | stepped | tilts up, pushes in (0.76 w/s, zoom +0.83/s) | lines meet at 0.59, 0.17; eye 0.55, 0.28 | drum, music | Eye held in place (high), Smash in light (medium), Stepped time against flowing time (medium), Dissolve, dip or fade (medium) |
| 112 | 2:09.80 | 0.58 s / 14 f | stepped | tilts up, rolls (0.18 w/s) | eye 0.50, 0.47 | drum, music | Same subject, new position (medium), Eye held in place (high), Dissolve, dip or fade (medium) |
| 113 | 2:10.38 | 0.92 s / 22 f | live | moves left (0.09 w/s) | symmetrical 0.58; lines meet at 0.53, 0.34; eye 0.49, 0.44 | music, drum | Eye held in place (high), Smash in light (high), Stepped time against flowing time (medium) |
| 114 | 2:11.30 | 0.75 s / 18 f | live | moves right, pulls out (0.10 w/s, zoom -0.06/s) | eye 0.41, 0.42 | music, percussion | Movement reversed at the cut (high) |
| 115 | 2:12.05 | 1.04 s / 25 f | stepped | moves right, pulls out, rolls (0.37 w/s, zoom -0.35/s) | eye 0.49, 0.46 | music, keyboard musical | Cut on a hit (high), A push-in (or pull-out) carried through places (low), Stepped time against flowing time (medium), Dissolve, dip or fade (medium) |
| 116 | 2:13.09 | 1.71 s / 41 f | stepped | holds still | eye 0.47, 0.45 | music, drum | Smash in light (high) |
| 117 | 2:14.80 | 1.96 s / 47 f | live | holds still | eye 0.65, 0.63 | music, brass instrument | Stepped time against flowing time (medium) |
| 118 | 2:16.76 | 2.25 s / 54 f | live | moves left, rolls (0.10 w/s) | eye 0.53, 0.64 | music, drum | Cut on a hit (medium) |
| 119 | 2:19.01 | 1.33 s / 32 f | stepped | moves right (0.39 w/s) | eye 0.38, 0.34 | music, drum | Movement reversed at the cut (low), Stepped time against flowing time (medium), Dissolve, dip or fade (medium) |
| 120 | 2:20.35 | 0.75 s / 18 f | live | pulls out (zoom -0.04/s) | eye 0.52, 0.45 | music, drum | Stepped time against flowing time (medium) |
| 121 | 2:21.10 | 1.13 s / 27 f | live | moves right, rolls (0.20 w/s) | symmetrical 0.69; eye 0.52, 0.45 | music, drum | Cut on a hit (high), Eye held in place (high) |
| 122 | 2:22.22 | 1.21 s / 29 f | live | moves left (0.20 w/s) | eye 0.58, 0.44 | music, drum | Cut on a hit (medium), Eye held in place (high) |
| 123 | 2:23.44 | 0.63 s / 15 f | live | moves right, pushes in, rolls (0.15 w/s, zoom +0.23/s) | eye 0.46, 0.44 | music, percussion | Movement carried across the cut (medium), Eye held in place (medium) |
| 124 | 2:24.06 | 0.79 s / 19 f | live | tilts up (0.03 w/s) | eye 0.38, 0.39 | music, drum | Cut on a hit (high), Eye held in place (medium) |
| 125 | 2:24.85 | 1.00 s / 24 f | live | holds still | eye 0.45, 0.44 | music, drum | Eye held in place (medium) |
| 126 | 2:25.85 | 0.63 s / 15 f | live | pushes in (zoom +0.06/s) | symmetrical 0.64; eye 0.49, 0.47 | music, drum | Eye held in place (medium) |
| 127 | 2:26.48 | 0.92 s / 22 f | live | moves right, pushes in (0.03 w/s, zoom +0.08/s) | eye 0.53, 0.50 | music, drum | Eye held in place (medium) |
| 128 | 2:27.40 | 1.17 s / 28 f | live | pushes in (zoom +0.11/s) | eye 0.53, 0.45 | music, percussion | Eye held in place (high) |
| 129 | 2:28.56 | 1.79 s / 43 f | live | pushes in, rolls (zoom +0.07/s) | eye 0.50, 0.48 | music, drum | A push-in (or pull-out) carried through places (low), Eye held in place (medium) |
| 130 | 2:30.36 | 0.92 s / 22 f | live | holds still | eye 0.50, 0.49 | music, drum | Cut on a hit (high), Eye held in place (high) |
| 131 | 2:31.28 | 0.75 s / 18 f | live | holds still | symmetrical 0.90; eye 0.51, 0.48 | music, drum | Eye held in place (high) |
| 132 | 2:32.03 | 1.25 s / 30 f | live | moves left, pulls out, rolls (0.06 w/s, zoom -0.05/s) | eye 0.53, 0.56 | music, drum | Cut on a hit (high), Eye held in place (medium) |
| 133 | 2:33.28 | 1.13 s / 27 f | live | moves right, pulls out (0.08 w/s, zoom -0.04/s) | eye 0.45, 0.51 | music, saxophone | Eye held in place (medium) |
| 134 | 2:34.40 | 1.38 s / 33 f | live | tilts down, pushes in (0.06 w/s, zoom +0.04/s) | symmetrical 0.52; eye 0.60, 0.42 | music, keyboard musical | Eye held in place (medium) |
| 135 | 2:35.78 | 2.79 s / 67 f | live | tilts down, pushes in, rolls (0.05 w/s, zoom +0.20/s) | lines meet at 0.52, 0.59; eye 0.51, 0.48 | music, keyboard musical | Cut on a hit (high), Smash in light (high) |
| 136 | 2:38.57 | 0.83 s / 20 f | live | tilts up, pulls out, rolls (0.32 w/s, zoom -0.06/s) | symmetrical 0.76; eye 0.36, 0.50 | music, percussion | plain cut |
| 137 | 2:39.41 | 1.04 s / 25 f | live | holds still | eye 0.50, 0.45 | music, brass instrument | Eye held in place (medium), Smash in light (high) |
| 138 | 2:40.45 | 1.21 s / 29 f | live | moves left, rolls (0.04 w/s) | symmetrical 0.84; eye 0.45, 0.47 | music, drum | Graphic match (low), Eye held in place (medium) |
| 139 | 2:41.66 | 1.88 s / 45 f | live | moves right, rolls (0.10 w/s) | eye 0.50, 0.53 | music, saxophone | Eye held in place (medium), Centred frame to centred frame (high), Smash in light (low) |
| 140 | 2:43.54 | 2.04 s / 49 f | live | holds still | eye 0.51, 0.60 | music, percussion | Eye held in place (high), Smash in light (high) |
| 141 | 2:45.58 | 2.00 s / 48 f | live | holds still | symmetrical 0.72; eye 0.50, 0.49 | music, drum | Smash in light (low) |
| 142 | 2:47.58 | 1.04 s / 25 f | live | holds still | eye 0.46, 0.54 | music, drum | Eye held in place (medium), Smash in light (low) |
| 143 | 2:48.63 | 1.83 s / 44 f | live | tilts down, pushes in, rolls (0.27 w/s, zoom +0.08/s) | eye 0.47, 0.45 | music, saxophone | Cut on a hit (high), Eye held in place (medium) |
| 144 | 2:50.46 | 1.04 s / 25 f | live | holds still | eye 0.49, 0.41 | music, saxophone | Cut on a hit (high), Eye held in place (medium), Smash in light (medium) |
| 145 | 2:51.50 | 0.83 s / 20 f | live | holds still | eye 0.57, 0.49 | music, trombone | plain cut |
| 146 | 2:52.34 | 0.96 s / 23 f | live | holds still | eye 0.54, 0.49 | music, drum | plain cut |
| 147 | 2:53.30 | 1.54 s / 37 f | live | holds still | eye 0.48, 0.50 | music, saxophone | Eye held in place (medium) |
| 148 | 2:54.84 | 8.80 s / 211 f | live | rolls | symmetrical 0.89; eye 0.49, 0.49 | music, drum | Eye held in place (medium), Smash in light (high) |
| 149 | 3:03.64 | 0.08 s / 2 f | flash | tilts down, pushes in, rolls (0.85 w/s, zoom +3.13/s) | eye 0.50, 0.47 | music, saxophone | Cut on a hit (high), Eye held in place (high) |
| 150 | 3:03.72 | 3.67 s / 88 f | live | pushes in (zoom +0.07/s) | symmetrical 0.67; eye 0.49, 0.40 | music, brass instrument | A push-in (or pull-out) carried through places (low), Eye held in place (high) |
| 151 | 3:07.40 | 2.04 s / 49 f | live | pushes in (zoom +0.12/s) | eye 0.53, 0.47 | music, trombone | Eye held in place (medium), Smash in light (low), A join made through a cover (medium), Dissolve, dip or fade (medium) |
| 152 | 3:09.44 | 0.29 s / 7 f | stepped | tilts up, pulls out, rolls (0.28 w/s, zoom -0.04/s) | eye 0.46, 0.43 | music, saxophone | Stepped time against flowing time (medium) |
| 153 | 3:09.73 | 0.67 s / 16 f | live | moves left, pushes in, rolls (0.23 w/s, zoom +0.35/s) | eye 0.55, 0.50 | music, drum | Movement carried across the cut (low), Eye held in place (medium), Stepped time against flowing time (medium) |
| 154 | 3:10.40 | 0.58 s / 14 f | live | moves left, pushes in, rolls (0.51 w/s, zoom +0.05/s) | eye 0.49, 0.50 | music, synthesizer | Cut on a hit (medium), A push-in (or pull-out) carried through places (low) |
| 155 | 3:10.98 | 1.04 s / 25 f | live | moves right, pushes in, rolls (0.16 w/s, zoom +0.39/s) | eye 0.54, 0.42 | music, brass instrument | Eye held in place (medium), Smash in light (high) |
| 156 | 3:12.03 | 0.54 s / 13 f | live | moves left, pushes in, rolls (0.96 w/s, zoom +0.06/s) | eye 0.58, 0.37 | music, keyboard musical | Movement reversed at the cut (low) |
| 157 | 3:12.57 | 0.50 s / 12 f | live | tilts up, pulls out, rolls (0.29 w/s, zoom -0.16/s) | eye 0.52, 0.42 | music, keyboard musical | Eye held in place (medium), Smash in light (medium) |
| 158 | 3:13.07 | 0.67 s / 16 f | stepped | moves left, pulls out, rolls (0.62 w/s, zoom -1.52/s) | eye 0.56, 0.51 | music, wind instrument | Eye held in place (medium), Stepped time against flowing time (medium) |
| 159 | 3:13.74 | 0.96 s / 23 f | live | tilts down, pushes in, rolls (0.15 w/s, zoom +0.25/s) | eye 0.40, 0.40 | music, brass instrument | Movement reversed at the cut (low), Eye held in place (medium), Stepped time against flowing time (medium) |
| 160 | 3:14.69 | 1.00 s / 24 f | stepped | moves left, pushes in, rolls (0.32 w/s, zoom +0.24/s) | eye 0.59, 0.34 | music, saxophone | A push-in (or pull-out) carried through places (low), Stepped time against flowing time (medium) |
| 161 | 3:15.69 | 1.29 s / 31 f | live | moves left, pulls out, rolls (0.22 w/s, zoom -0.45/s) | symmetrical 0.61; eye 0.65, 0.32 | music, brass instrument | Cut on a hit (medium), Movement carried across the cut (low), A push-in (or pull-out) carried through places (low), Eye held in place (medium), Smash in light (medium), Stepped time against flowing time (medium) |
| 162 | 3:16.99 | 0.79 s / 19 f | stop motion | holds still | symmetrical 0.87; eye 0.47, 0.47 | music, percussion | Centred frame to centred frame (medium), Stepped time against flowing time (medium) |
| 163 | 3:17.78 | 0.50 s / 12 f | live | moves left (0.03 w/s) | symmetrical 0.56; eye 0.56, 0.46 | music, guitar | Eye held in place (medium), Centred frame to centred frame (medium), Stepped time against flowing time (medium) |
| 164 | 3:18.28 | 0.88 s / 21 f | live | tilts up, pushes in (0.09 w/s, zoom +0.05/s) | eye 0.46, 0.28 | music, guitar | Eye held in place (medium) |
| 165 | 3:19.16 | 1.25 s / 30 f | live | moves right, pushes in, rolls (0.18 w/s, zoom +0.32/s) | eye 0.41, 0.31 | music, saxophone | A push-in (or pull-out) carried through places (low), Eye held in place (high) |
| 166 | 3:20.41 | 0.83 s / 20 f | stepped | tilts down, rolls (0.08 w/s) | eye 0.46, 0.37 | music, guitar | Eye held in place (high), Stepped time against flowing time (medium) |
| 167 | 3:21.24 | 0.96 s / 23 f | live | moves right (0.38 w/s) | symmetrical 0.73; eye 0.57, 0.52 | music, percussion | Movement reversed at the cut (low), Smash in light (medium), Stepped time against flowing time (medium) |
| 168 | 3:22.20 | 0.92 s / 22 f | live | moves left (0.08 w/s) | symmetrical 0.61; eye 0.56, 0.44 | music, guitar | Eye held in place (medium), Centred frame to centred frame (medium) |
| 169 | 3:23.12 | 0.83 s / 20 f | live | moves right, pulls out, rolls (0.11 w/s, zoom -0.09/s) | eye 0.62, 0.35 | music, plucked string instrument | Graphic match (low) |
| 170 | 3:23.95 | 0.83 s / 20 f | live | pushes in, rolls (zoom +0.08/s) | eye 0.59, 0.49 | saxophone, music | Eye held in place (medium) |
| 171 | 3:24.79 | 0.88 s / 21 f | live | tilts down, pushes in, rolls (0.11 w/s, zoom +0.07/s) | eye 0.49, 0.51 | music, brass instrument | Cut on a hit (medium), Smash in light (medium) |
| 172 | 3:25.66 | 0.58 s / 14 f | live | holds still | eye 0.53, 0.56 | music, orchestra | Eye held in place (medium) |
| 173 | 3:26.25 | 0.71 s / 17 f | live | tilts up, rolls (0.07 w/s) | eye 0.50, 0.35 | music, keyboard musical | Smash in light (low) |
| 174 | 3:26.96 | 0.67 s / 16 f | live | moves right, rolls (0.10 w/s) | eye 0.42, 0.53 | music, wind instrument | plain cut |
| 175 | 3:27.62 | 0.96 s / 23 f | live | moves right (0.11 w/s) | eye 0.46, 0.45 | music, drum | Movement carried across the cut (medium), Eye held in place (high) |
| 176 | 3:28.58 | 0.96 s / 23 f | live | holds still | eye 0.49, 0.41 | music, brass instrument | Eye held in place (medium) |
| 177 | 3:29.54 | 1.13 s / 27 f | live | moves left, pushes in, rolls (0.18 w/s, zoom +0.10/s) | eye 0.50, 0.39 | music, plucked string instrument | Eye held in place (high) |
| 178 | 3:30.67 | 1.38 s / 33 f | live | tilts up, rolls (0.23 w/s) | eye 0.43, 0.37 | music, guitar | plain cut |
| 179 | 3:32.04 | 0.92 s / 22 f | live | moves right (0.11 w/s) | eye 0.51, 0.39 | music, drum | Cut on a hit (high), Eye held in place (medium), Smash in light (medium) |
| 180 | 3:32.96 | 1.00 s / 24 f | live | moves left, pushes in (0.03 w/s, zoom +0.20/s) | eye 0.53, 0.51 | music, plucked string instrument | Eye held in place (high), Smash in light (medium) |
| 181 | 3:33.96 | 0.71 s / 17 f | live | moves right, pushes in, rolls (0.04 w/s, zoom +0.08/s) | eye 0.44, 0.32 | music, drum | Smash in light (low) |
| 182 | 3:34.67 | 0.71 s / 17 f | live | moves left, pushes in (0.24 w/s, zoom +0.24/s) | eye 0.44, 0.32 | music, saxophone | Movement reversed at the cut (high), Eye held in place (medium) |
| 183 | 3:35.38 | 1.17 s / 28 f | live | moves left, pushes in, rolls (0.03 w/s, zoom +0.05/s) | eye 0.49, 0.33 | music, percussion | Eye held in place (medium), Smash in light (medium) |
| 184 | 3:36.55 | 0.12 s / 3 f | live | moves left (0.04 w/s) | symmetrical 0.71; eye 0.50, 0.43 | music, brass instrument | Graphic match (medium), Smash in light (medium) |
| 185 | 3:36.68 | 0.04 s / 1 f | flash |  | eye 0.52, 0.33 | music, brass instrument | Eye held in place (medium) |
| 186 | 3:36.72 | 19.94 s / 478 f | live | holds still | symmetrical 0.81; eye 0.46, 0.45 | music, synthesizer | Smash in light (medium) |
| 187 | 3:56.65 | 6.34 s / 152 f | still | holds still | symmetrical 0.92; lines meet at 0.42, 0.49; eye 0.47, 0.47 | music, percussion | Eye held in place (medium), Centred frame to centred frame (high), Smash in light (medium) |

## Why the connections work

Each cut that carries something, with the measurements that put it under its names. The reason is the craft argument for the technique; the numbers are what was measured at this cut.

- **0:03.25** (into shot 1; confidence high). This cut works because it lands 23 ms before a high-band hit, so the sound seems to cause it.
- **0:04.71** (into shot 2; confidence high/medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.92, 0.69); the light jumps from 36 to 133 (of 255): a hit for the eye.
- **0:05.30** (into shot 3; confidence high/medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 168 to 31 (of 255): a hit for the eye.
- **0:07.38** (into shot 4; confidence high/low). Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.57, outlines -0.00), so the new picture is first read as the old one changed; the light jumps from 64 to 217 (of 255): a hit for the eye.
- **0:07.76** (into shot 5; confidence medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **0:09.26** (into shot 6; confidence high/low/medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.49, outlines 0.06), so the new picture is first read as the old one changed; the light jumps from 38 to 160 (of 255): a hit for the eye.
- **0:10.51** (into shot 7; confidence low/medium). This cut works because it lands 29 ms before a high-band hit, so the sound seems to cause it. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.55, 0.50).
- **0:10.55** (into shot 8; confidence high/medium). This cut works because it lands 13 ms after a high-band hit, so the sound seems to cause it; attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **0:12.35** (into shot 9; confidence high). This cut works because it lands 9 ms before a high-band hit, so the sound seems to cause it.
- **0:14.14** (into shot 10; confidence medium). This cut works because it lands 42 ms before a high-band hit, so the sound seems to cause it.
- **0:14.18** (into shot 11; confidence high/medium). This cut works because it lands 0 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **0:15.93** (into shot 12; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 142 to 66 (of 255): a hit for the eye.
- **0:16.64** (into shot 13; confidence high/low). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.93, 0.55).
- **0:17.23** (into shot 14; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **0:17.60** (into shot 15; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 38 to 126 (of 255): a hit for the eye.
- **0:18.23** (into shot 16; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **0:19.31** (into shot 17; confidence low/medium). This cut works because time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 132 to 63 (of 255): a hit for the eye.
- **0:20.90** (into shot 18; confidence high). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **0:21.56** (into shot 19; confidence high/medium). This cut works because it lands 19 ms after a high-band hit, so the sound seems to cause it; attention stays where it was (0.02 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **0:22.31** (into shot 20; confidence high/medium). This cut works because it lands 48 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **0:22.69** (into shot 21; confidence high/low/medium). This cut works because the push in continues through the cut (+0.32 then +2.13 a second), so two places read as one move; attention stays where it was (0.05 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 1 frames (sharpness 0.20 of the footage around) and the new shot is there when it clears; time changes kind, from stepped to live.
- **0:23.77** (into shot 22; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **0:24.94** (into shot 23; confidence low). This cut works because the push out continues through the cut (-0.24 then -1.59 a second), so two places read as one move.
- **0:26.48** (into shot 24; confidence high/low/medium). This cut works because the push out continues through the cut (-0.98 then -1.60 a second), so two places read as one move; it stays on the same subject from a new position (outlines 0.52, colour step 0.21): the viewer moves, the subject does not; attention stays where it was (0.01 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live.
- **0:27.44** (into shot 25; confidence high/low/medium). This cut works because the push out continues through the cut (-0.71 then -0.53 a second), so two places read as one move; attention stays where it was (0.04 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **0:27.82** (into shot 26; confidence high/low/medium). This cut works because it lands 1 ms before a high-band hit, so the sound seems to cause it; the push out continues through the cut (-0.52 then -0.31 a second), so two places read as one move. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 1.00; 0.09 then 0.17 frame widths a second), so the eye keeps moving; the lines of both frames meet at nearly the same point (0.01 apart), so the eye stays on its track.
- **0:28.45** (into shot 27; confidence medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.67, 0.88).
- **0:29.66** (into shot 28; confidence high/medium). This cut works because it lands 19 ms after a high-band hit, so the sound seems to cause it; attention stays where it was (0.07 of the frame apart), so the new subject is found at once; time changes kind, from live to stop motion. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 86 to 16 (of 255): a hit for the eye.
- **0:30.82** (into shot 30; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.88; 0.09 then 1.01 frame widths a second), so the eye keeps moving.
- **0:32.24** (into shot 31; confidence low/medium). This cut works because time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 44 to 110 (of 255): a hit for the eye.
- **0:34.37** (into shot 32; confidence high/medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.99; 0.21 then 0.15 frame widths a second), so the eye keeps moving.
- **0:35.20** (into shot 33; confidence high). This cut works because attention stays where it was (0.01 of the frame apart), so the new subject is found at once.
- **0:38.04** (into shot 34; confidence high/medium). This cut works because it lands 1 ms after a high-band hit, so the sound seems to cause it; time changes kind, from live to stepped.
- **0:38.66** (into shot 35; confidence medium). This cut works because time changes kind, from stepped to live.
- **0:41.00** (into shot 38; confidence high/medium). This cut works because it lands 11 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.05 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.94): a collision, felt as an accent.
- **0:41.71** (into shot 39; confidence medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.92): a collision, felt as an accent.
- **0:43.29** (into shot 41; confidence high). This cut works because attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **0:46.34** (into shot 42; confidence low/medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 1.00; 0.87 then 0.91 frame widths a second), so the eye keeps moving.
- **0:47.34** (into shot 43; confidence high/low/medium). This cut works because it lands 7 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.06 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.81; 0.28 then 0.09 frame widths a second), so the eye keeps moving.
- **0:49.05** (into shot 44; confidence medium). This cut works because time changes kind, from stepped to live.
- **0:51.88** (into shot 45; confidence high). This cut works because it lands 0 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **0:52.80** (into shot 46; confidence high). This cut works because it lands 0 ms before a high-band hit, so the sound seems to cause it.
- **0:53.68** (into shot 47; confidence medium). This cut works because it lands 32 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **0:54.68** (into shot 48; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **0:56.43** (into shot 49; confidence high). This cut works because it lands 4 ms before a high-band hit, so the sound seems to cause it.
- **0:57.18** (into shot 50; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **0:59.48** (into shot 53; confidence high). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **1:03.52** (into shot 56; confidence high). This cut works because attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **1:03.56** (into shot 57; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **1:04.40** (into shot 58; confidence high/low/medium). This cut works because it lands 21 ms after a high-band hit, so the sound seems to cause it; the push in continues through the cut (+1.24 then +0.85 a second), so two places read as one move; attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **1:04.65** (into shot 59; confidence high/low/medium). This cut works because it lands 32 ms after a high-band hit, so the sound seems to cause it; the push in continues through the cut (+0.85 then +2.30 a second), so two places read as one move; attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **1:04.81** (into shot 60; confidence high/low). This cut works because the push in continues through the cut (+2.30 then +0.45 a second), so two places read as one move; attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **1:06.44** (into shot 61; confidence high/low). This cut works because it lands 11 ms before a high-band hit, so the sound seems to cause it; the push in continues through the cut (+2.01 then +2.01 a second), so two places read as one move; attention stays where it was (0.05 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.88; 0.27 then 0.43 frame widths a second), so the eye keeps moving.
- **1:06.90** (into shot 62; confidence low/medium). This cut works because the push in continues through the cut (+1.61 then +0.54 a second), so two places read as one move; attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.95): a collision, felt as an accent.
- **1:07.98** (into shot 63; confidence low/medium). This cut works because it lands 44 ms before a high-band hit, so the sound seems to cause it; the push in continues through the cut (+0.78 then +1.11 a second), so two places read as one move.
- **1:08.61** (into shot 64; confidence high/low). This cut works because the push in continues through the cut (+1.60 then +2.67 a second), so two places read as one move; attention stays where it was (0.01 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.95; 0.29 then 0.99 frame widths a second), so the eye keeps moving.
- **1:08.69** (into shot 65; confidence low/medium). This cut works because the push in continues through the cut (+2.67 then +2.00 a second), so two places read as one move; attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **1:08.94** (into shot 66; confidence high/low). This cut works because the push in continues through the cut (+2.00 then +0.55 a second), so two places read as one move; attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **1:09.36** (into shot 67; confidence high/low/medium). This cut works because the push in continues through the cut (+0.44 then +0.74 a second), so two places read as one move; attention stays where it was (0.02 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.95; 0.34 then 0.14 frame widths a second), so the eye keeps moving.
- **1:13.16** (into shot 68; confidence medium). This cut works because it lands 41 ms before a high-band hit, so the sound seems to cause it.
- **1:18.70** (into shot 69; confidence high/medium). This cut works because it lands 20 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.08 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 116 to 46 (of 255): a hit for the eye.
- **1:21.33** (into shot 70; confidence low/medium). This cut works because the push in continues through the cut (+0.49 then +1.31 a second), so two places read as one move; attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **1:23.88** (into shot 71; confidence high/low). This cut works because the push in continues through the cut (+1.50 then +0.35 a second), so two places read as one move. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.94): a collision, felt as an accent; the light jumps from 116 to 10 (of 255): a hit for the eye.
- **1:25.50** (into shot 72; confidence low/medium). This cut works because time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.99; 0.09 then 0.08 frame widths a second), so the eye keeps moving.
- **1:26.04** (into shot 73; confidence medium). This cut works because it stays on the same subject from a new position (outlines 0.64, colour step 0.28): the viewer moves, the subject does not; attention stays where it was (0.06 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **1:27.71** (into shot 74; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live.
- **1:28.46** (into shot 75; confidence high). This cut works because it lands 9 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **1:29.09** (into shot 76; confidence high). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **1:32.17** (into shot 78; confidence high/medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map -0.08, outlines 0.52), so the new picture is first read as the old one changed; the light jumps from 63 to 172 (of 255): a hit for the eye.
- **1:35.80** (into shot 81; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 1.00; 0.12 then 0.52 frame widths a second), so the eye keeps moving.
- **1:40.02** (into shot 85; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **1:40.35** (into shot 86; confidence low/medium). This cut works because the push in continues through the cut (+1.00 then +0.57 a second), so two places read as one move; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 8 to 75 (of 255): a hit for the eye.
- **1:42.35** (into shot 87; confidence high/medium). This cut works because it lands 1 ms after a high-band hit, so the sound seems to cause it; attention stays where it was (0.06 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.64, 0.70); the light jumps from 107 to 33 (of 255): a hit for the eye.
- **1:43.02** (into shot 88; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.86, 0.72).
- **1:44.02** (into shot 89; confidence high/low). This cut works because attention stays where it was (0.01 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 38 to 103 (of 255): a hit for the eye.
- **1:45.94** (into shot 90; confidence high/low/medium). This cut works because the push out continues through the cut (-0.60 then -0.22 a second), so two places read as one move; time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.76, 0.81); the light jumps from 127 to 38 (of 255): a hit for the eye.
- **1:47.61** (into shot 91; confidence medium). This cut works because time changes kind, from stepped to live.
- **1:48.23** (into shot 92; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **1:49.32** (into shot 93; confidence high). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **1:51.78** (into shot 97; confidence low). This cut works because the push in continues through the cut (+0.16 then +0.53 a second), so two places read as one move.
- **1:52.11** (into shot 98; confidence low/medium). This cut works because the frame is covered or smeared for 4 frames (sharpness 0.12 of the footage around) and the new shot is there when it clears. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.71; 0.30 then 0.09 frame widths a second), so the eye keeps moving.
- **1:52.78** (into shot 99; confidence medium). This cut works because time changes kind, from live to stepped.
- **1:53.28** (into shot 100; confidence high/low/medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 10 frames (sharpness 0.59 of the footage around) and the new shot is there when it clears. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 14 to 107 (of 255): a hit for the eye.
- **1:54.11** (into shot 101; confidence medium). This cut works because the frame is covered or smeared for 4 frames (sharpness 0.30 of the footage around) and the new shot is there when it clears; time changes kind, from stepped to live.
- **1:54.82** (into shot 102; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.51, outlines 0.44), so the new picture is first read as the old one changed.
- **1:55.03** (into shot 103; confidence medium). This cut works because time changes kind, from stepped to live.
- **2:00.62** (into shot 104; confidence high). This cut works because it lands 21 ms after a high-band hit, so the sound seems to cause it.
- **2:02.25** (into shot 105; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 49 to 166 (of 255): a hit for the eye.
- **2:03.87** (into shot 106; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 166 to 81 (of 255): a hit for the eye.
- **2:05.88** (into shot 107; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **2:07.29** (into shot 108; confidence low/medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 39 to 103 (of 255): a hit for the eye.
- **2:08.92** (into shot 110; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **2:09.55** (into shot 111; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 81 to 4 (of 255): a hit for the eye.
- **2:09.80** (into shot 112; confidence high/medium). This cut works because it stays on the same subject from a new position (outlines 0.56, colour step 0.03): the viewer moves, the subject does not; attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **2:10.38** (into shot 113; confidence high/medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 139 to 22 (of 255): a hit for the eye.
- **2:11.30** (into shot 114; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.99): a collision, felt as an accent.
- **2:12.05** (into shot 115; confidence high/low/medium). This cut works because it lands 16 ms after a high-band hit, so the sound seems to cause it; the push out continues through the cut (-0.17 then -1.49 a second), so two places read as one move; time changes kind, from live to stepped.
- **2:13.09** (into shot 116; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 27 to 140 (of 255): a hit for the eye.
- **2:14.80** (into shot 117; confidence medium). This cut works because time changes kind, from stepped to live.
- **2:16.76** (into shot 118; confidence medium). This cut works because it lands 50 ms before a mid-band hit, so the sound seems to cause it.
- **2:19.01** (into shot 119; confidence low/medium). This cut works because time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.95): a collision, felt as an accent.
- **2:20.35** (into shot 120; confidence medium). This cut works because time changes kind, from stepped to live.
- **2:21.10** (into shot 121; confidence high). This cut works because it lands 24 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **2:22.22** (into shot 122; confidence high/medium). This cut works because it lands 35 ms before a mid-band hit, so the sound seems to cause it; attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **2:23.44** (into shot 123; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.87; 0.24 then 0.19 frame widths a second), so the eye keeps moving.
- **2:24.06** (into shot 124; confidence high/medium). This cut works because it lands 25 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **2:24.85** (into shot 125; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **2:25.85** (into shot 126; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **2:26.48** (into shot 127; confidence medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **2:27.40** (into shot 128; confidence high). This cut works because attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **2:28.56** (into shot 129; confidence low/medium). This cut works because the push in continues through the cut (+0.13 then +0.19 a second), so two places read as one move; attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **2:30.36** (into shot 130; confidence high). This cut works because it lands 17 ms after a high-band hit, so the sound seems to cause it; attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **2:31.28** (into shot 131; confidence high). This cut works because attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **2:32.03** (into shot 132; confidence high/medium). This cut works because it lands 1 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **2:33.28** (into shot 133; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **2:34.40** (into shot 134; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **2:35.78** (into shot 135; confidence high). This cut works because it lands 2 ms after a high-band hit, so the sound seems to cause it. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 99 to 228 (of 255): a hit for the eye.
- **2:39.41** (into shot 137; confidence high/medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 204 to 98 (of 255): a hit for the eye.
- **2:40.45** (into shot 138; confidence low/medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.53, outlines -0.00), so the new picture is first read as the old one changed.
- **2:41.66** (into shot 139; confidence high/low/medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.85, 0.91); the light jumps from 109 to 45 (of 255): a hit for the eye.
- **2:43.54** (into shot 140; confidence high). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 156 to 48 (of 255): a hit for the eye.
- **2:45.58** (into shot 141; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 37 to 104 (of 255): a hit for the eye.
- **2:47.58** (into shot 142; confidence low/medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 114 to 48 (of 255): a hit for the eye.
- **2:48.63** (into shot 143; confidence high/medium). This cut works because it lands 3 ms before a high-band hit, so the sound seems to cause it; attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **2:50.46** (into shot 144; confidence high/medium). This cut works because it lands 16 ms after a high-band hit, so the sound seems to cause it; attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 156 to 79 (of 255): a hit for the eye.
- **2:53.30** (into shot 147; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **2:54.84** (into shot 148; confidence high/medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 143 to 32 (of 255): a hit for the eye.
- **3:03.64** (into shot 149; confidence high). This cut works because it lands 16 ms after a high-band hit, so the sound seems to cause it; attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **3:03.72** (into shot 150; confidence high/low). This cut works because the push in continues through the cut (+3.13 then +0.19 a second), so two places read as one move; attention stays where it was (0.01 of the frame apart), so the new subject is found at once.
- **3:07.40** (into shot 151; confidence low/medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 4 frames (sharpness 0.00 of the footage around) and the new shot is there when it clears. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 14 to 81 (of 255): a hit for the eye.
- **3:09.44** (into shot 152; confidence medium). This cut works because time changes kind, from live to stepped.
- **3:09.73** (into shot 153; confidence low/medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.92; 0.28 then 0.17 frame widths a second), so the eye keeps moving.
- **3:10.40** (into shot 154; confidence low/medium). This cut works because it lands 41 ms before a high-band hit, so the sound seems to cause it; the push in continues through the cut (+0.57 then +0.45 a second), so two places read as one move.
- **3:10.98** (into shot 155; confidence high/medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 202 to 37 (of 255): a hit for the eye.
- **3:12.03** (into shot 156; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.75): a collision, felt as an accent.
- **3:12.57** (into shot 157; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 100 to 30 (of 255): a hit for the eye.
- **3:13.07** (into shot 158; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **3:13.74** (into shot 159; confidence low/medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.79): a collision, felt as an accent.
- **3:14.69** (into shot 160; confidence low/medium). This cut works because the push in continues through the cut (+0.60 then +0.26 a second), so two places read as one move; time changes kind, from live to stepped.
- **3:15.69** (into shot 161; confidence low/medium). This cut works because it lands 26 ms after a high-band hit, so the sound seems to cause it; the push out continues through the cut (-0.31 then -0.53 a second), so two places read as one move; attention stays where it was (0.09 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.94; 0.44 then 0.23 frame widths a second), so the eye keeps moving; the light jumps from 57 to 141 (of 255): a hit for the eye.
- **3:16.99** (into shot 162; confidence medium). This cut works because time changes kind, from live to stop motion. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.61, 0.87).
- **3:17.78** (into shot 163; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once; time changes kind, from stop motion to live. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.87, 0.58).
- **3:18.28** (into shot 164; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **3:19.16** (into shot 165; confidence high/low). This cut works because the push in continues through the cut (+0.13 then +0.24 a second), so two places read as one move; attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **3:20.41** (into shot 166; confidence high/medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **3:21.24** (into shot 167; confidence low/medium). This cut works because time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.96): a collision, felt as an accent; the light jumps from 73 to 162 (of 255): a hit for the eye.
- **3:22.20** (into shot 168; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.79, 0.67).
- **3:23.12** (into shot 169; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.45, outlines 0.13), so the new picture is first read as the old one changed.
- **3:23.95** (into shot 170; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **3:24.79** (into shot 171; confidence medium). This cut works because it lands 40 ms after a high-band hit, so the sound seems to cause it. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 96 to 23 (of 255): a hit for the eye.
- **3:25.66** (into shot 172; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **3:26.25** (into shot 173; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 33 to 95 (of 255): a hit for the eye.
- **3:27.62** (into shot 175; confidence high/medium). This cut works because attention stays where it was (0.01 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.83; 0.09 then 0.11 frame widths a second), so the eye keeps moving.
- **3:28.58** (into shot 176; confidence medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **3:29.54** (into shot 177; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **3:32.04** (into shot 179; confidence high/medium). This cut works because it lands 24 ms after a high-band hit, so the sound seems to cause it; attention stays where it was (0.10 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 56 to 130 (of 255): a hit for the eye.
- **3:32.96** (into shot 180; confidence high/medium). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 118 to 32 (of 255): a hit for the eye.
- **3:33.96** (into shot 181; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 33 to 96 (of 255): a hit for the eye.
- **3:34.67** (into shot 182; confidence high/medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.99): a collision, felt as an accent.
- **3:35.38** (into shot 183; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 99 to 180 (of 255): a hit for the eye.
- **3:36.55** (into shot 184; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the two frames share a shape (light map 0.49, outlines 0.34), so the new picture is first read as the old one changed; the light jumps from 123 to 212 (of 255): a hit for the eye.
- **3:36.68** (into shot 185; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **3:36.72** (into shot 186; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 175 to 97 (of 255): a hit for the eye.
- **3:56.65** (into shot 187; confidence high/medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.92, 0.92); the light jumps from 72 to 2 (of 255): a hit for the eye.

23 of 187 cuts carry nothing that was measured: 0:30.36, 0:39.62, 0:40.37, 0:42.54, 0:57.85, 0:58.68, 1:00.64, 1:01.44, 1:30.67, 1:33.05, 1:33.72, 1:36.76, 1:37.56, 1:38.43, 1:50.07, 1:50.69, 1:51.15, 2:08.17, 2:38.57, 2:51.50, 2:52.34, 3:26.96, 3:30.67.

## Passages

- **0:38.66** shot 35: movement 5.6× faster early in the shot (low confidence: a ramp or a real change of speed).
- **1:00.64** shot 54: movement 5.2× faster early in the shot (low confidence: a ramp or a real change of speed).
- **1:27.71** shot 74: movement 4.8× faster late in the shot (low confidence: a ramp or a real change of speed).
- **2:07.29** shot 108: movement 4.0× faster early in the shot (low confidence: a ramp or a real change of speed).
- **2:28.56** shot 129: movement 5.5× faster early in the shot (low confidence: a ramp or a real change of speed).
- **2:35.78** shot 135: movement 9.4× faster late in the shot (low confidence: a ramp or a real change of speed).
- **2:41.66** shot 139: movement 4.5× faster late in the shot (low confidence: a ramp or a real change of speed).
- **3:07.40** shot 151: movement 8.1× faster late in the shot (low confidence: a ramp or a real change of speed).
- **3:21.24** shot 167: movement 10.5× faster early in the shot (low confidence: a ramp or a real change of speed).
- **0:00.00** held breath: 3.25 s, 3.18× the shots around it.
- **0:35.20** held breath: 2.84 s, 3.58× the shots around it.
- **0:43.29** held breath: 3.04 s, 3.48× the shots around it.
- **1:04.81** held breath: 1.63 s, 4.59× the shots around it.
- **1:06.90** held breath: 1.08 s, 3.25× the shots around it.
- **1:09.36** held breath: 3.80 s, 3.37× the shots around it.
- **1:13.16** held breath: 5.55 s, 5.12× the shots around it.
- **1:55.03** held breath: 5.59 s, 4.96× the shots around it.
- **2:54.84** held breath: 8.80 s, 8.79× the shots around it.
- **3:03.73** held breath: 3.67 s, 4.51× the shots around it.
- **3:36.72** held breath: 19.94 s, 28.12× the shots around it.
- **3:56.65** held breath: 6.34 s, 9.81× the shots around it.
- **0:04.13** strobe: 2 frames of another look inside one shot.
- **0:09.68** strobe: 10 frames of another look inside one shot.
- **1:26.04** a barrage of single frames: 30 changes of picture in 40 frames.
- **1:52.99** strobe: 24 frames of another look inside one shot.
- **3:36.09** strobe: 9 frames of another look inside one shot.
- **0:23.77** chain of 3 pushes out (shots 22–24; rates [-0.8137, -1.1466, -0.8593]).
- **0:09.26** blue carried through 5 of 6 shots (shots 6–11; medium confidence).
- **0:16.64** red carried through 4 of 4 shots (shots 13–16; medium confidence).
- **0:42.54** orange carried through 21 of 27 shots (shots 40–66; medium confidence).
- **1:26.04** orange carried through 3 of 3 shots (shots 73–75; medium confidence).
- **1:45.94** red carried through 3 of 3 shots (shots 90–92; medium confidence).
- **1:49.32** blue carried through 3 of 3 shots (shots 93–95; medium confidence).
- **1:54.11** red carried through 3 of 3 shots (shots 101–103; medium confidence).
- **2:25.85** yellow carried through 3 of 5 shots (shots 126–130; medium confidence).
- **2:41.66** red carried through 4 of 4 shots (shots 139–142; medium confidence).
- **3:10.40** red carried through 6 of 7 shots (shots 154–160; medium confidence).
- **3:18.28** red carried through 3 of 3 shots (shots 164–166; medium confidence).

