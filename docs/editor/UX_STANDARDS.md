# Manual editor: UX standards

From sarah's rules (CLAUDE.team.md) and the competitor research.

- **Focal plane identity**: carbon page, midnight surfaces, optical blue
  #B8CDE2 for what is active, Space Grotesk, JetBrains Mono (`.mono`) only
  for real numbers, viewfinder brackets (`Brackets`) on what is selected.
  `Button` and `Slider` from the existing components; no new design system.
- **The preview is the biggest thing.** New controls go in the inspector
  (contextual: what is clicked decides the tab) or the timeline bar, never
  as a new permanent panel.
- **Direct first, numbers second**: drag on the timeline (edges, fade
  handles, captions), with the same value as a slider in the inspector.
  A drag shows its value while held (mono label), commits on release as one
  undoable turn, and is said in words in History ("Music fade in 0.3 s").
- **Copy the conventions whole**: keys as the reference apps use them
  (FEATURE_MATRIX / COMPETITOR_RESEARCH shortcut table). ⌘ on Mac = Ctrl
  elsewhere (the handlers take either). Keys never fire while typing in a
  field. Every key is listed under `?`.
- **No tiny grey hint text**, no hidden-only gestures: every action has a
  visible control (a shortcut is a second way in, never the only one).
- Words: Captions (not overlays), shots, clips, music, cut. No jargon
  (no "ripple", "keyframe" in labels without a plain word beside it).
- An action that can't happen says why, in place (the timeline bar's note
  line), and changes nothing.
