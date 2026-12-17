# User journey tests

Run here on synthetic clips, AI off. "Mac" = needs her machine (Vision,
voice, real footage).

| Scenario | How | Last result (2026-12-17) |
| --- | --- | --- |
| A First-time vlogger | `qa/e2e.py` case A/B + clicking through Home → Export | Pass. One clip: read 4.3 s, first cut 62 s, export 7.2 s. Eight clips: read 7.2 s, first cut 12.3 s, export 35.5 s, file checked |
| B Manual editor | trim, then quick fixes and length slider | Pass after W01 |
| C Selective AI revision | needs AI on | Not run (no spend without her yes); quick fixes checked as the free part |
| D Returning creator | close, reopen, edit again | Pass: hand flags and edits survive reopening |
| E Large library | 60 clips through Home | Pass: read 21 s, Make 41 s, 43 shots |
| F Poor footage | 26 edge fixtures (black, blur, tiny, silent, photo) | Rough cut leaves the black and blurred ones out with a reason on the tile |
| G Audio-heavy | Mac (talk reading) | Not run here |
| H Recovery | reload while reading; moved clip | Pass after W02, W03 |
| I Repeated AI/manual | quick fix ↔ hand edit ↔ undo | Pass (in `test_hand_edits.py`) |
| J No-AI user | everything above ran with AI off | Pass |
