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
| 5.3 | An editable Creative DNA profile | **Built 2026-11-30** | Your style (`dna.py`, `#/style`): every store as traits to approve, refuse, turn up or down, for a video or for good; named styles | section 5b |
| 5.4 | Apply it everywhere | Part | a recipe or a named style dresses a Make; `dna.restrain` / `adds` is the "knows when not to add" check | applied at Make only: chat edits and hand edits don't consult it |
| 6 | A director who asks about the story | **Built today**: rules, and with AI at an agreed price | — | the model picks no moments and opens no topics of its own; not yet run live |
| 7 | Video-assisted conversation | **Built today** | — | see section 5 |
| 7.4 | Conversation mapped to scenes, clips, seconds; said vs inferred kept apart | **Built today** | — | — |
| 8.1 | Voiceover: record, upload, transcribe, align, captions, ducking | Has | `voiceover.py`, hold to record, heard on this Mac, strips, heard captions | narration recorded *before* a cut exists only as a dropped file |
| 8.2 | Conversation to voiceover, with consent | **Built today** | — | trim or re-record one answer in place |
| 8.3 | Guided recording, teleprompter | No | — | scene-by-scene prompts with the footage playing |
| 8.4 | Voiceover editing by request | Part | `talk.py` cuts pauses, fillers and retakes for talking-head footage | not wired to a voiceover strip |
| 9 | Scene storyboard, drag and drop | **Built 2026-11-30** (section 5d) | a Scenes view one click from the timeline: named cards, what each is for, reorder, split, join, lock | cards are not yet on the Watch screen; scene notes she types on a card |
| 9.3 | Chronological or director's order | Has | time / place / subject stories; hook-first Make; AI chapters with a key | — |
| 10 | Automatic first cut | Has | Make: picks, order, music, beat, captions, look, joins, hook, ending | — |
| 11 | Edit by talking, at four levels | Has (section 5c) | whole video, a shot, the paused moment (`moment.py`), a stretch of time (`stretch.py`) | the stretch path has not met a live model |
| 11.2 | Targeted, undoable, comparable | Has | ops only, one turn each, undo / redo, diff per turn | no side-by-side before / after player |
| 12 | Proactive suggestions | Part | Check my cut, the AI's own check, "From what you did" | not offered unprompted at the moment they apply |
| 13 | Workspace | Has | Media, preview, timeline, inspector, AI Edit, voiceover | a Creative DNA panel; the storyboard as a first-class view |
| 14 | Memory that the creator controls | Has | four layers, each visible with a switch; one page over all of them, with Reset and Delete everything | — |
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
2. **Select a stretch of time, then say what to change** — built, section 5d.
   Drag a range on the timeline; the chat's chip reads "Editing 0:12–0:18 ·
   dance rehearsal"; the request carries the shots under it with their
   source seconds, the captions, strips and scene, and the project's
   version. `timeline.py` has the mapping, `ChatReq` the range, the ops
   stay the ops.
3. **Creative DNA, one page** — built 2026-11-30, section 5b. Everything already learnt (a reference's
   traits, recipes, habits, caption voice, defaults, music taste) as traits
   with approve / reject / more / less, each naming its evidence; save a
   set under a name; pick one at Make. Mostly a view over stores that
   exist; `apply_style` already takes a list of traits, which is "the
   transitions from this one, the colours from that one".
4. **The storyboard as the shared workspace** — built, section 5d. Scenes
   by the names the Director gave them, what each is for (from the talk),
   a lock that a later Make or chat edit respects, and the level brought
   out from behind "Other stories".

**P1**

5. A model-run Director: free follow-up questions, answers read by the
   model, priced before it speaks, on the same facts and the same effects.
   **Built 2026-11-30** (the user: "Yes, priced first"), see section 5.
   Still to do: run it against the live model and judge its questions.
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

**With AI, priced first** (the same day, on the user's yes;
`tests/test_director_ai.py`). The opening's cards show what a talk read by
AI costs before anything is sent, about a cent an answer and a most for
the whole of it, and picking a card is the yes to at most that. Then an
answer in words is read by the model for what it means, it may pick a few
of her own words for the screen, and it may ask one more thing about what
she said, once per moment. Told the whole story, it finds which scene each
part is about. It is held in code: her tap outranks its reading, a line
must be word for word hers, its reading is marked as AI's and hers to take
back. Only her words and each scene's time, place and labels are sent: no
picture, no recording. Every call's cost is kept with the video; when the
agreed amount is used up, or AI is off or unreachable, the rules read
instead and she is told.

**Verified**: the test builds a day of eight clips and checks each effect
against a control (the same Make with no talk); the consent path is
checked with a spoken answer made by the Mac's own voice; the app was
walked through from the opening line to a made video
(`design/eval/2026-11-30-director-*.jpg`).

**Not verified, not built**

- The model path has only been run against stand-in replies (the tests,
  and a stand-in server for the walk-through). What a real model asks and
  how well it reads an answer is unjudged, and the price rests on a guess
  at how much it thinks per answer; the real cost is read from each reply.
- The model does not choose which moments to ask about or open a topic of
  its own: measurement picks the moments, it follows up on her answers.
- With the switch on, her words also reach the story planner's prompt at
  Make; that path has stand-in tests only.
- The microphone path in a real browser: the Browser pane blocks the mic,
  as with hold-to-record. The endpoint was exercised with a recorded file.
- An approved recording is placed where its scene starts. The scene is
  not stretched to fit it; a long answer runs on over the next scene.
