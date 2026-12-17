# Workflow audit

## How the baseline was taken (2026-12-17)

- Cloud container, Linux, AI off, no keys, main 3c20da6.
- App: `VIBECUT_CACHE=/tmp/vcqa/cache VIBECUT_PORT=8790 python3 -m web.backend`
  with ffmpeg 9 from imageio-ffmpeg first on PATH (the system ffmpeg 6.1
  can't export).
- Clips: `qa/fixtures.py` (now runs off macOS: libx264 instead of
  VideoToolbox, a tone instead of `say`) gives 8 wide, 6 upright and 26 edge
  cases; 60 more drawn clips for the large library.
- Driven in headless Chromium (Playwright) by clicking what a person would,
  plus `qa/e2e.py` cases A and B (pick, create, read, make, export, check
  the file).
- Linux has none of the Mac's readers (Vision, sound classifier, speech,
  places), so labels, faces and talk are missing here. Findings that depend
  on them are left to the Mac.

## What works end to end

Home → Start with my clips → Create film → clips read with "Reading clip n
of N" → What are we making? → Make with its stage list → the edit plays
back (editor pass) → Watch → Export → a valid file (1920x1080, -14.2 LUFS,
length as the timeline, download identical to the saved file).

## The ten problems found (internal ranking)

| Id | Prio | Problem |
| --- | --- | --- |
| W01 | P1 | Quick fixes ("Too slow", "Too chaotic", "Less text", ...) and the length slider re-cut shots and captions she had just changed by hand. Nothing said so. |
| W02 | P1 | Reloading the page while clips were read showed an empty "Add your clips" page; the reading went on unseen. |
| W03 | P1 | A clip whose file moved was silently dropped from the project on open and saved that way: its shot played black, export failed, nothing on the page said why. |
| W04 | P2 | Watch sometimes opens on a black picture until the player loads the first clip. |
| W05 | P1 | "Try another direction" replaced a hand-edited cut without asking. |
| W06 | P2 | "Kept / Left out" means the rough cut's call on the Clips page and "in the video or not" in the editor's Media panel: same words, two meanings (sarah chose the Media words on 2026-10-13). |
| W07 | P2 | No way to say "use this clip" / "never use this" / favourite before a Make beyond the rough cut's keep / leave out. |
| W08 | P2 | Export offers only captions and music switches: no file name, no other frame (that is in Share, after the export). |
| W09 | P2 | Home's "Continue editing" opens the most recently touched film even if it is empty; no search or duplicate on Home. |
| W10 | P2 | At phone width the editor overflows (known from the 12-14 QA); a double click on Send in AI Edit sends and stops (AI only). |

Large library (60 clips): read in 21 s, Clips grid stays light (thumbnails
only), Make 41 s to a 43-shot cut. No problem found at that size.
