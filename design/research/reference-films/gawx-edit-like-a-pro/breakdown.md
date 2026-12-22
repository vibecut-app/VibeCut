# How to Edit Like a Pro — shot-by-shot breakdown

*Gawx Art. Written by `python -m filmstudy run gawx-edit-like-a-pro` (study version 1); edit the notes file, not this page.*

## What each statement rests on

- **motion**: measured on every frame at the film's own frame rate (256 pixels across)
- **still**: measured on single frames
- **audio**: measured on the sound track (never listened to)
- **apple vision**: Apple's on-device attention model: a model's opinion, not a measurement
- **apple sound**: Apple's on-device sound classifier: a model's opinion, not a measurement
- **viewed**: a person or the analyst looked at the film's own frames on a contact sheet

Confidence on a named technique: *high* = the test is passed with room to spare on a reading that can be trusted there; *medium* = passed; *low* = near the limit, or one side of the cut is a stepped passage where frame-to-frame movement is a guess. Every limit is a first guess, not yet calibrated.

## In numbers

- 170 shots in 427.0 s: median 1.90 s, mean 2.51 s, a tenth under 0.63 s, a tenth over 5.47 s; shortest 7 frame(s), longest 9.68 s; unevenness 0.81.
- Screen time by kind of time: live 348.0 s, still 71.8 s, stepped 4.7 s, stop motion 2.5 s.
- Stepped and live footage: 16 switches where the same shots in random order would give 17.0 (p of so few 0.368); stepped shots come in runs of [1, 1, 1, 1, 2, 1, 1, 1].
- Framing: across 170 shots the eye is asked to the same place, 0.49 across and 0.47 down; 68% of shots are within a tenth of the frame of it (typical distance 0.08). *apple vision*
- Colour: 68 shots sit in threads of three or more sharing an accent colour, against 56.2 if the same shots came in random order (p 0.011). 15 shots return to a picture seen earlier.
- Distance from cuts to hits: onset strength around the cuts peaks 89 ms after the cut (strength +0.28 against +0.07 at the cut itself; p 0.021 against the same cuts slid to random places).
- Cuts against the sound. any hit: 40% of cuts within 50 ms, 39% expected by chance (z +0.2, p 0.463); strong hits: 16% of cuts within 50 ms, 13% expected by chance (z +1.1, p 0.169); low hits: too few to test; the tracked beat: 13% of cuts within 50 ms, 13% expected by chance (z -0.0, p 0.526).
- Where cuts sit in the beat (164 cuts, beat 0.718 s at 82.44 BPM): beat bunching 0.09 (p 0.306, offset -96 ms); half beat bunching 0.02 (p 0.948, offset -111 ms); third bunching 0.08 (p 0.362, offset -92 ms); quarter bunching 0.07 (p 0.472, offset +83 ms).

## Techniques found, and whether they beat chance

For the techniques read from single frames, *chance* is how often the end of one shot and the start of a shot that does **not** follow it pass the same test (800 such pairs). A technique no more common at the real cuts than that is how this film frames its shots in general, not something done at the cut.

| technique | found | high / medium / low | share of cuts | by chance | verdict |
|---|---|---|---|---|---|
| Eye held in place | 95 | 37 / 58 / 0 | 56% | 46% | above chance (p 0.006) |
| Cut on a hit | 26 | 13 / 13 / 0 | 16% | 13% | not above chance (p 0.17) |
| Smash in light | 22 | 12 / 5 / 5 | 13% | 20% | not above chance (p 0.99) |
| Held frame | 22 | 0 / 22 / 0 | | | counted, no chance rate |
| Graphic match | 20 | 2 / 12 / 6 | 12% | 5% | above chance (p 0.000) |
| Stepped time against flowing time | 16 | 0 / 16 / 0 | | | counted, no chance rate |
| Speed change inside a shot | 16 | 0 / 0 / 16 | | | counted, no chance rate |
| Held breath | 16 | 16 / 0 / 0 | | | counted, no chance rate |
| A join made through a cover | 14 | 0 / 9 / 5 | | | counted, no chance rate |
| A colour carried from shot to shot | 11 | 0 / 11 / 0 | | | counted, no chance rate |
| Centred frame to centred frame | 9 | 2 / 6 / 1 | 5% | 5% | not above chance (p 0.47) |
| Same subject, new position | 9 | 1 / 4 / 4 | 5% | 0% | above chance (p 0.000) |
| A push-in (or pull-out) carried through places | 8 | 0 / 2 / 6 | 5% | 2% | above chance (p 0.016) |
| Dissolve, dip or fade | 8 | 0 / 8 / 0 | | | counted, no chance rate |
| Movement reversed at the cut | 6 | 1 / 3 / 2 | 4% | 2% | not above chance (p 0.17) |
| Stepped time (hyperlapse, timelapse) | 6 | 0 / 6 / 0 | | | counted, no chance rate |
| Strobe | 5 | 0 / 5 / 0 | | | counted, no chance rate |
| A barrage of single frames | 4 | 0 / 4 / 0 | | | counted, no chance rate |
| Movement carried across the cut | 3 | 1 / 0 / 2 | 2% | 1% | not above chance (p 0.38) |
| Stop motion / held cadence | 3 | 0 / 3 / 0 | | | counted, no chance rate |

## Looked at by eye

Written by the analyst from the film's own frames on contact sheets (evidence: *viewed*). These say what is in the picture, which no measurement here can.

