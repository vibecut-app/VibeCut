# The VibeCut 2026 recap

A folder of clips in, a 32 second 9:16 film out, cut to `VibeCut-2026.wav`.
Everything runs on this computer. `START.md` is the brief it was built from.

`VibeCut-2026.wav` isn't in git. Put it beside this file.

## Commands

Your own clips, with nothing else to write:

    python -m recap2026 --media ~/Movies/my-2026 --out out/recap2026/mine

The sample film, from its cue sheet (the clips are VibeCut's licensed sample sets, `samples/manifest.json`):

    python -m recap2026 --media out/recap2026/media --out out/recap2026/film --cues recap2026/cues/sample-set.json

Change the cut: edit `draft.plan.json`, then

    python -m recap2026 --media out/recap2026/media --out out/recap2026/film --plan out/recap2026/film/draft.plan.json

Save it as a VibeCut project, in a library of its own:

    python -m recap2026.project --plan out/recap2026/film/draft.plan.json --media out/recap2026/media --out out/recap2026/film

`--proof` makes only the 8 second proofs, `--draft` only the film. `--fixtures` (or no `--media`) uses labelled synthetic clips.

## What comes out

| File | What it is |
| --- | --- |
| `proof-A.mp4`, `proof-B.mp4` | 240 frames each: the best cut at the first kick, and the runner-up |
| `*.cut-120.png`, `draft.cut-240.png` | six frames either side of the cut |
| `decision.json` | both cuts with source times and every score, and what was rejected and why |
| `draft.mp4` | 960 frames |
| `*.plan.json` | the edit. The renderer reads nothing else |
| `*.source-map.csv` | which source frame is on screen at every output frame |
| `*.check.json` | what was measured in the finished file |
| `CREDITS.txt` | who filmed the sample clips |
| `manual.txt`, `app-library/` | the VibeCut project, and what its timeline can't hold |

## How a cut is chosen

Every clip is read once at 320 px. The shift of 64 px tiles gives the camera's
movement; tiles that disagree with it are the subject. Two shots match when
the six frames before the cut and the six after agree in direction, speed, kind of
movement, position and size. Refused outright: movement that turns back, blur,
held frames, two pieces of one recording. Nothing is put over a weak cut. With no
match, the film takes a covered lens, then a body crossing the frame, then a plain
hard cut, and `decision.json` says which and why.

## Going through a mirror or window

Give four corners once, clockwise from the top left, in the clip's own pixels:

    --corners corners.json
    {"clip": "fx-G-mirror", "frame": 0, "corners": [[150,300],[400,290],[405,640],[145,650]], "src": 60, "lead": 36,
     "mask": "/path/hand.mp4", "on": "frame"}

They are followed through the shot. `mask` is a video, white where something
passes in front. `on` is `frame` for a mirror in someone's hand and `around` for
a window set in a wall; left out, both are tried. If the surface is lost, or the
two disagree, there is no passage: a hard cut, and the plan's notes say so.

## Limits

- It measures movement. It doesn't recognise a person turning, a pose or a face, and `turn_phase` is always empty.
- A large subject in front of a blank wall can be read as the camera moving: there is nothing behind them to compare with.
- The limits in `match.py` and `portal.py` were set by eye on one set of clips.
- The mirror tracking sits on its own limit: a hand mirror's rim gives about ten patches, six are needed, and
  by the end of the test shot six are left. The same clip encoded a little differently (GitHub's ffmpeg 6, or
  `-crf 20 -preset veryfast` here) leaves five and the mirror is refused, so the test is skipped there by name.
  Refusing is the safe side; a sturdier tracker is not built.
- The corners are yours to give. Nothing finds a mirror by itself.
- Without a cue sheet the film has no title, and its quiet moment is the clip where this Mac hears the most voice or laughter. On other systems it can't hear, so name that clip in a cue sheet.
- The loop needs a second of footage before the opening shot.

Tests: `python tests/test_recap2026.py` (about five minutes; it renders 1,440 frames). Without the song beside the code it makes a stand-in at the same tempo.
