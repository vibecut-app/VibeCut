# VibeCut private beta: QA release report

2026-12-14. Branch `feature/beta-qa` (from `origin/main` 7b08ff0). Tested on one
Mac (macOS 26, Chromium 160 headless through Playwright, ffmpeg 9), first on this
branch and then on `integration/private-beta`.

Every line below is one of **PASS**, **FAIL**, **BLOCKED** (could not be run, and
why) or **NOT TESTED**. Anything driven by a stand-in model is marked **MOCKED**;
no live AI call was made and no API credit was spent.

## Recommendation

**Ship the private beta from `integration/private-beta` as a hosted, invite-only
copy with AI off, after merging the two fixes this branch still holds
(below, "To merge").** Tell testers it is for a desktop browser.

The P1 items 1, 3 and 5–8 below were found on main's flow and were **not re-run on integration**; assume they are still there.

Do not ship: a non-hosted copy on a shared address (no sign-in, one shared
project for everyone), AI editing switched on (never run against a live model),
or the phone layout.

What that recommendation rests on: the whole first-time path (pick clips, read,
make, watch, edit, undo, export, download, reopen, delete) was walked in a real
browser on both branches, 11 kinds of footage were pushed through it, and every
exported file was opened and measured. It does **not** rest on unit tests.

## What was wrong and is now fixed (on this branch)

| # | Sev | What a tester would have seen | Fix | In integration? |
|---|---|---|---|---|
| 1 | P0 | "New film" / "Add a folder" on Home: pick clips, nothing happens. The front door was dead in Chromium. | `Projects.tsx`: read the picked files before the input is reset | yes |
| 2 | P0 | "Finding music and its drop…" for 28 minutes, no way out (two stalled song downloads). | `bed.py`: the free catalogues get 90 s (`VIBECUT_MUSIC_WAIT`), then the built-in songs | yes |
| 3 | P1 | A bad file showed three lines of ffprobe output with the server's folder paths. | `indexer.py`: "this file is empty" / "not a video VibeCut can open…" | yes |
| 4 | P1 | Start a Make, go Home, start another film: the first film's cut (and its clips) landed on the second. Its preview was black and it could not export. | `app.py`: a Make lands only on the film it was started for | **no** (3d0f101) |
| 5 | P1 | The built-in songs could fail to render when two things asked for the same song at once (a Make then had no music). | `songpack.py`: each render writes its own temp file | **no** (e8a218f) |
| 6 | P2 | With one song catalogue slow, a Make waited the full 90 s and then threw away the songs the other had already found. | `bed.py`: songs in hand are used after a 6 s grace | **no** (679adbd) |

Each has a test: `tests/test_bed_wait.py`, `test_import_errors.py`,
`test_songpack_race.py`, `qa/make_race.py` (live), and case A–K of `qa/e2e.py`
for the picker.

## Still open

### Blockers for anything beyond this beta's shape

| Sev | Issue | Detail |
|---|---|---|
| P0 if exposed | **A non-hosted server has no accounts and one shared project.** Client B creating a film switches client A's open film; B sees every film. | By design for one person on their Mac. Hosted mode (`VIBECUT_HOSTED=1`) fixes it: see Isolation. **Only deploy hosted.** |
| BLOCKED | **Live AI editing** (chat, AI planner, AI check) | No key with credit, and spending needs the owners' yes. Everything about it below is MOCKED. |
| BLOCKED | **Sample project** | `GET /api/sample` on integration answers `ready: false`: `samples/manifest.json` is git-ignored, so no prepared set exists. Home shows no sample; nothing breaks. |

### P1 (a first-time user would stumble)

