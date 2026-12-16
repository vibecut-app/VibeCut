# Integration map: private beta

Branch `integration/private-beta`, built on `origin/main` `8d8f2c3` (PR #82).
Everything here was read from git and from test runs on 2026-12-14; the
branches are still moving, so rerun `release/verify.sh` and recheck the tips
before trusting a line.

## Which branch is which (verified, not assumed)

| Area | Branch | Worktree | What it holds |
| --- | --- | --- | --- |
| Deployment | `claude/hosted-beta` | `.claude/worktrees/hosted-beta` | Dockerfile, `.replit`, `replit.nix`, `hosted.py`, `gateway.py`, `budget.py`: an invite-only web copy, one worker per tester |
| Creative intelligence | `feature/creative-intelligence` | `creative-intelligence` | `cutplan.py`, `direct.py`, `reading.py`, `screening.py`, `knowledge.py` |
| Sample onboarding (footage) | `feature/sample-onboarding` | `sample-onboarding` | `samples/footage.py`: builds sample clips from a manifest |
| Sample onboarding (app side) | `claude/beta-activation` | `beta-activation` | first run: `sample.py`, `quick.py`, `analytics.py`, "What are we making?", "Would you post it?" |
| QA | `feature/beta-qa` | `beta-qa` | `qa/` (fixtures, export validator, UI suite, mock AI), two bug fixes |
| Creative research | `feature/creative-research-engine` | `creative-research-engine` | `creative_research/` package, not imported by the app |
| Performance | `feature/performance-optimization` | `performance-optimization` | `perf.py`, memoised replays, parallel export and indexing |
| Creative assets | `feature/creative-assets` | `creative-assets` | drawn assets on the graphics layer |
| Motion graphics | `claude/hyperframes-graphics` | `hyperframes` | motion designs, optional HyperFrames renderer |

Not part of this: the main checkout (`claude/finish-the-video`) holds an older,
uncommitted copy of the creative-intelligence work plus a first research
provider (`research.py`). Both are superseded by what `feature/creative-intelligence`
committed (`knowledge.py`); nothing was taken from there and nothing there was touched.

## Dependencies between them

```
origin/main (#82: editorial.py, the AI editor)
 ├─ creative intelligence ──┐  make.py, app.py
 ├─ performance ────────────┤  app.py, board.py, export.py, indexer.py
 ├─ beta activation ────────┤  make.py, app.py, api.ts, App.tsx, Projects.tsx  (needs samples/manifest.json)
 │    └─ sample onboarding  │  samples/footage.py reads the same manifest; its test imports web.backend.sample
 ├─ QA ─────────────────────┤  bed.py, Projects.tsx
 ├─ hosted beta ────────────┘  touches all of the above + sample.py (collision)
 ├─ creative research       standalone package; reaches the director only through knowledge.py
 └─ creative assets ⟂ motion graphics   (conflict with each other in 6 files)
```

## Overlapping files, and what was done

| File | Touched by | Outcome |
| --- | --- | --- |
| `web/backend/make.py` | main #82, creative intelligence, activation, hosted | 3 rounds of conflicts, all "keep both" (below) |
| `web/backend/app.py` | all of them | conflicts with creative intelligence, activation, hosted; kept both |
| `web/backend/sample.py` | activation and hosted each **created a different module** | activation's stays `sample.py`; hosted's is now `sample_clips.py` |
| `web/backend/export.py` | performance (parallel shots), hosted (time limit) | parallel render kept, hosted's time check runs at the start of each shot |
| `web/backend/indexer.py` | performance (`LISTENERS`), hosted (worker count) | both |
| `web/frontend/src/api.ts` | activation, hosted | `MakeJob` carries both sets of fields; hosted's `api.sample` renamed `api.sampleClips` (two keys had the same name) |
| `web/frontend/src/components/Projects.tsx` | QA, activation, hosted | both sample buttons kept (rule below) |
| `web/frontend/src/App.tsx` | activation, hosted | imports of both |
| `graphics.py`, `resources.py`, `App.tsx`, `Graphics.tsx`, `graphicDraw.ts`, `types.ts` | creative assets vs motion graphics | **not merged**: each merges cleanly alone, they conflict with each other |

## Compatibility decisions made while merging (each is reversible)

1. **Two AI planners.** Main's #82 put `editorial.py` inside Make; creative
   intelligence put `cutplan.ask` in the same place. An AI Make with no
   direction picked still uses main's AI editor. The cut-plan director runs
   when a creative direction is picked (`trend: "dir:…"`) or a plan is posted
   (`POST /api/make {cut}`). Which planner is the default is the owners' call.
2. **Two sample features.** The first run's prepared set (`GET /api/sample`,
   `POST /api/sample/open`) and the hosted made-up shoot (`POST /api/sample`)
   are both there. On a hosted copy the made-up shoot is offered only when no
   prepared set is ready, so Home never shows two "try a sample" buttons.
