# Creative assets: the library and how an agent selects from it

Branch `feature/creative-assets`, 2026-12-14. Ten assets in five collections,
drawn in code over the creator's own frames, with a registry an editing agent
reads and a gallery the founder can look at.

## Where things are

| What | Where |
| --- | --- |
| How each asset looks and moves | `web/frontend/src/creative/assetDraw.ts` |
| What each asset is, takes, suits and must avoid | `web/frontend/src/creative/registry.json` |
| The way in for an agent (Python) | `web/backend/creative.py` |
| The gallery | `web/frontend/creative-gallery.html` (dev server, `/creative-gallery.html`) |
| One still per asset | `design/creative-assets/previews/<id>.jpg`, `<id>.wide.jpg` |
| How the stills are made | `design/creative-assets/render_previews.py` |
| Tests | `tests/test_creative.py`, `web/frontend/src/creativeAssets.test.ts` |

## Why plain Canvas, and not HyperFrames, Motion Canvas or Remotion

The editor already has one rule for everything drawn over footage: a pure
function of time on a Canvas, called by the preview and by the export alike
(`overlayDraw.ts`, `graphicDraw.ts`). An asset written to that rule needs no
new renderer, no new dependency and no second code path that could disagree
with the first. So that is what these are.

- **Remotion** renders React through a headless browser and its licence asks
  companies above a small size to pay; it would be a second renderer beside
  the export.
- **Motion Canvas** is its own generator-based runtime and editor: good for
  authored explainers, but its scenes are programs, not data an agent can
  fill, and it would also be a second renderer.
- **HyperFrames** (HTML compositions rendered headless) is being wrapped as an
  optional engine on `claude/hyperframes-graphics`. Nothing here depends on
  it, and nothing here blocks it: an asset is a function of
  `(frame, seconds, parameters)`, which that engine could also call.

The licence and pricing notes above are from memory, not checked today.

## The five collections

Each has one palette, one pair of faces and one way of moving, written in
`registry.json` under `collections` (identity, typography, colours, spacing,
motion, `pair_with` = the editor's existing look / captions / transitions /
effect that go with it, and `avoid`). An asset may only use its own
collection's colours. **Pick one collection per video.**

| Collection | In one line | Assets |
| --- | --- | --- |
| NYC Editorial (`nyc`) | Magazine page: italic serif, tracked capitals, hairlines, one red square | `nyc.masthead`, `nyc.location` |
| Korean Minimal (`kr`) | Small light lowercase, thin leader lines, milk / oat / sage | `kr.subtitle`, `kr.note` |
| Digital Diary (`diary`) | A 2000s compact camera: amber seven-segment date, REC, corner marks | `diary.timestamp`, `diary.viewfinder` |
| Indie Film (`film`) | 35 mm scan and a small film's title card | `film.border`, `film.freeze` |
| Playful Gen Z (`genz`) | A marker on the screen, redrawn so it wobbles | `genz.arrow`, `genz.scribble` |

All faces are ones already bundled in `web/frontend/public/fonts` (OFL); the
date stamp is a seven-segment display drawn in code. No image files: every
doodle, border and mark is generated from points in `assetDraw.ts`.

## The registry (version 1)

`registry.json` → `assets[]`, one object per asset:

| Field | Meaning |
| --- | --- |
| `id`, `name`, `collection` | `"genz.arrow"`, `"Marker arrow"`, `"genz"` |
| `what` | What it is and how it moves, in a sentence |
| `preview` | `{still, gallery, at_s}`: a rendered still, the gallery anchor, the second the still was taken at |
| `covers` | Which items of the brief it answers |
| `life_s` | How long it is on when nobody says |
| `params[]` | `{key, type, label, default, options?, max?, min?, from?, note?}`. Types: `text`, `digits`, `choice`, `bool`, `number`, `point` (`{x, y}`, 0–1 from the top left, or null). `from` says where the words may come from |
| `moments[]` | Where in an edit it belongs: `opening`, `chapter`, `arrival`, `detail`, `person`, `talk`, `broll`, `ending`, `whole` |
| `use_when[]`, `not_when[]` | The recommended and the wrong editorial contexts, in words |
| `incompatible_with[]` | What it must never share the screen with (asset ids, sometimes with a condition) |
| `needs[]` | What must be known first: `point`, `steady_shot`, `held_frame`, `capture_time`, `creator_words` |
| `cost` | `{class, pictures}`: `held` / `stepped` / `every_frame`, and how many different pictures an export draws for one default use at 30 fps (computed by `assetDraw.picturesFor`, held to the code by a test) |
| `aspects[]` | `tall` (9:16), `wide` (16:9), `square` (1:1) |
| `framewide` | Covers the whole frame (can't be dragged) |

`existing_moves` lists what the brief asked for that the editor already does
through board ops (punch-ins, freeze frames, grain, transitions), and
`not_built` what is not there.

## The interface for an editing agent

```python
from web.backend import creative

creative.catalogue()                     # the registry
creative.for_model("kr")                 # the same, as text for a prompt

creative.select("detail", collection="genz", aspect="tall",
                have=["point", "steady_shot"], on_screen=["kr.subtitle"], cost="stepped")
# -> {"fits": [{id, name, what, why, not_when, params, life_s, cost}, ...],
#     "left_out": [{id, why, needs?}, ...]}

creative.check("kr.note", {"text": "Oat Latte", "point": {"x": 2, "y": 0.5}})
# -> (parameters that can be drawn, [a note per correction])

creative.place("genz.arrow", {"text": "this one!!", "point": {"x": 0.4, "y": 0.5}}, start=12.5)
# -> {"asset", "collection", "params", "start", "dur", "aspect", "notes"}
```

- `select` answers "what could go here": by moment, inside one collection,
  for a frame shape, given what is known (`have`) and what is already on
  screen. What doesn't fit is returned with the reason (`needs point`,
  `never with film.freeze`), so the agent can supply what is missing instead
  of guessing. It never decides *whether* a moment should have anything; most
  shouldn't.
