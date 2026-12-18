# Reference Intelligence

2026-12-17, barbie's brief: VibeCut should learn what a person loves about
*specific moments* inside a reference video and use each of those on her own
footage, kept apart from one another. This is the audit, what was built on
it, what the checks showed, and what is not true yet.

Branch `claude/reference-intelligence`. Nothing here asks a model by default,
no frame of a reference reaches an export, and the landing page is untouched.

## 1. What the two products do (public pages only)

**Peel** (usepeel.com, read 2026-12-17). A reference video becomes a timeline
of markers: cuts and pacing, captions, audio, motion, structure, a
timestamped transcript, and "Ask Peel", questions answered against the
breakdown. Its own words: it does not edit video. So it stops at
understanding. Taken from it as ideas: one timeline with inspectable marks,
and answers tied to seconds. No code, endpoint or asset of theirs was used.

**Metadig** (waytometa.cn/viral and its credits FAQ). Both addresses
returned "not found" from here on 2026-12-17, so nothing is claimed about it
and nothing was built from it.

What neither is described as doing, and the brief asks for: keeping one
moment as a technique of its own, and finding where it could go in the
creator's footage.

## 2. Audit: what was there

| Piece | What it does | What it cannot do |
| --- | --- | --- |
| `cutgrammar/media.py` | One decode to 48×27 at native rate + 16 kHz sound (`load`), or keyframes at 384×216 (`load_index`) | 48×27 cannot tell a matched shape from a chance one, or see a picture inside a picture |
| `cutgrammar/shots.py` | Cuts from histogram distance, adaptive threshold | `min_shot_s` 0.4: a run of 0.2 s shots is merged. No frame numbers on the source's own grid. Misses dissolves |
| `cutgrammar/style.py` | `learn`: pace + arc, transitions, beat alignment, look, letterbox, music feel, words (OCR), opening, ending | Every trait is a habit of the whole video. Its per-join list (`transitions.list`, 300 rows) has a kind and a time, nothing about what is on either side |
| `cutgrammar/grammar.py` | Rules on one edit (rhythm, cut on motion, J/L) | Judges an edit; does not describe a technique |
| `web/backend/reference.py` | Fetch or take a file, `learn`, OCR, description for `techniques.py`; keeps numbers | OCR frames and its working copies are deleted after the read, so there is nothing to show as evidence later |
| `web/backend/techniques.py` | 37 named techniques, `read` finds habits by rule, `place` carries three onto her board | "Jump cuts: yes, 14 of them". It reads whether a reference *has* a habit, not one moment she marked |
| `web/backend/remix.py` | `fingerprint` over references, `plan_shots`, music, beat fit, render | see below |
| `web/backend/restyle.py` | `apply_style`: pace / beat / look / transitions onto the board | One `style` slot per board |
| `web/backend/select.py` | Picks moments by worth, quota per session | Picks moments one at a time; a pair that belongs together does not exist for it |
| `web/backend/dna.py` | Traits from reels, one supplier per kind, mixed | Still traits of a whole reel |

### Where a reference's own decisions are lost

1. **`remix.fingerprint` takes medians.** Shot length, the five-bin arc, the
   first shot, p10 / p90, length, words share, hold: each is `np.median`
   across references. Two reels, one that holds a shot eight seconds and one
   that cuts every half second, come out as neither.
2. **The join list is dropped before the fingerprint.** `style.learn` keeps
   `transitions.list`; `fingerprint` reads only pace, tempo, energy and
   words. Which cut did what never reaches the plan. (The Supabase mirror
   drops the list too, on purpose.)
3. **Detection is too coarse for the thing asked about.** 48×27 and a 0.4 s
   floor: the paper-to-reality kind of join, a shape match, a 6-frame flash
   montage are below what was measured.
4. **Evidence is thrown away.** After a read only numbers remain. Right for
   the repo; but inside the creator's own cache there was nothing to point
   at when asked "why do you say that?".
5. **`techniques.read` answers for the whole video.** It cannot be asked
   about 0:42 to 0:44.
