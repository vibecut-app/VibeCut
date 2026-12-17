# Iteration log

## Iteration 1 — 2026-12-17
- Baseline walk (see WORKFLOW_AUDIT.md), ten problems ranked.
- Built W01 + W05, W02, W03, each with a test against a control and seen in
  the app; an independent review of the diff found six more cases (edits
  from before a new Make still counted, Start over kept missing clips, a
  re-added clip stayed listed, "Too chaotic" replaced her own transitions,
  copies of a shot, stretch edits not marked) — all fixed and tested.
- Regressions run: test_hand_edits, test_missing_clips, test_reading_resume,
  test_length, test_projects, test_beta, test_time_range, test_scene_lock:
  all pass.
- Next: W04, W08, W09; W06/W07 wait for sarah.

## Iteration 2 — 2026-12-17
- sarah: "Not now" on must-use / never-use marks (W07 closed).
- W08 File name in Export, tested (`test_export_name.py`) and seen in the app.
- W04 not reproduced; W09 already handled on main. Notes in UX_BACKLOG.md.
- CI on PR 97: python and frontend checks fail the same way on main (uncommitted creative JSON files; Cozy / music tests not updated after 12-11). Said on the PR.