3. **Make's job** carries the trace (creative intelligence), `found` /
   `failed_at` / `skip_music` (activation) and `ai_failed` / `planner` (hosted).
   A hosted AI Make that fails is a failed Make (`strict_ai`); elsewhere the
   rules take over as before.
4. **The vibe list** (`/api/brief/setup` `trends`) now also lists the creative
   directions. Same shape `{id, name, line}`; `Setup.tsx` needed no change.

## API and data changes to know about

- New endpoints: `/api/make/package`, `/api/make/trace`, `/api/screen`,
  `/api/screen/revise` (creative intelligence); `/api/sample` (GET),
  `/api/sample/open`, `/api/analytics`, `/api/quick`, `/api/make/{id}/skip-music`
  (activation); `/api/sample` (POST), `/api/_worker/busy`, the gateway's
  sign-in (hosted). **The hosted firewall is a list of desktop-only endpoints
  to refuse (`hosted.DESKTOP_ONLY`); endpoints added by the other branches
  after the hosted audit are not on it and were not audited for a shared server.**
- Project folder gains `make-trace.json`, `cutplan/`, `screening/`. Project
  records gain new event kinds (`make_failed` and others); no stored field changed meaning.
- No database migration. Hosted data lives under `VIBECUT_DATA` (one folder per tester).
- Model interface: nothing changed in `oai.py`'s callers' contracts; hosted
  adds `OPENAI_BASE_URL` and a spend ledger (`budget.py`).

## Environment variables added

| Variable | From | Needed for |
| --- | --- | --- |
| `VIBECUT_HOSTED`, `VIBECUT_SECRET`, `VIBECUT_INVITE_CODES`, `VIBECUT_DATA`, `PORT` / `VIBECUT_HOST` | hosted | a hosted copy (it refuses to start without the secret; nobody can enter without a code) |
| `VIBECUT_HOSTED_AI`, `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `VIBECUT_LEDGER` | hosted | AI on a hosted copy; off without the owner's explicit switch |
| `VIBECUT_INDEX_WORKERS`, `VIBECUT_SHARED_CACHE`, `VIBECUT_LINKS`, `VIBECUT_WORKER_SOCK`, `VIBECUT_WORKER_TOKEN` | hosted | tuning and the gateway's own plumbing |
| `VIBECUT_DIRECTOR`, `VIBECUT_KNOWLEDGE` | creative intelligence | `0` turns the director off; a file of reference knowledge |
| `VIBECUT_SAMPLE_DIR`, `VIBECUT_SAMPLE_SET` | activation | where the prepared sample lives |
| `POSTHOG_KEY`, `POSTHOG_HOST`, `VIBECUT_ANALYTICS` | activation | analytics; nothing is sent without a key |
| `GEMINI_API_KEY`, `YOUTUBE_API_KEY`, `VIBECUT_RESEARCH`, `VIBECUT_RESEARCH_CONFIG` | research engine | only its own CLI; the app never calls it |
| `VIBECUT_HYPERFRAMES` | motion graphics (not merged) | — |

None of these has a value anywhere in the repo. `release/verify.sh` blanks
every paid key before it runs, so verifying never spends anything.

## Dependencies

`requirements.txt` now pulls `web/requirements.txt` (fastapi, uvicorn); no new
Python package. No new npm package. The Docker image installs ffmpeg from apt;
the Mac-only helpers (Vision, sound, speech, places) are absent on Linux and the
app says so where they would act.

## Files that the code expects but git ignores

`.gitignore` ignores `*.json` with a list of exceptions.

- `samples/manifest.json`: was missing, **now committed** (sample onboarding
  added `!samples/*.json`). The clips themselves are not in the repo by
  design: `python samples/footage.py` fetches and builds them on the server.
- `creative_research/config.default.json` and the library's JSON (research
  engine): **still not committed.** The package imports, its own test fails
  on the missing file, and the director falls back to its own knowledge file.
  The owner has to add a `!creative_research/**/*.json` line and commit them.

## Found and fixed while integrating

- QA's "Make no longer waits forever on music" threw away the songs one
  catalogue had returned when the other stalled past the wait
  (`tests/test_songpack.py` went from 1 failing check to 3). Fixed here, then
  QA landed its own fix (`679adbd`), which is the one kept.
- Merging activation onto creative intelligence put three of `make.Job`'s
  fields inside a method; caught by `tests/test_beta.py`, fixed in `b0dab08`.
- The research engine's `retrieve_editing_patterns(...)` did not match the
  director's provider shape; creative intelligence added the adapter
  (`knowledge.py`, `670e88a`), so no glue was written here.
