# Reference knowledge for the creative director: the JSON interface (v1)

For the Creative Research Engine (`feature/creative-research-engine`) and
anything else that wants to advise the director. Code: `web/backend/knowledge.py`.
Consumers: `web/backend/direct.py` (the rules director) and `cutplan.ask`
(a model that directs, through `direct.brief_for`).

The director works with no provider. Everything below is optional and is
treated as a recommendation: numbers are clamped, text is only ever shown to
a model, nothing is executed.

## The query the director sends

```json
{"direction": "personality | cinematic | dayreel | chaotic | minimal",
 "format": "short | tall | wide",
 "seconds": 60.0,
 "footage": {"clips": 42, "talk_clips": 9, "laughs": 2}}
```

`footage` is there so a provider can return patterns whose condition holds
for this shoot. More keys may be added; ignore what you don't know.

## The answer

```json
{"version": 1,
 "source": "shown in the Make trace and the reply",
 "narrative_strategies": [{"id": "cold-open-line", "text": "Open on a line that raises a question", "when": "someone talks to the lens"}],
 "patterns":      [{"id": "l-cut-talk", "text": "Let her voice run over the next cutaway", "when": "talk followed by b-roll"}],
 "anti_patterns": [{"id": "even-lengths", "text": "Never give every shot the same length"}],
 "pacing":     {"broll_s": [1.2, 2.4], "talk_max_s": 9, "talk_share": 0.6, "opening_s": 2.5},
 "audio":      {"music_gain": 0.4, "music_from": "start | after_open", "music_out_on_talk": false, "ambience": true},
 "typography": {"words": "none | said | scene", "words_per_scene": 2}}
```

| Key | Used by the rules director | Used by a model director |
| --- | --- | --- |
| `pacing.broll_s` | length range of shots with no talk | via the brief |
| `pacing.talk_max_s`, `talk_share` | longest piece of talk kept; talk's share of the video | via the brief |
| `pacing.opening_s` | how long an opening on movement runs | no |
| `audio.*` | music level, whether it enters after the opening, leaves under talk; whether quiet shots keep their own sound | no |
| `typography.*` | which words go on screen (`said` = her own short spoken lines, `scene` = one line per stop) and how many per scene | no |
| `narrative_strategies`, `patterns`, `anti_patterns` | **not executed** (text) | appended to the prompt as recommendations |

Limits (anything outside is clamped or dropped): at most 8 items per list,
240 characters each; `broll_s` 0.4–12 s; `talk_max_s` 2–30; `talk_share`
0–0.9; `opening_s` 0.8–8; `music_gain` 0.1–0.8; `words_per_scene` 0–4.

## Four ways to provide it (first that answers wins)

1. In process: `knowledge.set_provider(fn)` with `fn(query) -> dict | None`.
2. A file: `VIBECUT_KNOWLEDGE=/path/knowledge.json`, or
   `design/research/references/knowledge.json`. Either one answer, or
   `{"version": 1, "source": "...", "directions": {"personality": {…}, "*": {…}}}`
   (`*` applies to every direction; the named one lies over it).
3. The research engine's own library, with no glue code: when the package
   `creative_research` (branch `feature/creative-research-engine`) is in the
   tree and its library is not empty, `knowledge._from_research` calls
   `retrieve_editing_patterns` and passes its picks on as text
   (`scene_strategy` → narrative strategies, the rest → patterns, its
   anti-patterns as they are; a pattern whose `vibecut.capability` is
   `cannot` or `unknown` is left out). Reads the library on disk only. Tried
   against that branch's seeded library (version 1): 5 patterns and 7
   anti-patterns for a personality vlog. **Needs from that branch:**
   `creative_research/config.default.json` and `library/library.json` are
   untracked there (the repo's `*.json` ignore rule), so a fresh checkout has
   an empty library and `library init` fails; they need `git add -f`.
4. Built in: pacing from `design/research/references/*-creator-references.json`
   (`by_kind.<kind>.shots.p25_s / p75_s`).

A provider that raises, returns nothing, or returns the wrong shape is the
same as no provider. Never include a reference's frames, audio or words.

## Not in v1

Per-pattern machine actions (a pattern that names board ops). Today a
pattern reaches only a model's prompt; the rules director has its own
conditional moves (`direct._dress`). If the research engine wants a pattern
executed by rules, propose the fields and bump `version`.