- **0:00.00–0:05.40** A red title over a curtained window with a figure against it. The title is on frames 0 to 26 (1.1 s) and then gone while the shot runs on: the title leaving is not a cut. Viewed every frame to 0.9 s, then on frames 0.75 s apart.
- **0:05.42–0:11.40** The maker on a hillside talking to a handheld microphone: the film's anchor, which returns seven more times. Inside it a punch-in at 6.88 and a punch back out at 8.76, two jump cuts on the same setup, neither in the cut list. The pipeline calls this shot a freeze; it is a live, locked-off shot. Viewed on six frames around each cut. His words were not transcribed or used.
- **0:11.40–1:07.40** A dark room, waking, a magazine, a desk, drawing by a window. Seventeen hard cuts here are missing from the list (13.93, 15.56, 17.27, 19.69, 23.11, 28.53, 30.53, 33.95, 38.00, 45.05, 50.47, 51.93, 55.06, 57.31, 58.89, 59.43, 67.40; with the two in the note above, nineteen in the first 68 s): the pictures are dark with black bands top and bottom, and the detector reads unrelated frames as alike. The '18.5 s hold' from 40.62 is seven shots. Each viewed on six frames around it.
- **1:11.07–1:14.24** A wide hillside with a small figure, and it is a frozen frame: 95% of neighbouring frames are identical pixel for pixel. One of two true freezes in the film (the other is the same picture at 170.54). Red flickers at the frame's edge from 73.95 announce the flare. Measured on the frames and viewed.
- **1:14.45–1:14.57** The flare as a join. A red field enters from one edge, turns orange, then yellow, then one near-white frame, and a dog's face is under the yellow as it clears. One cut, under the white frame. The list has two cuts here; the first (74.24) is only the flare starting over the hillside and is not a cut. Viewed every frame.
- **1:14.60–1:31.00** Dogs in a yard at dusk. Red capital words sit over two of the shots (78.8 to 80.5, 82.75 to 83.5), naming what is in the picture. Viewed on cut sheets; the words are not recorded here.
- **1:31.13–1:36.90** The hillside again at dusk, one shot of 5.8 s. The cut into it (91.13) is missing from the list. Viewed on six frames around the cut and on frames 0.75 s apart.
- **1:38.31–1:42.14** A jump cut inside one setup (98.31, not in the list), then three flares in three seconds: 99.14 to 99.39, 101.56 to 101.73 (laid over a jump cut in the same setup) and 101.94 to 102.14 (a double: two sweeps with a pale frame between). Viewed every frame.
- **1:42.94–1:45.44** Four cuts between pictures built the same way, a pencil sketch on the left half and the finished coloured drawing on the right, each 20 frames (0.83 s) after the last. The layout stays, the drawing changes. These are the film's clearest graphic matches and none of them is labelled as one. Viewed on cut sheets.
- **1:52.11–1:52.36** A phone screen, the same flare across it for six frames, a pale frame, then a dark room with a lit window under a yellow band along the top. The flare is used as a join again. The pipeline calls this a burst of stills and a graphic match; it is neither. Viewed every frame.
- **1:56.10–2:01.96** A dim red glow, not the full flare, covers the cut at about 116.2 into the maker sitting on the hillside at dusk (the cut is missing from the list). One shot to 121.79, where a full flare takes it out. Viewed every frame of both.
- **2:02.16–2:04.62** Jump cuts used as progress on one setup: a marker is in the frame after the cut at 122.16, and a sketchbook page is turned across the cuts at 124.25 and 124.62. None is in the list. Viewed on six frames around each.
- **2:05.75–2:08.50** A sketchbook held open in two hands, a smeared whip (125.75 to 125.9), then seven different tilted grids of drawings on white, one frame each (125.96 to 126.21), one grid held for 11 frames, another page that whips off at 127.0, and at 128.42 a layout that slides off into a drawing. From the physical book to designed layouts. The seven single frames are a real barrage that the pipeline did not report as one. Viewed every frame from 125.6 to 127.1.
- **2:10.00–2:22.30** Two people at a table by a window; the second, larger, has their back to the camera. This is the only passage with a second person in the room. Viewed on frames 0.75 s apart and on cut sheets.
- **2:25.52–2:27.20** A flare (145.52 to 145.73), then four jump cuts through one drawing being made, 7 to 14 frames apart (145.85, 146.31, 146.60, 147.19): the hand is further along at each. None of the four is in the list. Viewed on six frames around each.
- **2:28.61–2:32.20** The hillside again. Labelled a freeze; on frames 0.75 s apart the figure moves, so it is a quiet locked-off live shot. Not viewed frame by frame.
- **2:35.07–2:38.24** Two flares close together: 155.07 to 155.32 over a screen in a dark room, and 157.62 to 158.24, where a red leak flickers for eight frames before the full sweep. Each is listed as two cuts; each is one join. Viewed every frame.
- **2:40.70–2:43.30** A short run that looks like another kind of film: a boat's hull, the sea at dusk, pylons, water, about 0.7 s each. Two of its cuts (161.87, 162.58) are missing from the list. Viewed on six frames around each and on frames 0.75 s apart.
- **2:43.30–2:50.40** A laptop on a table, filmed, playing clips on its screen: a film inside the film. The picture on the screen changes several times and the detector's readings jump, but the camera's shot does not change. Returns at 192.4 to 194.2. Viewed on a strip of 170.4 to 180.6 and on six frames around each change.
- **2:50.54–2:52.09** The same frozen hillside picture as at 71.07, held 1.5 s. Measured on the frames (unchanging) and viewed.
- **2:52.09–3:01.00** Eight seconds of near-black in which a camera is slowly lit, the longest stretch without a cut in the first half. Then at 180.18 five close-ups of the camera, three or four frames each, and at 181.0 a whip into the maker holding the rig. Of the ten 'photo bursts' the pipeline reports, this is the only one that is a run of pictures. Viewed every frame from 180.0 to 181.2.
- **3:04.64–3:05.23** A double flare around one black frame: the picture goes dark, the sweep comes twice, and a hand holding a camera is under the second. Listed as a strobe, a burst of stills and two cuts. Viewed every frame.
- **3:08.44** A phone on a tripod, then a hand over a row of markers. Labelled as the same subject from a new position; they are different subjects. Viewed on the cut sheet.
- **3:19.49–4:58.00** A flare (199.49 to 199.78) opens a handheld tour of a room that runs to 298. Its habit: the maker points or reaches, and the cut is to the thing, close (210.13, 212.75, 219.8, 241.62, 257.0, 279.65, 283.5). The earlier note of 'quick single-frame groups' of the framed drawings was wrong: those frames are the flare. At 213.88 one framed drawing cuts to another in the same place in the frame (missing from the list). Viewed on cut sheets and on frames 0.75 s apart.
- **3:41.70** The maker looks into the lens from under a hoop on the wall; the only look at the lens inside the tour. Viewed on frames 0.75 s apart.
- **3:46.98–3:48.94** How a part of the tour begins: a flare, a red section word that appears on the flare's pale frame and stays 1.7 s over the new picture, then a second flare that takes the word off. The same pair comes again at 246.0 and 247.91. These two are the only section words in the tour. Viewed every frame.
- **4:01.62** A hand reaches toward a plaque on the wall, and the cut is to the plaque itself, close. Viewed every frame from 241.3 to 241.9.
- **4:18.93** A wall of painted boards, then the same wall with the maker stepping into it. Labelled a graphic match; it is two shots of one place. Viewed on the cut sheet.
- **4:49.04–4:58.70** A pan from a list on the wall across lamps to a bed, 9.7 s, the longest shot in the film once the missed cuts are counted. A dark pass near 292 could hide a cut; the frames do not settle it. The 'dissolves' the pipeline reports at 206.75, 208.46, 224.77 and 225.6 are continuous handheld shots with a body passing the lens. Viewed on every fourth frame.
- **4:58.70–5:10.80** The maker sitting on the hillside (5.3 s), then a figure against a barred window (6.9 s). No flare, no words: the quietest joins in the film. Viewed on cut sheets and frames 0.75 s apart.
- **5:10.85–6:12.00** A sponsor's part. A logo card (the cut to it is missing from the list) whips into the maker at 311.7; at 315.1 a small inset of a web page in the corner of his shot smears out to fill the frame; from 319.2 to 324.1 about six clips of 0.8 s each, a red word over every one; screen recordings of a website and of another person talking, with red words over them; two flares (334.75 to 335.38, a long red one, and 339.09 to 339.21); the maker talking in a blue-lit kitchen (343.2 to 350.4) and under a tree (363.2 to 371.4). Red words are on screen for about 18 of these 61 s. Viewed on cut sheets; the words are not recorded here.
- **6:11.41–7:01.50** The last flare, then a locked-off shot of a table with a laptop that comes back eight times to 421.5. The earlier note called it the maker and a second person. It is the same person two or three times in one frame, a composite: copies pop in at 374.79 (not in the list), three of him from 387 to 389.7. It is cut against screen recordings of an editing program, a file browser and an upload page, the opening's curtained window (389.81), a wider window (399.3 to 403.1) and dark rooms (403.15, 416.12). At 419.0 he is alone again and looks up. Viewed on cut sheets, four larger frames and strips of 373 to 376, 383.5 to 390 and 412.7 to 416.7.
- **6:36.65–6:39.32** Two joins made with the laptop. At 396.65 a pale screen slides in from the right over the table shot and settles as a filmed laptop showing a drawing (the cut inside it, near 396.73, is not in the list). At 399.15 the laptop's lid passes the lens and the wide room is behind it: one camera move or a wipe hidden by the lid, the frames do not say which. Viewed every frame.
- **7:01.55–7:07.10** Four black cards with red words, to 425.3, then black. No fade: the 'fade out of 5.5 s' and the last 'freeze' the pipeline reports are these cards. Viewed on a strip of 418.8 to 426.4.

## Shot by shot

Times are from the start of the file. *w/s* = frame widths a second. The cut column is the cut **into** the shot.

