# The AI Story Director: audit, gaps and plan

2026-11-30. The user's brief, "VibeCut — AI Story Director & Personalized
Agentic Video Editor" (20 sections; kept in the session it was pasted in),
asks for an audit of the repo against it, a prioritised plan, and one
end-to-end slice before anything is widened. This is the audit and the
plan. The slice built the same day is section 5.

Read with `CLAUDE.md` (what exists, feature by feature) and
`design/research/10-uniqueness-2026-10.md` (where the product stands).

## 1. The architecture as it stands

One Python backend (FastAPI, numpy, ffmpeg by subprocess) and one React
app. Nothing is restructured for this brief; it fits what is there.

- **The project state is already structured and versioned.** A project is
  its clips (index ids), a **turn log** of validated operations, the brief,
  and events (`projects.py`). The storyboard is never stored: it is the
  replay of the log (`board.Session`). Undo is a flag on a turn. So a
  "version" is the log's ids and which are undone; `session.version`
  (`app._version`) now names it.
- **The model never touches video.** A chat answer is a list of ops from a
  fixed schema (`board.OPS`), checked against the board before it lands;
  the diff is computed, not reported (`llm.interpret`, `llm.expand`). This
  is the brief's "structured editing operations", already the rule.
- **A source clip and its use in the edit are separate.** A board entry is
  `{id: clip:shot, start, end, …}` with its own key; the same shot can sit
  on the board more than once (`duplicate_shot`, a split).
- **Layers the brief names, and where they live:** media understanding
  (`indexer`, `vision`, `sound`, `places`, `worth`), style analysis
  (`cutgrammar/style`, `reference`, `vibes`, `recipes`), story planning
  (`make`, `vlog`, `house`, `story` with a key), voiceover alignment
  (`voiceover`), creative direction (`looks`, `overlays`, `graphics`,
  `effects`, `transitions`), the editing agent (`llm` → `board`), rendering
  (`export`, `audiomix`; preview and export share one mixer and one
  drawing function), preference learning (`defaults`, `habits`,
  `preferences`, `captionmem`, `songs`, `taste`, mirrored by `cloud`).
  They are modules in one process, which is the simplest thing that works.

## 2. The brief, section by section

**Has** = built and tested. **Part** = some of it. **No** = not there.

