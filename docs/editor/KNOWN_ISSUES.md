# Manual editor: known issues

| ID | Severity | Issue | Found | Status |
| --- | --- | --- | --- | --- |
| KI-01 | low (env) | test_adjust "the pan the camera meant is kept" fails in the cloud container (ffmpeg 9 static build, its vid.stab path); fails the same on main. Passes expected on her Mac. | it. 1 | open, not a regression |
| KI-02 | low (env) | In the cloud container test_frontdoor (no `swiftc`), test_habits (no Vision labels), test_export_colour / test_recent (colour readings 3–6 / 255 off with ffmpeg 9) fail; checked against a clean main checkout, see ITERATION_LOG. | it. 1 | open, not a regression |
| KI-03 | medium (UX) | Several shots picked: the inspector now has Delete / Copy / Cut, speed presets, volume, mute / sound on for all of them (one turn each). Colour and effects for several at once not yet. | it. 1 | mostly fixed it. 3; colour / effect later |
| KI-04 | low | ⌘B (iMovie / CapCut's split key) was not bound. | it. 1 | fixed it. 1 (driven: 8 → 9 shots) |
| KI-05 | low | Paste always lands at a cut (never splits a shot under the playhead as iMovie does). Deliberate, see ARCHITECTURE; revisit if it confuses. | it. 1 | by design |
| KI-06 | low | Music fades are linear only. | it. 1 | F12, phase 3 |
| KI-07 | info | test_dna "…while the cut, the look and the music are all there" fails on main too in this container. | it. 1 | open, not a regression |
| KI-08 | info | Cut + paste of the only shot of a part (e.g. the Hook) empties that part, which is removed; the shot lands in the target part. Expected for a magnetic storyline, but the part's title is lost. | it. 1 | watch |
| KI-09 | info (env) | test_tutorial is unsteady in the cloud container: 1, 4 and 22 failed checks on runs of the same code, and 1 / 22 on clean main. test_voiceover_app / test_voiceover_record need macOS `say`. | it. 3 | open, not a regression |
