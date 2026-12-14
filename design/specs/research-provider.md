# Research provider: the JSON between the research engine and the director

2026-12-14. Version 1.

Two things are built apart and meet here:

- **The creative director** (`web/backend/cutplan.py`, branch
  `claude/finish-the-video`): plans one edit from one shoot.
- **The Creative Research Engine** (package `creative_research`, branch
  `feature/creative-research-engine`): studies reference videos and keeps
  a library of general editing patterns.

The director's side of the meeting is `web/backend/research.py`. It is
optional in both directions: the director plans the same way it did when
no provider is there, and the engine needs nothing from the editor.

## 1. The call

A provider is one function: **request (JSON object) → response (JSON
object)**. Plain dicts, lists, strings and numbers only.

    def retrieve_editing_patterns(request: dict) -> dict

How the director finds one, first match wins:

1. `research.use(fn)`: injected in code (tests, glue).
2. `$VIBECUT_RESEARCH_FILE`: a path to a response saved as JSON. The file
   is the answer whatever the request. This is how the two sides can be
   tried together today, before the engine's retrieval is finished.
3. `from creative_research import retrieve_editing_patterns`, when that
   package imports.

`VIBECUT_RESEARCH=0` switches it off.

What the provider can rely on, and must put up with:

- It is called at most once per Make, off the request thread, and only
  when a model is about to plan the cut. Not for a posted cut plan, and
  not for the free rules' edit.
- It gets a copy of the request; changing it changes nothing.
- It has **3 seconds**. No answer by then, an exception, another
  `version`, or an answer with no usable item all mean "no guidance": the
  reason goes in Make's trace (step `research`) and the director carries
  on. So the provider should answer from a library already on disk, and
  must not call a paid model or the network inside this call.
- It should rank: only the first **4 items of each section** are used, in
  the order given, and the whole is cut to about 2,600 characters.

## 2. The request

Only general facts about what is being planned. No clip names, places,
words said, times of day or frames: the engine never sees the creator's
project.

```json
{
  "version": 1,
  "video": {
    "format": "tall",
    "target_s": 60.0,
    "pace": "calm",
    "kind": "day",
    "look": "cozy",
    "has_reference": false
  },
  "footage": {
    "clips": 41,
    "seconds_filmed": 612.4,
    "talking_share": 0.31,
    "people_share": 0.54,
    "labels": ["food", "street", "people", "sky"]
  },
  "want": ["narrative_strategies", "editing_patterns", "pacing", "audio", "typography", "anti_patterns"],
  "max_items": 4
}
```

| Field | Meaning |
| --- | --- |
| `video.format` | `short` (vertical, up to 90 s), `tall` (vertical vlog), `wide` (16:9 vlog) |
| `video.target_s` | about how long the video should be |
| `video.pace` | the shoot's tempo as read by the app: `quick`, `steady`, `calm`, or `balanced` when unread |
| `video.kind` | what sort of video the shoot looks like (the app's own guess: a day, a trip, an event, other); free text, may be `other` |
| `video.look` | the look picked, or null |
| `video.has_reference` | true when the creator also gave reference reels for this video (their measurements reach the director separately) |
| `footage.clips`, `seconds_filmed` | how much was filmed |
| `footage.talking_share` | share of the filmed seconds in clips where a voice is heard, 0–1 |
| `footage.people_share` | share of clips with a face in them, 0–1 |
| `footage.labels` | up to 8 of the commonest things the phone sees in the shoot, most common first |
| `want` | the sections asked for; leave the others out or empty |
| `max_items` | how many items of a section will be used |

New fields may be added to the request without a new version; a provider
ignores what it doesn't know.

## 3. The response

```json
{
  "version": 1,
  "library": {"id": "vlogs-2026-12", "updated": "2026-12-14", "references": 40, "creators": 22},
  "narrative_strategies": [
    {
      "id": "ns-open-on-payoff",
      "name": "Open on the payoff",
      "guidance": "Show a glimpse of the day's best moment first, then go back to the start.",
      "when": "one moment clearly outranks the rest",
      "why": "gives a reason to keep watching",
      "evidence": {"references": 12, "creators": 9},
      "confidence": 0.8
    }
  ],
  "editing_patterns": [
    {
      "name": "Sound runs on",
      "guidance": "Let a spoken line continue over the next picture.",
      "when": "someone talks to the lens and the next shot shows what they mean"
    }
  ],
  "pacing": [
    {"guidance": "Hold talk for its sentence; b-roll about two seconds.", "numbers": {"broll_s": 2.2, "talk_s": 3.2}}
  ],
  "audio": [
    {"guidance": "Music steps out under a spoken line and comes back on the next b-roll."}
  ],
  "typography": [
    {"guidance": "Few words, small and low; a place named once."}
  ],
  "anti_patterns": [
    {
      "name": "Wall of music",
      "guidance": "One music level under everything.",
      "instead": "duck it under talk, let it rise at a scene change"
    }
  ]
}
```

Every section is a list of **items**. An item is an object (a bare string
is read as its `guidance`):

| Field | Required | Meaning |
| --- | --- | --- |
| `guidance` | yes | what to do, one or two plain sentences (for `anti_patterns`: what to avoid). Up to 320 characters are kept. An item without it is dropped. |
| `when` | for `editing_patterns`, strongly wanted | the situation it applies to, in terms of what footage has (someone talking to the lens, a laugh, a move, a change of place). This is what makes a pattern *conditional*: the director is told to use an item only where the footage has its situation. |
| `name` | no | a short name |
| `why` | no | what it does for the viewer |
| `instead` | no, `anti_patterns` only | what to do in its place |
| `evidence` | no | `{"references": n, "creators": n}`: how many studied videos and creators it was seen in. Shown to the director as "seen in 12 videos by 9 creators". |
| `confidence` | no | 0–1; kept in the trace, not shown |
| `numbers` | no | up to 6 named numbers behind the guidance (seconds, shares); kept in the trace. Put any number the director should read into `guidance` itself. |
| `id` | no | the pattern's id in the library, for tracing an edit back to it |

`library` is optional and only for the trace. Unknown fields are ignored.

The six sections: `narrative_strategies` (ways to tell this kind of
video), `editing_patterns` (conditional patterns), `pacing`, `audio`
(sound and music treatment), `typography` (words on screen),
`anti_patterns` (what to avoid).

## 4. What the director does with it

`research.text` writes the items into the director's package, after the
footage's own description, under a heading that says they are
recommendations for the situations they name and that the footage, what
the creator said and the rules of the cut outrank them. Nothing else
reads them: the checks that hold a plan to the footage
(`cutplan.check`), the product's own rules for captions and fonts, and
the free rules' edit are unchanged. Make's trace records whether guidance
was used, from where, from which library and how many items of each
section.

Rules for what a provider may return, from the project's own:

- **Text and numbers only.** No reference's frames, no creator's own
  words or caption lines, no font names to be rendered (naming a class of
  lettering, "thin widely spaced capitals", is fine).
- **General, not a timeline.** A pattern says what editors do in a
  situation; it never lists a reference's cuts to be copied.
- **No promise of "beautiful".** Guidance is about craft.

## 5. Trying it

    VIBECUT_RESEARCH_FILE=/path/to/response.json  …start the app…
    GET /api/make/package      → "research": {"used": true, "source": …, "items": {…}}

`tests/test_research.py` runs the director with no provider, a good one,
one that raises, one that hangs, another version and nonsense.

## 6. Changes

A change that breaks a reader of version 1 takes a new `version`; the
director refuses a version it doesn't know (no guidance, said in the
trace) rather than guessing.