| § | The brief asks for | State | What exists | The gap |
| --- | --- | --- | --- | --- |
| 4 | Many files in, sorted by capture time | Has | home drop, `indexer`, chronological everywhere | photos and loose audio are not taken as source |
| 4 | Semantic understanding | Part | labels, faces and gaze, voice / music / laughter per second, GPS place names, shake, look-alikes, worth | no written descriptions, no search box (research 09 #4) |
| 4 | Scene grouping | Has | `brief.spots` (a place, twenty minutes), `vlog.scenes` | scenes had no names a person would use; `director.scenes` gives them one |
| 5.1 | Learn a style from references | Has | file or link (yt-dlp), `style.learn`: pace, arc, joins, look, words on screen, opening, ending, music feel | mood boards, screenshots and typography references are not read |
| 5.2 | Aesthetic features | Part | colour, rhythm, text band / hold / caps, beat sync, ending | font identity (by rule: recognising a font is not a licence to draw it), illustration and sticker style |
| 5.3 | An editable Creative DNA profile | Part | recipes ("Cut it like"), vibes, the profile page's habits, caption voice and defaults | **no one page that shows it all as traits to approve, reject, turn up or down; no named profiles ("my Sunday vlog")** |
| 5.4 | Apply it everywhere | Part | a recipe dresses a Make (frame, look, captions, joins, effect, music) | no "knows when not to add" check beyond each feature being opt-in |
| 6 | A director who asks about the story | **Built today, rules only** | — | a model that holds a free conversation |
| 7 | Video-assisted conversation | **Built today** | — | see section 5 |
| 7.4 | Conversation mapped to scenes, clips, seconds; said vs inferred kept apart | **Built today** | — | — |
| 8.1 | Voiceover: record, upload, transcribe, align, captions, ducking | Has | `voiceover.py`, hold to record, heard on this Mac, strips, heard captions | narration recorded *before* a cut exists only as a dropped file |
| 8.2 | Conversation to voiceover, with consent | **Built today** | — | trim or re-record one answer in place |
| 8.3 | Guided recording, teleprompter | No | — | scene-by-scene prompts with the footage playing |
| 8.4 | Voiceover editing by request | Part | `talk.py` cuts pauses, fillers and retakes for talking-head footage | not wired to a voiceover strip |
| 9 | Scene storyboard, drag and drop | **Built 2026-11-30** (section 6) | a Scenes view one click from the timeline: named cards, what each is for, reorder, split, join, lock | cards are not yet on the Watch screen; scene notes she types on a card |
| 9.3 | Chronological or director's order | Has | time / place / subject stories; hook-first Make; AI chapters with a key | — |
| 10 | Automatic first cut | Has | Make: picks, order, music, beat, captions, look, joins, hook, ending | — |
| 11 | Edit by talking, at four levels | Part | whole video, a shot, the paused moment (`moment.py`) | **no time-range selection**: a stretch across shots can't be named |
| 11.2 | Targeted, undoable, comparable | Has | ops only, one turn each, undo / redo, diff per turn | no side-by-side before / after player |
| 12 | Proactive suggestions | Part | Check my cut, the AI's own check, "From what you did" | not offered unprompted at the moment they apply |
| 13 | Workspace | Has | Media, preview, timeline, inspector, AI Edit, voiceover | a Creative DNA panel; the storyboard as a first-class view |
| 14 | Memory that the creator controls | Has | four layers, each visible with a switch | named profiles |
| 15 | Versioned state, validated ops | Has | above | — |
| 16 | Privacy, consent, authorship | Has | local-first, nothing generated, price before spend | consent for conversational audio is new today |
| 19 | Metrics | Part | `launchlog`: completion, verdict, cost, shares | guided vs unguided is recordable from today (`make` event carries the talk) |

## 3. Where the brief and the standing decisions disagree

Each is a decision of the user's, recorded in `CLAUDE.md`. None blocks the
slice; each needs a yes before the work that crosses it.

1. **"We'll edit it in your style" against "no amateur tells".** The
   promise in `CLAUDE.md` is deliberately the smaller one, and the landing
   page keeps to it. The brief's line promises taste. The copy was left
   alone.
2. **Generated illustrations and graphics.** The brief wants original
   graphic assets generated. The non-goal is that the viewer sees only
   frames the creator filmed; the ten graphic pieces are drawn in code and
   say only what the edit knows. An image model would be a new decision,
   with cost and with the AI label the product has so far avoided needing.
3. **Voiceover as a foundation.** The non-goal "no transcript dependency"
   was amended twice to allow opt-in narration. The Director keeps to
   that: a talk is optional, "Surprise me" is one tap, and nothing on the
   default path waits for words.
4. **Thresholds are still guesses.** The rule that matters most is to
   calibrate before acting on measurements. The Director adds priors of
   its own (how much a highlight is worth). They are marked, and the talk
   is the creator's own word, which is the one input that isn't a guess.
5. **A model that converses.** The brief's Director talks freely. Today's
   asks from rules and reads answers from a short word table, because no
   model path in this repo has yet been run live and a conversation that
   costs money per turn needs the price-first rule designed in.

## 4. The plan

In order. Each is one slice that ends in something a creator can use.

**P0, the brief's core**

1. **The Director's talk** — built, section 5.
2. **Select a stretch of time, then say what to change.** Drag a range on
   the timeline; the chat's chip reads "0:12–0:18 · dance rehearsal"; the
   request carries the shots under it with their source seconds, the
   captions, strips and scene, and the project's version. `timeline.py`
   gets the mapping, `ChatReq` the range, the ops stay the ops.
3. **Creative DNA, one page.** Everything already learnt (a reference's
   traits, recipes, habits, caption voice, defaults, music taste) as traits
   with approve / reject / more / less, each naming its evidence; save a
   set under a name; pick one at Make. Mostly a view over stores that
   exist; `apply_style` already takes a list of traits, which is "the
   transitions from this one, the colours from that one".
4. **The storyboard as the shared workspace** — built, section 6. Scenes
   by the names the Director gave them, what each is for (from the talk),
   a lock that a later Make or chat edit respects, and the level brought
   out from behind "Other stories".

**P1**

5. A model-run Director: free follow-up questions, answers read by the
   model, priced before it speaks, on the same facts and the same effects.
6. Guided recording: a scene plays, a prompt shows, hold to talk; the take
   lands on that scene.
7. Voiceover editing by request (pauses, fillers, shorter), through
   `talk.py`'s rules onto a strip.
8. Suggestions at the moment they apply ("your narration says coffee, the
   picture is the campus").
9. The Director's facts into caption memory and habits, so the second
   video starts knowing what the first was told.

**P2** — real-time voice, generated graphics (decision 2), cross-project
story models.

## 5. What was built on 2026-11-30

**The Director** (`web/backend/director.py`, `/api/director…`,
`Director.tsx`, `tests/test_director.py`). After "Looks good" and before
the two picks:

- It says what the footage looks like and offers three ways on: talk it
  through, tell the story, or surprise me.
- **Talk it through** shows at most four moments, each as a few seconds of
  the clip on a loop, with one question, why it is being asked, suggested
  answers to tap, a box for her own words, and hold to talk. Any can be
  skipped. The questions come from what was measured: the strongest
  moment, a laugh, something filmed once, the most footage, the last
  thing filmed.
- **What she says is kept as hers**, tied to the scene, its clips and the
  seconds shown. What the rules read into free words is marked as read,
  shown, and hers to take back.
- **It changes the cut.** A highlight opens the video and gets more of
  the picks. A scene she says to leave out is left out of this video and
  stays in Media. A short line goes on screen at that scene as typed. A
  quiet ending holds its last shot with no words. What her story names
  gets a small push. With the AI switch on, the story planner is given
  all of it as her words.
- **Her voice needs her yes.** A spoken answer is heard on this Mac, read
  back as words to confirm, and kept in the project's folder. It is in the
  video only after she ticks it for that answer, and then as its own turn
  she can undo. Forgetting an answer deletes its recording.
- The talk is kept with the project, can be reopened from the name menu,
  and each Make records what talk was behind it.

**Verified**: the test builds a day of eight clips and checks each effect
against a control (the same Make with no talk); the consent path is
checked with a spoken answer made by the Mac's own voice; the app was
walked through from the opening line to a made video
(`design/eval/2026-11-30-director-*.jpg`).

**Not verified, not built**

- No model was involved, so nothing here is "AI" in the sense the brief
  means in section 6. With the switch on, her words reach the story
  planner's prompt; that path has stand-in tests only.
- The microphone path in a real browser: the Browser pane blocks the mic,
  as with hold-to-record. The endpoint was exercised with a recorded file.
- An approved recording is placed where its scene starts. The scene is
  not stretched to fit it; a long answer runs on over the next scene.
- Her lines from the talk are not yet remembered for the next video.
- Every number (four questions, the highlight's weight and lift, the
  ending's hold) is a prior.
- `tests/test_story.py` has one failing check that predates this work
  ("the look lands as its own turn after the video").


## 6. The storyboard, built on 2026-11-30

Plan item 4 (`web/backend/scenes.py`, `board.SCENE_OPS`, `Scenes.tsx`,
`tests/test_scene_lock.py`; the standing note is in `CLAUDE.md`).

- **A Scenes view, one click from the timeline.** A Timeline · Scenes
  switch above the timeline. One card per part of the board as it is: its
  name, where it starts, its seconds, its shots' pictures, the words on
  screen, whether her voice plays over it, and what it is for. The cards
  are read from the board on every request, so a change anywhere shows on
  them without a reload, and the test checks that cards and timeline
  describe one board before and after a move.
- **What a scene is for is only ever hers**: her words from the talk, or
  the answer she tapped. Where she said nothing, the card says nothing.
- **One name per scene.** A Make gives its parts the Director's names for
  their scenes on the board itself, so the card, the timeline, History and
  the chat's view agree. A part named another way is offered the
  Director's name as one click.
- **A lock** (`lock_scene`, an op, undone like any turn). Enforced where
  every op lands: a locked part's shots, order, trims, name, words and
  place are not changed by a chat answer (skipped, with the reason), the
  Length slider, Smoother cuts, a new song's beat, the repeat check, or a
  new Make (which keeps the locked scenes as they were and cuts the rest
  around them, or says it couldn't and changes nothing). A hand edit
  inside a locked scene asks first.
- **Split a scene at a shot, join two neighbours** (`split_beat`,
  `merge_beats`), as ops.

**Verified**: `tests/test_scene_lock.py`: each of those edits against a
control (the same edit with the scene unlocked, or on an unlocked part
beside it) on a four-part board, and through the app on eight clips
(cards against the timeline, a chat answer, a hand edit, the Length
slider, Make again, split and join). Frontend typecheck clean. Walked
through in the app: the cards, a lock, click to go there, the "locked,
change it anyway?" question, Length and Make again around a lock
(`design/eval/2026-11-30-scenes-*.jpg`).

**Not verified, not built**

- Only synthetic clips were used: the Director can name their scenes by
  the hour only, so the names a person would use ("Pottery class") were
  seen in tests with stand-in scenes and on one test clip set, not on a
  real shoot.
- Dragging a card was not driven by hand in the Browser pane; `move_beat`
  from the same handler is tested through the API.
- After a Make around a locked scene, the cuts that follow it were fitted
  to the beat without it: they sit on the beat only if the locked scene is
  a whole number of beats long. Nothing re-fits them.
- A new Make leaves the locked scenes' whole clips alone, not only the
  seconds they use, so other moments of those clips can't appear elsewhere.
- Other machine turns (a clip moved between the piles, the Watch screen's
  cut / longer, the Captions switch, the tempo button, Other stories,
  Remix, the talking-head cut) meet the lock at the board and report what
  was skipped; they do not ask first, and they were not each walked.
- The lock holds the scene, not its dress: the look, the music, a shot's
  volume, effect or colour can still change under it. That line is a
  first guess.
- The Scenes view is in the editor, not on the Watch screen.
- The branch now holds `origin/main` too (Voiceover #58, colour /
  stabilise #60, recent videos #61), through the one resolution of that
  merge the Creative DNA session made (commit 12f2924: both voiceovers
  kept). On the merged code a take recorded over the video shows on its
  scene's card and rides with a locked scene through a new Make, and a
  teaser and hook stay in front of a carried scene; a Make with a teaser
  around a locked scene was run by the test, not looked at in the app.