- Her lines from the talk are not yet remembered for the next video.
- Every number (four questions, the highlight's weight and lift, the
  ending's hold) is a prior.
- `tests/test_story.py` has one failing check that predates this work
  ("the look lands as its own turn after the video").

## 5b. What was built on 2026-11-30, second slice: Your style

Plan item 3 (the brief's section 5). `web/backend/dna.py`, `dna_api.py`,
`YourStyle.tsx` (`#/style`), `tests/test_dna.py`. The UI says "Your style";
"Creative DNA" is the brief's word and stays out of the app.

- **One list of traits, read from the stores that act.** A learnt reel's
  traits, the library's vibes, recipes, the remembered picks, habits, the
  confirmed rules, the caption voice and the song taste, each as one plain
  line with where it came from, in the brief's groups (colour, rhythm,
  words, motion, sound, story). Nothing is copied out of a store; only the
  creator's answers and the named styles are new data.
- **How well a thing is known is said.** Seen once (one reel), Not sure yet
  (a set of reels, a pick made once), Yours (saved, confirmed, repeated, or
  said yes to for good). What a reel showed is not applied until a yes.
- **Answers.** Yes, no, a little less or more (only where there is such a
  knob), this video or always. A no goes through to the thing's own switch
  and is not offered again; it stays listed under what was refused.
- **Mixing.** The colours from one reel, the pace from a recipe, the
  transitions from another reel: one supplier per kind, composed into one
  fingerprint overlay and one borrowed-style op on the Make turn.
- **Named styles**, picked in the two picks beside "Cut it like", applied
  in the Make turn (one Undo), kept as a snapshot.
- **Restraint.** A style of no words and plain cuts has nothing added to
  it; `dna.adds` counts what a board has had added, and the test compares
  the same Make with and without the style.
- **Reset** and **Delete everything VibeCut has learnt**, both on the page.

**Verified**: `tests/test_dna.py` (every claim against a control, unit and
through the API with synthetic clips); the page, the pick and a Make in a
named style walked through in the app on a scratch cache
(`design/eval/2026-11-30-your-style-page.jpg`, `-pick.jpg`); Delete
everything pressed there.

**Not verified, not built**

- Not tried on real footage, on reels really learnt from links, or on the
  creator's own cache (the walk-through's reels are fixtures written in the
  shape `style.learn` gives).
- The Supabase mirror of kind `dna` is tested through `absorb` with
  stand-in rows only; migration 0003 has not been run against a database.
- A style is consulted at Make. A chat edit, a hand edit, the Music
  switch's beat snap and "Which do you like better?" don't ask it; the beat
  snap replaces the board's one borrowed-style slot, grade included.
- A reel's picture: a reel has a colour swatch and no frame (nothing of a
  reel is kept but numbers); a recipe shows a frame of its video only once
  that video was exported.
- The profile page still has its own "What VibeCut has learned about you"
  and "Your caption voice" sections; they and this page read the same
  stores, so they agree, but the page is now the fuller of the two.
- Left out on purpose (open decisions, section 3): identifying a reel's
  typeface, mood boards and screenshots as references, generated graphics.
