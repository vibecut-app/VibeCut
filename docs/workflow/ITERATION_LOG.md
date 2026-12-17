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