1. **Refresh while clips are being read** leaves the page on "Add your clips" after the server has finished reading them; a second reload shows them. Repro: Create film with 6 clips, reload at ~4 s. Expected: the reading progress comes back. Fix: on load, if the project has an import job running, resume polling it (`App.tsx`; not changed here because other branches are in that file). Shot: `report/shots/refresh-2.jpg`.
2. **(main's flow only; does not happen on integration.)** The frame from the last film is applied to the next one silently: after one vertical film, horizontal clips came out 1080x1920, and the reverse. On integration, wide → vertical → wide footage each came out in its own shape.
3. **A clip that has gone missing: black preview, no words.** Export does say "can't find the file for shot 1 on disk any more" with Try again; putting the file back is only picked up after adding the clip again. Shots: `missing-2.jpg`, `missing-4.jpg`.
4. **Phone width (390x844): the editor and Watch overflow to ~755 px**; Export, Undo and the AI switch are off screen. Landing and Home are fine. Say "desktop only". Shot: `r-mobile-editor.jpg`.
5. **Double-click on Send in AI Edit = send, then Stop.** The answer is thrown away and still billed ("The stopped answer cost 2¢"). MOCKED. Fix: ignore a second click within ~500 ms, or make Stop a separate button.
6. **Cold first Make can be slow.** With no songs cached, up to 90 s goes to the music wait; on a fresh cache under heavy load one AI-on Make took over 12 minutes (song pack rendering plus background analysis). For the beta: prewarm the cache on deploy and consider `VIBECUT_MUSIC_WAIT=20`.
7. **Deleting a film leaves its uploaded clips on the server**, and an interrupted upload leaves a partial file. On a hosted copy the gateway says data is deleted `VIBECUT_KEEP_DAYS` after a person was last seen (NOT TESTED).
8. **Export into a folder that can't be written** fails only after the whole render, with `[Errno 13] Permission denied: '/…/name.mp4'`. Try again works once the folder is fixed; nothing is lost. Shot: `storage-1.jpg`.

### P2 (polish)

- After a server restart mid-Make the film opens with a plain rules edit and no word that the Make did not finish.
- History reads like a developer log ("Planned as 1 chapter before cutting… The taste model chose each stop…").
- The app's own file check flags its own title as "too quick to read", and says "1 sound carry became a cut".
- The film is "Project 1" while its file is "A Friday in my life …mp4".
- AI error text names `web/.env`; AI-off text says "There's no AI key on this Mac".
- Landing says "Runs on your Mac · No upload", untrue for a hosted copy.
- Export Cancel works (4 s, no file left) but shows no "cancelling".
- One-time "Make your profile" form after the first export covers the page until dismissed.
- Profile page rows scroll sideways at laptop widths.
- Seen once each, not reproduced: `GET /api/mix/….wav` 500 during a photo+video film; the preview's video failing to load (error 4) right after a Make.
- `httpx` is needed by the tests and is in no requirements file.

## Results

### 1. Setup and existing tests

| Check | Status | Note |
|---|---|---|
| Frontend type-check and build (both branches) | PASS | |
| App starts, AI off, no keys | PASS | 2–19 s (first start builds the Mac helpers) |
| Existing Python tests, `feature/beta-qa` base | 115 of 131 PASS in parallel; 16 FAIL | Triage: 9 pass when run alone (timeouts under load), 4 are stale tests (Cozy's joins changed 2026-12-11; `bed.MOODS` grew), 1 is an ffmpeg-9 fixture problem, 1 undetermined (`test_tutorial`), 1 probable stale (`test_prefer`). None caused by this branch. |
| Frontend tests | PASS alone | one 200 ms timing assertion fails under load |
| Tests touching this branch's changes (`test_make`, `test_frontdoor`, `test_scene_lock`, `test_songpack`, `test_bed_wait`, `test_import_errors`, `test_upload_safety`, `test_songpack_race`) | PASS | |
| Integration: `test_make`, `test_export`, `test_board`, `test_hosted`, `test_hosted_gateway`, plus this branch's four | PASS | at f424a05 + this branch. At the earlier tip fd68a9a `test_hosted_gateway` had 3 failures (hosted AI Make); gone at f424a05. |
| Integration's full test list and `release/verify.sh` | NOT TESTED by QA | |

### 2. First-time journey (real browser, fresh profile, AI off)

| Step | `feature/beta-qa` | `integration/private-beta` |
|---|---|---|
| Landing page | PASS | PASS |
| Home, pick clips, Create film | PASS (after fix 1) | PASS |
| Clips read, kept / left out with reasons | PASS | PASS |
| Sample project | NOT TESTED (not on this base) | BLOCKED (no prepared set) |
| Brief | PASS (Story page, Create first cut) | PASS ("What are we making?", Skip just make it) |
| First cut made, Watch opens | PASS (after fix 2) | PASS |
| Preview plays (picture and sound advancing) | PASS | PASS (picture) |
| Timeline: split, undo, redo, ⌘Z | PASS | PASS |
| Timeline: select a shot, delete it, undo | PASS | NOT TESTED |
| Make it again | PASS | NOT TESTED |
| Export, Download (bytes equal the saved file) | PASS | PASS |
| Reopen from Home (edit, history, export kept) | PASS | PASS |
| Delete from Home (confirm, clear wording) | PASS | PASS |
| Quick fix on Watch ("Too slow": 9 s → 6 s, said in words, Undo restores) | n/a | PASS (that one chip; the other seven NOT TESTED) |

### 3. Footage matrix (`qa/e2e.py`, fixtures from `qa/fixtures.py`)

Integration column: all 11 cases at fd68a9a; B, C and H again at f424a05 with this branch merged in and the default 90 s music wait.

Each case: pick → read → make → preview → export → the file measured → download.

| Case | beta-qa | integration |
|---|---|---|
| A one short clip | PASS | PASS |
| B eight horizontal clips | PASS | PASS |
| C six vertical clips → 1080x1920 | PASS on a first film; wide after a wide film (P1 #2) | PASS, also straight after a wide film |
| D mixed: vertical, wide, square, rotated, iPhone HEVC .MOV, HEVC .mp4, variable frame rate, silent, talking, music | PASS | PASS |
| E unicode and spaced names, same bytes twice, same name twice | PASS | PASS |
| F only broken files (empty, cut short, random bytes) → named, no crash | PASS | PASS |
| G broken among good → good ones made into a film | PASS | PASS |
| H photos (jpg, png, heic) with videos | PASS | PASS |
| I a .txt file → refused in words | PASS | PASS |
| J a 0.4 s clip alone → read, no crash | PASS | PASS |
| K a 5-minute clip with short ones | PASS | PASS |
| A file near a size limit | NOT TESTED | NOT TESTED (hosted caps request bodies; the cap itself was not exercised) |

### 4. Exports (`qa/validate_export.py`, every exported file above)

PASS on every file: decodes start to end; H.264 yuv420p, square pixels, no
rotation flag; 1920x1080 or 1080x1920 as the frame says; length within a frame
of the timeline; AAC 48 kHz stereo, same length as the picture; no clipping
(peaks −2.8 to −4.4 dBFS); −13.5 to −15.3 LUFS; no black or silent stretches;
frame count matches; BT.709 tags; captions present and no watermark on the
contact sheets (`report/shots/17-export-contact.jpg`, `CD-contact.jpg`). One
INFO: the title sits over a still picture for ~3 s on synthetic clips.

### 5. Conversational editing: MOCKED (stand-in model, `qa/mock_ai_server.py`)

These prove the app's plumbing around the model, not what a real model does.

| Check | Status |
|---|---|
| Price shown before a Make and before each message ("Send · 2–4¢"); nothing sent without it | PASS (mocked) |
| "Remove shot 2": that shot goes, the rest unchanged, Undo restores | PASS (mocked) |
| Rename the title; an unsupported request is explained and changes nothing | PASS (mocked) |
| A marked stretch (0:04–0:06) + "remove these seconds": exactly 2.5 s go, shots outside unchanged, Undo exact | PASS (mocked) |
| The ten commands in the brief ("Make the opening faster", "Make this a 15-second Reel", "Use more shots of my friends", …) against a live model | **BLOCKED** |
| Preview = timeline = export after an AI edit | PASS for the mocked edits (export length matched) |

### 6. Failure and recovery

| Check | Status |
|---|---|
| AI timeout, bad key, rate limit, 503, dropped connection, unreadable answer: one provider call each, edit unchanged, readable message, Try again works | PASS (mocked) |
| Double-click Make: one provider call, one job | PASS (mocked) |
| AI planner answer unusable: falls back to the rules and says what the try cost | PASS (mocked) |
| Server restart mid-Make, reload: film and clips intact | PASS (no word that the Make stopped: P2) |
| Refresh while clips are read | **FAIL** (P1 #1; data intact) |
| Close and reopen a film | PASS |
| Cancel an export; export twice in a row | PASS |
| Export folder not writable | PASS for no lost work; message is raw (P1 #8) |
| Source clip missing | Export: PASS (readable, retry). Preview: **FAIL** (P1 #3) |
| Interrupted upload | PASS for the app; leaves a partial file (P1 #7) |
| Stalled song download | PASS (after fix 2) |
| Make on one film, switch films | PASS (after fix 4) |
| Network drop in the browser mid-edit | NOT TESTED |

### 7. Isolation and privacy

| Check | Status |
|---|---|
| Non-hosted server: two clients are isolated | **FAIL** by design (see blockers) |
| Hosted (`qa/hosted_isolation.py`, two invite codes made up for the run): no code → 401; wrong code refused in words; sign-in from another site's page refused; B's film list empty; B cannot open, delete, play or import A's film, clip or uploaded file by id or path; B cannot read a server folder; leaving ends access; the same code returns to the same film | PASS (22 checks) |
| Upload names with `../`, absolute or Windows-style paths stay inside the uploads folder; non-media refused, nothing written (`tests/test_upload_safety.py`) | PASS |
| Endpoints added by other branches after the hosted audit (noted in `release/INTEGRATION_MAP.md`) | NOT TESTED one by one |
| Data deletion after `VIBECUT_KEEP_DAYS`, spend ledger, worker limits | NOT TESTED |

### 8. Layout

| Size | Status |
|---|---|
| 1440x900: landing, home, editor, watch | PASS |
| 1280x800: same | PASS (profile rows scroll sideways: P2) |
| 390x844: landing, home | PASS |
| 390x844: editor, watch | **FAIL** (P1 #4) |

## Measured performance

The machine was shared with several other agents (load average 60–230 for
most of the day, 15–45 at the end), so the first column is a worst case.

| | beta-qa, heavy load | integration, lighter load |
|---|---|---|
| Server start | 8–19 s | 3–4 s |
| Upload + read, 1–8 short clips | 15–70 s | 4–7 s |
| Upload + read, a 5-minute clip + 3 | 125 s | 41 s |
| First cut (songs cached) | 17–38 s | 11–20 s |
| First cut (no songs cached) | 105–161 s, 90 s of it the music wait | not measured |
| Export | 4–5× the film's length (87 s for 17 s) | about 1× (17 s for 17 s) |
| Server memory | 40–220 MB | not measured |
| Disk after a day of tests | 1.4 GB cache, 736 MB of it downloaded songs | |

AI cost, from the app's own estimates against the stand-in (nothing was spent):
about $0.04–0.09 per AI-planned Make, 2–4¢ per chat message. A failed or
stopped call is still counted.

## Repeatable suite

```bash
python qa/fixtures.py                       # deterministic clips -> /tmp/vcqa/fx
python qa/e2e.py --base http://127.0.0.1:PORT --exports <exports dir>   # cases A–K, refuses if AI is on
python qa/validate_export.py <file.mp4>     # one export, measured
python qa/make_race.py --base http://127.0.0.1:PORT
python qa/hosted_isolation.py --repo <checkout>     # starts its own hosted copy
python qa/mock_ai_server.py                 # the app against a stand-in model (MOCKED runs only)
bash qa/run_existing_tests.sh <out dir>     # every tests/test_*.py, offline, keys blanked
python tests/test_bed_wait.py tests/test_import_errors.py tests/test_upload_safety.py tests/test_songpack_race.py
```

Start the server under test with every paid key blank (`OPENAI_API_KEY=
ANTHROPIC_API_KEY=`) and its own `VIBECUT_CACHE` / `VIBECUT_EXPORTS`.

## To merge

Branch `feature/beta-qa`, head `679adbd` plus this report's commit. It merges
into `integration/private-beta` (f424a05) with no conflicts; that merge was
built and tested in a scratch checkout only. Nothing was pushed to main,
deployed, or changed in another agent's worktree.

```bash
git checkout integration/private-beta
git merge feature/beta-qa        # brings 3d0f101, e8a218f, 679adbd and qa/ updates
```

Product files changed (6): `web/frontend/src/components/Projects.tsx` (one
line), `web/backend/bed.py` (`candidates` waits at most `VIBECUT_MUSIC_WAIT`;
`online` takes an optional `found` list), `web/backend/indexer.py`
(`plain_error`), `web/backend/app.py` (three lines in `api_make`),
`cutgrammar/songpack.py` (temp file name). Shared-interface notes: anything
that replaces `bed.online` in a test must accept `found=None`; `MAKE` gains a
`pid` key.

Screenshots: `qa/report/shots/`. Raw results of the last runs were in
`/tmp/vcqa/` (not kept in the repo).