- `check` makes any parameters drawable and says what it changed. It does not
  judge the words: they must come from the creator or the footage's own facts
  (`from` on each parameter says which).
- `place` returns the placement record. A renderer draws it with
  `drawAsset(ctx, W, H, placement.asset, placement.params, t - placement.start, placement.dur)`.
- Command line: `python -m web.backend.creative list | select <moment> [--collection id] [--have …] | check <id> '<json>' | prompt [collection]`.

## In a video (wired 2026-12-14)

An asset is one more piece of the editor's Graphic animations layer, so it
lives on the board, in the turn log, like every other graphic:

- **Board** (`web/backend/graphics.py`): piece `"asset"`, carrying `asset`
  (the id) and `params`. `add_graphic {piece: "asset", asset, params, start,
  dur?}`, `edit_graphic {graphic, params: {…}}` (only the keys given change),
  `drop_graphic`. Parameters are held to the registry by `creative.check` on
  the way in. It hangs off the shot under it, moves and goes with that shot,
  is undone like any turn, and a locked scene holds it as its graphics.
- **No words of its own.** The registry's defaults are the gallery's sample
  words. On the board a line nobody supplied is empty (`asset_params`); only
  the film border's edge print, which is decoration, keeps its default.
- **By hand**: the Graphics tab lists the five collections under the existing
  pieces; a tile puts that asset on at the playhead, filled from what the edit
  knows (`graphics.asset_words`: the video's name and days, the part's name
  and number, the place, the time filmed). Its words are retyped in the tab;
  one that points at something is dragged on the picture, which moves its
  point.
- **By an agent**: `POST /api/graphics {piece: "asset", asset, t, params?,
  dur?}` (one undoable turn; an unknown asset is a 409), or the same
  `add_graphic` op inside any turn of ops. `creative.place(...)` gives
  `asset`, `params`, `start`, `dur` in exactly those names.
- **Drawing**: `graphicDraw.drawGraphics` calls `drawAsset` for the seconds
  the asset has been on, so the preview and the export are the same code;
  `graphicsKey` uses `assetKey`, so an export draws a held title once and a
  marker line eight times a second, not every frame.
- **My resources** keeps which asset and how it is dressed (colour, corner,
  kind), never its words or its point.

Tests: `tests/test_creative_board.py`, and the last three in
`creativeAssets.test.ts` (the editor draws a placed asset exactly as the
asset draws itself; dragging moves the point; export cost).

## What is not done

- **Nothing selects for a video by itself yet.** An asset reaches a video
  only when someone puts it there (the Graphics tab, or the endpoint below).
  The creative director was left alone, as asked: wiring `creative.select`
  into Make is the next step and its owner's call.
- `select`'s `on_screen` knows assets, not captions. In the walk-through the
  masthead title shared the opening with Make's own title and the first stop
  line; whoever places one must pass over a moment that already has words.
- The gallery is a dev-server page; it is not in the production build.
- Not built: match-cut transitions, contact sheets and scrapbook pages (they
  need the creator's own stills laid out), kinetic word-by-word type, keyframed
  scale and position.
- Judged only over drawn stand-in scenes, by me, in stills and a few
  mid-animation frames. Not seen in motion by a person, not tried over real
  footage, and no contrast check against the picture behind (ink.py does that
  for captions; these rely on a soft dark edge).
- Hangul in Korean Minimal falls back to the system's Korean face.
- Every size, colour and timing is a prior.
