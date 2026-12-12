# Manual editor: test plan

## Definition of done (from the protocol, section 15)

A feature is COMPLETE only when: the engine op works; the UI is
discoverable; timeline state is right; preview is right; the exported file
is right; save / reload keeps it; undo / redo work; edge cases handled;
automated tests pass; driven end-to-end in the app; existing tests still
pass; AI-made edits can use it; limits written down; evidence in the
matrix.

## How each layer is tested

1. **Engine** (`tests/test_*.py`, run each on its own): build a board from
   synthetic clips (ffmpeg lavfi: colour fields, tones), apply ops through
   `board.Session`, assert `timeline.layout` numbers to 1 ms, undo / redo by
   `Session.toggle`.
2. **Sound**: render with `audiomix.render` and measure RMS per window;
   then `export._run` a real file and decode its audio with ffmpeg.
3. **API**: `fastapi.testclient` against `web.backend.app` with the session
   swapped in (pattern: tests/test_mic.py, tests/test_manual_editing.py).
4. **UI**: the real app on a scratch cache with 8 synthetic 9:16 clips and a
   tone in a music folder, driven by Playwright (headless Chromium): click,
   ⌘-click, drag handles, keys; read `/api/session` after each step;
   screenshots. Scripts are in the iteration log's commands.
5. **Persistence**: restart the server on the same cache, open the project,
   read the session.
6. **Frontend unit**: `cd web/frontend && npm test`.

## Fixtures

Synthetic only (no creator footage in the repo). Exact-number fixtures:
a 10 s shot (split at 4 s → 4 + 6), a constant tone (fade envelope), three
shots of different brightness (order after paste / move).

## Iteration 1 scenarios run

- Music fades: drag in, drag out, slider, undo, redo, restart, export.
- Several shots: ⌘-click two → Delete (one turn) → ⌘Z; ⇧-click range of 4
  → Delete → ⌘Z; ⌘A.
- Clipboard: ⌘C a shot → playhead → ⌘V (copy after); ⌘X → ↓↓↓↓ → ⌘V
  (moved before shot 5) → ⌘Z restores the exact order.

## Not yet run

Protocol scenarios A–E as whole workflows (A: a 30 s manual vlog from 8
clips without AI is the next one to run end to end), on real phone footage.