6. **One style slot.** `apply_style` and `dna.compose` put one supplier per
   kind on the board. Two techniques of the same kind from two references
   cannot both be kept.

Decision taken from this: nothing above is replaced. A second, closer read
is added beside `style.learn`; techniques are records of their own that
never enter `fingerprint`; they reach an edit as ordinary board ops and
reach Remix as fixed picks.

## 3. What was built

**The close read** (`cutgrammar/deepref.py`, `refintel.analyse`). Three
passes over the file and one over its sound:

- every frame at 320 px, grey (`scan`): cuts on the file's own frame grid,
  camera movement by phase correlation on 48 px tiles (direction, speed in
  frame widths a second, zoom, shake), how much of the frame moves against
  the camera, where the detail sits, sharpness, held frames;
- 480 px, six frames either side of each join: what the two sides share
  (movement, zoom, the spot the detail sits at, edges, light and dark), and
  whether the next picture is already inside this one, growing;
- one 960 px still a shot (kept in the reference's cache folder, never in
  the repo, never in an export), and contact sheets from them;
- sound: level, tempo and beats, onsets, hits, drops, the sound stepping
  out, rises, and at each cut how far the nearest onset is and how much the
  sound's make-up changes against how much it usually does;
- words on screen (Vision OCR, existing helper) and what is said (Apple's
  recogniser, on this Mac), both timestamped; each says so when not read;
- how it builds: cutting rate, loudness and movement a second at a time,
  cut into parts. Intensity, never meaning.

The result is one `timeline.json` (`shots`, `joins`, `motion`, `audio`,
`text`, `transcript`, `structure`, `annotations`). Every annotation carries
seconds, source frame numbers, the joins and shots it was read from, the
numbers behind it and a sureness.