| # | at | length | time | camera | frame | heard | cut into it |
|---|---|---|---|---|---|---|---|
| 0 | 0:00.00 | 5.42 s / 130 f | live | holds still | symmetrical 0.79; eye 0.48, 0.63 | speech, music | start |
| 1 | 0:05.42 | 5.96 s / 143 f | still | holds still | symmetrical 0.72; eye 0.45, 0.64 | speech, music | Eye held in place (high), Centred frame to centred frame (medium) |
| 2 | 0:11.39 | 4.17 s / 100 f | still | holds still | eye 0.51, 0.55 | speech, music | plain cut |
| 3 | 0:15.56 | 1.71 s / 41 f | still | holds still | eye 0.45, 0.45 | speech, music | Graphic match (medium), Eye held in place (high) |
| 4 | 0:17.27 | 2.42 s / 58 f | live | holds still | eye 0.51, 0.42 | music, plucked string instrument | Graphic match (medium), Eye held in place (medium) |
| 5 | 0:19.69 | 3.42 s / 82 f | still | holds still | symmetrical 0.72; eye 0.41, 0.38 | music, speech | Cut on a hit (high) |
| 6 | 0:23.11 | 1.63 s / 39 f | live | holds still | eye 0.50, 0.46 | speech, music | Graphic match (medium), Centred frame to centred frame (high) |
| 7 | 0:24.73 | 2.38 s / 57 f | live | holds still | eye 0.33, 0.48 | speech, music | plain cut |
| 8 | 0:27.11 | 3.42 s / 82 f | live | holds still | eye 0.52, 0.50 | music, bowed string instrument | plain cut |
| 9 | 0:30.53 | 2.50 s / 60 f | live | tilts down, pushes in, rolls (0.37 w/s, zoom +0.13/s) | symmetrical 0.60; eye 0.42, 0.41 | speech, music | Eye held in place (medium) |
| 10 | 0:33.03 | 0.92 s / 22 f | live | moves left, pulls out, rolls (0.34 w/s, zoom -0.22/s) | eye 0.46, 0.37 | speech, music | Movement reversed at the cut (low), Eye held in place (medium) |
| 11 | 0:33.95 | 3.04 s / 73 f | live | pushes in, rolls (zoom +0.11/s) | eye 0.58, 0.47 | music, speech | Cut on a hit (high) |
| 12 | 0:36.99 | 2.38 s / 57 f | live | holds still | symmetrical 0.69; eye 0.36, 0.44 | music, speech | Cut on a hit (medium), Eye held in place (medium) |
| 13 | 0:39.37 | 1.25 s / 30 f | live | holds still | eye 0.57, 0.37 | music, bowed string instrument | plain cut |
| 14 | 0:40.62 | 4.42 s / 106 f | live | holds still | eye 0.59, 0.44 | music, speech | plain cut |
| 15 | 0:45.05 | 5.42 s / 130 f | live | holds still | symmetrical 0.85; eye 0.72, 0.53 | music, speech | Graphic match (medium), Eye held in place (high) |
| 16 | 0:50.47 | 1.46 s / 35 f | live | holds still | symmetrical 0.77; eye 0.47, 0.43 | music, brass instrument | Graphic match (medium), Eye held in place (medium), Centred frame to centred frame (medium) |
| 17 | 0:51.93 | 3.13 s / 75 f | live | tilts down, pulls out (0.21 w/s, zoom -0.04/s) | symmetrical 0.61; eye 0.51, 0.47 | music, speech | Graphic match (medium), Eye held in place (medium) |
| 18 | 0:55.05 | 2.25 s / 54 f | live | moves left, pushes in (0.03 w/s, zoom +0.15/s) | eye 0.49, 0.53 | speech, music | A push-in (or pull-out) carried through places (low), Graphic match (low) |
| 19 | 0:57.31 | 5.55 s / 133 f | live | pushes in (zoom +0.04/s) | symmetrical 0.97; eye 0.45, 0.51 | music, bowed string instrument | Cut on a hit (medium), Graphic match (medium) |
| 20 | 1:02.85 | 8.22 s / 197 f | live | holds still | symmetrical 0.62; eye 0.55, 0.56 | music, speech | Eye held in place (medium) |
| 21 | 1:11.07 | 3.17 s / 76 f | still | holds still | eye 0.37, 0.54 | speech, music | Eye held in place (medium) |
| 22 | 1:14.24 | 0.33 s / 8 f | stepped | holds still | eye 0.36, 0.54 | music, speech | Same subject, new position (low), Eye held in place (high), Stepped time against flowing time (medium) |
| 23 | 1:14.58 | 0.96 s / 23 f | live | moves left, pushes in (0.10 w/s, zoom +0.18/s) | eye 0.50, 0.39 | speech, music | Cut on a hit (medium), Graphic match (medium), Eye held in place (high), Smash in light (high), Stepped time against flowing time (medium) |
| 24 | 1:15.53 | 1.04 s / 25 f | live | pushes in (zoom +0.12/s) | eye 0.45, 0.50 | speech, music | A push-in (or pull-out) carried through places (medium) |
| 25 | 1:16.58 | 2.04 s / 49 f | live | moves right, pushes in, rolls (0.06 w/s, zoom +0.18/s) | eye 0.41, 0.34 | speech, mosquito buzz | Cut on a hit (high), Eye held in place (medium) |
| 26 | 1:18.62 | 2.92 s / 70 f | live | rolls | eye 0.51, 0.39 | speech, music | A push-in (or pull-out) carried through places (low), Eye held in place (medium) |
| 27 | 1:21.54 | 1.08 s / 26 f | live | rolls | eye 0.57, 0.49 | speech, music | plain cut |
| 28 | 1:22.62 | 0.92 s / 22 f | live | tilts up, rolls (0.05 w/s) | eye 0.48, 0.45 | speech, music | Eye held in place (medium) |
| 29 | 1:23.54 | 1.38 s / 33 f | live | moves left, rolls (0.44 w/s) | eye 0.52, 0.53 | speech, music | Eye held in place (medium) |
| 30 | 1:24.92 | 0.96 s / 23 f | live | holds still | eye 0.56, 0.51 | speech, music | Eye held in place (medium) |
| 31 | 1:25.88 | 0.79 s / 19 f | live | holds still | eye 0.53, 0.48 | speech, music | Eye held in place (medium) |
| 32 | 1:26.67 | 2.34 s / 56 f | live | pushes in, rolls (zoom +0.06/s) | eye 0.51, 0.42 | speech, music | Cut on a hit (high) |
| 33 | 1:29.01 | 2.13 s / 51 f | live | holds still | eye 0.57, 0.59 | speech, music | plain cut |
| 34 | 1:31.13 | 5.76 s / 138 f | still | holds still | symmetrical 0.94; eye 0.53, 0.64 | speech, music | Cut on a hit (medium), Eye held in place (medium) |
| 35 | 1:36.89 | 2.46 s / 59 f | live | holds still | eye 0.48, 0.39 | speech, music | Smash in light (medium) |
| 36 | 1:39.35 | 2.71 s / 65 f | live | moves left, pushes in, rolls (0.07 w/s, zoom +0.15/s) | symmetrical 0.64; eye 0.47, 0.63 | speech, music | A join made through a cover (medium) |
| 37 | 1:42.06 | 0.88 s / 21 f | live | pushes in, rolls (zoom +0.06/s) | eye 0.56, 0.44 | speech, music | Eye held in place (medium), A join made through a cover (medium), Dissolve, dip or fade (medium) |
| 38 | 1:42.94 | 0.83 s / 20 f | live | holds still | eye 0.54, 0.48 | speech, music | Eye held in place (high) |
| 39 | 1:43.77 | 0.83 s / 20 f | live | holds still | eye 0.61, 0.45 | speech, music | Cut on a hit (medium), Eye held in place (medium) |
| 40 | 1:44.60 | 0.83 s / 20 f | live | rolls | eye 0.45, 0.39 | speech, music | plain cut |
| 41 | 1:45.44 | 1.75 s / 42 f | live | holds still | symmetrical 0.67; eye 0.51, 0.42 | speech, music | Eye held in place (medium) |
| 42 | 1:47.19 | 2.17 s / 52 f | live | holds still | eye 0.51, 0.48 | speech, music | Eye held in place (high) |
| 43 | 1:49.36 | 1.42 s / 34 f | live | tilts down, pulls out, rolls (0.19 w/s, zoom -0.04/s) | symmetrical 0.84; eye 0.54, 0.37 | speech, music | Cut on a hit (medium) |
| 44 | 1:50.78 | 1.33 s / 32 f | live | pushes in, rolls (zoom +0.21/s) | eye 0.48, 0.53 | speech, music | Smash in light (medium) |
| 45 | 1:52.11 | 0.29 s / 7 f | stepped | pushes in (zoom +0.12/s) | eye 0.48, 0.47 | speech, music | A push-in (or pull-out) carried through places (low), Graphic match (high), Eye held in place (medium), Stepped time against flowing time (medium) |
| 46 | 1:52.40 | 0.96 s / 23 f | live | moves left, pushes in, rolls (0.04 w/s, zoom +0.06/s) | symmetrical 0.51; eye 0.52, 0.40 | speech, music | Same subject, new position (medium), Eye held in place (high), Stepped time against flowing time (medium) |
| 47 | 1:53.36 | 8.63 s / 207 f | live | holds still | eye 0.41, 0.64 | speech, music | plain cut |
| 48 | 2:02.00 | 2.92 s / 70 f | live | pushes in (zoom +0.05/s) | eye 0.58, 0.52 | speech, music | Smash in light (high), A join made through a cover (low) |
| 49 | 2:04.92 | 1.00 s / 24 f | live | tilts up, pushes in, rolls (0.16 w/s, zoom +0.03/s) | eye 0.50, 0.42 | speech, music | Cut on a hit (medium), Movement carried across the cut (low), Dissolve, dip or fade (medium) |
| 50 | 2:05.92 | 0.79 s / 19 f | live | moves right, pushes in, rolls (0.03 w/s, zoom +0.17/s) | symmetrical 0.54; eye 0.51, 0.41 | speech, music | A push-in (or pull-out) carried through places (low), Smash in light (high), A join made through a cover (low) |
| 51 | 2:06.71 | 1.79 s / 43 f | live | pushes in, rolls (zoom +0.16/s) | eye 0.50, 0.36 | speech, music | A push-in (or pull-out) carried through places (medium), Graphic match (medium), Smash in light (low) |
| 52 | 2:08.50 | 1.63 s / 39 f | live | moves right, pulls out, rolls (0.15 w/s, zoom -0.10/s) | symmetrical 0.89; eye 0.49, 0.55 | speech, music | plain cut |
| 53 | 2:10.13 | 1.25 s / 30 f | live | holds still | eye 0.49, 0.46 | speech, music | Cut on a hit (high) |
| 54 | 2:11.38 | 1.00 s / 24 f | live | pushes in, rolls (zoom +0.06/s) | symmetrical 0.57; eye 0.49, 0.38 | speech, music | plain cut |
| 55 | 2:12.38 | 4.67 s / 112 f | live | holds still | symmetrical 0.76; eye 0.48, 0.65 | speech, music | plain cut |
| 56 | 2:17.05 | 2.25 s / 54 f | still | holds still | eye 0.43, 0.39 | fly buzz, insect | plain cut |
| 57 | 2:19.31 | 1.54 s / 37 f | live | tilts down, rolls (0.37 w/s) | eye 0.49, 0.49 | speech, music | Eye held in place (high) |
| 58 | 2:20.85 | 1.42 s / 34 f | live | holds still | symmetrical 0.81; eye 0.55, 0.56 | speech, music | plain cut |
| 59 | 2:22.27 | 1.88 s / 45 f | live | holds still | eye 0.37, 0.55 | speech, music | plain cut |
| 60 | 2:24.14 | 1.54 s / 37 f | live | holds still | eye 0.50, 0.41 | speech, music | plain cut |
| 61 | 2:25.69 | 0.42 s / 10 f | live | pushes in (zoom +0.04/s) | eye 0.47, 0.43 | speech, mosquito buzz | Eye held in place (medium), Smash in light (medium), A join made through a cover (medium) |
| 62 | 2:26.10 | 0.50 s / 12 f | live | pushes in (zoom +0.03/s) | symmetrical 0.66; eye 0.44, 0.50 | speech, music | plain cut |
| 63 | 2:26.60 | 0.38 s / 9 f | live | pushes in (zoom +0.03/s) | symmetrical 0.54; eye 0.50, 0.54 | speech, music | Same subject, new position (high), Eye held in place (medium), Centred frame to centred frame (medium) |
| 64 | 2:26.98 | 0.42 s / 10 f | live | holds still | eye 0.43, 0.52 | speech, music | Cut on a hit (medium), Eye held in place (high) |
| 65 | 2:27.40 | 1.21 s / 29 f | live | rolls | eye 0.47, 0.53 | music, speech | Eye held in place (high) |
| 66 | 2:28.61 | 3.63 s / 87 f | still | holds still | symmetrical 0.56; eye 0.40, 0.58 | speech, music | Eye held in place (medium) |
| 67 | 2:32.24 | 0.96 s / 23 f | live | pushes in (zoom +0.12/s) | symmetrical 0.85; eye 0.45, 0.47 | speech, music | plain cut |
| 68 | 2:33.19 | 0.71 s / 17 f | live | pushes in (zoom +0.27/s) | eye 0.41, 0.41 | speech, typing | plain cut |
| 69 | 2:33.90 | 1.29 s / 31 f | live | holds still | eye 0.45, 0.36 | speech, music | Eye held in place (medium) |
| 70 | 2:35.20 | 1.38 s / 33 f | live | moves left, rolls (0.47 w/s) | eye 0.49, 0.43 | speech, music | Eye held in place (medium), Smash in light (low), A join made through a cover (medium) |
| 71 | 2:36.57 | 1.54 s / 37 f | live | moves right, pushes in, rolls (0.33 w/s, zoom +0.17/s) | eye 0.54, 0.57 | speech, music | Movement reversed at the cut (low) |
| 72 | 2:38.12 | 2.54 s / 61 f | live | holds still | eye 0.55, 0.48 | speech, music | Eye held in place (high), A join made through a cover (medium) |
| 73 | 2:40.66 | 0.63 s / 15 f | live | moves right, pushes in (0.07 w/s, zoom +0.24/s) | eye 0.55, 0.47 | speech, music | Eye held in place (high) |
| 74 | 2:41.29 | 0.58 s / 14 f | live | moves right, rolls (0.10 w/s) | symmetrical 0.65; eye 0.52, 0.45 | speech, rain | Eye held in place (high) |
| 75 | 2:41.87 | 0.71 s / 17 f | live | moves left, pushes in, rolls (0.14 w/s, zoom +0.23/s) | symmetrical 0.94; eye 0.45, 0.46 | speech, mosquito buzz | Movement reversed at the cut (medium), Graphic match (low), Eye held in place (medium), Centred frame to centred frame (medium) |
| 76 | 2:42.58 | 0.75 s / 18 f | live | tilts up, pulls out, rolls (0.09 w/s, zoom -0.13/s) | symmetrical 0.81; eye 0.40, 0.44 | speech, music | Graphic match (medium), Centred frame to centred frame (high) |
| 77 | 2:43.33 | 4.17 s / 100 f | still | holds still | eye 0.53, 0.45 | speech, music | plain cut |
| 78 | 2:47.50 | 0.42 s / 10 f | still | holds still | eye 0.58, 0.48 | speech, music | Same subject, new position (medium), Eye held in place (high) |
| 79 | 2:47.92 | 0.42 s / 10 f | stop motion | holds still | eye 0.50, 0.41 | speech, music | Same subject, new position (low), Stepped time against flowing time (medium) |
| 80 | 2:48.34 | 0.42 s / 10 f | still | holds still | eye 0.50, 0.45 | speech, wood cracking | Same subject, new position (medium), Eye held in place (high), Stepped time against flowing time (medium) |
| 81 | 2:48.75 | 1.75 s / 42 f | live | holds still | eye 0.52, 0.42 | speech, music | Graphic match (high) |
| 82 | 2:50.50 | 1.58 s / 38 f | still | holds still | eye 0.38, 0.51 | speech, insect | A join made through a cover (low), Dissolve, dip or fade (medium) |
| 83 | 2:52.09 | 8.09 s / 194 f | still | holds still | eye 0.50, 0.40 | speech, music | Smash in light (low) |
| 84 | 3:00.18 | 0.54 s / 13 f | live | moves left, pushes in, rolls (0.15 w/s, zoom +0.03/s) | eye 0.58, 0.34 | speech, music | plain cut |
| 85 | 3:00.72 | 0.33 s / 8 f | live | pushes in (zoom +0.05/s) | eye 0.43, 0.35 | speech, music | Cut on a hit (medium) |
| 86 | 3:01.06 | 3.92 s / 94 f | live | holds still | eye 0.56, 0.37 | speech, music | Eye held in place (medium), A join made through a cover (medium) |
| 87 | 3:04.98 | 0.29 s / 7 f | stepped | whip, moves left (3.77 w/s) | lines meet at 0.35, 0.64; eye 0.43, 0.45 | speech, music | Smash in light (high), Stepped time against flowing time (medium), Dissolve, dip or fade (medium) |
| 88 | 3:05.27 | 3.17 s / 76 f | live | holds still | eye 0.48, 0.52 | speech, music | Eye held in place (high), Stepped time against flowing time (medium), Dissolve, dip or fade (medium) |
| 89 | 3:08.44 | 1.00 s / 24 f | live | moves right (0.03 w/s) | eye 0.43, 0.52 | speech, music | Same subject, new position (low), Eye held in place (high) |
| 90 | 3:09.44 | 1.00 s / 24 f | live | moves right, pulls out, rolls (0.09 w/s, zoom -0.11/s) | eye 0.55, 0.34 | speech, music | plain cut |
| 91 | 3:10.44 | 2.00 s / 48 f | live | pushes in (zoom +0.07/s) | eye 0.53, 0.49 | speech, music | Cut on a hit (medium), Eye held in place (medium) |
| 92 | 3:12.44 | 1.79 s / 43 f | live | holds still | eye 0.50, 0.39 | music, typewriter | Eye held in place (medium) |
| 93 | 3:14.24 | 5.38 s / 129 f | still | holds still | symmetrical 0.55; eye 0.39, 0.58 | speech, mosquito buzz | plain cut |
| 94 | 3:19.62 | 2.13 s / 51 f | live | holds still | eye 0.57, 0.48 | speech, music | Smash in light (high), A join made through a cover (medium) |
| 95 | 3:21.74 | 0.71 s / 17 f | live | pushes in (zoom +0.05/s) | eye 0.52, 0.36 | speech, music | Eye held in place (medium) |
| 96 | 3:22.45 | 0.75 s / 18 f | live | moves left, pushes in (0.02 w/s, zoom +0.08/s) | eye 0.56, 0.46 | speech, singing | plain cut |
| 97 | 3:23.20 | 0.71 s / 17 f | live | pushes in, rolls (zoom +0.05/s) | eye 0.47, 0.42 | music, singing | plain cut |
| 98 | 3:23.91 | 1.00 s / 24 f | live | rolls | eye 0.49, 0.41 | music, disc scratching | Eye held in place (high) |
| 99 | 3:24.91 | 5.21 s / 125 f | live | moves left, pushes in, rolls (0.16 w/s, zoom +0.26/s) | eye 0.40, 0.57 | speech, music | Eye held in place (medium), Smash in light (high), A join made through a cover (medium) |
| 100 | 3:30.13 | 1.88 s / 45 f | live | pushes in (zoom +0.06/s) | eye 0.53, 0.49 | speech, music | Eye held in place (high) |
| 101 | 3:32.00 | 0.75 s / 18 f | live | moves left, pushes in, rolls (0.10 w/s, zoom +0.23/s) | eye 0.61, 0.38 | speech, laughter | Eye held in place (medium) |
| 102 | 3:32.75 | 1.13 s / 27 f | live | pushes in, rolls (zoom +0.04/s) | eye 0.47, 0.42 | speech, music | plain cut |
| 103 | 3:33.88 | 1.71 s / 41 f | live | tilts down (0.09 w/s) | eye 0.44, 0.41 | speech, music | Eye held in place (medium) |
| 104 | 3:35.59 | 1.63 s / 39 f | live | tilts down (0.08 w/s) | eye 0.48, 0.45 | speech, music | Eye held in place (high) |
| 105 | 3:37.22 | 2.59 s / 62 f | live | moves right, pushes in (0.13 w/s, zoom +0.19/s) | eye 0.47, 0.44 | speech, music | Eye held in place (medium) |
| 106 | 3:39.80 | 1.88 s / 45 f | live | pushes in (zoom +0.04/s) | eye 0.47, 0.49 | speech, music | plain cut |
| 107 | 3:41.68 | 5.42 s / 130 f | live | moves right, pushes in, rolls (0.20 w/s, zoom +0.18/s) | symmetrical 0.64; eye 0.53, 0.47 | speech, music | Eye held in place (medium) |
| 108 | 3:47.10 | 1.71 s / 41 f | live | holds still | eye 0.51, 0.53 | speech, music | A join made through a cover (medium) |
| 109 | 3:48.81 | 9.59 s / 230 f | live | holds still | symmetrical 0.61; eye 0.42, 0.47 | speech, music | Eye held in place (high), A join made through a cover (low) |
| 110 | 3:58.41 | 3.21 s / 77 f | live | moves left, rolls (0.17 w/s) | eye 0.45, 0.46 | speech, music | Graphic match (low), Eye held in place (high), Centred frame to centred frame (medium) |
| 111 | 4:01.62 | 6.42 s / 154 f | live | holds still | eye 0.55, 0.52 | speech, music | Movement reversed at the cut (medium) |
| 112 | 4:08.04 | 2.25 s / 54 f | live | tilts down, rolls (0.12 w/s) | eye 0.51, 0.44 | speech, music | Graphic match (low), Eye held in place (medium), A join made through a cover (low) |
| 113 | 4:10.29 | 1.54 s / 37 f | live | pulls out (zoom -0.06/s) | eye 0.52, 0.48 | speech, music | Cut on a hit (high), Eye held in place (medium) |
| 114 | 4:11.84 | 5.17 s / 124 f | live | moves right (0.19 w/s) | eye 0.42, 0.39 | speech, music | Eye held in place (medium), Smash in light (medium) |
| 115 | 4:17.01 | 1.92 s / 46 f | live | pulls out (zoom -0.04/s) | eye 0.51, 0.40 | speech, music | Eye held in place (medium) |
| 116 | 4:18.93 | 1.58 s / 38 f | live | moves left, pushes in, rolls (0.16 w/s, zoom +0.04/s) | eye 0.46, 0.41 | speech, music | Graphic match (medium), Eye held in place (high) |
| 117 | 4:20.51 | 1.96 s / 47 f | live | holds still | eye 0.51, 0.43 | speech, music | Eye held in place (medium) |
| 118 | 4:22.47 | 5.55 s / 133 f | live | pulls out (zoom -0.03/s) | eye 0.68, 0.42 | speech, music | Eye held in place (high) |
| 119 | 4:28.02 | 2.29 s / 55 f | live | moves right, pushes in (0.06 w/s, zoom +0.07/s) | eye 0.64, 0.45 | speech, music | Cut on a hit (high), Eye held in place (medium) |
| 120 | 4:30.31 | 5.34 s / 128 f | live | holds still | eye 0.55, 0.40 | speech, music | plain cut |
| 121 | 4:35.65 | 2.04 s / 49 f | live | tilts down, pulls out, rolls (0.12 w/s, zoom -0.08/s) | eye 0.49, 0.49 | speech, hair dryer | Movement reversed at the cut (high) |
| 122 | 4:37.69 | 1.96 s / 47 f | live | moves right, pulls out, rolls (0.09 w/s, zoom -0.07/s) | eye 0.67, 0.47 | speech, music | Eye held in place (medium) |
| 123 | 4:39.65 | 3.84 s / 92 f | live | moves right, rolls (0.12 w/s) | eye 0.64, 0.49 | speech, music | Eye held in place (medium) |
| 124 | 4:43.49 | 2.04 s / 49 f | live | moves left, pushes in (0.23 w/s, zoom +0.09/s) | eye 0.49, 0.44 | speech, music | Movement carried across the cut (high), Graphic match (low), Eye held in place (medium) |
| 125 | 4:45.54 | 3.50 s / 84 f | live | tilts down, pulls out (0.10 w/s, zoom -0.05/s) | eye 0.48, 0.32 | speech, music | Eye held in place (high) |
| 126 | 4:49.04 | 9.68 s / 232 f | live | moves left (0.16 w/s) | eye 0.48, 0.29 | speech, music | Movement reversed at the cut (medium) |
| 127 | 4:58.71 | 5.25 s / 126 f | live | holds still | eye 0.54, 0.61 | speech, music | plain cut |
| 128 | 5:03.97 | 6.88 s / 165 f | live | holds still | eye 0.50, 0.49 | speech, music | plain cut |
| 129 | 5:10.85 | 0.88 s / 21 f | live | holds still | symmetrical 0.69; eye 0.40, 0.47 | speech, music | Cut on a hit (high), Same subject, new position (low), Eye held in place (medium) |
| 130 | 5:11.73 | 3.46 s / 83 f | live | holds still | symmetrical 0.59; eye 0.39, 0.48 | speech, music | Cut on a hit (medium), Centred frame to centred frame (low) |
| 131 | 5:15.19 | 4.05 s / 97 f | live | tilts down, pulls out (0.19 w/s, zoom -0.07/s) | symmetrical 0.86; eye 0.51, 0.50 | speech, music | Same subject, new position (medium), Eye held in place (high), Dissolve, dip or fade (medium) |
| 132 | 5:19.24 | 0.83 s / 20 f | live | pushes in (zoom +0.07/s) | eye 0.42, 0.48 | speech, music | Smash in light (high) |
| 133 | 5:20.07 | 0.79 s / 19 f | live | tilts up, pushes in, rolls (0.03 w/s, zoom +0.14/s) | eye 0.43, 0.54 | speech, music | Eye held in place (high) |
| 134 | 5:20.86 | 1.71 s / 41 f | live | holds still | eye 0.42, 0.43 | speech, music | Cut on a hit (high), Eye held in place (medium) |
| 135 | 5:22.57 | 0.63 s / 15 f | still | holds still | eye 0.49, 0.61 | speech, music | plain cut |
| 136 | 5:23.20 | 0.92 s / 22 f | live | tilts up, pushes in, rolls (0.32 w/s, zoom +0.15/s) | eye 0.49, 0.45 | speech, music | Smash in light (low) |
| 137 | 5:24.12 | 2.79 s / 67 f | live | holds still | eye 0.53, 0.46 | speech, music | Cut on a hit (high), Eye held in place (high) |
| 138 | 5:26.91 | 2.63 s / 63 f | live | holds still | eye 0.40, 0.32 | speech, music | Cut on a hit (high) |
| 139 | 5:29.54 | 2.38 s / 57 f | live | holds still | eye 0.46, 0.47 | speech, music | plain cut |
| 140 | 5:31.92 | 3.17 s / 76 f | stepped | holds still | eye 0.43, 0.49 | speech, music | Eye held in place (medium), Stepped time against flowing time (medium) |
| 141 | 5:35.08 | 0.33 s / 8 f | stepped | tilts up, rolls (0.28 w/s) | lines meet at 0.23, 0.83; eye 0.48, 0.51 | speech, door | Graphic match (medium), Eye held in place (high), Dissolve, dip or fade (medium) |
| 142 | 5:35.42 | 2.50 s / 60 f | live | tilts down, pulls out, rolls (0.27 w/s, zoom -0.04/s) | eye 0.50, 0.34 | speech, music | Movement carried across the cut (low), Eye held in place (high), Smash in light (high), Stepped time against flowing time (medium), Dissolve, dip or fade (medium) |
| 143 | 5:37.92 | 1.29 s / 31 f | live | moves left, pushes in (0.03 w/s, zoom +0.18/s) | eye 0.49, 0.50 | speech, music | A push-in (or pull-out) carried through places (low) |
| 144 | 5:39.21 | 4.00 s / 96 f | live | holds still | eye 0.52, 0.40 | speech, music | Graphic match (low), Eye held in place (medium) |
| 145 | 5:43.22 | 7.22 s / 173 f | live | holds still | symmetrical 0.66; eye 0.47, 0.50 | speech, music | Eye held in place (medium) |
| 146 | 5:50.43 | 6.01 s / 144 f | live | tilts down, pulls out (0.13 w/s, zoom -0.04/s) | symmetrical 0.95; eye 0.40, 0.39 | speech, music | Eye held in place (high), Centred frame to centred frame (medium), Smash in light (high) |
| 147 | 5:56.44 | 6.80 s / 163 f | live | holds still | eye 0.48, 0.55 | speech, music | Cut on a hit (high), Eye held in place (medium), Smash in light (high) |
| 148 | 6:03.24 | 5.71 s / 137 f | live | holds still | symmetrical 0.75; eye 0.46, 0.49 | speech, music | Eye held in place (high), Smash in light (medium) |
| 149 | 6:08.95 | 2.59 s / 62 f | still | holds still | eye 0.48, 0.42 | speech, music | Eye held in place (medium), Smash in light (low) |
| 150 | 6:11.54 | 1.33 s / 32 f | live | pulls out (zoom -0.03/s) | eye 0.63, 0.40 | speech, music | Eye held in place (medium) |
| 151 | 6:12.87 | 0.29 s / 7 f | stepped | tilts up, pulls out, rolls (0.24 w/s, zoom -0.17/s) | eye 0.50, 0.48 | speech, mosquito buzz | Stepped time against flowing time (medium) |
| 152 | 6:13.16 | 0.42 s / 10 f | live | pulls out, rolls (zoom -0.13/s) | eye 0.51, 0.47 | speech, mosquito buzz | A push-in (or pull-out) carried through places (low), Eye held in place (medium), Stepped time against flowing time (medium) |
| 153 | 6:13.58 | 6.26 s / 150 f | live | holds still | eye 0.45, 0.57 | speech, music | Eye held in place (high) |
| 154 | 6:19.84 | 3.17 s / 76 f | live | moves right (0.11 w/s) | eye 0.59, 0.43 | speech, music | Eye held in place (medium) |
| 155 | 6:23.01 | 1.13 s / 27 f | live | holds still | eye 0.50, 0.51 | speech, music | Eye held in place (medium) |
| 156 | 6:24.13 | 0.96 s / 23 f | stop motion | pushes in (zoom +0.03/s) | eye 0.44, 0.43 | speech, music | Eye held in place (medium), Stepped time against flowing time (medium) |
| 157 | 6:25.09 | 4.71 s / 113 f | live | holds still | eye 0.52, 0.45 | speech, music | Stepped time against flowing time (medium) |
| 158 | 6:29.81 | 2.04 s / 49 f | live | holds still | eye 0.52, 0.55 | speech, music | Eye held in place (medium) |
| 159 | 6:31.85 | 7.47 s / 179 f | live | holds still | eye 0.50, 0.54 | speech, music | Eye held in place (high) |
| 160 | 6:39.32 | 3.84 s / 92 f | still | holds still | eye 0.48, 0.56 | speech, music | Eye held in place (high) |
| 161 | 6:43.15 | 3.00 s / 72 f | still | holds still | eye 0.52, 0.50 | speech, music | Cut on a hit (high) |
| 162 | 6:46.16 | 3.21 s / 77 f | live | pulls out (zoom -0.03/s) | eye 0.52, 0.56 | speech, music | Eye held in place (high) |
| 163 | 6:49.37 | 0.71 s / 17 f | still | holds still | eye 0.39, 0.45 | speech, music | plain cut |
| 164 | 6:50.08 | 3.04 s / 73 f | live | holds still | eye 0.59, 0.52 | speech, music | Cut on a hit (medium) |
| 165 | 6:53.12 | 1.08 s / 26 f | stop motion | holds still | symmetrical 0.80; eye 0.53, 0.47 | speech, music | Stepped time against flowing time (medium) |
| 166 | 6:54.20 | 1.92 s / 46 f | live | holds still | eye 0.41, 0.62 | speech, music | Cut on a hit (medium), Smash in light (high), Stepped time against flowing time (medium) |
| 167 | 6:56.12 | 2.88 s / 69 f | still | holds still | eye 0.42, 0.49 | speech, music | Smash in light (high) |
| 168 | 6:59.00 | 2.54 s / 61 f | still | holds still | eye 0.50, 0.48 | speech, music | Eye held in place (medium) |
| 169 | 7:01.55 | 5.46 s / 131 f | still | holds still | symmetrical 0.91; eye 0.51, 0.48 | music, orchestra | Eye held in place (medium) |

