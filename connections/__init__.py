"""The connection engine: how two shots that have nothing to do with each
other can be joined so the join means something.

A shoot is unrelated clips and photographs. An editor finds the cut where a
line in one picture continues in the next, where a figure stands where the
last one stood, where a movement started in one place finishes in another.
This package looks for those joins in the footage itself and plans a whole
sequence around the ones that hold.

    frames.py    a shot as small frames at film rate (decoded once, cached)
    shape.py     what one frame is made of: lines, stripes, a figure, a frame
                 within the frame, where the lines converge, colour, layout
    flow.py      how the picture moves between two frames: pan, push, turn
    shot.py      one shot as an editor would describe it (`Rep`)
    search.py    which pairs are worth a close look (cheap, every pair)
    propose.py   the close look: frame by frame, several ideas per pair,
                 each with its seconds, its evidence and its fallback
    graph.py     shots and the connections between them, as a directed graph
    plan.py      a whole sequence from the graph, by the kind of story asked
    render.py    the plan as board operations the app and the export know
    report.py    the top connections side by side, as one page to look at

What holds everywhere:

- **Nothing is claimed that the frames do not show.** Every connection names
  the two source seconds it is about and the measurement behind it, and is
  scored against how often that measurement happens between pairs picked at
  random from the same shoot (`propose.null`). A connection that does not
  beat that is not proposed.
- **A plain cut is always a candidate** and wins whenever nothing stronger
  is there (`plan.py`).
- **Only what the export can draw is called feasible** (`render.CAN`); the
  rest says what is missing and what will be done instead.
- numpy only; ffmpeg by subprocess. The whole shoot is never decoded at
  film rate: only shots that made the shortlist (`search.py`).

Every threshold here is a prior, uncalibrated. `tests/test_connections.py`.
"""

VERSION = 1