**The reference timeline** (`ReferenceTimeline.tsx`; name menu "How a
reference is made…", and "Open its timeline" on a learnt reference). The
film plays beside tracks on one clock: how it builds, shots, joins, camera
speed and zoom, sound with hits and beats, words, techniques, saved
stretches. Clicking any mark moves the film there. Tabs: Found (each
reading with its numbers and a strip of the frames either side of its
join), Storyboard, Words, Ask, Saved. Ask is rules over the timeline: every
answer lists the seconds it rests on and a question about meaning is
refused.

**Save a technique** (`refintel.save`, `techniques/saved.json`). Mark a
stretch (Start here / End here, This shot, or drag on the ruler), say what
you love about it, save. One record per save: reference id, seconds and
frames, kind and category, her reason, what the footage must have, the
movement out and in, composition, what the sound does, timing, where it
sits in the film and what it is for, how VibeCut does it (`can` / `near` /
`cannot`, with the ops or what is missing), sureness, evidence. Any number
from one reference; none is ever averaged with another.

**Find it in my footage** (`refintel.find`). Her clips are read the same
way once (cached). Per kind a matcher of its own: movement (same direction,
mirrored or re-timed within 0.5 to 2 times when that makes it one move),
shape (edges and layout of two frames), picture-in-picture (confirmed on
real frames, strict), sound on the cut (a sharp sound of the clip's own,
loud enough to be heard), rhythm (a run of shots at the reference's own
lengths). Ranked pairs with a still of each side, the seconds, why, what
would change, whether it is ready, how sure; and when there is nowhere, a
plain sentence saying what to film or the nearest thing.

**Onto the edit** (`refintel.ops_for`, `POST …/apply`). One pair is one
turn of existing ops (`add_shot` / `trim` / `move_shot`, `set_transition`
cut, `set_join`, `set_shot` mirror / speed / gain): one Undo.

**In Remix** (`remix.make(techniques=…)`, CLI `--technique <id>`).
`refintel.weave` puts each pair into the plan side by side as fixed picks
whose matched end the beat fit may not move (`Pick.hold`), keeps the plan
its length, and never gives two techniques the same shot.

**Optional providers** (`refproviders.py`). Off. See section 5.

## 4. What the checks showed

`tests/test_deepref.py` and `tests/test_refintel.py`, on made-up films where
the truth is known to the frame; every check has a control that differs in
one respect. They found four real faults while being written, all fixed:
hiss was read as "a hit on the cut" (a hit must now also stand out of the
sound's ordinary change, `HIT_OVER`); a matched window shorter than the
board's shortest shot was ignored on a newly added shot; a three-second
film crashed the structure read; "where are the match cuts?" left out
matches by movement.

On real pictures, the reference was VibeCut's own 32 s recap film, because
its cuts are known: all 21 hard cuts found on their frames, none extra, the
one join with no cut read as a passage. Five techniques saved from it, then
looked for in 21 wide sample clips, then rendered three ways with the same
song (`design/eval/refintel_proof.py`): Remix as it is, Remix with the
techniques, and the techniques alone as a short proof. The renders were
read back by the same reader. The numbers of that run are in the proof
folder's `techniques.json`, `renders.json` and `read-back.json`; they are
not repeated here because they change with every threshold.

## 5. Outside providers: evaluated, not switched on

| Job | Local, as built | Outside option | Verdict |
| --- | --- | --- | --- |
| Cuts, movement, sound, timing | `deepref`, numpy | none needed | Local. Frame-exact, repeatable, free |
| What is said | Apple's recogniser on the Mac | AssemblyAI | Local first. On music with no speech the local one heard a phrase that was not said; AssemblyAI is wired as an option for references only, not run |
| What is *in* a shot, what a join means ("paper becomes the street") | not done | Gemini (video / image understanding) | The one job measurement cannot do. Wired as an option: one still a shot and the timeline as text, answer kept apart as `semantic`, marked as a model's |

Rules in code (`refproviders._gate`, tested): nothing is sent without the
key, a yes to exactly what is sent, and the price agreed; one switch turns
all of it off; **the creator's own footage is never sent by any of it**.
Neither provider was called: no key here, and spending is the owner's yes.
So how good their answers are is unjudged.

## 6. Limits, plainly

- **In Japan was not analysed.** Both addresses refused the download here
  (YouTube 403, Vimeo 401) and that was not worked around. Everything shown
  rests on a stand-in reference. Its paper-to-reality join is exactly the
  kind the `inset` reading is for, and that reading has been right on one
  composited example only.
- **Metadig was not read** (not found).
- The cut finder read a cut into a blurred, sped-up swing six frames late
  (the swing's last frame beat the cut itself), so the proof's own movement
  match was not recognised on read-back. Fixed: of two candidates within
  `NEAR_CUT` frames the far stronger is the cut. The reference still reads
  21 of 21, and the proof's cut is now on its frame (checked by eye on the
  frames). One false "dissolve" remains in the Remix-with-techniques
  render, on a sped-up shot.
- Stepped motion fires on low-frame-rate stock clips. A speed change was
  read on a long shot that had none.
- Shape matches are mixed: some pairs look matched to the eye, some only
  to the arithmetic. No shape is recognised as an object; "two round
  things" is beyond it without a model.
- Picture-in-picture in her own clips: the strict limit that removed three
  false matches also means it found none. It needs a shot filmed for it.
- A sound's "strength" is against its own clip; loudness is checked too,
  but a quiet room's loudest sound can still rank first with a "weak" note.
- Narrative and emotion are intensity curves. Why a film moves someone is
  not read, and the Ask tab says so.
- The Ask tab reads English keywords.
- Remix's own cut ran 20 s for 13 asked and used one clip twice; with only
  techniques the proof still carries Remix's own captions; a 4:3 clip shows
  side bars in a wide frame.
- Every threshold is a prior from one film and one set of sample clips.
- Tried in the app by clicking: open the timeline, open a reading, mark and
  see what would be saved, ask, find, put on the edit, Undo. Not tried:
  dragging on the ruler (the test pane cannot drag), a long reference, a
  reference learnt from a link, more than one reference open in a sitting.
  Saving and removing a technique from the screen were tried once.
- Nothing was judged by sarah or barbie yet.