## Why the connections work

Each cut that carries something, with the measurements that put it under its names. The reason is the craft argument for the technique; the numbers are what was measured at this cut.

- **0:05.42** (into shot 1; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.78, 0.66).
- **0:15.56** (into shot 3; confidence high/medium). This cut works because the two frames share a shape (light map 0.64, outlines 0.30), so the new picture is first read as the old one changed; attention stays where it was (0.00 of the frame apart), so the new subject is found at once.
- **0:17.27** (into shot 4; confidence medium). This cut works because the two frames share a shape (light map 0.48, outlines 0.33), so the new picture is first read as the old one changed; attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **0:19.69** (into shot 5; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 22 ms before a high-band hit, so the sound seems to cause it.
- **0:23.11** (into shot 6; confidence high/medium). This cut works because the two frames share a shape (light map 0.59, outlines 0.26), so the new picture is first read as the old one changed. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.82, 0.79).
- **0:30.53** (into shot 9; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **0:33.03** (into shot 10; confidence low/medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.85): a collision, felt as an accent.
- **0:33.95** (into shot 11; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 5 ms after a high-band hit, so the sound seems to cause it.
- **0:36.99** (into shot 12; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 26 ms after a high-band hit, so the sound seems to cause it.
- **0:45.05** (into shot 15; confidence high/medium). This cut works because the two frames share a shape (light map 0.56, outlines 0.41), so the new picture is first read as the old one changed; attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **0:50.47** (into shot 16; confidence medium). This cut works because the two frames share a shape (light map 0.53, outlines 0.43), so the new picture is first read as the old one changed; attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.89, 0.74).
- **0:51.93** (into shot 17; confidence medium). This cut works because the two frames share a shape (light map 0.57, outlines 0.42), so the new picture is first read as the old one changed; attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **0:55.05** (into shot 18; confidence low). This cut works because the push in continues through the cut (+0.72 then +0.28 a second), so two places read as one move; the two frames share a shape (light map 0.48, outlines 0.16), so the new picture is first read as the old one changed.
- **0:57.31** (into shot 19; confidence medium). This cut works because the two frames share a shape (light map 0.48, outlines 0.29), so the new picture is first read as the old one changed. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 26 ms before a high-band hit, so the sound seems to cause it.
- **1:02.85** (into shot 20; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **1:11.07** (into shot 21; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **1:14.24** (into shot 22; confidence high/low/medium). This cut works because it stays on the same subject from a new position (outlines 0.47, colour step 0.25): the viewer moves, the subject does not; attention stays where it was (0.05 of the frame apart), so the new subject is found at once; time changes kind, from still to stepped.
- **1:14.58** (into shot 23; confidence high/medium). This cut works because the two frames share a shape (light map 0.33, outlines 0.49), so the new picture is first read as the old one changed; attention stays where it was (0.01 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 29 ms before a high-band hit, so the sound seems to cause it; the light jumps from 202 to 99 (of 255): a hit for the eye.
- **1:15.53** (into shot 24; confidence medium). This cut works because the push in continues through the cut (+0.18 then +0.16 a second), so two places read as one move.
- **1:16.58** (into shot 25; confidence high/medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 23 ms before a high-band hit, so the sound seems to cause it.
- **1:18.62** (into shot 26; confidence low/medium). This cut works because the push in continues through the cut (+0.18 then +0.74 a second), so two places read as one move; attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **1:22.62** (into shot 28; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **1:23.54** (into shot 29; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **1:24.92** (into shot 30; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **1:25.88** (into shot 31; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **1:26.67** (into shot 32; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 6 ms before a high-band hit, so the sound seems to cause it.
- **1:31.13** (into shot 34; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 33 ms before a high-band hit, so the sound seems to cause it.
- **1:36.89** (into shot 35; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 96 to 24 (of 255): a hit for the eye.
- **1:39.35** (into shot 36; confidence medium). This cut works because the frame is covered or smeared for 1 frames (sharpness 0.30 of the footage around) and the new shot is there when it clears.
- **1:42.06** (into shot 37; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 4 frames (sharpness 0.33 of the footage around) and the new shot is there when it clears.
- **1:42.94** (into shot 38; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **1:43.77** (into shot 39; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 32 ms after a high-band hit, so the sound seems to cause it.
- **1:45.44** (into shot 41; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **1:47.19** (into shot 42; confidence high). This cut works because attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **1:49.36** (into shot 43; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 46 ms before a high-band hit, so the sound seems to cause it.
- **1:50.78** (into shot 44; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 100 to 13 (of 255): a hit for the eye.
- **1:52.11** (into shot 45; confidence high/low/medium). This cut works because the push in continues through the cut (+0.12 then +0.12 a second), so two places read as one move; the two frames share a shape (light map 0.56, outlines 0.79), so the new picture is first read as the old one changed; attention stays where it was (0.06 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **1:52.40** (into shot 46; confidence high/medium). This cut works because it stays on the same subject from a new position (outlines 0.66, colour step 0.25): the viewer moves, the subject does not; attention stays where it was (0.02 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live.
- **2:02.00** (into shot 48; confidence high/low). This cut works because the frame is covered or smeared for 2 frames (sharpness 0.45 of the footage around) and the new shot is there when it clears. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 165 to 38 (of 255): a hit for the eye.
- **2:04.92** (into shot 49; confidence low/medium). Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 47 ms after a high-band hit, so the sound seems to cause it; the camera is travelling the same way on both sides (agreement 0.97; 0.21 then 0.47 frame widths a second), so the eye keeps moving.
- **2:05.92** (into shot 50; confidence high/low). This cut works because the push in continues through the cut (+0.79 then +0.29 a second), so two places read as one move; the frame is covered or smeared for 3 frames (sharpness 0.59 of the footage around) and the new shot is there when it clears. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 81 to 211 (of 255): a hit for the eye.
- **2:06.71** (into shot 51; confidence low/medium). This cut works because the push in continues through the cut (+0.17 then +0.16 a second), so two places read as one move; the two frames share a shape (light map -0.27, outlines 0.48), so the new picture is first read as the old one changed. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 212 to 147 (of 255): a hit for the eye.
- **2:10.13** (into shot 53; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 17 ms before a high-band hit, so the sound seems to cause it.
- **2:19.31** (into shot 57; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **2:25.69** (into shot 61; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 1 frames (sharpness 0.36 of the footage around) and the new shot is there when it clears. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 158 to 88 (of 255): a hit for the eye.
- **2:26.60** (into shot 63; confidence high/medium). This cut works because it stays on the same subject from a new position (outlines 0.75, colour step 0.19): the viewer moves, the subject does not; attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.66, 0.58).
- **2:26.98** (into shot 64; confidence high/medium). This cut works because attention stays where it was (0.02 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 31 ms after a high-band hit, so the sound seems to cause it.
- **2:27.40** (into shot 65; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **2:28.61** (into shot 66; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **2:33.90** (into shot 69; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **2:35.20** (into shot 70; confidence low/medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 6 frames (sharpness 0.15 of the footage around) and the new shot is there when it clears. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 35 to 103 (of 255): a hit for the eye.
- **2:36.57** (into shot 71; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.85): a collision, felt as an accent.
- **2:38.12** (into shot 72; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 4 frames (sharpness 0.21 of the footage around) and the new shot is there when it clears.
- **2:40.66** (into shot 73; confidence high). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **2:41.29** (into shot 74; confidence high). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **2:41.87** (into shot 75; confidence low/medium). This cut works because the two frames share a shape (light map 0.62, outlines -0.07), so the new picture is first read as the old one changed; attention stays where it was (0.06 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.88): a collision, felt as an accent; both frames are centred and symmetrical (0.63, 0.88).
- **2:42.58** (into shot 76; confidence high/medium). This cut works because the two frames share a shape (light map 0.63, outlines 0.33), so the new picture is first read as the old one changed. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.98, 0.80).
- **2:47.50** (into shot 78; confidence high/medium). This cut works because it stays on the same subject from a new position (outlines 0.54, colour step 0.24): the viewer moves, the subject does not; attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **2:47.92** (into shot 79; confidence low/medium). This cut works because it stays on the same subject from a new position (outlines 0.47, colour step 0.18): the viewer moves, the subject does not; time changes kind, from still to stop motion.
- **2:48.34** (into shot 80; confidence high/medium). This cut works because it stays on the same subject from a new position (outlines 0.55, colour step 0.20): the viewer moves, the subject does not; attention stays where it was (0.05 of the frame apart), so the new subject is found at once; time changes kind, from stop motion to still.
- **2:48.75** (into shot 81; confidence high). This cut works because the two frames share a shape (light map 0.71, outlines 0.42), so the new picture is first read as the old one changed.
- **2:50.50** (into shot 82; confidence low/medium). This cut works because the frame is covered or smeared for 1 frames (sharpness 0.43 of the footage around) and the new shot is there when it clears.
- **2:52.09** (into shot 83; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 63 to 0 (of 255): a hit for the eye.
- **3:00.72** (into shot 85; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 39 ms after a high-band hit, so the sound seems to cause it.
- **3:01.06** (into shot 86; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 2 frames (sharpness 0.31 of the footage around) and the new shot is there when it clears.
- **3:04.98** (into shot 87; confidence high/medium). This cut works because time changes kind, from live to stepped. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 0 to 134 (of 255): a hit for the eye.
- **3:05.27** (into shot 88; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live.
- **3:08.44** (into shot 89; confidence high/low). This cut works because it stays on the same subject from a new position (outlines 0.52, colour step 0.18): the viewer moves, the subject does not; attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **3:10.44** (into shot 91; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 50 ms before a high-band hit, so the sound seems to cause it.
- **3:12.44** (into shot 92; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **3:19.62** (into shot 94; confidence high/medium). This cut works because the frame is covered or smeared for 6 frames (sharpness 0.16 of the footage around) and the new shot is there when it clears. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 19 to 154 (of 255): a hit for the eye.
- **3:21.74** (into shot 95; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **3:23.91** (into shot 98; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **3:24.91** (into shot 99; confidence high/medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 5 frames (sharpness 0.13 of the footage around) and the new shot is there when it clears. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 47 to 146 (of 255): a hit for the eye.
- **3:30.13** (into shot 100; confidence high). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **3:32.00** (into shot 101; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **3:33.88** (into shot 103; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **3:35.59** (into shot 104; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **3:37.22** (into shot 105; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **3:41.68** (into shot 107; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once.
- **3:47.10** (into shot 108; confidence medium). This cut works because the frame is covered or smeared for 6 frames (sharpness 0.29 of the footage around) and the new shot is there when it clears.
- **3:48.81** (into shot 109; confidence high/low). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 6 frames (sharpness 0.47 of the footage around) and the new shot is there when it clears.
- **3:58.41** (into shot 110; confidence high/low/medium). This cut works because the two frames share a shape (light map 0.57, outlines 0.04), so the new picture is first read as the old one changed; attention stays where it was (0.03 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.61, 0.62).
- **4:01.62** (into shot 111; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.90): a collision, felt as an accent.
- **4:08.04** (into shot 112; confidence low/medium). This cut works because the two frames share a shape (light map 0.49, outlines 0.19), so the new picture is first read as the old one changed; attention stays where it was (0.06 of the frame apart), so the new subject is found at once; the frame is covered or smeared for 6 frames (sharpness 0.50 of the footage around) and the new shot is there when it clears.
- **4:10.29** (into shot 113; confidence high/medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 8 ms after a high-band hit, so the sound seems to cause it.
- **4:11.84** (into shot 114; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 14 to 83 (of 255): a hit for the eye.
- **4:17.01** (into shot 115; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **4:18.93** (into shot 116; confidence high/medium). This cut works because the two frames share a shape (light map 0.55, outlines 0.50), so the new picture is first read as the old one changed; attention stays where it was (0.01 of the frame apart), so the new subject is found at once.
- **4:20.51** (into shot 117; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **4:22.47** (into shot 118; confidence high). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **4:28.02** (into shot 119; confidence high/medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 4 ms after a high-band hit, so the sound seems to cause it.
- **4:35.65** (into shot 121; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.99): a collision, felt as an accent.
- **4:37.69** (into shot 122; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **4:39.65** (into shot 123; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **4:43.49** (into shot 124; confidence high/low/medium). This cut works because the two frames share a shape (light map 0.57, outlines 0.01), so the new picture is first read as the old one changed; attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.98; 0.10 then 0.33 frame widths a second), so the eye keeps moving.
- **4:45.54** (into shot 125; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **4:49.04** (into shot 126; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: the movement reverses at the cut (agreement -0.94): a collision, felt as an accent.
- **5:10.85** (into shot 129; confidence high/low/medium). This cut works because it stays on the same subject from a new position (outlines 0.50, colour step 0.15): the viewer moves, the subject does not; attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 5 ms before a high-band hit, so the sound seems to cause it.
- **5:11.73** (into shot 130; confidence low/medium). Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 43 ms after a high-band hit, so the sound seems to cause it; both frames are centred and symmetrical (0.54, 0.57).
- **5:15.19** (into shot 131; confidence high/medium). This cut works because it stays on the same subject from a new position (outlines 0.56, colour step 0.21): the viewer moves, the subject does not; attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **5:19.24** (into shot 132; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 176 to 26 (of 255): a hit for the eye.
- **5:20.07** (into shot 133; confidence high). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once.
- **5:20.86** (into shot 134; confidence high/medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 12 ms before a high-band hit, so the sound seems to cause it.
- **5:23.20** (into shot 136; confidence low). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 42 to 108 (of 255): a hit for the eye.
- **5:24.12** (into shot 137; confidence high). This cut works because attention stays where it was (0.01 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 12 ms before a high-band hit, so the sound seems to cause it.
- **5:26.91** (into shot 138; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 10 ms before a high-band hit, so the sound seems to cause it.
- **5:31.92** (into shot 140; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once; time changes kind, from live to stepped.
- **5:35.08** (into shot 141; confidence high/medium). This cut works because the two frames share a shape (light map 0.38, outlines 0.48), so the new picture is first read as the old one changed; attention stays where it was (0.00 of the frame apart), so the new subject is found at once.
- **5:35.42** (into shot 142; confidence high/low/medium). This cut works because attention stays where it was (0.05 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live. Also true here, though no more often at this film's cuts than between its unrelated shots: the camera is travelling the same way on both sides (agreement 0.99; 0.25 then 0.28 frame widths a second), so the eye keeps moving; the light jumps from 159 to 65 (of 255): a hit for the eye.
- **5:37.92** (into shot 143; confidence low). This cut works because the push in continues through the cut (+0.52 then +0.53 a second), so two places read as one move.
- **5:39.21** (into shot 144; confidence low/medium). This cut works because the two frames share a shape (light map 0.64, outlines 0.18), so the new picture is first read as the old one changed; attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **5:43.22** (into shot 145; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **5:50.43** (into shot 146; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: both frames are centred and symmetrical (0.59, 0.80); the light jumps from 86 to 195 (of 255): a hit for the eye.
- **5:56.44** (into shot 147; confidence high/medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 14 ms before a high-band hit, so the sound seems to cause it; the light jumps from 170 to 40 (of 255): a hit for the eye.
- **6:03.24** (into shot 148; confidence high/medium). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 38 to 114 (of 255): a hit for the eye.
- **6:08.95** (into shot 149; confidence low/medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once. Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 117 to 50 (of 255): a hit for the eye.
- **6:11.54** (into shot 150; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **6:12.87** (into shot 151; confidence medium). This cut works because time changes kind, from live to stepped.
- **6:13.16** (into shot 152; confidence low/medium). This cut works because the push out continues through the cut (-0.17 then -0.67 a second), so two places read as one move; attention stays where it was (0.07 of the frame apart), so the new subject is found at once; time changes kind, from stepped to live.
- **6:13.58** (into shot 153; confidence high). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **6:19.84** (into shot 154; confidence medium). This cut works because attention stays where it was (0.06 of the frame apart), so the new subject is found at once.
- **6:23.01** (into shot 155; confidence medium). This cut works because attention stays where it was (0.08 of the frame apart), so the new subject is found at once.
- **6:24.13** (into shot 156; confidence medium). This cut works because attention stays where it was (0.10 of the frame apart), so the new subject is found at once; time changes kind, from live to stop motion.
- **6:25.09** (into shot 157; confidence medium). This cut works because time changes kind, from stop motion to live.
- **6:29.81** (into shot 158; confidence medium). This cut works because attention stays where it was (0.09 of the frame apart), so the new subject is found at once.
- **6:31.85** (into shot 159; confidence high). This cut works because attention stays where it was (0.03 of the frame apart), so the new subject is found at once.
- **6:39.32** (into shot 160; confidence high). This cut works because attention stays where it was (0.04 of the frame apart), so the new subject is found at once.
- **6:43.15** (into shot 161; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 4 ms before a high-band hit, so the sound seems to cause it.
- **6:46.16** (into shot 162; confidence high). This cut works because attention stays where it was (0.02 of the frame apart), so the new subject is found at once.
- **6:50.08** (into shot 164; confidence medium). Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 45 ms before a high-band hit, so the sound seems to cause it.
- **6:53.12** (into shot 165; confidence medium). This cut works because time changes kind, from live to stop motion.
- **6:54.20** (into shot 166; confidence high/medium). This cut works because time changes kind, from stop motion to live. Also true here, though no more often at this film's cuts than between its unrelated shots: it lands 47 ms before a high-band hit, so the sound seems to cause it; the light jumps from 27 to 182 (of 255): a hit for the eye.
- **6:56.12** (into shot 167; confidence high). Also true here, though no more often at this film's cuts than between its unrelated shots: the light jumps from 211 to 36 (of 255): a hit for the eye.
- **6:59.00** (into shot 168; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.
- **7:01.55** (into shot 169; confidence medium). This cut works because attention stays where it was (0.07 of the frame apart), so the new subject is found at once.

33 of 169 cuts carry nothing that was measured: 0:11.39, 0:24.73, 0:27.11, 0:39.37, 0:40.62, 1:21.54, 1:29.01, 1:44.60, 1:53.36, 2:08.50, 2:11.38, 2:12.38, 2:17.05, 2:20.85, 2:22.27, 2:24.14, 2:26.10, 2:32.24, 2:33.19, 2:43.33, 3:00.18, 3:09.44, 3:14.24, 3:22.45, 3:23.20, 3:32.75, 3:39.80, 4:30.31, 4:58.71, 5:03.97, 5:22.57, 5:29.54, 6:49.37.

## Passages

- **1:18.62** shot 26: movement 20.9× faster early in the shot (low confidence: a ramp or a real change of speed).
- **1:49.36** shot 43: movement 4.2× faster early in the shot (low confidence: a ramp or a real change of speed).
- **1:50.78** shot 44: movement 5.6× faster early in the shot (low confidence: a ramp or a real change of speed).
- **1:53.36** shot 47: movement 5.9× faster early in the shot (low confidence: a ramp or a real change of speed).
- **2:48.75** shot 81: movement 16.2× faster late in the shot (low confidence: a ramp or a real change of speed).
- **3:01.06** shot 86: movement 19.4× faster early in the shot (low confidence: a ramp or a real change of speed).
- **3:08.44** shot 89: movement 6.5× faster early in the shot (low confidence: a ramp or a real change of speed).
- **3:19.62** shot 94: movement 5.0× faster late in the shot (low confidence: a ramp or a real change of speed).
- **3:41.68** shot 107: movement 10.9× faster late in the shot (low confidence: a ramp or a real change of speed).
- **4:01.62** shot 111: movement 22.8× faster early in the shot (low confidence: a ramp or a real change of speed).
- **4:37.69** shot 122: movement 4.2× faster early in the shot (low confidence: a ramp or a real change of speed).
- **4:49.04** shot 126: movement 4.2× faster early in the shot (low confidence: a ramp or a real change of speed).
- **5:39.21** shot 144: movement 6.9× faster late in the shot (low confidence: a ramp or a real change of speed).
- **5:50.43** shot 146: movement 11.4× faster late in the shot (low confidence: a ramp or a real change of speed).
- **6:31.85** shot 159: movement 12.6× faster late in the shot (low confidence: a ramp or a real change of speed).
- **6:54.20** shot 166: movement 26.1× faster early in the shot (low confidence: a ramp or a real change of speed).
- **1:02.85** held breath: 8.22 s, 4.43× the shots around it.
- **1:31.13** held breath: 5.76 s, 3.73× the shots around it.
- **1:53.36** held breath: 8.63 s, 7.39× the shots around it.
- **2:28.61** held breath: 3.63 s, 4.35× the shots around it.
- **2:38.12** held breath: 2.54 s, 3.49× the shots around it.
- **2:43.33** held breath: 4.17 s, 6.9× the shots around it.
- **2:48.75** held breath: 1.75 s, 3.65× the shots around it.
- **2:50.50** held breath: 1.58 s, 3.3× the shots around it.
- **2:52.09** held breath: 8.09 s, 16.87× the shots around it.
- **3:01.06** held breath: 3.92 s, 3.92× the shots around it.
- **3:05.27** held breath: 3.17 s, 3.17× the shots around it.
- **3:14.24** held breath: 5.38 s, 5.37× the shots around it.
- **3:24.91** held breath: 5.21 s, 5.95× the shots around it.
- **3:48.81** held breath: 9.59 s, 3.97× the shots around it.
- **5:15.19** held breath: 4.05 s, 3.13× the shots around it.
- **6:13.58** held breath: 6.26 s, 5.08× the shots around it.
- **0:59.10** strobe: 8 frames of another look inside one shot.
- **1:14.45** strobe: 2 frames of another look inside one shot.
- **1:39.14** strobe: 1 frames of another look inside one shot.
- **1:52.11** a barrage of single frames: 5 changes of picture in 7 frames.
- **3:00.18** a barrage of single frames: 5 changes of picture in 13 frames.
- **3:04.60** strobe: 5 frames of another look inside one shot.
- **3:04.98** a barrage of single frames: 7 changes of picture in 7 frames.
- **4:06.00** strobe: 6 frames of another look inside one shot.
- **5:35.08** a barrage of single frames: 5 changes of picture in 8 frames.
- **1:14.58** orange carried through 7 of 10 shots (shots 23–32; medium confidence).
- **1:42.06** red carried through 10 of 15 shots (shots 37–51; medium confidence).
- **2:11.38** red carried through 3 of 4 shots (shots 54–57; medium confidence).
- **2:24.14** orange carried through 6 of 6 shots (shots 60–65; medium confidence).
- **2:33.90** red carried through 4 of 5 shots (shots 69–73; medium confidence).
- **2:41.29** cyan carried through 3 of 3 shots (shots 74–76; medium confidence).
- **3:00.18** orange carried through 8 of 8 shots (shots 84–91; medium confidence).
- **3:23.20** orange carried through 5 of 8 shots (shots 97–104; medium confidence).
- **3:41.68** orange carried through 3 of 3 shots (shots 107–109; medium confidence).
- **4:11.84** orange carried through 6 of 8 shots (shots 114–121; medium confidence).
- **4:43.49** orange carried through 13 of 16 shots (shots 124–139; medium confidence).

