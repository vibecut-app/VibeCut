# 10 — How unique VibeCut is, and what to learn (October 2026)

2026-10-26. The user's question: "the product we have right now and what
they have online — what should we learn, how unique is our product?"
Built on the 2026-10-24 scan (`09-competitors-2026-10.md`, still holds two
days later) plus fresh web checks on Vyra, CapCut, YouTube, Descript,
Captions / Mirage, Eddie, Clippra and AIVlog (vendor pages, trade press,
app listings; sentiment data stays thin). "Learn" means the idea, never
code, assets, fonts or templates (NOTICE; the font rule in CLAUDE.md).

## The short answer

The **position** is unique. The **features** mostly are not. The thing
that would make the position defensible — calibrated thresholds — is the
one thing still undone.

## How unique

**The pitch is still open.** Nobody else sells craft. The market sells
speed, templates and generation, and the two giants are moving further
that way: CapCut's 2026 suite is auto-edit plus captions in 130+ languages,
hundreds of TTS voices and AI avatars; YouTube's Edit with AI is in 15
markets and labels what it makes with SynthID as AI-made. "No amateur
tells, only frames you filmed, nothing leaves your Mac" has no direct
competitor.

**Almost every single feature exists somewhere.**

| Ours | Who else has it |
| --- | --- |
| Beat-cut from your own clips | CapCut AutoCut, YouTube Edit with AI, Apple Memories, Clippra, AIVlog |
| Chat edits on a timeline | Vyra, Descript Underlord, ChatCut |
| Copy a reel's rhythm | Vyra (reference), Edits "Use template" |
| Notes on your own cut | Eddie Feedback Mode |
| Voiceover over the picture | YouTube Edit with AI (English / Hindi, generated) |
| Captions, fonts, word art, effects | CapCut, Captions, every mobile editor |
| Post from the app | YouTube, TikTok, Edits (inside the platform itself) |

A buyer reading feature lists will not see us as different.

**What is genuinely ours** is the layer underneath:

- every cut measured, the number behind each verdict (`cutgrammar/`,
  `seams.py`, `cutnotes.py`);
- worth and scene grammar in the picker (`worth.py`, `vlog.py`,
  `house.py`): the edit is about the day, not the face;
- a taste model trained on real edits against damaged copies (`taste/`),
  with "which do you like better?" refitting it;
- caption memory that writes in the creator's own words (`captionmem.py`),
  and habits that carry from one video to the next (`habits.py`);
- the price shown before any model is called, and the rules' edit always
  there for free;
- local-first: clips never leave the Mac unless posted; nothing generated;
  no watermark; no content licence.

Nobody online explains their cut or learns the creator's lines. That is
the moat, and it is invisible in the UI unless we point at it.

**The honest weakness.** The uniqueness claim rests on thresholds that are
still guesses (CLAUDE.md, "the rule that matters most"; one calibration
record, 18 vs 18, with the bad side from one shoot). "No amateur tells" is
a promise anyone can print. Until the grammar is calibrated on real good
and bad edits, we have the same claim as Clippra with better internals.
Two more structural gaps: we are a Mac web app while every mass-market
tool lives on the phone where the clips are filmed, and nothing on the
model paths has been run against a live model yet.

## What to learn — ranked

1. **Be there when the clips are** (YouTube, GoPro Quik). Our Make waits
   on two picks. Start the default draft in the background with the
   remembered answers once clips are read; never paywalled, switchable
   off. Carried over from 09 #7; still not built.
2. **Mobile is where the audience is.** Not a feature — a decision. The
   decode-once index (`load_index`) and the browser-side caption pipeline
   are the parts that would travel; Vision, Speech and the geocoder are
   Apple's on both platforms.
3. **One "how I edit" paragraph** (Descript saved instructions). Ours is
   spread over the profile, rules, habits and caption voice. One editable
   box the creator owns, shown next to what VibeCut has learned (09 #6).
4. **Mood swap that re-cuts** (Apple Memory Mixes). Look chip, bed and
   beat snap exist apart; the song swap of 2026-10-24 is half of it. One
   swipe = song + pace + look, one undoable turn (09 #3).
5. **Find a moment by describing it** (Cutback Selects). Labels,
   laughter, places and hours are indexed. A search box on Media, no
   model; say "nothing matched", never pad (09 #4).
6. **A way out for the pro** (Eddie v3 / v4, Cutback, Gling). FCPXML
   relinking the original clips, so a creator who outgrows VibeCut keeps
   the cut (09 #8).
7. **Say the trust promises aloud.** YouTube's AI edits carry an AI label;
   ours never would, because nothing is generated. CapCut's perpetual
   licence and Quik's save paywall are the top grievances. Copy only
   (09 #10).

Done since 09: notes on your own cut (#1, `cutnotes.py`, 2026-10-24);
voiceover, dropped or held-to-record (2026-10-26).

## What not to learn

Generative restyling or b-roll (the non-goal), template feeds, virality
scores, credit metering that surprises the bill. All three giants are
betting on these, and the complaints they draw are our opening.

## What changed since 09 (web, 2026-10-26)

- Eddie: v3 (Apr 2026, "Night Shift" overnight rough cuts, multicam sync),
  Logging v2 (Jun, up to five topics per clip to steer the cut, 20-hour
  Pro+ tier), v4 announced for IBC (project files to Premiere / Resolve /
  Avid / Final Cut). Fully pro-facing now; not our user.
- Captions / Mirage: 20 M users, $75 M raised (Mar 2026) for its own
  models; has moved from captions to auto-editing and eye-contact
  correction. Generative at the core.
- Descript Underlord: model picker (Claude Sonnet 5 among them), premium
  models cost more credits; v2 faster and cheaper.
- CapCut: 2026 AI suite (Auto-Edit, 130+ caption languages, 269 voices,
  avatars); AutoCut still strongest on speech-heavy footage, not on the
  web version.
- YouTube Edit with AI: 15 markets per YouTube Help; SynthID + AI label
  on every edit it makes.
- Clippra: still beta, one listing, no pricing. AIVlog (Feb 2025 listing):
  highlights + effects + music + subtitles, "95% of your time".
- Nothing new found on Vyra or Instagram Edits.

## Sources

capcut.com/help/auto-cut-in-capcut · bibigpt.co (CapCut 2026 suite) ·
ppc.land and alternativeto.net (YouTube Edit with AI) ·
help.descript.com (Underlord), createwith.com (Claude in Underlord) ·
redsharknews.com and nofilmschool.com (Eddie v3 / v4), cined.com (Logging
v2) · hunted.space (Clippra, AIVlog) · rutab.net (Mirage funding) ·
`09-competitors-2026-10.md` and its sources.
