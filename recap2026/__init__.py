"""VibeCut 2026 recap: a 9:16 seasonal recap cut to the provided track.

One local command (`python -m recap2026 --media DIR --out DIR`) reads a folder
of clips, finds the cut at the first kick whose movement carries across two
different recordings, renders an 8 second proof of it and of the runner-up,
then a 32 second draft on the whole track: a passage through a tracked mirror
or window where one can be followed, one uncut take with its own sound while
the music stops, and a loop whose last and first frames were filmed next to
each other.

Reused from the app: how a file is probed and its colour read
(cutgrammar/media.py, export.colour_of and _to_one), the looks
(web/backend/looks.py), reading, stretching and limiting sound
(web/backend/audiomix.py), and the sound classifier and recogniser where the
Mac has them. `project.py` saves the cut as an ordinary VibeCut project.
Nothing in the app is changed. README.md has the commands and the limits.
"""

FPS = 30
BPM = 120
BEAT_FRAMES = 15          # one beat of 120 BPM at 30 fps
SIZE = {"w": 1080, "h": 1920}