- Every number (`NO_WORDS`, `FEW_WORDS`, the three strengths, "all motion
  traits plain means nothing is added") is a prior.
- `tests/test_restyle.py` has one failing check that predates this work
  and is on `main` too ("the export is exactly as long as the timeline");
  `tests/test_director.py` reads the board straight after a Make without
  waiting for the turn to land and fails now and then.

## 5c. The storyboard, built on 2026-11-30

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
- As first built the lock held the scene, not its dress (the look, the
  music, a shot's volume, effect or colour could still change under it).
  Since the integration (section 5e) a lock holds the whole scene by
  default, and the narrower lock is one click on the card.
- The Scenes view is in the editor, not on the Watch screen.
- The branch now holds `origin/main` too (Voiceover #58, colour /
  stabilise #60, recent videos #61), through the one resolution of that
  merge the Creative DNA session made (commit 12f2924: both voiceovers
  kept). On the merged code a take recorded over the video shows on its
  scene's card and rides with a locked scene through a new Make, and a
  teaser and hook stay in front of a carried scene; a Make with a teaser
  around a locked scene was run by the test, not looked at in the app.

## 5d. The time-range level (plan item 2), built 2026-11-30

**A stretch of time** (`timeline.under`, `web/backend/stretch.py`,
`/api/range`, `ChatReq.range` + `version`; `Timeline.tsx`, `Chat.tsx`,
`Inspector.tsx`; `tests/test_time_range.py`).

- **Selecting.** Hold Shift and drag along the timeline's ruler, or mark I
  and O. The stretch is a band through every lane; the chat's chip reads
  "Editing 0:12–0:18 · <scene>" (two scenes: "Morning to Evening"). Escape,
  "Whole video" or a plain click on the ruler lets it go. A paused playhead
  with no stretch is as before (the shot chip, Chat on pause).
- **The mapping.** `timeline.under(board, a, b)` returns each shot piece
  under the stretch with its board key, clip id and the source seconds it
  shows there, the scenes, the captions and graphics on screen, the sound
  strips and recorded voice sounding, the music and which seconds of the
  song, and whether the stretch cuts through a shot (with the cuts that
  would isolate it). Speed and backwards are counted; a held frame is one
  frame; an empty space is taken whole.
- **The change.** No op was added to the board. A change on a stretch is
  `split` at both ends, then `set_shot` on the pieces between (speed, sound,
  an effect, colour, reverse), or `drop_range`, or `add_overlay` over it:
  one turn, one Undo. The chat model answers with one `stretch` object
  beside its ops; its other ops are validated as before.
- **What reached outside is said**, read off the boards before and after:
  everything after starts later or earlier, the music and sound strips
  stayed where they were, a shot outside the stretch changed, the look is
  one for the whole video.
- **The version.** A stretch names seconds of one state of the edit
  (`session.version.rev`). Sent against another, or answered after the edit
  moved on while the model thought, it is refused in a plain sentence and
  nothing changes.
- **Without a model** the stretch still selects, and Speed, Mute, Cut out,
  an effect, colour and "Add a caption over 0:12–0:18" act on it from the
  tabs on the right. The chat says, where its box is, that describing a
  change needs AI and what works without it.

**Verified**: the mapping inside one shot, across three, across an empty
space, with ends on cuts, after a speed change and on a backwards shot, each
against a control; a chat turn with a stand-in reply that slows only the
stretch (every other shot keeps its source seconds and speed, one Undo
restores the board, the same reply with no stretch changes nothing); both
stale-version refusals; the no-model controls through `/api/range`. Walked
through in the app with no key: select, the chip, Speed on the stretch, the
note with its Undo, Effects on the stretch, Escape, a click, Undo
(`design/eval/2026-11-30-time-range-selected.jpg`, `-speed.jpg`).

**Not verified, not built**

- No live model has answered a stretch: whether Claude and the course
  model fill `stretch` reliably, and whether Claude's structured outputs
  accept the larger schema, is untested (no key on this Mac).
- The Shift-drag was driven by scripted pointer events with Shift set; the
  browser tool cannot hold Shift during a drag. Nobody has done it by hand,
  and there is no touch way to select a stretch (I and O need a keyboard).
- A sped-up stretch does not re-snap later cuts to the beat or move sound
  strips; it says so and leaves them. Volume on a stretch is chat-only
  (Mute is in the tab); fades, a transition at the stretch's ends, a turn
  or a crop on a stretch are not offered.
- The Adjust sliders on a stretch start from 0 and have no live preview
  while held (a shot's do); the Effects tiles don't show which effect the
  stretch already has.
- What changed outside is judged on the picture, the look, the caption
  style and the music; a caption edited outside the stretch by the model's
  other ops is not called out.
- The chat's STORYBOARD text still sums source seconds, so it is off for a
  shot not at 1× (as before this work).


## 5e. The four slices in one branch (2026-11-30)

Items 1 to 4 were built on four branches at once. They are merged, with the
later Director commits, on `claude/integration-story-director`; what the
merge changed (a lock now holds the whole scene, her voice is read as one
list, what an edit leaves behind is said, two export-length bugs), the test
report and what is still the owner's to decide are in
`design/specs/integration-2026-11-30.md`. Section 8 of that file is the
readiness check for the brief's live direction (section 23 onwards, below).

---

# Part two: sections 21–31 (creative studio, live direction)

2026-11-30, later the same day. The user added eleven more sections
("i have more features that i wanna add"): a creative assets studio, a
visual director, a sound director, branching, a quality critic, a brand
kit, a publishing assistant, performance learning, a unified
architecture, and Live Director Mode. Same treatment: what exists, what
doesn't, what needs a decision, the order, and one slice built.

## 6. Sections 21–31 against the repo

| § | The brief asks for | State | What exists | The gap |
| --- | --- | --- | --- | --- |
| 21.1 | Doodles and illustrations, in her style | Part | ten pieces drawn in code over her frames (`graphics.py`: sparkles, circle it, beat sticker, place pin…), each its own layer | nothing is generated; no arrows, hearts or characters; her style doesn't shape them |
| 21.2 | Typography as storytelling | Has | 15 open fonts, word art, six entrances (word by word, typewriter), beat lock, headings, contrast from the frame behind (`ink.py`), captions off faces | curved or rotated text, masks; a reference's font matched to a licensed look-alike |
| 21.3 | Illustrated storytelling | Part | route map and place pin from real GPS, clock from the recording time; nothing invented | maps and timelines drawn in a style; characters |
| 21.4 | Compositions: collage, split screen, picture in picture | No | the export is one picture layer under words and graphics | a multi-layer picture engine, in preview and export alike |
| 21.5 | Contextual annotations | Part | time, place and chapter labels from real metadata; her own short lines from the Director's talk | suggestions drawn from her narration; nothing for prices or weather |
| 21.6 | Title sequences | Part | title card, chapter opener, designed headings, saved to My resources | endings and credits; a signature animation |
| 21.7 | Motion primitives | Part | entrances, pushes, 14 effects, each a pure function of time | path and spring motion; combining primitives by hand |
| 21.8 | Every asset its own editable layer | Has | captions and graphics: select, drag, size, colour, length, save, remove; one undoable turn each | rotate; graphics by chat (kept off the chat on purpose); "appear when I say nine hours" |
| 22.1 | Shot analysis for colour | Part | exposure, contrast, a tone grid per sample; brightness and colour jumps per cut (`joins.py`) | white balance and skin tone per shot |
| 22.2 | Correct each clip before grading | **Built** (opt-in, section 10) | `match.py`: each shot toward the rest of its own part, shown before and after | white balance read from skin; a held frame doesn't take it |
| 22.3 | Grade from a reference | Has | `grade.py` turns a reference's look into a LUT; seven looks | "less orange, softer highlights" by words; grain as part of a look |
| 22.4–5 | Scene- and clip-level colour | **Built** (section 11) | `moods.py`: the one look leaned for the video, a part or a shot; the levels add up | chosen for her from the footage; by chat |
| 22.6 | Preview before applying | Part | before / after stills when borrowing a look | the look is still export-only in the player |
| 22.7 | Enhancement | Part | grain, glow, vignette; crops that follow faces (`aim.py`) | stabilising, denoise, upscaling |
| 23.1 | Audio understanding | Has | voice, music, singing, laughter per second, on device | named sounds (rain, footsteps), wind and distortion |
| 23.2–3 | Music selection, beat-aware editing | Has | tempo, beat, drop, energy arc, timbre; reels on the beat, vlogs on phrases with cuts where the action ends | musical sections |
| 23.4 | Mixing | Has | one mixer for preview and export; ducking under talk and voiceover, micro-fades, J and L cuts, loudness | noise reduction |
| 23.5 | Sound effects in context | Part | its own whoosh, swish, riser, hit, placed on real joins | sounds for graphics and type |
| 23.6 | Silence and pacing | Part | a vlog keeps its own sound, the music settles inside a scene and steps out under talk | choosing silence for a moment |
| 23.7 | Audio edits by words | Part | the chat can change how sound crosses a cut | music and strips over a named stretch; waits on time-range selection |
| 24 | Versions of one story | **Built today** (section 10) | named versions of a video that share its clips; compare in plain words and A/B from the same moment; a scene across; three stories per shoot, "which do you like better?" cards | versions per platform beyond the frame; the AI proposing alternatives |
| 25.1–2 | A production loop that checks the real result | Part | the AI looks at contact sheets of its own cut, once, with bounded fixes (`selfcheck.py`); Check my cut (rules) | **checks on the rendered file**: black frames, clipping, words outside the frame, length |
| 25.3–5 | Creative evaluation, targeted refinement, review notes | Part | findings carry their numbers; fixes are bounded and undoable; no scores | — |
| 26 | Brand kit, identities | Part | My resources (looks, animations, transitions, effects, songs, graphics), recipes, caption voice | named identities (the Creative DNA session, running); watermark |
| 27 | Publishing assistant | Has | post words, tags and chapters from the edit; covers from its frames; per-platform checks; the other frame with crops on faces; YouTube posting with a confirm | covers with type; teasers; TikTok and Instagram posting (awaits a go-ahead) |
| 28 | Learning from performance | **No** | each share and each YouTube post is on the video's record, with its video id | reading analytics at all; see decision 9 |
| 29 | One architecture | Has | one turn log, one op schema, one mixer, one drawing function | one request moving cut, words, graphics, colour and sound together |
| 31.2 | Playback-aware context | Has | `moment.py`: the shot, its source seconds, neighbours, words on screen and frame at a second | — |
| 31.3 | References that lag the picture | **Built today** | — | — |
| 31.4, 31.6, 31.8 | Watch once, say everything, a queue that survives edits | **Built today** | — | — |
| 31.11 | The video's sound not taken for her voice | Part (today) | push to talk, the video's sound lowered while she speaks, the recording never kept | echo cancellation for an open microphone |
| 31.1, 31.5, 31.9–10 | A live model that listens, answers and previews | **No** | — | see decision 8 |

## 7. More decisions that are the user's

6. **Generating pictures and sounds** (21.1, 21.3, 23.5). The standing rule
   is that nothing is generated: the viewer sees only what was filmed, and
   the graphics say only what the edit knows. An image or sound model
   ends that, costs per asset, and makes the product one that needs an AI
   label.
7. **Correcting each clip's colour** (22.2). This acts on a measurement,
   which is what "do not build the fixer until the thresholds are
   calibrated" forbids by default. The form that fits the rule is the one
   Smoother cuts has: only when asked, shown before and after, one undo.
   *Decided 2026-11-30: yes, opt-in. Built, section 10.*
8. **A live model** (31.1). It means a second provider and key, a
   microphone and frames streamed off this computer for as long as she
   watches, and a running cost. "Nothing leaves this Mac" stops being
   true while it is on.
9. **Reading performance** (28). It needs more permission from YouTube
   than posting does, and app review at TikTok and Instagram. And
   "audience growth" as an objective pulls against "taste is left to the
   user"; the brief's three settings would have to default to hers.
10. **A multi-layer picture** (21.4). Collage and picture-in-picture change
    the one assumption the preview and the export share: one picture at a
    time. It is the largest piece of engineering in the brief.

## 8. The plan, continued

**Next, with no decision needed**

- **The review pass** — built, section 9.
- **Versions of a video** (24) — built, section 10.
- **A check of the rendered file** (25.2) — built, section 11c.
- **Sound by words** (23.7), once time-range selection lands: "cut the
  music for these three seconds", "keep the original sound here".

**After a yes**

- Match my clips, opt-in (22.2, decision 7): **built**, section 10. Then
  a look per scene (22.4): **built** as a mood per part, section 11.
- Graphics by chat, and "appear when I say …" from the voiceover's own
  word times (21.8).
- Identities on top of Creative DNA (26.3); covers with type (27.2).

**After a key, a review or an engine**

- The live model (31, decision 8): the review pass is its transcript and
  its tools; a streaming model would fill the queue as she talks and
  answer aloud. The queue, the targets and the applying don't change.
- Generated illustrations (21.1, decision 6); compositions (21.4,
  decision 10); performance learning (28, decision 9).

## 9. What was built: the review pass

`web/backend/review.py`, `/api/review…`, `Review.tsx`,
`tests/test_review.py`. On the Watch screen, **Watch and tell me**:

- The video plays and keeps playing. She holds a button and says what
  should change, or types it.
- A note is about what was on screen when she **began** to speak. Her
  words can point it elsewhere: "that last shot", "the intro", "the
  ending", "this part", "the whole thing". A note begun just as the shot
  changed offers "or the shot before?".
- A note holds on to its shot, not to a second. After earlier notes have
  removed or cut things, a later note still finds its own shot, or says
  its shot is gone.
- The queue lists every note with what it is about and why, and whether
  it is free or read by AI. She can retype it, point it elsewhere or
  remove it. Nothing changes until she presses.
- Two changes are plain enough for a rule and free: take this shot out,
  take the words off here. Every other note is one message to the AI Edit
  chat about its own moment, with the price of the whole queue on the
  button first and the agreed amount as the most. With AI off those notes
  stay as notes, each a click away from its moment.
- Each change is its own step, undone on its own.
- What she says while reviewing is heard on this Mac, written down, and
  the recording is deleted at once. It is never narration.

**Verified**: the test checks each way of pointing against the same second
with different words, a note finding its shot after an earlier removal
where the old second shows another shot, the free path, the AI path with a
stand-in (not sent without the agreed price, one message per note about
its moment, cost kept, the agreed amount as the most, a failed answer
changing nothing), and a spoken note made with the Mac's own voice whose
recording is gone afterwards. Walked through in the app
(`design/eval/2026-11-30-review-*.jpg`).

**Not verified, not built**: no live model, so no spoken answers, no
preview of a change before it lands, and nothing happens until the queue
is applied. The microphone in a real browser is untried (the Browser pane
blocks it). With the video's sound playing, an open room may put some of
it in a spoken note; push to talk and lowering the sound are the only
guards. The AI path has only met stand-in answers. The rules read English.

## 10. What was built: Match my clips

`web/backend/match.py`, `/api/match…`, `MatchClips.tsx`,
`tests/test_match.py`. On the user's "Yes, opt-in".

- In the Adjust tab, **Show me what it would change** lists each shot that
  would move, as filmed beside matched, with what was read ("darker than
  the rest of this part by about a stop") and a slider for how far.
  Looking changes nothing.
- A shot is compared with the other shots of **its own part**, never with
  a standard and never across parts.
- Brightness is the picture's middle value. Colour is read only from what
  is nearly grey, and a shot with too little grey has its colour left
  alone and says so.
- The correction is partial and limited: part of the way to its part's
  middle, at most about half a stop, nothing inside a tolerance.
- Her yes is one step, undone as one. A shot's own match can be taken off.
- The player and the exported file use the same formula, applied before
  the look.

**Verified**: one clip of three darkened by a known amount and one given a
known cast: only those are proposed, each moves the built-in share of the
way, and the exported file measures what the formula says. The same clips
untouched: nothing proposed. A dark evening beside a bright morning:
neither touched. The test found a real fault in the first brightness
reading (a darkened clip read brighter), which is why brightness is now
the middle value of every pixel. Walked through in the app
(`design/eval/2026-11-30-match-clips.jpg`).

**Not verified**: real footage. The fixtures are colour bars; faces, mixed
light and moving exposure inside one shot are untried. One tone per shot,
so a shot whose light changes as it plays is matched as a whole. HDR
footage is read from its SDR samples. Every limit is a first guess, and
each use is recorded with its readings so they can be set from what is
kept and what is undone.

## 11. What was built: a mood per part

`web/backend/moods.py`, the `set_mood` op, `Mood.tsx`,
`tests/test_moods.py`. On the user's "Yes, per scene".

It is not a different look per scene. A video that changes its look as it
goes is one of the things this product exists to prevent ("one LUT, one
font"). The video keeps its one look, and it can be leaned a little:

- along three plain directions, two steps either way: cooler or warmer,
  darker or brighter, softer or punchier;
- at three levels that add up: the whole video, one part, one shot. A
  part's own lean survives a change to the whole video;
- with four shortcuts (Soft, Golden, Crisp, Moody) that are points on the
  same three directions.

Every lean is hers to make: in the Adjust tab, or by saying it while
watching ("make this part warmer" is now one of the free review notes).
Each is one undoable step. The player shows it at once and the export
draws the same formula, after the match and before the look.

**Verified**: each direction moves what it names and leaves the others;
the levels add up and stop at a limit; a lean on one part reaches that
part's shots only; the exported file differs from the same export without
the lean by what the formula says. Walked through in the app
(`design/eval/2026-11-30-mood-*.jpg`).

**Not verified, not built**: real footage; faces under a strong lean. The
app never picks a mood itself. The look's own colour still shows only in
the exported file, so in the player a lean is seen against the footage as
filmed. The chat can't set a mood. The step sizes are first guesses.

## 11b. What was built: versions of a video

`web/backend/versions.py`, `versions_api.py`, `/api/versions…`,
`Versions.tsx`, `tests/test_versions.py`. The brief's section 24.

- **Try another version…** on the Watch screen and in the name menu: a
  name ("Short", "Cinematic", "Without music") and where it starts: this
  edit as it is (or as it was before a step), made again in the other
  frame, or made again with another look or "Cut it like" recipe. The
  last two go through the two picks she already knows.
- A version **shares the clips**. No footage, index or thumbnail is
  copied. It starts from a copy of the edit's history, its brief and what
  she told the Director; from there the two are separate edits. The first
  video is the **Original**, and making a version writes nothing to it.
- Her recordings (voiceover takes, spoken answers) get a second name in
  the version's folder, not a second copy, so deleting one in one version
  cannot silence the other. Exports are not carried: each version lists
  only what was exported from it.
- A chip next to the video's name switches version. Home shows a video
  and its versions as **one card**.
- **Compare**: the two side by side with what differs said in plain
  words, read from the two edits: length, opening shot, scenes, look,
  music, captions, frame. **Watch them in turn** plays either on the real
  player and switches at the same moment of the story (the same seconds
  of the same shot where both have it, else the same clip, the same
  scene, the same way through). No scores.
- **Bring a scene** from another version: its shots with their trims and
  settings, as one step with its own Undo. This edit's captions, look and
  music stay.
- Rename, **use this one as the main version** (the one Home shows),
  delete: never the last one, and the Original only after a clear yes.
- Each export says which version made it (version, family, the state of
  the edit), so a later record of how a post did can be tied to it.

**Out of scope, on purpose**: re-edits per platform beyond what Make
already does per frame, and the AI proposing versions by itself.

**Verified**: the test checks, each against a control that differs in one
respect, that a version has the same clip ids and that no footage or
index file is written or copied; that her recording is the same bytes
under a second name and still plays when the first name is gone; that
editing either leaves the other's record byte for byte the same; that a
version from an earlier step has that step's edit; main and delete; a
scene across as one step that Undo reverses exactly; that the summary
names the difference built in and none that wasn't; the same moment
through a trim and a speed change; an export naming its version. Walked
through in the app on a synthetic shoot: a copy, a remake in the other
frame through the two picks, the switcher, compare, watching in turn
with a switch while playing, a scene across, Home's card
(`design/eval/2026-11-30-versions-*.jpg`).

**Not verified, not built**: not tried on real footage or a long history.
Rename, main and delete were exercised through the API, not clicked.
"Made again with another look or recipe" shares the path of the other
frame and was not walked separately. Comparing is one player switched,
not two side by side, so a switch takes as long as opening a video. A
scene across brings pictures only: captions hung on its shots in the
other version stay there. A locked scene (the storyboard session's work)
does not yet refuse a scene brought over it. A version made while the
other is exporting was not tried.

---

# Part three: the studio (the redesign brief, 2026-11-30)

The user's third brief the same day: "VibeCut UI/UX Redesign — Immersive AI
Creative Studio". The talk about the footage "feels like a sequential
questionnaire presented through modal dialogs"; it should be a persistent,
video-first workspace, with four modes over one project.

## 11c. What was built: the check of the rendered file

`cutgrammar/rendered.py`, `web/backend/shipcheck.py`,
`/api/export/{jid}/check`, `ShipCheck.tsx`, `tests/test_shipcheck.py`,
`tests/test_shipcheck_api.py`. As soon as an export is saved, the Export
dialog checks the file itself:

- The file is read once, small, and held against what the export was
  meant to be: the transitions it rendered, the mix it wrote, the caption
  frames it was sent and where the browser drew each caption.
- **Picture**: black or stuck where the edit has footage, a cut off its
  frame, the wrong size, the wrong length.
- **Sound**: too loud to hold (in the mix, or cut off in the file), a
  dropout, loudness against what was asked, music close to or over a
  voice, a hole or a click at a cut.
- **Words**: a caption that isn't in the file, runs past the edge, sits in
  the apps' margin, goes by too quickly, or shares space with another.
- **Missing**: music or a voiceover that never reached the mix, a caption
  with no frame, a blend that came out as a cut.
- Each note has its time and its numbers, and a click plays that moment
  of the saved file. What couldn't be checked is listed as not checked.
- It never changes the edit. When the file is wrong and the edit is fine
  it offers **Export it again**; the second file's check says whether the
  fault is gone. Notes that are the edit's doing say what usually helps.
- Every check is on the project's record (`ship_check`), which is what
  the limits will be calibrated from.

**Verified**: one edit really exported comes back clean, then 22 faults
one at a time, each found at its second with the size that was built in
(a 15-frame black hole as 0.50 s, cuts 2 frames late as 2, a mix 4.4 dB
past full scale as 4.4, music raised 15 dB as a 15 dB smaller margin, a
caption half past the edge as 50%); the app's own export of the default
story is clean through the API; walked through in the app with a render
deliberately broken once (12 frames of one shot blacked out before the
join, by the walk-through's launcher, not by app code): found at 0:04,
played from the saved file, exported again, said to be right
(`design/eval/2026-11-30-shipcheck-*.jpg`).

**It found a real fault first.** The first export it was run on in the
app had a cut one frame early. A shot whose trim starts in the second
half of a frame of its clip, or on a frame whose time printed rounded up,
was rendered one frame short: about half of all trims at 30 fps, each one
moving every later cut a frame earlier and the picture ahead of the
sound. That is fixed in the export, with a test.

**Not verified, not built**

- Nothing has been run on real footage. Every limit is a first guess; the
  `ship_check` records are there to set them from.
- A caption is looked for at the middle of its time on screen, once. Its
  entrance and exit frames are not checked.
- Graphic animations are checked for being in the file, not for where
  they sit: some are drawn to the frame's edge on purpose.
- Small captions over a picture of the same tone can't be told from the
  picture at the size the file is read at; they are listed as not
  checked.
- Music against a voice is measured in the mix, not in the file.
- Mild clipping of low notes in the file alone is missed; the mix's own
  measure is exact, but only for an export made in this sitting.
- An export from an earlier sitting has no plan left: only size, length
  and clipping are judged.
- Exporting again is offered, not done by itself.
- A sound strip whose file has been deleted (rather than damaged) still
  stops the export with a raw error, before any check runs.

## 12. What was built

- **Four modes, one workspace** (Story · Style · Edit · Review, with Footage
  in front), in the top bar. Story and Style lie over the editor, which
  stays as it was underneath.
- **Story** (`StoryStudio.tsx`; `Director.tsx` is gone): large footage,
  a persistent conversation, a strip of every scene to pick freely, voice
  as the first way in with real states, and the first cut from the
  workspace at any time with no dialog in between.
- **The story so far**: scene cards made of her footage, each with what it
  is for, who said so (her / read from her words / only suggested), about
  how long it gets, and her line on screen; editable by hand
  (`/api/director/scenes/{id}`) or by talking. It replaces the "Here's what
  I heard" dialog.
- **Any scene can be talked about**, not only the few the talk picks.
- **The studio palette and a sans interface face**, as one class.

**Verified**: `tests/test_studio.py` (each claim against a control, and a
Make that follows a hand-marked proposal); the four modes, the talk, the
proposal and a first cut walked through in the app on a scratch cache with
synthetic clips (`design/eval/2026-11-30-studio-*.jpg`).

## 13. What the brief asks for that is not here, and why

| Brief | State | Why |
| --- | --- | --- |
| A director that adapts its questions and follows up freely (2) | Part | the questions come from measurements; with AI agreed it reads an answer and may ask one more thing. A free conversation is decision 5 (a paid model per turn) |
| Real-time talk while watching (3) | No | decision 8: a live model, frames and microphone streamed off the computer. Tap to talk, heard here, read back as words, is what exists; nothing live is pretended |
| Reorder, rename, replace footage, pick clips in the proposal (5) | Part | before the first cut: purpose, leave out, the line and preview (Make cuts the day in order and has no input for another order). Once there is a cut, "Story so far" shows it as scenes to drag, rename and lock (section 5c). Replacing a scene's footage from the proposal is not built |
| Typography and illustration suggestions (4) | Part | the caption style that will be used is said; illustrations would be generated (decision 2 / 6) |
| Style mode: reference frames, font, caption and motion previews, before / after on her footage (7) | Part | Your style as built (swatches, traits, mixing, named styles); a reel keeps numbers only, so it has no frames; previews on her own footage are not built |
| Review: markers, an edit queue, before / after (8) | Part | Review is the Watch screen with "Watch and tell me" as built in part two; not redesigned |
| Edit: time-range selection (6) | Has | section 5d: Shift-drag along the top of the timeline in Edit |
| A narrow / phone layout for Story (9) | No | two columns, desktop first |
| Inter or Geist (9) | Part | the system sans is used: bundling a face means installing or downloading one, which wants a yes |

## 14. Decisions this crosses

10. **The palette and the type.** `CLAUDE.team.md` records "Bright UI" and
    the heading serif for buttons and hints as sarah's. The brief asks for
    a dark studio and a sans interface. It is done as one class on `<html>`
    so either can stand; which one ships is the owner's call.
11. **Which branch is the product.** Settled the same day: Scenes,
    time-range selection, versions and the rendered-file check are all on
    `main`, and the modes show them (Scenes in Edit and, once there is a
    cut, in Story's "Story so far").

## 15. A third part of the brief: reading how a reference is cut

2026-11-30, later again. The user pasted "Reference Video Reverse
Engineering & Editing Style Intelligence" (10 sections): learn not only
what a reference looks like but how it was edited, designed, animated,
paced and sound-designed, and carry that over as techniques. Same
treatment: what exists, what doesn't, what needs a decision, the order,
and one slice built (section 18).

### What the repo already had

| § | The brief asks for | State | What exists | The gap |
| --- | --- | --- | --- | --- |
| 1 | A reference read across its whole length, with times | Part | `taste/describe.from_video`: every shot's start, length, movement, face, voice, music, laughter; every join as cut, jump cut, dissolve, dip or flash; every caption's time, place and size. Used only to train the taste model on 101 vlogs, not for a creator's own reel, which kept summary numbers (`style.learn`) | speed changes, freeze frames, zooms, camera moves, split screen, masks are not read; a picture over a running picture is read only by `templates.layouts` |
| 1 | Recurring patterns and where they appear | Part | `taste/editor.py`: a model's breakdown of each of the 101 vlogs, with 27 named techniques and the shots that show each | it is paid, and it existed for the training set only |
| 2 | Typography as a system | Part | where words sit, how long, how large, capitals, first words (`style.text_style`); 15 open faces and word art to draw with | which face a reel uses is not read (and by rule, naming one is not a licence to draw it); letter and line spacing, colour, entrance and exit are not read |
| 3 | Collage, polaroids, doodles, maps, chapter cards | Part | ten graphic pieces drawn in code, each its own layer; nothing of the kind is read from a reel | several pictures on screen (decision 10); generated drawings (decision 6) |
| 4 | Sound design | Part | tempo, energy arc, timbre, cuts on the beat for a reel; voice, music, singing, laughter per second on this Mac (used for her clips and the 101, not for her reel) | where music enters and leaves in a reel, sound effects, silence as a choice, comedic timing |
| 5 | Colour, correction apart from grading | Part | a reel's look as a grade fitted to her footage with capped shifts and before / after stills; Match my clips evens a scene first, opt-in | skin tone, grain and scene-by-scene grading are not read |
| 6 | A library of executable techniques | **Built today** | — | see section 18 |
| 7 | Transfer by principle, not by copying | Part → **built for three techniques** | a reel's pace, joins, beat, look, words and ending already go over as habits, never its footage, music or words | most techniques have no rule yet for where they belong in her edit |
| 8 | Mixing references | Has | Your style: the colours from one reel, the pace from another, one supplier per kind (`dna.py`) | by typed words; techniques are not yet a kind that can be mixed |
| 9 | A sample on her own footage first | Part | before / after stills for a look; "Which do you like better?" plays two versions one change apart; a technique now says where it would go before it is used | a short rendered sample of a whole style |
| 10 | A capability registry, nothing promised that can't be done | **Built today** | — | the chat's prompt does not yet read it (see 18) |
| 10 | Inspect the rendered result | Has | the check of the rendered file (11c); the AI's look at contact sheets of its own cut | "does it look like the reference" is not measured on a render |

### Something found while auditing

Seven modules that arrived on `main` with #63–#68 claim much of this
brief and return fixed values. `deep_learn.py` gives every set of reels the
same five colours, the same font counts ("Montserrat: 8"), the same motion
counts and a music drop "at 8.5 s"; `emotional_analysis.py` reads fields
`style.learn` never writes; `moment_detector.py` reports movement in a
fixed 0–10 s span; `graphics_finder.py` returns a made-up image link;
`animation_generator.py` carries a sample share price. `deep_learn` is
reached from `vibes.learn_set` and served at `/api/vibes/{id}`, which the
app never calls; the rest are imported by nothing that runs, as are
`LearnVibe.tsx` and `BlueprintViewer.tsx`. None was touched here. They
should be removed or rebuilt on real readings: as they stand, a later
session could wire them in and the product would show invented facts
about a creator's reel.

## 16. Decisions this part crosses

12. **Paying a model to read her reel.** The rules read seven techniques
    well enough to say. The other thirty, and what a caption is *for*,
    need an editor's eye, which in this repo is `taste/editor.py`: one
    paid call per reel, frames sent off this computer while they exist.
    The price-first rule is designed in already; whether her own reels
    get that read is hers to say.
13. **Naming a reel's typeface.** The standing rule is that recognising a
    font is not a licence to render it. "Suggest a licensed look-alike"
    fits the rule (the 15 open faces are the candidates) and needs a
    reading the Mac's Vision does not give. Not started.
14. **Several pictures at once** (collage, polaroids, picture in picture,
    split screen, masks) is decision 10 again; **generated drawings** is
    decision 6 again. The library lists all of them as "can't yet", with
    what is missing.
15. **The placeholder modules** above: delete, or rebuild.

## 17. The plan for this part

In order; each ends in something she can use.

1. **The technique library, read for her own reel, placed by her own
   shots** — built, section 18.
2. **More techniques placed.** Each needs a rule for where it belongs:
   signposts where a stop begins (the words already come only from what
   the edit knows), a punch-in on talk, a held opening, a freeze on a
   laugh, the place's own sound where nobody talks. The operations exist
   for all five.
3. **The chat reads the registry.** `techniques.for_model()` is written
   and tested; putting it in `llm.SYSTEM` changes every chat request, so
   it wants a run against the live model first.
4. **Techniques in Your style**, as a kind beside colour, rhythm, words,
   motion and sound, so "the cutting from this reel, the colour from that
   one" covers them, and a named style keeps them.
5. **Better readings**, each with its own pair of fixtures: a freeze
   (the stuck-picture reading already exists in `cutgrammar/rendered.py`),
   a speed change, a push in, a picture over a picture
   (`templates.layouts`), where the music enters and leaves.
6. **An editor's read of her reel**, priced first (decision 12): fills in
   what the rules can't see, on the same library.
7. **A sample before applying**: the stretch a technique lands on, before
   and after, in the player ("Which do you like better?" already plays
   two versions).
8. Typeface look-alikes (decision 13); several pictures and generated
   drawings wait on decisions 10 and 6.

## 18. What was built: how a reel is cut

`web/backend/techniques.py`, `/api/techniques`,
`/api/references/{rid}/techniques…`, `HowItsCut.tsx` (in "Feel like a
video you love"), `tests/test_techniques.py`,
`design/research/calibration/2026-11-30-techniques.md`.

- **A library of 37 techniques**, the 27 editors already named in the 101
  breakdowns plus ten from the brief's design list. Each says what it is
  for and whether VibeCut can do it: 22 it can, with the editing
  operations that do it; 8 it comes close to, with what it does instead;
  7 it can't, with what is missing. A test holds every named operation
  against the board's own list, so the library can't promise one that
  isn't there.
- **Where editors use each one is measured**, not written: the kinds of
  shot the 101 editors pointed at (a punch-in on talk, a signpost on a
  shot that carries words, a kept laugh on a reaction).
- **Her reel is read shot by shot** when it is learnt (the describer the
  taste model uses, with the Mac's readers; numbers only, frames deleted)
  and its techniques are read from that by rules, free, on this computer.
- **The rules were held against the editors first.** Seven agree well
  enough to use: jump cuts 0.90, kept laughs 0.87, the music stepping out
  0.84, sound across the cut 0.83 are said plainly; plain cuts 0.74, a
  teaser 0.70 and say-it-then-show-it 0.66 are said as "looks like", with
  the number. Five more were written and dropped for scoring near a coin
  toss (a held opening, signposts, subtitles, the place's own sound, a
  punch-in); those techniques are listed as not read, with the score.
- **Each technique shows where it is in the reel**, and a click plays the
  reel there.
- **Carrying one over uses her shots, not the reel's times.** Sound across
  the cut goes at the end of each shot where someone talks to her camera,
  leaves alone any cut she set by hand, and skips a cut where the sound
  already carries. The music stepping out goes under her talk. Plain cuts
  replace the transitions that are drawn. Each says where it would go
  before anything changes, or why it has nowhere to go; ticked ones land
  as one turn that Undo takes back.
- **What VibeCut can't do is said**, with what is missing, and refused if
  asked for.

**Verified**: `tests/test_techniques.py` (39 checks): the library against
the board; the agreement numbers recomputed; a pair of descriptions per
rule, found in one with the count and seconds built in and not in the
other; a real file with a quick opening, read by the describer; through
the app, placed at the end of her talking shot and not at the reel's 12 s,
one turn, undone, refused where nobody talks. Walked through in the app on
a scratch cache: a 40 s reel made for the purpose (five quick shots, plain
cuts, a spoken voice over three shots) was learnt in 8 s, its voice heard
by the Mac's own reader, the reel played from a technique's time, plain
cuts applied (`design/eval/2026-11-30-techniques-*.jpg`).

**Not verified, not built**

- No real reel and none of her footage: the walk-through's reel is
  synthetic shapes with a computer voice, and its jump cuts (time skipped
  in a test pattern) were not found, where the 101 real vlogs' are.
- The limits were set on the same 101 vlogs they are scored on, and the
  "editors" are a model's breakdowns. The numbers are a first measure,
  not a held-out one.
- Three techniques are placed. The other nineteen it can do are listed
  with how, and are not chosen places for.
- The chat does not read the registry yet (plan step 3).
- Typography, graphics, colour by scene and sound effects in a reel are
  not read at all; every one is listed as not read.
- A reel learnt before today has no shot-by-shot reading; the card offers
  to read it, which needs its file still on this computer.
- Learning a reel now extracts its frames twice (once for the words, once
  for the describer).
- `TALK`, `ON_FACE`, `LAUGH` and how far the music steps out are priors.
