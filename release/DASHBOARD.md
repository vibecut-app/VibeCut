# Release dashboard: private beta

Integration branch `integration/private-beta` (local only, not pushed), built on
`origin/main` `8d8f2c3`. Last filled in 2026-12-14 16:58 PST from git and from
`release/verify.sh` runs on this Mac. Rerun the command and recheck the tips
before relying on a row; the feature branches were still moving all afternoon.

| Feature | Branch | Latest commit | Implementation | Integration | Tests on the integration branch | Remaining blockers |
| --- | --- | --- | --- | --- | --- | --- |
| Deployment (hosted, invite-only) | `claude/hosted-beta` | `cfc724f` | Committed; worktree clean | **Merged** (8 conflicts resolved, kept both sides) | `test_hosted` PASS, `test_hosted_gateway` PASS. Docker image built and run on localhost: no code → 401, with a code → the tester's own worker answers, AI off | Not run on Replit or any real host. Endpoints added by the other branches are not on the hosted firewall's list and were not audited for a shared server. The owner must set `VIBECUT_SECRET` and `VIBECUT_INVITE_CODES` |
| Creative intelligence (directions, cut plans, screening) | `feature/creative-intelligence` | `670e88a` | Committed; worktree clean | **Merged** (conflicts with main's AI editor resolved) | `test_cutplan`, `test_direct`, `test_direct_api`, `test_reading`, `test_screening`, `test_knowledge` PASS | Never run against a live model. Which AI planner is the default (main's AI editor or the cut-plan director) is the owners' decision; main's stays default here |
| Sample footage | `feature/sample-onboarding` | `85735c7` | Committed; worktree clean | **Merged** | `test_sample_footage` PASS | The clips are not in the repo by design: someone has to run `python samples/footage.py` on the server (it downloads from Wikimedia Commons). Not run here |
| First run / activation | `claude/beta-activation` | `b8bca64` | Committed; worktree clean | **Merged** (2 rounds of conflicts) | `test_beta` PASS, frontend tests PASS | Analytics send nothing without `POSTHOG_KEY`. Two sample buttons exist (prepared set, hosted made-up clips); the rule picked here shows one at a time |
| Performance | `feature/performance-optimization` | `6e68b20` | Committed; worktree clean | **Merged** (clean) | `test_perf` PASS, `test_export` PASS | Its benchmark scripts were not rerun on the merged branch |
| QA | `feature/beta-qa` | `296b79a` | Committed; worktree clean | **Merged** (all six of its fixes are in) | `test_upload_safety` PASS, `test_songpack` back to main's result | Its browser suite (`qa/e2e.py`) was not rerun on the final commit. Open P1s from its report (`qa/RELEASE_REPORT.md`): reload during import, phone layout, missing clip shows black, cold first Make is slow |
| Creative research engine | `feature/creative-research-engine` | `43b0913` | Committed; worktree clean | **Merged, optional**: the app never calls it; the director reads its library if one is present | Imports: PASS. `test_creative_research`: **FAIL** (`config.default.json` is git-ignored, not committed) | Its config and library JSON are not in git. Needs `GEMINI_API_KEY` / `YOUTUBE_API_KEY` and a yes to spend before any live run |
| Creative assets | `feature/creative-assets` | `61a6d3a` | Committed; worktree clean | **Not merged** | Not run here | Conflicts with motion graphics in 6 files (`graphics.py`, `resources.py`, `App.tsx`, `Graphics.tsx`, `graphicDraw.ts`, `types.ts`). Merges cleanly alone; left out to keep the release candidate stable |
| Motion graphics | `claude/hyperframes-graphics` | `23a1ca7` | Committed; worktree clean | **Not merged** (optional by instruction) | Not run here | Same 6-file conflict with creative assets; touches the export path |

## The release candidate as a whole

Core verification (`release/verify.sh`) on `ec2da7e`, the last commit that changed code:

- Backend compiles, imports and starts; `/`, `/api/projects`, `/api/session`, `/api/ai` answer.
- Frontend type-checks, builds, and its tests pass.
- All 27 core Python tests pass.

Full run (all 152 test files) on `f424a05`: 150 pass. What fails, and whether main fails too:

| Test | On the release candidate | On `origin/main` alone |
| --- | --- | --- |
| `test_bed` (Cozy's joins) | fails, 1 check | fails, same check |
| `test_looks` | fails, 2 checks | fails, same |
| `test_music_pipe` | fails, 1 check | fails, same |
| `test_prefer` | fails, 2 checks | fails, same |
| `test_recent` | fails, 1 check | fails, same |
| `test_songs` | fails, 2 checks | fails, same |
| `test_songpack` | fails, 1 check (after QA's fix) | fails, same check |
| `test_tutorial` | fails, 4 checks | fails (2 to 10 checks, varies run to run) |
| `test_creative_research` | fails: missing git-ignored config | not on main |

So nothing that passes on main fails on the release candidate. Main's own
eight failing files are not fixed here.

Not verified by anything in this table: a live AI call of any kind (no credit
was spent), a deployment on a real host, a real browser walk-through on the
final commit, real footage.

## Decisions waiting for an owner

1. Push `integration/private-beta` and open it as a PR, or keep it local.
2. Which AI planner an AI Make uses by default.
3. Whether creative assets or motion graphics (or neither) goes into the beta; they cannot both go in without a 6-file hand merge.
4. AI on or off for testers (`VIBECUT_HOSTED_AI`); QA recommends off.

## Rerun

```bash
release/verify.sh
```

`--quick` skips the Python tests, `--full` runs every test file, and test
paths can be named. It blanks every paid key first, picks a free port, runs a
failed test once more on its own, writes `release/last-verify.md`, and exits
non-zero if anything failed.
